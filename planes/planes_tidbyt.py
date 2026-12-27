#!/usr/bin/env python3
"""
Planes overhead Tidbyt display -- slot `planes`. Each house sees its own sky.

Scene 1: a radar sweep with every aircraft within 56 km at its true bearing and distance.
Scene 2: the nearest one: flight, airline or type, height, distance and direction from the
house, flying the way it is really heading, climbing or descending.
Data: adsb.lol (free, no key). Metric throughout.
"""
import json
import math
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import pixelfont as P, stage as S, tidbyt, weatherart as A, web  # noqa: E402

INSTALLATION_ID = "planes"
API = "https://api.adsb.lol/v2/point/{lat}/{lon}/{nm}"
RADIUS_NM, KM_PER_NM, M_PER_FT = 30, 1.852, .3048
RADAR, YELLOW, SKYBLUE = (60, 230, 120), (255, 214, 60), (130, 200, 255)
AIRLINES = {"AAL": "American", "ASA": "Alaska", "UAL": "United", "DAL": "Delta", "SWA": "Southwest", "SKW": "SkyWest",
            "JBU": "JetBlue", "FFT": "Frontier", "NKS": "Spirit", "HAL": "Hawaiian", "ACA": "Air Canada", "WJA": "WestJet",
            "JZA": "Jazz", "QXE": "Horizon", "FDX": "FedEx", "UPS": "UPS", "GTI": "Atlas Air", "EJA": "NetJets", "LXJ": "Flexjet",
            "BAW": "British", "EIN": "Aer Lingus", "AFR": "Air France", "DLH": "Lufthansa", "KLM": "KLM", "QFA": "Qantas",
            "ANA": "ANA", "JAL": "Japan Air", "KAL": "Korean", "VOI": "Volaris", "AMX": "Aeromexico", "UAE": "Emirates",
            "AAY": "Allegiant", "MXY": "Breeze", "SCX": "Sun Country", "ENY": "Envoy"}
TYPES = {"B38M": "737 MAX 8", "B39M": "737 MAX 9", "B737": "737-700", "B738": "737-800", "B739": "737-900", "B752": "757-200",
         "B763": "767-300", "B772": "777-200", "B77W": "777-300", "B788": "787-8", "B789": "787-9", "B78X": "787-10", "A319": "Airbus 319",
         "A320": "Airbus 320", "A321": "Airbus 321", "A20N": "A320neo", "A21N": "A321neo", "A332": "Airbus 330", "A333": "Airbus 330",
         "A359": "Airbus 350", "A388": "Airbus 380", "BCS3": "A220-300", "BCS1": "A220-100", "E75L": "Embraer 175", "E75S": "Embraer 175",
         "CRJ2": "CRJ-200", "CRJ7": "CRJ-700", "CRJ9": "CRJ-900", "C172": "Cessna 172", "C182": "Cessna 182", "PC12": "Pilatus 12",
         "GLEX": "Global Exp", "GLF6": "Gulf G650", "GLF5": "Gulf G550", "GLF4": "Gulf G450", "C17": "C-17"}


def compass(b):
    return "" if b is None else ("N", "NE", "E", "SE", "S", "SW", "W", "NW")[int((float(b) % 360) / 45 + .5) % 8]


def fetch(lat, lon):
    """Airborne aircraft within range, nearest first."""
    req = urllib.request.Request(API.format(lat=lat, lon=lon, nm=RADIUS_NM), headers={"User-Agent": "planes-tidbyt/2.0"})
    with web.urlopen(req, timeout=20) as r:
        data = json.load(r)
    up = [a for a in data.get("ac") or [] if str(a.get("alt_baro")).lower() != "ground" and a.get("dst") is not None]
    return sorted(up, key=lambda a: a["dst"])


def height(alt):
    try:
        m = float(alt) * M_PER_FT
    except (TypeError, ValueError):
        return None
    return f"{m / 1000:.1f} km" if m >= 1000 else f"{max(0, m):.0f} m"


def _name(ac):
    return (ac.get("flight") or ac.get("r") or "?").strip() or "?"


def scene_radar(planes, n):
    cx, cy, R, out = 14, 16, 14, []
    pos = []
    for a in planes[:24]:
        r = min(R - 1, float(a["dst"]) / RADIUS_NM * R)
        t = math.radians(float(a.get("dir") or 0))
        pos.append((round(cx + math.sin(t) * r), round(cy - math.cos(t) * r), math.degrees(t) % 360))
    for f in range(n):
        img, d = S.canvas()
        d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=(3, 20, 12), outline=(24, 96, 54))
        ang = f * 6 % 360
        for i in range(40):                                      # the fading tail of the sweep
            t = math.radians(ang - i)
            d.line([cx, cy, cx + math.sin(t) * (R - 1), cy - math.cos(t) * (R - 1)], fill=A.mix((40, 170, 86), (3, 20, 12), .25 + i / 53))
        d.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], outline=(20, 74, 44))
        d.line([cx, cy - R + 1, cx, cy + R - 1], fill=(18, 62, 38))
        d.line([cx - R + 1, cy, cx + R - 1, cy], fill=(18, 62, 38))
        d.point([(cx, cy)], fill=(255, 255, 255))
        for i, (x, y, t) in reversed(list(enumerate(pos))):
            if f * 6 < 360 and ang < t:
                continue                                         # not found until the beam passes
            fade = ((ang - t) % 360) / 360
            c = YELLOW if i == 0 else A.mix((190, 255, 210), (40, 130, 74), fade)
            d.rectangle([x, y, x + 1, y + 1], fill=c)
            if i == 0 and f % 20 < 10:
                d.point([(x - 1, y - 1), (x + 2, y - 1), (x - 1, y + 2), (x + 2, y + 2)], fill=YELLOW)
        seen = sum(1 for p in pos if f * 6 >= 360 or ang >= p[2])
        s = str(len(planes) if seen == len(pos) else seen)
        P.big(d, 48 - 6 * len(s) + 1, 2, s, S.WHITE)
        S.prose_c(d, 18, "planes" if len(planes) != 1 else "plane", S.DIM, 31, 64)
        S.prose_c(d, 25, "56 km", RADAR, 31, 64)
        out.append(img)
    return out


