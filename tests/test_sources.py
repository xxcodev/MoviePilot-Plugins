"""Use real temporary inodes with a simulated Emby DELETE."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote
from unittest.mock import patch

from test_manual import Fake, episode


def setup(tmp, cloud=False, preview=False):
    base = Path(tmp).resolve()
    download, library, mount = [base / s for s in ("下载", "资源库", "NetDisk/夸克网盘/MediaLibrary")]
    for folder in (download, library, mount):
        folder.mkdir(parents=True)
    prefix = "http://openlist.invalid:5244/d/夸克网盘/MediaLibrary"
    f = Fake(servers=["TV"], sync_sources=True, dry_run=preview, delay_minutes=0,
             source_maps=f"/media|{library}|{download}", openlist_prefix=prefix, openlist_mount=str(mount))
    raw = download / ("原名.strm" if cloud else "原名.mkv")
    video = mount / "原名.mkv"
    video.write_bytes(b"video")
    url = "http://openlist.invalid:5244/d/" + quote("/夸克网盘/MediaLibrary/原名.mkv", safe="") + "?sign=secret"
    raw.write_text(url if cloud else "local")
    link = library / ("S01E01" + raw.suffix)
    os.link(raw, link)
    f.rows = [episode(1, Path="/media/" + link.name)]
    def http(method, url, params, timeout):
        if url.endswith("/emby/Items"):
            return 200, json.dumps({"Items": f.rows})
        if method == "DELETE" and f.delete_code == 204:
            link.unlink()
        return f.http(method, url, params, timeout)
    f.p._http_request = http
    return f, link, raw, video


def test_renamed_hardlinks_and_encoded_openlist_delete():
    for cloud in (True, False):
        with TemporaryDirectory() as tmp:
            f, link, raw, video = setup(tmp, cloud)
            plan = f.preview()
            assert plan["rows"][0]["targets"] == ([str(video)] if cloud else []) + [str(raw)], plan
            assert "secret" not in str(plan)
            assert f.run(plan)["data"]["status"] == "已执行"
            assert not link.exists() and not raw.exists() and video.exists() != cloud


def test_no_source_deletion_on_preview_http_failure_or_library_retained():
    for scenario in ("preview", "failure", "retained", "denied"):
        with TemporaryDirectory() as tmp:
            f, link, raw, video = setup(tmp, True, scenario == "preview")
            if scenario == "failure":
                f.delete_code = 403
            if scenario == "retained":
                f.p._http_request = f.http
            plan = f.preview()
            unlink = os.unlink
            def remove(name, **kwargs):
                if scenario == "denied" and name == video.name:
                    raise PermissionError()
                return unlink(name, **kwargs)
            with patch("os.unlink", remove):
                result = f.run(plan)["data"]
            assert result["status"] == {"preview":"预演", "failure":"已跳过"}.get(scenario, "部分完成"), result
            assert raw.exists() and video.exists()
            assert link.exists() == (scenario != "denied")
            assert "secret" not in str(result)


def test_unsafe_or_ambiguous_sources_are_not_selectable():
    for case in ("extra", "symlink", "outside", "host", "traversal", "wrong", "parent", "server", "multi"):
        with TemporaryDirectory() as tmp:
            f, link, raw, video = setup(tmp, True)
            if case == "extra":
                os.link(raw, raw.with_suffix(".other"))
            elif case == "symlink":
                video.unlink()
                video.symlink_to(link)
            elif case == "outside":
                f.rows[0]["Path"] = "/media2/" + link.name
            elif case == "host":
                raw.write_text(raw.read_text().replace(".invalid", ".invalid.evil"))
            elif case == "traversal":
                raw.write_text(raw.read_text().replace("MediaLibrary", "MediaLibrary%2F..%2FMediaLibrary"))
            elif case == "wrong":
                raw.rename(raw.with_name("other.strm"))
            elif case == "parent":
                folder = video.parent.rename(video.parent.with_name("other"))
                video.parent.symlink_to(folder)
            elif case == "server":
                f.p._config["servers"] = []
            elif case == "multi":
                f.p._config["source_maps"] += "\n" + f.p._config["source_maps"]
            plan = f.preview()
            assert plan["rows"][0]["reason"] and not f.run(plan)["success"], case
            assert not f.deleted


def test_recheck_replaced_sources_before_delete():
    for cloud in (False, True):
        with TemporaryDirectory() as tmp:
            f, link, raw, video = setup(tmp, cloud)
            plan = f.preview()
            (video if cloud else raw).write_bytes(b"changed content")
            assert f.run(plan)["data"]["status"] == "已跳过"
            assert not f.deleted and raw.exists() and video.exists()


def test_pending_persist_preview_and_recheck():
    for scenario in ("preview", "changed", "delete"):
        with TemporaryDirectory() as tmp:
            f, link, raw, video = setup(tmp, True, scenario == "preview")
            p = f.p
            task = p._task_from_item("TV", "1", {"path": f.rows[0]["Path"], "type":"episode"}, "u", 98)
            p._schedule_pending_locked(task)
            p._persist()
            p.init_plugin(f.config)
            assert p.api_status()["data"]["queue"][0]["targets"] == [str(video), str(raw)]
            if scenario == "changed":
                raw.write_text("different")
            p._process_pending(task["delete_at"] + 1, {"TV"})
            assert not p._pending
            assert p._history[-1]["status"] == {"preview":"预演","changed":"已跳过","delete":"已执行"}[scenario], p._history
            assert all(path.exists() == (scenario != "delete") for path in (raw, link, video))


def test_shared_pointer_detected_even_when_created_after_preview():
    with TemporaryDirectory() as tmp:
        f, link, raw, video = setup(tmp, True)
        plan = f.preview()
        raw.with_name("第二集.strm").write_text(raw.read_text().split("?")[0])
        assert f.run(plan)["data"]["status"] == "已跳过"
        assert f.preview()["rows"][0]["reason"] == "网盘源文件未被唯一引用"
        assert not f.deleted and link.exists() and raw.exists() and video.exists()


def test_server_time_replacement_stops_followup_and_preserves_pointer():
    with TemporaryDirectory() as tmp:
        f, link, raw, video = setup(tmp, True)
        http = f.p._http_request
        def replace(method, *args, **kwargs):
            if method == "DELETE":
                video.write_bytes(b"new content")
            return http(method, *args, **kwargs)
        f.p._http_request = replace
        result = f.run(f.preview())["data"]
        assert result["status"] == "部分完成" and str(video) in result["reason"]
        assert not link.exists() and raw.exists() and video.read_bytes() == b"new content"


def test_two_column_mapping_nested_plain_url_and_appended_extension():
    with TemporaryDirectory() as tmp:
        f, link, raw, video = setup(tmp, True)
        f.p._config["source_maps"] = f"{link.parent}|{raw.parent}"
        f.rows[0]["Path"] = str(link)
        for folder in [raw.parent, video.parent]:
            (folder / "大明王朝").mkdir()
        raw = raw.rename(raw.parent / "大明王朝/01.mkv.strm")
        video = video.rename(video.parent / "大明王朝/01.mkv")
        raw.write_text(f.p._config["openlist_prefix"] + "/大明王朝/01.mkv")
        plan = f.preview()
        assert plan["rows"][0]["targets"] == [str(video), str(raw)]
        assert f.run(plan)["data"]["status"] == "已执行"
        assert not link.exists() and not raw.exists() and not video.exists()


def test_location_view_is_read_only_even_without_sync_or_write_access():
    from autoremove.manual import LocationRequest
    for cloud in (True, False):
        with TemporaryDirectory() as tmp:
            f, link, raw, video = setup(tmp, cloud)
            f.p.init_plugin({**f.config, "sync_sources":False})
            request = LocationRequest("TV", "u", "show", "show")
            with patch("os.access", return_value=False), patch("os.unlink") as unlink:
                dirs = f.p.api_locations(request)["data"]
                assert not dirs["warnings"], dirs
                assert not any("secret" in item["path"] for item in dirs["items"])
                assert [item["path"] for item in dirs["items"]] == [
                    "/media",str(link.parent),str(raw.parent)] + ([str(video.parent)] if cloud else [])
                request.episode = "1"
                files = f.p.api_locations(request)["data"]
                assert [item["path"] for item in files["items"]] == [
                    f.rows[0]["Path"],str(link),str(raw)] + ([str(video)] if cloud else [])
                unlink.assert_not_called()
            assert not f.p._manual.previews and not f.deleted and not f.p._history
            assert link.exists() and raw.exists() and video.exists()


def test_locations_preserve_strm_on_unavailable_cloud_and_hide_secrets():
    from autoremove.manual import LocationRequest
    with TemporaryDirectory() as tmp:
        f, link, raw, video = setup(tmp, True)
        req = LocationRequest("TV", "u", "show", "show", "1")
        video.unlink()
        result = f.p.api_locations(req)["data"]
        assert result["items"][-1]["path"] == str(raw) and result["warnings"]
        assert "secret" not in str(result)
        f.rows[0]["Path"] = "https://host.invalid/d/1.mkv?sign=secret"
        result = f.p.api_locations(req)["data"]
        assert not result["items"] and "secret" not in str(result)
        assert not f.deleted
