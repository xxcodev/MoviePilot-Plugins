"""Simulated Emby server. No external network calls."""
import json
import sys
from types import SimpleNamespace

sys.path.insert(0, "plugins.v3")
from autoremove import AutoRemove
from autoremove.manual import Action, Search, Selection


def episode(i, **fields):
    return {"Id": str(i), "Name": "第%d集" % i, "Type": "Episode", "SeriesId": "show",
            "SeriesName": "山海", "ParentIndexNumber": 1, "IndexNumber": i,
            "Path": f"/test/{i}.mkv", "MediaSources": [{}],
            "UserData": {"Played": True, "PlayCount": 1, "PlaybackPositionTicks": 0}, **fields}


class Fake:
    def __init__(self, **config):
        self.p = AutoRemove()
        self.config = {"enabled": True, "dry_run": False, **config}
        self.p.init_plugin(self.config)
        self.sel = Selection("TV", "u", "show")
        self.rows = [episode(1), episode(2)]
        self.sessions = []
        self.base = "http://emby.invalid"
        self.deleted = []
        self.delete_code = 204
        self.queries = []
        self.shows = {"show": {"Id": "show", "Name": "山海", "Type": "Series", "ProductionYear": 2026,
                               "ProviderIds": {"Tmdb": "123"}}}
        self.p._selected_services = lambda: {"TV": SimpleNamespace(type="emby"),
                                             "JF": SimpleNamespace(type="jellyfin")}
        self.p._server_connection = lambda _: (self.base, "fake-test-key", "emby")
        self.p._http_request = self.http

    def http(self, method, url, params, timeout):
        assert params.get("api_key") == "fake-test-key"
        assert url.startswith(self.base + "/emby/")
        if method == "DELETE":
            self.deleted.append(url)
            return self.delete_code, ""
        assert method == "GET"
        if url.endswith("/Users"):
            return 200, json.dumps([{"Id": "u", "Name": "Test", "Secret": "private"},
                                    {"Id": "other", "Name": "Test2", "Policy": {"IsDisabled": True}}])
        if url.endswith("/Sessions"):
            return 200, json.dumps(self.sessions)
        assert url.endswith("/Users/u/Items")
        self.queries.append(params)
        if params["IncludeItemTypes"] == "Series":
            sid = params.get("Ids", "show")
            rows = [self.shows[sid]] if sid in self.shows else []
        elif "Ids" in params:
            rows = [r for r in self.rows if r["Id"] == params["Ids"]]
        else:
            assert params["ParentId"] == "show" and params["Recursive"] == "true"
            rows = self.rows
        # Simulate a remote cap smaller than the requested page size.
        start = params.get("StartIndex", 0)
        return 200, json.dumps({"Items": rows[start:start+2], "TotalRecordCount": len(rows)})

    def preview(self):
        response = self.p.api_preview(self.sel)
        assert response["success"], response
        return response["data"]

    def run(self, plan, episode_id="1", mode=None):
        return self.p.api_execute(Action(plan["ticket"], episode_id, mode or plan["mode"]))


def test_admin_ui_reads_eligible_emby_server_and_scoped_users():
    f = Fake()
    assert f.p.api_status()["data"]["emby"] == ["TV"]
    assert f.p.api_users("TV")["data"] == [{"id": "u", "name": "Test"}]
    assert not f.p.api_users("JF")["success"]
    assert not f.p.api_users("x")["success"]
    assert not f.p.api_series(Search("TV", "../u"))["success"]
    assert f.p.api_series(Search("TV", "u", "山海"))["data"]["items"][0]["year"] == 2026
    assert f.queries[-1]["SearchTerm"] == "山海"
    assert not f.deleted


def test_only_played_and_safe_episodes_are_available():
    f = Fake(exclude_titles="id:4")
    f.rows += [episode(3, UserData={"Played": False, "PlayedPercentage": 100}), episode(4),
               episode(5, UserData={"Played": True, "PlaybackPositionTicks": 20}),
               episode(6, MediaSources=[{}, {}]), episode(7, Path=""), episode(8, UserData={}),
               episode(9, UserData={"Played": "true"}), episode(10, IndexNumberEnd=11),
               episode(11, UserData={"Played": True, "UserId": "another"}), episode(12, Path="/test/13.mkv"),
               episode(13), episode(14, IsFolder=True)]
    f.sessions = [{"NowPlayingItem": {"Id": "2"}}]
    plan = f.preview()
    assert plan["total"] == 14 and plan["unknown"] == 3
    assert [r["id"] for r in plan["rows"] if not r["reason"]] == ["1"]
    assert len(f.queries) == 8
    assert "/test/" not in json.dumps(plan) and "fake-test-key" not in json.dumps(plan)
    for eid in ["2", "3", "4", "8", "11", "14", "show", "../1"]:
        assert not f.run(plan, eid)["success"]
    assert not f.deleted


