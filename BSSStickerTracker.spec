# -*- mode: python ; coding: utf-8 -*-
# PyInstaller build spec, used by build.bat and .github/workflows/release.yml.
# Builds a single windowed exe: dist/BSSStickerTracker.exe
#
# Bundled inside the exe:
#   data/stickers.json, data/progress_initial.json, data/icons/, data/DATA_LICENSE.md
#   bss_sticker_tracker/resources/ (primer.md, app.ico)
# At runtime the app prefers a data/ folder next to the exe over the bundled copy.

from pathlib import Path

ROOT = Path(SPECPATH)
SRC = ROOT / "src"
PKG = SRC / "bss_sticker_tracker"
DATA = ROOT / "data"

datas = [
    (str(DATA / "stickers.json"), "data"),
    (str(DATA / "progress_initial.json"), "data"),
    (str(DATA / "DATA_LICENSE.md"), "data"),
    (str(DATA / "icons"), "data/icons"),
    (str(PKG / "resources"), "bss_sticker_tracker/resources"),
]

a = Analysis(
    [str(PKG / "__main__.py")],
    pathex=[str(SRC)],
    binaries=[],
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="BSSStickerTracker",
    debug=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(PKG / "resources" / "app.ico"),
)
