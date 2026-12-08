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
    data, warnings, outdated = core.load_sticker_data()
    assert len(data.stickers) == 291 and not warnings and outdated is None
    assert data.schema_version == (3, 3, 0) and data.schema_text == "3.3"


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
    data, warnings, _ = core.load_sticker_data()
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
    data, _, _ = core.load_sticker_data()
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
    data, _, _ = core.load_sticker_data()
    st = core.FilterState()
    st.priority_only, st.hive_color = True, "red"
    red = [s for s in data.stickers if st.accepts(s, data)]
    assert red and all(s["hive_priority"]["red"] is True for s in red)


def test_old_external_schema_uses_newer_bundled(tmp_path, monkeypatch):
    ext, bundled = tmp_path / "ext", tmp_path / "bundled"
    write_data(ext, [sticker("old")], meta={"schema_version": 2})
    write_data(bundled, [sticker("new")], meta={"schema_version": 3})
    monkeypatch.setattr(core, "external_data_dir", lambda: ext)
    monkeypatch.setattr(core, "bundled_data_dir", lambda: bundled)
    data, warnings, outdated = core.load_sticker_data()
    assert data.dir == bundled and not warnings
    assert outdated is not None and outdated.old_version == "2" and outdated.new_version == "3"


def test_current_external_schema_wins(tmp_path, monkeypatch):
    ext, bundled = tmp_path / "ext", tmp_path / "bundled"
    write_data(ext, [sticker("edited")], meta={"schema_version": 3})
    write_data(bundled, [sticker("new")], meta={"schema_version": 3})
    monkeypatch.setattr(core, "external_data_dir", lambda: ext)
    monkeypatch.setattr(core, "bundled_data_dir", lambda: bundled)
    data, _, outdated = core.load_sticker_data()
    assert data.dir == ext and outdated is None


def test_derived_priority_rule():
    s = sticker("d", hive_priority={"red": True, "blue": True, "white": False},
                hive_priority_source={"red": "derived", "blue": "community sheet", "white": "derived"},
                hive_priority_derived={"red": True, "blue": False, "white": True})
    assert core.is_priority(s, "red") and not core.is_priority(s, "red", include_derived=False)
    assert core.is_priority(s, "blue", include_derived=False)
    assert core.priority_colours(s, include_derived=False) == ["blue"]
    assert core.priority_source_label(s, "red") == "Derived"
    assert core.priority_source_label(s, "blue") == "Community"
    st = core.FilterState()
    st.priority_only, st.hive_color, st.include_derived = True, "red", False
    data_stub = type("D", (), {"search_text": {}})()
    assert not st.accepts(s, data_stub)
    st.include_derived = True
    assert st.accepts(s, data_stub)


def test_easiest_method_fallbacks():
    assert core.easiest_method_text(sticker("a", easiest_method="Buy it")) == "Buy it"
    assert core.easiest_method_text(sticker("b", easiest_method=None, obtain_summary="Trade only")) == "Trade only"
    s = sticker("c", easiest_method=None, obtain_methods=[{"method": "Old event", "availability": "ended"}])
    assert core.easiest_method_text(s) == "Old event (ended)"
    assert core.source_status(s) == "ended"
    assert core.easiest_method_text(sticker("d")) == "No source listed"


def test_secret_stickers_shown_by_default(tmp_path):
    data, _, _ = core.load_sticker_data()
    st = core.FilterState()
    shown = {s["id"] for s in data.stickers if st.accepts(s, data)}
    assert {"play_button", "gamer_chat_icon"} <= shown
    assert core.Settings(tmp_path / "settings.json").show_secret is True


def test_settings_flags_default_on(tmp_path):
    s = core.Settings(tmp_path / "settings.json")
    assert s.include_derived and s.check_updates and s.skipped_version == ""
    s.include_derived = False
    s.skipped_version = "9.9.9"
    s2 = core.Settings(tmp_path / "settings.json")
    assert s2.include_derived is False and s2.skipped_version == "9.9.9" and s2.check_updates


def test_schema_version_is_lenient(tmp_path, monkeypatch):
    assert core.parse_schema_version(3) == (3, 0, 0)
    assert core.parse_schema_version("3.3") == (3, 3, 0)
    assert core.parse_schema_version(3.1) == (3, 1, 0)
    assert core.parse_schema_version("v3.1") == (3, 1, 0)
    assert core.parse_schema_version(None) == (0, 0, 0)
    assert core.parse_schema_version("weird") == (0, 0, 0)
    assert core.parse_schema_version("3.3") > core.parse_schema_version(3)
    ext, bundled = tmp_path / "ext", tmp_path / "bundled"
    write_data(ext, [sticker("old")], meta={"schema_version": 3})
    write_data(bundled, [sticker("new")], meta={"schema_version": "3.3"})
    monkeypatch.setattr(core, "external_data_dir", lambda: ext)
    monkeypatch.setattr(core, "bundled_data_dir", lambda: bundled)
    data, _, outdated = core.load_sticker_data()
    assert data.dir == bundled and outdated.old_version == "3" and outdated.new_version == "3.3"


def test_playstyle_label_counts_as_estimate():
    s = sticker("p", hive_priority={"red": True, "blue": True, "white": True},
                hive_priority_source={"red": "playstyle review", "blue": "community sheet", "white": "derived"})
    assert core.priority_source_label(s, "red") == "Playstyle"
    assert core.priority_source_label(s, "blue") == "Community"
    assert core.priority_source_label(s, "white") == "Derived"
    assert core.priority_colours(s, include_derived=False) == ["blue"]


def test_progress_totals_include_secret():
    data, _, _ = core.load_sticker_data()
    stacked = {"play_button"}
    rows, done, total = core.progress_totals(data, stacked.__contains__, include_secret=True)
    hive = next(r for r in rows if r.category == "hive_sticker")
    assert (hive.done, hive.total, hive.secret_done, hive.secret_total) == (1, 261, 1, 2)
    assert (done, total) == (1, 291)
    rows, done, total = core.progress_totals(data, stacked.__contains__, include_secret=False)
    hive = next(r for r in rows if r.category == "hive_sticker")
    assert (hive.total, done, total) == (259, 0, 289)


def test_utf8_bom_files_load(tmp_path):
    (tmp_path / "stickers.json").write_text(json.dumps({"stickers": [sticker("a")]}), encoding="utf-8-sig")
    assert core.StickerData(tmp_path / "stickers.json").by_id["a"]
    (tmp_path / "progress.json").write_text(json.dumps({"stacked": {"a": True}}), encoding="utf-8-sig")
    p = core.ProgressStore(tmp_path / "progress.json")
    p.load_or_seed(None)
    assert p.is_stacked("a")
