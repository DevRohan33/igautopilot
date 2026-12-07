# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
"""Desktop notifications for things the API can't do. macOS and Linux; silent elsewhere."""
from __future__ import annotations

import platform
import shutil
import subprocess


def notify(msg, title="Instagram autopilot"):
    system = platform.system()
    try:
        if system == "Darwin":
            safe_msg, safe_title = msg.replace('"', "'"), title.replace('"', "'")
            subprocess.run(["osascript", "-e",
                            f'display notification "{safe_msg}" with title "{safe_title}" sound name "Glass"'],
                           check=False, timeout=10)
        elif system == "Linux" and shutil.which("notify-send"):
            subprocess.run(["notify-send", title, msg], check=False, timeout=10)
    except Exception:
        pass
