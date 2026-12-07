# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
"""
Prepare a day (by default TOMORROW): every post exists, with its caption, the day before.

Runs every day at workflow.prepare_at (scheduler), or by hand: `igautopilot prepare`.

  1. files you dropped into 4-calendar/<day>/        -> approved, as they are
  2. free slots <- 4-calendar/backlog/reels|stories/  -> approved (you made them)
  3. mode auto:     free reel slots <- built from idea cards (new or approved)  -> draft
     mode assisted: free reel slots <- built from idea cards YOU approved       -> draft
                    still empty -> notification: "make these from 3-studio/ideas/"
     mode manual:   nothing generated
  4. every item gets a caption file now, so you can read and edit it tonight
  5. drafts wait for your OK if workflow.require_approval (dashboard / `approve`)
"""
from __future__ import annotations

import datetime as dt
import shutil

from ..config import paths_of
from ..content import calendar as cal
from ..content.captions import caption_for
from . import designs, ideas
from .render import render, slideshow


def tomorrow():
    return dt.date.today() + dt.timedelta(days=1)


def _build_from_card(cfg, data, card, status, log):
    """idea card -> design -> render -> file in the day folder. Returns the item or None."""
    folder, kind = designs.build(cfg, card)
    if folder is None:
        return None
    files = render(cfg, folder, log=log)
    if kind == "carousel":
        mode = (cfg.get("workflow") or {}).get("carousel_as", "video")
        if mode == "manual":
            tmp = paths_of(cfg).cache / f"{folder.name}.zip"
            shutil.make_archive(str(tmp.with_suffix("")), "zip", files[0].parent)
            return cal.add_item(cfg, data, "manual", tmp, title=card["title"], status="manual",
                                source=f"auto:{card.get('id')}", caption=card.get("caption"))
        video = slideshow(cfg, files, paths_of(cfg).cache / f"{folder.name}.mp4")
        return cal.add_item(cfg, data, "reel", video, title=card["title"], status=status,
                            source=f"auto:{card.get('id')}", caption=card.get("caption"))
    return cal.add_item(cfg, data, "reel", files[0], title=card["title"], status=status,
                        source=f"auto:{card.get('id')}", caption=card.get("caption"), move=False)


def prepare(cfg, day=None, log=print, notify=None):
    day = day or tomorrow()
    wf = cfg.get("workflow") or {}
    mode = wf.get("mode", "manual")
    status = "draft" if wf.get("require_approval", True) else "approved"
    data = unfill_placeholders(cfg, cal.load_day(cfg, day))
    log(f"Preparing {day} (mode: {mode})")
    summary = {"backlog": 0, "built": 0, "empty": 0, "errors": []}

    # 2. backlog
    for kind in ("reel", "story"):
        for f in cal.backlog_files(cfg, kind):
            if not cal.free_slot(cfg, data, kind):
                break
            item = cal.add_item(cfg, data, kind, f, title=f.stem, status="approved", source="backlog")
            log(f"  {item['slot']} {kind:<5} from backlog: {f.name}")
            summary["backlog"] += 1

    # 3. generated
    if mode in ("auto", "assisted") and cal.free_slot(cfg, data, "reel"):
        allowed = {"auto": ("new", "approved"), "assisted": ("approved",)}[mode]
        fmts = set()
        for f in wf.get("auto_formats") or []:
            fmts.add("carousel" if f.startswith("carousel") else f)
        cards = [c for c in ideas.all_cards(cfg, allowed) if c["format"] in fmts]
        if not cards and mode == "auto":
            log("  no idea cards left - writing new ones from the research")
            ideas.generate(cfg, count=5, formats=sorted(fmts), log=log)
            cards = [c for c in ideas.all_cards(cfg, allowed) if c["format"] in fmts]
        for card in cards:
            if not cal.free_slot(cfg, data, "reel"):
                break
            try:
                item = _build_from_card(cfg, data, card, status, log)
            except Exception as exc:   # one broken card must not stop the day
                summary["errors"].append(f"{card['title']}: {exc}")
                log(f"  ! could not build '{card['title']}': {exc}")
                if isinstance(exc, RenderError):
                    break
                continue
            if item:
                ideas.set_status(card["path"], "used")
                summary["built"] += 1
                log(f"  {item['slot']} {item['kind']:<5} built from idea: {card['title']}  [{item['status']}]")

    # 4. captions now, so they can be reviewed tonight
    for item in data["items"]:
        if item["kind"] != "reel" or item["status"] not in cal.OPEN:
            continue
        path = cal.item_path(cfg, data, item)
        txt = path.with_suffix(".txt")
        if path.exists() and not txt.exists():
            txt.write_text(caption_for(cfg, path) + "\n", encoding="utf-8")

    for kind in ("reel", "story"):
        used = {i["slot"] for i in data["items"] if i["kind"] in (kind, "manual") and i["status"] != "skipped"}
        for slot in [s for s in cal.slots(cfg, kind) if s not in used]:
            data["items"].append({"id": f"empty-{kind}-{slot}", "slot": slot, "kind": kind, "file": "",
                                  "title": "(empty)", "status": "skipped", "source": "",
                                  "note": "nothing to post: add a file to this day folder or the backlog"})
            summary["empty"] += 1
    # placeholders are dropped automatically when a real file takes the slot (calendar.save_day)
    data["prepared_at"] = dt.datetime.now().isoformat(timespec="seconds")
    data["mode"] = mode
    cal.save_day(cfg, data)

    drafts = sum(1 for i in data["items"] if i["status"] == "draft")
    msg = (f"{day}: {summary['backlog']} from backlog, {summary['built']} built, "
           f"{summary['empty']} empty slot(s), {drafts} waiting for your OK")
    log(msg)
    if notify and (drafts or summary["empty"]):
        notify(f"Tomorrow is prepared. {drafts} post(s) to approve, {summary['empty']} empty slot(s).")
    return data, summary


def unfill_placeholders(cfg, data):
    """Drop '(empty)' placeholders so a newly added file can take the slot."""
    data["items"] = [i for i in data["items"] if not i["id"].startswith("empty-")]
    return data
