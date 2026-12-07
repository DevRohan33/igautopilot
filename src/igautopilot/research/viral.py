# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
"""
Viral research: what is working in your niche right now.

Sources (all optional, used when available):
  1. accounts   config.json -> research.accounts   (needs a Facebook-login token)
  2. hashtags   config.json -> research.hashtags   (needs a Facebook-login token)
  3. inbox      2-research/inbox.csv               (posts YOU found, any token)
  4. your own   your account's recent posts         (any token)

Each post is scored against its OWN account's median, not by raw numbers: a
50k-view reel on a 2M account is normal, a 50k-view reel on a 3k account is
a signal. Posts above research.min_outlier are "viral" and go into the swipe
file with their hook pattern. Writes 2-research/<date>/swipe-file.md + posts.json.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import re
import statistics

from ..config import paths_of
from ..instagram.client import IGError

HOOKS = [  # (pattern name, regex on the first line, how to reuse it); first match wins,
          # so the specific patterns come before the general ones
    ("number list", r"^\s*\d+\s|\b\d+\s+(ways|things|mistakes|tips|reasons|steps|signs|apps|tools)\b",
     "N specific items, promised up front"),
    ("how-to", r"\bhow (to|i|we)\b", "a result, then the steps"),
    ("question", r"\?\s*$|^(why|how|what|is|are|do|does|can|should|would)\b",
     "ask the question they already ask themselves"),
    ("mistake / warning", r"\b(stop|don'?t|never|mistake|wrong|avoid|quit)\b",
     "name the mistake your audience is making"),
    ("contrarian", r"\b(nobody|no one|unpopular|truth|actually|myth|overrated|secret)\b",
     "say the thing others don't"),
    ("proof / result", r"\b\d+[\s,.]?(k|%|x|followers|sales|clients|days|hours|minutes|lakh|crore)\b|\b(made|grew|saved|earned)\b",
     "lead with a concrete number you achieved"),
    ("before / after", r"\b(vs\.?|versus|before|after|then|now)\b", "show the change side by side"),
    ("story / POV", r"\b(pov|when you|i was|story|day in|this is what)\b", "drop the viewer into a moment"),
]


def hook_pattern(text):
    first = (text or "").strip().split("\n", 1)[0].lower()
    for name, rx, _ in HOOKS:
        if re.search(rx, first):
            return name
    return "statement"


def _score(p):
    """Views when known, else likes + 3x comments (comments are harder to earn)."""
    if p.get("views"):
        return float(p["views"])
    return float(p.get("likes") or 0) + 3 * float(p.get("comments") or 0)


def _norm(item, source, account):
    cap = item.get("caption") or ""
    prod = item.get("media_product_type") or ""
    fmt = "reel" if prod == "REELS" else {"CAROUSEL_ALBUM": "carousel", "IMAGE": "image",
                                          "VIDEO": "video"}.get(item.get("media_type"), "post")
    return {
        "source": source, "account": account, "permalink": item.get("permalink"),
        "date": (item.get("timestamp") or "")[:10], "format": fmt,
        "first_line": cap.strip().split("\n", 1)[0][:140], "caption": cap[:1200],
        "likes": item.get("like_count"), "comments": item.get("comments_count"),
        "views": item.get("views"),
    }


def _mark_outliers(posts):
    scores = [_score(p) for p in posts if _score(p) > 0]
    median = statistics.median(scores) if scores else 0
    for p in posts:
        p["score"] = _score(p)
        p["outlier_x"] = round(p["score"] / median, 2) if median else None
    return posts


def read_inbox(cfg):
    """2-research/inbox.csv: url,account,format,views,likes,comments,first_line,notes"""
    f = paths_of(cfg).research_inbox
    if not f.exists():
        return []
    out = []
    with open(f, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if not (row.get("url") or "").strip():
                continue
            num = lambda k: int(re.sub(r"[^\d]", "", row.get(k) or "") or 0) or None  # noqa: E731
            out.append({"source": "inbox", "account": (row.get("account") or "?").lstrip("@"),
                        "permalink": row["url"].strip(), "date": "", "format": row.get("format") or "reel",
                        "first_line": row.get("first_line") or "", "caption": row.get("notes") or "",
                        "views": num("views"), "likes": num("likes"), "comments": num("comments")})
    return out


def collect(client, cfg, log=print):
    r = cfg.get("research") or {}
    posts, notes = [], []
    can = client is not None and client.can_research()
    if (r.get("accounts") or r.get("hashtags")) and client is not None and not can:
        notes.append("Accounts/hashtags were skipped: they need a Facebook-login token (EAA..., "
                     "route B). Your token is an Instagram-login token. Use 2-research/inbox.csv meanwhile.")
    if can:
        for name in r.get("accounts") or []:
            name = name.lstrip("@")
            try:
                bd = client.business_discovery(name, limit=r.get("per_account", 25))
            except IGError as exc:
                log(f"  @{name}: skipped ({exc})")
                notes.append(f"@{name}: {exc} (only Business/Creator accounts can be read)")
                continue
            batch = _mark_outliers([_norm(m, "account", name) for m in bd["media"]])
            for p in batch:
                p["followers"] = bd.get("followers_count")
            posts += batch
            log(f"  @{name}: {len(batch)} posts")
        for tag in r.get("hashtags") or []:
            try:
                hid = client.hashtag_id(tag)
                media = client.hashtag_top_media(hid) if hid else []
            except IGError as exc:
                log(f"  #{tag}: skipped ({exc})")
                notes.append(f"#{tag}: {exc}")
                continue
            posts += _mark_outliers([_norm(m, f"#{tag.lstrip('#')}", "?") for m in media])
            log(f"  #{tag}: {len(media)} top posts")
    inbox = _mark_outliers(read_inbox(cfg))
    posts += inbox
    if inbox:
        log(f"  inbox.csv: {len(inbox)} posts")
    if client is not None:
        try:
            media = client.recent_media(limit=25)
            mine = [_norm(m, "you", "you") for m in media]
            for p, m in zip(mine, media):
                try:
                    ins = client.media_insights(m["id"], product_type=m.get("media_product_type"))
                    p["views"] = ins.get("views")
                except IGError:
                    pass
            posts += _mark_outliers(mine)
            log(f"  your account: {len(mine)} posts")
        except IGError as exc:
            notes.append(f"own posts unreadable: {exc}")
    for p in posts:
        p["hook"] = hook_pattern(p["first_line"])
    return posts, notes


def summarize(posts, min_outlier):
    viral = sorted([p for p in posts if (p.get("outlier_x") or 0) >= min_outlier],
                   key=lambda p: -(p["outlier_x"] or 0))
    hooks, formats = {}, {}
    for p in viral:
        hooks[p["hook"]] = hooks.get(p["hook"], 0) + 1
        formats[p["format"]] = formats.get(p["format"], 0) + 1
    return viral, dict(sorted(hooks.items(), key=lambda kv: -kv[1])), \
        dict(sorted(formats.items(), key=lambda kv: -kv[1]))


def to_markdown(day, posts, viral, hooks, formats, notes, min_outlier):
    how = {name: tip for name, _, tip in HOOKS}
    L = [f"# Swipe file - {day}", "",
         f"{len(posts)} posts read, **{len(viral)} beat their account's median by {min_outlier}x or more.**", ""]
    if notes:
        L += ["> " + n for n in notes] + [""]
    L += ["## Patterns that are working", ""]
    if hooks:
        L += [f"- **{h}** ({n} viral post{'s' if n > 1 else ''}): {how.get(h, 'a plain strong statement')}"
              for h, n in hooks.items()]
        L += ["", "Formats: " + ", ".join(f"{f} {n}" for f, n in formats.items()), ""]
    else:
        L += ["Not enough data yet. Add accounts/hashtags in config.json -> research, or paste "
              "posts you found into 2-research/inbox.csv, then run `igautopilot research`.", ""]
    L += ["## Viral posts (copy the shape, never the content)", "",
          "| x median | source | format | hook | first line | link |", "|---:|---|---|---|---|---|"]
    for p in viral[:40]:
        line = (p["first_line"] or "(no caption)").replace("|", "/")
        src = f"@{p['account']}" if p["source"] in ("account", "inbox") else p["source"]
        L.append(f"| {p['outlier_x']}x | {src} | {p['format']} | {p['hook']} | {line} | [open]({p['permalink']}) |")
    L += ["", "Next: `igautopilot ideas` turns these patterns into idea cards for your product "
          "(3-studio/ideas/)."]
    return "\n".join(L) + "\n"


def run(client, cfg, log=print):
    p = paths_of(cfg)
    day = dt.date.today().isoformat()
    log("Researching (read-only)...")
    posts, notes = collect(client, cfg, log)
    min_x = float((cfg.get("research") or {}).get("min_outlier", 1.5))
    viral, hooks, formats = summarize(posts, min_x)
    out = p.research_day(day)
    out.mkdir(parents=True, exist_ok=True)
    (out / "posts.json").write_text(json.dumps(
        {"date": day, "notes": notes, "hooks": hooks, "formats": formats,
         "viral": viral, "all": posts}, indent=2), encoding="utf-8")
    md = out / "swipe-file.md"
    md.write_text(to_markdown(day, posts, viral, hooks, formats, notes, min_x), encoding="utf-8")
    for n in notes:
        log(f"  note: {n}")
    log(f"{len(viral)} viral post(s) of {len(posts)}. Swipe file: {md}")
    return md


def latest(cfg):
    """The newest research result (dict) or None."""
    folder = paths_of(cfg).research
    days = sorted(d for d in folder.glob("20*") if (d / "posts.json").exists()) if folder.exists() else []
    return json.loads((days[-1] / "posts.json").read_text(encoding="utf-8")) if days else None
