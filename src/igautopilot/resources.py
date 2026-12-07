# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
"""
What the app knows about your product, from workspace/1-resources/.

Two kinds of users:
  - no code access: fill product.md, audience.md, voice.md, offers.md, faq.md by hand.
  - code / docs access: ALSO list folders and links in access.md, then run
    `igautopilot resources --scan`. It copies the readable parts (README, docs,
    store listing, website text) into 1-resources/_from-access.md, which you
    can read and correct. Secrets (.env, keys, credentials) are never read.

Everything here is fed to Claude when it writes ideas, captions and replies.
"""
from __future__ import annotations

import html
import re
import urllib.request
from pathlib import Path

from .config import paths_of

MAX_TOTAL = 60_000            # characters sent to Claude
MAX_FILE = 12_000             # characters read from one source file
SCAN_NAMES = ("readme", "changelog", "features", "pricing", "about", "faq", "privacy")
SCAN_EXTS = {".md", ".txt", ".rst"}
META_FILES = ("package.json", "pubspec.yaml", "app.json", "pyproject.toml", "Cargo.toml")
NEVER = re.compile(r"(?i)(^\.env|secret|credential|password|token|\.pem$|\.key$|id_rsa|keystore)")
SKIP_DIRS = {"node_modules", ".git", "build", "dist", ".venv", "venv", "Pods", ".next", "vendor"}
PLACEHOLDER = re.compile(r"\[[^\]\n]{3,}\]")


def resource_files(cfg):
    folder = paths_of(cfg).resources
    if not folder.exists():
        return []
    return [f for f in sorted(folder.glob("*.md"))
            if f.name.lower() not in ("readme.md", "_readme.md", "access.md")]


def _template_lines(name):
    from .paths import TEMPLATE_DIR
    t = TEMPLATE_DIR / "1-resources" / name
    return {ln.strip() for ln in t.read_text(encoding="utf-8").splitlines()} if t.exists() else set()


def _own_words(f):
    """Words YOU wrote: lines unchanged from the template and [placeholders] don't count."""
    tpl = _template_lines(f.name)
    own = [PLACEHOLDER.sub("", ln) for ln in f.read_text(encoding="utf-8").splitlines()
           if ln.strip() and ln.strip() not in tpl and not ln.lstrip().startswith("#")]
    return len(" ".join(own).split())


def resource_text(cfg):
    """All filled-in resource notes as one block (placeholders removed, size-capped)."""
    parts = []
    for f in resource_files(cfg):
        if _own_words(f) >= 5:
            body = PLACEHOLDER.sub("", f.read_text(encoding="utf-8")).strip()
            parts.append(f"=== {f.name} ===\n{body}")
    return "\n\n".join(parts)[:MAX_TOTAL]


def status(cfg):
    """[(file, state, detail)] - which notes are filled in. For `resources` and the dashboard."""
    rows = []
    for f in resource_files(cfg):
        holes = len(PLACEHOLDER.findall(f.read_text(encoding="utf-8")))
        words = _own_words(f)
        state = "empty" if words < 5 else ("partial" if holes else "done")
        rows.append((f.name, state, f"{words} words written, {holes} [placeholder]s left"))
    media = paths_of(cfg).media
    n = sum(1 for m in media.glob("*") if m.is_file() and not m.name.startswith((".", "_"))) if media.exists() else 0
    rows.append(("media/", "done" if n else "empty", f"{n} image(s)"))
    sources = access_sources(cfg)
    rows.append(("access.md", "done" if sources else "optional",
                 f"{len(sources)} source(s) listed" if sources else "no code/doc access listed (that's fine)"))
    return rows


def access_sources(cfg):
    """Bullet lines in access.md that are a path or a URL."""
    f = paths_of(cfg).access
    if not f.exists():
        return []
    out = []
    for line in f.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*[-*]\s+(\S+)", line)
        if not m:
            continue
        item = m.group(1).strip("`<>")
        if item.startswith(("http://", "https://")) or item.startswith(("/", "~", "./", "../")):
            out.append(item)
    return out


def _read_folder(root, log):
    root = Path(root).expanduser()
    if not root.exists():
        log(f"  ! not found: {root}")
        return []
    if root.is_file():
        return [] if NEVER.search(root.name) else [(root, root.read_text(encoding="utf-8", errors="ignore")[:MAX_FILE])]
    picked = []
    for name in META_FILES:
        if (root / name).exists():
            picked.append(root / name)
    for f in sorted(root.rglob("*")):
        if any(part in SKIP_DIRS or part.startswith(".") for part in f.relative_to(root).parts[:-1]):
            continue
        if not f.is_file() or NEVER.search(f.name) or f.suffix.lower() not in SCAN_EXTS:
            continue
        rel = f.relative_to(root)
        in_docs = rel.parts[0].lower() in ("docs", "doc", "documentation", "marketing", "store", "fastlane")
        if len(rel.parts) == 1 and f.stem.lower().startswith(SCAN_NAMES) or in_docs:
            picked.append(f)
        if len(picked) >= 25:
            break
    return [(f, f.read_text(encoding="utf-8", errors="ignore")[:MAX_FILE]) for f in picked]


def _read_url(url, log):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "igautopilot/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read(400_000).decode("utf-8", errors="ignore")
    except Exception as exc:
        log(f"  ! could not read {url}: {exc}")
        return ""
    raw = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", raw)
    text = html.unescape(re.sub(r"<[^>]+>", " ", raw))
    return re.sub(r"\s+", " ", text).strip()[:MAX_FILE]


def scan_access(cfg, log=print):
    """Copy readable parts of every access.md source into 1-resources/_from-access.md."""
    sources = access_sources(cfg)
    if not sources:
        log("access.md lists no folders or links - nothing to scan.")
        return None
    out = ["# Read from access.md sources",
           "",
           "Generated by `igautopilot resources --scan`. Check it: anything wrong here ends up",
           "in captions. Delete lines that are private or outdated; re-run the scan to refresh.",
           ""]
    for src in sources:
        log(f"reading {src}")
        if src.startswith("http"):
            text = _read_url(src, log)
            if text:
                out += [f"## {src}", "", text, ""]
        else:
            for f, text in _read_folder(src, log):
                out += [f"## {f}", "", text.strip(), ""]
    dest = paths_of(cfg).resources / "_from-access.md"
    dest.write_text("\n".join(out) + "\n", encoding="utf-8")
    log(f"wrote {dest}")
    return dest
