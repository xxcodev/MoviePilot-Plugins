"""播放进度自动删除插件。

插件监听 MoviePilot 统一的媒体服务器 Webhook 事件，并使用 Emby/Jellyfin 的
Sessions API 做补偿轮询。媒体达到配置的播放百分比并停止后进入延迟队列。延迟
期间再次播放会取消任务，下一次达到百分比后重新计时。
"""

from __future__ import annotations

import json
import threading
import time
from datetime import datetime, timezone
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


from .core import clean_text, media_kind, matches_scope, parse_percent, percent_from_ticks, split_lines

try:
    from app.sdk.plugin import _PluginBase
except ImportError:  # MoviePilot 旧版兼容
    try:
        from app.plugins import _PluginBase  # type: ignore
    except ImportError:  # 允许在宿主外执行最小导入测试
        class _PluginBase:  # type: ignore[no-redef]
            def __init__(self) -> None:
                self._local_data: Dict[str, Any] = {}

            def get_data(self, key: str, default: Any = None) -> Any:
                return self._local_data.get(key, default)

            def save_data(self, key: str, value: Any) -> None:
                self._local_data[key] = value

            def update_config(self, _config: Dict[str, Any]) -> bool:
                return True

            def post_message(self, **_kwargs: Any) -> None:
                return None

try:
    from app.sdk.events import Event, eventmanager
    from app.schemas.types import EventType, MessageType
except ImportError:  # 允许在宿主外执行单元测试
    class Event:  # type: ignore[no-redef]
        event_data: Any = None

    class _EventManager:
        @staticmethod
        def register(*_args: Any, **_kwargs: Any):
            return lambda func: func

    eventmanager = _EventManager()  # type: ignore[assignment]

    class EventType:  # type: ignore[no-redef]
        WebhookMessage = "webhook.message"

    class MessageType:  # type: ignore[no-redef]
        Plugin = "插件"

try:
    from app.sdk.logging import logger
except ImportError:  # pragma: no cover - 仅用于宿主外导入
    import logging

    logger = logging.getLogger("AutoRemove")

try:
    from app.sdk.services import MediaServerHelper
except ImportError:  # pragma: no cover - 仅用于宿主外导入
    MediaServerHelper = None  # type: ignore


