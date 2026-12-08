"""Entry point.

Works three ways:
  * ``python -m bss_sticker_tracker``   (with ``src`` on the path, e.g. from inside ``src``)
  * ``python src/bss_sticker_tracker``  (from the repository root)
  * as the PyInstaller entry script       (see BSSStickerTracker.spec)
"""

import sys
from pathlib import Path

if __package__ in (None, ""):
    # Run as a plain script: make the package importable by adding ``src`` to the path.
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bss_sticker_tracker.app import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
