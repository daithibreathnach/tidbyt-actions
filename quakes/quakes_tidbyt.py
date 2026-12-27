#!/usr/bin/env python3
"""
Earthquakes Tidbyt display (USGS public feed) -- slot `quakes`. Each house gets its own.

The most recent quake of magnitude 2.5+ within 500 km of the house in the last 30 days.
  1  a seismograph: the needle picks it up, the screen shakes as hard as the quake was
  2  a map with the house in the middle, waves spreading from the epicentre at its true bearing
  3  where it was
"""
import datetime
import json
import math
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import pixelfont as P, stage as S, tidbyt, weatherart as A, web  # noqa: E402

# Place names carry non-Latin characters; don't let a Windows console encoding
# kill the run (the Actions runner is already UTF-8).
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
except Exception:
    pass

INSTALLATION_ID = "quakes"
UA = {"User-Agent": "tidbyt-quakes/2.0 (personal use)"}
QUERY = "https://earthquake.usgs.gov/fdsnws/event/1/query"
RADIUS_KM = 500        # how near "near home" means
MIN_MAG = 2.5          # smallest magnitude worth showing
WINDOW_DAYS = 30       # how far back to look for the most recent one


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
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def compass(deg):
    return ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][round(deg / 45) % 8]


def nearest_recent(lat, lon):
    start = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=WINDOW_DAYS)).strftime("%Y-%m-%d")
    url = (f"{QUERY}?format=geojson&latitude={lat}&longitude={lon}"
           f"&maxradiuskm={RADIUS_KM}&minmagnitude={MIN_MAG}"
           f"&starttime={start}&orderby=time&limit=1")
    req = urllib.request.Request(url, headers=UA)
    with web.urlopen(req, timeout=20) as r:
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
        "km": dist_km,
        "deg": _bearing(lat, lon, qlat, qlon),
    }


def mag_color(m):
    return (255, 66, 66) if m >= 6 else (250, 146, 44) if m >= 5 else (244, 214, 70) if m >= 4 else (80, 214, 118)


