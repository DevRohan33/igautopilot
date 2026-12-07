# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
"""Shared test setup: import from src/ without installing, and build throwaway workspaces."""
import contextlib
import io
import os
import pathlib
import sys
import tempfile

SRC = pathlib.Path(__file__).resolve().parent.parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from igautopilot import cli  # noqa: E402
from igautopilot.config import load_config  # noqa: E402
from igautopilot.paths import Paths  # noqa: E402


class TempWorkspace:
    """A fresh workspace made with `igautopilot init`, removed afterwards."""

    def __enter__(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self._tmp.name) / "ws"
        self._old = os.environ.get("IG_WORKSPACE")
        os.environ["IG_WORKSPACE"] = str(self.root)
        for key in ("IG_ACCESS_TOKEN", "IG_USER_ID", "ANTHROPIC_API_KEY"):
            os.environ.pop(key, None)
        self.run("init")
        self.paths = Paths(self.root.resolve())
        return self

    def run(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(list(argv))
        return code, out.getvalue()

    def config(self):
        return load_config()

    def __exit__(self, *exc):
        if self._old is None:
            os.environ.pop("IG_WORKSPACE", None)
        else:
            os.environ["IG_WORKSPACE"] = self._old
        self._tmp.cleanup()
