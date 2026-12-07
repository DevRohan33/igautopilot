# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
"""
Refresh the numbers behind the dashboard (read-only). Writes 6-reports/data/:

  account-history.csv   one row per day: followers, posts, reach/views of the last 7 days
  posts.json            your recent posts with views, reach, likes, saves, shares
"""
from __future__ import annotations

import csv
import datetime as dt
import json

from ..config import paths_of
from ..instagram.client import IGError

HISTORY_FIELDS = ["date", "followers", "following", "posts", "reach_7d", "views_7d",
                  "profile_views_7d", "accounts_engaged_7d"]


def sync(client, cfg, log=print, count=25):
    p = paths_of(cfg)
    p.data.mkdir(parents=True, exist_ok=True)
    me = client.whoami()
    try:
        acct = client.account_insights(days=7) or {}
    except IGError:
        acct = {}
    row = {"date": dt.date.today().isoformat(), "followers": me.get("followers_count"),
           "following": me.get("follows_count"), "posts": me.get("media_count"),
           "reach_7d": acct.get("reach"), "views_7d": acct.get("views"),
           "profile_views_7d": acct.get("profile_views"),
           "accounts_engaged_7d": acct.get("accounts_engaged")}
    hist = p.data / "account-history.csv"
    rows = []
    if hist.exists():
        with open(hist, newline="", encoding="utf-8") as fh:
            rows = [r for r in csv.DictReader(fh) if r.get("date") != row["date"]]
    rows.append(row)
    with open(hist, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=HISTORY_FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    posts = []
    for m in client.recent_media(limit=count):
        try:
            ins = client.media_insights(m["id"], product_type=m.get("media_product_type"))
        except IGError:
            ins = {}
        posts.append({"id": m["id"], "date": (m.get("timestamp") or "")[:16].replace("T", " "),
                      "permalink": m.get("permalink"),
                      "format": "reel" if m.get("media_product_type") == "REELS" else (m.get("media_type") or "").lower(),
                      "first_line": (m.get("caption") or "").split("\n", 1)[0][:100],
                      "views": ins.get("views"), "reach": ins.get("reach"),
                      "likes": ins.get("likes", m.get("like_count")),
                      "comments": ins.get("comments", m.get("comments_count")),
                      "saves": ins.get("saved"), "shares": ins.get("shares")})
    (p.data / "posts.json").write_text(json.dumps(
        {"synced_at": dt.datetime.now().isoformat(timespec="seconds"),
         "profile": {k: me.get(k) for k in ("username", "name", "followers_count", "media_count")},
         "posts": posts}, indent=2), encoding="utf-8")
    log(f"synced: {row['followers']} followers, {len(posts)} posts")
    return row
