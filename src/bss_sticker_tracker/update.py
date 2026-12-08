"""Qt-free update logic: ask GitHub for the latest release, download and swap the exe.

Flow (driven by ``updater.py``):

1. ``fetch_latest()`` reads ``/repos/<owner>/<repo>/releases/latest`` from the GitHub API.
2. ``is_newer()`` compares its tag (``v1.2.3``) with ``__version__``.
3. ``download()`` saves the ``.exe`` asset next to the running exe and checks its size,
   its SHA-256 (GitHub publishes a ``digest`` for every release asset) and the ``MZ`` header.
4. ``install()`` renames the running exe to ``*.old`` (Windows allows renaming a running
   exe, just not overwriting it), moves the download into place and the app restarts.
   ``cleanup_old()`` deletes the ``*.old`` file on the next start.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.request
from pathlib import Path

from . import APP_NAME, REPO_URL, __version__

TIMEOUT = 15  # seconds per network call
EXE_ASSET_SUFFIX = ".exe"


def api_url() -> str:
    """GitHub API URL for the latest release. BSS_TRACKER_UPDATE_API overrides it (testing)."""
    override = os.environ.get("BSS_TRACKER_UPDATE_API")
    if override:
        return override
    owner_repo = REPO_URL.rstrip("/").split("github.com/", 1)[1]
    return f"https://api.github.com/repos/{owner_repo}/releases/latest"


def parse_version(text) -> tuple[int, ...] | None:
    """'v1.2.3' / '1.2' -> (1, 2, 3) / (1, 2, 0). Pre-release suffixes are ignored; junk -> None."""
    m = re.match(r"^\s*v?(\d+)(?:\.(\d+))?(?:\.(\d+))?", str(text or ""))
    if not m:
        return None
    return tuple(int(g or 0) for g in m.groups())


def is_newer(latest, current=__version__) -> bool:
    a, b = parse_version(latest), parse_version(current)
    return a is not None and b is not None and a > b


class UpdateError(Exception):
    pass


class ReleaseInfo:
    """The parts of a GitHub release the updater needs."""

    def __init__(self, obj: dict):
        if not isinstance(obj, dict) or not obj.get("tag_name"):
            raise UpdateError("GitHub returned no release information")
        self.tag = str(obj["tag_name"])
        self.version = ".".join(map(str, parse_version(self.tag) or ())) or self.tag
        self.page_url = str(obj.get("html_url") or REPO_URL + "/releases/latest")
        self.notes = str(obj.get("body") or "").strip()
        self.name = str(obj.get("name") or self.tag)
        self.exe_url = self.exe_name = self.sha256 = None
        self.exe_size = None
        for a in obj.get("assets") or []:
            if not isinstance(a, dict) or not str(a.get("name", "")).lower().endswith(EXE_ASSET_SUFFIX):
                continue
            self.exe_name = str(a["name"])
            self.exe_url = a.get("browser_download_url")
            self.exe_size = a.get("size") if isinstance(a.get("size"), int) else None
            digest = str(a.get("digest") or "")
            if digest.lower().startswith("sha256:"):
                self.sha256 = digest.split(":", 1)[1].lower()
            break

    @property
    def can_self_install(self) -> bool:
        """Only offered when there's an exe to download and a checksum to verify it with."""
        return bool(self.exe_url and self.sha256)


def _request(url: str) -> urllib.request.Request:
    return urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{APP_NAME}/{__version__}",
    })


def fetch_latest(url: str | None = None) -> ReleaseInfo:
    try:
        with urllib.request.urlopen(_request(url or api_url()), timeout=TIMEOUT) as r:
            return ReleaseInfo(json.loads(r.read().decode("utf-8")))
    except UpdateError:
        raise
    except Exception as e:  # network down, rate limit, bad JSON...
        raise UpdateError(f"Couldn't reach GitHub: {e}") from e


