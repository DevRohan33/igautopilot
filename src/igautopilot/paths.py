# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
"""
Every folder the app reads from or writes to, decided in ONE place.

The workspace is a numbered pipeline: content moves from 1 to 6.

    workspace/
    ├── config.json            settings (mode, schedule, research watchlist)
    ├── .env                   secrets (token, API key)
    ├── dashboard.html         snapshot dashboard - open it in a browser
    │
    ├── 1-resources/           📚 YOU fill once: everything about your app
    │   ├── product.md, audience.md, voice.md, offers.md, faq.md
    │   ├── access.md          extra folders / links the app may read (code, docs, site)
    │   └── media/             screenshots, logo, photos used in designs
    ├── 2-research/            🔎 viral research
    │   ├── inbox.csv          posts YOU found (paste links + numbers)
    │   └── <date>/            swipe-file.md + posts.json  (app writes)
    ├── 3-studio/              ✏️  making content
    │   ├── ideas/             idea cards (.md) - generated or yours
    │   ├── designs/           HTML sources for carousels / text reels
    │   └── renders/           PNG / MP4 rendered from designs
    ├── 4-calendar/            📅 READY TO POST
    │   ├── backlog/           drop finished videos/images here (any day)
    │   └── <date>/            one folder per day, prepared the day before
    │       └── day.json       each item: slot, files, status (draft/approved/posted)
    ├── 5-published/           ✅ files that went out + records.jsonl
    ├── 6-reports/             📊 results
    │   ├── analysis/          weekly account analysis
    │   ├── performance/       per-post numbers
    │   ├── drafts/            comment-reply drafts, DM digests
    │   ├── data/              account-history.csv, posts.json (dashboard data)
    │   └── logs/              one log per month
    └── .system/               internal: state.json, cache/  (don't edit)

The workspace is found in this order:
  1. --workspace PATH on the command line (sets IG_WORKSPACE)
  2. the IG_WORKSPACE environment variable
  3. ./workspace in the current directory, if it exists
  4. workspace/ next to src/ in this repository
"""
from __future__ import annotations

import datetime as dt
import os
from dataclasses import dataclass
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PACKAGE_DIR.parent.parent
TEMPLATE_DIR = PACKAGE_DIR / "templates" / "workspace"


def find_workspace() -> Path:
    env = os.environ.get("IG_WORKSPACE")
    if env:
        return Path(env).expanduser().resolve()
    here = Path.cwd() / "workspace"
    if here.is_dir():
        return here.resolve()
    return (REPO_ROOT / "workspace").resolve()


@dataclass(frozen=True)
class Paths:
    workspace: Path

    # ---- settings
    @property
    def config(self): return self.workspace / "config.json"
    @property
    def env(self): return self.workspace / ".env"
    @property
    def dashboard(self): return self.workspace / "dashboard.html"

    # ---- 1 resources
    @property
    def resources(self): return self.workspace / "1-resources"
    @property
    def media(self): return self.resources / "media"
    @property
    def access(self): return self.resources / "access.md"

    # ---- 2 research
    @property
    def research(self): return self.workspace / "2-research"
    @property
    def research_inbox(self): return self.research / "inbox.csv"

    def research_day(self, day=None):
        return self.research / str(day or dt.date.today())

    # ---- 3 studio
    @property
    def studio(self): return self.workspace / "3-studio"
    @property
    def ideas(self): return self.studio / "ideas"
    @property
    def designs(self): return self.studio / "designs"
    @property
    def renders(self): return self.studio / "renders"

    # ---- 4 calendar
    @property
    def calendar(self): return self.workspace / "4-calendar"
    @property
    def backlog(self): return self.calendar / "backlog"

    def day(self, day):
        return self.calendar / str(day)

    # ---- 5 published
    @property
    def published(self): return self.workspace / "5-published"
    @property
    def records(self): return self.published / "records.jsonl"

    # ---- 6 reports
    @property
    def reports(self): return self.workspace / "6-reports"
    @property
    def analysis(self): return self.reports / "analysis"
    @property
    def performance(self): return self.reports / "performance"
    @property
    def drafts(self): return self.reports / "drafts"
    @property
    def data(self): return self.reports / "data"
    @property
    def logs(self): return self.reports / "logs"

    # ---- internal
    @property
    def system(self): return self.workspace / ".system"
    @property
    def state(self): return self.system / "state.json"
    @property
    def cache(self): return self.system / "cache"

    def resolve(self, value, default):
        """A path from config.json: absolute, ~/..., or relative to the workspace."""
        if not value:
            return default
        p = Path(value).expanduser()
        return p if p.is_absolute() else self.workspace / p

    def layout(self):
        """(group, path, what it is) for every folder, in pipeline order."""
        return [
            ("settings", self.config, "mode, schedule, research watchlist"),
            ("settings", self.env, "secrets: IG_ACCESS_TOKEN, ANTHROPIC_API_KEY"),
            ("settings", self.dashboard, "open in a browser (or run: igautopilot dashboard)"),
            ("1 resources", self.resources, "YOU fill once: product, audience, voice, offers"),
            ("1 resources", self.media, "screenshots, logo, photos for designs"),
            ("2 research", self.research_inbox, "posts YOU found: paste link + numbers"),
            ("2 research", self.research, "<date>/swipe-file.md: what's working (app writes)"),
            ("3 studio", self.ideas, "idea cards: generated or yours"),
            ("3 studio", self.designs, "HTML sources for carousels and text reels"),
            ("3 studio", self.renders, "PNG / MP4 rendered from designs"),
            ("4 calendar", self.backlog, "drop finished videos / images: posted on the next free day"),
            ("4 calendar", self.calendar, "<date>/: tomorrow's posts, prepared today"),
            ("5 published", self.published, "what went out + records.jsonl"),
            ("6 reports", self.analysis, "weekly account analysis"),
            ("6 reports", self.performance, "per-post numbers"),
            ("6 reports", self.drafts, "comment-reply drafts, DM digests"),
            ("6 reports", self.data, "account history, dashboard data"),
            ("6 reports", self.logs, "everything the app did, by month"),
            ("system", self.state, "internal memory, don't edit"),
        ]

    FILES = ("config.json", ".env", "dashboard.html", "inbox.csv", "state.json")

    def make_dirs(self):
        for _, path, _ in self.layout():
            if path.name not in self.FILES:
                path.mkdir(parents=True, exist_ok=True)
        self.cache.mkdir(parents=True, exist_ok=True)


def current() -> Paths:
    return Paths(find_workspace())
