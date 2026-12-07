# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
"""
Stories: the calendar decides WHAT posts when (content/calendar.py); this
module only makes a file story-ready.

The API only takes local *video* uploads, so a .png/.jpg frame is turned into a
short silent 1080x1920 video with ffmpeg first (cached in workspace/.system/cache/stories/).

Stories that need a sticker (poll, quiz, question, link, countdown) cannot be
posted by the API: those are calendar items with status 'manual'.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from ..config import VIDEO_EXTS, paths_of


def as_story_video(path, cfg):
    """Return a story-ready video for `path` (the file itself if it is already a video)."""
    path = Path(path)
    if path.suffix.lower() in VIDEO_EXTS:
        return path
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found - install it (macOS: brew install ffmpeg, "
                           "Ubuntu: sudo apt install ffmpeg) to post image stories")
    opts = cfg.get("stories") or {}
    seconds = str(opts.get("seconds", 6))
    bg = str(opts.get("background", "000000")).lstrip("#")
    cache = paths_of(cfg).cache / "stories"
    cache.mkdir(parents=True, exist_ok=True)
    out = cache / (path.stem + ".mp4")
    if out.exists() and out.stat().st_mtime >= path.stat().st_mtime:
        return out
    cmd = [
        ffmpeg, "-y", "-loglevel", "error",
        "-loop", "1", "-t", seconds, "-i", str(path),
        "-f", "lavfi", "-t", seconds, "-i", "anullsrc=r=44100:cl=stereo",
        "-vf", "scale=1080:1920:force_original_aspect_ratio=decrease,"
               f"pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=0x{bg},format=yuv420p",
        "-r", "30", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-c:a", "aac", "-b:a", "64k", "-shortest", "-movflags", "+faststart", str(out),
    ]
    subprocess.run(cmd, check=True)
    return out
