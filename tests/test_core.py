import importlib.util
from pathlib import Path


CORE = Path(__file__).parents[1] / "plugins.v3" / "autoremove" / "core.py"
spec = importlib.util.spec_from_file_location("autoremove_core", CORE)
core = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(core)


def test_percent_from_ticks():
    assert core.percent_from_ticks(50, 100) == 50
    assert core.percent_from_ticks(200, 100) == 100
    assert core.percent_from_ticks(1, 0) is None


def test_media_kind():
    assert core.media_kind("Movie") == "movie"
    assert core.media_kind("Episode") == "episode"
    assert core.media_kind("Series") is None


def test_matches_scope_by_series_title_and_id():
    assert core.matches_scope("include", ["The Office"], [], series_name="The Office")
    assert core.matches_scope("include", ["series:abc"], [], series_id="abc")
    assert core.matches_scope("all", [], ["id:xyz"], item_id="xyz") is False
    assert core.matches_scope("include", ["Movie"], [], title="Other") is False
