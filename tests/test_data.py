"""Smoke tests for the bundled data. Run with: python -m pytest tests -q"""

import json
from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture(scope="module")
def stickers_json():
    return json.loads((DATA / "stickers.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def stickers(stickers_json):
    return stickers_json["stickers"]


def test_json_loads(stickers_json):
    assert isinstance(stickers_json.get("meta"), dict)
    assert isinstance(stickers_json.get("stickers"), list)


def test_entry_count(stickers):
    assert len(stickers) == 291


def test_unique_ids(stickers):
    ids = [s["id"] for s in stickers]
    assert len(ids) == len(set(ids))


def test_every_icon_exists(stickers):
    missing = [s["icon_file"] for s in stickers if not (DATA / s["icon_file"]).is_file()]
    assert not missing, f"missing icons: {missing[:10]}"


def test_tiers_in_range(stickers):
    assert all(s["difficulty_tier"] in range(1, 7) for s in stickers)


COLOURS = ("red", "blue", "white")
LEVELS = {"Highest", "High", "In Between", "Low", "Lowest", "Not Helpful", "Optional"}
PRIORITY_SOURCES = {"community sheet", "community sheet note", "HeroBSS stat list", "playstyle review", "derived"}
ESTIMATES = {"playstyle review", "derived"}
SOURCE_STATUSES = {"available", "seasonal", "ended", "exclusive"}


def test_schema_version(stickers_json):
    assert str(stickers_json["meta"]["schema_version"]) == "3.3"
    assert stickers_json["meta"]["generated"] == "2026-12-09"


def test_every_sticker_has_a_source(stickers):
    for s in stickers:
        assert isinstance(s["obtain_methods"], list) and s["obtain_methods"], s["id"]
        assert isinstance(s["easiest_method"], str) and s["easiest_method"].strip(), s["id"]
        assert isinstance(s["obtain_summary"], str) and s["obtain_summary"].strip(), s["id"]
        assert s["source_status"] in SOURCE_STATUSES, s["id"]
        assert isinstance(s["easiest_method_available"], bool), s["id"]


def test_source_status_counts(stickers):
    counts = {k: sum(1 for s in stickers if s["source_status"] == k) for k in SOURCE_STATUSES}
    assert counts == {"available": 266, "seasonal": 11, "ended": 12, "exclusive": 2}


def test_hive_priority_complete(stickers):
    for s in stickers:
        for c in COLOURS:
            assert isinstance(s["hive_priority"][c], bool), (s["id"], c)
            assert s["hive_priority_level"][c] in LEVELS, (s["id"], c)
            assert s["hive_priority_source"][c] in PRIORITY_SOURCES, (s["id"], c)
            assert s["hive_priority_derived"][c] == (s["hive_priority_source"][c] in ESTIMATES), (s["id"], c)
            assert s["hive_priority"][c] == (s["hive_priority_level"][c] in ("Highest", "High")), (s["id"], c)


def test_hive_priority_counts(stickers):
    true = {c: sum(1 for s in stickers if s["hive_priority"][c]) for c in COLOURS}
    derived = {c: sum(1 for s in stickers if s["hive_priority_derived"][c]) for c in COLOURS}
    assert true == {"red": 116, "blue": 154, "white": 128}
    assert derived == {"red": 157, "blue": 155, "white": 214}
    assert sum(1 for s in stickers if all(s["hive_priority"][c] for c in COLOURS)) == 89


def test_no_nulls_in_key_fields(stickers):
    for s in stickers:
        for field in ("hive_priority", "hive_priority_level", "hive_priority_source"):
            assert all(s[field][c] is not None for c in COLOURS), (s["id"], field)
        assert s["easiest_method"] is not None and s["obtain_summary"] is not None, s["id"]


def test_nothing_stacked(stickers):
    assert not [s["id"] for s in stickers if s.get("stacked")]


def test_progress_initial_is_empty():
    obj = json.loads((DATA / "progress_initial.json").read_text(encoding="utf-8"))
    assert obj["stacked_ids"] == []


def test_indexed_hive_sticker_total(stickers):
    n = sum(1 for s in stickers if s["category"] == "hive_sticker" and s.get("in_sticker_index") is not False)
    assert n == 259


def test_data_license_shipped_with_data():
    assert (DATA / "DATA_LICENSE.md").is_file()
