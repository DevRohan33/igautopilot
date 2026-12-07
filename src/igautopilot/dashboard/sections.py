# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
"""
Dashboard sections. Each one is a function that returns data in one of the
shapes the page knows how to draw:

  stats     {"items": [{"label", "value", "hint"}]}
  pipeline  {"stages": [{"n", "name", "folder", "value", "hint"}]}
  calendar  {"days": [{"date", "label", "items": [...day.json items + "preview"]}]}
  ideas     {"cards": [{"title", "status", "format", "hook", "points", "path"}]}
  table     {"columns": [...], "rows": [[...]], "links": {column: True}}
  bars      {"items": [{"label", "value"}]}
  line      {"points": [{"x", "y"}], "label": "..."}
  markdown  {"text": "..."}
  list      {"items": ["..."]}

ADD YOUR OWN, two ways:
  1. no code - config.json -> dashboard.sections:
       {"title": "My notes", "file": "1-resources/notes.md"}         (.md -> markdown)
       {"title": "Leads",    "file": "6-reports/data/leads.csv"}     (.csv -> table)
       {"title": "KPIs",     "file": "6-reports/data/kpis.json"}     (.json -> stats/table)
  2. code - write a function below with @section(...). It appears automatically:

       @section("my-id", "My section", order=95, group="Results")
       def my_section(ctx):
           return "stats", {"items": [{"label": "Hello", "value": 42}]}

ctx gives you: ctx.cfg, ctx.paths, ctx.state, ctx.records, ctx.posts (synced numbers).
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import re

from .. import resources
from ..content import calendar as cal
from ..create import ideas
from ..research import viral

REGISTRY = []


def section(sid, title, order=50, group="Overview"):
    def wrap(fn):
        REGISTRY.append({"id": sid, "title": title, "order": order, "group": group, "fn": fn,
                         "help": (fn.__doc__ or "").strip()})
        return fn
    return wrap


def _rel(ctx, path):
    try:
        return str(path.relative_to(ctx.paths.workspace))
    except ValueError:
        return str(path)


# ---------------------------------------------------------------- overview

@section("overview", "Overview", order=10)
def overview(ctx):
    """Your account and what happens next."""
    prof = (ctx.posts or {}).get("profile") or {}
    hist = ctx.history[-1] if ctx.history else {}
    today = cal.load_day(ctx.cfg, dt.date.today(), register=False)
    upcoming = [i for i in today["items"] if i["status"] in ("approved", "draft")]
    drafts = sum(1 for d in cal.days(ctx.cfg, count=3)
                 for i in cal.load_day(ctx.cfg, d, register=False)["items"] if i["status"] == "draft")
    return "stats", {"items": [
        {"label": "Followers", "value": prof.get("followers_count", hist.get("followers", "–")),
         "hint": f"@{prof['username']}" if prof.get("username") else "run sync"},
        {"label": "Views, 7 days", "value": hist.get("views_7d") or "–"},
        {"label": "Reach, 7 days", "value": hist.get("reach_7d") or "–"},
        {"label": "Next post", "value": upcoming[0]["slot"] if upcoming else "–",
         "hint": (upcoming[0].get("title") or "")[:40] if upcoming else "nothing today"},
        {"label": "Waiting for your OK", "value": drafts, "hint": "next 3 days"},
        {"label": "Mode", "value": (ctx.cfg.get("workflow") or {}).get("mode", "manual"),
         "hint": "config.json -> workflow.mode"},
    ]}


@section("pipeline", "Pipeline", order=20)
def pipeline(ctx):
    """Content moves 1 → 6. Each box is a folder in your workspace."""
    st = resources.status(ctx.cfg)
    done = sum(1 for _, s, _ in st if s == "done")
    r = viral.latest(ctx.cfg) or {}
    cards = ideas.all_cards(ctx.cfg)
    ready = sum(1 for d in cal.days(ctx.cfg, count=7)
                for i in cal.load_day(ctx.cfg, d, register=False)["items"] if i["status"] in ("approved", "draft"))
    reports = sum(1 for _ in ctx.paths.analysis.glob("*.md")) if ctx.paths.analysis.exists() else 0
    return "pipeline", {"stages": [
        {"n": 1, "name": "Resources", "folder": "1-resources/", "value": f"{done}/{len(st)}", "hint": "notes filled"},
        {"n": 2, "name": "Research", "folder": "2-research/", "value": len(r.get("viral") or []),
         "hint": f"viral posts · {r.get('date', 'never')}"},
        {"n": 3, "name": "Studio", "folder": "3-studio/ideas/",
         "value": sum(1 for c in cards if c["status"] in ("new", "approved")), "hint": "ideas open"},
        {"n": 4, "name": "Calendar", "folder": "4-calendar/", "value": ready, "hint": "posts in next 7 days"},
        {"n": 5, "name": "Published", "folder": "5-published/", "value": len(ctx.records), "hint": "posts so far"},
        {"n": 6, "name": "Reports", "folder": "6-reports/", "value": reports, "hint": "weekly analyses"},
    ]}


# ---------------------------------------------------------------- planning

@section("calendar", "Calendar: next 7 days", order=30, group="Plan")
def calendar(ctx):
    """Tomorrow is prepared today. Approve drafts before their slot."""
    out = []
    for d in cal.days(ctx.cfg, count=7):
        data = cal.load_day(ctx.cfg, d, register=False)
        items = []
        for i in data["items"]:
            f = ctx.paths.day(d) / i["file"] if i.get("file") else None
            txt = f.with_suffix(".txt") if f else None
            items.append({**i, "preview": _rel(ctx, f) if f and f.exists() else "",
                          "caption": txt.read_text(encoding="utf-8")[:600] if txt and txt.exists() else ""})
        label = {0: "Today", 1: "Tomorrow"}.get((d - dt.date.today()).days, d.strftime("%a %d %b"))
        out.append({"date": str(d), "label": label, "prepared": bool(data.get("prepared_at")), "items": items})
    return "calendar", {"days": out}


@section("ideas", "Idea cards", order=40, group="Plan")
def idea_cards(ctx):
    """3-studio/ideas/. Approve the ones worth making; reject the rest."""
    cards = [c for c in ideas.all_cards(ctx.cfg) if c["status"] in ("new", "approved")]
    return "ideas", {"cards": [{k: c.get(k) for k in ("title", "status", "format", "pattern", "hook",
                                                      "points", "cta", "inspired_by", "path")}
                               for c in cards[-30:]]}


@section("research", "Viral research", order=50, group="Plan")
def research(ctx):
    """What beat its own account's median. Copy the shape, never the content."""
    r = viral.latest(ctx.cfg)
    if not r:
        return "markdown", {"text": "No research yet. Add `research.accounts` / `research.hashtags` "
                                    "in config.json or paste posts into `2-research/inbox.csv`, then run "
                                    "`igautopilot research`."}
    rows = [[f"{p['outlier_x']}x", p["source"] if p["source"] not in ("account", "inbox") else "@" + p["account"],
             p["format"], p["hook"], p["first_line"], p["permalink"]] for p in r["viral"][:25]]
    return "table", {"columns": ["x median", "from", "format", "hook", "first line", "link"],
                     "rows": rows, "links": {"link": True},
                     "note": " · ".join(r.get("notes") or []) or f"Researched {r['date']}"}


