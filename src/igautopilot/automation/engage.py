# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
"""Comment replies (live) and DM handling (drafts only, by design)."""
from __future__ import annotations

import json
from pathlib import Path

from ..instagram.client import IGError
from ..content.captions import anthropic_request, response_text

REPLY_PROMPT = """You reply to Instagram comments as this brand.

<brand>
{brand}
</brand>

The comment is on a post captioned: {caption}
Commenter @{username} wrote: {text}

Write a reply of 1-2 short sentences. Warm, specific, human. No hashtags.
Never promise a feature, date, discount, or refund. If the comment needs a real
human (a complaint, a bug, a billing issue, anything legal), reply with exactly:
ESCALATE

Return ONLY the reply text."""


def _claude(cfg, prompt):
    import urllib.error, urllib.request
    key = cfg.get("anthropic_api_key")
    if not key:
        return None
    try:
        with urllib.request.urlopen(anthropic_request(key, prompt, 2000), timeout=120) as resp:
            data = json.loads(resp.read().decode())
    except (urllib.error.URLError, ValueError):
        return None
    return response_text(data)


def _needs_human(cfg, text):
    low = (text or "").lower()
    return any(k in low for k in cfg["comments"].get("escalate_keywords", []))


def sweep_comments(client, cfg, state, apply=False, log=print):
    """Draft (and optionally post) replies to new comments on recent media."""
    from ..config import brand_text
    brand = brand_text(cfg).strip() or "(no brand notes provided)"
    replied = set(state.get("replied_comments") or [])
    me = client.whoami().get("username", "")
    results = {"drafts": [], "posted": [], "escalated": [], "skipped": 0}

    media = client.recent_media(limit=cfg["comments"].get("lookback_media", 5))
    for item in media:
        try:
            comments = client.comments(item["id"])
        except IGError as exc:
            log(f"  comments unavailable for {item['id']}: {exc}")
            continue
        for c in comments:
            cid = c.get("id")
            if not cid or cid in replied:
                results["skipped"] += 1
                continue
            if c.get("username") == me:
                continue
            if cfg["comments"].get("skip_if_already_replied", True):
                existing = ((c.get("replies") or {}).get("data")) or []
                if any(r.get("username") == me for r in existing):
                    replied.add(cid)
                    results["skipped"] += 1
                    continue

            text = c.get("text", "")
            if _needs_human(cfg, text):
                results["escalated"].append(
                    {"comment_id": cid, "username": c.get("username"),
                     "text": text, "permalink": item.get("permalink"),
                     "reason": "matched escalate keyword"}
                )
                continue

            draft = _claude(cfg, REPLY_PROMPT.format(
                brand=brand,
                caption=(item.get("caption") or "")[:300],
                username=c.get("username", "someone"),
                text=text,
            ))
            if not draft:
                results["escalated"].append(
                    {"comment_id": cid, "username": c.get("username"), "text": text,
                     "permalink": item.get("permalink"),
                     "reason": "no draft generated (missing ANTHROPIC_API_KEY?)"}
                )
                continue
            if draft.strip().upper().startswith("ESCALATE"):
                results["escalated"].append(
                    {"comment_id": cid, "username": c.get("username"), "text": text,
                     "permalink": item.get("permalink"), "reason": "model escalated"}
                )
                continue

            record = {"comment_id": cid, "username": c.get("username"),
                      "comment": text, "reply": draft,
                      "permalink": item.get("permalink")}
            if apply and cfg["comments"].get("auto_reply"):
                try:
                    client.reply_to_comment(cid, draft)
                    replied.add(cid)
                    results["posted"].append(record)
                    log(f"  replied to @{c.get('username')}")
                except IGError as exc:
                    log(f"  reply failed for {cid}: {exc}")
                    results["escalated"].append({**record, "reason": f"reply failed: {exc}"})
            else:
                results["drafts"].append(record)

    state["replied_comments"] = sorted(replied)[-5000:]
    return results


def sweep_dms(client, cfg, log=print):
    """
    Read-only. Instagram DM automation needs the Messaging API plus Meta app
    review, and unsolicited automated DMs risk account restriction, so this
    only ever produces drafts for you to send by hand.
    """
    try:
        convos = client.conversations()
    except IGError as exc:
        log(f"  DMs unavailable ({exc}). This needs the Instagram Messaging API "
            f"permissions and app review - see docs/01-instagram-api-setup.md.")
        return {"available": False, "threads": []}
    threads = []
    for convo in convos[:25]:
        msgs = client.messages(convo["id"])
        if msgs:
            threads.append({"conversation_id": convo["id"], "latest": msgs[0]})
    return {"available": True, "threads": threads}
