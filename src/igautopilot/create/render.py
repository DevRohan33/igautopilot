# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
"""
Render HTML designs with a headless browser, and make postable videos.

  carousel  -> 3-studio/renders/<design>/slide-01.png ...
  reel      -> 3-studio/renders/<design>/<design>.mp4        (page defines window.DUR/seek/ready)
  slideshow -> carousel PNGs as one 9:16 MP4 (so a carousel can post as a reel by itself)

Needs:  pip install -e ".[studio]"  &&  python -m playwright install chromium   (and ffmpeg)
"""
from __future__ import annotations

import asyncio
import shutil
import subprocess
from pathlib import Path

from ..config import paths_of

FPS = 30
CHROME_ARGS = ["--allow-file-access-from-files", "--force-color-profile=srgb"]


class RenderError(RuntimeError):
    pass


def _playwright():
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        raise RenderError('Rendering needs Playwright: pip install -e ".[studio]" && '
                          "python -m playwright install chromium") from None
    return async_playwright


def _ffmpeg():
    f = shutil.which("ffmpeg")
    if not f:
        raise RenderError("ffmpeg not found (macOS: brew install ffmpeg, Ubuntu: sudo apt install ffmpeg)")
    return f


async def _launch(pw):
    try:
        return await pw.chromium.launch(channel="chrome", args=CHROME_ARGS)
    except Exception:
        return await pw.chromium.launch(args=CHROME_ARGS)


def kind_of(design):
    text = (Path(design) / "index.html").read_text(encoding="utf-8")
    return "reel" if "window.seek" in text else "carousel"


def find_design(cfg, name):
    p = paths_of(cfg)
    for cand in (p.designs / name, Path(name).expanduser()):
        if (cand / "index.html").exists():
            return cand.resolve()
    raise RenderError(f"No index.html in {p.designs / name}")


async def _carousel(design, out):
    async with _playwright()() as pw:
        b = await _launch(pw)
        page = await b.new_page(viewport={"width": 1200, "height": 1500})
        await page.goto((design / "index.html").as_uri())
        await page.evaluate("document.fonts.ready")
        await page.wait_for_load_state("networkidle")
        files = []
        for i, s in enumerate(await page.query_selector_all(".slide"), 1):
            name = await s.get_attribute("data-name") or f"slide-{i:02d}"
            files.append(out / f"{name}.png")
            await s.screenshot(path=str(files[-1]))
        await b.close()
    return files


async def _frames(design, tmp, workers=4):
    url = (design / "index.html").as_uri() + "?render=1"

    async def worker(browser, frames):
        page = await browser.new_page(viewport={"width": 1080, "height": 1920})
        await page.goto(url)
        await page.evaluate("window.ready")
        for i in frames:
            await page.evaluate(f"seek({i / FPS})")
            await page.screenshot(path=str(tmp / f"{i:05d}.jpg"), type="jpeg", quality=93)
        await page.close()

    async with _playwright()() as pw:
        b = await _launch(pw)
        probe = await b.new_page()
        await probe.goto(url)
        dur = await probe.evaluate("window.DUR")
        await probe.close()
        frames = list(range(int(dur * FPS)))
        await asyncio.gather(*(worker(b, frames[i::workers]) for i in range(workers)))
        await b.close()


def render(cfg, design, log=print):
    """Render one design folder. Returns the list of output files."""
    design = Path(design)
    p = paths_of(cfg)
    out = p.renders / design.name
    out.mkdir(parents=True, exist_ok=True)
    if kind_of(design) == "carousel":
        for old in out.glob("*.png"):
            old.unlink()
        files = asyncio.run(_carousel(design, out))
        log(f"  rendered {len(files)} slide(s) -> {out}")
        return files
    ffmpeg = _ffmpeg()
    tmp = p.cache / "frames" / design.name
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    asyncio.run(_frames(design, tmp))
    mp4 = out / f"{design.name}.mp4"
    cmd = [ffmpeg, "-v", "error", "-y", "-framerate", str(FPS), "-i", str(tmp / "%05d.jpg")]
    beat = design / "beat.wav"
    if beat.exists():
        cmd += ["-i", str(beat), "-c:a", "aac", "-b:a", "192k", "-shortest"]
    else:  # Instagram processes reels with an audio track more reliably
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-c:a", "aac", "-b:a", "64k", "-shortest"]
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(mp4)]
    subprocess.run(cmd, check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    log(f"  rendered {mp4}")
    return [mp4]


def slideshow(cfg, images, dest, seconds=3.0):
    """Carousel PNGs -> one 1080x1920 MP4, each slide `seconds` long."""
    ffmpeg = _ffmpeg()
    bg = str((cfg.get("stories") or {}).get("background", "000000")).lstrip("#")
    lst = paths_of(cfg).cache / f"{Path(dest).stem}-slides.txt"
    lst.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for img in images:
        lines += [f"file '{Path(img).resolve()}'", f"duration {seconds}"]
    lines.append(f"file '{Path(images[-1]).resolve()}'")
    lst.write_text("\n".join(lines) + "\n", encoding="utf-8")
    cmd = [ffmpeg, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
           "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
           "-vf", f"scale=1080:1920:force_original_aspect_ratio=decrease,"
                  f"pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=0x{bg},format=yuv420p,fps=30",
           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "64k",
           "-shortest", "-movflags", "+faststart", str(dest)]
    subprocess.run(cmd, check=True)
    return Path(dest)