def _jet(d, x, y, left, tilt, f):
    """17 px airliner seen from the side."""
    m = -1 if left else 1
    pt = lambda a, b: (round(x + m * a), round(y + b - tilt * a / 8))
    for a in range(-8, 8):
        d.line([pt(a, -1 if a < 6 else 0), pt(a, 1)], fill=(236, 240, 246))
    d.point([pt(8, 1), pt(8, 0)], fill=(236, 240, 246))
    for a in range(-6, 6, 2):
        d.point([pt(a, 0)], fill=(70, 120, 180))
    for i in range(4):
        d.line([pt(-8 - i // 2, -2 - i), pt(-6 - i // 2, -2 - i)], fill=(255, 90, 80))
    for i in range(5):
        d.line([pt(1 - i, 1 + i // 2), pt(3 - i, 1 + i // 2)], fill=(170, 180, 196))
    if f % 16 < 3:
        d.point([pt(-9, 0)], fill=(255, 255, 255))
    if f % 16 in (8, 9, 10):
        d.point([pt(-2, 3)], fill=(255, 60, 60))


def scene_nearest(ac, n):
    call, code = _name(ac), (ac.get("t") or "").strip()
    line2 = [x for x in (AIRLINES.get(call[:3]) if call[3:4].isdigit() else None, TYPES.get(code, code)) if x]
    rate, track = ac.get("baro_rate") or 0, float(ac.get("track") or 90)
    left, tilt = 180 < track % 360 < 360, 2 if rate > 400 else -2 if rate < -400 else 0
    alt, km = height(ac.get("alt_baro")), float(ac["dst"]) * KM_PER_NM
    where, out = f"{km:.0f} km {compass(ac.get('dir'))}".strip(), []
    for f in range(n):
        img, d = S.canvas()
        for y in range(16):
            d.line([0, y, 63, y], fill=A.mix((6, 20, 54), (22, 70, 130), y / 16))
        for i, (y, v, w) in enumerate(((3, .5, 9), (11, .9, 13), (7, .3, 6))):   # cloud streaks going past
            x = (i * 29 + (f if left else -f) * v) % 84 - 14
            d.line([x, y, x + w, y], fill=(90, 130, 180))
        k = S.ease(f / 26)
        x = 50 + 24 * (1 - k) if left else 13 - 24 * (1 - k)
        y = 8 + math.sin(f * .12) * .8
        for i in range(12, 60):
            q = x + (i if left else -i)
            if 0 <= q < 64 and alt and "km" in alt:
                d.point([(round(q), round(y + 1 + tilt * i / 8))], fill=A.mix((200, 220, 240), (16, 54, 106), min(1, (i - 12) / 34)))
        _jet(d, x, y, left, tilt, f)
        cw = P.prose_w(call)
        S.outlined(d, 1 if left else 63 - cw, 1, call, YELLOW, (6, 20, 54)) if f > 10 else None
        s = line2[f * len(line2) // n] if line2 else ""
        S.prose_c(d, 17, s, SKYBLUE)
        if alt:
            s = alt
            col = S.WHITE
            if f >= n // 2:
                s = where
            S.prose_c(d, 25, s, col if f < n // 2 else YELLOW, 6 if tilt and f < n // 2 else 0)
            if tilt and f < n // 2:
                S.arrow(d, (70 - P.prose_w(s)) // 2 - 7, 27, tilt > 0, S.GREEN if tilt > 0 else S.AMBER)
        else:
            S.prose_c(d, 25, where, YELLOW)
        out.append(img)
    return out


def frames(planes):
    if planes:
        return S.join(scene_radar(planes, 76), scene_nearest(planes[0], 104))
    return scene_radar([], 120)


def run_once(log=print):
    def build(label, lat, lon):
        planes = fetch(lat, lon)
        if planes:
            a = planes[0]
            log(f"{label}: {len(planes)} up, nearest {_name(a)} {a.get('t') or ''} {height(a.get('alt_baro'))} "
                f"{float(a['dst']) * KM_PER_NM:.0f} km {compass(a.get('dir'))}")
        else:
            log(f"{label}: no traffic within {RADIUS_NM * KM_PER_NM:.0f} km")
        return frames(planes)
    return tidbyt.push_each(build, INSTALLATION_ID, frame_ms=S.FRAME_MS, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
