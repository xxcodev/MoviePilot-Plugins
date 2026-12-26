"""MoviePilot V3 插件路由的公开响应模型。仅在宿主中导入。"""
from typing import List, Optional

from typing_extensions import NotRequired, TypedDict
from app import schemas


class User(TypedDict):
    id: str
    name: str


class Series(User):
    year: Optional[int]


class Catalog(TypedDict):
    items: List[Series]
    total: Optional[int]
    more: bool


class Source(TypedDict):
    id: str
    count: int
    formats: List[str]
    year: Optional[int]
    played: int
    highest: str


class Inventory(TypedDict):
    title: str
    sources: List[Source]


class Location(TypedDict):
    label: str
    path: str


class Locations(TypedDict):
    items: List[Location]
    warnings: List[str]


class Episode(User):
    library: str
    targets: List[str]
    source: str
    format: str
    code: str
    season: Optional[int]
    date: str
    reason: str


class Plan(TypedDict):
    ticket: str
    mode: str
    title: str
    rows: List[Episode]
    total: int
    unknown: int
    ignored: int
    sources: List[Source]


class Result(TypedDict):
    status: str
    reason: str


class Record(Result):
    time: str
    item_id: str
    title: str
    server: str


class Task(TypedDict):
    targets: List[str]
    key: str
    title: str
    server: str
    percent: float
    due: str


class Status(TypedDict):
    enabled: bool
    summary: str
    active: int
    pending: int
    history: int
    servers: List[str]
    dry_run: bool


class Server(TypedDict):
    value: str
    title: str


class Detail(Status):
    options: List[Server]
    emby: List[str]
    last_check: str
    percent: int
    delay: int
    queue: List[Task]
    records: List[Record]


class Connection(TypedDict):
    server: str
    success: bool
    sessions: NotRequired[int]
    error: NotRequired[str]


MODELS = {
    "/emby/users": schemas.Response[List[User]],
    "/emby/series": schemas.Response[Catalog],
    "/emby/sources": schemas.Response[Inventory],
    "/emby/locations": schemas.Response[Locations],
    "/emby/preview": schemas.Response[Plan],
    "/emby/execute": schemas.Response[Result],
    "/status": schemas.Response[Detail],
    "/run": schemas.Response[Status],
    "/test": schemas.Response[List[Connection]],
    "/cancel": schemas.Response[None],
    "/history/clear": schemas.Response[None],
}