@section("hooks", "Hook patterns that work", order=55, group="Plan")
def hooks(ctx):
    r = viral.latest(ctx.cfg) or {}
    return "bars", {"items": [{"label": k, "value": v} for k, v in (r.get("hooks") or {}).items()]}


# ---------------------------------------------------------------- results

@section("growth", "Followers", order=60, group="Results")
def growth(ctx):
    """One point per sync day (6-reports/data/account-history.csv)."""
    pts = [{"x": r["date"], "y": int(r["followers"])} for r in ctx.history if (r.get("followers") or "").isdigit()]
    return "line", {"points": pts, "label": "followers"}


@section("performance", "Recent posts", order=70, group="Results")
def performance(ctx):
    posts = (ctx.posts or {}).get("posts") or []
    rows = [[p["date"], p["format"], p.get("views") or "–", p.get("reach") or "–", p.get("likes") or "–",
             p.get("saves") or "–", p.get("shares") or "–", p["first_line"], p["permalink"]] for p in posts]
    return "table", {"columns": ["date", "format", "views", "reach", "likes", "saves", "shares", "first line", "link"],
                     "rows": rows, "links": {"link": True},
                     "note": f"synced {(ctx.posts or {}).get('synced_at', 'never')} · refresh: Sync button"}


@section("views", "Views per post", order=75, group="Results")
def views(ctx):
    posts = [p for p in (ctx.posts or {}).get("posts") or [] if p.get("views")][:15]
    return "bars", {"items": [{"label": (p["first_line"] or p["date"])[:32], "value": p["views"]} for p in posts]}