def download(info: ReleaseInfo, dest: Path, progress=None, cancelled=None) -> Path:
    """Download the release exe to ``dest`` and verify it. Deletes the file on any failure.

    ``progress(done_bytes, total_bytes)`` is called as data arrives; ``cancelled()`` returning
    True stops the download.
    """
    if not info.can_self_install:
        raise UpdateError("This release has no verifiable exe to download.")
    dest = Path(dest)
    sha = hashlib.sha256()
    done = 0
    try:
        req = urllib.request.Request(info.exe_url, headers={"User-Agent": f"{APP_NAME}/{__version__}"})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r, open(dest, "wb") as f:
            total = info.exe_size or int(r.headers.get("Content-Length") or 0)
            while True:
                if cancelled and cancelled():
                    raise UpdateError("Download cancelled.")
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                sha.update(chunk)
                done += len(chunk)
                if progress:
                    progress(done, total)
        if info.exe_size is not None and done != info.exe_size:
            raise UpdateError(f"Download incomplete ({done:,} of {info.exe_size:,} bytes).")
        if sha.hexdigest() != info.sha256:
            raise UpdateError("The downloaded file failed its checksum check, so it wasn't installed.")
        with open(dest, "rb") as f:
            if f.read(2) != b"MZ":
                raise UpdateError("The downloaded file isn't a Windows program.")
        return dest
    except BaseException as e:
        try:
            dest.unlink()
        except OSError:
            pass
        if isinstance(e, UpdateError):
            raise
        if isinstance(e, Exception):
            raise UpdateError(f"Download failed: {e}") from e
        raise


def old_path(exe: Path) -> Path:
    return Path(str(exe) + ".old")


def download_path(exe: Path) -> Path:
    return Path(str(exe) + ".download")


def folder_writable(folder: Path) -> bool:
    probe = Path(folder) / f".{APP_NAME}-write-test"
    try:
        probe.write_bytes(b"")
        probe.unlink()
        return True
    except OSError:
        return False


def install(new_exe: Path, exe: Path) -> None:
    """Swap the verified download into place. Rolls back if the second step fails."""
    exe, new_exe, old = Path(exe), Path(new_exe), old_path(Path(exe))
    try:
        if old.exists():
            old.unlink()
    except OSError:
        pass  # an older .old still in use; the rename below then fails and we report it
    try:
        os.replace(exe, old)
    except OSError as e:
        raise UpdateError(f"Couldn't replace the running app: {e}") from e
    try:
        os.replace(new_exe, exe)
    except OSError as e:
        os.replace(old, exe)  # roll back
        raise UpdateError(f"Couldn't move the new version into place: {e}") from e


def clean_child_env(environ, meipass: str | None) -> dict:
    """Environment for starting a fresh copy of the app from inside the running one.

    A PyInstaller one-file exe unpacks itself to a temporary _MEIxxxx folder and passes its
    location to child processes through environment variables. Started with those, the new
    exe would try to load Qt from the *old* process's folder, which is deleted as the old
    process exits ("DLL load failed while importing QtCore"). So: ask the bootloader for a
    clean start, and drop every variable that points into the old folder.
    """
    env = {k: v for k, v in dict(environ).items()
           if not k.upper().startswith("_PYI_") and k.upper() != "_MEIPASS2"}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    if meipass:
        old = os.path.normcase(os.path.normpath(meipass))
        for k, v in list(env.items()):
            if k == "PYINSTALLER_RESET_ENVIRONMENT" or old not in os.path.normcase(v):
                continue
            parts = [p for p in v.split(os.pathsep)
                     if p and old not in os.path.normcase(os.path.normpath(p))]
            if parts and k.upper() == "PATH":
                env[k] = os.pathsep.join(parts)
            else:
                del env[k]
    return env


def relaunch(exe: Path) -> None:
    """Start ``exe`` as a new, independent process with a clean environment."""
    import subprocess
    import sys

    flags = 0
    if os.name == "nt":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    subprocess.Popen([str(exe)], cwd=str(Path(exe).parent), close_fds=True, creationflags=flags,
                     env=clean_child_env(os.environ, getattr(sys, "_MEIPASS", None)),
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def cleanup_old(exe: Path) -> None:
    """Remove leftovers of a previous update (called at startup)."""
    for p in (old_path(Path(exe)), download_path(Path(exe))):
        try:
            if p.exists():
                p.unlink()
        except OSError:
            pass
