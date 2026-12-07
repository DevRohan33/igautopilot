# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
"""Config, secrets and state. Where each file lives is decided in paths.py."""
from __future__ import annotations

import json
import os
from pathlib import Path

from . import paths as _paths

VIDEO_EXTS = {".mp4", ".mov", ".m4v"}

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}

DEFAULTS = {
    "brand_name": "My App",          # used in notifications and the dashboard title
    "handle": "@yourhandle",         # printed on generated designs

    # How you work. See docs/00-start-here.md.
    #   manual    you make the content; the app schedules, posts and reports
    #   assisted  the app researches and writes idea cards; you make the content
    #   auto      the app researches, writes ideas AND builds the posts; you approve
    "workflow": {
        "mode": "manual",
        "prepare_at": "18:00",       # every day at this time, TOMORROW is prepared
        "require_approval": True,    # generated posts wait for your OK (dashboard or `approve`)
        "auto_formats": ["carousel-video", "text-reel"],   # what `auto` may build
        "carousel_as": "video",      # carousels: "video" (slideshow reel, posts by itself) | "manual"
    },

    "research": {                    # see docs/06-account-research.md
        "accounts": [],              # business/creator accounts to study, e.g. ["someaccount"]
        "hashtags": [],              # niche hashtags, e.g. ["smallbusiness"] (30 per week max)
        "per_account": 25,           # recent posts read per account
        "min_outlier": 1.5,          # "viral" = this many times the account's own median
        "every_days": 7,             # the scheduler refreshes research this often
    },

    "api_version": "v23.0",
    "share_to_feed": True,
    "caption": {
        "mode": "auto",              # auto | sidecar | template | none
        "template": "{title}\n\n{hashtags}",
        "hashtags": [],
        "max_hashtags": 5,
        "max_chars": 2200,
    },
    "comments": {
        "auto_reply": False,
        "lookback_media": 5,
        "skip_if_already_replied": True,
        "escalate_keywords": ["refund", "broken", "scam", "lawsuit", "bug", "crash"],
    },
    "dms": {"draft_only": True},
    "stories": {
        "seconds": 6,                # how long an image story stays on screen
        "background": "000000",      # padding colour when an image isn't 9:16
    },
    "profile": {                     # used by `analyze` to check your profile
        "search_words": [],
        "audience_words": [],
    },
    "schedule": {                    # local time of this computer
        "paused": False,
        "reels": ["20:30"],
        "stories": [],
        "reminders": {},
        "quiet_from": "23:00",
        "quiet_until": "07:00",
        "min_gap_minutes": 90,
        "weekly_analysis": {"weekday": 0, "time": "09:00"},
        "sync_every_hours": 6,       # refresh numbers for the dashboard
    },
    "dashboard": {
        "port": 8765,
        "sections": [],              # your own sections, see docs/08-dashboard.md
    },
}


def load_env(path=None):
    """Minimal .env reader so no extra dependency is needed."""
    path = Path(path or _paths.current().env)
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key.strip(), value)


def set_env_value(key, value, path=None):
    """Replace (or append) KEY=value in .env, keeping every other line as is."""
    path = Path(path or _paths.current().env)
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    out, done = [], False
    for line in lines:
        if line.strip().startswith(f"{key}="):
            out.append(f"{key}={value}")
            done = True
        else:
            out.append(line)
    if not done:
        out.append(f"{key}={value}")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(path) + ".tmp")
    tmp.write_text("\n".join(out) + "\n", encoding="utf-8")
    tmp.chmod(0o600)
    tmp.replace(path)
    os.environ[key] = value


def _merge(base, override):
    out = dict(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out


def load_config(p=None):
    """Read workspace/config.json on top of DEFAULTS. Adds cfg["_paths"] (every folder)."""
    p = p or _paths.current()
    load_env(p.env)
    raw = json.loads(p.config.read_text(encoding="utf-8")) if p.config.exists() else {}
    cfg = _merge(DEFAULTS, raw)
    cfg["_paths"] = p
    cfg["_path"] = str(p.config)
    cfg["access_token"] = os.environ.get("IG_ACCESS_TOKEN", "")
    cfg["ig_user_id"] = os.environ.get("IG_USER_ID", "")
    cfg["anthropic_api_key"] = os.environ.get("ANTHROPIC_API_KEY", "")
    return cfg


def paths_of(cfg):
    return cfg.get("_paths") or _paths.current()


def load_state(path=None):
    path = Path(path or _paths.current().state)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"posted": {}, "replied_comments": [], "failures": {}}


def save_state(state, path=None):
    path = Path(path or _paths.current().state)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


def brand_text(cfg):
    """Everything the app knows about your product: 1-resources/*.md + access.md sources."""
    from .resources import resource_text
    return resource_text(cfg)
