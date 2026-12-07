# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
"""
Live dashboard: `igautopilot dashboard` -> http://127.0.0.1:8765

Only listens on this computer. Buttons (approve, prepare, research, sync...)
need the token printed into the page at start, so other websites can't click
them for you. Long jobs run in the background; the page polls their status.
"""
from __future__ import annotations

import json
import mimetypes
import secrets
import threading
import traceback
import webbrowser
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

from ..config import load_config, paths_of
from ..content import calendar as cal
from ..create import ideas
from .data import collect, render_page

JOBS = {}          # name -> {"state": running|done|failed, "log": [...]}


def _job(name, fn):
    if JOBS.get(name, {}).get("state") == "running":
        return False
    JOBS[name] = {"state": "running", "log": []}

    def log(msg=""):
        JOBS[name]["log"].append(str(msg))

    def run():
        try:
            fn(log)
            JOBS[name]["state"] = "done"
        except Exception as exc:
            log(f"ERROR: {exc}")
            log(traceback.format_exc()[-800:])
            JOBS[name]["state"] = "failed"
    threading.Thread(target=run, daemon=True).start()
    return True


def _client(cfg):
    from ..instagram.client import InstagramClient
    return InstagramClient(cfg["access_token"], cfg["ig_user_id"], cfg["api_version"])


def do_action(body):
    from ..create.prepare import prepare
    from ..insights.sync import sync
    from ..research import viral

    cfg = load_config()
    a = body.get("action")
    if a in ("approve", "draft", "skip", "done"):
        status = {"approve": "approved", "draft": "draft", "skip": "skipped", "done": "done"}[a]
        return {"ok": True, "changed": cal.set_status(cfg, body["day"], body.get("id", "all"), status)}
    if a in ("idea-approve", "idea-reject"):
        folder = paths_of(cfg).ideas.resolve()
        path = Path(body.get("path", "")).resolve()
        if folder not in path.parents or not path.exists():
            return {"ok": False, "error": "not an idea card"}
        ideas.set_status(path, "approved" if a == "idea-approve" else "rejected")
        return {"ok": True}
    jobs = {
        "prepare": lambda log: prepare(cfg, log=log),
        "research": lambda log: viral.run(_client(cfg), cfg, log=log),
        "ideas": lambda log: ideas.generate(cfg, count=5, log=log),
        "sync": lambda log: sync(_client(cfg), cfg, log=log),
    }
    if a in jobs:
        return {"ok": True, "started": _job(a, jobs[a])}
    return {"ok": False, "error": f"unknown action {a}"}


def make_handler(token):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, code, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else (
                json.dumps(body) if ctype == "application/json" else body).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            url = urlparse(self.path)
            if url.path == "/":
                return self._send(200, render_page(None, token, live=True), "text/html; charset=utf-8")
            if url.path == "/api/data":
                return self._send(200, collect(load_config()))
            if url.path == "/api/jobs":
                return self._send(200, JOBS)
            if url.path == "/file":   # previews of images / videos inside the workspace only
                ws = paths_of(load_config()).workspace.resolve()
                rel = unquote(parse_qs(url.query).get("p", [""])[0])
                f = (ws / rel).resolve()
                if ws not in f.parents or not f.is_file() or f.name.startswith(".") or f.suffix in (".env", ".json"):
                    return self._send(404, {"error": "not found"})
                return self._send(200, f.read_bytes(), mimetypes.guess_type(f.name)[0] or "application/octet-stream")
            self._send(404, {"error": "not found"})

        def do_POST(self):
            if self.headers.get("X-Token") != token:
                return self._send(403, {"ok": False, "error": "bad token - reload the page"})
            if urlparse(self.path).path != "/api/action":
                return self._send(404, {"error": "not found"})
            n = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
                self._send(200, do_action(body))
            except Exception as exc:
                self._send(400, {"ok": False, "error": str(exc)})
    return Handler


def serve(port=8765, open_browser=True, log=print):
    token = secrets.token_urlsafe(16)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(token))
    url = f"http://127.0.0.1:{port}"
    log(f"Dashboard: {url}   (Ctrl+C to stop)")
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        log("stopped")
    finally:
        httpd.server_close()
