#!/usr/bin/env python3
"""
Fire Watch Tidbyt Display -- one-shot (GitHub Actions) edition.
Nearest active wildfire (distance + compass bearing to the house), current US AQI,
and the nearest fire's containment. Pushes a 64x32 frame to both Tidbyt devices.

Data (all free, no API keys):
- Fires: NIFC/WFIGS Interagency Perimeters (same feed as the wildfire map),
  ArcGIS query with returnCentroid so we get a point per fire.
- AQI + wind: Open-Meteo air-quality + forecast APIs.

Migrated from the NAS loop version: no --loop/guard (cron is the loop), and the
per-device push tokens come from ENVIRONMENT VARIABLES (GitHub Secrets), never
from source. Stateless -- nothing cached between runs.

  python firewatch_tidbyt.py --demo     # render + push a demo frame
  python firewatch_tidbyt.py            # one live push
"""

import os
import sys
import json
import base64
import math
import urllib.request
import urllib.parse
from io import BytesIO
from datetime import datetime
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import web  # noqa: E402

# ── Config ────────────────────────────────────────────────────
# (device_id, token_env, label) -- device_id is not secret; the push token is
# read from the named env var. A device with no token set is skipped.
DEVICES = [
    ("motherly-merciful-ultimate-fulmar-362", "TIDBYT_TOKEN_IW", "Indian Wells"),
    ("unstintingly-blameless-optimistic-takin-59a", "TIDBYT_TOKEN_MANSON", "Manson"),
]

# House reference point (Manson, WA town center — set to your exact coords).
HOME_LAT, HOME_LON = 47.89, -120.16
SEARCH_DEG        = 6            # how far out (deg lat/lon) to look for fires
PUSH_INTERVAL_SEC = 600          # 10 min; fire/AQI data changes slowly, and this
                                 # stays inside watchdog.ps1's 14-min staleness window
INSTALLATION_ID   = "firewatch"
W, H = 64, 32
UA = {"User-Agent": "firewatch-tidbyt/1.0"}

PERIMETERS_URL = ("https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/"
                  "WFIGS_Interagency_Perimeters_Current/FeatureServer/0/query")

# Palette
WHITE  = (235, 238, 244)
GREY   = (120, 128, 140)
AMBER  = (255, 150, 40)
GREEN  = (52, 211, 153)
RED    = (244, 63, 94)
ORANGE = (255, 120, 30)
YELLOW = (255, 214, 10)

COMPASS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


_BOLD_PATHS = ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
               "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
               "C:/Windows/Fonts/consolab.ttf", "C:/Windows/Fonts/arialbd.ttf",
               "C:/Windows/Fonts/consola.ttf")
_font_cache = {}


def bfont(size):
    if size not in _font_cache:
        f = None
        for p in _BOLD_PATHS:
            try:
                f = ImageFont.truetype(p, size); break
            except Exception:
                continue
        _font_cache[size] = f or ImageFont.load_default()
    return _font_cache[size]


def fit_text(draw, text, max_w, sizes):
    """Largest size that fits max_w. If even the smallest doesn't, trim the text
    until it does — never let it run off the panel."""
    for sz in sizes:
        f = bfont(sz)
        if draw.textlength(text, font=f) <= max_w:
            return f, text
    f = bfont(sizes[-1])
    trimmed = text
    while len(trimmed) > 1 and draw.textlength(trimmed, font=f) > max_w:
        trimmed = trimmed[:-1]
    # Don't leave a half-word ("CEDAR CREEK CO") — fall back to the last whole one.
    if trimmed != text and " " in trimmed.strip():
        trimmed = trimmed.rstrip()[:trimmed.rstrip().rfind(" ")]
    return f, trimmed.strip()


