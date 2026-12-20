"""Emby 已看清理。浏览只读，执行时只接受短期预览中的单集。"""
from __future__ import annotations

from dataclasses import dataclass, field
import json
import re
import secrets
import time
from typing import Any, Dict, List, Optional

from .core import matches_scope, split_lines


class CleanupError(ValueError):
    """仅包含可展示给管理员的错误，不返回媒体服务器原始响应。"""


_FIELDS = "Path,MediaSources,UserDataPlayCount,UserDataLastPlayedDate"


def _id(value: Any) -> str:
    value = str(value or "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value):
        raise CleanupError("无效的 Emby 标识")
    return value


def _rows(data: Any) -> List[dict]:
    if not isinstance(data, list) or any(not isinstance(row, dict) for row in data):
        raise CleanupError("Emby 列表格式异常")
    return data


def _user_data(entry: dict, user: str) -> dict:
    data = entry.get("UserData")
    if isinstance(data, list):
        data = [row for row in _rows(data) if str(row.get("UserId", user)) == user]
        data = data[0] if len(data) == 1 else None
    if not isinstance(data, dict) or str(data.get("UserId", user)) != user:
        return {}
    return data


def _number(value: Any) -> Optional[int]:
    return value if type(value) is int and value >= 0 else None


def _episode_code(entry: dict) -> str:
    season, number = _number(entry.get("ParentIndexNumber")), _number(entry.get("IndexNumber"))
    return (f"S{season:02}" if season is not None else "") + (
        f"E{number:02}" if number is not None else f"#{entry['Id']}")


def _file_reason(entry: dict) -> str:
    path = entry.get("Path")
    if (entry.get("IsFolder") or entry.get("IsVirtualItem") or entry.get("LocationType") in ("Virtual", "Remote")
            or not isinstance(path, str) or not path.strip() or path.endswith(("/", "\\"))):
        return "无法确认文件"
    sources = _rows(entry.get("MediaSources") or [])
    if len(sources) > 1 or (entry.get("MediaSourceCount") or 0) > 1:
        return "存在多个版本"
    if entry.get("IndexNumberEnd") and entry["IndexNumberEnd"] != entry.get("IndexNumber"):
        return "多集共用文件"
    return ""


@dataclass
class Selection:
    server: str
    user: str
    series: str


@dataclass
class Search:
    server: str
    user: str
    query: str = ""
    start: int = 0


@dataclass
class Action:
    ticket: str
    episode: str
    mode: str


@dataclass
class Preview:
    expires: float
    selection: Selection
    address: str
    title: str
    mode: str
    episodes: Dict[str, dict]
    claimed: set = field(default_factory=set)
    invalid: set = field(default_factory=set)


class EmbyCleanup:
    """实例内缓存仅保存可选单集的身份。重新配置、到期、执行后不可重用。"""

    def __init__(self, plugin):
        self.plugin = plugin
        self.previews: Dict[str, Preview] = {}

    def _connection(self, server):
        info = self.plugin._selected_services().get(server)
        if not info or info.type != "emby":
            raise CleanupError("请选择已启用且在监控范围内的 Emby 服务器")
        base, token, _ = self.plugin._server_connection(info)
        if not base.lower().endswith("/emby"):
            base += "/emby"
        return info, base, token

    def _get(self, conn, path, **params):
        _, base, token = conn
        status, body = self.plugin._http_request("GET", base + path, {"api_key": token, **params}, timeout=15)
        if status != 200:
            raise CleanupError(f"Emby 查询失败（HTTP {status}），请检查连接与权限")
        return json.loads(body)

    def _items(self, conn, user, **params):
        page = self._get(conn, f"/Users/{_id(user)}/Items", Recursive="true", EnableUserData="true",
                         EnableTotalRecordCount="true", EnableImages="false", **params)
        return _rows(page.get("Items")), _number(page.get("TotalRecordCount"))

    def users(self, server: str):
        conn = self._connection(server)
        data = self._get(conn, "/Users")
        users = _rows(data.get("Items") if isinstance(data, dict) else data)
        return [{"id": _id(u["Id"]), "name": u["Name"]} for u in users
                if u.get("Id") and u.get("Name") and not (u.get("Policy") or {}).get("IsDisabled")]

    def series(self, search: Search):
        start = max(0, search.start)
        items, total = self._items(self._connection(search.server), search.user,
                                   IncludeItemTypes="Series", SortBy="SortName", SortOrder="Ascending",
                                   SearchTerm=search.query.strip()[:120] or None, StartIndex=start, Limit=24)
        shows = [{"id": _id(s["Id"]), "name": s["Name"], "year": _number(s.get("ProductionYear"))}
                 for s in items if s.get("Type") == "Series" and s.get("Name") and s.get("Id")]
        return {"items": shows, "total": total,
                "more": bool(items) and (start + len(items) < total if total is not None else len(items) == 24)}

    def _show(self, conn, sel):
        items, _ = self._items(conn, sel.user, IncludeItemTypes="Series", Ids=_id(sel.series))
        if (len(items) != 1 or items[0].get("Type") != "Series" or str(items[0].get("Id")) != sel.series
                or not items[0].get("Name")):
            raise CleanupError("无法核实所选剧目，请重新选择")
        return items[0]["Name"]

    def _episodes(self, conn, sel):
        entries = {}
        while True:
            rows, total = self._items(conn, sel.user, ParentId=sel.series, IncludeItemTypes="Episode",
                                      Fields=_FIELDS, StartIndex=len(entries), Limit=200)
            for e in rows:
                eid = _id(e.get("Id"))
                if (e.get("Type") != "Episode" or str(e.get("SeriesId")) != sel.series
                        or eid in entries or eid == sel.series):
                    raise CleanupError("Emby 返回了重复或不属于所选剧目的单集，请刷新后重试")
                entries[eid] = e
            if total is not None and len(entries) == total:
                break
            if total is None and len(rows) < 200:
                break
            if not rows or len(entries) >= 10000 or (total is not None and len(entries) > total):
                raise CleanupError("Emby 单集列表不完整，请刷新后重试")
        return entries

    def _reason(self, e, sel, title, sessions):
        data = _user_data(e, sel.user)
        if data.get("Played") is not True:
            return "未标为已看"
        if data.get("PlaybackPositionTicks", 0) != 0:
            return "有续播进度"
        for series_name in {title, e.get("SeriesName")}:
            if not matches_scope("all", [], split_lines(self.plugin._config["exclude_titles"]),
                                 item_id=str(e["Id"]), series_id=sel.series,
                                 title=e.get("Name"), series_name=series_name):
                return "永久保留"
        if self.plugin._playing(sel.server, str(e["Id"]), sessions):
            return "正在播放"
        return _file_reason(e)

    @staticmethod
    def _identity(entry, user):
        data = _user_data(entry, user)
        return {k: entry.get(k) for k in ("Path", "Name", "ParentIndexNumber", "IndexNumber", "SeriesName")} | {
            "played_at": data.get("LastPlayedDate"), "plays": data.get("PlayCount"),
        }

    def preview(self, sel: Selection):
        conn = self._connection(sel.server)
        title = self._show(conn, sel)
        entries = self._episodes(conn, sel)
        sessions = self.plugin._request_sessions(conn[0])
        choices, rows = {}, []
        unknown = 0
        paths = set()
        duplicates = set()
        for e in entries.values():
            path = e.get("Path")
            if path and path in paths:
                duplicates.add(path)
            paths.add(path)
        with self.plugin._lock:
            if self.plugin._manual is not self:
                raise CleanupError("设置已变化，请重新打开插件")
            mode = "preview" if self.plugin._config["dry_run"] else "delete"
            for eid, e in entries.items():
                data = _user_data(e, sel.user)
                if data.get("Played") is not True:
                    unknown += int(data.get("Played") is not False)
                    continue
                reason = self._reason(e, sel, title, sessions)
                if e.get("Path") in duplicates:
                    reason = "多集共用文件"
                if not reason:
                    choices[eid] = self._identity(e, sel.user)
                rows.append({"id": eid, "code": _episode_code(e), "name": e.get("Name") or "未命名单集",
                             "season": _number(e.get("ParentIndexNumber")), "reason": reason,
                             "date": str(data.get("LastPlayedDate") or "")[:10]})
            rows.sort(key=lambda r: (r["season"] if r["season"] is not None else -1,
                                     _number(entries[r["id"]].get("IndexNumber")) or 0, r["id"]))
            now = time.monotonic()
            self.previews = {k: v for k, v in self.previews.items() if v.expires > now}
            ticket = secrets.token_urlsafe(24)
            if choices:
                if len(self.previews) >= 16:
                    self.previews.pop(next(iter(self.previews)))
                self.previews[ticket] = Preview(now + 600, sel, conn[1], title, mode, choices)
        return {"ticket": ticket, "mode": mode, "title": title, "rows": rows,
                "total": len(entries), "unknown": unknown}

    def invalidate(self, server: str, eid: str):
        """持锁调用。预览后检测到重播或其他任务已删除该单集时，旧选择失效。"""
        for plan in self.previews.values():
            if plan.selection.server == server and eid in plan.episodes:
                plan.invalid.add(eid)

    def execute(self, action: Action):
        p = self.plugin
        with p._lock:
            preview = self.previews.get(action.ticket)
            if (not preview or preview.expires <= time.monotonic() or action.mode != preview.mode
                    or action.episode not in preview.episodes or not p._enabled or p._manual is not self):
                raise CleanupError("预览已失效或插件未启用，请重新预览")
            eid = _id(action.episode)
            expected = preview.episodes[eid]
            if eid in preview.claimed:
                raise CleanupError("该单集已经提交")
            preview.claimed.add(eid)
        sel = preview.selection
        key = p._item_key(sel.server, eid)
        task = {"key": key, "server": sel.server, "item_id": eid,
                "title": f"{preview.title} {_episode_code(dict(expected, Id=eid))} {expected['Name'] or ''}".strip()}
        status = "已跳过"
        try:
            conn = self._connection(sel.server)
            if conn[1] != preview.address or self._show(conn, sel) != preview.title:
                raise CleanupError("服务器或剧目已变化")
            items, _ = self._items(conn, sel.user, Ids=eid, IncludeItemTypes="Episode", Fields=_FIELDS)
            if (len(items) != 1 or str(items[0].get("Id")) != eid or items[0].get("Type") != "Episode"
                    or str(items[0].get("SeriesId")) != sel.series or self._identity(items[0], sel.user) != expected):
                raise CleanupError("单集、路径或播放记录已变化")
            sessions = p._request_sessions(conn[0])
            with p._lock:
                if (p._manual is not self or self.previews.get(action.ticket) is not preview
                        or not p._enabled or preview.expires <= time.monotonic()
                        or (action.mode == "preview") != p._config["dry_run"]):
                    raise CleanupError("设置已变化或预览已过期")
                if eid in preview.invalid:
                    raise CleanupError("预览后检测到播放或删除，请重新预览")
                reason = self._reason(items[0], sel, preview.title, sessions)
                if not reason:
                    if action.mode == "preview":
                        status, reason = "预演", "未发送删除请求"
                    else:
                        try:
                            p._remove_item(conn[1], conn[2], eid)
                        except CleanupError:
                            raise
                        except Exception as exc:
                            raise CleanupError("删除请求结果未知，请在 Emby 中核实") from exc
                        status, reason = "已执行", "Emby 已确认删除"
                        self.invalidate(sel.server, eid)
                        p._pending.pop(key, None)
        except CleanupError as exc:
            reason = str(exc)
        except Exception:
            reason = "Emby 请求失败，请检查媒体库和服务器权限"
        with p._lock:
            preview.episodes.pop(eid, None)
            if not preview.episodes:
                self.previews.pop(action.ticket, None)
            p._record_history(task, status, f"手动清理 · {reason}")
            p._persist()
        return {"status": status, "reason": reason}