class AutoRemove(_PluginBase):
    """按播放百分比延迟删除 Emby/Jellyfin 媒体。"""

    plugin_name = "播放后自动删除"
    plugin_desc = "播放达到指定百分比并停止后，延迟删除媒体文件和媒体库条目。再次播放会取消删除。"
    plugin_icon = "Moviepilot_A.png"
    plugin_version = "1.0.0"
    plugin_author = "xcodev"
    author_url = "https://github.com/xxcodev"
    plugin_config_prefix = "autoremove_"
    plugin_order = 50
    auth_level = 1

    _DEFAULTS: Dict[str, Any] = {
        "enabled": False,
        "servers": [],
        "scope": "all",
        "include_titles": "",
        "exclude_titles": "",
        "media_types": ["movie", "episode"],
        "watch_percent": 90,
        "delay_minutes": 1440,
        "poll_seconds": 30,
        "dry_run": True,
        "notify": False,
    }

    def __init__(self) -> None:
        super().__init__()
        self._lock = threading.RLock()
        self._enabled = False
        self._config: Dict[str, Any] = dict(self._DEFAULTS)
        self._active: Dict[str, Dict[str, Any]] = {}
        self._pending: Dict[str, Dict[str, Any]] = {}
        self._history: List[Dict[str, Any]] = []
        self._poll_lock = threading.Lock()
        self._last_check = ""
        self._test_result = ""
        self._stored = None

    # ------------------------------------------------------------------ lifecycle
    def init_plugin(self, config: Optional[dict] = None) -> None:
        with self._lock:
            merged = dict(self._DEFAULTS)
            if isinstance(config, dict):
                merged.update(config)
            self._config = self._normalise_config(merged)
            self._enabled = self._as_bool(self._config["enabled"])
            self._stored = None
            self._last_check = ""
            self._test_result = ""
            self._active = self._load_dict("active")
            self._pending = self._load_dict("pending")
            history = self.get_data("history") or []
            self._history = list(history)[-200:] if isinstance(history, list) else []
            rules = {k: self._config[k] for k in self._DEFAULTS if k not in ("notify", "poll_seconds")}
            if self.get_data("rules") != rules:
                for task in self._pending.values():
                    self._record_history(task, "已取消", "监控规则或模式变更")
                self._active.clear()
                self._pending.clear()
                self._persist()
                self.save_data("rules", rules)

    def stop_service(self) -> None:
        with self._lock:
            self._enabled = False

    def get_state(self) -> bool:
        return self._enabled

    @staticmethod
    def get_command() -> List[Dict[str, Any]]:
        return []

    def get_service(self) -> List[Dict[str, Any]]:
        if not self._enabled:
            return []
        return [{
            "id": "AutoRemovePoll",
            "name": "播放状态与自动删除检查",
            "trigger": "interval",
            "func": self._poll,
            "kwargs": {"seconds": self._config["poll_seconds"]},
        }]

    # ------------------------------------------------------------------ config and UI
    def _server_options(self) -> List[Dict[str, str]]:
        options: List[Dict[str, str]] = []
        if MediaServerHelper is None:
            return options
        try:
            configs = MediaServerHelper().get_configs()
            for name, conf in configs.items():
                if getattr(conf, "type", None) not in {"emby", "jellyfin"}:
                    continue
                options.append({"title": f"{name}（{conf.type}）", "value": name})
        except Exception as error:  # noqa: BLE001
            logger.debug(f"读取媒体服务器配置失败：{error}")
        return options

    def get_form(self) -> Tuple[List[dict], Dict[str, Any]]:
        server_options = self._server_options()
        return [
            {"component": "VAlert", "props": {
                "type": "info", "variant": "tonal", "class": "mb-4",
                "text": "达到进度后，从停止播放时开始计时。再次播放会取消任务。更改监控规则、开关或预演模式会清空队列。",
            }},
            {"component": "VRow", "content": [
                self._field("VSwitch", "enabled", "启用插件", md=4),
                self._field("VSelect", "servers", "监控媒体服务器", md=8,
                            items=server_options, multiple=True, chips=True,
                            hint="留空表示监控所有已启用的 Emby/Jellyfin", **{"persistent-hint": True}),
            ]},
            {"component": "VRow", "content": [
                self._field("VTextField", "watch_percent", "达到播放百分比", md=4,
                            type="number", min=1, max=100, suffix="%"),
                self._field("VTextField", "delay_minutes", "删除延迟", md=4,
                            type="number", min=0, suffix="分钟"),
                self._field("VTextField", "poll_seconds", "检查间隔", md=4,
                            type="number", min=10, max=600, suffix="秒"),
            ]},
            {"component": "VRow", "content": [
                self._field("VSelect", "media_types", "处理媒体类型", md=4,
                            items=[{"title": "电影", "value": "movie"},
                                   {"title": "电视剧单集", "value": "episode"}],
                            multiple=True, chips=True),
                self._field("VSelect", "scope", "监控范围", md=4,
                            items=[{"title": "全部媒体", "value": "all"},
                                   {"title": "只处理指定标题", "value": "include"}]),
                self._field("VSwitch", "dry_run", "预演模式", md=4,
                            hint="开启时只记录，关闭后会删除文件和库条目", **{"persistent-hint": True}),
            ]},
            {"component": "VRow", "content": [
                self._field("VTextarea", "include_titles", "指定标题", md=6,
                            rows=5, placeholder="每行一个电影或电视剧名称\n也可使用 id:媒体ID 或 series:剧集ID"),
                self._field("VTextarea", "exclude_titles", "永久保留标题", md=6,
                            rows=5, placeholder="每行一个标题或 id:媒体ID，排除规则优先"),
            ]},
            {"component": "VRow", "content": [
                self._field("VSwitch", "notify", "发送任务通知", md=4),
            ]},
            {"component": "VAlert", "props": {
                "show": "{{ !dry_run }}", "variant": "tonal", "type": "warning",
                "text": "真实删除已选中。任何用户播放达标都可能触发删除。请核对范围和保留名单，删除无法通过插件撤销。"
            }},
        ], dict(self._DEFAULTS)

    @staticmethod
    def _field(component: str, model: str, label: str, md: int, **props: Any) -> Dict[str, Any]:
        column = {"cols": 12, "md": md}
        if model == "include_titles":
            column["show"] = "{{ scope === 'include' }}"
        properties = {"model": model, "label": label}
        properties.update(props)
        return {"component": "VCol", "props": column,
                "content": [{"component": component, "props": properties}]}

    def get_page(self) -> List[dict]:
        with self._lock:
            return self._page_locked()

    def _page_locked(self) -> List[dict]:
        status = self._status()
        content: List[dict] = [
            {"component": "VAlert", "props": {
                "type": "success" if self._enabled else "warning",
                "variant": "tonal",
                "text": status["summary"],
                "class": "mb-4",
            }},
            {"component": "VRow", "content": [
                self._page_button("测试媒体服务器", "mdi-connection", "/test"),
                self._page_button("立即检查", "mdi-refresh", "/run"),
            ]},
        ]
        for line in (self._test_result, self._last_check):
            if line:
                content.append({"component": "div", "text": line, "props": {"class": "my-3"}})
        pending = sorted(self._pending.values(), key=lambda item: item.get("delete_at", 0))
        if pending:
            rows = []
            for task in pending:
                rows.append({
                    "component": "VCard",
                    "props": {"variant": "tonal", "class": "mb-2"},
                    "content": [{"component": "VCardText", "text": self._pending_text(task)},
                                {"component": "VCardActions", "content": [
                                    self._page_button("取消删除", "mdi-close", "/cancel",
                                                      {"key": task.get("key")}),
                                ]}],
                })
            content.append({"component": "div", "text": "待删除媒体", "props": {"class": "text-h6 mt-4 mb-2"}})
            content.extend(rows)
        else:
            content.append({"component": "VAlert", "props": {
                "type": "info", "variant": "tonal", "text": "当前没有待删除媒体。",
            }})
        if self._history:
            history_rows = [{
                "time": row.get("time", ""), "title": row.get("title", ""),
                "status": row.get("status", ""), "reason": row.get("reason", ""),
            } for row in reversed(self._history[-50:])]
            content.append({"component": "div", "text": "最近记录", "props": {"class": "text-h6 mt-4 mb-2"}})
            content.append({"component": "VDataTable", "props": {
                "density": "compact", "items": history_rows, "items-per-page": 10,
                "headers": [{"title": "时间", "key": "time"},
                            {"title": "媒体", "key": "title"},
                            {"title": "结果", "key": "status"},
                            {"title": "说明", "key": "reason"}],
            }})
        return content

    def _page_button(self, text: str, icon: str, path: str,
                     params: Optional[dict] = None) -> Dict[str, Any]:
        event: Dict[str, Any] = {
            "api": f"plugin/{self.__class__.__name__}{path}",
            "method": "post",
        }
        if params is not None:
            event["params"] = params
        return {"component": "VBtn", "props": {
            "class": "ma-1", "variant": "tonal", "prepend-icon": icon,
        }, "text": text, "events": {"click": event}}

    # ------------------------------------------------------------------ API
    def get_api(self) -> List[Dict[str, Any]]:
        def route(path: str, endpoint: Any, method: str, summary: str) -> Dict[str, Any]:
            return {"path": path, "endpoint": endpoint, "methods": [method],
                    "auth": "bear", "summary": summary}

        return [
            route("/status", self.api_status, "GET", "获取自动删除状态"),
            route("/test", self.api_test, "POST", "测试媒体服务器连接"),
            route("/run", self.api_run, "POST", "立即检查播放和删除任务"),
            route("/cancel", self.api_cancel, "POST", "取消待删除任务"),
            route("/history/clear", self.api_clear_history, "POST", "清空历史记录"),
        ]

    def api_status(self) -> Dict[str, Any]:
        return {"success": True, "data": self._status()}

    def api_test(self) -> Dict[str, Any]:
        results = []
        for name, info in self._selected_services().items():
            try:
                sessions = self._request_sessions(info)
                results.append({"server": name, "success": True, "sessions": len(sessions)})
            except Exception as error:  # noqa: BLE001
                results.append({"server": name, "success": False, "error": str(error)})
        ok = bool(results) and all(row["success"] for row in results)
        self._test_result = "连接测试 · " + ("，".join(
            row["server"] + (" 已连接" if row["success"] else " 失败 " + row["error"])
            for row in results) or "未找到启用的 Emby 或 Jellyfin")
        return {"success": ok, "message": self._test_result, "data": results}

    def api_run(self) -> Dict[str, Any]:
        self._poll()
        return {"success": True, "message": "检查完成", "data": self._status()}

    def api_cancel(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        key = str((payload or {}).get("key") or "").strip()
        if not key:
            return {"success": False, "message": "缺少任务标识"}
        with self._lock:
            task = self._pending.pop(key, None)
            if not task:
                return {"success": False, "message": "任务不存在或已处理"}
            self._record_history(task, "cancelled", "手动取消")
            self._persist()
        return {"success": True, "message": "已取消删除任务"}

    def api_clear_history(self) -> Dict[str, Any]:
        with self._lock:
            self._history = []
            self._persist()
        return {"success": True, "message": "历史记录已清空"}

    # ------------------------------------------------------------------ webhook and polling
    @eventmanager.register(EventType.WebhookMessage)
    def on_webhook(self, event: Event) -> None:
        if not self._enabled:
            return
        info = getattr(event, "event_data", None)
        if not info:
            return
        server = self._value(info, "server_name")
        services = self._selected_services()
        if not server and len(services) == 1 and len(self._server_options()) == 1:
            server = next(iter(services))
        if server not in services:
            return
        try:
            self._handle_playback(
                server_name=server,
                item_id=self._value(info, "item_id"),
                item_name=self._value(info, "item_name"),
                item_type=self._value(info, "item_type"),
                item_path=self._value(info, "item_path"),
                series_id="",
                series_name="",
                user_name=self._value(info, "user_name"),
                session_id=self._event_session_id(info),
                percentage=self._event_percentage(info),
                event_name=self._value(info, "event"),
                client=self._value(info, "client"),
                raw=self._value(info, "json_object") or {},
            )
        except Exception as error:  # noqa: BLE001
            logger.exception(f"处理播放 Webhook 失败：{error}")

    def _poll(self) -> None:
        if not self._enabled or not self._poll_lock.acquire(blocking=False):
            return
        try:
            now = time.time()
            seen: set[str] = set()
            successful_servers: set[str] = set()
            services = self._selected_services()
            playing = set()
            for name, info in services.items():
                try:
                    sessions = self._request_sessions(info)
                except Exception as error:  # noqa: BLE001
                    logger.warning(f"读取媒体服务器 {name} 播放会话失败：{error}")
                    continue
                successful_servers.add(name)
                for session in sessions:
                    item = session.get("NowPlayingItem") or session.get("nowPlayingItem") or {}
                    item_id = item.get("Id") or item.get("id")
                    if not item_id:
                        continue
                    playing.add(self._item_key(name, str(item_id)))
                    user = session.get("UserName") or session.get("UserId") or ""
                    session_id = session.get("Id") or session.get("SessionId") or f"{user}|poll"
                    play_state = session.get("PlayState") or session.get("playState") or {}
                    percent = percent_from_ticks(
                        play_state.get("PositionTicks"),
                        item.get("RunTimeTicks") or item.get("RuntimeTicks"),
                    )
                    if percent is None:
                        percent = parse_percent(item.get("UserData", {}).get("PlayedPercentage"))
                    key = self._session_key(name, str(item_id), str(user), str(session_id))
                    seen.add(key)
                    self._handle_playback(
                        server_name=name,
                        item_id=str(item_id),
                        item_name=item.get("Name") or "",
                        item_type=item.get("Type") or "",
                        item_path=item.get("Path") or "",
                        series_id=item.get("SeriesId") or "",
                        series_name=item.get("SeriesName") or "",
                        user_name=str(user),
                        session_id=str(session_id),
                        percentage=percent,
                        event_name="playback.progress",
                        client=session.get("Client") or session.get("DeviceName") or "",
                        raw=session,
                    )
            # 只有成功拿到某台服务器的会话时，才把已消失的会话视为停止。
            with self._lock:
                stale = [key for key, state in self._active.items()
                         if state.get("server") in successful_servers
                         and key not in seen
                         and now - float(state.get("last_seen", now)) >= max(20, self._config["poll_seconds"])]
            for key in stale:
                with self._lock:
                    state = self._active.pop(key, None)
                if state:
                    self._finish_state(state, event_name="playback.stop")
            with self._lock:
                for key in playing:
                    self._cancel_pending_locked(key, "再次播放")
                self._last_check = (f"最近检查 {self._format_time(now)} · 连接成功 {len(successful_servers)}/{len(services)}"
                                    f" · 正在播放 {len(playing)} 项")
                if not services:
                    self._last_check += " · 请先配置媒体服务器"
                self._persist()
            self._process_pending(now, successful_servers)
        finally:
            self._poll_lock.release()

    def _handle_playback(self, *, server_name: Any, item_id: Any, item_name: Any,
                         item_type: Any, item_path: Any, series_id: Any,
                         series_name: Any, user_name: Any, session_id: Any,
                         percentage: Any, event_name: Any, client: Any,
                         raw: Any) -> None:
        raw_dict = raw if isinstance(raw, dict) else {}
        raw_item = raw_dict.get("Item") or raw_dict.get("item") or {}
        if not isinstance(raw_item, dict):
            raw_item = {}
        # MoviePilot 的 Emby Webhook 为电视剧事件兼容旧媒体身份，会把
        # event_info.item_id 填成 SeriesId。删除时必须优先使用实际的 Episode Id。
        raw_type = clean_text(raw_item.get("Type") or raw_item.get("ItemType") or raw_dict.get("ItemType"))
        raw_item_id = raw_item.get("Id") or raw_item.get("ItemId") or raw_dict.get("ItemId")
        if raw_type in {"series", "season"}:
            return
        if raw_item_id and raw_type in {"episode", "movie", "film"}:
            item_id = raw_item_id
        if not item_id or not re.fullmatch(r"[A-Za-z0-9_-]+", str(item_id)):
            return
        server = str(server_name or "").strip()
        if not server:
            services = self._selected_services()
            if len(services) == 1:
                server = next(iter(services))
        item = self._enrich_event(server, str(item_id), {
            "title": str(item_name or ""), "type": str(item_type or ""),
            "path": str(item_path or ""), "series_id": str(series_id or ""),
            "series_name": str(series_name or ""),
        })
        item["title"] = item["title"] or str(raw_item.get("Name") or "")
        item["raw_title"] = str(raw_item.get("Name") or "")
        item["type"] = item["type"] or str(raw_item.get("Type") or "")
        item["path"] = item["path"] or str(raw_item.get("Path") or "")
        item["series_id"] = item["series_id"] or str(raw_item.get("SeriesId") or raw_dict.get("SeriesId") or "")
        item["series_name"] = item["series_name"] or str(raw_item.get("SeriesName") or raw_dict.get("SeriesName") or "")
        if raw_type:
            item["type"] = raw_type
        kind = media_kind(item["type"])
        if kind not in set(self._config["media_types"]):
            return
        if not self._matches(item_id=str(item_id), item=item):
            return
        percent_value = parse_percent(percentage)
        event_text = clean_text(event_name)
        if not event_text or not server:
            return
        playback_event = any(token in event_text for token in
                             ("playback", "media.play", "media.stop", "progress", "pause", "resume"))
        if event_text and not playback_event:
            return
        if not event_text and percent_value is None:
            return
        is_stop = any(token in event_text for token in ("stop", "ended", "complete", "停止"))
        session_key = self._session_key(server, str(item_id), str(user_name or ""),
                                        str(session_id or client or "unknown"))
        item_key = self._item_key(server, str(item_id))
        now = time.time()
        with self._lock:
            if not self._enabled:
                return
            if not is_stop:
                if item_key in self._pending:
                    self._cancel_pending_locked(item_key, "再次播放，按规则重新计数")
                state = self._active.get(session_key, {})
                state.update({
                    "key": session_key, "item_key": item_key, "server": server,
                    "item_id": str(item_id), "title": item["title"],
                    "type": kind, "path": item["path"] or state.get("path", ""),
                    "series_id": item["series_id"], "series_name": item["series_name"],
                    "user": str(user_name or ""), "last_seen": now,
                    "percentage": max(float(state.get("percentage", 0.0)), percent_value or 0.0),
                })
                state["qualified"] = bool(state.get("qualified")) or state["percentage"] >= self._config["watch_percent"]
                self._active[session_key] = state
                self._persist()
                return
            state = self._active.pop(session_key, None)
            if state:
                if percent_value is not None:
                    state["percentage"] = max(float(state.get("percentage", 0.0)), percent_value)
                state["qualified"] = bool(state.get("qualified")) or state.get("percentage", 0.0) >= self._config["watch_percent"]
                state.update({"last_seen": now, "path": item["path"] or state.get("path", ""),
                              "title": item["title"] or state.get("title", "")})
                self._finish_state(state, event_name=event_name)
            elif percent_value is not None and percent_value >= self._config["watch_percent"]:
                task = self._task_from_item(server, str(item_id), item, str(user_name or ""), percent_value)
                self._schedule_pending_locked(task)
                self._persist()

    def _finish_state(self, state: Dict[str, Any], event_name: str) -> None:
        if not state.get("qualified"):
            with self._lock:
                self._persist()
            return
        task = self._task_from_item(
            state.get("server", ""), state.get("item_id", ""), state,
            state.get("user", ""), float(state.get("percentage", 0.0)),
        )
        with self._lock:
            self._schedule_pending_locked(task)
            self._persist()
        logger.info(f"播放达标，已加入删除延迟队列：{task.get('title')}")

    # ------------------------------------------------------------------ deletion
    def _process_pending(self, now: float, successful_servers: set[str]) -> None:
        with self._lock:
            due = [t for t in self._pending.values() if t["server"] in successful_servers
                   and t["delete_at"] <= now]
        for task in due:
            key = task["key"]
            with self._lock:
                if not self._enabled or self._pending.get(key) is not task:
                    continue
                if any(s["item_key"] == key for s in self._active.values()):
                    self._cancel_pending_locked(key, "检测到正在播放")
                    self._persist()
                    continue
                if self._config["dry_run"] or task.get("preview", True):
                    self._pending.pop(key)
                    self._record_history(task, "预演", "已到期，未删除")
                    self._persist()
                    continue
            try:
                self._delete_task(task)
            except Exception as error:
                with self._lock:
                    if self._pending.get(key) is task:
                        self._pending.pop(key)
                        self._record_history(task, "已跳过", str(error))
                        logger.warning(f"跳过删除 {key}，{error}")
                        self._persist()

    def _delete_task(self, task: Dict[str, Any]) -> None:
        info = self._find_service(task["server"])
        if not info:
            raise RuntimeError("服务器已停用")
        base, token, kind = self._server_connection(info)
        if kind == "emby" and not base.lower().endswith("/emby"):
            base += "/emby"
        item_id = str(task["item_id"])
        if not re.fullmatch(r"[A-Za-z0-9_-]+", item_id):
            raise RuntimeError("无效条目标识")
        status, body = self._http_request("GET", base + "/Items", {
            "api_key": token, "Ids": item_id, "Fields": "Path,MediaSources", "Recursive": "true"
        }, timeout=15)
        if status != 200:
            raise RuntimeError(f"无法核实媒体条目 HTTP {status}")
        items = json.loads(body).get("Items", [])
        if len(items) != 1:
            raise RuntimeError("未找到唯一条目")
        entry = items[0]
        media_type = clean_text(entry.get("Type"))
        if (str(entry.get("Id")) != item_id or media_type not in {"movie", "episode"}
                or media_type != media_kind(task["type"]) or entry.get("IsFolder")
                or not task.get("path") or entry.get("Path") != task["path"]
                or len(entry.get("MediaSources") or []) > 1
                or (task.get("series_id") and str(entry.get("SeriesId")) != str(task["series_id"]))):
            raise RuntimeError("条目类型、路径或版本不符合要求")
        current = {"title": entry.get("Name"), "series_name": entry.get("SeriesName"),
                   "series_id": entry.get("SeriesId")}
        if media_type not in self._config["media_types"] or not self._matches(item_id=item_id, item=current):
            raise RuntimeError("已不符合监控规则")
        sessions = self._request_sessions(info)
        with self._lock:
            key = task["key"]
            if (not self._enabled or self._config["dry_run"] or task.get("preview", True)
                    or self._pending.get(key) is not task):
                return
            if (any(str((s.get("NowPlayingItem") or s.get("nowPlayingItem") or {}).get("Id")) == item_id
                    for s in sessions) or any(s["item_key"] == key for s in self._active.values())):
                self._cancel_pending_locked(key, "删除前检测到再次播放")
                self._persist()
                return
            status, _ = self._http_request("DELETE", f"{base}/Items/{item_id}", {"api_key": token}, timeout=30)
            if status not in (200, 204):
                raise RuntimeError(f"未确认删除成功 HTTP {status}")
            self._pending.pop(key)
            self._record_history(task, "已执行", "媒体服务器返回删除成功")
            self._persist()
            if self._config["notify"]:
                self._notify("自动删除完成", task["title"])

    # ------------------------------------------------------------------ remote helpers
    def _selected_services(self) -> Dict[str, Any]:
        if MediaServerHelper is None:
            return {}
        try:
            services = MediaServerHelper().get_services()
        except Exception as error:  # noqa: BLE001
            logger.debug(f"获取媒体服务器服务失败：{error}")
            return {}
        selected = set(self._config.get("servers") or [])
        return {str(name): info for name, info in services.items()
                if name and getattr(info, "type", None) in {"emby", "jellyfin"}
                and (not selected or name in selected)}

    def _find_service(self, name: str) -> Any:
        if name:
            return self._selected_services().get(name)
        services = self._selected_services()
        return next(iter(services.values()), None)

    @staticmethod
    def _server_connection(info: Any) -> Tuple[str, str, str]:
        conf = getattr(info, "config", None)
        raw = getattr(conf, "config", None) or {}
        instance = getattr(info, "instance", None)
        host = getattr(instance, "_host", None) or raw.get("host") or ""
        api_key = raw.get("apikey") or raw.get("api_key") or getattr(instance, "_apikey", None) or ""
        if not host or not api_key:
            raise RuntimeError("媒体服务器缺少地址或 API Key")
        return str(host).rstrip("/"), str(api_key), str(getattr(info, "type", "")).lower()

    def _request_sessions(self, info: Any) -> List[dict]:
        base_url, api_key, server_type = self._server_connection(info)
        prefix = "/emby" if server_type == "emby" and not base_url.lower().endswith("/emby") else ""
        status, body = self._http_request("GET", f"{base_url}{prefix}/Sessions",
                                          {"api_key": api_key}, timeout=20)
        if status != 200:
            raise RuntimeError(f"媒体服务器返回 HTTP {status}")
        try:
            payload = json.loads(body)
        except json.JSONDecodeError as error:
            raise RuntimeError(f"媒体服务器响应不是 JSON：{error}") from error
        if not isinstance(payload, list) or any(not isinstance(row, dict) for row in payload):
            raise RuntimeError("会话列表格式异常")
        return payload

    @staticmethod
    def _http_request(method: str, url: str, params: Dict[str, Any], timeout: int) -> Tuple[int, str]:
        """用标准库发起媒体服务器请求，避免插件引入额外依赖。"""
        token = params.pop("api_key")
        query = urlencode({key: value for key, value in params.items() if value is not None})
        request_url = f"{url}?{query}" if query else url
        request = Request(request_url, method=method, headers={"Accept": "application/json", "X-Emby-Token": token})
        try:
            with build_opener(_NoRedirect).open(request, timeout=timeout) as response:  # noqa: S310
                return int(response.status), response.read().decode("utf-8", errors="replace")
        except HTTPError as error:
            body = error.read().decode("utf-8", errors="replace") if error.fp else str(error)
            return int(error.code), body
        except URLError as error:
            raise RuntimeError(f"连接媒体服务器失败：{error.reason}") from error

    def _enrich_event(self, server: str, item_id: str, item: Dict[str, str]) -> Dict[str, str]:
        if item.get("path") and item.get("title") and item.get("type"):
            return item
        info = self._find_service(server)
        instance = getattr(info, "instance", None) if info else None
        if not instance or not hasattr(instance, "get_iteminfo"):
            return item
        try:
            remote = instance.get_iteminfo(item_id)
            if remote:
                item["title"] = item.get("title") or str(getattr(remote, "title", "") or "")
                item["path"] = item.get("path") or str(getattr(remote, "path", "") or "")
                item["type"] = item.get("type") or str(getattr(remote, "item_type", "") or "")
        except Exception as error:  # noqa: BLE001
            logger.debug(f"读取媒体条目详情失败：{error}")
        return item

    # ------------------------------------------------------------------ state helpers
    def _matches(self, *, item_id: str, item: Dict[str, str]) -> bool:
        fields = {"item_id": item_id, "series_id": item.get("series_id", ""),
                  "series_name": item.get("series_name", "")}
        titles = {item.get("title", ""), item.get("raw_title") or item.get("title", "")}
        excluded = split_lines(self._config["exclude_titles"])
        if not all(matches_scope("all", [], excluded, title=t, **fields) for t in titles):
            return False
        return any(matches_scope(self._config["scope"], split_lines(self._config["include_titles"]),
                                 [], title=t, **fields) for t in titles)

    @staticmethod
    def _item_key(server: str, item_id: str) -> str:
        return f"{server}|{item_id}"

    @staticmethod
    def _session_key(server: str, item_id: str, user: str, session: str) -> str:
        return f"{server}|{item_id}|{user}|{session}"

    def _task_from_item(self, server: str, item_id: str, item: Dict[str, Any],
                        user: str, percentage: float) -> Dict[str, Any]:
        key = self._item_key(server, item_id)
        return {
            "key": key, "item_key": key, "server": server, "item_id": item_id,
            "title": item.get("title", "") or item.get("series_name", ""),
            "type": item.get("type", ""), "path": item.get("path", ""),
            "series_id": item.get("series_id", ""), "series_name": item.get("series_name", ""),
            "user": user, "percentage": round(float(percentage), 2),
            "qualified_at": time.time(),
            "delete_at": time.time() + self._config["delay_minutes"] * 60,
        }

    def _schedule_pending_locked(self, task: Dict[str, Any]) -> None:
        key = str(task.get("key") or "")
        if not key or key in self._pending:
            return
        task["preview"] = self._config["dry_run"]
        self._pending[key] = task
        logger.info(f"已安排延迟删除：{task.get('title')}，将在 {self._format_time(task.get('delete_at'))} 执行")
        if self._config["notify"]:
            self._notify("媒体已进入预演队列" if task["preview"] else "媒体已进入删除队列", f"{task.get('title')}\n预计删除：{self._format_time(task.get('delete_at'))}")

    def _cancel_pending_locked(self, key: str, reason: str) -> None:
        task = self._pending.pop(key, None)
        if task:
            self._record_history(task, "cancelled", reason)
            logger.info(f"删除任务已取消：{task.get('title')}，原因：{reason}")

    def _record_history(self, task: Dict[str, Any], status: str, reason: str) -> None:
        self._history.append({
            "time": self._format_time(time.time()), "server": task.get("server", ""),
            "title": task.get("title", ""), "item_id": task.get("item_id", ""),
            "status": status, "reason": reason,
        })
        self._history = self._history[-200:]

    def _persist(self) -> None:
        try:
            snapshot = json.dumps([self._active, self._pending, self._history], ensure_ascii=False)
            if snapshot == self._stored:
                return
            self.save_data("active", self._active)
            self.save_data("pending", self._pending)
            self.save_data("history", self._history[-200:])
            self._stored = snapshot
        except Exception as error:  # noqa: BLE001
            logger.error(f"保存插件状态失败：{error}")

    def _load_dict(self, key: str) -> Dict[str, Dict[str, Any]]:
        value = self.get_data(key) or {}
        return value if isinstance(value, dict) else {}

    def _status(self) -> Dict[str, Any]:
        return {
            "enabled": self._enabled,
            "summary": (f"{'预演中 · 不会删除文件' if self._config['dry_run'] else '真实删除已开启'}。达到 {self._config['watch_percent']}% 后等待 "
                        f"{self._config['delay_minutes']} 分钟，当前排队 {len(self._pending)} 项。"
                        if self._enabled else "插件未启用。请先在配置中选择媒体服务器并启用插件。"),
            "active": len(self._active), "pending": len(self._pending),
            "history": len(self._history), "servers": self._config.get("servers", []),
            "dry_run": self._config.get("dry_run", True),
        }

    @staticmethod
    def _value(obj: Any, key: str, default: Any = "") -> Any:
        if isinstance(obj, dict):
            return obj.get(key, default)
        return getattr(obj, key, default)

    def _event_percentage(self, info: Any) -> Optional[float]:
        percent = parse_percent(self._value(info, "percentage"))
        if percent is not None:
            return percent
        raw = self._value(info, "json_object") or {}
        if not isinstance(raw, dict):
            raw = {}
        playback = raw.get("PlaybackInfo") if isinstance(raw, dict) else {}
        if not isinstance(playback, dict):
            playback = {}
        item = raw.get("Item") if isinstance(raw, dict) else {}
        if not isinstance(item, dict):
            item = {}
        return percent_from_ticks(
            playback.get("PositionTicks") or raw.get("PlaybackPositionTicks"),
            item.get("RunTimeTicks") or raw.get("RunTimeTicks"),
        )

    def _event_session_id(self, info: Any) -> str:
        raw = self._value(info, "json_object") or {}
        if not isinstance(raw, dict):
            raw = {}
        playback = raw.get("PlaybackInfo") or {}
        if not isinstance(playback, dict):
            playback = {}
        return str(raw.get("SessionId") or raw.get("SessionID") or
                   playback.get("SessionId") or playback.get("SessionID") or
                   self._value(info, "client") or "webhook")

    @staticmethod
    def _format_time(value: Any) -> str:
        try:
            return datetime.fromtimestamp(float(value), tz=timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S")
        except (TypeError, ValueError, OSError):
            return "未知"

    def _pending_text(self, task: Dict[str, Any]) -> str:
        return (f"{task.get('series_name') or ''} {task.get('title', '未知媒体')}\n"
                f"服务器：{task.get('server', '')}  播放进度：{task.get('percentage', 0)}%\n"
                f"计划删除：{self._format_time(task.get('delete_at'))}")

    def _notify(self, title: str, text: str) -> None:
        try:
            self.post_message(mtype=MessageType.Plugin, title=title, text=text)
        except Exception as error:  # noqa: BLE001
            logger.debug(f"发送通知失败：{error}")

    @staticmethod
    def _normalise_config(config: Dict[str, Any]) -> Dict[str, Any]:
        out = dict(config)
        servers = out.get("servers") or []
        if isinstance(servers, str):
            servers = [item.strip() for item in servers.replace("\r", "").replace(",", "\n").split("\n")]
        out["servers"] = [str(item) for item in servers if str(item).strip()]
        media_types = out.get("media_types") or []
        if isinstance(media_types, str):
            media_types = [media_types]
        out["media_types"] = [str(x) for x in media_types
                               if str(x) in {"movie", "episode"}]
        try:
            out["watch_percent"] = min(100, max(1, int(out.get("watch_percent", 90))))
        except (TypeError, ValueError):
            out["watch_percent"] = 90
        try:
            out["delay_minutes"] = min(525600, max(0, int(out.get("delay_minutes", 1440))))
        except (TypeError, ValueError):
            out["delay_minutes"] = 1440
        try:
            out["poll_seconds"] = min(600, max(10, int(out.get("poll_seconds", 30))))
        except (TypeError, ValueError):
            out["poll_seconds"] = 30
        out["scope"] = "all" if out.get("scope") == "all" else "include"
        out["dry_run"] = AutoRemove._as_bool(out.get("dry_run", True), True)
        out["notify"] = AutoRemove._as_bool(out.get("notify", True), True)
        return out

    @staticmethod
    def _as_bool(value: Any, default: bool = False) -> bool:
        if isinstance(value, bool):
            return value
        if value is None:
            return default
        if isinstance(value, str):
            return value.strip().casefold() not in {"", "0", "false", "no", "off", "否"}
        return bool(value)
