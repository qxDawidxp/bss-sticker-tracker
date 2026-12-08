"""Dialogs: first-run welcome, settings, about/credits and the in-app primer."""

from __future__ import annotations

import html

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QTextBrowser,
    QVBoxLayout,
)

from . import APP_TITLE, REPO_URL, __version__
from .core import HIVE_CHIP_COLORS, HIVE_CHOICES, StickerData, resources_dir

DISCLAIMER = (
    "BSS Sticker Tracker is an unofficial fan-made tool. It is not affiliated with, endorsed by, "
    "or sponsored by Onett, Onett Games, Bee Swarm Simulator, or Roblox. Bee Swarm Simulator and "
    "Roblox are trademarks of their respective owners. Data may be incomplete or out of date; "
    "check the in-game Sticker Index."
)

WIKI_URL = "https://bee-swarm-simulator.fandom.com/"
CC_BY_SA_URL = "https://creativecommons.org/licenses/by-sa/3.0/"
PRIORITY_SHEET_URL = "https://docs.google.com/spreadsheets/d/18aFwINBhPip9QwW8vT5Wm_VQKFQQ5ipjL7N-68lXjzc"
BLUE_SHEET_URL = "https://docs.google.com/spreadsheets/d/1wmk66W3HmubRozLEEcPiQ4A3bSui6S25bommqqKtlQA"

DERIVED_TOOLTIP_SETTINGS = (
    "Playstyle and Derived priorities are not rated by the community sheet: Playstyle ratings come from "
    "what each hive colour's bees and boosts actually use, Derived ones from how the same boost is rated "
    "for similar stickers. When this is off they get no badge and don't count for the Priority only "
    "filter, the Priority first sort or the counter.")

HIVE_DESCRIPTIONS = {
    "red": "Red hive",
    "blue": "Blue hive",
    "white": "White hive",
    "all": "All / not sure (show the priority for every colour)",
}


def hive_chip_html(colour: str, text: str | None = None) -> str:
    bg, fg, _border = HIVE_CHIP_COLORS[colour]
    label = html.escape(text or colour.title())
    return f"<span style='background:{bg}; color:{fg}; font-weight:bold'>&nbsp;{label}&nbsp;</span>"


# ---------------------------------------------------------------------------
# Primer ("What do these terms mean?")
# ---------------------------------------------------------------------------

class PrimerWindow(QDialog):
    """Non-modal window showing resources/primer.md (easy to edit without touching code)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("What do these terms mean?")
        self.resize(780, 760)
        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        path = resources_dir() / "primer.md"
        try:
            browser.setMarkdown(path.read_text(encoding="utf-8"))
        except OSError:
            browser.setPlainText(f"The primer file is missing: {path}")
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.close)
        lay = QVBoxLayout(self)
        lay.addWidget(browser)
        lay.addWidget(buttons)


_primer: PrimerWindow | None = None


def show_primer(parent=None) -> None:
    """Open (or raise) the single primer window."""
    global _primer
    if _primer is None:
        _primer = PrimerWindow(parent)
    _primer.show()
    _primer.raise_()
    _primer.activateWindow()


# ---------------------------------------------------------------------------
# First-run welcome
# ---------------------------------------------------------------------------

class WelcomeDialog(QDialog):
    """Asks once: 'Which hive colour do you play?'"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Welcome to {APP_TITLE}")
        self.setMinimumWidth(520)

        title = QLabel("<h2>Welcome!</h2><p style='font-size:11pt'><b>Which hive colour do you play?</b></p>")
        title.setTextFormat(Qt.RichText)

        self.group = QButtonGroup(self)
        radios = QVBoxLayout()
        for value, _label in HIVE_CHOICES:
            rb = QRadioButton(HIVE_DESCRIPTIONS[value])
            rb.setProperty("hive", value)
            f = rb.font()
            f.setPointSize(f.pointSize() + 1)
            rb.setFont(f)
            self.group.addButton(rb)
            radios.addWidget(rb)

        note = QLabel("This decides which stickers get the <b>“Priority for your hive”</b> badge. "
                      "You can change it any time in <b>Settings</b> or with the <b>Hive</b> dropdown "
                      "in the toolbar.<br><br>Priority ratings come from community guides; they're advice, "
                      "not official.")
        note.setWordWrap(True)
        note.setTextFormat(Qt.RichText)

        terms = QPushButton("What do these terms mean?")
        terms.clicked.connect(lambda: show_primer(self.parent()))

        disclaimer = QLabel(DISCLAIMER)
        disclaimer.setWordWrap(True)
        disclaimer.setStyleSheet("color: #888; font-size: 8pt;")

        self.buttons = QDialogButtonBox()
        self.ok = self.buttons.addButton("Continue", QDialogButtonBox.AcceptRole)
        self.ok.setEnabled(False)
        self.buttons.accepted.connect(self.accept)
        self.group.buttonClicked.connect(lambda _b: self.ok.setEnabled(True))

        lay = QVBoxLayout(self)
        lay.addWidget(title)
        lay.addLayout(radios)
        lay.addSpacing(6)
        lay.addWidget(note)
        row = QHBoxLayout()
        row.addWidget(terms)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addSpacing(6)
        lay.addWidget(disclaimer)
        lay.addWidget(self.buttons)

    def choice(self) -> str | None:
        b = self.group.checkedButton()
        return b.property("hive") if b else None


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

