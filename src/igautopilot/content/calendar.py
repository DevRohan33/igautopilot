# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
"""
The calendar: 4-calendar/<date>/ holds one day's posts, prepared the day before.

    4-calendar/
    ├── backlog/reels/      finished videos, used for the next free reel slot
    ├── backlog/stories/    finished story frames, used for the next free story slot
    └── 2026-12-08/
        ├── 13-30_reel_my-tip.mp4
        ├── 13-30_reel_my-tip.txt      caption (edit it!)
        └── day.json

day.json items:
    {"id", "slot": "13:30", "kind": "reel|story|manual", "file", "title",
     "status": "draft|approved|posted|failed|manual|done|skipped",
     "source": "you|backlog|auto:<idea id>", "media_id", "posted_at", "error"}

  draft     generated, waits for your OK (dashboard, or `igautopilot approve`)
  approved  will post at its slot
  manual    the API can't post it: you post it from the phone, then mark it done

Files you drop straight into a day folder are picked up and approved: you made them.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import shutil
from pathlib import Path

from ..config import IMAGE_EXTS, VIDEO_EXTS, paths_of

OPEN = ("draft", "approved", "manual")


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")[:40] or "post"


def slots(cfg, kind):
    sch = cfg.get("schedule") or {}
    return sorted(sch.get("reels" if kind == "reel" else "stories", []))


def day_file(cfg, day):
    return paths_of(cfg).day(day) / "day.json"


def load_day(cfg, day, register=True):
    folder = paths_of(cfg).day(day)
    f = folder / "day.json"
    data = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"date": str(day), "items": []}
    if register and folder.exists():
        _register_loose(cfg, data, folder)
    return data


def save_day(cfg, data):
    taken = {(i["kind"], i["slot"]) for i in data["items"] if not i["id"].startswith("empty-")
             and i["status"] != "skipped"}
    data["items"] = [i for i in data["items"]
                     if not (i["id"].startswith("empty-") and (i["kind"], i["slot"]) in taken)]
    data["items"].sort(key=lambda i: (i["slot"], i["kind"]))
    folder = paths_of(cfg).day(data["date"])
    folder.mkdir(parents=True, exist_ok=True)
    tmp = folder / "day.json.tmp"
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(folder / "day.json")


def free_slot(cfg, data, kind):
    used = {i["slot"] for i in data["items"] if i["kind"] in (kind, "manual") and i["status"] != "skipped"}
    for s in slots(cfg, kind):
        if s not in used:
            return s
    return None


def _register_loose(cfg, data, folder):
    """Media files dropped into a day folder by hand become approved items."""
    known = {i.get("file") for i in data["items"]}
    changed = False
    for f in sorted(folder.iterdir()):
        ext = f.suffix.lower()
        if f.name in known or f.name.startswith((".", "_")) or ext not in VIDEO_EXTS | IMAGE_EXTS:
            continue
        kind = "story" if (ext in IMAGE_EXTS or "story" in f.name.lower()) else "reel"
        slot = free_slot(cfg, data, kind)
        data["items"].append({"id": f.stem, "slot": slot or "--:--", "kind": kind, "file": f.name,
                              "title": f.stem, "status": "approved" if slot else "skipped",
                              "source": "you", "note": "" if slot else "no free slot that day"})
        changed = True
    if changed:
        save_day(cfg, data)


def add_item(cfg, data, kind, src, *, title, status, source, caption=None, move=True, slot=None):
    """Put a file into the day folder at the next free slot. Returns the item or None."""
    slot = slot or free_slot(cfg, data, "reel" if kind == "manual" else kind)
    if not slot:
        return None
    folder = paths_of(cfg).day(data["date"])
    folder.mkdir(parents=True, exist_ok=True)
    src = Path(src)
    name = f"{slot.replace(':', '-')}_{kind}_{_slug(title)}{src.suffix.lower()}"
    dest = folder / name
    (shutil.move if move else shutil.copy2)(str(src), dest)
    side = src.with_suffix(".txt")
    if caption:
        dest.with_suffix(".txt").write_text(caption.strip() + "\n", encoding="utf-8")
    elif side.exists():
        (shutil.move if move else shutil.copy2)(str(side), dest.with_suffix(".txt"))
    item = {"id": dest.stem, "slot": slot, "kind": kind, "file": name, "title": title,
            "status": status, "source": source}
    data["items"].append(item)
    data["items"].sort(key=lambda i: (i["slot"], i["kind"]))
    return item


def item_path(cfg, data, item):
    return paths_of(cfg).day(data["date"]) / item["file"]


def set_status(cfg, day, item_id, status):
    """item_id 'all' approves every draft. Returns how many changed."""
    data = load_day(cfg, day)
    n = 0
    for i in data["items"]:
        if item_id in ("all", i["id"]) and i["status"] != "posted":
            if item_id == "all" and i["status"] != "draft":
                continue
            i["status"] = status
            n += 1
    save_day(cfg, data)
    return n


def mark_posted(cfg, data, item, media_id):
    """Move the file to 5-published/<date>/ and add a line to records.jsonl."""
    p = paths_of(cfg)
    src = item_path(cfg, data, item)
    dest_dir = p.published / data["date"]
    dest_dir.mkdir(parents=True, exist_ok=True)
    caption = ""
    for f in (src, src.with_suffix(".txt")):
        if f.exists():
            if f.suffix == ".txt":
                caption = f.read_text(encoding="utf-8").strip()
            shutil.move(str(f), dest_dir / f.name)
    now = dt.datetime.now().isoformat(timespec="seconds")
    item.update(status="posted", media_id=media_id, posted_at=now)
    rec = {"date": data["date"], "slot": item["slot"], "kind": item["kind"], "title": item.get("title"),
           "file": f"{data['date']}/{item['file']}", "media_id": media_id, "posted_at": now,
           "source": item.get("source"), "caption": caption}
    p.published.mkdir(parents=True, exist_ok=True)
    with open(p.records, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")
    save_day(cfg, data)


def published_file(cfg, data, item):
    return paths_of(cfg).published / data["date"] / item["file"]


def backlog_files(cfg, kind):
    folder = paths_of(cfg).backlog / ("reels" if kind == "reel" else "stories")
    exts = VIDEO_EXTS if kind == "reel" else VIDEO_EXTS | IMAGE_EXTS
    if not folder.exists():
        return []
    return [f for f in sorted(folder.iterdir())
            if f.is_file() and f.suffix.lower() in exts and not f.name.startswith((".", "_"))]


def days(cfg, start=None, count=7):
    start = start or dt.date.today()
    return [start + dt.timedelta(days=i) for i in range(count)]


def read_records(cfg, limit=None):
    f = paths_of(cfg).records
    if not f.exists():
        return []
    rows = [json.loads(line) for line in f.read_text(encoding="utf-8").splitlines() if line.strip()]
    return rows[-limit:] if limit else rows
