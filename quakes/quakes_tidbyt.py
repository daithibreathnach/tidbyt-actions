#!/usr/bin/env python3
"""
Earthquakes Tidbyt display (USGS public feed).

Rewritten from scratch (the NAS original wasn't in the archive) on the NAS-free
pattern: public data + Actions cron + shared lib, no local dependency.

Shows the largest recent earthquake: magnitude (big, coloured by severity),
time since it happened, and the place name scrolling along the bottom.
Reconcile against the live NAS copy on Jan 4 (installID / threshold may differ).
Run locally with SAVE_PREVIEW=1 to drop a preview.png.
"""

import os
import sys
import json
import time
import urllib.request
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

# Place names carry non-Latin characters; don't let a Windows console encoding
# kill the run (the Actions runner is already UTF-8).
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
except Exception:
    pass

INSTALLATION_ID = "quakes"
UA = {"User-Agent": "tidbyt-quakes/1.0 (personal use)"}
# Smallest/freshest feed first; fall back only if a window is empty.
FEEDS = ["4.5_day", "2.5_day", "4.5_week"]
BASE = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/{}.geojson"

GREEN = (0, 170, 120)
WHITE = (236, 240, 245)
DIM   = (120, 130, 145)
BAND_Y = 23                      # place-name band top (rows 23..31)
HOLD   = 9                       # frames held at each end of the scroll
FRAME_MS = 110


def largest_quake():
    for feed in FEEDS:
        req = urllib.request.Request(BASE.format(feed), headers=UA)
        with urllib.request.urlopen(req, timeout=20) as r:
            feats = json.load(r).get("features", [])
        if feats:
            top = max(feats, key=lambda f: (f["properties"].get("mag") is not None,
                                            f["properties"].get("mag") or -99))
            p = top["properties"]
            return {"mag": p.get("mag"), "place": (p.get("place") or "Unknown location").strip(),
                    "time": p.get("time")}
    raise RuntimeError("no earthquakes in any feed")


def mag_color(m):
    if m is None:
        return DIM
    if m >= 6:   return (240, 60, 60)
    if m >= 5:   return (240, 140, 40)
    if m >= 4:   return (235, 210, 60)
    if m >= 2.5: return (80, 200, 110)
    return (150, 160, 170)


def ago(ms):
    if not ms:
        return ""
    s = max(0, time.time() - ms / 1000.0)
    if s < 3600:  return f"{int(s // 60)}m"
    if s < 86400: return f"{int(s // 3600)}h"
    return f"{int(s // 86400)}d"


def _static_top(q):
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((1, -1), "USGS", font=tidbyt.font(7), fill=GREEN)
    a = ago(q["time"])
    d.text((tidbyt.W - d.textlength(a, font=tidbyt.font(7)) - 1, -1), a,
           font=tidbyt.font(7), fill=DIM)
    mag = q["mag"]
    label = f"M{mag:.1f}" if isinstance(mag, (int, float)) else "M?"
    d.text((2, 7), label, font=tidbyt.font(14), fill=mag_color(mag))
    return img


def build_frames(q):
    fnt = tidbyt.font(7)
    band_h = tidbyt.H - BAND_Y
    measure = ImageDraw.Draw(Image.new("RGB", (tidbyt.W, tidbyt.H)))
    pw = int(measure.textlength(q["place"], font=fnt))

    if pw <= tidbyt.W - 2:                      # fits: no scroll
        img = _static_top(q)
        ImageDraw.Draw(img).text((1, BAND_Y), q["place"], font=fnt, fill=WHITE)
        return [img]

    strip = Image.new("RGB", (pw + 2, band_h), (0, 0, 0))
    ImageDraw.Draw(strip).text((1, 0), q["place"], font=fnt, fill=WHITE)
    max_off = strip.width - tidbyt.W

    def compose(off):
        img = _static_top(q)
        img.paste(strip.crop((off, 0, off + tidbyt.W, band_h)), (0, BAND_Y))
        return img

    frames = [compose(0)] * HOLD
    frames += [compose(off) for off in range(1, max_off + 1)]
    frames += [compose(max_off)] * HOLD
    return frames


def run_once(log=print):
    try:
        q = largest_quake()
    except Exception as e:
        log(f"  USGS feed unavailable ({e}) - skipping push")
        return 1
    log(f"largest: M{q['mag']} {q['place']} ({ago(q['time'])} ago)")
    frames = build_frames(q)
    if os.environ.get("SAVE_PREVIEW"):
        frames[len(frames) // 2].save("preview.png")
    return tidbyt.push_frames(frames, INSTALLATION_ID, frame_ms=FRAME_MS, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