def test_explicit_selection_and_one_time_claim():
    f = Fake(scope="include", include_titles="其他", media_types=["movie"])
    f.p._pending = {"TV|1": {}, "TV|2": {}}
    plan = f.preview()
    assert f.run(plan)["data"]["status"] == "已执行"
    assert not f.run(plan)["success"]
    assert f.deleted == ["http://emby.invalid/emby/Items/1"]
    assert list(f.p._pending) == ["TV|2"]
    assert "S01E01" in f.p._history[-1]["title"]


def test_mode_and_enablement_cannot_be_overridden():
    f = Fake(dry_run=True)
    plan = f.preview()
    f.p._pending["TV|1"] = {}
    assert not f.run(plan, mode="delete")["success"]
    assert f.run(plan)["data"]["status"] == "预演"
    assert "TV|1" in f.p._pending and not f.deleted
    f = Fake(enabled=False)
    assert not f.run(f.preview())["success"] and not f.deleted


def test_stale_plan_or_spoofed_ticket_cannot_delete():
    for case in ["reconfigure", "stop", "timeout", "spoof"]:
        f = Fake()
        plan = f.preview()
        if case == "reconfigure":
            f.p.init_plugin(f.config)
        elif case == "stop":
            f.p.stop_service()
        elif case == "timeout":
            f.p._manual.previews[plan["ticket"]].expires = 0
        else:
            plan["ticket"] = "wrong"
        assert not f.run(plan)["success"] and not f.deleted


def test_recheck_playback_identity_and_protection():
    for change in [
        {"Type": "Series"}, {"SeriesId": "other"}, {"Path": "/other"}, {"Id": "other"},
        {"UserData": {"Played": False, "PlayCount": 1}},
        {"UserData": {"Played": True, "PlayCount": 2}}, {"MediaSources": [{}, {}]},
        {"ParentIndexNumber": 3}, {"IsFolder": True}, {"MediaSourceCount": 3}
    ]:
        f = Fake()
        plan = f.preview()
        f.rows[0].update(change)
        assert f.run(plan)["data"]["status"] == "已跳过" and not f.deleted
    for item in ["series:show", "山海", "第1集", "id:1"]:
        f = Fake(exclude_titles=item)
        assert not f.run(f.preview())["success"] and not f.deleted


def test_recheck_server_sessions_and_replay():
    for kind in ["session", "base", "malformed", "replay"]:
        f = Fake(media_types=[])
        plan = f.preview()
        if kind == "session":
            f.sessions = [{"nowPlayingItem": {"id": "1"}}]
        elif kind == "base":
            f.base = "http://another.invalid"
        elif kind == "malformed":
            f.sessions = {"error": True}
        else:
            f.p._handle_playback(server_name="TV", item_id="1", item_name="第1集", item_type="Episode",
                                 item_path="/test/1.mkv", series_id="show", series_name="山海", user_name="other",
                                 session_id="session", percentage=10, event_name="PlaybackStart", client="Web", raw={})
        assert f.run(plan)["data"]["status"] == "已跳过" and not f.deleted


def test_duplicate_previews_and_failure_do_not_cancel_other_tasks():
    f = Fake()
    a, b = f.preview(), f.preview()
    assert f.run(a)["data"]["status"] == "已执行"
    assert f.run(b)["data"]["status"] == "已跳过"
    assert len(f.deleted) == 1
    f.delete_code = 403
    f.p._pending["TV|2"] = {}
    assert f.run(a, "2")["data"]["status"] == "已跳过"
    assert "TV|2" in f.p._pending and "403" in f.p._history[-1]["reason"]


def test_untrusted_results_never_become_choices():
    for changes in [{"Type": "Season"}, {"Id": "../escape"}, {"Id": "2"}]:
        f = Fake()
        f.rows[0].update(changes)
        assert not f.p.api_preview(f.sel)["success"]
        assert not f.deleted


def test_no_server_credentials_in_failures():
    f = Fake()
    def fail(*args, **kwargs):
        raise RuntimeError("fake-test-key")
    f.p._http_request = fail
    result = f.p.api_users("TV")
    assert not result["success"] and "fake-test-key" not in str(result)


