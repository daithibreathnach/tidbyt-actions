#!/usr/bin/env python3
"""
RTÉ News -- slot `rtenews`.

A globe spins and stops on Ireland, then the top stories come up a page at a time.
The header shows how old each story is (NEW if under an hour) and the coloured line
under it runs down as the page's time runs out. As many stories as can be read
comfortably in the display's slot are shown: normally two.

Public RSS feed, no key, no local dependency.
"""
import datetime as dt
import email.utils
import html
import math
import os
import sys
import urllib.request
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt, web  # noqa: E402
from lib.pixelfont import plain, prose, prose_w, small, small_w  # noqa: E402
from lib.weatherart import mix  # noqa: E402

FEED = "https://www.rte.ie/feeds/rss/?index=/news/"
INSTALLATION_ID = "rtenews"
UA = {"User-Agent": "tidbyt-rte/1.0 (personal use)"}

FRAME_MS = 50
INTRO_F, TOTAL_F = 28, 188          # the whole card stays under 9.5 s
PAGE_MAX, PAGE_MIN = 56, 32         # frames a page is held

TEAL = (0, 190, 170)
WHITE, DIM = (240, 244, 250), (120, 130, 150)
TINTS = {"Ireland": (70, 215, 120), "Sport": (255, 196, 40), "Entertainment": (255, 120, 190), "Business": (120, 170, 255)}
WORLD = (0, 190, 220)


def top_stories(n=3):
    """[(title, category, published or None)] from the top of the feed."""
    with web.urlopen(urllib.request.Request(FEED, headers=UA), timeout=20) as r:
        root = ET.fromstring(r.read())
    out = []
    for item in root.iter("item"):
        title = plain(html.unescape(item.findtext("title") or ""))
        try:
            when = email.utils.parsedate_to_datetime(item.findtext("pubDate"))
        except (TypeError, ValueError):
            when = None
        if title:
            out.append((title, (item.findtext("category") or "").strip(), when))
    if not out:
        raise RuntimeError("no stories in feed")
    return out[:n]