class SettingsDialog(QDialog):
    def __init__(self, hive: str, dark: bool, include_derived: bool = True, check_updates: bool = True,
                 parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.hive_combo = QComboBox()
        for value, label in HIVE_CHOICES:
            self.hive_combo.addItem(HIVE_DESCRIPTIONS[value] if value == "all" else label, value)
        self.hive_combo.setCurrentIndex(max(self.hive_combo.findData(hive), 0))
        self.dark_box = QCheckBox("Dark mode")
        self.dark_box.setChecked(dark)
        self.derived_box = QCheckBox("Include derived (estimated) priorities")
        self.derived_box.setChecked(include_derived)
        self.derived_box.setToolTip(DERIVED_TOOLTIP_SETTINGS)
        self.updates_box = QCheckBox("Check GitHub for a new version at startup")
        self.updates_box.setChecked(check_updates)

        form = QFormLayout()
        form.addRow("Hive colour:", self.hive_combo)
        form.addRow("", self.derived_box)
        form.addRow("", self.dark_box)
        form.addRow("", self.updates_box)
        hint = QLabel("The hive colour controls the “Priority for your hive” badges, the "
                      "<i>Priority only</i> filter, the <i>Priority first</i> sort and the priority counter. "
                      "<b>Playstyle</b> and <b>Derived</b> priorities are estimates for stickers the community "
                      "sheet doesn't rate for that colour; untick the box to ignore them everywhere.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #888;")

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(hint)
        lay.addWidget(buttons)
        self.setMinimumWidth(420)

    def values(self) -> tuple[str, bool, bool, bool]:
        return (self.hive_combo.currentData(), self.dark_box.isChecked(),
                self.derived_box.isChecked(), self.updates_box.isChecked())


# ---------------------------------------------------------------------------
# About & credits
# ---------------------------------------------------------------------------

def about_html(data: StickerData | None, progress_path) -> str:
    def link(url, text=None):
        return f"<a href='{html.escape(url)}'>{html.escape(text or url)}</a>"

    meta = data.meta if data else {}
    if data:
        where = ("the external data folder next to the app" if data.source == "external"
                 else "the copy built into the app")
        data_html = (f"Data version: {html.escape(data.version_text)}<br>"
                     f"Using {where}:<br><code>{html.escape(str(data.path))}</code>")
    else:
        data_html = "No data loaded."

    sources = [str(s) for s in meta.get("sources") or []]
    hp = meta.get("hive_priority") if isinstance(meta.get("hive_priority"), dict) else {}
    sources += [str(s) for s in hp.get("sources") or []]
    sources_html = "".join(f"<li>{html.escape(s)}</li>" for s in sources)

    return f"""
<h2>{APP_TITLE} {html.escape(__version__)}</h2>
<p><b>Unofficial fan-made tool.</b> Source code: {link(REPO_URL)} (MIT licence).</p>

<h3>Data</h3>
<p>{data_html}<br>Your progress: <code>{html.escape(str(progress_path))}</code></p>

<h3>Credits and licences</h3>
<p><b>Sticker data</b> (names, flavor text, stack boosts and rewards, obtain methods, odds, printer egg odds,
index order) is derived from the {link(WIKI_URL, "Bee Swarm Simulator Wiki on Fandom")}, licensed under
{link(CC_BY_SA_URL, "CC BY-SA 3.0")}. It was restructured, normalized and scored for this app, and the
derived data is shared under the same licence (see <i>DATA_LICENSE.md</i> in the data folder).</p>

<p><b>Hive priorities</b> come from <b>community guides</b> and are <b>advice, not official</b>:</p>
<ul>
<li>the community {link(PRIORITY_SHEET_URL, "“Sticker Priority Guide (for all Hives)”")} Google Sheet
(Blue, White and Red tabs, linked from the <i>Definitive Blue Hive Guide</i>), marked <b>Community</b></li>
<li>the <i>HeroBSS Red Boost Guide</i> stat list (red hives), also marked <b>Community</b></li>
<li>a blue-hive cross-check: {link(BLUE_SHEET_URL, "“Sticker Stack Priority for Blue Hives”")} by baspas and pinecheese</li>
</ul>
<p>Values marked <b>Playstyle</b> or <b>Derived</b> (outlined badge, “~”) are <b>estimates</b> made for this data set
where the community sheet doesn't rate a sticker for that colour. <b>Playstyle</b> ratings follow what that hive
colour's bees and boosts actually use (for example goo and honey tokens favour white, flames and crit favour red,
bubbles and hive conversion favour blue); <b>Derived</b> ones follow how the same boost is rated for similar
stickers. They are not community-rated and not official advice. You can hide them in Settings.</p>
<p>These ratings are the original authors' work; the app only shows a summary of them. Authors who want
their information changed or removed can {link(REPO_URL + "/issues", "open an issue")}.</p>

<p><b>Sticker icons</b> are game art from Bee Swarm Simulator, © Onett / Onett Games, taken from the wiki.
They are used for identification only. They are not covered by the MIT or CC licences, and no ownership is
claimed.</p>

<p><b>Difficulty tiers</b> are a documented heuristic computed for this data set, not game data.</p>

<h3>Disclaimer</h3>
<p>{html.escape(DISCLAIMER)}</p>

<h3>Sources listed in the data file</h3>
<ul>{sources_html or "<li>unknown</li>"}</ul>
"""


class AboutDialog(QDialog):
    def __init__(self, data: StickerData | None, progress_path, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"About {APP_TITLE}")
        self.resize(720, 720)
        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        browser.setHtml(about_html(data, progress_path))
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        terms = buttons.addButton("What do these terms mean?", QDialogButtonBox.HelpRole)
        terms.clicked.connect(lambda: show_primer(self.parent()))
        lay = QVBoxLayout(self)
        lay.addWidget(browser)
        lay.addWidget(buttons)
