"""Qt-free core: paths, data loading, progress, settings, filtering and formatting.

Everything about stickers comes from ``data/stickers.json``. Nothing here hard-codes
sticker names, odds, counts or priorities; the tables below are only display labels
and colours for slugs used by the JSON schema.
"""

from __future__ import annotations

import datetime
import json
import math
import os
import sys
import tempfile
from pathlib import Path

from . import APP_NAME

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def app_dir() -> Path:
    """Folder the user sees: next to the .exe when frozen, else the repository root."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]  # src/bss_sticker_tracker/core.py -> repo root


def bundle_dir() -> Path:
    """Files bundled inside the .exe (PyInstaller unpacks them to sys._MEIPASS)."""
    return Path(getattr(sys, "_MEIPASS", app_dir()))


def external_data_dir() -> Path:
    """``data/`` next to the exe (or the repo's ``data/`` when running from source)."""
    return app_dir() / "data"


def bundled_data_dir() -> Path:
    return bundle_dir() / "data"


def resources_dir() -> Path:
    """Bundled app resources (primer, icon). Lives next to this module in both modes."""
    return Path(__file__).resolve().parent / "resources"


def user_data_dir() -> Path:
    """%APPDATA%\\BSSStickerTracker (created on demand). Holds progress.json and settings.json."""
    base = os.environ.get("APPDATA") or str(Path.home())
    d = Path(base) / APP_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


def _unique_dirs(dirs) -> list[Path]:
    out, seen = [], set()
    for d in dirs:
        key = os.path.normcase(str(Path(d).resolve()))
        if key not in seen:
            seen.add(key)
            out.append(Path(d))
    return out


def data_search_dirs() -> list[Path]:
    """Where to look for data files, in priority order: external first, then bundled."""
    return _unique_dirs([external_data_dir(), bundled_data_dir()])


def atomic_write_json(path: Path, obj) -> None:
    """Write JSON to a temp file in the same folder, then atomically replace the target.

    A crash mid-write leaves the old file untouched, so progress can't be corrupted.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=1, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def now_iso() -> str:
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


# ---------------------------------------------------------------------------
# Display helpers (labels/colours for schema slugs; no game data)
# ---------------------------------------------------------------------------

CATEGORY_LABELS = {
    "hive_sticker": "Hive Stickers",
    "hive_skin": "Hive Skins",
    "voucher": "Vouchers",
    "cub_skin": "Cub Skins",
}
CATEGORY_ORDER = ["hive_sticker", "hive_skin", "voucher", "cub_skin"]

TIER_COLORS = {  # tier -> (background, text)
    1: ("#2e9d43", "#ffffff"),
    2: ("#8bc34a", "#000000"),
    3: ("#f2c200", "#000000"),
    4: ("#f08c00", "#000000"),
    5: ("#d93636", "#ffffff"),
    6: ("#8e6bbf", "#ffffff"),
}
UNKNOWN_TIER_COLOR = ("#888888", "#ffffff")

AVAILABILITY_COLORS = {
    "available": "#2e9d43",
    "seasonal": "#2f7fd6",
    "ended": "#777777",
    "exclusive": "#8e44ad",
    "bundle_unknown": "#c77700",
}

# Hive colours: the keys of hive_priority in the JSON, plus the "all" choice.
HIVE_COLORS = ["red", "blue", "white"]
HIVE_CHOICES = [("red", "Red"), ("blue", "Blue"), ("white", "White"), ("all", "All")]
HIVE_CHIP_COLORS = {  # colour -> (background, text, border)
    "red": ("#d93636", "#ffffff", "#d93636"),
    "blue": ("#2f7fd6", "#ffffff", "#2f7fd6"),
    "white": ("#dcdcdc", "#000000", "#8a8a8a"),  # light grey so it shows on white backgrounds
}
PRIORITY_BADGE = ("#f5b800", "#000000")
PRIORITY_BADGE_TEXT = "★ Priority for your hive"
PRIORITY_BADGE_TEXT_DERIVED = "☆ Priority for your hive ~"  # outlined: an estimate, not community-rated
PLAYSTYLE_TOOLTIP = ("Rated by what this hive colour's bees and boosts actually use, not by the "
                     "community sheet.")
DERIVED_TOOLTIP = ("No community guide rates this sticker for this hive colour. This is an estimate based "
                   "on how the same boost is rated for similar stickers.")

# source_status (schema v3) -> (short label, explanation). "available" gets no badge.
SOURCE_STATUS_LABELS = {
    "seasonal": ("Seasonal", "Event only, not live"),
    "ended": ("Ended", "Source ended, trade only"),
    "exclusive": ("Exclusive", "Giveaway only"),
}

# Abbreviations used in boost_stat keys (see the primer); everything else is title-cased.
_STAT_WORDS = {
    "pct": "%", "flat": "(flat)", "bgp": "BGP", "ebp": "EBP", "hpp": "HPP", "hah": "HaH",
    "scp": "SCP", "bap": "BAP", "bar": "BAR", "map": "MAP", "hft": "HFT", "ic": "IC",
}


def pretty(slug) -> str:
    """'star_sign' -> 'Star Sign'."""
    if slug is None or slug == "":
        return "unknown"
    return str(slug).replace("_", " ").strip().title()


def pretty_stat(stat) -> str:
    """'capacity_pct' -> 'Capacity %', 'instant_bgp_conversion' -> 'Instant BGP Conversion'."""
    if not stat:
        return "unknown"
    return " ".join(_STAT_WORDS.get(w, w.capitalize()) for w in str(stat).split("_") if w)


def category_label(cat) -> str:
    return CATEGORY_LABELS.get(cat) or pretty(cat)


def group_label(sticker) -> str:
    cat, grp = sticker.get("category"), sticker.get("sub_group")
    if not grp or grp == cat:
        return category_label(cat)
    return f"{category_label(cat)} · {pretty(grp)}"


def hive_label(choice) -> str:
    return dict(HIVE_CHOICES).get(choice, pretty(choice))


def txt(value) -> str:
    """Verbatim text, or 'unknown' for null/empty."""
    if value is None or value == "":
        return "unknown"
    return str(value)


def num(value, default=math.inf):
    """Numeric value or a default, so bad/missing numbers sort last instead of crashing."""
    if isinstance(value, bool):
        return default
    if isinstance(value, (int, float)):
        return value
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def source_status(sticker) -> str:
    """'available' | 'seasonal' | 'ended' | 'exclusive' (schema v3); older data: guessed from the methods."""
    v = sticker.get("source_status")
    if isinstance(v, str) and v:
        return v
    avail = {m.get("availability") for m in sticker.get("obtain_methods") or [] if isinstance(m, dict)}
    if not avail or "available" in avail:
        return "available"
    for status in ("seasonal", "exclusive", "ended"):
        if status in avail:
            return status
    return "available"


def easiest_method_text(sticker) -> str:
    """One line describing how to get it. Never 'source not found' while any source is known.

    v3 data always fills easiest_method; for older data fall back to obtain_summary, then the
    first obtain method, and only then 'No source listed'.
    """
    for key in ("easiest_method", "obtain_summary"):
        v = sticker.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
    for m in sticker.get("obtain_methods") or []:
        if isinstance(m, dict) and m.get("method"):
            avail = m.get("availability")
            return str(m["method"]) + (f" ({avail})" if avail and avail != "available" else "")
    return "No source listed"


def method_is_available(sticker) -> bool:
    v = sticker.get("easiest_method_available")
    if isinstance(v, bool):
        return v
    return bool(sticker.get("easiest_method")) and source_status(sticker) == "available"


def tier_of(sticker) -> int | None:
    try:
        return int(sticker.get("difficulty_tier"))
    except (TypeError, ValueError):
        return None


def is_indexed(sticker) -> bool:
    """False only for the secret stickers (in_sticker_index == false)."""
    return sticker.get("in_sticker_index") is not False


def format_odds_numeric(p) -> str:
    """0.005128 -> '≈ 0.513% · 1 in 195'."""
    p = num(p, None)
    if p is None or p <= 0:
        return ""
    if p >= 1:
        return "100% (guaranteed)"
    n = 1 / p
    n_txt = f"{n:.1f}" if n < 10 else f"{round(n):,}"
    return f"≈ {p * 100:.3g}% · 1 in {n_txt}"


def format_pct_number(v) -> str:
    """A number that is already a percentage (seeker_quest_pct) -> '0.35%'."""
    v = num(v, None)
    return "unknown" if v is None else f"{v:g}%"


# ---------------------------------------------------------------------------
# Hive priority
# ---------------------------------------------------------------------------

def _colour_field(sticker, field: str, colour: str):
    obj = sticker.get(field)
    return obj.get(colour) if isinstance(obj, dict) else None


def priority_value(sticker, colour: str):
    """True / False / None (None = the sources don't cover it: 'no data', never 'not priority')."""
    v = _colour_field(sticker, "hive_priority", colour)
    return v if isinstance(v, bool) else None


def priority_level(sticker, colour: str) -> str | None:
    v = _colour_field(sticker, "hive_priority_level", colour)
    return str(v) if v else None


def priority_basis(sticker, colour: str) -> list[str]:
    v = _colour_field(sticker, "hive_priority_basis", colour)
    if isinstance(v, list):
        return [str(x) for x in v if x]
    return [str(v)] if v else []


def priority_source(sticker, colour: str) -> str | None:
    v = _colour_field(sticker, "hive_priority_source", colour)
    return str(v) if v else None


ESTIMATE_SOURCES = ("derived", "playstyle review")  # not rated by a community guide


def priority_derived(sticker, colour: str) -> bool:
    """True when the value is an estimate ('derived' or 'playstyle review'), not community-rated."""
    v = _colour_field(sticker, "hive_priority_derived", colour)
    if isinstance(v, bool):
        return v
    return priority_source(sticker, colour) in ESTIMATE_SOURCES


def counts_as_priority(sticker, colour: str, include_derived: bool = True) -> bool:
    """The single rule used by badges, the Priority-only filter, the sort and the counter."""
    if priority_value(sticker, colour) is not True:
        return False
    return include_derived or not priority_derived(sticker, colour)


def priority_colours(sticker, include_derived: bool = True) -> list[str]:
    return [c for c in HIVE_COLORS if counts_as_priority(sticker, c, include_derived)]


def is_priority(sticker, choice: str, include_derived: bool = True) -> bool:
    """Priority for the chosen hive; for 'all', priority for any colour."""
    if choice == "all":
        return bool(priority_colours(sticker, include_derived))
    return counts_as_priority(sticker, choice, include_derived)


def priority_source_label(sticker, colour: str) -> str:
    """'Community', 'Playstyle' or 'Derived' (empty when the data has no value for this colour)."""
    if priority_value(sticker, colour) is None:
        return ""
    if priority_source(sticker, colour) == "playstyle review":
        return "Playstyle"
    return "Derived" if priority_derived(sticker, colour) else "Community"


def priority_status_text(sticker, colour: str) -> str:
    v = priority_value(sticker, colour)
    text = {True: "Priority", False: "Not a top priority", None: "No data for this hive colour"}[v]
    level = priority_level(sticker, colour)
    return f"{text} (rated {level})" if level else text


# ---------------------------------------------------------------------------
# Sticker data
# ---------------------------------------------------------------------------

class DataError(Exception):
    pass


class StickerData:
    """Parsed ``stickers.json``. Tolerates missing and extra fields."""

    def __init__(self, path: Path, source: str = "external"):
        self.path = Path(path)
        self.dir = self.path.parent
        self.source = source  # "external" or "bundled"
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError as e:
            raise DataError(f"{self.path.name} is not valid JSON (line {e.lineno}, column {e.colno}): {e.msg}")

        if isinstance(raw, list):           # tolerate a bare list of stickers
            meta, stickers = {}, raw
        elif isinstance(raw, dict):
            meta, stickers = raw.get("meta") or {}, raw.get("stickers")
        else:
            raise DataError("stickers.json must contain an object with a 'stickers' list")
        if not isinstance(stickers, list):
            raise DataError("stickers.json has no 'stickers' list")

        self.meta: dict = meta if isinstance(meta, dict) else {}
        self.by_id: dict[str, dict] = {}
        for s in stickers:
            if isinstance(s, dict) and s.get("id"):
                self.by_id.setdefault(str(s["id"]), s)
        self.stickers: list[dict] = list(self.by_id.values())
        if not self.stickers:
            raise DataError("stickers.json contains no stickers")

        # Lower-case haystack for text search: name, flavor text, methods, tips.
        self.search_text: dict[str, str] = {}
        for s in self.stickers:
            parts = [s.get("name"), s.get("flavor_text"), s.get("tips"), s.get("obtain_summary")]
            parts += [m.get("method") for m in s.get("obtain_methods") or [] if isinstance(m, dict)]
            self.search_text[s["id"]] = " ".join(str(p) for p in parts if p).lower()

        self.tier_names: dict[int, str] = {}
        for k, v in (self.meta.get("difficulty_tiers") or {}).items():
            try:
                self.tier_names[int(k)] = str(v)
            except (TypeError, ValueError):
                pass
        for s in self.stickers:
            t = tier_of(s)
            if t is not None and t not in self.tier_names:
                self.tier_names[t] = txt(s.get("difficulty_label"))

        cats = {s.get("category") for s in self.stickers}
        self.categories = [c for c in CATEGORY_ORDER if c in cats] + sorted(
            (c for c in cats if c not in CATEGORY_ORDER), key=str)
        self.sub_groups = sorted({s.get("sub_group") for s in self.stickers if s.get("sub_group")}, key=pretty)

    @property
    def schema_version(self) -> tuple[int, int, int]:
        """meta.schema_version as a comparable tuple: 3 -> (3, 0, 0), "3.3" -> (3, 3, 0); junk -> (0, 0, 0)."""
        return parse_schema_version(self.meta.get("schema_version"))

    @property
    def schema_text(self) -> str:
        return txt(self.meta.get("schema_version"))

    @property
    def version_text(self) -> str:
        return f"generated {txt(self.meta.get('generated'))}, schema version {self.schema_text}"


def parse_schema_version(value) -> tuple[int, int, int]:
    """Lenient: accepts 3, 3.3, "3.3", "v3.1"; anything unreadable counts as (0, 0, 0)."""
    parts = []
    for piece in str(value if value is not None else "").strip().lstrip("vV").split(".")[:3]:
        digits = "".join(ch for ch in piece if ch.isdigit())
        if not digits:
            break
        parts.append(int(digits))
    return tuple((parts + [0, 0, 0])[:3])


class OutdatedData:
    """An external stickers.json that was skipped because the built-in copy is newer."""

    def __init__(self, path: Path, old_version: str, new_version: str):
        self.path, self.old_version, self.new_version = Path(path), old_version, new_version


def load_sticker_data() -> tuple[StickerData, list[str], OutdatedData | None]:
    """Load data/stickers.json: external folder first, bundled copy as fallback.

    Returns (data, warnings, outdated). Warnings describe a broken external file that was
    skipped. ``outdated`` is set when the external file has an older schema version than the
    built-in copy: the built-in data is used then, and the app offers to update the folder.
    Raises DataError if no usable file exists.
    """
    warnings: list[str] = []
    bundled = bundled_data_dir()
    loaded: list[StickerData] = []
    for d in data_search_dirs():
        p = d / "stickers.json"
        if not p.is_file():
            continue
        same = os.path.normcase(str(d.resolve())) == os.path.normcase(str(bundled.resolve()))
        source = "bundled" if is_frozen() and same else "external"
        try:
            loaded.append(StickerData(p, source))
        except (DataError, OSError, UnicodeDecodeError) as e:
            warnings.append(f"{p}: {e}")
    if not loaded:
        raise DataError("\n".join(warnings) or "stickers.json was not found in a data folder.")
    first, last = loaded[0], loaded[-1]
    if last is not first and last.schema_version > first.schema_version:
        return last, warnings, OutdatedData(first.path, first.schema_text, last.schema_text)
    return first, warnings, None


def find_data_file(name: str, first: Path | None = None) -> Path | None:
    dirs = ([first] if first else []) + data_search_dirs()
    for d in _unique_dirs(dirs):
        if (d / name).is_file():
            return d / name
    return None


# ---------------------------------------------------------------------------
# Sorting and filtering
# ---------------------------------------------------------------------------

def category_rank(cat) -> int:
    return CATEGORY_ORDER.index(cat) if cat in CATEGORY_ORDER else len(CATEGORY_ORDER)


def key_difficulty(s, hive=None, include_derived=True):
    return (num(s.get("difficulty_rank")), num(s.get("difficulty_score")), str(s.get("name", "")).lower())


def key_priority_first(s, hive="all", include_derived=True):
    return (0 if is_priority(s, hive, include_derived) else 1,) + key_difficulty(s)


def key_index(s, hive=None, include_derived=True):
    return (category_rank(s.get("category")), str(s.get("category")), num(s.get("index_order")),
            str(s.get("name", "")).lower())


def key_name(s, hive=None, include_derived=True):
    return (str(s.get("name", "")).lower(),)


def key_tier(s, hive=None, include_derived=True):
    t = tier_of(s)
    return (t if t is not None else math.inf, str(s.get("name", "")).lower())


SORT_MODES = [  # (label, key(sticker, hive_choice, include_derived)); the first is the default
    ("Easiest first (difficulty)", key_difficulty),
    ("Priority first, then easiest", key_priority_first),
    ("In-game index order", key_index),
    ("Name (A–Z)", key_name),
    ("Tier, then name", key_tier),
]


class FilterState:
    """The filters shared by every tab."""

    def __init__(self):
        self.text = ""
        self.category = None
        self.sub_group = None
        self.tier = None
        self.hide_limited = False
        self.show_secret = True
        self.priority_only = False
        self.hive_color = "all"
        self.include_derived = True
        self.sort_key = key_difficulty

    def accepts(self, s: dict, data: StickerData) -> bool:
        if not self.show_secret and not is_indexed(s):
            return False
        if self.hide_limited and tier_of(s) == 6:
            return False
        if self.category is not None and s.get("category") != self.category:
            return False
        if self.sub_group is not None and s.get("sub_group") != self.sub_group:
            return False
        if self.tier is not None and tier_of(s) != self.tier:
            return False
        if self.priority_only and not is_priority(s, self.hive_color, self.include_derived):
            return False
        if self.text:
            hay = data.search_text.get(s["id"], "")
            if not all(w in hay for w in self.text.lower().split()):
                return False
        return True

    def sort_value(self, s):
        return self.sort_key(s, self.hive_color, self.include_derived)


# ---------------------------------------------------------------------------
# Progress: %APPDATA%\BSSStickerTracker\progress.json
# ---------------------------------------------------------------------------

PROGRESS_VERSION = 1


class CategoryCount:
    def __init__(self, category: str):
        self.category = category
        self.done = self.total = self.secret_done = self.secret_total = 0

    @property
    def complete(self) -> bool:
        return self.total > 0 and self.done == self.total


def progress_totals(data: StickerData, is_stacked, include_secret: bool = True):
    """Per-category stacked counts plus the overall (done, total).

    With ``include_secret`` the secret stickers (not in the in-game index) count in their own
    category and in the overall total, e.g. Hive Stickers x/261 and x/291 overall.
    """
    rows = {c: CategoryCount(c) for c in data.categories}
    for s in data.stickers:
        secret = not is_indexed(s)
        if secret and not include_secret:
            continue
        row = rows[s.get("category")]
        stacked = bool(is_stacked(s["id"]))
        row.total += 1
        row.done += stacked
        if secret:
            row.secret_total += 1
            row.secret_done += stacked
    rows = [r for r in rows.values() if r.total]
    return rows, sum(r.done for r in rows), sum(r.total for r in rows)


class ProgressStore:
    """Which sticker ids are stacked. Format: {"version":1,"stacked":{id:true},"updated":ISO}.

    Ids missing from the current stickers.json are kept, so editing the data never
    silently drops someone's progress.
    """

    def __init__(self, path: Path):
        self.path = Path(path)
        self.stacked: dict[str, bool] = {}

    def load_or_seed(self, data: StickerData) -> str:
        """Load the progress file, or seed it on first run. Returns a status message."""
        if self.path.is_file():
            try:
                self.stacked = self.parse(json.loads(self.path.read_text(encoding="utf-8-sig")))
                return f"{self.count()} stacked"
            except Exception as e:  # unreadable: keep a copy, then start fresh
                backup = self.path.with_name(
                    f"progress.corrupt-{datetime.datetime.now():%Y%m%d-%H%M%S}.json")
                try:
                    os.replace(self.path, backup)
                except OSError:
                    pass
                return f"progress file was unreadable ({e}); saved a copy as {backup.name}; " + self.seed(data)
        return "first run: " + self.seed(data)

    def seed(self, data: StickerData) -> str:
        """Starting progress: progress_initial.json (empty in the public data), else 'stacked' fields."""
        initial = find_data_file("progress_initial.json", data.dir)
        if initial is not None:
            try:
                self.stacked = self.parse(json.loads(initial.read_text(encoding="utf-8-sig")))
                self.save()
                return f"progress started from {initial.name} ({self.count()} stacked)"
            except Exception:
                pass
        self.stacked = {s["id"]: True for s in data.stickers if s.get("stacked") is True}
        self.save()
        return f"progress started from stickers.json ({self.count()} stacked)"

    @staticmethod
    def parse(obj) -> dict[str, bool]:
        """Accepts {"stacked": {id: true}} (our format) or {"stacked_ids": [...]}."""
        if not isinstance(obj, dict):
            raise ValueError("a progress file must be a JSON object")
        if isinstance(obj.get("stacked"), dict):
            return {str(k): True for k, v in obj["stacked"].items() if v is True}
        if isinstance(obj.get("stacked_ids"), list):
            return {str(k): True for k in obj["stacked_ids"] if isinstance(k, (str, int))}
        raise ValueError("no 'stacked' object or 'stacked_ids' list found")

    def is_stacked(self, sid: str) -> bool:
        return bool(self.stacked.get(sid))

    def set(self, sid: str, value: bool) -> None:
        if value:
            self.stacked[sid] = True
        else:
            self.stacked.pop(sid, None)
        self.save()  # save on every toggle

    def count(self) -> int:
        return sum(1 for v in self.stacked.values() if v)

    def apply_import(self, ids: set[str], replace: bool) -> int:
        """Merge or replace with imported ids (already filtered to known ids).

        Returns how many stickers changed to stacked (merge) or the new total (replace).
        """
        if replace:
            self.stacked = {k: True for k in ids}
            self.save()
            return len(ids)
        before = self.count()
        for k in ids:
            self.stacked[k] = True
        self.save()
        return self.count() - before

    def to_json(self) -> dict:
        return {
            "version": PROGRESS_VERSION,
            "stacked": {k: True for k in sorted(self.stacked) if self.stacked[k]},
            "updated": now_iso(),
        }

    def save(self) -> None:
        atomic_write_json(self.path, self.to_json())


# ---------------------------------------------------------------------------
# Settings: %APPDATA%\BSSStickerTracker\settings.json
# ---------------------------------------------------------------------------

SETTINGS_VERSION = 1
VALID_HIVES = {c for c, _ in HIVE_CHOICES}


class Settings:
    """{"version":1,"hive_color":"red|blue|white|all","dark_mode":bool,"include_derived":bool,
    "check_updates":bool,"skipped_version":str, ...window layout}."""

    def __init__(self, path: Path):
        self.path = Path(path)
        try:
            obj = json.loads(self.path.read_text(encoding="utf-8-sig"))
            self.values = obj if isinstance(obj, dict) else {}
        except Exception:
            self.values = {}

    @property
    def hive_color(self) -> str | None:
        """None until the user has picked one (that's what triggers the welcome dialog)."""
        v = self.values.get("hive_color")
        return v if v in VALID_HIVES else None

    @hive_color.setter
    def hive_color(self, value: str) -> None:
        if value in VALID_HIVES:
            self.values["hive_color"] = value
            self.save()

    def _flag(self, key: str, default: bool) -> bool:
        v = self.values.get(key)
        return v if isinstance(v, bool) else default

    def _set_flag(self, key: str, value: bool) -> None:
        self.values[key] = bool(value)
        self.save()

    include_derived = property(lambda self: self._flag("include_derived", True),
                               lambda self, v: self._set_flag("include_derived", v),
                               doc="Count derived (estimated) priorities. Default on.")
    show_secret = property(lambda self: self._flag("show_secret", True),
                           lambda self, v: self._set_flag("show_secret", v),
                           doc="List the secret stickers (Play Button, Gamer Chat Icon). Default on.")
    check_updates = property(lambda self: self._flag("check_updates", True),
                             lambda self, v: self._set_flag("check_updates", v),
                             doc="Look for a newer GitHub release at startup. Default on.")

    @property
    def skipped_version(self) -> str:
        return str(self.values.get("skipped_version") or "")

    @skipped_version.setter
    def skipped_version(self, value: str) -> None:
        self.values["skipped_version"] = value
        self.save()

    @property
    def dark_mode(self) -> bool:
        return bool(self.values.get("dark_mode"))

    @dark_mode.setter
    def dark_mode(self, value: bool) -> None:
        self.values["dark_mode"] = bool(value)
        self.save()

    def save(self) -> None:
        self.values["version"] = SETTINGS_VERSION
        try:
            atomic_write_json(self.path, self.values)
        except OSError:
            pass