@section("published", "Published log", order=80, group="Results")
def published(ctx):
    """5-published/records.jsonl: every post that went out through the app."""
    rows = [[r["posted_at"][:16].replace("T", " "), r["kind"], r.get("title") or "", r.get("source") or "",
             r.get("media_id") or ""] for r in reversed(ctx.records[-50:])]
    return "table", {"columns": ["posted", "kind", "title", "source", "media id"], "rows": rows}


# ---------------------------------------------------------------- setup

@section("resources", "Resources", order=90, group="Setup")
def resource_status(ctx):
    """1-resources/: the more complete, the better the ideas and captions."""
    return "table", {"columns": ["file", "state", "detail"], "rows": [list(r) for r in resources.status(ctx.cfg)]}


@section("logs", "Activity log", order=99, group="Setup")
def logs(ctx):
    files = sorted(ctx.paths.logs.glob("*.log")) if ctx.paths.logs.exists() else []
    lines = files[-1].read_text(encoding="utf-8").splitlines()[-80:] if files else []
    return "list", {"items": list(reversed(lines)), "mono": True}


# ---------------------------------------------------------------- yours, from config.json

def custom_sections(ctx):
    out = []
    for n, spec in enumerate((ctx.cfg.get("dashboard") or {}).get("sections") or []):
        title = spec.get("title") or f"Section {n + 1}"
        f = ctx.paths.resolve(spec.get("file"), None) if spec.get("file") else None
        try:
            if spec.get("type") == "markdown" and spec.get("text"):
                kind, data = "markdown", {"text": spec["text"]}
            elif f is None or not f.exists():
                kind, data = "markdown", {"text": f"File not found: `{spec.get('file')}`"}
            elif f.suffix == ".csv":
                with open(f, newline="", encoding="utf-8") as fh:
                    rows = list(csv.reader(fh))
                kind, data = "table", {"columns": rows[0] if rows else [], "rows": rows[1:200]}
            elif f.suffix == ".json":
                obj = json.loads(f.read_text(encoding="utf-8"))
                if isinstance(obj, dict):
                    kind, data = "stats", {"items": [{"label": k, "value": v} for k, v in obj.items()]}
                else:
                    cols = list(obj[0].keys()) if obj and isinstance(obj[0], dict) else ["value"]
                    kind, data = "table", {"columns": cols,
                                           "rows": [[r.get(c) for c in cols] if isinstance(r, dict) else [r] for r in obj]}
            else:
                kind, data = "markdown", {"text": f.read_text(encoding="utf-8")[:20000]}
        except Exception as exc:
            kind, data = "markdown", {"text": f"Could not read `{spec.get('file')}`: {exc}"}
        out.append({"id": "custom-" + re.sub(r"[^a-z0-9]+", "-", title.lower()), "title": title,
                    "group": spec.get("group", "Yours"), "order": spec.get("order", 200 + n),
                    "type": kind, "data": data, "help": spec.get("help", "")})
    return out
