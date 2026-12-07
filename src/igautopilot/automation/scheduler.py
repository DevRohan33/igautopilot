# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
"""
The daily timetable, with catch-up. `tick` runs every 15 minutes (and at login).

Each run does whatever is due and not yet done:

  - a reel / story slot has passed  -> post today's APPROVED item for that slot
                                       (4-calendar/<today>/; drafts wait for your OK)
  - workflow.prepare_at has passed  -> prepare TOMORROW (create/prepare.py)
  - research.every_days elapsed     -> refresh viral research (2-research/)
  - every sync_every_hours          -> refresh numbers for the dashboard (6-reports/data/)
  - a reminder has passed           -> desktop notification
  - Monday morning                  -> weekly analysis (6-reports/analysis/)
  - always                          -> rewrite workspace/dashboard.html

Catch-up rules:
  - if today was never prepared (computer was off yesterday evening), it is
    prepared now from the backlog / ideas, then posted on schedule
  - at least `min_gap_minutes` between two automatic posts of the same kind
  - nothing posts in quiet hours; a slot still missed by then is skipped for the day
"""
from __future__ import annotations

import datetime as dt

from ..config import paths_of, save_state
from ..content import calendar as cal
from ..content.captions import caption_for
from ..content.stories import as_story_video
from ..instagram.client import IGError
from .notify import notify as _notify

PERMANENT_CODES = {9, 100, 190, 200}
KEEP_DAYS = 21
_TITLE = {"title": "Instagram autopilot"}


def notify(msg):
    _notify(msg, title=_TITLE["title"])


def _t(hhmm):
    h, m = (int(x) for x in hhmm.split(":"))
    return dt.time(h, m)


def _quiet(now, sch):
    start, end = _t(sch.get("quiet_from", "23:00")), _t(sch.get("quiet_until", "07:00"))
    t = now.time()
    return (t >= start or t < end) if start > end else (start <= t < end)


def publish_item(client, cfg, data, item, log):
    """Post one calendar item. Returns the media id or None."""
    path = cal.item_path(cfg, data, item)
    log(f"-> {item['kind']} {item['slot']} {item['file']}")
    if not path.exists():
        item.update(status="failed", error=f"file missing: {path.name}")
        cal.save_day(cfg, data)
        log("  file missing")
        return None
    try:
        if item["kind"] == "story":
            media_id = client.post_story(str(as_story_video(path, cfg)), log=log)
        else:
            media_id = client.post_reel(str(path), caption=caption_for(cfg, path),
                                        share_to_feed=cfg.get("share_to_feed", True), log=log)
    except IGError as exc:
        if exc.status is None and not exc.payload:
            log(f"  network problem ({exc}); will retry on the next run")
            return None
        item["tries"] = item.get("tries", 0) + 1
        item["error"] = str(exc)
        if exc.code in PERMANENT_CODES or item["tries"] >= 3:
            item["status"] = "failed"
            notify(f"Could not post {item['file']}: {exc}"[:200])
        cal.save_day(cfg, data)
        log(f"  FAILED: {exc}")
        return None
    except Exception as exc:   # ffmpeg missing, bad image
        item.update(status="failed", error=str(exc))
        cal.save_day(cfg, data)
        log(f"  could not prepare {path.name}: {exc}")
        return None
    cal.mark_posted(cfg, data, item, media_id)
    return media_id


def today_plan(cfg, state, now=None):
    """[(time, kind, status)] for today, for `today` and the dashboard."""
    now = now or dt.datetime.now()
    data = cal.load_day(cfg, now.date(), register=False)
    rows = [(i["slot"], i["kind"], f"{i['status']:<9} {i.get('title') or i['file']}") for i in data["items"]]
    if not data["items"]:
        for kind in ("reel", "story"):
            rows += [(s, kind, "not prepared yet") for s in cal.slots(cfg, kind)]
    sch = cfg.get("schedule") or {}
    day_log = (state.get("schedule_log") or {}).get(now.date().isoformat(), {})
    prep = (cfg.get("workflow") or {}).get("prepare_at")
    if prep:
        rows.append((prep, "app", f"prepare tomorrow  [{day_log.get('prepare') or 'planned'}]"))
    for s, msg in (sch.get("reminders") or {}).items():
        rows.append((s, "you", f"{msg}  [{day_log.get(f'remind@{s}') or 'planned'}]"))
    return sorted(rows)


