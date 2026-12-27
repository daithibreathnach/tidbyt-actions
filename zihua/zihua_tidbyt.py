#!/usr/bin/env python3
"""
Zihuatanejo (Mexico) Tidbyt display -- slot `zihua`.

Scene 1: the beach as it is right now: real sun or moon, cloud and rain, temperature. The man
sanding an old boat is waiting for a friend from Shawshank.
Scene 2: the next three days' highs, and the sea temperature.
Data: Open-Meteo forecast + marine (free, no key). Celsius.
"""
import datetime as dt
import json
import math
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import pixelfont as P, stage as S, tidbyt, weatherart as A, web  # noqa: E402

INSTALLATION_ID = "zihua"
LAT, LON = 17.64, -101.55
URL = (f"https://api.open-meteo.com/v1/forecast?latitude={LAT}&longitude={LON}"
       "&current=temperature_2m,weather_code,wind_speed_10m,cloud_cover"
       "&daily=temperature_2m_max,weather_code,sunrise,sunset&timezone=America/Mexico_City&forecast_days=3")
SEA = f"https://marine-api.open-meteo.com/v1/marine?latitude={LAT}&longitude={LON}&current=sea_surface_temperature"


def _get(url):
    with web.urlopen(urllib.request.Request(url, headers={"User-Agent": "tidbyt-actions"}), timeout=20) as r:
        return json.load(r)


def fetch():
    p = _get(URL)
    c, day = p["current"], p["daily"]
    now, rise, sset = (dt.datetime.fromisoformat(t) for t in (c["time"], day["sunrise"][0], day["sunset"][0]))
    try:
        sea = _get(SEA)["current"]["sea_surface_temperature"]
    except Exception:
        sea = None                                               # a nice extra; the card works without it
    return {"temp": c["temperature_2m"], "kind": A.kind(c.get("weather_code")), "wind": c.get("wind_speed_10m") or 0,
            "cloud": c.get("cloud_cover") or 0, "light": A.daylight(now, rise, sset), "up": rise <= now <= sset,
            "day": max(0, min(1, (now - rise) / (sset - rise))), "snowy": False, "sea": sea,
            "days": [(dt.date.fromisoformat(t), hi, A.kind(k)) for t, hi, k in
                     zip(day["time"], day["temperature_2m_max"], day["weather_code"]) if hi is not None]}


def _beach(d, w, h, f, s):
    L = s["light"]
    A.ridge(d, w, 18, [(4, 7, .35), (24, 4, .25)], A.mix((22, 34, 48), (52, 108, 78), L))
    A.water(d, w, 18, 25, f, L, (24, 138, 176))
    for x in range(w):                                           # surf running up the sand
        y = 25 + round(.9 * math.sin(x * .16 + f * .07) + .7 * math.sin(f * .09))
        d.line([x, y, x, 31], fill=A.mix((70, 62, 74), (236, 206, 142), L))
        d.point([(x, y)], fill=A.mix((120, 130, 160), (250, 252, 255), L))
    wood = A.mix((70, 46, 44), (170, 96, 58), L)                 # the old boat, and Andy with his sandpaper
    d.polygon([(34, 26), (50, 26), (47, 30), (37, 30)], fill=wood)
    d.line([33, 25, 51, 25], fill=A.mix(wood, (255, 255, 255), .3))
    rub = f // 5 % 3
    skin, shirt = A.mix((110, 80, 74), (220, 160, 120), L), A.mix((120, 130, 150), (244, 244, 240), L)
    d.rectangle([29, 21, 30, 22], fill=skin)
    d.rectangle([29, 23, 30, 26], fill=shirt)
    d.line([31, 24, 32 + rub, 24 + rub % 2], fill=skin)
    d.line([29, 27, 29, 29], fill=A.mix((40, 44, 70), (80, 100, 150), L))
    A.palm(d, 58, 30, 15, A.mix((20, 84, 58), (34, 146, 66), L), round(math.sin(f * .07) * 1.2))
    x = (f * .5) % 90 - 10                                       # a pelican on patrol
    if L > .1:
        y, w2 = 12 + math.sin(f * .08) * 1.5, 1 if f // 5 % 2 else -1
        d.point([(round(x), round(y)), (round(x + 1), round(y)), (round(x - 1), round(y - w2)), (round(x + 2), round(y - w2)), (round(x - 2), round(y - w2))],
                fill=A.mix((90, 90, 110), (70, 60, 60), L))


def scene_beach(s, n=100):
    out, t = [], f"{s['temp']:.0f}"
    for f in range(n):
        img, d = S.canvas()
        A.scene(d, 64, 32, f, s, _beach)
        S.outlined(d, 1, 0, "Zihua", (255, 214, 110))
        x = 63 - len(t) * 12 - 3
        P.big(d, x, 1, t, A.temp_colour(s["temp"]))
        P.degree(d, x + len(t) * 12, 1, A.temp_colour(s["temp"]))
        out.append(img)
    return out


def _icon(d, x, y, kind, f):
    if kind in ("CLEAR", "CLOUDY", "FOG"):
        A.sun(d, x, y, 3, f)
    if kind != "CLEAR":
        for dx, r in ((-3, 2), (0, 3), (3, 2)):
            d.ellipse([x + dx - r, y + 3 - r, x + dx + r, y + 3 + r // 2], fill=(206, 214, 226))
    if kind in ("RAIN", "STORM"):
        for i in range(3):
            q = (f // 3 + i * 2) % 4
            d.point([(x - 3 + i * 3, y + 5 + q)], fill=A.RAIN)
    if kind == "STORM" and f % 20 < 5:
        d.line([x, y + 4, x - 1, y + 6, x + 1, y + 6, x, y + 8], fill=(255, 240, 110))


def scene_days(s, n=80):
    out, sea = [], s["sea"]
    for f in range(n):
        img, d = S.canvas()
        flip = sea is not None and f >= n * .6                   # the day names give way to the sea
        for i, (day, hi, kind) in enumerate(s["days"][:3]):
            if f < i * 6:
                continue
            cx = 11 + i * 21
            _icon(d, cx, 6, kind, f)
            t = f"{hi:.0f}"
            x = cx - (len(t) * 6 + 3) // 2
            P.text(d, x, 15, t, A.temp_colour(hi))
            P.degree(d, x + len(t) * 6, 15, A.temp_colour(hi))
            if not flip:
                S.prose_c(d, 24, f"{day:%a}", S.DIM, cx - 11, cx + 11)
        if flip:
            t = f"Sea {sea:.0f}"
            w = P.prose_w(t)
            for x in range(64):
                y = 27 + round(1.2 * math.sin(x * .4 + f * .2))
                if not (64 - w) // 2 - 3 < x < (64 + w) // 2 + 6:
                    d.point([(x, y), (x, y + 1)], fill=(40, 150, 210))
            P.prose(d, (61 - w) // 2, 24, t, (120, 210, 255))
            P.degree(d, (61 - w) // 2 + w + 1, 24, (120, 210, 255))
        out.append(img)
    return out


def run_once(log=print):
    try:
        s = fetch()
    except Exception as e:
        log(f"  open-meteo unreachable ({e}) - skipping push")
        return 1
    log(f"zihua: now {s['temp']:.0f}C {s['kind'].lower()}, sea {s['sea']}C, highs "
        + ", ".join(f"{day:%a} {hi:.0f}C" for day, hi, _ in s["days"]))
    return tidbyt.show(S.join(scene_beach(s), scene_days(s)), INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
