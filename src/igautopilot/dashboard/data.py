# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
"""Collect every section's data, and write the snapshot workspace/dashboard.html."""
from __future__ import annotations

import csv
import datetime as dt
import json
import traceback
from pathlib import Path

from ..config import load_state, paths_of
from ..content import calendar as cal
from . import sections as S

PAGE = Path(__file__).resolve().parent / "static" / "index.html"


class Context:
    def __init__(self, cfg):
        self.cfg = cfg
        self.paths = paths_of(cfg)
        self.state = load_state(self.paths.state)
        self.records = cal.read_records(cfg)
        f = self.paths.data / "posts.json"
        self.posts = json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
        h = self.paths.data / "account-history.csv"
        self.history = []
        if h.exists():
            with open(h, newline="", encoding="utf-8") as fh:
                self.history = list(csv.DictReader(fh))


def collect(cfg):
    ctx = Context(cfg)
    out = []
    for spec in sorted(S.REGISTRY, key=lambda s: s["order"]):
        try:
            kind, data = spec["fn"](ctx)
        except Exception:
            kind, data = "markdown", {"text": "This section failed:\n\n```\n" + traceback.format_exc()[-1500:] + "\n```"}
        out.append({k: spec[k] for k in ("id", "title", "group", "order", "help")} | {"type": kind, "data": data})
    out += S.custom_sections(ctx)
    out.sort(key=lambda s: s["order"])
    return {"title": cfg.get("brand_name") or "Instagram autopilot",
            "generated": dt.datetime.now().isoformat(timespec="seconds"),
            "workspace": str(ctx.paths.workspace), "sections": out}


def render_page(data=None, token="", live=False):
    html = PAGE.read_text(encoding="utf-8")
    payload = json.dumps(data).replace("</", "<\\/") if data else "null"
    return (html.replace("/*__DATA__*/null", payload)
                .replace("__TOKEN__", token)
                .replace("/*__LIVE__*/false", "true" if live else "false"))


def export_html(cfg):
    """Snapshot with the data inside: open it from Finder/Explorer, no server needed."""
    p = paths_of(cfg)
    p.dashboard.write_text(render_page(collect(cfg)), encoding="utf-8")
    return p.dashboard
