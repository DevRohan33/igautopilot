# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
"""
Idea cards: one .md file per post idea in 3-studio/ideas/. Edit them freely.

    ---
    id: 2026-12-07-01
    status: new              new | approved | used | rejected
    format: text-reel        text-reel | carousel | own-video | story
    pattern: mistake / warning
    inspired_by: https://www.instagram.com/reel/...
    ---
    # Stop sending bills on paper

    ## Hook
    ## Points          (bullets: one per slide / beat)
    ## CTA
    ## Caption
    ## Shooting notes  (own-video: what to film)

`igautopilot ideas` writes new cards from the latest research + 1-resources/.
In `auto` mode, `prepare` builds posts from cards with status new or approved;
in `assisted` mode only from cards you set to approved; the rest you film/make.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import urllib.error
import urllib.request
from pathlib import Path

from ..config import brand_text, paths_of
from ..content.captions import anthropic_request, finalize, response_text
from ..research import viral

FORMATS = ("text-reel", "carousel", "own-video", "story")
SECTIONS = ("Hook", "Points", "CTA", "Caption", "Shooting notes")


# ---------------------------------------------------------------- file format

def write_card(folder, idea):
    folder.mkdir(parents=True, exist_ok=True)
    meta = {k: idea.get(k, "") for k in ("id", "status", "format", "pattern", "inspired_by")}
    L = ["---"] + [f"{k}: {v}" for k, v in meta.items()] + ["---", f"# {idea.get('title', 'Untitled')}", ""]
    L += ["## Hook", idea.get("hook", ""), ""]
    L += ["## Points"] + [f"- {p}" for p in idea.get("points") or []] + [""]
    L += ["## CTA", idea.get("cta", ""), ""]
    L += ["## Caption", idea.get("caption", ""), ""]
    if idea.get("shooting_notes") or idea.get("format") == "own-video":
        L += ["## Shooting notes", idea.get("shooting_notes", ""), ""]
    slug = re.sub(r"[^a-z0-9]+", "-", idea.get("title", "idea").lower()).strip("-")[:40]
    path = folder / f"{meta['id']}_{slug}.md"
    path.write_text("\n".join(L), encoding="utf-8")
    return path


def read_card(path):
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    idea = {"path": str(path), "points": []}
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                idea[k.strip()] = v.strip()
        text = text[m.end():]
    t = re.search(r"^# (.+)$", text, re.M)
    idea["title"] = t.group(1).strip() if t else path.stem
    for part in re.split(r"^## ", text, flags=re.M)[1:]:
        head, _, body = part.partition("\n")
        key = head.strip().lower().replace(" ", "_")
        body = body.strip()
        if key == "points":
            idea["points"] = [re.sub(r"^[-*]\s*", "", ln).strip() for ln in body.splitlines() if ln.strip()]
        else:
            idea[key] = body
    idea.setdefault("status", "new")
    idea.setdefault("format", "text-reel")
    return idea


def set_status(path, status):
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"^status: .*$", f"status: {status}", text, count=1, flags=re.M)
    path.write_text(text, encoding="utf-8")


def all_cards(cfg, statuses=None):
    folder = paths_of(cfg).ideas
    cards = [read_card(f) for f in sorted(folder.glob("*.md")) if not f.name.startswith("_")] \
        if folder.exists() else []
    return [c for c in cards if not statuses or c.get("status") in statuses]


# ---------------------------------------------------------------- generation

PROMPT = """You plan Instagram posts for the product described below.

<product>
{resources}
</product>

<whats_working_in_the_niche>
{research}
</whats_working_in_the_niche>

<already_planned_or_posted>
{existing}
</already_planned_or_posted>

Write {count} NEW post ideas for this product. Each one borrows the SHAPE of a
pattern that is working (hook type, format, structure), never the content.
Rules:
- Only facts that appear in <product>. Never invent features, prices or numbers.
- Formats allowed: {formats}.
  text-reel = 3-6 short on-screen text beats, no filming needed.
  carousel  = 4-7 slides, one idea per slide.
  own-video = the person films it; give clear shooting notes.
