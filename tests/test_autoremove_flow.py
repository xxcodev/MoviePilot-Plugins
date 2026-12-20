import sys


sys.path.insert(0, "plugins.v3")
from autoremove import AutoRemove  # noqa: E402


def test_episode_webhook_uses_episode_id_and_replay_cancels():
    plugin = AutoRemove()
    plugin.init_plugin({
        "enabled": True,
        "watch_percent": 90,
        "delay_minutes": 10,
        "scope": "all",
    })
    raw = {
        "Item": {
            "Id": "episode-1",
            "Type": "Episode",
            "Name": "第一集",
            "SeriesId": "series-1",
            "SeriesName": "示例剧",
            "Path": "/media/episode-1.mkv",
        }
    }
    plugin._handle_playback(
        server_name="emby", item_id="series-1", item_name="示例剧 S01E01 第一集",
        item_type="TV", item_path="", series_id="series-1", series_name="示例剧",
        user_name="alice", session_id="session-1", percentage=95,
        event_name="PlaybackStart", client="Web", raw=raw,
    )
    plugin._handle_playback(
        server_name="emby", item_id="series-1", item_name="示例剧 S01E01 第一集",
        item_type="TV", item_path="", series_id="series-1", series_name="示例剧",
        user_name="alice", session_id="session-1", percentage=95,
        event_name="PlaybackStop", client="Web", raw=raw,
    )
    assert "emby|episode-1" in plugin._pending
    assert plugin._pending["emby|episode-1"]["path"] == "/media/episode-1.mkv"

    plugin._handle_playback(
        server_name="emby", item_id="series-1", item_name="示例剧 S01E01 第一集",
        item_type="TV", item_path="", series_id="series-1", series_name="示例剧",
        user_name="alice", session_id="session-2", percentage=5,
        event_name="PlaybackStart", client="Web", raw=raw,
    )
    assert "emby|episode-1" not in plugin._pending


def test_jellyfin_series_scope_reads_flattened_series_name():
    plugin = AutoRemove()
    plugin.init_plugin({
        "enabled": True,
        "watch_percent": 80,
        "delay_minutes": 1,
        "scope": "include",
        "include_titles": "目标剧",
    })
    raw = {
        "ItemId": "episode-2",
        "ItemType": "Episode",
        "Name": "第二集",
        "SeriesId": "series-2",
        "SeriesName": "目标剧",
        "Path": "/media/episode-2.mkv",
    }
    plugin._handle_playback(
        server_name="jellyfin", item_id="episode-2", item_name="目标剧 S01E02 第二集",
        item_type="TV", item_path="/media/episode-2.mkv", series_id="", series_name="",
        user_name="bob", session_id="session-2", percentage=85,
        event_name="PlaybackStop", client="Web", raw=raw,
    )
    assert "jellyfin|episode-2" in plugin._pending


def test_movie_scope_accepts_raw_title_without_emby_year_suffix():
    plugin = AutoRemove()
    plugin.init_plugin({
        "enabled": True,
        "watch_percent": 80,
        "delay_minutes": 1,
        "scope": "include",
        "include_titles": "目标电影",
    })
    raw = {
        "Item": {
            "Id": "movie-1",
            "Type": "Movie",
            "Name": "目标电影",
            "ProductionYear": 2024,
            "Path": "/media/movie-1.mkv",
        }
    }
    plugin._handle_playback(
        server_name="emby", item_id="movie-1", item_name="目标电影 (2024)",
        item_type="MOV", item_path="/media/movie-1.mkv", series_id="", series_name="",
        user_name="alice", session_id="session-3", percentage=85,
        event_name="PlaybackStop", client="Web", raw=raw,
    )
    assert "emby|movie-1" in plugin._pending


def test_series_container_is_never_deleted():
    plugin = AutoRemove()
    plugin.init_plugin({"enabled": True, "scope": "all"})
    plugin._handle_playback(
        server_name="jellyfin", item_id="series-3", item_name="整部剧",
        item_type="TV", item_path="/media/show", series_id="series-3", series_name="整部剧",
        user_name="alice", session_id="session-4", percentage=99,
        event_name="PlaybackStop", client="Web",
        raw={"ItemId": "series-3", "ItemType": "Series", "Name": "整部剧"},
    )
    assert not plugin._pending


def _queued(preview=False):
    plugin = AutoRemove()
    plugin.init_plugin({"enabled": True, "dry_run": preview, "delay_minutes": 0})
    task = plugin._task_from_item("tv", "123", {"type":"episode","path":"/shows/1.mkv","title":"One"}, "u", 91)
    plugin._schedule_pending_locked(task)
    plugin._persist()
    plugin._selected_services = lambda: {"tv": object()}
    plugin._server_connection = lambda _: ("http://test.invalid", "test", "emby")
    plugin._request_sessions = lambda _: []
    return plugin


def test_preview_expiry_and_mode_switch_do_not_delete():
    p = _queued(True)
    p._poll()
    assert not p._pending and p._history[-1]["status"] == "预演"
    p = _queued(True)
    p.init_plugin({"enabled":True,"dry_run":False,"delay_minutes":0})
    assert not p._pending


def test_failed_poll_does_not_delete():
    p = _queued()
    p._request_sessions = lambda _: 1 / 0
    p._poll()
    assert "tv|123" in p._pending


def test_verify_single_episode_and_never_unlink_local_file():
    import json
    from unittest.mock import Mock, patch
    for change in ({"Type":"Series"}, {"Path":"/new.mkv"}, {"MediaSources":[{},{}]}, {"Id":"555"}, {}):
        p = _queued()
        item = {"Type":"Episode", "Path":"/shows/1.mkv", "Id":"123", **change}
        p._http_request = Mock(side_effect=[(200,json.dumps({"Items":[item]})), (204,"")])
        with patch("pathlib.Path.unlink") as unlink:
            p._poll()
            unlink.assert_not_called()
        assert p._http_request.call_count == (1 if change else 2)
        if not change:
            assert p._http_request.call_args.args[:2] == ("DELETE", "http://test.invalid/emby/Items/123")
            assert p._history[-1]["status"] == "已执行"


def test_replay_or_manual_cancel_during_validation():
    import json
    for manual in [True, False]:
        p = _queued()
        def check(method, *args, **kwargs):
            assert method == "GET"
            if manual:
                p.api_cancel({"key":"tv|123"})
            else:
                p._request_sessions = lambda _: [{"NowPlayingItem":{"Id":"123"}}]
            return 200, json.dumps({"Items":[{"Type":"Episode","Path":"/shows/1.mkv","Id":"123"}]})
        p._http_request = check
        p._poll()
        assert not p._pending and p._history[-1]["status"] == "cancelled"


def test_exclude_precedence_for_both_titles():
    p = AutoRemove()
    for title in ["Film", "Film (2020)"]:
        p.init_plugin({"enabled":True,"exclude_titles":title})
        assert not p._matches(item_id="1",item={"title":"Film (2020)", "raw_title":"Film"})