def pages(title, width=64, rows=3):
    """The headline as pages of up to three lines, words kept whole where they fit."""
    lines, cur = [], ""
    for word in title.split():
        while prose_w(word) > width:                                # a word wider than the display
            n = next(i for i in range(len(word), 0, -1) if prose_w(word[:i] + "-") <= width)
            lines += [cur] if cur else []
            lines.append(word[:n] + "-")
            cur, word = "", word[n:]
        trial = (cur + " " + word).strip()
        if prose_w(trial) <= width:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    lines.append(cur)
    n = -(-len(lines) // rows)                                      # share the lines out evenly: 7 is 3 + 2 + 2
    out = []
    for i in range(n):
        take = -(-len(lines) // (n - i))
        out.append(lines[:take])
        lines = lines[take:]
    return out


def plan(stories):
    """[(story index, lines)] that fit the time: the lead always, then others while they can be read."""
    out, budget = [], TOTAL_F - INTRO_F
    for i, (title, *_rest) in enumerate(stories):
        new = [(i, p) for p in pages(title)]
        if i and (len(out) + len(new)) * PAGE_MIN > budget:
            break
        out += new
    return out


# --- the globe -----------------------------------------------------------------
# Rough land boxes: (south, north, west, east) in degrees.
LAND = [
    (60, 72, -165, -140), (50, 70, -140, -95), (48, 62, -95, -78), (50, 60, -78, -58), (30, 50, -124, -80), (38, 47, -80, -68), (25, 31, -98, -81),
    (15, 30, -110, -97), (8, 18, -96, -83), (-5, 11, -80, -52), (-18, -4, -80, -36), (-38, -18, -70, -48), (-54, -38, -74, -64),
    (60, 83, -55, -22), (63, 66, -23, -14), (36, 43, -9, 0), (43, 49, -2, 8), (49, 55, 4, 24), (45, 50, 8, 30), (38, 45, 8, 17), (37, 45, 19, 28),
    (56, 70, 6, 14), (58, 71, 14, 30), (50, 70, 30, 60), (50, 72, 60, 140), (55, 70, 140, 178), (37, 42, 27, 45), (30, 50, 45, 80), (13, 32, 35, 55),
    (8, 30, 70, 87), (22, 50, 80, 122), (10, 24, 95, 108), (32, 43, 130, 142), (-8, 5, 98, 120), (-35, -13, 115, 150),
    (15, 36, -15, 34), (5, 15, -16, 48), (-15, 5, 9, 41), (-34, -15, 13, 35), (-25, -13, 44, 50), (-90, -70, -180, 180),
    (50, 53, -5, 1), (53, 56, -3, 0), (55, 58.5, -6, -2),
]
IRELAND = (51.4, 55.4, -10.4, -5.6)
HOME = (53.3, -8.0)


def _surface(lat, lon):
    lon = (lon + 180) % 360 - 180
    a, b, w, e = IRELAND
    if a <= lat <= b and w <= lon <= e:
        return "ireland"
    return "land" if any(s <= lat <= n and w <= lon <= e for s, n, w, e in LAND) else "sea"


def globe(d, cx, cy, r, lon0, f, landed):
    tilt = math.radians(30)                                         # look down on the northern half
    for j in range(-r, r + 1):
        for i in range(-r, r + 1):
            q = (i * i + j * j) / (r + .3) ** 2
            if q > 1:
                continue
            x, y, z = i / (r + .3), -j / (r + .3), math.sqrt(1 - q)
            y, z = y * math.cos(tilt) + z * math.sin(tilt), z * math.cos(tilt) - y * math.sin(tilt)
            kind = _surface(math.degrees(math.asin(max(-1, min(1, y)))), lon0 + math.degrees(math.atan2(x, z)))
            shade = .35 + .65 * max(0, 1 - math.hypot(i + r * .35, j + r * .35) / (r * 1.5))
            col = {"sea": (10, 74, 120), "land": (60, 170, 150), "ireland": (120, 255, 120)}[kind]
            if kind == "ireland" and landed and f // 3 % 2:
                col = WHITE
            d.point([(cx + i, cy + j)], fill=mix((0, 0, 0), col, 1 if kind == "ireland" else shade))


def intro_frames():
    out = []
    for f in range(INTRO_F):
        img = Image.new("RGB", (tidbyt.W, tidbyt.H))
        d = ImageDraw.Draw(img)
        k = min(1, f / 16)
        ease = 1 - (1 - k) ** 3
        for i in range(5):                                          # light trails behind the titles
            x = (f * (3 + i) + i * 17) % 90 - 26
            d.line([x, 3 + i * 6, x + 14, 3 + i * 6], fill=(0, 34 + i * 6, 44 + i * 6))
        d.ellipse([-1, 0, 31, 32], fill=(0, 0, 0))
        globe(d, 15, 16, 14, HOME[1] - 300 * (1 - ease), f, k >= 1)
        if k >= 1:                                                  # a ping from Ireland
            q = (f - 16) * 1.2 % 13
            x, y = 15, 10
            d.ellipse([x - q, y - q, x + q, y + q], outline=mix((120, 255, 120), (0, 40, 40), q / 13))
        slide = round(34 * (1 - min(1, f / 9)) ** 2)
        d.rectangle([36, 2, 63, 26], fill=(0, 0, 0))
        prose(d, 38 + slide, 6, "RTE", TEAL)
        d.line([52 + slide, 4, 53 + slide, 3], fill=TEAL)            # room here for a full-size fada
        d.line([38 + slide, 15, 38 + slide + min(24, f), 15], fill=WHITE)
        prose(d, 38 + round(34 * (1 - min(1, max(0, f - 4) / 9)) ** 2), 18, "NEWS", WHITE)
        out.append(img)
    return out


# --- the stories -----------------------------------------------------------------
def _age(when, now):
    if when is None:
        return "", False
    hours = (now - when).total_seconds() / 3600
    return ("", True) if hours < 1 else (f"{int(hours)}h", False) if hours < 48 else ("", False)


def page_frames(story, lines, n, now):
    _title, category, when = story
    tint = TINTS.get(category, WORLD)
    age, new = _age(when, now)
    count = sum(len(ln) for ln in lines)
    out = []
    for f in range(n):
        img = Image.new("RGB", (tidbyt.W, tidbyt.H))
        d = ImageDraw.Draw(img)
        prose(d, 0, 0, "RTÉ", TEAL)
        prose(d, 20, 0, "NEWS", DIM)
        if new:
            if f // 7 % 3:
                d.rectangle([45, 0, 63, 6], fill=(214, 40, 48))
                prose(d, 46, 0, "NEW", WHITE)
        elif age:
            small(d, 64 - small_w(age), 1, age, DIM)
        d.line([0, 7, round(63 * (1 - f / n)), 7], fill=tint)
        shown = (f + 1) * 5                                         # the words arrive quickly, then hold
        for i, ln in enumerate(lines):
            part = ln[:max(0, shown)]
            y = 8 + i * 8 + (4 * (3 - len(lines)) if len(lines) < 3 else 0)
            prose(d, 0, y, part, WHITE)
            if 0 < shown < len(ln):
                x = prose_w(part) + 1
                d.rectangle([x, y, x + 1, y + 6], fill=tint)
            shown -= len(ln)
        out.append(img)
    return out


def build_frames(stories, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    todo = plan(stories)
    hold = max(24, min(PAGE_MAX, (TOTAL_F - INTRO_F) // len(todo)))
    out = intro_frames()
    for i, lines in todo:
        out += page_frames(stories[i], lines, hold, now)
    return out


def run_once(log=print):
    try:
        stories = top_stories()
    except Exception as e:
        log(f"  RTÉ feed unavailable ({e}) - skipping push")
        return 1
    log(f"top story: {stories[0][0]}")
    fr = build_frames(stories)
    if os.environ.get("SAVE_PREVIEW"):
        fr[INTRO_F + 20].save("preview.png")
    # PIN_FOREGROUND=<device label> shows the card on that one display right now.
    pin = os.environ.get("PIN_FOREGROUND")
    opts = {"background": False, "only": pin} if pin else {}
    return tidbyt.push_frames(fr, INSTALLATION_ID, frame_ms=FRAME_MS, log=log, **opts)


if __name__ == "__main__":
    sys.exit(run_once())
