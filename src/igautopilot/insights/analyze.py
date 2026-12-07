# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
"""
Account analysis: profile check, per-post performance, caption hygiene and
posting cadence, written to workspace/6-reports/analysis/analysis-<date>.md (+ .json).

Ranks posts by how far each beat the
account's own median, and by sends (shares) per reach - not by raw views,
which mostly measure how many people already follow the account.

Read-only: it never posts, comments or replies.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import statistics
from collections import Counter, defaultdict

from ..instagram.client import IGError
from ..content.captions import HASHTAG_RE, URL_RE



def _pct(num, den):
    return (num / den * 100) if num is not None and den else None


def _fmt(v, suffix="", digits=1):
    if v is None:
        return "-"
    if isinstance(v, float):
        return f"{v:.{digits}f}{suffix}"
    return f"{v:,}{suffix}" if isinstance(v, int) else f"{v}{suffix}"


def _when(ts):
    try:
        return dt.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S%z").astimezone()
    except (TypeError, ValueError):
        return None


def _profile_checks(me, cfg):
    """A partial profile pass: only what the API can see. Highlights, pinned
    posts and grid covers are not exposed, so they are listed as manual checks.
    Search and audience words come from config.json -> profile."""
    prof = cfg.get("profile") or {}
    search = [w.lower() for w in prof.get("search_words") or []]
    audience = [w.lower() for w in prof.get("audience_words") or []]
    name = me.get("name") or ""
    bio = me.get("biography") or ""
    site = me.get("website") or ""
    checks = []

    def add(ok, item, detail):
        checks.append(("OK " if ok else "FIX", item, detail))

    add(any(w in name.lower() for w in search) or "|" in name, "name field",
        f'"{name}" - Instagram search matches this field. Use "Brand | What it does" style'
        + ("" if search else " (set profile.search_words in config.json to check it properly)") + ".")
    if me.get("_partial_profile"):
        checks.append(("?  ", "bio and link", "this token can't read them - check by hand "
                       "against 1-resources/product.md"))
        return checks
    add(len(bio) >= 60, "bio length", f"{len(bio)}/150 chars: {bio!r}")
    if audience:
        add(any(w in bio.lower() for w in audience), "bio says who it's for",
            f"first line should name the audience: {', '.join(audience[:3])}")
    add(bool(re.search(r"(?i)free|trial|try|start|join|get", bio)), "bio has one offer",
        "e.g. 'free 7-day trial' so the link has a reason to be tapped")
    add(bool(site), "link set", site or "no website on the profile")
    return checks


def analyze(client, cfg, count=30, days=30, log=print):
    me = client.whoami()
    media = client.recent_media(limit=min(max(count, 1), 50))
    acct = client.account_insights(days=days)

    posts = []
    for item in media:
        product = item.get("media_product_type") or item.get("media_type")
        ins = {}
        try:
            ins = client.media_insights(item["id"], product_type=product)
        except IGError as exc:
            log(f"  insights unavailable for {item['id']}: {exc}")
        caption = item.get("caption") or ""
        when = _when(item.get("timestamp"))
        reach = ins.get("reach")
        views = ins.get("views")
        posts.append({
            "id": item["id"],
            "permalink": item.get("permalink"),
            "format": "REEL" if product == "REELS" else (item.get("media_type") or "?"),
            "when": when.isoformat() if when else None,
            "weekday": when.strftime("%a") if when else None,
            "hour": when.hour if when else None,
            "first_line": caption.split("\n", 1)[0][:80],
            "hashtags": len(HASHTAG_RE.findall(caption)),
            "has_url": bool(URL_RE.search(caption)),
            "first_line_len": len(caption.split("\n", 1)[0]),
            "views": views,
            "reach": reach,
            "likes": ins.get("likes", item.get("like_count")),
            "comments": ins.get("comments", item.get("comments_count")),
            "saves": ins.get("saved"),
            "shares": ins.get("shares"),
            "follows": ins.get("follows"),
            "avg_watch_s": (ins["ig_reels_avg_watch_time"] / 1000)
            if ins.get("ig_reels_avg_watch_time") else None,
            "sends_per_1k_reach": (ins["shares"] / reach * 1000)
            if reach and ins.get("shares") is not None else None,
            "saves_per_1k_reach": (ins["saved"] / reach * 1000)
            if reach and ins.get("saved") is not None else None,
            "engagement_pct": _pct(ins.get("total_interactions"), reach),
        })

    measured = [p["views"] for p in posts if p["views"]]
    median_views = statistics.median(measured) if measured else None
    for p in posts:
        p["outlier_x"] = (p["views"] / median_views) if p["views"] and median_views else None

    # ---- cadence
    times = sorted(dt.datetime.fromisoformat(p["when"]) for p in posts if p["when"])
    now = dt.datetime.now().astimezone()
    gaps = [(b - a).total_seconds() / 86400 for a, b in zip(times, times[1:])]
    cadence = {
        "posts_last_7d": sum(1 for t in times if (now - t).days < 7),
        "posts_last_30d": sum(1 for t in times if (now - t).days < 30),
        "days_since_last": round((now - times[-1]).total_seconds() / 86400, 1) if times else None,
        "median_gap_days": round(statistics.median(gaps), 1) if gaps else None,
    }

    by_format = defaultdict(list)
    for p in posts:
        by_format[p["format"]].append(p)
    formats = {
        f: {"posts": len(ps),
            "median_views": statistics.median([p["views"] for p in ps if p["views"]])
            if any(p["views"] for p in ps) else None}
        for f, ps in by_format.items()
    }

    findings = _findings(me, posts, cadence, formats, median_views)
    result = {
        "generated": now.isoformat(timespec="seconds"),
        "profile": me, "account_last_days": days, "account": acct,
        "median_views": median_views, "cadence": cadence, "formats": formats,
        "profile_checks": _profile_checks(me, cfg), "findings": findings, "posts": posts,
    }
    return result


def _findings(me, posts, cadence, formats, median_views):
    out = []
    n = len(posts)
    if n == 0:
        return ["No posts yet. Start the queue: `igautopilot post`."]
    if n < 10:
        out.append(f"Only {n} post(s). Any pattern below is a guess, not evidence; "
                   f"treat this as a baseline and re-run after 15-20 posts.")
    over = sum(1 for p in posts if p["hashtags"] > 5)
    if over:
        out.append(f"{over}/{n} captions use more than 5 hashtags. Instagram caps posts at 5 "
                   f"(Dec 2025); trim to 3-5 specific tags.")
    urls = sum(1 for p in posts if p["has_url"])
    if urls:
        out.append(f"{urls}/{n} captions contain a URL. Captions are not clickable; say 'link in bio'.")
    long_first = sum(1 for p in posts if p["first_line_len"] > 125)
    if long_first:
        out.append(f"{long_first}/{n} captions have a first line over 125 chars, cut off by '... more'.")
    if cadence["posts_last_7d"] < 4:
        out.append(f"{cadence['posts_last_7d']} post(s) in the last 7 days. Target 5-7 a week, "
                   f"at least 3 of them Reels.")
    if cadence["days_since_last"] and cadence["days_since_last"] > 3:
        out.append(f"Last post was {cadence['days_since_last']} days ago. Consistency beats volume.")
    reels = formats.get("REEL", {}).get("posts", 0)
    if reels < n * 0.6:
        out.append(f"Only {reels}/{n} posts are Reels. Reels are the format that reaches non-followers.")
    ranked = [p for p in posts if p["outlier_x"]]
    if len(ranked) >= 3:
        top = max(ranked, key=lambda p: p["outlier_x"])
        out.append(f"Best post: {top['outlier_x']:.1f}x your median views - \"{top['first_line']}\". "
                   f"Make the next one in the same shape.")
    sends = [p for p in posts if p["sends_per_1k_reach"] is not None]
    if sends:
        best = max(sends, key=lambda p: p["sends_per_1k_reach"])
        if best["sends_per_1k_reach"] > 0:
            out.append(f"Most-shared per reach: \"{best['first_line']}\" "
                       f"({best['sends_per_1k_reach']:.1f} sends per 1k reached). Shares are the "
                       f"strongest signal you can earn.")
    followers = me.get("followers_count") or 0
    if followers < 100:
        out.append("Under 100 followers: Meta hides follower growth and some demographics until 100. "
                   "Use a daily engagement round (comment on 10 accounts in your niche) "
                   "to get there.")
    return out


def to_markdown(r):
    me = r["profile"]
    L = []
    L.append(f"# Instagram analysis - @{me.get('username')}  ({r['generated'][:10]})\n")
    L.append(f"**{me.get('name') or '(no name field)'}** · {me.get('followers_count', 0):,} followers · "
             f"{me.get('follows_count', 0):,} following · {me.get('media_count', 0):,} posts\n")
    if not me.get("_partial_profile"):
        L.append(f"> {me.get('biography') or '(empty bio)'}\n")
        L.append(f"Link: {me.get('website') or '(none)'}\n")

    L.append("## What to do about it\n")
    for f in r["findings"]:
        L.append(f"- {f}")
    L.append("")

    L.append("## Profile check\n")
    L.append("| | item | detail |\n|---|---|---|")
    for status, item, detail in r["profile_checks"]:
        L.append(f"| {status} | {item} | {detail} |")
    L.append("\nNot visible to the API, check by hand: pinned 3 posts, highlight names, "
             "first 9 grid covers. \n")

    a = r["account"]
    L.append(f"## Account, last {r['account_last_days']} days\n")
    if a:
        for k, v in a.items():
            L.append(f"- {k.replace('_', ' ')}: {_fmt(v)}")
    else:
        L.append("- unavailable (needs instagram_manage_insights)")
    c = r["cadence"]
    L.append(f"\n## Cadence\n\n- posts last 7 days: {c['posts_last_7d']}\n"
             f"- posts last 30 days: {c['posts_last_30d']}\n"
             f"- median gap between posts: {_fmt(c['median_gap_days'], ' days')}\n"
             f"- days since last post: {_fmt(c['days_since_last'])}\n")

    L.append("## By format\n")
    for f, d in r["formats"].items():
        L.append(f"- {f}: {d['posts']} post(s), median views {_fmt(d['median_views'])}")

    L.append(f"\n## Posts, ranked by outlier multiple (median views {_fmt(r['median_views'])})\n")
    L.append("| x median | date | fmt | views | reach | saves | sends | sends/1k | watch s | #tags | first line |")
    L.append("|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---|")
    ordered = sorted(r["posts"], key=lambda p: (p["outlier_x"] or 0), reverse=True)
    for p in ordered:
        L.append(f"| {_fmt(p['outlier_x'], 'x')} | {(p['when'] or '')[:10]} | {p['format']} | "
                 f"{_fmt(p['views'])} | {_fmt(p['reach'])} | {_fmt(p['saves'])} | {_fmt(p['shares'])} | "
                 f"{_fmt(p['sends_per_1k_reach'])} | {_fmt(p['avg_watch_s'])} | {p['hashtags']} | "
                 f"[{p['first_line'].replace('|', '/') or '(no caption)'}]({p['permalink']}) |")

    days = Counter(p["weekday"] for p in r["posts"] if p["weekday"])
    if days:
        L.append("\n## Day of week (check this last - it is rarely the cause)\n")
        L.append(", ".join(f"{d}: {n}" for d, n in days.most_common()))
    L.append("\n---\nGenerated by igautopilot `analyze`.")
    return "\n".join(L) + "\n"


def write_report(result, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = result["generated"][:10]
    md = out_dir / f"analysis-{stamp}.md"
    md.write_text(to_markdown(result), encoding="utf-8")
    (out_dir / f"analysis-{stamp}.json").write_text(
        json.dumps(result, indent=2, default=str), encoding="utf-8")
    return md
