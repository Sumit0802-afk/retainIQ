"""Notices when the code on disk is newer than the running API, for example after `git pull`.

Such an API has the old code in memory and picks up new files only for parts it hasn't loaded yet. The two don't fit together.
"""

import time
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
_started = time.time()

RESTART_MESSAGE = "RetainIQ was updated while it was running. Close the RetainIQ API window, then double-click Start RetainIQ."


def restart_needed() -> bool:
    return any(path.stat().st_mtime > _started for path in APP.rglob("*.py"))
