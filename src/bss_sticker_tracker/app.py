"""Qt user interface: main window, sticker table, detail pane."""

from __future__ import annotations

import datetime
import html
import json
import shutil
import sys
import traceback
from pathlib import Path

from PySide6.QtCore import (
    QAbstractTableModel,
    QByteArray,
    QModelIndex,
    QRect,
    QSize,
    QSortFilterProxyModel,
    Qt,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QAction,
    QColor,
    QDesktopServices,
    QFont,
    QFontMetrics,
    QIcon,
    QImageReader,
    QKeySequence,
    QPainter,
    QPalette,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableView,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import APP_TITLE
from .core import (
    AVAILABILITY_COLORS,
    HIVE_CHIP_COLORS,
    HIVE_CHOICES,
    HIVE_COLORS,
    PRIORITY_BADGE,
    PRIORITY_BADGE_TEXT,
    PRIORITY_BADGE_TEXT_DERIVED,
    DERIVED_TOOLTIP,
    PLAYSTYLE_TOOLTIP,
    SOURCE_STATUS_LABELS,
    SORT_MODES,
    TIER_COLORS,
    UNKNOWN_TIER_COLOR,
    DataError,
    atomic_write_json,
    FilterState,
    ProgressStore,
    Settings,
    StickerData,
    bundled_data_dir,
    category_label,
    counts_as_priority,
    easiest_method_text,
    external_data_dir,
    format_odds_numeric,
    format_pct_number,
    group_label,
    hive_label,
    is_indexed,
    is_priority,
    key_difficulty,
    load_sticker_data,
    method_is_available,
    now_iso,
    num,
    pretty,
    pretty_stat,
    progress_totals,
    priority_basis,
    priority_colours,
    priority_derived,
    priority_level,
    priority_source_label,
    priority_status_text,
    priority_value,
    resources_dir,
    source_status,
    tier_of,
    txt,
    user_data_dir,
)
from .dialogs import AboutDialog, SettingsDialog, WelcomeDialog, hive_chip_html, show_primer
from .updater import UpdateManager

LIST_ICON = 32
DETAIL_ICON = 128
NEXT_N = 10  # size of the "Next 10 easiest missing" quick view


def esc(value) -> str:
    """HTML-escaped verbatim text ('unknown' for null)."""
    return html.escape(txt(value))


# ---------------------------------------------------------------------------
# Icons (loaded and scaled once, then cached)
# ---------------------------------------------------------------------------

class IconCache:
    def __init__(self):
        self.dirs: list[Path] = []
        self._base: dict[str, QPixmap | None] = {}
        self._scaled: dict[tuple[str, int], QPixmap] = {}
        self._icons: dict[tuple[str, int], QIcon] = {}
        self._placeholder: dict[int, QPixmap] = {}

    def set_dirs(self, dirs: list[Path]) -> None:
        """Folders that icon_file paths are relative to (loaded data folder first)."""
        self.dirs = list(dict.fromkeys(dirs))
        self._base.clear()
        self._scaled.clear()
        self._icons.clear()

    def _find(self, sticker) -> Path | None:
        rels = [str(sticker["icon_file"])] if sticker.get("icon_file") else []
        rels.append(f"icons/{sticker.get('id')}.png")
        for rel in rels:
            for d in self.dirs:
                if (d / rel).is_file():
                    return d / rel
        return None

    def _load_base(self, sticker) -> QPixmap | None:
        sid = sticker.get("id")
        if sid not in self._base:
            pm = None
            path = self._find(sticker)
            if path is not None:
                reader = QImageReader(str(path))
                reader.setDecideFormatFromContent(True)  # some ".png" icons are really WebP
                img = reader.read()
                if not img.isNull():
                    pm = QPixmap.fromImage(img)
            self._base[sid] = pm
        return self._base[sid]

    def placeholder(self, size: int) -> QPixmap:
        if size not in self._placeholder:
            pm = QPixmap(size, size)
            pm.fill(Qt.transparent)
            p = QPainter(pm)
            p.setRenderHint(QPainter.Antialiasing)
            p.setBrush(QColor("#9e9e9e"))
            p.setPen(Qt.NoPen)
            r = max(2, size // 6)
            p.drawRoundedRect(1, 1, size - 2, size - 2, r, r)
            p.setPen(QColor("#ffffff"))
            f = QFont()
            f.setBold(True)
            f.setPixelSize(int(size * 0.6))
            p.setFont(f)
            p.drawText(pm.rect(), Qt.AlignCenter, "?")
            p.end()
            self._placeholder[size] = pm
        return self._placeholder[size]

    def pixmap(self, sticker, size: int) -> QPixmap:
        key = (sticker.get("id"), size)
        if key not in self._scaled:
            base = self._load_base(sticker)
            self._scaled[key] = (self.placeholder(size) if base is None else
                                 base.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        return self._scaled[key]

    def icon(self, sticker, size: int) -> QIcon:
        key = (sticker.get("id"), size)
        if key not in self._icons:
            self._icons[key] = QIcon(self.pixmap(sticker, size))
        return self._icons[key]


# ---------------------------------------------------------------------------
# Table model
# ---------------------------------------------------------------------------

COL_DONE, COL_NAME, COL_TIER, COL_PRIO, COL_GROUP, COL_METHOD, COL_RANK = range(7)
HEADERS = ["✓", "Sticker", "Tier", "Hive priority", "Category · group", "Easiest method", "Rank"]


def priority_tooltip(s) -> str:
    lines = []
    for c in HIVE_COLORS:
        src = priority_source_label(s, c)
        lines.append(f"{c.title()} hive: {priority_status_text(s, c)}" + (f" [{src}]" if src else ""))
    if any(priority_derived(s, c) for c in HIVE_COLORS):
        lines.append("~ / outlined = Playstyle or Derived: not rated by the community sheet.")
    return "\n".join(lines)


def status_badge_html(s) -> str:
    """Small badge for stickers that can't be obtained right now ('' when available)."""
    status = source_status(s)
    if status not in SOURCE_STATUS_LABELS:
        return ""
    label, meaning = SOURCE_STATUS_LABELS[status]
    col = AVAILABILITY_COLORS.get(status, "#888888")
    return (f"<span style='background:{col}; color:#fff; font-weight:bold'>&nbsp;{html.escape(label)}&nbsp;</span>"
            f" <span style='color:#888'>{html.escape(meaning)}</span>")


class StickerModel(QAbstractTableModel):
    ROLE_STICKER = Qt.UserRole + 1
    stackedChanged = Signal(str, bool)

    def __init__(self, icons: IconCache, progress: ProgressStore, parent=None):
        super().__init__(parent)
        self.icons = icons
        self.progress = progress
        self.data_: StickerData | None = None
        self.items: list[dict] = []
        self._row_of: dict[str, int] = {}

    def set_data(self, data: StickerData) -> None:
        self.beginResetModel()
        self.data_ = data
        self.items = data.stickers
        self._row_of = {s["id"]: i for i, s in enumerate(self.items)}
        self.endResetModel()

    def sticker(self, sid: str | None) -> dict | None:
        row = self._row_of.get(sid) if sid else None
        return None if row is None else self.items[row]

    def row_of(self, sid: str) -> int | None:
        return self._row_of.get(sid)

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.items)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(HEADERS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal:
            if role == Qt.DisplayRole:
                return HEADERS[section]
            if role == Qt.ToolTipRole and section == COL_DONE:
                return "Stacked (done)"
            if role == Qt.ToolTipRole and section == COL_PRIO:
                return "Community-sourced hive priority (advice, not official)"
        return None

    def flags(self, index):
        f = Qt.ItemIsEnabled | Qt.ItemIsSelectable
        if index.column() == COL_DONE:
            f |= Qt.ItemIsUserCheckable
        return f

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        s = self.items[index.row()]
        col = index.column()
        if role == self.ROLE_STICKER:
            return s

        if col == COL_DONE:
            if role == Qt.CheckStateRole:
                return Qt.Checked if self.progress.is_stacked(s["id"]) else Qt.Unchecked
            if role == Qt.ToolTipRole:
                return "Stacked (done): tick to move it to the Done tab"
        elif col == COL_NAME:
            if role == Qt.DisplayRole:
                name = txt(s.get("name"))
                return name if is_indexed(s) else f"{name}  (secret)"
            if role == Qt.DecorationRole:
                return self.icons.icon(s, LIST_ICON)
            if role == Qt.ToolTipRole:
                return f"“{txt(s.get('flavor_text'))}”"
        elif col == COL_TIER:
            t = tier_of(s)
            bg, fg = TIER_COLORS.get(t, UNKNOWN_TIER_COLOR)
            label = txt(s.get("difficulty_label"))
            if role == Qt.DisplayRole:
                return f"{t if t is not None else '?'} · {label.split(' / ')[0]}"
            if role == Qt.ToolTipRole:
                return f"Tier {t}: {label} (score {txt(s.get('difficulty_score'))})"
            if role == Qt.BackgroundRole:
                return QColor(bg)
            if role == Qt.ForegroundRole:
                return QColor(fg)
            if role == Qt.TextAlignmentRole:
                return int(Qt.AlignCenter)
        elif col == COL_PRIO:
            if role == Qt.ToolTipRole:
                return priority_tooltip(s)
        elif col == COL_GROUP:
            if role == Qt.DisplayRole:
                return group_label(s)
        elif col == COL_METHOD:
            if role == Qt.DisplayRole:
                return easiest_method_text(s)
            if role == Qt.ToolTipRole:
                return s.get("obtain_summary") or easiest_method_text(s)
            if role == Qt.ForegroundRole and not method_is_available(s):
                return QColor("#8a8a8a")
        elif col == COL_RANK:
            if role == Qt.DisplayRole:
                return txt(s.get("difficulty_rank"))
            if role == Qt.TextAlignmentRole:
                return int(Qt.AlignRight | Qt.AlignVCenter)
        return None

    def setData(self, index, value, role=Qt.EditRole):
        if index.isValid() and index.column() == COL_DONE and role == Qt.CheckStateRole:
            try:
                checked = Qt.CheckState(value) == Qt.CheckState.Checked
            except (TypeError, ValueError):
                checked = bool(value)
            self.set_stacked(self.items[index.row()]["id"], checked)
            return True
        return False

    def set_stacked(self, sid: str, value: bool) -> None:
        if self.progress.is_stacked(sid) == value:
            return
        self.progress.set(sid, value)
        row = self._row_of.get(sid)
        if row is not None:
            self.dataChanged.emit(self.index(row, 0), self.index(row, len(HEADERS) - 1))
        self.stackedChanged.emit(sid, value)

    def refresh_all(self) -> None:
        if self.items:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.items) - 1, len(HEADERS) - 1))


