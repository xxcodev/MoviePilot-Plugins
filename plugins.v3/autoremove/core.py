"""AutoRemove 的无宿主依赖核心函数。

这些函数保持纯 Python，方便在 MoviePilot 之外做单元测试，也让插件主类只负责
事件接入、持久化和远端操作。
"""

from __future__ import annotations

import re
from typing import Any, Iterable, Optional


def clean_text(value: Any) -> str:
    """把标题或标识归一化为适合比较的文本。"""
    return re.sub(r"\s+", " ", str(value or "").strip()).casefold()


def split_lines(value: Any) -> list[str]:
    """读取配置中的逐行列表，兼容旧配置直接保存为 list 的情况。"""
    if isinstance(value, (list, tuple, set)):
        values = value
    else:
        values = str(value or "").replace("\r", "").split("\n")
    return [str(item).strip() for item in values if str(item).strip()]


def media_kind(item_type: Any) -> Optional[str]:
    """将 Emby、Jellyfin 和 MoviePilot 的媒体类型归一化。"""
    text = clean_text(item_type).replace("_", "").replace("-", "")
    if text in {"movie", "mov", "film", "电影"}:
        return "movie"
    if text in {"episode", "tv", "showepisode", "剧集", "电视剧集"}:
        return "episode"
    return None


def percent_from_ticks(position_ticks: Any, runtime_ticks: Any) -> Optional[float]:
    """按 Emby/Jellyfin 的 ticks 计算百分比。"""
    try:
        position = float(position_ticks)
        runtime = float(runtime_ticks)
    except (TypeError, ValueError):
        return None
    if runtime <= 0 or position < 0:
        return None
    return max(0.0, min(100.0, position / runtime * 100.0))


def parse_percent(value: Any) -> Optional[float]:
    """解析百分比并限制在 0 到 100。"""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:
        return None
    return max(0.0, min(100.0, number))


def token_matches(token: str, *, item_id: str = "", series_id: str = "",
                  title: str = "", series_name: str = "") -> bool:
    """判断一个配置项是否匹配当前媒体。

    支持普通标题、``id:<item_id>``、``series:<series_id>`` 三种写法。
    """
    token = str(token or "").strip()
    if not token:
        return False
    lower = token.casefold()
    if lower.startswith("id:"):
        return clean_text(item_id) == clean_text(token[3:])
    if lower.startswith("series:"):
        return clean_text(series_id) == clean_text(token[7:])
    wanted = clean_text(token)
    return wanted in {clean_text(title), clean_text(series_name)}


def matches_scope(scope: Any, include: Iterable[str], exclude: Iterable[str], *,
                  item_id: str = "", series_id: str = "", title: str = "",
                  series_name: str = "") -> bool:
    """判断媒体是否位于当前规则范围。"""
    fields = {
        "item_id": item_id,
        "series_id": series_id,
        "title": title,
        "series_name": series_name,
    }
    if any(token_matches(token, **fields) for token in exclude):
        return False
    if clean_text(scope) in {"all", "全部", ""}:
        return True
    return any(token_matches(token, **fields) for token in include)
