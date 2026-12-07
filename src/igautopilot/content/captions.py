# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
"""
Caption generation.

Priority order:
  1. A sidecar `<video>.txt` file  -> used verbatim (you always keep manual control)
  2. mode=auto  + ANTHROPIC_API_KEY -> Claude writes it from 1-resources/ + the filename
  3. mode=template or no API key    -> filename-derived title + your fixed hashtags

Captions are written when a day is PREPARED (the day before), so you can edit the .txt.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from pathlib import Path


def sidecar_caption(path):
    """A `myvideo.txt` next to `myvideo.mp4` wins over any generated caption."""
    txt = Path(path).with_suffix(".txt")
    return txt.read_text(encoding="utf-8").strip() if txt.exists() else None


ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
MODEL = "claude-opus-5-5"


def anthropic_request(key, prompt, max_tokens=4000):
    """Build a Messages API request. Opus 5.5 always thinks (effort defaults to
    medium), so max_tokens must leave room for that on top of the caption.
    `fallbacks: default` reroutes a safety-classifier refusal to another model
    instead of returning nothing."""
    body = json.dumps({
        "model": MODEL,
        "max_tokens": max_tokens,
        "output_config": {"effort": "low"},
        "fallbacks": "default",
        "messages": [{"role": "user", "content": prompt}],
    }).encode()
    req = urllib.request.Request(ANTHROPIC_URL, data=body, method="POST")
    req.add_header("content-type", "application/json")
    req.add_header("x-api-key", key)
    req.add_header("anthropic-version", "2023-06-01")
    req.add_header("anthropic-beta", "server-side-fallback-2026-07-01")
    return req


def response_text(data):
    if data.get("stop_reason") == "refusal":
        return None
    parts = [b.get("text", "") for b in data.get("content", []) if b.get("type") == "text"]
    return "".join(parts).strip() or None


PROMPT = """You write Instagram Reel captions for the brand described below.

<brand>
{brand}
</brand>

The video file is named: {filename}
{context}

The Reel already carries its own hook on screen in the first two seconds, so the
caption is not a second hook. Write ONE caption. Rules:
- Line 1 (under 125 characters, the part visible before "... more"): the single
  ask, said plainly, or the one line of context that makes the ask make sense.
  Never a greeting, a hashtag or an emoji as the first character.
- Then 2-4 short paragraphs separated by a blank line. Use the search phrases
  from the brand notes as normal words in sentences (Instagram search reads
  caption text, not hashtags).
- Exactly ONE ask in the whole caption: a question to answer in the comments,
  save it, share it, or "link in bio". Never two.
- No URLs anywhere. Captions are not clickable.
- At most {max_hashtags} specific hashtags, on their own final line.
- No em dashes. Emoji only as punctuation, 2 at most.
- Never invent features, prices, numbers or dates that are not in the brand notes.
- Under {max_chars} characters total.

Return ONLY the caption text, nothing else."""

HASHTAG_RE = re.compile(r"(?<![\w#])#\w+")
URL_RE = re.compile(r"https?://\S+|\bwww\.\S+|\b[a-z0-9-]+\.(?:com|in|co|io|app|net|org)\b/?\S*",
                    re.IGNORECASE)


def cap_hashtags(text, limit):
    """Instagram accepts at most 5 hashtags per post (since 18 Dec 2025). Keep the
    first `limit`, drop the rest, and tidy the whitespace they leave behind."""
    seen = 0

    def keep(match):
        nonlocal seen
        seen += 1
        return match.group(0) if seen <= limit else ""

    out = HASHTAG_RE.sub(keep, text)
    out = re.sub(r"[ \t]{2,}", " ", out)
    out = "\n".join(line.rstrip() for line in out.splitlines())
    return re.sub(r"\n{3,}", "\n\n", out).strip()


def caption_warnings(text):
    """Problems worth showing in `plan` before anything is published."""
    warns = []
    if URL_RE.search(text or ""):
        warns.append("contains a URL - captions are not clickable, use 'link in bio'")
    first = (text or "").split("\n", 1)[0]
    if len(first) > 125:
        warns.append(f"first line is {len(first)} chars - only ~125 show before '... more'")
    if "—" in (text or ""):
        warns.append("contains an em dash - reads as machine-written")
    return warns


def finalize(cfg, text):
    limit = min(int(cfg["caption"].get("max_hashtags", 5)), 5)
    return cap_hashtags(text, limit)[: cfg["caption"].get("max_chars", 2200)]


def _title_from_filename(path):
    stem = Path(path).stem
    stem = re.sub(r"^[\d\-_. ]+", "", stem)          # strip leading 01_ / 2026-04-02
    stem = re.sub(r"^(reel|story|manual)_", "", stem)  # calendar names: 13-30_reel_<title>
    stem = re.sub(r"[_\-]+", " ", stem)
    stem = re.sub(r"\s+", " ", stem).strip()
    return stem[:1].upper() + stem[1:] if stem else "New from the app"


def _hashtag_line(cfg):
    tags = cfg["caption"].get("hashtags") or []
    limit = min(int(cfg["caption"].get("max_hashtags", 5)), 5)
    cleaned = []
    for tag in tags[:limit]:
        tag = tag.strip().lstrip("#")
        if tag:
            cleaned.append("#" + tag)
    return " ".join(cleaned)


def template_caption(cfg, path):
    tpl = cfg["caption"].get("template") or "{title}\n\n{hashtags}"
    text = tpl.format(
        title=_title_from_filename(path),
        hashtags=_hashtag_line(cfg),
        filename=Path(path).name,
    )
    return finalize(cfg, text)


def claude_caption(cfg, path, context=""):
    key = cfg.get("anthropic_api_key")
    if not key:
        return None
    from ..config import brand_text
    brand = brand_text(cfg).strip() or "(no brand notes provided)"
    prompt = PROMPT.format(
        brand=brand,
        filename=Path(path).name,
        context=f"Extra context: {context}" if context else "",
        max_hashtags=min(int(cfg["caption"].get("max_hashtags", 5)), 5),
        max_chars=cfg["caption"].get("max_chars", 2200),
    )
    try:
        with urllib.request.urlopen(anthropic_request(key, prompt), timeout=180) as resp:
            data = json.loads(resp.read().decode())
    except (urllib.error.URLError, ValueError) as exc:
        print(f"  caption: Claude call failed ({exc}); falling back to template")
        return None
    text = response_text(data)
    return finalize(cfg, text) if text else None


def caption_for(cfg, path, context=""):
    mode = cfg["caption"].get("mode", "auto")
    if mode == "none":
        return ""
    side = sidecar_caption(path)
    if side:
        return finalize(cfg, side)
    if mode == "sidecar":
        return template_caption(cfg, path)
    if mode == "auto":
        generated = claude_caption(cfg, path, context)
        if generated:
            return generated
    return template_caption(cfg, path)
