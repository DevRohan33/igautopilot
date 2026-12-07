# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
"""
Turn an idea card into an HTML design in 3-studio/designs/<idea id>/index.html.

Designs are plain HTML using designs/_shared/base.css, so you can open them in
a browser, edit the text, and re-render (`igautopilot render <design>`).
"""
from __future__ import annotations

import html
import json
import re

from ..config import paths_of

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>{title}</title>
<link rel="stylesheet" href="../_shared/base.css">{style}</head><body>
<!-- Generated from idea {idea_id}. Edit freely, then: igautopilot render {name} -->
{body}
</body></html>
"""


def _e(text):
    """Escape, and turn *word* into the accent colour."""
    return re.sub(r"\*(.+?)\*", r"<em>\1</em>", html.escape(text or ""))


def _accent_last_words(text, n=2):
    words = (text or "").split()
    if len(words) <= n or "*" in text:
        return text
    return " ".join(words[:-n]) + " *" + " ".join(words[-n:]) + "*"


def carousel_html(idea, handle):
    slides = [f'<section class="slide glow" data-name="slide-01">\n  <div class="kicker">{_e(idea.get("pattern") or "")}</div>\n'
              f'  <h1>{_e(_accent_last_words(idea.get("hook") or idea["title"]))}</h1>\n'
              f'  <p class="lede">Swipe →</p>\n</section>']
    for i, point in enumerate(idea.get("points") or [], 2):
        head, _, rest = point.partition(":")
        body = f'\n  <p class="body">{_e(rest.strip())}</p>' if rest.strip() else ""
        slides.append(f'<section class="slide" data-name="slide-{i:02d}">\n  <div class="kicker">{i - 1:02d}</div>\n'
                      f'  <h2>{_e(_accent_last_words(head.strip()))}</h2>{body}\n</section>')
    n = len(slides) + 1
    slides.append(f'<section class="slide glow" data-name="slide-{n:02d}" style="align-items:center;text-align:center">\n'
                  f'  <h2>{_e(_accent_last_words(idea.get("cta") or "Follow for more"))}</h2>\n'
                  f'  <div class="pill" style="align-self:center">{_e(handle)}</div>\n</section>')
    body = "\n\n".join(slides) + f'\n\n<script src="../_shared/chrome.js" data-handle="{html.escape(handle)}"></script>'
    return body, ""


REEL_STYLE = """
<style>
html,body{width:1080px;height:1920px;overflow:hidden;padding:0;display:block;background:var(--night)}
#stage{position:absolute;inset:0;background:radial-gradient(1000px 900px at 85% 5%,rgba(20,184,166,.30),transparent 60%),linear-gradient(165deg,#0b2b26,var(--night) 70%)}
.beat{position:absolute;left:110px;right:110px;top:0;bottom:0;display:flex;flex-direction:column;justify-content:center;opacity:0}
.beat.hook h1{font-size:120px}
.beat .kicker{margin-bottom:34px}
.beat h2{font-size:92px}
.handle{position:absolute;bottom:150px;left:0;right:0;text-align:center;font-weight:700;font-size:40px;color:var(--muted)}
</style>"""

REEL_JS = """<script>
// Each beat: [start, end] in seconds. window.seek(t) draws the frame at t.
const BEATS = %s;
const clamp = x => Math.max(0, Math.min(1, x));
const ease = x => 1 - Math.pow(1 - x, 3);
window.DUR = %s;
window.seek = function (t) {
  document.querySelectorAll('.beat').forEach((el, i) => {
    const [a, b] = BEATS[i];
    const k = Math.min(ease(clamp((t - a) / 0.35)), 1 - clamp((t - (b - 0.3)) / 0.3));
    el.style.opacity = t < a || t > b ? 0 : k;
    el.style.transform = `translateY(${(1 - k) * 70}px) scale(${0.96 + 0.04 * k})`;
  });
};
window.ready = document.fonts.ready.then(() => { seek(0); return true; });
if (!location.search.includes('render')) {          // preview in a browser: loops
  const t0 = performance.now();
  (function loop() { seek(((performance.now() - t0) / 1000) %% window.DUR); requestAnimationFrame(loop); })();
}
</script>"""


def reel_html(idea, handle):
    beats, blocks, t = [], [], 0.0
    hook = idea.get("hook") or idea["title"]
    blocks.append(f'<div class="beat hook"><h1>{_e(_accent_last_words(hook))}</h1></div>')
    beats.append([t, t + 2.6]); t += 2.6
    for i, point in enumerate(idea.get("points") or [], 1):
        secs = 2.2 + min(len(point), 90) / 30          # longer text stays longer
        blocks.append(f'<div class="beat"><div class="kicker">{i:02d}</div><h2>{_e(_accent_last_words(point))}</h2></div>')
        beats.append([round(t, 2), round(t + secs, 2)]); t += secs
    cta = idea.get("cta") or "Follow for more"
    blocks.append(f'<div class="beat" style="align-items:center;text-align:center"><h2>{_e(_accent_last_words(cta))}</h2></div>')
    beats.append([round(t, 2), round(t + 3.0, 2)]); t += 3.0
    body = ('<div id="stage">\n  ' + "\n  ".join(blocks) +
            f'\n  <div class="handle">{html.escape(handle)}</div>\n</div>\n' +
            REEL_JS % (json.dumps(beats), round(t, 2)))
    return body, REEL_STYLE


def build(cfg, idea):
    """Write the design for an idea card. Returns (design folder, kind) or (None, reason)."""
    fmt = idea.get("format")
    builder = {"carousel": carousel_html, "text-reel": reel_html}.get(fmt)
    if not builder:
        return None, f"format '{fmt}' is made by you, not generated"
    name = idea.get("id") or re.sub(r"[^a-z0-9]+", "-", idea["title"].lower())[:40]
    folder = paths_of(cfg).designs / name
    folder.mkdir(parents=True, exist_ok=True)
    body, style = builder(idea, cfg.get("handle") or "")
    (folder / "index.html").write_text(PAGE.format(
        title=html.escape(idea["title"]), style=style, idea_id=idea.get("id", ""), name=name, body=body),
        encoding="utf-8")
    if idea.get("caption"):
        (folder / "caption.txt").write_text(idea["caption"].strip() + "\n", encoding="utf-8")
    return folder, fmt