def _post_due(cfg, state, client_factory, log, now, sch, client):
    data = cal.load_day(cfg, now.date())
    quiet = _quiet(now, sch)
    gap = dt.timedelta(minutes=sch.get("min_gap_minutes", 90))
    waiting = []
    for kind in ("reel", "story"):
        due = [i for i in data["items"] if i["kind"] == kind and i["slot"] != "--:--"
               and _t(i["slot"]) <= now.time() and i["status"] in ("approved", "draft")]
        if not due:
            continue
        if quiet:
            for i in due:
                i["status"], i["note"] = "skipped", "missed: computer was off until quiet hours"
            cal.save_day(cfg, data)
            log(f"{kind}: {len(due)} slot(s) missed, skipped for today (quiet hours)")
            continue
        ready = [i for i in due if i["status"] == "approved"]
        waiting += [i for i in due if i["status"] == "draft"]
        if not ready:
            continue
        last = (state.get("last_auto") or {}).get(kind)
        if last and now - dt.datetime.fromisoformat(last) < gap:
            log(f"{kind}: {ready[0]['slot']} slot waiting - last {kind} went out at {last[11:16]}")
            continue
        client = client or client_factory()
        if publish_item(client, cfg, data, ready[0], log):
            state.setdefault("last_auto", {})[kind] = now.isoformat(timespec="seconds")
            save_state(state)
    for i in data["items"]:
        if i["status"] == "manual" and _t(i["slot"]) <= now.time() and not i.get("reminded"):
            notify(f"Post by hand now: {i.get('title') or i['file']} (4-calendar/{data['date']}/)")
            i["reminded"] = True
            cal.save_day(cfg, data)
    if waiting:
        key = f"approval@{now.date()}"
        if not state.get(key):
            notify(f"{len(waiting)} post(s) due today still need your OK (dashboard or `igautopilot approve`)")
            state[key] = True
            save_state(state)
    return client


def tick(cfg, state, client_factory, log, now=None):
    from ..create.prepare import prepare
    from ..insights.analyze import analyze, write_report

    now = now or dt.datetime.now()
    _TITLE["title"] = cfg.get("brand_name") or "Instagram autopilot"
    sch = cfg.get("schedule") or {}
    wf = cfg.get("workflow") or {}
    if sch.get("paused"):
        log("schedule paused (config.json -> schedule.paused)")
        return
    log_all = state.setdefault("schedule_log", {})
    for old in sorted(log_all)[:-KEEP_DAYS]:
        log_all.pop(old, None)
    day = log_all.setdefault(now.date().isoformat(), {})
    client = None

    # today never prepared (computer off last evening): do it now
    if not cal.day_file(cfg, now.date()).exists() and not _quiet(now, sch):
        prepare(cfg, now.date(), log=log, notify=notify)

    client = _post_due(cfg, state, client_factory, log, now, sch, client)

    prep = wf.get("prepare_at")
    if prep and _t(prep) <= now.time() and "prepare" not in day:
        try:
            prepare(cfg, now.date() + dt.timedelta(days=1), log=log, notify=notify)
            day["prepare"] = f"done {now:%H:%M}"
        except Exception as exc:
            day["prepare"] = f"failed: {exc}"
            log(f"prepare failed: {exc}")
        save_state(state)

    for s, msg in (sch.get("reminders") or {}).items():
        k = f"remind@{s}"
        if _t(s) > now.time() or k in day:
            continue
        late = dt.datetime.combine(now.date(), _t(s))
        if not _quiet(now, sch) and now - late < dt.timedelta(hours=3):
            notify(msg)
            day[k] = f"shown {now:%H:%M}"
            log(f"reminder: {msg}")
        else:
            day[k] = "skipped (too late)"
        save_state(state)

    r = cfg.get("research") or {}
    last_r = state.get("last_research")
    if wf.get("mode") in ("auto", "assisted") and (
            not last_r or now - dt.datetime.fromisoformat(last_r) >= dt.timedelta(days=r.get("every_days", 7))):
        from ..research import viral
        try:
            client = client or client_factory()
            viral.run(client, cfg, log=log)
            state["last_research"] = now.isoformat(timespec="seconds")
            save_state(state)
        except IGError as exc:
            log(f"research failed: {exc}")

    hours = sch.get("sync_every_hours", 6)
    last_s = state.get("last_sync")
    if hours and (not last_s or now - dt.datetime.fromisoformat(last_s) >= dt.timedelta(hours=hours)):
        from ..insights.sync import sync
        try:
            client = client or client_factory()
            sync(client, cfg, log=log)
            state["last_sync"] = now.isoformat(timespec="seconds")
            save_state(state)
        except IGError as exc:
            log(f"sync failed: {exc}")

    wa = sch.get("weekly_analysis") or {}
    if wa and now.weekday() == wa.get("weekday", 0) and now.time() >= _t(wa.get("time", "09:00")):
        week = f"{now.isocalendar()[0]}-W{now.isocalendar()[1]}"
        if state.get("last_analysis_week") != week:
            try:
                client = client or client_factory()
                dest = write_report(analyze(client, cfg, log=log), paths_of(cfg).analysis)
                state["last_analysis_week"] = week
                save_state(state)
                log(f"weekly analysis written: {dest}")
                notify("Weekly Instagram report is ready in 6-reports/analysis/")
            except IGError as exc:
                log(f"weekly analysis failed: {exc}")

    try:
        from ..dashboard.data import export_html
        export_html(cfg)
    except Exception as exc:   # the dashboard must never stop posting
        log(f"dashboard snapshot failed: {exc}")