def merged(**config):
    f = Fake(**config)
    f.shows["second"] = {**f.shows["show"], "Id": "second", "ProviderIds": {"TMDB": 123}}
    f.rows = [episode(1, Path="/test/1.strm"), episode(2, SeriesId="second"),
              episode(3, SeriesId="second", UserData={"Played": False})]
    return f


def test_merged_series_matches_ids_and_item_types():
    f = merged()
    plan = f.preview()
    assert plan["total"] == 3 and plan["ignored"] == 0
    assert [(e["source"], e["format"]) for e in plan["rows"]] == [("show", "STRM"), ("second", "MKV")]
    assert [p["StartIndex"] for p in f.queries if "ParentId" in p] == [0, 2]
    assert f.run(plan, "2")["data"]["status"] == "已执行"
    assert f.deleted == ["http://emby.invalid/emby/Items/2"]


def test_foreign_unverified_groups_have_no_choices_but_do_not_block_valid_rows():
    for changes in [{"Name": "别的作品"}, {"ProviderIds": {}}, {"ProviderIds": {"Tmdb": "999"}},
                    {"ProviderIds": {"Tmdb": "123", "TVDB": "99"}}]:
        f = merged()
        f.shows["show"]["ProviderIds"]["Tvdb"] = "123"
        f.shows["second"].update(changes)
        f.rows.append(episode(4, SeriesId="unknown"))
        f.rows.append(episode(5, SeriesId=None))
        plan = f.preview()
        assert plan["ignored"] == 4 and plan["total"] == 1
        assert [e["id"] for e in plan["rows"]] == ["1"]
        assert not f.run(plan, "2")["success"] and not f.deleted


def test_merged_source_must_still_match_at_execution():
    for change in ["primary", "alternate", "episode"]:
        f = merged()
        plan = f.preview()
        if change == "episode":
            f.rows[1]["SeriesId"] = "show"
        else:
            f.shows["show" if change == "primary" else "second"]["ProviderIds"] = {"Tmdb": "404"}
        assert f.run(plan, "2")["data"]["status"] == "已跳过" and not f.deleted


def test_preserve_list_checks_both_series_ids():
    for rule in ("series:show", "series:second"):
        f = merged(exclude_titles=rule)
        plan = f.preview()
        assert plan["rows"][1]["reason"] == "永久保留"
        assert not f.run(plan, "2")["success"] and not f.deleted


def test_mixed_libraries_no_external_ids_still_preview_primary():
    f = merged(dry_run=True)
    f.shows["show"].pop("ProviderIds")
    f.rows[1]["Path"] = f.rows[0]["Path"]
    plan = f.preview()
    assert plan["total"] == 1 and plan["ignored"] == 2
    assert plan["rows"][0]["reason"] == "多集共用文件"
    assert not f.run(plan)["success"] and not f.deleted


def test_repeated_identical_rows_do_not_shift_pages_or_duplicate_choices():
    f = merged()
    f.rows.insert(1, f.rows[0].copy())
    plan = f.preview()
    assert [p["StartIndex"] for p in f.queries if "ParentId" in p] == [0, 2]
    assert plan["total"] == 3
    assert [e["id"] for e in plan["rows"]] == ["1", "2"]


def test_progress_is_per_source_and_not_a_continuous_play_count():
    f = merged()
    f.rows.extend([episode(205, SeriesId="second"),episode(206, SeriesId="second",UserData={"Played":False})])
    result = f.p.api_sources(f.sel)["data"]
    assert [(s["id"],s["count"],s["played"],s["highest"]) for s in result["sources"]] == [
        ("show",1,1,"S01E01"),("second",4,2,"S01E205")]
    assert "/test/" not in str(result) and not f.p._manual.previews and not f.deleted


def test_location_requests_are_scoped_and_deduplicate_directories():
    from autoremove.manual import LocationRequest
    f = merged()
    request = LocationRequest("TV", "u", "show", "second")
    assert f.p.api_locations(request)["data"]["items"] == [{"label":"资源库视频","path":"/test"}]
    request.episode = "1"
    assert not f.p.api_locations(request)["success"]
    request.episode = "2"
    assert f.p.api_locations(request)["data"]["items"][0]["path"] == "/test/2.mkv"
    f.shows["second"]["ProviderIds"] = {}
    assert not f.p.api_locations(request)["success"] and not f.deleted