- hook: under 60 characters, the first thing seen.
- points: 3-6 items, each under 70 characters.
- cta: one ask (save, share, comment a word, or "link in bio").
- caption: first line under 125 characters; 2-3 short paragraphs; at most 5
  hashtags on the last line; no URLs; no em dashes.
- Different from everything in <already_planned_or_posted>.

Return ONLY a JSON array, each item:
{{"title": "...", "format": "...", "pattern": "...", "inspired_by": "<permalink or empty>",
  "hook": "...", "points": ["..."], "cta": "...", "caption": "...", "shooting_notes": "..."}}"""


def _research_brief(cfg):
    r = viral.latest(cfg)
    if not r or not r.get("viral"):
        return "(no research yet - use proven patterns: number lists, mistakes, how-to, before/after)"
    lines = [f"Working hook patterns: {', '.join(f'{k} ({v})' for k, v in r['hooks'].items())}",
             f"Working formats: {', '.join(f'{k} ({v})' for k, v in r['formats'].items())}", "Top posts:"]
    for p in r["viral"][:15]:
        lines.append(f"- {p['outlier_x']}x | {p['format']} | {p['hook']} | {p['first_line']} | {p['permalink']}")
    return "\n".join(lines)


def _claude_ideas(cfg, count, formats):
    key = cfg.get("anthropic_api_key")
    if not key:
        return None
    existing = [c["title"] for c in all_cards(cfg)][-60:]
    prompt = PROMPT.format(resources=brand_text(cfg) or "(1-resources/ is empty)",
                           research=_research_brief(cfg), existing="\n".join(existing) or "(none)",
                           count=count, formats=", ".join(formats))
    try:
        with urllib.request.urlopen(anthropic_request(key, prompt, max_tokens=16000), timeout=300) as resp:
            text = response_text(json.loads(resp.read().decode())) or ""
    except (urllib.error.URLError, ValueError) as exc:
        print(f"  ideas: Claude call failed ({exc})")
        return None
    m = re.search(r"\[.*\]", text, re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        return None


def _blank_ideas(cfg, count, formats):
    """No API key: cards pre-shaped from the research, for you to fill in."""
    r = viral.latest(cfg) or {}
    tips = {name: tip for name, _, tip in viral.HOOKS}
    picks = list((r.get("viral") or [])[:count]) or [{}] * count
    out = []
    for i, p in enumerate(picks[:count]):
        pattern = p.get("hook") or ["number list", "mistake / warning", "how-to"][i % 3]
        out.append({"title": f"[{pattern}] idea - rename me", "format": formats[i % len(formats)],
                    "pattern": pattern, "inspired_by": p.get("permalink", ""),
                    "hook": f"[Write a '{pattern}' hook: {tips.get(pattern, '')}]",
                    "points": ["[point 1]", "[point 2]", "[point 3]"],
                    "cta": "[one ask: save / share / comment / link in bio]",
                    "caption": "[caption]"})
    return out


def generate(cfg, count=5, formats=None, log=print):
    formats = [f for f in (formats or FORMATS) if f in FORMATS] or list(FORMATS)
    ideas = _claude_ideas(cfg, count, formats)
    if ideas is None:
        log("No ANTHROPIC_API_KEY (or the call failed): writing blank cards shaped by the research.")
        ideas = _blank_ideas(cfg, count, formats)
    folder = paths_of(cfg).ideas
    stamp = dt.date.today().isoformat()
    taken = {Path(c["path"]).name.split("_")[0] for c in all_cards(cfg)}
    written, n = [], 1
    for idea in ideas[:count]:
        while f"{stamp}-{n:02d}" in taken:
            n += 1
        idea["id"] = f"{stamp}-{n:02d}"
        taken.add(idea["id"])
        idea["status"] = "new"
        if idea.get("format") not in FORMATS:
            idea["format"] = formats[0]
        if idea.get("caption") and "[" not in idea["caption"]:
            idea["caption"] = finalize(cfg, idea["caption"])
        written.append(write_card(folder, idea))
        log(f"  + {written[-1].name}  ({idea['format']})")
    return written
