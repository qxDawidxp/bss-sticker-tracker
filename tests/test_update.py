"""Tests for the Qt-free update logic (no network: a local HTTP server stands in for GitHub)."""

import hashlib
import http.server
import json
import threading

import pytest

from bss_sticker_tracker import update

EXE_BYTES = b"MZ" + b"\x00fake exe payload " * 5000


def release(tag="v9.9.9", payload=EXE_BYTES, url="http://x/BSSStickerTracker.exe", digest=None):
    return {
        "tag_name": tag, "html_url": "https://example.invalid/release", "body": "notes",
        "assets": [
            {"name": "BSSStickerTracker-data.zip", "browser_download_url": "http://x/data.zip", "size": 1},
            {"name": "BSSStickerTracker.exe", "browser_download_url": url, "size": len(payload),
             "digest": digest or "sha256:" + hashlib.sha256(payload).hexdigest()},
        ],
    }


@pytest.fixture
def server():
    """Serves /latest (release JSON) and /BSSStickerTracker.exe from memory."""
    files = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            body = files.get(self.path)
            if body is None:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    yield base, files
    srv.shutdown()


def test_versions():
    assert update.parse_version("v1.2.3") == (1, 2, 3)
    assert update.parse_version("1.2") == (1, 2, 0)
    assert update.parse_version("nope") is None
    assert update.is_newer("v1.0.10", "1.0.9")
    assert not update.is_newer("v1.0.0", "1.0.0")
    assert not update.is_newer("garbage", "1.0.0")


def test_release_info_picks_exe_and_digest():
    info = update.ReleaseInfo(release())
    assert info.version == "9.9.9" and info.exe_name == "BSSStickerTracker.exe"
    assert info.sha256 == hashlib.sha256(EXE_BYTES).hexdigest() and info.can_self_install
    no_digest = release()
    del no_digest["assets"][1]["digest"]
    assert not update.ReleaseInfo(no_digest).can_self_install
    with pytest.raises(update.UpdateError):
        update.ReleaseInfo({})


def test_api_url_points_at_repo(monkeypatch):
    monkeypatch.delenv("BSS_TRACKER_UPDATE_API", raising=False)
    assert update.api_url() == "https://api.github.com/repos/qxDawidxp/bss-sticker-tracker/releases/latest"


def test_fetch_and_download(server, tmp_path):
    base, files = server
    files["/latest"] = json.dumps(release(url=base + "/BSSStickerTracker.exe")).encode()
    files["/BSSStickerTracker.exe"] = EXE_BYTES
    info = update.fetch_latest(base + "/latest")
    seen = []
    out = update.download(info, tmp_path / "new.exe", progress=lambda d, t: seen.append((d, t)))
    assert out.read_bytes() == EXE_BYTES and seen[-1] == (len(EXE_BYTES), len(EXE_BYTES))


def test_bad_checksum_is_rejected_and_deleted(server, tmp_path):
    base, files = server
    files["/BSSStickerTracker.exe"] = EXE_BYTES
    info = update.ReleaseInfo(release(url=base + "/BSSStickerTracker.exe", digest="sha256:" + "0" * 64))
    with pytest.raises(update.UpdateError, match="checksum"):
        update.download(info, tmp_path / "new.exe")
    assert not (tmp_path / "new.exe").exists()


def test_cancel_deletes_partial_file(server, tmp_path):
    base, files = server
    files["/BSSStickerTracker.exe"] = EXE_BYTES
    info = update.ReleaseInfo(release(url=base + "/BSSStickerTracker.exe"))
    with pytest.raises(update.UpdateError, match="cancelled"):
        update.download(info, tmp_path / "new.exe", cancelled=lambda: True)
    assert not (tmp_path / "new.exe").exists()


def test_fetch_failure_is_an_update_error(server):
    base, _files = server
    with pytest.raises(update.UpdateError):
        update.fetch_latest(base + "/missing")


def test_install_swaps_and_cleanup(tmp_path):
    exe, new = tmp_path / "BSSStickerTracker.exe", tmp_path / "BSSStickerTracker.exe.download"
    exe.write_bytes(b"MZ old")
    new.write_bytes(b"MZ new")
    update.install(new, exe)
    assert exe.read_bytes() == b"MZ new" and update.old_path(exe).read_bytes() == b"MZ old"
    assert not new.exists()
    update.cleanup_old(exe)
    assert not update.old_path(exe).exists() and exe.exists()


def test_install_rolls_back(tmp_path):
    exe = tmp_path / "BSSStickerTracker.exe"
    exe.write_bytes(b"MZ old")
    with pytest.raises(update.UpdateError):
        update.install(tmp_path / "does-not-exist.exe", exe)
    assert exe.read_bytes() == b"MZ old"


def test_clean_child_env_drops_old_bundle(tmp_path):
    import os

    mei = str(tmp_path / "_MEI12345")
    system = str(tmp_path / "system32")
    env = {
        "PATH": os.pathsep.join([mei, system, os.path.join(mei, "PySide6")]),
        "QT_PLUGIN_PATH": os.path.join(mei, "PySide6", "plugins"),
        "_PYI_ARCHIVE_FILE": str(tmp_path / "BSSStickerTracker.exe"),
        "_PYI_PARENT_PROCESS_LEVEL": "1",
        "_MEIPASS2": mei,
        "APPDATA": str(tmp_path / "Roaming"),
    }
    out = update.clean_child_env(env, mei)
    assert out["PYINSTALLER_RESET_ENVIRONMENT"] == "1"
    assert out["PATH"] == system
    assert out["APPDATA"] == env["APPDATA"]
    for gone in ("QT_PLUGIN_PATH", "_PYI_ARCHIVE_FILE", "_PYI_PARENT_PROCESS_LEVEL", "_MEIPASS2"):
        assert gone not in out
    assert update.clean_child_env({"PATH": "x"}, None) == {"PATH": "x", "PYINSTALLER_RESET_ENVIRONMENT": "1"}

