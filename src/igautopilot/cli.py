# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
"""
igautopilot - research, make, schedule and post Instagram content from folders on your computer.

  SET UP
    init                       create workspace/ (all folders, config, resource templates)
    where                      show every folder: what goes in, what comes out
    doctor                     check token, account, quota, folders, tools
    resources [--scan]         how complete 1-resources/ is; --scan reads access.md sources

  RESEARCH + MAKE
    research                   find viral posts in your niche   -> 2-research/<date>/
    ideas [--count 5]          write idea cards                 -> 3-studio/ideas/
    render DESIGN              render an HTML design            -> 3-studio/renders/

  PLAN + POST
    prepare [DATE]             prepare a day (default: tomorrow) -> 4-calendar/<date>/
    plan                       show today and tomorrow
    approve DATE [ID|all]      approve drafts (default: all of that day)
    post [--dry-run]           post today's next approved item now
    today                      today's timetable
    tick                       what the scheduler runs every 15 min

  RESULTS
    sync                       refresh numbers                   -> 6-reports/data/
    report                     recent post performance           -> 6-reports/performance/
    analyze                    full account analysis             -> 6-reports/analysis/
    comments                   draft replies to comments         -> 6-reports/drafts/
    dms                        read-only DM digest               -> 6-reports/drafts/
    dashboard [--export]       live dashboard in the browser (or write workspace/dashboard.html)
    token                      renew an Instagram-login token now (also automatic, weekly)

Use --workspace PATH (or IG_WORKSPACE=PATH) for another workspace, e.g. one per account.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import sys
import traceback
from pathlib import Path

from . import __version__
from . import paths as _paths
from . import resources
from .automation.engage import sweep_comments, sweep_dms
from .automation.scheduler import publish_item, tick, today_plan
from .config import load_config, load_state, paths_of, save_state, set_env_value
from .content import calendar as cal
from .content.captions import caption_warnings
from .instagram.client import IGError, InstagramClient, instagram_login, refresh_instagram_token


def _logger(p, quiet=False):
    p.logs.mkdir(parents=True, exist_ok=True)
    path = p.logs / f"{dt.date.today():%Y-%m}.log"

    def log(msg=""):
        stamp = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(f"{stamp} {msg}\n")
        if not quiet:
            print(msg, flush=True)
    return log


def _client(cfg):
    return InstagramClient(cfg["access_token"], cfg["ig_user_id"], cfg["api_version"])


def _date(text, default):
    if not text:
        return default
    if text in ("today", "tomorrow"):
        return dt.date.today() + dt.timedelta(days=1 if text == "tomorrow" else 0)
    return dt.date.fromisoformat(text)


REFRESH_EVERY_DAYS = 7


def _keep_token_fresh(cfg, log, force=False):
    """Instagram-login tokens last 60 days and can be renewed once a day old. Renew weekly."""
    token = cfg.get("access_token")
    if not instagram_login(token):
        return False
    state = load_state()
    last = state.get("token_refreshed_at")
    if not force and last and (dt.datetime.now() - dt.datetime.fromisoformat(last)).days < REFRESH_EVERY_DAYS:
        return False
    try:
        new, expires = refresh_instagram_token(token)
    except IGError as exc:
        log(f"token refresh skipped ({exc}); a brand-new token can only be renewed after 24h")
        return False
    set_env_value("IG_ACCESS_TOKEN", new, paths_of(cfg).env)
    cfg["access_token"] = new
    state["token_refreshed_at"] = dt.datetime.now().isoformat(timespec="seconds")
    save_state(state)
    log(f"token renewed, valid for {int(expires) // 86400 if expires else 60} days")
    return True


# ================================================================ set up

def cmd_init(cfg, args, log):
    """Copy the template into the workspace. Never overwrites a file that exists."""
    p = paths_of(cfg)
    created = []
    for src in sorted(_paths.TEMPLATE_DIR.rglob("*")):
        if src.name == ".DS_Store" or "__pycache__" in src.parts:
            continue
        dest = p.workspace / str(src.relative_to(_paths.TEMPLATE_DIR)).replace("dot-env", ".env")
        if src.is_dir():
            dest.mkdir(parents=True, exist_ok=True)
        elif not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
            created.append(dest)
    p.make_dirs()
    if p.env.exists():
        p.env.chmod(0o600)
    log(f"Workspace: {p.workspace}")
    log(f"{len(created)} file(s) created" + (", existing files left alone." if created else
                                              " (everything was already there)."))
    log("")
    cmd_where(cfg, args, log)
    log("\nNext (docs/00-start-here.md):")
    log("  1. token        -> workspace/.env            (docs/01-instagram-api-setup.md)")
    log("  2. your product -> workspace/1-resources/    (docs/05-resources.md)")
    log("  3. your mode    -> workspace/config.json -> workflow.mode  (manual | assisted | auto)")
    log("  4. igautopilot doctor")
    return 0


def _count(path):
    """Files a person would care about: skips _README.md, _shared/, .hidden."""
    if not path.exists():
        return "missing"
    if path.is_file():
        return "file"
    n = sum(1 for f in path.rglob("*") if f.is_file()
            and not any(part.startswith((".", "_")) for part in f.relative_to(path).parts))
    return f"{n} file(s)"


def cmd_where(cfg, args, log):
    p = paths_of(cfg)
    log(f"workspace: {p.workspace}")
    group = None
    for g, path, what in p.layout():
        if g != group:
            log(f"\n{g.upper()}")
            group = g
        rel = path.relative_to(p.workspace)
        shown = str(rel) if path.name in p.FILES else f"{rel}/"
        log(f"  {shown:<24} {_count(path):<11} {what}")
    return 0


def cmd_doctor(cfg, args, log):
    p = paths_of(cfg)
    ok = True
    log("igautopilot - preflight check\n")
    log(f"workspace   : {p.workspace}")
    mode = (cfg.get("workflow") or {}).get("mode", "manual")
    log(f"mode        : {mode}")
    ig_login = instagram_login(cfg["access_token"])
    kind = "Instagram login" if ig_login else "Facebook login"
    log(f"token       : {f'set ({kind})' if cfg['access_token'] else 'MISSING -> put IG_ACCESS_TOKEN in workspace/.env'}")
    log(f"claude key  : {'set' if cfg['anthropic_api_key'] else 'not set (captions/ideas use templates)'}")
    if mode in ("auto", "assisted") and not cfg["anthropic_api_key"]:
        log("  ! auto/assisted modes write ideas with Claude: add ANTHROPIC_API_KEY to workspace/.env")
    r = cfg.get("research") or {}
    if (r.get("accounts") or r.get("hashtags")) and ig_login:
        log("  ! research.accounts/hashtags need a Facebook-login token (route B); inbox.csv still works")
    log(f"ffmpeg      : {'found' if shutil.which('ffmpeg') else 'missing (needed for image stories and rendering)'}")
    try:
        import playwright  # noqa: F401
        log("playwright  : found")
    except ImportError:
        log('playwright  : missing (needed to render designs: pip install -e ".[studio]")'
            + ("  ! required in auto mode" if mode == "auto" else ""))
    for name, state, detail in resources.status(cfg):
        if state in ("empty", "partial"):
            log(f"resources   : {name} is {state} ({detail})")
    if not cfg["access_token"] or not (cfg["ig_user_id"] or ig_login):
        if not cfg["ig_user_id"] and not ig_login and cfg["access_token"]:
            log("ig_user_id  : MISSING -> put IG_USER_ID in workspace/.env")
        return 1
    try:
        client = _client(cfg)
        me = client.whoami()
        log(f"\naccount     : @{me.get('username')}  ({me.get('followers_count')} followers)")
    except IGError as exc:
        log(f"\n  x cannot read the account: {exc}  (see docs/09-troubleshooting.md)")
        return 1
    try:
        limit = client.publishing_limit()
        log(f"post quota  : {limit['remaining']} of {limit['total']} left in the last 24h")
    except IGError as exc:
        log(f"post quota  : unreadable ({exc}) - the publish permission may be missing")
        ok = False
    log("\n" + ("All good. Next: igautopilot prepare" if ok else "Fix the items marked x or ! above."))
    return 0 if ok else 1


def cmd_resources(cfg, args, log):
    if args.scan:
        resources.scan_access(cfg, log=log)
    for name, state, detail in resources.status(cfg):
        log(f"  {state:<9} {name:<18} {detail}")
    log(f"\nFill these in: {paths_of(cfg).resources}  (docs/05-resources.md)")
    return 0


# ================================================================ research + make

def cmd_research(cfg, args, log):
    from .research import viral
    client = _client(cfg) if cfg["access_token"] else None
    if client is None:
        log("No token: researching 2-research/inbox.csv only.")
    viral.run(client, cfg, log=log)
    state = load_state()
    state["last_research"] = dt.datetime.now().isoformat(timespec="seconds")
    save_state(state)
    return 0


def cmd_ideas(cfg, args, log):
    from .create import ideas
    fmts = args.target or None
    written = ideas.generate(cfg, count=args.count or 5, formats=fmts, log=log)
    log(f"\n{len(written)} card(s) in {paths_of(cfg).ideas}. Edit them; set status: approved on the ones to make.")
    return 0


def cmd_render(cfg, args, log):
    from .create.render import find_design, render
    if not args.target:
        names = [d.name for d in paths_of(cfg).designs.iterdir() if d.is_dir() and not d.name.startswith("_")]
        log("Which design? " + ", ".join(sorted(names)))
        return 1
    for name in args.target:
        render(cfg, find_design(cfg, name), log=log)
    return 0


# ================================================================ plan + post

def cmd_prepare(cfg, args, log):
    from .create.prepare import prepare, tomorrow
    day = _date(args.target[0] if args.target else None, tomorrow())
    prepare(cfg, day, log=log)
    _show_day(cfg, day, log)
    return 0


def _show_day(cfg, day, log):
    data = cal.load_day(cfg, day, register=False)
    log(f"\n{day}  ({paths_of(cfg).day(day)})")
    if not data["items"]:
        log("  nothing planned")
    for i in data["items"]:
        log(f"  {i['slot']}  {i['kind']:<6} {i['status']:<9} {i.get('title') or i['file']}")
        txt = (paths_of(cfg).day(day) / i["file"]).with_suffix(".txt") if i.get("file") else None
        if txt and txt.exists():
            for w in caption_warnings(txt.read_text(encoding="utf-8")):
                log(f"      ! caption: {w}")


def cmd_plan(cfg, args, log):
    for day in (dt.date.today(), dt.date.today() + dt.timedelta(days=1)):
        _show_day(cfg, day, log)
    log("\nApprove drafts: igautopilot approve <date>   or use the dashboard.")
    return 0


def cmd_approve(cfg, args, log):
    if not args.target:
        log("Usage: igautopilot approve <date|today|tomorrow> [item id|all]")
        return 1
    day = _date(args.target[0], None)
    n = cal.set_status(cfg, day, args.target[1] if len(args.target) > 1 else "all", "approved")
    log(f"{n} item(s) approved for {day}")
    _show_day(cfg, day, log)
    return 0


def cmd_post(cfg, args, log):
    data = cal.load_day(cfg, dt.date.today())
    ready = [i for i in data["items"] if i["status"] == "approved" and i["kind"] in ("reel", "story")]
    if not ready:
        log("Nothing approved for today. See: igautopilot plan")
        return 0
    item = ready[0]
    if args.dry_run:
        log(f"[dry run] would post {item['kind']} {item['file']}")
        return 0
    client = _client(cfg)
    limit = client.publishing_limit()
    if limit["remaining"] <= 0:
        log("Posting quota used up for the last 24h. Try later.")
        return 0
    return 0 if publish_item(client, cfg, data, item, log) else 1


def cmd_today(cfg, args, log):
    log(f"Today, {dt.date.today():%a %d %b}\n")
    for when, kind, status in today_plan(cfg, load_state()):
        log(f"  {when}  {kind:<6} {status}")
    backlog = len(cal.backlog_files(cfg, "reel"))
    per_day = len(cal.slots(cfg, "reel")) or 1
    log(f"\nbacklog: {backlog} reel(s) (~{backlog // per_day} day(s))  ·  "
        f"mode: {(cfg.get('workflow') or {}).get('mode')}")
    return 0


def cmd_tick(cfg, args, log):
    tick(cfg, load_state(), lambda: _client(cfg), log)
    return 0


# ================================================================ results

def cmd_sync(cfg, args, log):
    from .insights.sync import sync
    sync(_client(cfg), cfg, log=log)
    state = load_state()
    state["last_sync"] = dt.datetime.now().isoformat(timespec="seconds")
    save_state(state)
    return 0


def cmd_report(cfg, args, log):
    client = _client(cfg)
    media = client.recent_media(limit=args.count or 10)
    rows = []
    log(f"  {'date':<12}{'views':>9}{'reach':>9}{'likes':>8}{'saves':>8}  caption")
    for item in media:
        ins = client.media_insights(item["id"], product_type=item.get("media_product_type"))
        date = (item.get("timestamp") or "")[:10]
        cap = (item.get("caption") or "").replace("\n", " ")[:42]
        log(f"  {date:<12}{str(ins.get('views', '-')):>9}{str(ins.get('reach', '-')):>9}"
            f"{str(ins.get('likes', item.get('like_count', '-'))):>8}{str(ins.get('saved', '-')):>8}  {cap}")
        rows.append({"id": item["id"], "date": date, "permalink": item.get("permalink"),
                     "caption": item.get("caption"), **ins})
    out = paths_of(cfg).performance
    out.mkdir(parents=True, exist_ok=True)
    dest = out / f"report-{dt.date.today():%Y-%m-%d}.json"
    dest.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    log(f"\nSaved {dest}")
    return 0


def cmd_analyze(cfg, args, log):
    from .insights.analyze import analyze, write_report
    result = analyze(_client(cfg), cfg, count=args.count or 30, days=args.days or 30, log=log)
    dest = write_report(result, paths_of(cfg).analysis)
    for f in result["findings"]:
        log(f"  - {f}")
    log(f"\nFull report: {dest}")
    return 0


def _write_drafts(cfg, kind, text):
    out = paths_of(cfg).drafts
    out.mkdir(parents=True, exist_ok=True)
    dest = out / f"{kind}-{dt.date.today():%Y-%m-%d}.md"
    dest.write_text(text, encoding="utf-8")
    return dest


def cmd_comments(cfg, args, log):
    state = load_state()
    res = sweep_comments(_client(cfg), cfg, state, apply=args.apply, log=log)
    save_state(state)
    L = [f"# Comment drafts - {dt.datetime.now():%Y-%m-%d %H:%M}\n"]
    if res["escalated"]:
        L.append("## Needs you\n")
        L += [f"- **@{e['username']}**: {e['text']}\n  - reason: {e['reason']}  {e.get('permalink') or ''}"
              for e in res["escalated"]]
    if res["drafts"]:
        L.append("\n## Draft replies (copy, edit, paste)\n")
        L += [f"### @{d['username']}\n\n> {d['comment']}\n\n{d['reply']}\n\n{d['permalink']}\n" for d in res["drafts"]]
    if res["posted"]:
        L.append("\n## Already posted\n")
        L += [f"- @{d['username']}: {d['reply']}" for d in res["posted"]]
    if len(L) == 1:
        log("No new comments to handle.")
        return 0
    log(f"{len(res['drafts'])} draft(s), {len(res['escalated'])} need you. Saved {_write_drafts(cfg, 'comments', chr(10).join(L))}")
    return 0


def cmd_dms(cfg, args, log):
    res = sweep_dms(_client(cfg), cfg, log=log)
    if not res["available"]:
        return 1
    lines = [f"# DM digest - {dt.datetime.now():%Y-%m-%d %H:%M}\n"]
    lines += [f"- {t['latest'].get('created_time', '')[:16]}  {t['latest'].get('message')}" for t in res["threads"]]
    log(f"{len(res['threads'])} thread(s). Saved {_write_drafts(cfg, 'dms', chr(10).join(lines))}")
    log("Replies stay manual by design (docs/01-instagram-api-setup.md, 'Why DMs are drafts only').")
    return 0


def cmd_dashboard(cfg, args, log):
    from .dashboard.data import export_html
    if args.export:
        log(f"wrote {export_html(cfg)} - open it in a browser")
        return 0
    from .dashboard.server import serve
    export_html(cfg)
    serve(port=args.port or (cfg.get("dashboard") or {}).get("port", 8765),
          open_browser=not args.no_browser, log=log)
    return 0


def cmd_token(cfg, args, log):
    if not instagram_login(cfg["access_token"]):
        log("Only Instagram-login tokens (IGAA...) renew here. A Facebook-login token is renewed "
            "by redoing step 6 of docs/01-instagram-api-setup.md.")
        return 1
    return 0 if _keep_token_fresh(cfg, log, force=True) else 1


# ================================================================ entry

COMMANDS = {
    "init": cmd_init, "where": cmd_where, "doctor": cmd_doctor, "resources": cmd_resources,
    "research": cmd_research, "ideas": cmd_ideas, "render": cmd_render,
    "prepare": cmd_prepare, "plan": cmd_plan, "approve": cmd_approve, "post": cmd_post,
    "today": cmd_today, "tick": cmd_tick,
    "sync": cmd_sync, "report": cmd_report, "analyze": cmd_analyze,
    "comments": cmd_comments, "dms": cmd_dms, "dashboard": cmd_dashboard, "token": cmd_token,
}
ALIASES = {"paths": "where"}
AUTO_REFRESH = {"post", "report", "analyze", "comments", "dms", "tick", "sync", "research"}
NO_LOG = {"where", "dashboard"}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="igautopilot", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=sorted(COMMANDS) + sorted(ALIASES), metavar="command")
    ap.add_argument("target", nargs="*", help="date / item id / design name, depending on the command")
    ap.add_argument("--workspace", metavar="PATH", help="workspace folder (default: ./workspace)")
    ap.add_argument("--count", type=int, default=None, help="how many items")
    ap.add_argument("--days", type=int, default=None, help="insights window in days (max 30)")
    ap.add_argument("--dry-run", action="store_true", help="show, do not publish")
    ap.add_argument("--apply", action="store_true", help="comments: actually post replies")
    ap.add_argument("--scan", action="store_true", help="resources: read the access.md sources")
    ap.add_argument("--export", action="store_true", help="dashboard: write the snapshot file only")
    ap.add_argument("--port", type=int, default=None, help="dashboard port (default 8765)")
    ap.add_argument("--no-browser", action="store_true", help="dashboard: don't open a browser")
    ap.add_argument("--quiet", action="store_true", help="log to file only")
    ap.add_argument("--version", action="version", version=f"igautopilot {__version__}")
    args = ap.parse_args(argv)
    command = ALIASES.get(args.command, args.command)

    if args.workspace:
        os.environ["IG_WORKSPACE"] = str(Path(args.workspace).expanduser().resolve())
    cfg = load_config()
    p = paths_of(cfg)
    if command in NO_LOG or (command != "init" and not p.workspace.exists()):
        log = (lambda msg="": None) if args.quiet else (lambda msg="": print(msg, flush=True))
    else:
        log = _logger(p, args.quiet)
        log(f"$ igautopilot {command} {' '.join(args.target)}".rstrip())
    if command not in ("init", "where") and not p.workspace.exists():
        log(f"No workspace at {p.workspace}. Run: igautopilot init")
        return 1
    try:
        if command in AUTO_REFRESH and not args.dry_run and cfg["access_token"]:
            _keep_token_fresh(cfg, log)
        return COMMANDS[command](cfg, args, log)
    except BrokenPipeError:   # output piped into head/less and closed early: exit quietly
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 1
    except IGError as exc:
        log(f"ERROR: {exc}")
        return 1
    except Exception:
        log("UNEXPECTED ERROR:\n" + traceback.format_exc())
        return 1


if __name__ == "__main__":
    sys.exit(main())