def band_text(draw, text, font, top, h, fill, x=None, right=None):
    """Draw text with its ink box vertically centred in the band [top, top+h),
    so rows stay put regardless of font size or ascenders/descenders.
    Anchor with x (left) or right (right edge). Returns (left, right) of the ink."""
    bb = draw.textbbox((0, 0), text, font=font)
    w = bb[2] - bb[0]
    if x is None:
        x = right - w
    draw.text((x - bb[0], top + (h - (bb[3] - bb[1])) // 2 - bb[1]), text, font=font, fill=fill)
    return x, x + w


def _get_json(url):
    with web.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.loads(r.read().decode())


def _haversine(la1, lo1, la2, lo2):
    R = 3958.8
    p1, p2 = math.radians(la1), math.radians(la2)
    dp, dl = math.radians(la2 - la1), math.radians(lo2 - lo1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def _bearing(la1, lo1, la2, lo2):
    p1, p2 = math.radians(la1), math.radians(la2)
    dl = math.radians(lo2 - lo1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(x, y)) + 360) % 360


def nearest_fire():
    params = {
        "where": "1=1",
        "geometry": f"{HOME_LON-SEARCH_DEG},{HOME_LAT-SEARCH_DEG},"
                    f"{HOME_LON+SEARCH_DEG},{HOME_LAT+SEARCH_DEG}",
        "geometryType": "esriGeometryEnvelope", "inSR": "4326",
        "spatialRel": "esriSpatialRelIntersects",
        "outFields": "poly_IncidentName,attr_IncidentName,poly_GISAcres,"
                     "attr_CalculatedAcres,attr_PercentContained",
        "returnCentroid": "true", "returnGeometry": "false", "outSR": "4326", "f": "json",
    }
    d = _get_json(PERIMETERS_URL + "?" + urllib.parse.urlencode(params))
    if d.get("error"):
        # e.g. 429 rate limit — raise so we skip the push and keep the last good
        # frame, rather than falsely rendering "NO FIRES".
        raise RuntimeError(f"fire feed error: {d['error'].get('message')}")
    best = None
    for f in d.get("features", []):
        a = f.get("attributes", {})
        c = f.get("centroid") or {}
        if c.get("x") is None or c.get("y") is None:
            continue
        dist = _haversine(HOME_LAT, HOME_LON, c["y"], c["x"])
        if best is None or dist < best["dist"]:
            best = {
                "name": (a.get("poly_IncidentName") or a.get("attr_IncidentName")
                         or "Unnamed").strip(),
                "dist": dist,
                "bearing": _bearing(HOME_LAT, HOME_LON, c["y"], c["x"]),
                "acres": a.get("poly_GISAcres") or a.get("attr_CalculatedAcres") or 0,
                "contained": a.get("attr_PercentContained"),
            }
    return best


def get_data():
    fire = nearest_fire()
    aqi = wind_dir = None
    try:
        aq = _get_json(f"https://air-quality-api.open-meteo.com/v1/air-quality"
                       f"?latitude={HOME_LAT}&longitude={HOME_LON}&current=us_aqi")
        aqi = (aq.get("current") or {}).get("us_aqi")
    except Exception:
        pass
    try:
        wx = _get_json(f"https://api.open-meteo.com/v1/forecast"
                       f"?latitude={HOME_LAT}&longitude={HOME_LON}&current=wind_direction_10m")
        wind_dir = (wx.get("current") or {}).get("wind_direction_10m")
    except Exception:
        pass
    return {"fire": fire, "aqi": aqi, "wind_dir": wind_dir}


def dist_color(mi):
    if mi is None:  return GREEN
    if mi < 15:     return RED
    if mi < 40:     return ORANGE
    if mi < 100:    return AMBER
    return GREEN


def aqi_color(v):
    if v is None:   return GREY
    if v <= 50:     return GREEN
    if v <= 100:    return YELLOW
    if v <= 150:    return ORANGE
    if v <= 200:    return RED
    if v <= 300:    return (168, 80, 220)     # purple
    return (150, 40, 60)                      # maroon


def _flame(draw, x, y, col):
    # tiny 5x7 flame
    draw.polygon([(x+2, y), (x+4, y+3), (x+3, y+3), (x+4, y+6),
                  (x, y+6), (x+1, y+4), (x, y+4), (x+2, y+2)], fill=col)


def _compass(bearing):
    return COMPASS[round((bearing or 0) / 45) % 8] if bearing is not None else "?"


def ink_w(draw, text, font):
    bb = draw.textbbox((0, 0), text, font=font)
    return bb[2] - bb[0]


# Three fixed horizontal bands. Everything is centred inside its band, so rows
# never drift with font size and nothing can spill past y=31.
NAME_BAND = (0, 9)     # fire name + flame
DIST_BAND = (9, 13)    # the hero: distance + compass
BOT_BAND  = (22, 10)   # AQI + containment


def render(data):
    img = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    fire = data.get("fire")

    if not fire:
        f, t = fit_text(d, "NO FIRES", W - 2, (12, 11, 10))
        band_text(d, t, f, 0, 13, GREEN, x=(W - ink_w(d, t, f)) // 2)
        sf = bfont(8)
        band_text(d, "in range", sf, 13, 9, GREY, x=(W - ink_w(d, "in range", sf)) // 2)
        _bottom_row(d, data.get("aqi"), None)
        return img

    mi = fire["dist"]
    dcol = dist_color(mi)

    # ── Band 1: fire name (amber) with a small flame ─────────────────────
    top, h = NAME_BAND
    _flame(d, 1, top + 1, dcol)
    nf, name = fit_text(d, fire["name"].upper(), W - 10, (11, 10, 9, 8, 7))
    band_text(d, name, nf, top, h, AMBER, x=8)

    # ── Band 2: BIG distance + compass (the hero) ────────────────────────
    top, h = DIST_BAND
    comp_x, _ = band_text(d, _compass(fire["bearing"]), bfont(12), top, h, WHITE, right=W - 1)
    mi_str = f"{mi:.0f}mi" if mi >= 10 else f"{mi:.1f}mi"
    mf, mi_str = fit_text(d, mi_str, comp_x - 3, (15, 14, 13, 12, 11))
    band_text(d, mi_str, mf, top, h, dcol, x=1)

    # ── Band 3: AQI (left) + containment (right) ─────────────────────────
    _bottom_row(d, data.get("aqi"), fire["contained"])
    return img


def _bottom_row(d, aqi, pct):
    top, h = BOT_BAND
    _, x = band_text(d, "AQI", bfont(7), top, h, GREY, x=1)
    if aqi is not None:
        _, x = band_text(d, str(int(aqi)), bfont(9), top, h, aqi_color(aqi), x=x + 2)
    if pct is None:
        return
    ps = f"{int(pct)}%"
    pcol = RED if pct < 25 else (ORANGE if pct < 75 else GREEN)
    # Right-align containment, shrinking to keep a clear gap from the AQI block.
    # If even the smallest won't clear it, drop it rather than collide.
    for sz in (9, 8, 7):
        f = bfont(sz)
        if W - 1 - ink_w(d, ps, f) >= x + 3:
            band_text(d, ps, f, top, h, pcol, right=W - 1)
            return


def demo_state():
    return {"fire": {"name": "Little Giant", "dist": 29.1, "bearing": 270,
                     "acres": 22296, "contained": 0},
            "aqi": 219, "wind_dir": 188}


def push(img, background=True):
    buf = BytesIO()
    img.save(buf, format="WebP", lossless=True)
    image_b64 = base64.b64encode(buf.getvalue()).decode()
    payload = json.dumps({"image": image_b64, "installationID": INSTALLATION_ID,
                          "background": background}).encode()
    results = []
    for device_id, token_env, label in DEVICES:
        api_key = os.environ.get(token_env)
        if not api_key:
            results.append((label, None, f"no {token_env} set - skipping"))
            continue
        try:
            req = urllib.request.Request(
                f"https://api.tidbyt.com/v0/devices/{device_id}/push",
                data=payload, method="POST",
                headers={"Authorization": f"Bearer {api_key}",
                         "Content-Type": "application/json"})
            with web.urlopen(req, timeout=15) as r:
                results.append((label, r.status, None))
        except Exception as e:
            results.append((label, None, str(e)))
    return results


def run_once(log=print, demo=False):
    try:
        data = demo_state() if demo else get_data()
    except Exception as e:
        log(f"  data unavailable ({e}) — skipping push")
        return 1
    img = render(data)
    if os.environ.get("SAVE_PREVIEW"):
        img.save(str(Path(__file__).parent / "preview.png"))
    fire = data.get("fire")
    if fire:
        log(f"[{datetime.now():%H:%M:%S}] nearest: {fire['name']} "
            f"{fire['dist']:.1f}mi {_compass(fire['bearing'])} "
            f"{fire['contained']}%c | AQI {data.get('aqi')}")
    else:
        log(f"[{datetime.now():%H:%M:%S}] no fires in range | AQI {data.get('aqi')}")
    results = push(img)
    for label, status, err in results:
        log(f"  {label} -> {'HTTP ' + str(status) if not err else 'ERROR: ' + err}")
    active = [r for r in results if not (r[2] and r[2].endswith("skipping"))]
    if not active:
        log("No devices configured (set TIDBYT_TOKEN_IW and/or TIDBYT_TOKEN_MANSON).")
        return 1
    return 1 if any(r[2] and not r[2].endswith("skipping") for r in results) else 0


if __name__ == "__main__":
    sys.exit(run_once(demo="--demo" in sys.argv))