class PriorityDelegate(QStyledItemDelegate):
    """Paints the hive-priority badge (one colour) or R / B / W chips (All)."""

    def __init__(self, state: FilterState, parent=None):
        super().__init__(parent)
        self.state = state

    def badges(self, s) -> list[tuple[str, str | None, str | None, str]]:
        """(text, background or None = outlined, text colour or None = palette text, border)."""
        hive, inc = self.state.hive_color, self.state.include_derived
        out = []
        if hive == "all":
            for c in priority_colours(s, inc):
                bg, fg, border = HIVE_CHIP_COLORS[c]
                if priority_derived(s, c):  # estimate: outlined chip with a "~"
                    out.append((c[0].upper() + "~", None, border if c == "white" else bg, border))
                else:
                    out.append((c[0].upper(), bg, fg, border))
            return out
        if counts_as_priority(s, hive, inc):
            bg, fg = PRIORITY_BADGE
            if priority_derived(s, hive):
                return [(PRIORITY_BADGE_TEXT_DERIVED, None, None, "#c99700")]
            return [(PRIORITY_BADGE_TEXT, bg, fg, bg)]
        return []

    def paint(self, painter, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.text = ""
        style = opt.widget.style() if opt.widget else QApplication.style()
        style.drawControl(QStyle.CE_ItemViewItem, opt, painter, opt.widget)
        s = index.data(StickerModel.ROLE_STICKER)
        if not s:
            return
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        font = QFont(opt.font)
        font.setBold(True)
        painter.setFont(font)
        fm = QFontMetrics(font)
        h = fm.height() + 6
        x = opt.rect.x() + 6
        y = opt.rect.center().y() - h // 2 + 1
        selected = bool(opt.state & QStyle.State_Selected)
        default_fg = opt.palette.color(QPalette.HighlightedText if selected else QPalette.Text)
        for text, bg, fg, border in self.badges(s):
            w = fm.horizontalAdvance(text) + 12
            r = QRect(x, y, w, h)
            painter.setPen(QPen(QColor(border), 1.5))
            painter.setBrush(QColor(bg) if bg else Qt.NoBrush)
            painter.drawRoundedRect(r, 4, 4)
            painter.setPen(QColor(fg) if fg and not (selected and not bg) else default_fg)
            painter.drawText(r, Qt.AlignCenter, text)
            x += w + 4
        painter.restore()

    @staticmethod
    def column_width(view: QTableView, hive: str) -> int:
        font = QFont(view.font())
        font.setBold(True)
        fm = QFontMetrics(font)
        if hive == "all":
            return 3 * (fm.horizontalAdvance("W~") + 16) + 12
        return max(fm.horizontalAdvance(PRIORITY_BADGE_TEXT) + 26,
                   fm.horizontalAdvance(PRIORITY_BADGE_TEXT_DERIVED) + 26,
                   QFontMetrics(view.font()).horizontalAdvance(HEADERS[COL_PRIO]) + 24)


# ---------------------------------------------------------------------------
# Filtering + sorting proxy (one per tab)
# ---------------------------------------------------------------------------

class StickerProxy(QSortFilterProxyModel):
    """mode: 'missing', 'done', 'all' or 'next' (the N easiest missing)."""

    def __init__(self, mode: str, state: FilterState, progress: ProgressStore, parent=None):
        super().__init__(parent)
        self.mode = mode
        self.state = state
        self.progress = progress
        self.allowed: set[str] = set()
        self.setDynamicSortFilter(False)  # refreshed explicitly

    def filterAcceptsRow(self, source_row, source_parent):
        model: StickerModel = self.sourceModel()
        s = model.items[source_row]
        if not self.state.accepts(s, model.data_):
            return False
        stacked = self.progress.is_stacked(s["id"])
        if self.mode == "missing":
            return not stacked
        if self.mode == "done":
            return stacked
        if self.mode == "next":
            return s["id"] in self.allowed
        return True

    def lessThan(self, left, right):
        items = self.sourceModel().items
        a, b = items[left.row()], items[right.row()]
        if self.mode == "next":
            return key_difficulty(a) < key_difficulty(b)
        return self.state.sort_value(a) < self.state.sort_value(b)

    def refresh(self):
        self.invalidate()
        self.sort(0, Qt.AscendingOrder)


# ---------------------------------------------------------------------------
# Detail pane
# ---------------------------------------------------------------------------

class PriorityTable(QWidget):
    """'Hive priority' section: one row per colour with Community / Derived badges.

    Built from separate labels (not one HTML block) so every badge and "Why?" gets its own
    tooltip. The labels are created once and only their text changes.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(4)
        grid.setColumnStretch(4, 1)
        head = self._label("<h3 style='margin-bottom:0'>Hive priority</h3>"
                           "<span style='color:#888; font-size:9pt'>From community guides: advice, not official "
                           "(Help → About). Hover a badge or “Why?” for details.</span>")
        head.setWordWrap(True)
        grid.addWidget(head, 0, 0, 1, 5)
        self.rows: dict[str, tuple[QLabel, QLabel, QLabel]] = {}
        for row, c in enumerate(HIVE_COLORS, start=1):
            status, badge, why = self._label(""), self._label(""), self._label("")
            grid.addWidget(self._label(hive_chip_html(c)), row, 0)
            grid.addWidget(status, row, 1)
            grid.addWidget(badge, row, 2)
            grid.addWidget(why, row, 3)
            self.rows[c] = (status, badge, why)

    @staticmethod
    def _label(text: str) -> QLabel:
        lab = QLabel(text)
        lab.setTextFormat(Qt.RichText)
        return lab

    def show_sticker(self, s: dict, hive: str):
        sources = s.get("hive_priority_source") if isinstance(s.get("hive_priority_source"), dict) else {}
        for c, (status_lab, badge_lab, why_lab) in self.rows.items():
            value = priority_value(s, c)
            level = priority_level(s, c)
            status = {True: "<b>Priority</b>", False: "Not a top priority",
                      None: "<span style='color:#888'>No data for this hive colour</span>"}[value]
            if level:
                status += f" <span style='color:#888'>· {html.escape(level)}</span>"
            if hive == c:
                status += " &nbsp;<i>(your hive)</i>"
            status_lab.setText(status)

            src = priority_source_label(s, c)
            if src == "Playstyle":
                badge_lab.setText("<span style='background:#8a8a8a; color:#fff'>&nbsp;Playstyle&nbsp;</span>")
                badge_lab.setToolTip(PLAYSTYLE_TOOLTIP)
            elif src == "Derived":
                badge_lab.setText("<span style='background:#8a8a8a; color:#fff'>&nbsp;Derived&nbsp;</span>")
                badge_lab.setToolTip(DERIVED_TOOLTIP)
            elif src == "Community":
                where = sources.get(c)
                badge_lab.setText("<span style='background:#2e7d32; color:#fff'>&nbsp;Community&nbsp;</span>")
                badge_lab.setToolTip(f"Rated by a community source: {where}." if where
                                     else "Rated by a community source.")
            else:
                badge_lab.setText("")
                badge_lab.setToolTip("")

            why = priority_basis(s, c)
            why_lab.setText("<span style='color:#5aa9ff'><u>Why?</u></span>" if why else "")
            why_lab.setToolTip("\n".join(f"• {w}" for w in why))


class DetailPanel(QWidget):
    stackedToggled = Signal(str, bool)

    def __init__(self, icons: IconCache, state: FilterState, parent=None):
        super().__init__(parent)
        self.icons = icons
        self.state = state
        self.sticker: dict | None = None

        self.icon_label = QLabel()
        self.icon_label.setFixedSize(DETAIL_ICON, DETAIL_ICON)
        self.icon_label.setAlignment(Qt.AlignCenter)
        self.title_label = QLabel()
        self.title_label.setWordWrap(True)
        self.title_label.setTextFormat(Qt.RichText)

        self.stacked_box = QCheckBox("Stacked (done)")
        f = self.stacked_box.font()
        f.setPointSize(f.pointSize() + 1)
        f.setBold(True)
        self.stacked_box.setFont(f)
        self.stacked_box.toggled.connect(self._on_toggle)

        self.details_box = QCheckBox("Show method scores && extra details")
        self.details_box.toggled.connect(lambda _: self.render())

        head_text = QVBoxLayout()
        head_text.addWidget(self.title_label)
        head_text.addWidget(self.stacked_box)
        head_text.addStretch(1)
        head = QHBoxLayout()
        head.addWidget(self.icon_label, 0, Qt.AlignTop)
        head.addLayout(head_text, 1)

        def rich_label() -> QLabel:
            lab = QLabel()
            lab.setWordWrap(True)
            lab.setTextFormat(Qt.RichText)
            lab.setTextInteractionFlags(Qt.TextSelectableByMouse)
            lab.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            return lab

        self.body_top = rich_label()   # flavor text, boost, reward
        self.prio = PriorityTable()    # one row per hive colour, with tooltips
        self.body = rich_label()       # how to get it, tips, ...

        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.addLayout(head)
        lay.addWidget(self.details_box)
        lay.addWidget(self.body_top)
        lay.addWidget(self.prio)
        lay.addWidget(self.body)
        lay.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(inner)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)
        self.show_sticker(None, False)

    def _on_toggle(self, checked: bool):
        if self.sticker is not None:
            self.stackedToggled.emit(self.sticker["id"], checked)

    def set_stacked_state(self, stacked: bool):
        self.stacked_box.blockSignals(True)
        self.stacked_box.setChecked(stacked)
        self.stacked_box.blockSignals(False)

    def show_sticker(self, sticker: dict | None, stacked: bool):
        self.sticker = sticker
        self.set_stacked_state(stacked)
        self.stacked_box.setEnabled(sticker is not None)
        self.details_box.setVisible(sticker is not None)
        self.render()

    # -- HTML -------------------------------------------------------------------
    def _priority_header(self, s) -> str:
        hive, inc = self.state.hive_color, self.state.include_derived
        if hive == "all":
            chips = " ".join(
                (f"<span style='color:{HIVE_CHIP_COLORS[c][2] if c == 'white' else HIVE_CHIP_COLORS[c][0]};"
                 f" font-weight:bold'>{c[0].upper()}~</span>") if priority_derived(s, c)
                else hive_chip_html(c, c[0].upper())
                for c in priority_colours(s, inc))
            return f"Priority for: {chips}" if chips else ""
        if counts_as_priority(s, hive, inc):
            bg, fg = PRIORITY_BADGE
            if priority_derived(s, hive):
                return (f"<span style='color:#c99700; font-weight:bold'>{html.escape(PRIORITY_BADGE_TEXT_DERIVED)}"
                        "</span> <span style='color:#888'>(Derived estimate)</span>")
            return (f"<span style='background:{bg}; color:{fg}; font-weight:bold'>"
                    f"&nbsp;{html.escape(PRIORITY_BADGE_TEXT)}&nbsp;</span>")
        if priority_value(s, hive) is None:
            return f"<span style='color:#888'>No data for {html.escape(hive_label(hive))} hives</span>"
        return ""

    def render(self):
        s = self.sticker
        if s is None:
            self.icon_label.clear()
            self.title_label.setText("<h2>Select a sticker</h2>"
                                     "<p>Click any row on the left to see how to get it.</p>")
            self.body_top.setText("")
            self.prio.hide()
            self.body.setText("")
            return

        self.icon_label.setPixmap(self.icons.pixmap(s, DETAIL_ICON))
        details = self.details_box.isChecked()

        t = tier_of(s)
        bg, fg = TIER_COLORS.get(t, UNKNOWN_TIER_COLOR)
        secret = "" if is_indexed(s) else " · <b>secret (not in the in-game index)</b>"
        prio = self._priority_header(s)
        self.title_label.setText(
            f"<h2 style='margin:0'>{esc(s.get('name'))}</h2>"
            f"<p style='margin:4px 0'>{html.escape(group_label(s))}{secret}</p>"
            f"<p style='margin:4px 0'><span style='background:{bg}; color:{fg}; font-weight:bold'>"
            f"&nbsp;Tier {t if t is not None else '?'} · {esc(s.get('difficulty_label'))}&nbsp;</span>"
            f"&nbsp; <span style='color:#888'>rank #{esc(s.get('difficulty_rank'))}</span></p>"
            + (f"<p style='margin:6px 0'>{prio}</p>" if prio else "")
            + (f"<p style='margin:6px 0'>{status_badge_html(s)}</p>" if status_badge_html(s) else ""))

        self.body_top.setText(
            f"<p style='font-size:11pt'><i>“{esc(s.get('flavor_text'))}”</i></p>"
            "<p>"
            f"<b>Stack boost:</b> {esc(s.get('stack_boost'))} "
            f"<span style='color:#888'>(boost type: {html.escape(pretty_stat(s.get('boost_stat')))})</span><br>"
            f"<b>Stack reward:</b> {esc(s.get('stack_reward'))}</p>")
        self.prio.show_sticker(s, self.state.hive_color)
        self.prio.show()

        h = ["<h3 style='margin-bottom:2px'>How to get it</h3>"]
        methods = [m for m in (s.get("obtain_methods") or []) if isinstance(m, dict)]
        if not methods:  # never happens with v3 data; older data may lack the list
            h.append(f"<p>{html.escape(easiest_method_text(s))}</p>")
        for m in methods:
            avail = str(m.get("availability") or "unknown")
            acol = AVAILABILITY_COLORS.get(avail, "#888888")
            lines = [f"<b>{esc(m.get('method'))}</b> &nbsp;"
                     f"<span style='background:{acol}; color:#fff'>&nbsp;{html.escape(avail)}&nbsp;</span>"]
            odds = f"Odds: {esc(m.get('odds_text'))}"
            numeric = format_odds_numeric(m.get("odds_numeric"))
            if numeric:
                odds += f" &nbsp;<span style='color:#888'>({html.escape(numeric)})</span>"
            lines.append(odds)
            sq = m.get("seeker_quest_pct")
            if isinstance(sq, dict) and sq.get("rank200") is not None:
                lines.append(f"≈{format_pct_number(sq.get('rank200'))} per quest at rank 200")
            if m.get("notes"):
                lines.append(f"<span style='color:#888'>Note: {esc(m.get('notes'))}</span>")
            if details:
                extra = [f"score {esc(m.get('score'))}", f"kind {esc(m.get('kind'))}"]
                if m.get("best_egg"):
                    extra.append(f"best egg {esc(m.get('best_egg'))}")
                if isinstance(sq, dict):
                    extra.append("seeker quest % (rank 0 / 200 / 500): " + " / ".join(
                        html.escape(format_pct_number(sq.get(k))) for k in ("rank0", "rank200", "rank500")))
                pg = num(m.get("planter_guaranteed_slot_chance"), None)
                if pg is not None:
                    extra.append(f"planter guaranteed-slot chance {pg * 100:.3g}%")
                lines.append(f"<span style='color:#888; font-size:9pt'>{' · '.join(extra)}</span>")
            h.append("<p style='margin-top:8px'>" + "<br>".join(lines) + "</p>")

        if s.get("source_note"):
            h.append(f"<p style='color:#888'><i>{esc(s.get('source_note'))}</i></p>")

        eggs = s.get("printer_eggs")
        if isinstance(eggs, dict) and eggs:
            rows = "".join(f"<tr><td>{esc(egg)} Egg</td><td>{esc(o)}</td></tr>" for egg, o in eggs.items())
            h.append("<h3 style='margin-bottom:2px'>Sticker Printer odds</h3>"
                     "<table border='1' cellspacing='0' cellpadding='4' style='border-color:#888'>"
                     f"<tr><th align='left'>Egg</th><th align='left'>Odds</th></tr>{rows}</table>")

        h.append(f"<h3 style='margin-bottom:2px'>Tips</h3><p>{esc(s.get('tips'))}</p>")
        tr = s.get("tradeable")
        tr_txt = "Yes" if tr is True else "No" if tr is False else "unknown"
        note = f" — {esc(s.get('tradeable_note'))}" if s.get("tradeable_note") else ""
        h.append(f"<p><b>Tradeable:</b> {tr_txt}{note}</p>")

        if details:
            ev = s.get("events")
            ev_txt = ", ".join(map(str, ev)) if isinstance(ev, list) and ev else None
            h.append("<p style='color:#888; font-size:9pt'>"
                     f"Difficulty score: {esc(s.get('difficulty_score'))} · "
                     f"easiest method: {html.escape(easiest_method_text(s))}"
                     f" (available now: {'yes' if method_is_available(s) else 'no'})<br>"
                     f"Boost stat key: {esc(s.get('boost_stat'))} · index order: {esc(s.get('index_order'))} · "
                     f"in-game position: {esc(s.get('in_game_index_position'))}<br>"
                     f"Wiki type: {esc(s.get('wiki_type'))} · events: {html.escape(txt(ev_txt))} · "
                     f"id: {esc(s.get('id'))}</p>")
        self.body.setText("".join(h))


# ---------------------------------------------------------------------------
# Theme
# ---------------------------------------------------------------------------

def apply_theme(app: QApplication, dark: bool) -> None:
    app.setStyle("Fusion")
    if not dark:
        app.setPalette(app.style().standardPalette())
        return
    p = QPalette()
    base, window, text = QColor(30, 30, 33), QColor(45, 45, 48), QColor(225, 225, 225)
    p.setColor(QPalette.Window, window)
    p.setColor(QPalette.WindowText, text)
    p.setColor(QPalette.Base, base)
    p.setColor(QPalette.AlternateBase, QColor(38, 38, 42))
    p.setColor(QPalette.ToolTipBase, window)
    p.setColor(QPalette.ToolTipText, text)
    p.setColor(QPalette.Text, text)
    p.setColor(QPalette.Button, window)
    p.setColor(QPalette.ButtonText, text)
    p.setColor(QPalette.BrightText, QColor("#ff5555"))
    p.setColor(QPalette.Link, QColor("#5aa9ff"))
    p.setColor(QPalette.Highlight, QColor("#3d6fb4"))
    p.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    p.setColor(QPalette.PlaceholderText, QColor(140, 140, 140))
    for role in (QPalette.Text, QPalette.ButtonText, QPalette.WindowText):
        p.setColor(QPalette.Disabled, role, QColor(120, 120, 120))
    app.setPalette(p)


# ---------------------------------------------------------------------------
# Main window
# ---------------------------------------------------------------------------

class MainWindow(QMainWindow):
    def __init__(self, settings: Settings):
        super().__init__()
        self.setWindowTitle(APP_TITLE)
        self.resize(1450, 880)
        icon = resources_dir() / "app.ico"
        if icon.is_file():
            self.setWindowIcon(QIcon(str(icon)))

        self.settings = settings
        self.progress = ProgressStore(user_data_dir() / "progress.json")
        self.icons = IconCache()
        self.state = FilterState()
        self.state.hive_color = settings.hive_color or "all"
        self.state.include_derived = settings.include_derived
        self.state.show_secret = settings.show_secret
        self.updates = UpdateManager(self, settings)
        self.model = StickerModel(self.icons, self.progress, self)
        self.model.stackedChanged.connect(self._after_toggle)
        self.data: StickerData | None = None
        self.current_id: str | None = None

        self._build_ui()
        self._build_menu()
        if not self.load_data(initial=True):
            raise SystemExit(1)
        self._restore_geometry()
        self._apply_hive_ui()

    # -- first run ------------------------------------------------------------------
    def first_run_if_needed(self):
        """Ask for the hive colour once; never again after it's saved."""
        if self.settings.hive_color is not None:
            return
        dlg = WelcomeDialog(self)
        if dlg.exec() and dlg.choice():
            self.set_hive(dlg.choice())
        else:  # closed without choosing: use All for now, ask again next start
            self.statusBar().showMessage("No hive colour chosen yet; showing priorities for all colours.", 6000)

    # -- window layout persistence ------------------------------------------------------
    def _restore_geometry(self):
        try:
            v = self.settings.values
            if v.get("geometry"):
                self.restoreGeometry(QByteArray.fromBase64(v["geometry"].encode()))
            if v.get("splitter"):
                self.splitter.restoreState(QByteArray.fromBase64(v["splitter"].encode()))
        except Exception:
            pass

    def closeEvent(self, event):
        self.settings.values["geometry"] = bytes(self.saveGeometry().toBase64()).decode()
        self.settings.values["splitter"] = bytes(self.splitter.saveState().toBase64()).decode()
        self.settings.save()
        super().closeEvent(event)

    # -- UI --------------------------------------------------------------------------
    def _build_ui(self):
        central = QWidget()
        root = QVBoxLayout(central)

        counts_row = QHBoxLayout()
        self.counts_label = QLabel()
        self.counts_label.setTextFormat(Qt.RichText)
        self.overall_bar = QProgressBar()
        self.overall_bar.setMinimumWidth(300)
        self.overall_bar.setFormat("%v / %m stacked  (%p%)")
        counts_row.addWidget(self.counts_label, 1)
        counts_row.addWidget(self.overall_bar)
        root.addLayout(counts_row)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search name, flavor text, methods, tips…  (Ctrl+F)")
        self.search.setClearButtonEnabled(True)
        self._search_timer = QTimer(self, singleShot=True, interval=150)
        self._search_timer.timeout.connect(self._on_filters_changed)
        self.search.textChanged.connect(lambda _: self._search_timer.start())

        self.hive_combo = QComboBox()
        for value, label in HIVE_CHOICES:
            self.hive_combo.addItem(label, value)
        self.hive_combo.setToolTip("Your hive colour: controls the priority badges, filter and sort")
        self.hive_combo.currentIndexChanged.connect(
            lambda _i: self.set_hive(self.hive_combo.currentData()))

        self.category_combo = QComboBox()
        self.subgroup_combo = QComboBox()
        self.tier_combo = QComboBox()
        self.sort_combo = QComboBox()
        for label, _key in SORT_MODES:
            self.sort_combo.addItem(label)
        self.priority_box = QCheckBox("Priority only")
        self.priority_box.setToolTip("Only stickers rated a priority for your hive colour (for All: any colour)")
        self.hide_limited_box = QCheckBox("Hide limited (tier 6)")
        self.show_secret_box = QCheckBox("Show secret stickers")
        self.show_secret_box.setChecked(self.state.show_secret)
        self.show_secret_box.setToolTip("Stickers that aren't in the in-game Sticker Index, such as the "
                                        "Play Button (YouTube) sticker and the Gamer Chat Icon")
        clear_btn = QPushButton("Clear filters")
        clear_btn.clicked.connect(self.clear_filters)
        settings_btn = QPushButton("⚙ Settings")
        settings_btn.clicked.connect(self.open_settings)

        self._filter_widgets = [self.search, self.category_combo, self.subgroup_combo, self.tier_combo,
                                self.sort_combo, self.priority_box, self.hide_limited_box, self.show_secret_box]
        for combo in (self.category_combo, self.subgroup_combo, self.tier_combo, self.sort_combo):
            combo.currentIndexChanged.connect(self._on_filters_changed)
            combo.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        for box in (self.priority_box, self.hide_limited_box, self.show_secret_box):
            box.toggled.connect(self._on_filters_changed)

        f1 = QHBoxLayout()
        f1.addWidget(QLabel("Hive:"))
        f1.addWidget(self.hive_combo)
        f1.addSpacing(8)
        f1.addWidget(self.search, 1)
        f1.addWidget(QLabel("Category:"))
        f1.addWidget(self.category_combo)
        f1.addWidget(QLabel("Group:"))
        f1.addWidget(self.subgroup_combo)
        f1.addWidget(QLabel("Tier:"))
        f1.addWidget(self.tier_combo)
        root.addLayout(f1)

        f2 = QHBoxLayout()
        f2.addWidget(QLabel("Sort:"))
        f2.addWidget(self.sort_combo)
        f2.addSpacing(12)
        f2.addWidget(self.priority_box)
        f2.addWidget(self.hide_limited_box)
        f2.addWidget(self.show_secret_box)
        f2.addStretch(1)
        f2.addWidget(clear_btn)
        f2.addWidget(settings_btn)
        root.addLayout(f2)

        # Tabs act as the status filter (Missing / Done / All) plus the Next-10 quick view.
        self.tabs = QTabWidget()
        self.proxies: dict[str, StickerProxy] = {}
        self.views: dict[str, QTableView] = {}
        self.delegate = PriorityDelegate(self.state, self)
        for mode in ("missing", "done", "all", "next"):
            proxy = StickerProxy(mode, self.state, self.progress, self)
            proxy.setSourceModel(self.model)
            self.proxies[mode] = proxy
            self.views[mode] = self._make_view(proxy)
            self.tabs.addTab(self.views[mode], mode)
        self.tabs.currentChanged.connect(self._on_tab_changed)

        self.detail = DetailPanel(self.icons, self.state)
        self.detail.stackedToggled.connect(self.model.set_stacked)

        self.splitter = QSplitter(Qt.Horizontal)
        self.splitter.addWidget(self.tabs)
        self.splitter.addWidget(self.detail)
        self.splitter.setStretchFactor(0, 3)
        self.splitter.setStretchFactor(1, 2)
        self.splitter.setSizes([880, 570])
        root.addWidget(self.splitter, 1)

        self.setCentralWidget(central)
        self.status_label = QLabel()
        self.statusBar().addWidget(self.status_label, 1)

    def _make_view(self, proxy: StickerProxy) -> QTableView:
        v = QTableView()
        v.setModel(proxy)
        v.setItemDelegateForColumn(COL_PRIO, self.delegate)
        v.setSelectionBehavior(QAbstractItemView.SelectRows)
        v.setSelectionMode(QAbstractItemView.SingleSelection)
        v.setEditTriggers(QAbstractItemView.NoEditTriggers)
        v.setIconSize(QSize(LIST_ICON, LIST_ICON))
        v.setAlternatingRowColors(True)
        v.setShowGrid(False)
        v.setWordWrap(False)
        v.setTextElideMode(Qt.ElideRight)
        v.verticalHeader().hide()
        v.verticalHeader().setSectionResizeMode(QHeaderView.Fixed)
        v.verticalHeader().setDefaultSectionSize(LIST_ICON + 6)
        hh = v.horizontalHeader()
        hh.setHighlightSections(False)
        for col, mode in ((COL_DONE, QHeaderView.ResizeToContents), (COL_NAME, QHeaderView.Interactive),
                          (COL_TIER, QHeaderView.ResizeToContents), (COL_PRIO, QHeaderView.Fixed),
                          (COL_GROUP, QHeaderView.Interactive), (COL_METHOD, QHeaderView.Stretch),
                          (COL_RANK, QHeaderView.ResizeToContents)):
            hh.setSectionResizeMode(col, mode)
        v.setColumnWidth(COL_NAME, 210)
        v.setColumnWidth(COL_GROUP, 150)
        v.selectionModel().currentRowChanged.connect(
            lambda cur, _prev, p=proxy: self._on_current_row(p, cur))
        return v

    def _build_menu(self):
        mb = self.menuBar()
        m_file = mb.addMenu("&File")
        self._action(m_file, "&Reload data", self.reload_data, "F5")
        self._action(m_file, "Open &data folder", self.open_data_folder)
        self._action(m_file, "Open &progress folder", lambda: self._open_folder(user_data_dir()))
        m_file.addSeparator()
        self._action(m_file, "&Export progress…", self.export_progress, "Ctrl+E")
        self._action(m_file, "&Import progress…", self.import_progress, "Ctrl+I")
        self._action(m_file, "Reset progress…", self.reset_progress)
        m_file.addSeparator()
        self._action(m_file, "&Settings…", self.open_settings, "Ctrl+,")
        m_file.addSeparator()
        self._action(m_file, "E&xit", self.close, "Alt+F4")

        m_view = mb.addMenu("&View")
        self.dark_action = self._action(m_view, "&Dark mode", self.toggle_dark, "Ctrl+Shift+D")
        self.dark_action.setCheckable(True)
        self.dark_action.setChecked(self.settings.dark_mode)
        m_view.addSeparator()
        self._action(m_view, f"Show &Next {NEXT_N} easiest missing", lambda: self.tabs.setCurrentIndex(3), "Ctrl+N")
        self._action(m_view, "&Find", lambda: (self.search.setFocus(), self.search.selectAll()), "Ctrl+F")

        m_st = mb.addMenu("&Sticker")
        self._action(m_st, "&Toggle stacked for selected", self.toggle_current, "Ctrl+D")

        m_help = mb.addMenu("&Help")
        self._action(m_help, "&What do these terms mean?", lambda: show_primer(self), "F1")
        self._action(m_help, "Check for &updates…", lambda: self.updates.check(manual=True))
        self._action(m_help, "&About && credits", self.show_about)

    def _action(self, menu, text, slot, shortcut=None) -> QAction:
        a = QAction(text, self)
        if shortcut:
            a.setShortcut(QKeySequence(shortcut))
        a.triggered.connect(slot)
        menu.addAction(a)
        return a

    # -- data loading --------------------------------------------------------------------
    def load_data(self, initial: bool = False) -> bool:
        try:
            data, warnings, outdated = load_sticker_data()
        except DataError as e:
            QMessageBox.critical(
                self, APP_TITLE,
                f"The sticker data couldn't be loaded:\n\n{e}\n\n"
                + ("Fix or delete the broken stickers.json and start the app again." if initial
                   else "The data that was already loaded is kept."))
            return False
        if warnings:
            QMessageBox.warning(
                self, APP_TITLE,
                "The stickers.json in the data folder next to the app couldn't be read, so the copy "
                "built into the app is used instead.\n\n" + "\n\n".join(warnings))

        if outdated is not None:
            QTimer.singleShot(0, lambda o=outdated: self._offer_data_upgrade(o))

        msg = self.progress.load_or_seed(data) if initial else ""
        self.data = data
        self.icons.set_dirs([data.dir, external_data_dir(), bundled_data_dir()])
        self.model.set_data(data)
        self._populate_filter_combos()

        where = "external data folder" if data.source == "external" else "built-in data"
        self.status_label.setText(
            f"{len(data.stickers)} entries · {where} ({data.version_text}) · "
            f"progress: {self.progress.path}" + (f" · {msg}" if msg else ""))
        self._refresh()
        self._show_detail(self.current_id if self.model.sticker(self.current_id) else None)
        return True

    def _offer_data_upgrade(self, outdated):
        """The external data folder holds an older schema: offer to replace it with the built-in copy."""
        folder = outdated.path.parent
        if QMessageBox.question(
                self, "Sticker data update",
                f"The data folder next to the app has older sticker data (schema {outdated.old_version}):\n"
                f"{folder}\n\nThe app is using its newer built-in data (schema {outdated.new_version}) instead, "
                "which fixes missing sources and missing hive priorities.\n\n"
                "Replace the old files in that folder with the new data now? The old stickers.json is kept "
                "as a backup. Your progress isn't affected.") != QMessageBox.Yes:
            self.statusBar().showMessage("Old external data ignored; using the built-in data.", 6000)
            return
        try:
            backup = folder / f"stickers.schema{outdated.old_version}.bak.json"
            shutil.copy2(outdated.path, backup)
            shutil.copytree(bundled_data_dir(), folder, dirs_exist_ok=True)
        except OSError as e:
            QMessageBox.critical(self, APP_TITLE, f"Couldn't update the data folder:\n{e}")
            return
        self.reload_data()

    def reload_data(self):
        if self.load_data(initial=False):
            self.statusBar().showMessage("Data reloaded.", 4000)

    def _populate_filter_combos(self):
        d = self.data

        def fill(combo: QComboBox, items):
            prev = combo.currentData()
            combo.blockSignals(True)
            combo.clear()
            combo.addItem("All", None)
            for label, value in items:
                combo.addItem(label, value)
            combo.setCurrentIndex(max(combo.findData(prev), 0) if prev is not None else 0)
            combo.blockSignals(False)

        fill(self.category_combo, [(category_label(c), c) for c in d.categories])
        fill(self.subgroup_combo, [(pretty(g), g) for g in d.sub_groups])
        fill(self.tier_combo, [(f"{t} · {d.tier_names[t]}", t) for t in sorted(d.tier_names)])

    # -- hive colour -----------------------------------------------------------------------
    def set_hive(self, choice: str, save: bool = True):
        if choice not in dict(HIVE_CHOICES):
            return
        if save:
            self.settings.hive_color = choice
        self.state.hive_color = choice
        self._apply_hive_ui()
        self._refresh()
        self.detail.render()

    def _apply_hive_ui(self):
        """Sync the toolbar dropdown and priority column with the current hive colour."""
        hive = self.state.hive_color
        self.hive_combo.blockSignals(True)
        self.hive_combo.setCurrentIndex(max(self.hive_combo.findData(hive), 0))
        self.hive_combo.blockSignals(False)
        for v in self.views.values():
            v.setColumnWidth(COL_PRIO, PriorityDelegate.column_width(v, hive))
            v.viewport().update()

    def open_settings(self):
        dlg = SettingsDialog(self.state.hive_color, self.settings.dark_mode, self.settings.include_derived,
                             self.settings.check_updates, self)
        if dlg.exec():
            hive, dark, include_derived, check_updates = dlg.values()
            if dark != self.settings.dark_mode:
                self.dark_action.setChecked(dark)
                self.toggle_dark(dark)
            self.settings.check_updates = check_updates
            self.settings.include_derived = include_derived
            self.state.include_derived = include_derived
            self.set_hive(hive)

    # -- filters ---------------------------------------------------------------------------
    def _on_filters_changed(self, *_):
        st = self.state
        st.text = self.search.text().strip()
        st.category = self.category_combo.currentData()
        st.sub_group = self.subgroup_combo.currentData()
        st.tier = self.tier_combo.currentData()
        st.priority_only = self.priority_box.isChecked()
        st.hide_limited = self.hide_limited_box.isChecked()
        st.show_secret = self.show_secret_box.isChecked()
        if st.show_secret != self.settings.show_secret:
            self.settings.show_secret = st.show_secret
        st.sort_key = SORT_MODES[max(self.sort_combo.currentIndex(), 0)][1]
        self._refresh()

    def clear_filters(self):
        for w in self._filter_widgets:
            w.blockSignals(True)
        self.search.clear()
        for combo in (self.category_combo, self.subgroup_combo, self.tier_combo, self.sort_combo):
            combo.setCurrentIndex(0)
        for box in (self.priority_box, self.hide_limited_box):
            box.setChecked(False)
        self.show_secret_box.setChecked(True)  # default: list them
        for w in self._filter_widgets:
            w.blockSignals(False)
        self._on_filters_changed()

    def _refresh(self):
        """Re-filter and re-sort every tab, then update tab titles and counts."""
        if self.data is None:
            return
        cands = [s for s in self.model.items
                 if not self.progress.is_stacked(s["id"]) and self.state.accepts(s, self.data)]
        cands.sort(key=key_difficulty)
        self.proxies["next"].allowed = {s["id"] for s in cands[:NEXT_N]}
        for proxy in self.proxies.values():
            proxy.refresh()
        titles = {"missing": "Missing", "done": "Done (stacked)", "all": "All"}
        for i, mode in enumerate(("missing", "done", "all")):
            self.tabs.setTabText(i, f"{titles[mode]} ({self.proxies[mode].rowCount()})")
        self.tabs.setTabText(3, f"Next {NEXT_N} easiest missing")
        self._update_counts()

    def _update_counts(self):
        d = self.data
        parts = []
        rows, done, total = progress_totals(d, self.progress.is_stacked, self.state.show_secret)
        for r in rows:
            frac = f"{r.done}/{r.total}"
            if r.complete:
                frac = f"<span style='color:#2e9d43'>{frac} ✔</span>"
            extra = (f" <span style='color:#888'>(incl. {r.secret_done}/{r.secret_total} secret)</span>"
                     if r.secret_total else "")
            parts.append(f"<b>{html.escape(category_label(r.category))}</b> {frac}{extra}")

        hive = self.state.hive_color
        prio = [s for s in d.stickers if (is_indexed(s) or self.state.show_secret)
                and is_priority(s, hive, self.state.include_derived)]
        prio_done = sum(1 for s in prio if self.progress.is_stacked(s["id"]))
        who = "any hive" if hive == "all" else f"{hive_label(hive)} hive"
        if not self.state.include_derived:
            who += ", community-rated only"
        bg, fg = PRIORITY_BADGE
        parts.append(f"<span style='background:{bg}; color:{fg}'>&nbsp;★ Priority stickers ({who}): "
                     f"{prio_done}/{len(prio)} done&nbsp;</span>")

        self.counts_label.setText(" &nbsp;·&nbsp; ".join(parts))
        secret_note = ("The 2 secret stickers (Play Button, Gamer Chat Icon) aren't in the in-game Sticker "
                       "Index, but they can be stacked, so they count here. Untick “Show secret stickers” "
                       "to leave them out." if self.state.show_secret else
                       "Secret stickers are left out (tick “Show secret stickers” to count them).")
        self.counts_label.setToolTip(secret_note)
        self.overall_bar.setToolTip(secret_note)
        self.overall_bar.setMaximum(max(total, 1))
        self.overall_bar.setValue(done)

    # -- selection / detail ------------------------------------------------------------------
    def _on_current_row(self, proxy: StickerProxy, current: QModelIndex):
        if current.isValid():
            self._show_detail(self.model.items[proxy.mapToSource(current).row()]["id"])

    def _on_tab_changed(self, _i):
        view = self.tabs.currentWidget()
        if isinstance(view, QTableView) and view.currentIndex().isValid():
            self._on_current_row(view.model(), view.currentIndex())

    def _show_detail(self, sid: str | None):
        self.current_id = sid
        s = self.model.sticker(sid)
        self.detail.show_sticker(s, self.progress.is_stacked(sid) if s else False)

    def _after_toggle(self, sid: str, value: bool):
        """Re-filter so the sticker moves between tabs, but keep the detail pane on it."""
        keep = self.current_id
        self._refresh()
        view = self.tabs.currentWidget()
        if isinstance(view, QTableView):
            row = self.model.row_of(keep) if keep else None
            idx = (view.model().mapFromSource(self.model.index(row, COL_NAME))
                   if row is not None else QModelIndex())
            view.selectionModel().blockSignals(True)
            if idx.isValid():
                view.setCurrentIndex(idx)
            else:
                view.clearSelection()
                view.setCurrentIndex(QModelIndex())
            view.selectionModel().blockSignals(False)
            view.viewport().update()
        if keep:
            self.current_id = keep
            self.detail.set_stacked_state(self.progress.is_stacked(keep))
        name = (self.model.sticker(sid) or {}).get("name", sid)
        self.statusBar().showMessage(f"{name}: {'stacked ✔' if value else 'not stacked'} (saved)", 3000)

    def toggle_current(self):
        if self.model.sticker(self.current_id):
            self.model.set_stacked(self.current_id, not self.progress.is_stacked(self.current_id))

    # -- progress file actions ------------------------------------------------------------------
    def export_progress(self):
        default = str(Path.home() / f"bss_sticker_progress_{datetime.date.today():%Y-%m-%d}.json")
        path, _ = QFileDialog.getSaveFileName(self, "Export progress", default, "JSON files (*.json)")
        if not path:
            return
        try:
            atomic_write_json(Path(path), self.progress.to_json())
            self.statusBar().showMessage(f"Progress exported to {path}", 5000)
        except OSError as e:
            QMessageBox.critical(self, APP_TITLE, f"Export failed:\n{e}")

    def import_progress(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import progress", str(Path.home()), "JSON files (*.json)")
        if not path:
            return
        try:
            stacked = ProgressStore.parse(json.loads(Path(path).read_text(encoding="utf-8-sig")))
        except Exception as e:
            QMessageBox.critical(self, "Import progress", f"That file isn't a valid progress file:\n\n{e}")
            return
        known = set(self.data.by_id)
        valid = {k for k in stacked if k in known}
        unknown = len(stacked) - len(valid)
        if stacked and not valid:
            QMessageBox.warning(self, "Import progress",
                                "None of the stickers in that file match the current data, so nothing was imported.")
            return

        box = QMessageBox(self)
        box.setWindowTitle("Import progress")
        box.setIcon(QMessageBox.Question)
        box.setText(f"The file marks <b>{len(valid)}</b> stickers as stacked."
                    + (f"<br>{unknown} unknown sticker id(s) in it will be ignored." if unknown else ""))
        box.setInformativeText(
            f"<b>Merge</b>: add them to your current progress ({self.progress.count()} stacked).<br>"
            "<b>Replace</b>: make your progress exactly match the file.")
        merge_btn = box.addButton("Merge", QMessageBox.AcceptRole)
        replace_btn = box.addButton("Replace", QMessageBox.DestructiveRole)
        box.addButton(QMessageBox.Cancel)
        box.setDefaultButton(merge_btn)
        box.exec()
        clicked = box.clickedButton()
        if clicked is merge_btn:
            added = self.progress.apply_import(valid, replace=False)
            msg = (f"Merged: {added} more sticker(s) marked as stacked "
                   f"({self.progress.count()} stacked in total).")
        elif clicked is replace_btn:
            n = self.progress.apply_import(valid, replace=True)
            msg = f"Replaced: your progress now has {n} stacked sticker(s)."
        else:
            return
        self._progress_replaced(msg)
        QMessageBox.information(self, "Import progress", msg)

    def reset_progress(self):
        if QMessageBox.warning(
                self, "Reset progress",
                "Reset your progress?\n\nThis unticks everything and starts again from "
                "progress_initial.json (empty for a new install). Export first if you want a backup.",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        self._progress_replaced("Progress reset: " + self.progress.seed(self.data) + ".")

    def _progress_replaced(self, message: str):
        self.model.refresh_all()
        self._refresh()
        self._show_detail(self.current_id)
        self.statusBar().showMessage(message, 6000)

    # -- misc ------------------------------------------------------------------------------------
    def toggle_dark(self, checked: bool):
        self.settings.dark_mode = bool(checked)
        apply_theme(QApplication.instance(), bool(checked))
        self.detail.render()

    def open_data_folder(self):
        """Open data/ next to the app; offer to create an editable copy if there isn't one yet."""
        ext = external_data_dir()
        if not (ext / "stickers.json").is_file():
            if QMessageBox.question(
                    self, "Open data folder",
                    f"There's no data folder next to the app yet:\n{ext}\n\n"
                    "Create one with an editable copy of the built-in data? The app will then load "
                    "stickers.json and icons from there, so you can update them without rebuilding.") \
                    != QMessageBox.Yes:
                return
            try:
                shutil.copytree(bundled_data_dir(), ext, dirs_exist_ok=True)
            except OSError as e:
                QMessageBox.critical(self, APP_TITLE, f"Couldn't create the data folder:\n{e}")
                return
            self.reload_data()
        self._open_folder(ext)

    def _open_folder(self, path: Path):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def show_about(self):
        AboutDialog(self.data, self.progress.path, self).exec()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def _excepthook(exc_type, exc, tb):
    """The windowed .exe has no console: log unexpected errors and show them in a dialog."""
    text = "".join(traceback.format_exception(exc_type, exc, tb))
    try:
        with open(user_data_dir() / "error.log", "a", encoding="utf-8") as f:
            f.write(f"\n--- {now_iso()} ---\n{text}")
    except OSError:
        pass
    if QApplication.instance() is not None:
        QMessageBox.critical(None, APP_TITLE, f"Unexpected error (also written to error.log):\n\n{text[-2000:]}")
    elif sys.__excepthook__:
        sys.__excepthook__(exc_type, exc, tb)


def main() -> int:
    sys.excepthook = _excepthook
    app = QApplication(sys.argv)
    app.setApplicationName(APP_TITLE)
    settings = Settings(user_data_dir() / "settings.json")
    apply_theme(app, settings.dark_mode)
    try:
        win = MainWindow(settings)
    except SystemExit:
        return 1
    win.show()
    QTimer.singleShot(0, win.first_run_if_needed)
    QTimer.singleShot(2000, win.updates.check_on_startup)
    return app.exec()
