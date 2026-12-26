"""Optional HTTP contract test. Requires FastAPI and httpx, no MoviePilot or NAS."""
import sys
from types import ModuleType, SimpleNamespace
from typing import Generic, Optional, TypeVar

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel
from test_manual import Fake
import autoremove

T = TypeVar("T")


class Response(BaseModel, Generic[T]):
    success: bool
    message: str
    data: Optional[T]


def main():
    principal = SimpleNamespace(super_user=False)
    sys.modules["app"] = ModuleType("app")
    sys.modules["app"].schemas = SimpleNamespace(Response=Response)
    sys.modules["app.sdk"] = ModuleType("app.sdk")
    sys.modules["app.sdk.security"] = SimpleNamespace(verify_token=lambda: principal)
    autoremove._PluginBase.__module__ = "app.sdk.plugin"
    app = FastAPI()
    fake = Fake(dry_run=True)
    for spec in fake.p.get_api():
        assert spec.pop("auth") == "bear"
        app.add_api_route(**spec)
    assert len(app.openapi()["paths"]) == 11
    with TestClient(app) as c:
        assert c.get("/status").status_code == 403
        assert c.post("/emby/execute", json={}).status_code == 403
        for route in ("sources", "locations"):
            assert c.post("/emby/" + route, json={}).status_code == 403
        principal.super_user = True
        assert c.get("/status").json()["data"]["emby"] == ["TV"]
        assert c.get("/emby/users?server=TV").json()["data"][0]["id"] == "u"
        body = {"server": "TV", "user": "u"}
        series = c.post("/emby/series", json=body).json()["data"]["items"][0]["id"]
        sel = {**body, "series": series}
        sources = c.post("/emby/sources", json=sel).json()["data"]["sources"]
        assert sources[0]["played"] == 2 and sources[0]["highest"] == "S01E02"
        dirs = c.post("/emby/locations", json={**sel, "source":series}).json()["data"]
        assert [item["path"] for item in dirs["items"]] == ["/test"]
        plan = c.post("/emby/preview", json={**body, "series": series}).json()["data"]
        assert c.post("/emby/execute", json={}).status_code == 422
        result = c.post("/emby/execute", json={"ticket": plan["ticket"], "episode": "1", "mode": "preview"})
        assert result.json()["data"]["status"] == "预演" and not fake.deleted
        assert c.get("/status").json()["data"]["records"][0]["status"] == "预演"
        assert not c.post("/cancel", json={"key":"missing"}).json()["success"]
    print("11 routes, admin check and Emby preview flow OK")


if __name__ == "__main__":
    main()