def ago(ms, now=None):
    s = max(0, (now or time.time()) - ms / 1000)
    n, unit = (int(s // 60), "min") if s < 3600 else (int(s // 3600), "hour") if s < 86400 else (int(s // 86400), "day")
    return f"{n} {unit}{'s' if n != 1 and unit != 'min' else ''} ago"


def near(place):
    """'88 km SSW of Alberto Oviedo Mota, B.C., MX' -> 'Alberto Oviedo Mota, B.C., MX'."""
    head, sep, rest = place.partition(" of ")
    return rest if sep and head[:1].isdigit() else place


def _wave(i, mag):
    """Needle position `i` steps after the shock arrives."""
    if i < 0:
        return .5 * math.sin(i * 1.7) * (i % 5 == 0)
    amp = min(12, 2.2 + (mag - 2.5) * 3)
    p = .35 * math.exp(-((i - 5) / 5) ** 2)                      # a small P wave, then the S wave
    s = math.exp(-max(0, i - 14) / 15) if i >= 14 else 0
    return amp * (p + s) * math.sin(i * 1.9) * (.75 + .25 * math.sin(i * .6))


def scene_trace(q, n=74):
    mag, col, out = q["mag"], mag_color(q["mag"]), []
    for f in range(n):
        img, d = S.canvas((10, 16, 14))
        for x in range(-(f % 8), 64, 8):
            d.line([x, 0, x, 31], fill=(18, 32, 26))
        for y in range(3, 32, 8):
            d.line([0, y, 63, y], fill=(18, 32, 26))
        pen, hit, last = 50, 14, None
        for x in range(pen + 1):
            y = 23 + _wave(f - hit - (pen - x), mag)
            d.line([x, y if last is None else last, x, y], fill=A.mix(col, (10, 16, 14), .55 * (1 - x / pen)))
            last = y
        d.line([pen, last, 63, last - 4], fill=(170, 178, 190))
        d.point([(pen, last)], fill=(255, 255, 255))
        if f > hit + 14:
            k = min(1, (f - hit - 14) / 14)
            s = f"M{mag * S.ease(k):.1f}"
            P.big(d, 2, 0, s, S.WHITE if k < 1 else col, (10, 16, 14))
        shift = round(_wave(f - hit, mag) * .3)
        if shift:
            moved = S.canvas((10, 16, 14))[0]
            moved.paste(img, (shift, 0))
            img = moved
        out.append(img)
    return out


def scene_map(q, n=62):
    col, out = mag_color(q["mag"]), []
    hx, hy, r = 15, 16, 4 + 10 * min(1, q["km"] / RADIUS_KM)
    t = math.radians(q["deg"])
    ex, ey = hx + math.sin(t) * r, hy - math.cos(t) * r
    for f in range(n):
        img, d = S.canvas((6, 12, 20))
        for i in range(3):
            w = (f * .55 + i * 9) % 27
            for a in range(0, 360, 5):
                x, y = ex + math.cos(math.radians(a)) * w, ey + math.sin(math.radians(a)) * w
                if 0 <= x < 31 and 0 <= y < 32:
                    d.point([(round(x), round(y))], fill=A.mix(col, (6, 12, 20), .2 + w / 34))
        d.line([hx, hy, ex, ey], fill=(70, 80, 100))
        d.rectangle([round(ex) - 1, round(ey) - 1, round(ex) + 1, round(ey) + 1], fill=col if f % 12 < 8 else (255, 255, 255))
        d.rectangle([hx - 2, hy, hx + 2, hy + 3], fill=(240, 240, 245))   # the house
        d.line([hx - 3, hy - 1, hx + 3, hy - 1], fill=(90, 160, 255))
        d.line([hx - 1, hy - 2, hx + 1, hy - 2], fill=(90, 160, 255))
        d.rectangle([31, 0, 63, 31], fill=(0, 0, 0))
        s = str(round(q["km"]))
        P.text(d, 48 - len(s) * 3, 0, s, S.WHITE)
        S.prose_c(d, 8, "km " + compass(q["deg"]), S.WHITE, 32)
        a, _, b = q["ago"].partition(" ")
        S.prose_c(d, 16, f"{a} {b.split()[0]}" if P.prose_w(f"{a} {b.split()[0]}") <= 32 else a + b[0], S.DIM, 32)
        S.prose_c(d, 24, "ago", S.DIM, 32)
        out.append(img)
    return out


def scene_place(q, n=38):
    lines = S.wrap(near(q["place"]), 62)[:4]
    y0, out = (32 - 8 * len(lines)) // 2, []
    for f in range(n):
        img, d = S.canvas()
        for i, s in enumerate(lines):
            if f > i * 3:
                S.prose_c(d, y0 + i * 8, s, mag_color(q["mag"]) if i == 0 else S.WHITE)
        out.append(img)
    return out


def scene_quiet(n=120):
    out = []
    for f in range(n):
        img, d = S.canvas((10, 16, 14))
        for x in range(-(f % 8), 64, 8):
            d.line([x, 0, x, 31], fill=(18, 32, 26))
        d.line([0, 27, 50, 27], fill=(80, 214, 118))
        d.line([50, 27, 63, 23], fill=(170, 178, 190))
        S.text_c(d, 2, "ALL QUIET", (80, 214, 118))
        S.prose_c(d, 13, f"{RADIUS_KM} km, {WINDOW_DAYS}d", S.DIM)
        out.append(img)
    return out


def frames(q):
    return S.join(scene_trace(q), scene_map(q), scene_place(q), n=5) if q else scene_quiet()


def build_for(label, lat, lon, log=print):
    q = nearest_recent(lat, lon)
    if not q or q["mag"] is None:
        log(f"  {label}: no M{MIN_MAG}+ within {RADIUS_KM} km / {WINDOW_DAYS} d")
        return frames(None)
    q["ago"] = ago(q["time"])
    log(f"  {label}: M{q['mag']} {q['km']:.0f} km {compass(q['deg'])} - {q['place']} ({q['ago']})")
    return frames(q)


def run_once(log=print):
    return tidbyt.push_each(lambda label, lat, lon: build_for(label, lat, lon, log=log),
                            INSTALLATION_ID, frame_ms=S.FRAME_MS, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
