"""Qt side of the updater: background check at startup, the "new version" prompt,
download progress and restart. Network work runs on worker threads; results come back
to the GUI thread through Qt signals.
"""

from __future__ import annotations

import html
import sys
import threading
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QMessageBox, QProgressDialog

from . import APP_TITLE, __version__
from . import update
from .core import is_frozen, now_iso


class UpdateManager(QObject):
    _checked = Signal(object, bool)       # ReleaseInfo or UpdateError, manual?
    _progress = Signal(int, int)          # bytes done, bytes total
    _downloaded = Signal(object, object)  # ReleaseInfo, Path or UpdateError

    def __init__(self, window, settings):
        super().__init__(window)
        self.window = window
        self.settings = settings
        self.busy = False
        self._cancel = False
        self._dialog: QProgressDialog | None = None
        self._checked.connect(self._on_checked)
        self._progress.connect(self._on_progress)
        self._downloaded.connect(self._on_downloaded)
        if is_frozen():
            update.cleanup_old(Path(sys.executable))

    # -- checking ------------------------------------------------------------------
    def check_on_startup(self):
        if self.settings.check_updates:
            self.check(manual=False)

    def check(self, manual: bool = True):
        if self.busy:
            return
        self.busy = True
        if manual:
            self.window.statusBar().showMessage("Checking GitHub for a newer version…")

        def work():
            try:
                result = update.fetch_latest()
            except update.UpdateError as e:
                result = e
            self._checked.emit(result, manual)

        threading.Thread(target=work, daemon=True).start()

    def _record(self, text: str):
        """Remember the last check in settings.json (handy when someone reports a problem)."""
        self.settings.values["last_update_check"] = {"time": now_iso(), "result": text}
        self.settings.save()

    def _on_checked(self, result, manual: bool):
        self.busy = False
        self._record(str(result) if isinstance(result, update.UpdateError)
                     else f"latest release {result.tag}, running {__version__}")
        if isinstance(result, update.UpdateError):
            if manual:
                QMessageBox.warning(self.window, "Check for updates", str(result))
            self.window.statusBar().showMessage("Update check failed (offline?).", 4000)
            return
        info: update.ReleaseInfo = result
        if not update.is_newer(info.tag):
            if manual:
                QMessageBox.information(self.window, "Check for updates",
                                        f"You have the latest version ({__version__}).")
            self.window.statusBar().showMessage(f"{APP_TITLE} {__version__} is up to date.", 4000)
            return
        if not manual and self.settings.skipped_version == info.version:
            return
        if not manual and QApplication.activeModalWidget() is not None:
            # e.g. the first-run welcome dialog is open: ask again once it's closed
            QTimer.singleShot(3000, lambda: self._on_checked(info, False))
            return
        self.prompt(info)

    # -- the prompt --------------------------------------------------------------------
    def can_self_install(self, info: update.ReleaseInfo) -> bool:
        return (is_frozen() and info.can_self_install
                and update.folder_writable(Path(sys.executable).parent))

    def prompt(self, info: update.ReleaseInfo):
        box = QMessageBox(self.window)
        box.setWindowTitle("Update available")
        box.setIcon(QMessageBox.Information)
        box.setText(f"<b>{html.escape(APP_TITLE)} {html.escape(info.version)}</b> is available. "
                    f"You have {html.escape(__version__)}.")
        self_install = self.can_self_install(info)
        box.setInformativeText(
            "Your progress and settings are kept when you update."
            + ("<br>The app will download the new version, then restart." if self_install else
               "<br>Download the new <b>BSSStickerTracker.exe</b> from the release page and "
               "replace this one."))
        if info.notes:
            box.setDetailedText(info.notes[:4000])
        update_btn = box.addButton("Update now" if self_install else "Open download page",
                                   QMessageBox.AcceptRole)
        page_btn = box.addButton("What's new?", QMessageBox.HelpRole) if self_install else None
        skip_btn = box.addButton("Skip this version", QMessageBox.RejectRole)
        box.addButton("Later", QMessageBox.RejectRole)
        box.setDefaultButton(update_btn)
        box.exec()
        clicked = box.clickedButton()
        if clicked is update_btn:
            if self_install:
                self.start_download(info)
            else:
                QDesktopServices.openUrl(QUrl(info.page_url))
        elif page_btn is not None and clicked is page_btn:
            QDesktopServices.openUrl(QUrl(info.page_url))
        elif clicked is skip_btn:
            self.settings.skipped_version = info.version
            self.window.statusBar().showMessage(
                f"Version {info.version} skipped. Help → Check for updates still finds it.", 6000)

    # -- download + install --------------------------------------------------------------
    def start_download(self, info: update.ReleaseInfo):
        self.busy = True
        self._cancel = False
        dlg = QProgressDialog(f"Downloading {APP_TITLE} {info.version}…", "Cancel", 0, 100, self.window)
        dlg.setWindowTitle("Updating")
        dlg.setMinimumDuration(0)
        dlg.setAutoClose(False)
        dlg.setAutoReset(False)
        dlg.canceled.connect(self._request_cancel)
        dlg.setValue(0)
        dlg.show()
        self._dialog = dlg
        dest = update.download_path(Path(sys.executable))

        def work():
            try:
                result = update.download(info, dest, progress=self._progress.emit,
                                         cancelled=lambda: self._cancel)
            except update.UpdateError as e:
                result = e
            self._downloaded.emit(info, result)

        threading.Thread(target=work, daemon=True).start()

    def _request_cancel(self):
        self._cancel = True

    def _on_progress(self, done: int, total: int):
        if self._dialog is not None and total > 0:
            self._dialog.setValue(min(100, done * 100 // total))
            self._dialog.setLabelText(f"Downloading… {done / 1e6:.1f} of {total / 1e6:.1f} MB")

    def _on_downloaded(self, info: update.ReleaseInfo, result):
        self.busy = False
        if self._dialog is not None:
            self._dialog.close()
            self._dialog = None
        if isinstance(result, update.UpdateError):
            if not self._cancel:
                self._failed(info, str(result))
            return
        exe = Path(sys.executable)
        try:
            update.install(result, exe)
        except update.UpdateError as e:
            self._failed(info, str(e))
            return
        QMessageBox.information(self.window, "Update installed",
                                f"{APP_TITLE} {info.version} is installed. The app will now restart.")
        self.window.close()  # saves window layout
        try:
            update.relaunch(exe)  # clean environment, see update.clean_child_env
        except OSError as e:
            QMessageBox.warning(None, "Update installed",
                                f"The update is installed, but the app couldn't restart itself ({e}).\n\n"
                                "Please start it again.")
        QApplication.quit()

    def _failed(self, info: update.ReleaseInfo, message: str):
        if QMessageBox.warning(
                self.window, "Update failed",
                f"{message}\n\nYour current version still works. Open the release page to download "
                "the new version by hand?", QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            QDesktopServices.openUrl(QUrl(info.page_url))
