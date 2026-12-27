#!/usr/bin/env python3
"""
Fire Watch Tidbyt display (Manson) -- slot `firewatch`.

Scene 1: the nearest wildfire on the current map, with its distance and direction: a forest
burning as hard as it is close and uncontained, or just a wisp of smoke when it is 100 %
contained. A red flashing frame means an uncontained fire within 25 km.
Scene 2: containment ring and size, then the air quality (US AQI) on its colour scale.
Data (free, no key): NIFC/WFIGS perimeters, Open-Meteo air quality + wind. Metric throughout.
"""
import json
import math
import os
import random
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import pixelfont as P, stage as S, tidbyt, weatherart as A, web  # noqa: E402

INSTALLATION_ID = "firewatch"
HOME_LAT, HOME_LON = 47.89, -120.16      # Manson town centre
SEARCH_DEG = 6                           # how far out (deg lat/lon) to look for fires
HECTARES = .404686                       # per acre
UA = {"User-Agent": "firewatch-tidbyt/2.0"}
PERIMETERS_URL = ("https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/"
                  "WFIGS_Interagency_Perimeters_Current/FeatureServer/0/query")


def _get_json(url):
    with web.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.loads(r.read().decode())


def _haversine(la1, lo1, la2, lo2):
    R = 6371.0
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


def dist_color(km):
    return S.RED if km < 25 else (255, 128, 36) if km < 65 else S.AMBER if km < 160 else S.GREEN


AQI = [(50, "Good", (60, 214, 120)), (100, "Moderate", (250, 214, 50)), (150, "Sensitive", (255, 140, 40)),
       (200, "Unhealthy", (255, 66, 66)), (300, "Very bad", (180, 90, 230)), (9999, "Hazard", (170, 40, 70))]


def aqi_band(v):
    return next((word, col) for top, word, col in AQI if v <= top)


def compass(deg):
    return ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][round(deg / 45) % 8]


def heat(fire):
    """0 = out, 1 = close and uncontained. What the picture burns with."""
    if (fire["contained"] or 0) >= 100:
        return 0
    return max(.25, 1 - fire["dist"] / 220) * (1 - .6 * (fire["contained"] or 0) / 100)


def _forest(d, f, h, wind):
    glow = h * (.85 + .15 * math.sin(f * .5))
    for y in range(15, 32):
        d.line([0, y, 63, y], fill=A.mix((5, 8, 20), (170, 54, 14), glow * (y - 15) / 17))
    A.stars(d, 64, 14, f, 0, 8 if h else 14)
    rng = random.Random(11)
    if h:
        for x in range(64):                                      # the fire line behind the trees
            top = h * 12 * (.45 + .3 * math.sin(x * .5 + f * .23) + .25 * math.sin(x * 1.3 - f * .41))
            for i in range(max(1, round(top))):
                d.point([(x, 30 - i)], fill=A.mix((255, 240, 150), (235, 60, 16), i / max(1, top)))
        for i in range(round(12 * h)):                           # sparks on the wind
            a, v = rng.random() * 40, .3 + rng.random() * .4
            t = (a + f * v) % 26
            d.point([(round((rng.randrange(64) + t * wind) % 64), round(27 - t))], fill=A.mix((255, 210, 90), (90, 24, 10), t / 26))
    for i in range(9):
        x, q = i * 8 + rng.randrange(-1, 3), rng.randrange(6, 11)
        A.pine(d, x, 31, q, A.mix((10, 34, 28), (26, 14, 12), min(1, h * 1.4)), False)
    if not h:                                                    # a last wisp of smoke
        for i in range(16):
            y = 20 - i
            d.point([(round(47 + math.sin(i * .5 - f * .12) * (1 + i * .15) + i * wind * .5), y)], fill=A.mix((150, 154, 164), (14, 18, 32), i / 16))


