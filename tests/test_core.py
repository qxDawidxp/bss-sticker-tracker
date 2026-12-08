"""Tests for the Qt-free core logic (data loading, priority, progress, settings)."""

import json

import pytest

from bss_sticker_tracker import core


def write_data(folder, stickers, meta=None):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "stickers.json").write_text(json.dumps({"meta": meta or {}, "stickers": stickers}), encoding="utf-8")


def sticker(sid, **kw):
    base = {"id": sid, "name": sid.title(), "category": "hive_sticker", "difficulty_rank": 1}
    base.update(kw)
    return base


def test_loads_real_data():
    data, warnings = core.load_sticker_data()
    assert len(data.stickers) == 291 and not warnings
    assert data.meta.get("schema_version") == 2


def test_tolerates_extra_and_missing_fields(tmp_path):
    write_data(tmp_path, [{"id": "a", "brand_new_field": 1}, sticker("b")])
    data = core.StickerData(tmp_path / "stickers.json")
    assert [s["id"] for s in data.stickers] == ["a", "b"]
    assert core.txt(data.by_id["a"].get("flavor_text")) == "unknown"


def test_malformed_external_falls_back_to_bundled(tmp_path, monkeypatch):
    ext, bundled = tmp_path / "ext", tmp_path / "bundled"
    ext.mkdir()
    (ext / "stickers.json").write_text("{ not json", encoding="utf-8")
    write_data(bundled, [sticker("x")])
    monkeypatch.setattr(core, "external_data_dir", lambda: ext)
    monkeypatch.setattr(core, "bundled_data_dir", lambda: bundled)
    data, warnings = core.load_sticker_data()
    assert data.dir == bundled and len(warnings) == 1 and "not valid JSON" in warnings[0]


def test_no_usable_data_raises(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "external_data_dir", lambda: tmp_path / "a")
    monkeypatch.setattr(core, "bundled_data_dir", lambda: tmp_path / "b")
    with pytest.raises(core.DataError):
        core.load_sticker_data()


def test_priority_null_is_no_data():
    s = sticker("s", hive_priority={"red": True, "blue": None, "white": False},
                hive_priority_level={"red": "Highest", "blue": None, "white": "Low"})
    assert core.is_priority(s, "red") and not core.is_priority(s, "blue")
    assert core.is_priority(s, "all")
    assert core.priority_status_text(s, "blue") == "No data for this hive colour"
    assert core.priority_status_text(s, "white") == "Not a top priority (rated Low)"
    assert core.priority_status_text(s, "red") == "Priority (rated Highest)"


def test_priority_first_sort():
    a = sticker("a", difficulty_rank=1, hive_priority={"red": False})
    b = sticker("b", difficulty_rank=5, hive_priority={"red": True})
    assert sorted([a, b], key=lambda s: core.key_priority_first(s, "red"))[0]["id"] == "b"
    assert sorted([a, b], key=core.key_difficulty)[0]["id"] == "a"


def test_pretty_stat():
    assert core.pretty_stat("capacity_pct") == "Capacity %"
    assert core.pretty_stat("instant_bgp_conversion") == "Instant BGP Conversion"
    assert core.pretty_stat(None) == "unknown"


def test_progress_roundtrip_and_import(tmp_path):
    p = core.ProgressStore(tmp_path / "progress.json")
    p.set("a", True)
    saved = json.loads((tmp_path / "progress.json").read_text(encoding="utf-8"))
    assert saved["version"] == 1 and saved["stacked"] == {"a": True} and "updated" in saved
    assert p.apply_import({"a", "b"}, replace=False) == 1 and p.count() == 2
    assert p.apply_import({"c"}, replace=True) == 1 and set(p.stacked) == {"c"}
    assert core.ProgressStore.parse({"stacked_ids": ["x"]}) == {"x": True}
    with pytest.raises(ValueError):
        core.ProgressStore.parse({"something": 1})


def test_first_run_seeds_empty_progress(tmp_path):
    data, _ = core.load_sticker_data()
    p = core.ProgressStore(tmp_path / "progress.json")
    p.load_or_seed(data)
    assert p.count() == 0 and (tmp_path / "progress.json").is_file()


def test_settings_hive_colour(tmp_path):
    s = core.Settings(tmp_path / "settings.json")
    assert s.hive_color is None
    s.hive_color = "blue"
    s.hive_color = "purple"  # ignored
    saved = json.loads((tmp_path / "settings.json").read_text(encoding="utf-8"))
    assert saved["hive_color"] == "blue" and saved["version"] == 1


def test_filter_priority_only():
    data, _ = core.load_sticker_data()
    st = core.FilterState()
    st.priority_only, st.hive_color = True, "red"
    red = [s for s in data.stickers if st.accepts(s, data)]
    assert red and all(s["hive_priority"]["red"] is True for s in red)
