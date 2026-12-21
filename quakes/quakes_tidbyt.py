#!/usr/bin/env python3
"""
Earthquakes Tidbyt display (USGS public feed) -- location-aware.

Rewritten from scratch (the NAS original wasn't in the archive) on the NAS-free
pattern: public data + Actions cron + shared lib, no local dependency.

Each house shows the most RECENT earthquake near IT (per-device render via
tidbyt.push_each): magnitude (big, coloured by severity), time-since, and the
distance + bearing + place scrolling along the bottom. Home coords live in
lib.DEVICES. Reconcile against the live NAS copy on Jan 4 (installID / radius /
threshold may differ). Run locally with SAVE_PREVIEW=1 to drop a preview.png.
"""

import os
import sys
import json
import math
import time
import datetime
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
QUERY = "https://earthquake.usgs.gov/fdsnws/event/1/query"
RADIUS_KM = 500        # how near "near home" means (~310 mi)
MIN_MAG = 2.5          # smallest magnitude worth showing
WINDOW_DAYS = 30       # how far back to look for the most recent one

GREEN = (0, 170, 120)
WHITE = (236, 240, 245)
DIM   = (120, 130, 145)
BAND_Y = 23
HOLD   = 9
FRAME_MS = 110


def _haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _bearing(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    deg = (math.degrees(math.atan2(y, x)) + 360) % 360
    return ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][round(deg / 45) % 8]


def nearest_recent(lat, lon):
    start = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=WINDOW_DAYS)).strftime("%Y-%m-%d")
    url = (f"{QUERY}?format=geojson&latitude={lat}&longitude={lon}"
           f"&maxradiuskm={RADIUS_KM}&minmagnitude={MIN_MAG}"
           f"&starttime={start}&orderby=time&limit=1")
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        feats = json.load(r).get("features", [])
    if not feats:
        return None
    f = feats[0]
    p = f["properties"]
    qlon, qlat = f["geometry"]["coordinates"][0], f["geometry"]["coordinates"][1]
    dist_km = _haversine_km(lat, lon, qlat, qlon)
    return {
        "mag": p.get("mag"),
        "place": (p.get("place") or "Unknown location").strip(),
        "time": p.get("time"),
        "dist_mi": dist_km * 0.621371,
        "dir": _bearing(lat, lon, qlat, qlon),
    }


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
    caption = f"{q['dist_mi']:.0f}mi {q['dir']} · {q['place']}"
    measure = ImageDraw.Draw(Image.new("RGB", (tidbyt.W, tidbyt.H)))
    pw = int(measure.textlength(caption, font=fnt))

    if pw <= tidbyt.W - 2:
        img = _static_top(q)
        ImageDraw.Draw(img).text((1, BAND_Y), caption, font=fnt, fill=WHITE)
        return [img]

    strip = Image.new("RGB", (pw + 2, band_h), (0, 0, 0))
    ImageDraw.Draw(strip).text((1, 0), caption, font=fnt, fill=WHITE)
    max_off = strip.width - tidbyt.W

    def compose(off):
        img = _static_top(q)
        img.paste(strip.crop((off, 0, off + tidbyt.W, band_h)), (0, BAND_Y))
        return img

    frames = [compose(0)] * HOLD
    frames += [compose(off) for off in range(1, max_off + 1)]
    frames += [compose(max_off)] * HOLD
    return frames


def _no_quake(label):
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((1, -1), "USGS", font=tidbyt.font(7), fill=GREEN)
    d.text((2, 9), "No quakes", font=tidbyt.font(8), fill=WHITE)
    d.text((2, 20), f"<{int(RADIUS_KM * 0.621371)}mi {WINDOW_DAYS}d", font=tidbyt.font(7), fill=DIM)
    return img


def build_for(label, lat, lon, log=print):
    q = nearest_recent(lat, lon)
    if not q:
        log(f"  {label}: no M{MIN_MAG}+ within {RADIUS_KM}km / {WINDOW_DAYS}d")
        return _no_quake(label)
    log(f"  {label}: M{q['mag']} {q['dist_mi']:.0f}mi {q['dir']} - {q['place']} ({ago(q['time'])})")
    return build_frames(q)


def run_once(log=print):
    if os.environ.get("SAVE_PREVIEW"):
        # preview the first configured device's render
        _, _, label, lat, lon = tidbyt.DEVICES[0]
        out = build_for(label, lat, lon, log=log)
        frames = out if isinstance(out, list) else [out]
        frames[len(frames) // 2].save("preview.png")
    return tidbyt.push_each(lambda label, lat, lon: build_for(label, lat, lon, log=log),
                            INSTALLATION_ID, frame_ms=FRAME_MS, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