def scene_fire(data, n=96):
    fire, out = data["fire"], []
    wd = data.get("wind_dir")                                    # where the wind comes from
    wind = 0 if wd is None else -math.sin(math.radians(wd)) * .8
    km, h = fire["dist"], heat(fire)
    col, out_now = dist_color(km), h == 0
    danger = km < 25 and not out_now
    name = P.plain(fire["name"]).upper()
    name = name if P.prose_w(name) <= 64 else fire["name"].title()
    w = P.prose_w(name)
    where = f"{km:.0f}" if km >= 10 else f"{km:.1f}"
    for f in range(n):
        img, d = S.canvas((5, 8, 20))
        _forest(d, f, h, wind)
        x = (64 - w) // 2 if w <= 64 else 1 - round((w - 61) * S.ease((f - 20) / 50))
        S.outlined(d, x, 1, name, S.AMBER if not out_now else (190, 196, 210), (5, 8, 20))
        tail = f"km {compass(fire['bearing'])}"
        x = (64 - len(where) * 12 - 1 - P.prose_w(tail)) // 2
        P.big(d, x, 10, where, S.GREEN if out_now else col, (8, 6, 10))
        S.outlined(d, x + len(where) * 12 + 1, 17, tail, S.WHITE, (8, 6, 10))
        if danger and f % 16 < 9:
            d.rectangle([0, 0, 63, 31], outline=S.RED)
        out.append(img)
    return out


def scene_air(data, n=84):
    fire, aqi, out = data.get("fire"), data.get("aqi"), []
    for f in range(n):
        img, d = S.canvas()
        if fire:
            pct = fire["contained"]
            k = S.ease(f / 28)
            for i in range(48):                                  # containment ring
                t = 2 * math.pi * i / 48
                on = pct is not None and i < 48 * pct / 100 * k
                for r in (6.2, 7.2):
                    d.point([(round(8 + math.sin(t) * r), round(8 - math.cos(t) * r))], fill=S.GREEN if on else (96, 30, 20))
            if pct is not None and pct >= 100:
                d.line([5, 8, 7, 10], fill=S.GREEN)
                d.line([7, 10, 11, 6], fill=S.GREEN)
            elif f % 6 < 3:
                d.polygon([(8, 4), (10, 8), (9, 11), (7, 11), (6, 8)], fill=(255, 150, 40))
            else:
                d.polygon([(7, 4), (10, 8), (9, 11), (7, 11), (5, 8)], fill=(255, 190, 60))
            s = "? held" if pct is None else f"{pct * k:.0f}% held"
            P.prose(d, min(19, 64 - P.prose_w(s)), 1, s, S.WHITE)
            ha = fire["acres"] * HECTARES
            P.prose(d, 19, 9, f"{ha:,.0f} ha" if ha < 99999 else f"{ha / 1000:.0f}k ha", S.DIM)
        else:
            S.prose_c(d, 5, "Air quality", S.WHITE)
        if aqi is not None:
            word, col = aqi_band(aqi)
            x = 0
            for i, (top, _, c) in enumerate(AQI):
                d.rectangle([i * 11, 19, i * 11 + 9, 20], fill=A.mix(c, (0, 0, 0), .15 if c == col else .65))
                lo = AQI[i - 1][0] if i else 0
                if c == col:
                    x = i * 11 + 9 * min(1, (aqi - lo) / (min(top, 500) - lo))
            x *= S.ease(f / 30)
            d.polygon([(x - 1, 17), (x + 1, 17), (x, 18)], fill=S.WHITE)
            s = f"Air {aqi:.0f} {word}"
            s = s if P.prose_w(s) <= 63 else f"{aqi:.0f} {word}"
            S.prose_c(d, 24, s, col)
        else:
            S.prose_c(d, 24, "Air ?", S.DIM)
        out.append(img)
    return out


def scene_none(data, n=80):
    out = []
    for f in range(n):
        img, d = S.canvas((5, 8, 20))
        _forest(d, f, 0, 0)
        A.moon(d, 55, 6, 4)
        S.outlined(d, 2, 2, "No fires", S.GREEN, (5, 8, 20))
        S.outlined(d, 2, 11, "in range", S.WHITE, (5, 8, 20))
        out.append(img)
    return out


def frames(data):
    return S.join(scene_fire(data) if data.get("fire") else scene_none(data), scene_air(data))


def run_once(log=print):
    try:
        data = get_data()
    except Exception as e:
        log(f"  data unavailable ({e}) - skipping push")
        return 1
    fire = data["fire"]
    log((f"nearest: {fire['name']} {fire['dist']:.0f} km {compass(fire['bearing'])} {fire['contained']}% contained"
         if fire else "no fires in range") + f" | AQI {data['aqi']}")
    return tidbyt.show(frames(data), INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
