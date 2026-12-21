#!/usr/bin/env python3
"""
RTÉ News top-story Tidbyt display.

A brand-new app (not a NAS migration) built to exercise the NAS-free system:
public data + GitHub Actions cron + the shared lib, no local dependency at all.

Fetches the top headline from RTÉ's public News RSS and shows it on a 64x32
frame. Run locally with SAVE_PREVIEW=1 to drop a preview.png.
"""

import os
import sys
import html
import urllib.request
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw

# Import the shared repo lib regardless of where python is invoked from.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

FEED = "https://www.rte.ie/feeds/rss/?index=/news/"
INSTALLATION_ID = "rtenews"
UA = {"User-Agent": "tidbyt-rte/1.0 (personal use)"}

GREEN = (0, 170, 120)   # RTÉ-ish accent
WHITE = (236, 240, 245)
DIM   = (70, 80, 92)


def top_story():
    req = urllib.request.Request(FEED, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        root = ET.fromstring(r.read())
    item = root.find("channel").find("item")
    if item is None:
        raise RuntimeError("no items in feed")
    title = (item.findtext("title") or "").strip()
    if not title:
        raise RuntimeError("top item has no title")
    return html.unescape(title)


def _wrap(draw, text, fnt, max_w, max_lines):
    words, lines, cur, i = text.split(), [], "", 0
    while i < len(words) and len(lines) < max_lines:
        trial = (cur + " " + words[i]).strip()
        if draw.textlength(trial, font=fnt) <= max_w:
            cur = trial; i += 1
        elif cur:
            lines.append(cur); cur = ""
        else:                       # one word wider than the line: force it on
            cur = words[i]; i += 1
    if cur and len(lines) < max_lines:
        lines.append(cur); cur = ""
    if (i < len(words) or cur) and lines:   # more text than fit -> ellipsis
        last = lines[-1]
        while last and draw.textlength(last + "…", font=fnt) > max_w:
            last = last[:-1]
        lines[-1] = (last + "…") if last else "…"
    return lines


def render(headline):
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((1, -1), "RTÉ NEWS", font=tidbyt.font(7), fill=GREEN)
    d.line([(0, 8), (tidbyt.W, 8)], fill=DIM)
    lines = _wrap(d, headline, tidbyt.font(7), tidbyt.W - 2, 3)
    for n, ln in enumerate(lines):
        d.text((1, 9 + n * 8), ln, font=tidbyt.font(7), fill=WHITE)
    return img


def run_once(log=print):
    try:
        headline = top_story()
    except Exception as e:
        log(f"  RTÉ feed unavailable ({e}) - skipping push")
        return 1
    log(f"top story: {headline}")
    return tidbyt.push(render(headline), INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
