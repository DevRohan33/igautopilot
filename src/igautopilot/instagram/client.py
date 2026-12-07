# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
"""
Thin wrapper around Meta's Instagram Content Publishing / Insights / Comments APIs.

Docs:
  https://developers.facebook.com/docs/instagram-platform/content-publishing/
  https://developers.facebook.com/docs/instagram-platform/content-publishing/resumable-uploads/
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

GRAPH = "https://graph.facebook.com"          # tokens from Facebook Login (EAA...)
GRAPH_IG = "https://graph.instagram.com"      # tokens from Instagram Login (IGAA...)
RUPLOAD = "https://rupload.facebook.com/ig-api-upload"
DEFAULT_VERSION = "v23.0"

PROFILE_FIELDS = ("username,name,biography,website,media_count,followers_count,"
                  "follows_count,profile_picture_url")
BASIC_PROFILE_FIELDS = "username,name,media_count,followers_count,follows_count,profile_picture_url"


def instagram_login(token):
    """Instagram-Login tokens start with IG; they only work on graph.instagram.com."""
    return (token or "").startswith("IG")


def refresh_instagram_token(token):
    """Swap an Instagram-Login token (at least 24h old, not yet expired) for a
    fresh 60-day one. Returns (new_token, expires_in_seconds)."""
    url = (f"{GRAPH_IG}/refresh_access_token?" +
           urllib.parse.urlencode({"grant_type": "ig_refresh_token", "access_token": token}))
    res = _request("GET", url, timeout=60)
    if not res.get("access_token"):
        raise IGError(f"refresh returned no token: {res}", res)
    return res["access_token"], res.get("expires_in")


class IGError(RuntimeError):
    def __init__(self, message, payload=None, status=None):
        super().__init__(message)
        self.payload = payload or {}
        self.status = status

    @property
    def code(self):
        return (self.payload.get("error") or {}).get("code")

    @property
    def subcode(self):
        return (self.payload.get("error") or {}).get("error_subcode")


def _request(method, url, *, headers=None, data=None, timeout=300):
    req = urllib.request.Request(url, method=method, data=data)
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        try:
            payload = json.loads(raw)
        except ValueError:
            payload = {"error": {"message": raw[:500]}}
        msg = (payload.get("error") or {}).get("message") or raw[:500]
        raise IGError(f"{exc.code} {msg}", payload, exc.code) from None
    except urllib.error.URLError as exc:
        raise IGError(f"network error: {exc.reason}") from None


class InstagramClient:
    def __init__(self, access_token, ig_user_id, api_version=DEFAULT_VERSION):
        if not access_token:
            raise IGError("access_token is empty - run `igautopilot doctor`")
        self.token = access_token
        self.version = api_version
        self.ig_login = instagram_login(access_token)
        self.base = GRAPH_IG if self.ig_login else GRAPH
        if not ig_user_id:
            if not self.ig_login:
                raise IGError("ig_user_id is empty - run `igautopilot doctor`")
            # An Instagram-Login token knows its own account: user_id is the
            # professional-account id the publishing endpoints want.
            me = self.get("me", fields="user_id,username")
            ig_user_id = me.get("user_id") or me.get("id")
        self.ig_user_id = str(ig_user_id)

    # ---------- low level ----------

    def _url(self, path, params=None):
        params = dict(params or {})
        params["access_token"] = self.token
        return f"{self.base}/{self.version}/{path.lstrip('/')}?{urllib.parse.urlencode(params)}"

    def get(self, path, **params):
        return _request("GET", self._url(path, params), timeout=60)

    def post(self, path, **params):
        body = dict(params)
        body["access_token"] = self.token
        data = urllib.parse.urlencode(body).encode()
        url = f"{self.base}/{self.version}/{path.lstrip('/')}"
        return _request(
            "POST", url, data=data,
            headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=120,
        )

    # ---------- account ----------

    def whoami(self):
        # `account_type` does not exist on the IG User node of graph.facebook.com
        # - asking for it fails with error 100, so it is never requested.
        # If a field is refused (bio/website on some token types), retry with the
        # basic set and mark the profile partial so checks don't report it empty.
        node = "me" if self.ig_login else self.ig_user_id
        try:
            me = self.get(node, fields="id," + PROFILE_FIELDS)
        except IGError as exc:
            if exc.code != 100:
                raise
            me = self.get(node, fields="id," + BASIC_PROFILE_FIELDS)
            me["_partial_profile"] = True
        me["id"] = self.ig_user_id
        return me

    def publishing_limit(self):
        """Remaining posts in the rolling 24h window."""
        data = self.get(f"{self.ig_user_id}/content_publishing_limit",
                        fields="config,quota_usage")
        row = (data.get("data") or [{}])[0]
        quota = (row.get("config") or {}).get("quota_total", 50)
        used = row.get("quota_usage", 0)
        return {"used": used, "total": quota, "remaining": max(0, quota - used)}

    # ---------- publishing ----------

    def create_resumable_container(self, media_type="REELS", **extra):
        """Step 1: create a container for a local-file upload."""
        params = {"media_type": media_type, "upload_type": "resumable"}
        params.update({k: v for k, v in extra.items() if v not in (None, "")})
        res = self.post(f"{self.ig_user_id}/media", **params)
        if "id" not in res:
            raise IGError(f"container creation returned no id: {res}", res)
        return res["id"]

    def upload_local_file(self, container_id, file_path, offset=0):
        """Step 2: push the bytes to rupload.facebook.com."""
        file_path = os.path.abspath(file_path)
        size = os.path.getsize(file_path)
        with open(file_path, "rb") as fh:
            fh.seek(offset)
            payload = fh.read()
        url = f"{RUPLOAD}/{self.version}/{container_id}"
        return _request(
            "POST", url, data=payload,
            headers={
                "Authorization": f"OAuth {self.token}",
                "offset": str(offset),
                "file_size": str(size),
                "Content-Type": "application/octet-stream",
            },
            timeout=1800,
        )

    def container_status(self, container_id):
        return self.get(container_id, fields="status_code,status")

    def wait_until_finished(self, container_id, timeout=900, interval=10, log=print):
        """Poll until Meta finishes transcoding. Returns on FINISHED, raises otherwise."""
        deadline = time.time() + timeout
        last = None
        while time.time() < deadline:
            info = self.container_status(container_id)
            code = info.get("status_code")
            if code != last:
                log(f"  container {container_id}: {code}")
                last = code
            if code == "FINISHED":
                return info
            if code == "ERROR":
                raise IGError(f"Meta rejected the video: {info.get('status')}", info)
            if code == "EXPIRED":
                raise IGError("upload container expired before publishing", info)
            time.sleep(interval)
        raise IGError(f"container {container_id} still {last} after {timeout}s")

    def publish(self, container_id):
        res = self.post(f"{self.ig_user_id}/media_publish", creation_id=container_id)
        if "id" not in res:
            raise IGError(f"publish returned no media id: {res}", res)
        return res["id"]

    def _post_video(self, media_type, file_path, log=print, **extra):
        """Create container -> upload bytes -> wait -> publish. Returns the media id."""
        log(f"  creating {media_type.lower()} container for {os.path.basename(file_path)}")
        container = self.create_resumable_container(media_type, **extra)
        log(f"  uploading {os.path.getsize(file_path) / 1e6:.1f} MB")
        self.upload_local_file(container, file_path)
        self.wait_until_finished(container, log=log)
        media_id = self.publish(container)
        log(f"  published as media {media_id}")
        return media_id

    def post_reel(self, file_path, caption=None, cover_url=None,
                  share_to_feed=True, collaborators=None, log=print):
        """Full three-step flow for one local video file. Returns the media id."""
        extra = {
            "caption": caption,
            "cover_url": cover_url,
            "share_to_feed": "true" if share_to_feed else "false",
        }
        if collaborators:
            extra["collaborators"] = json.dumps(list(collaborators))
        return self._post_video("REELS", file_path, log=log, **extra)

    def post_story(self, file_path, log=print):
        """One video story (images are turned into a short video first, see stories.py).
        The API cannot add stickers (poll, link, quiz...) - those stories stay manual."""
        return self._post_video("STORIES", file_path, log=log)

    # ---------- research (other accounts) ----------
    # Both endpoints exist only on graph.facebook.com, so they need a Facebook-login
    # token (EAA..., route B in docs/01-instagram-api-setup.md). With an Instagram-login
    # token (IGAA...) research falls back to 2-research/inbox.csv and your own posts.

    RESEARCH_FIELDS = ("id,caption,media_type,media_product_type,permalink,timestamp,"
                       "like_count,comments_count")

    def can_research(self):
        return not self.ig_login

    def business_discovery(self, username, limit=25):
        """Public profile + recent posts of another Business/Creator account."""
        fields = (f"business_discovery.username({username})"
                  f"{{username,name,followers_count,media_count,"
                  f"media.limit({int(limit)}){{{self.RESEARCH_FIELDS}}}}}")
        data = self.get(self.ig_user_id, fields=fields).get("business_discovery") or {}
        data["media"] = (data.get("media") or {}).get("data", [])
        return data

    def hashtag_id(self, tag):
        found = self.get("ig_hashtag_search", user_id=self.ig_user_id, q=tag.lstrip("#")).get("data", [])
        return found[0]["id"] if found else None

    def hashtag_top_media(self, hashtag_id, limit=25):
        """Top posts for a hashtag. Instagram allows 30 different hashtags per 7 days."""
        return self.get(f"{hashtag_id}/top_media", user_id=self.ig_user_id,
                        fields=self.RESEARCH_FIELDS, limit=limit).get("data", [])

    # ---------- reading back ----------

    def recent_media(self, limit=25):
        fields = ("id,caption,media_type,media_product_type,permalink,"
                  "timestamp,like_count,comments_count")
        return self.get(f"{self.ig_user_id}/media", fields=fields, limit=limit).get("data", [])

    REEL_METRICS = ["views", "reach", "likes", "comments", "saved", "shares",
                    "total_interactions", "ig_reels_avg_watch_time"]
    FEED_METRICS = ["views", "reach", "likes", "comments", "saved", "shares",
                    "total_interactions", "follows", "profile_visits"]

    def media_insights(self, media_id, metrics=None, product_type=None):
        if metrics is None:
            metrics = self.REEL_METRICS if product_type == "REELS" else self.FEED_METRICS
        # Each fallback is one call; Meta allows ~200 calls/hour per account, so
        # never fan out to one call per metric.
        attempts = [metrics, ["reach", "likes", "comments", "saved", "shares"], ["reach"]]
        data = []
        for attempt in attempts:
            try:
                data = self.get(f"{media_id}/insights", metric=",".join(attempt)).get("data", [])
                break
            except IGError:
                continue
        out = {}
        for row in data:
            if "total_value" in row:
                out[row.get("name")] = (row.get("total_value") or {}).get("value")
            else:
                values = row.get("values") or [{}]
                out[row.get("name")] = values[0].get("value")
        return out

    def account_insights(self, days=7):
        """Account totals for the last `days` (Meta caps the window at 30).

        Since v22 most account metrics only answer with metric_type=total_value,
        and asking for one unsupported metric fails the whole call, so each
        metric is requested on its own and a failure just leaves it out.
        """
        days = max(1, min(days, 30))
        until = int(time.time())
        since = until - days * 86400
        out = {}
        for metric in ["reach", "views", "accounts_engaged", "total_interactions",
                       "profile_views", "website_clicks"]:
            try:
                rows = self.get(f"{self.ig_user_id}/insights", metric=metric, period="day",
                                metric_type="total_value", since=since, until=until).get("data", [])
                if rows:
                    out[metric] = (rows[0].get("total_value") or {}).get("value")
            except IGError:
                pass
        try:  # net new followers per day; Meta omits it below 100 followers
            rows = self.get(f"{self.ig_user_id}/insights", metric="follower_count",
                            period="day", since=since, until=until).get("data", [])
            if rows:
                out["new_followers"] = sum((v.get("value") or 0) for v in rows[0].get("values") or [])
        except IGError:
            pass
        return out

    # ---------- comments ----------

    def comments(self, media_id, limit=50):
        fields = "id,text,username,timestamp,like_count,replies{id,text,username,timestamp}"
        return self.get(f"{media_id}/comments", fields=fields, limit=limit).get("data", [])

    def reply_to_comment(self, comment_id, message):
        return self.post(f"{comment_id}/replies", message=message)

    def hide_comment(self, comment_id, hide=True):
        return self.post(comment_id, hide="true" if hide else "false")

    # ---------- DMs (read only by default) ----------

    def conversations(self, limit=25):
        """Requires the Instagram Messaging API + app review. Read-only here."""
        return self.get(f"{self.ig_user_id}/conversations",
                        platform="instagram", limit=limit).get("data", [])

    def messages(self, conversation_id, limit=20):
        data = self.get(conversation_id, fields=f"messages.limit({limit}){{id,from,message,created_time}}")
        return ((data.get("messages") or {}).get("data")) or []
