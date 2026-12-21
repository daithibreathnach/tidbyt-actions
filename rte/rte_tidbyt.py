#!/usr/bin/env python3
"""
RTÉ News top-story Tidbyt display.

A brand-new app (not a NAS migration) built to exercise the NAS-free system:
public data + GitHub Actions cron + the shared lib, no local dependency at all.

Fetches the top headline from RTÉ's public News RSS and shows it on a 64x32
frame. The headline is longer than the frame, so it SCROLLS UP under a fixed
"RTÉ NEWS" header until the whole thing has been shown, then loops.
Run locally with SAVE_PREVIEW=1 to drop a tall preview.png of the full headline.
"""

import os
import sys
import html
import urllib.request
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

FEED = "https://www.rte.ie/feeds/rss/?index=/news/"
INSTALLATION_ID = "rtenews"
UA = {"User-Agent": "tidbyt-rte/1.0 (personal use)"}

GREEN = (0, 170, 120)      # RTÉ-ish accent
WHITE = (236, 240, 245)
DIM   = (70, 80, 92)

HEADER_H = 9               # header rows 0..7, divider at 8
BODY_H   = tidbyt.H - HEADER_H
BODY_FONT = 8
LINE_H   = 9
FRAME_MS = 120
HOLD_TOP = 8               # frames held at the top before scrolling (~1.0s)
HOLD_BOT = 12              # frames held at the bottom (~1.4s)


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


def wrap_all(draw, text, fnt, max_w):
    """Full word-wrap, no truncation; char-breaks any word wider than a line."""
    tokens = []
    for word in text.split():
        if draw.textlength(word, font=fnt) <= max_w:
            tokens.append(word)
        else:
            chunk = ""
            for ch in word:
                if draw.textlength(chunk + ch, font=fnt) <= max_w:
                    chunk += ch
                else:
                    if chunk:
                        tokens.append(chunk)
                    chunk = ch
            if chunk:
                tokens.append(chunk)
    lines, cur = [], ""
    for t in tokens:
        trial = (cur + " " + t).strip()
        if draw.textlength(trial, font=fnt) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = t
    if cur:
        lines.append(cur)
    return lines


def _text_strip(lines, fnt):
    strip = Image.new("RGB", (tidbyt.W, max(len(lines) * LINE_H + 1, BODY_H)), (0, 0, 0))
    ds = ImageDraw.Draw(strip)
    for i, ln in enumerate(lines):
        ds.text((1, i * LINE_H), ln, font=fnt, fill=WHITE)
    return strip


def _header(img):
    d = ImageDraw.Draw(img)
    d.text((1, -1), "RTÉ NEWS", font=tidbyt.font(7), fill=GREEN)
    d.line([(0, 8), (tidbyt.W, 8)], fill=DIM)


def build_frames(headline):
    fnt = tidbyt.font(BODY_FONT)
    measure = ImageDraw.Draw(Image.new("RGB", (tidbyt.W, tidbyt.H)))
    lines = wrap_all(measure, headline, fnt, tidbyt.W - 2)
    strip = _text_strip(lines, fnt)
    max_off = max(0, strip.height - BODY_H)

    def compose(off):
        img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
        img.paste(strip.crop((0, off, tidbyt.W, off + BODY_H)), (0, HEADER_H))
        _header(img)
        return img

    if max_off == 0:
        return [compose(0)]
    frames = [compose(0)] * HOLD_TOP
    frames += [compose(off) for off in range(1, max_off + 1)]
    frames += [compose(max_off)] * HOLD_BOT
    return frames


def _save_preview(headline):
    fnt = tidbyt.font(BODY_FONT)
    measure = ImageDraw.Draw(Image.new("RGB", (tidbyt.W, tidbyt.H)))
    lines = wrap_all(measure, headline, fnt, tidbyt.W - 2)
    strip = _text_strip(lines, fnt)
    full = Image.new("RGB", (tidbyt.W, HEADER_H + strip.height), (0, 0, 0))
    full.paste(strip, (0, HEADER_H))
    _header(full)
    full.save("preview.png")


def run_once(log=print):
    try:
        headline = top_story()
    except Exception as e:
        log(f"  RTÉ feed unavailable ({e}) - skipping push")
        return 1
    log(f"top story: {headline}")
    if os.environ.get("SAVE_PREVIEW"):
        _save_preview(headline)
    return tidbyt.push_frames(build_frames(headline), INSTALLATION_ID,
                              frame_ms=FRAME_MS, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
