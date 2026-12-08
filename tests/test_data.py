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


def test_hive_priority_keys(stickers):
    for s in stickers:
        hp = s["hive_priority"]
        assert set(hp) >= {"red", "blue", "white"}, s["id"]
        assert all(v in (True, False, None) for v in hp.values()), s["id"]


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
