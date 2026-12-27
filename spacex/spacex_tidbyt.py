#!/usr/bin/env python3
"""
Next SpaceX launch Tidbyt display -- slot `spacex`.

A Falcon 9 on the pad with the countdown, then it goes: liftoff, and the mission name and local
time among the stars. "SEE IT" in green means it flies from California (Vandenberg), the only
launches you can see from Indian Wells; Florida and Texas ones are too far away.
Data: Launch Library 2 (thespacedevs), public, no key.
"""
import datetime as dt
import json
import math
import os
import random
import sys
import urllib.request
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import pixelfont as P, stage as S, tidbyt, weatherart as A, web  # noqa: E402

INSTALLATION_ID = "spacex"
URL = "https://ll.thespacedevs.com/2.2.0/launch/upcoming/?limit=10&lsp__id=121"   # SpaceX = provider 121
VISIBLE_LON = -115.0      # California pads sit west of -119, Texas ~-97, Florida ~-80
PACIFIC = ZoneInfo("America/Los_Angeles")
VAGUE = {"DAY", "MO", "M", "Q1", "Q2", "Q3", "Q4", "H1", "H2", "Y", "YR", "FY", "DEC"}   # no real clock time yet


def fetch_next(now=None):
    with web.urlopen(urllib.request.Request(URL, headers={"User-Agent": "tidbyt-actions"}), timeout=25) as r:
        return choose(json.load(r)["results"], now or dt.datetime.now(dt.timezone.utc))


def choose(results, now):
    for L in results:
        if not L.get("net"):
            continue
        t = dt.datetime.fromisoformat(L["net"].replace("Z", "+00:00"))
        if t > now:
            pad = L.get("pad") or {}
            try:
                lon = float(pad.get("longitude"))
            except (TypeError, ValueError):
                lon = 0.0
            place = (pad.get("location") or {}).get("name") or ""
            state = next((v for k, v in (("FL", "Florida"), ("TX", "Texas"), ("CA", "California")) if f", {k}," in place), None)
            prec = (L.get("net_precision") or {}).get("abbrev") or ""
            return {"t": t, "state": state or place.split(",")[0], "visible": lon < VISIBLE_LON, "site": place.split(",")[0],
                    "name": (L.get("name") or "").split("|")[-1].strip().replace("Starlink Group", "Starlink"),
                    "rocket": ((L.get("rocket") or {}).get("configuration") or {}).get("name") or "",
                    "vague": prec in VAGUE, "month": prec in VAGUE - {"DAY"}}
    return None


def countdown(secs):
    secs = max(0, secs)
    if secs < 3600:
        return f"{secs // 60}m"
    return f"{secs // 3600}h {secs % 3600 // 60}m" if secs < 86400 else f"{secs // 86400}d {secs % 86400 // 3600}h"


def _rocket(d, x, y, ship=False):
    """5 x 19 Falcon 9 (or a wider steel Starship)."""
    if ship:
        d.rectangle([x, y + 3, x + 4, y + 18], fill=(176, 184, 196))
        d.line([x, y + 3, x, y + 18], fill=(120, 128, 140))
        d.polygon([(x, y + 3), (x + 2, y), (x + 4, y + 3)], fill=(196, 204, 214))
        d.line([x, y + 9, x + 4, y + 9], fill=(80, 86, 98))
        d.point([(x - 1, y + 4), (x + 5, y + 4), (x - 1, y + 8), (x + 5, y + 8)], fill=(120, 128, 140))
        return
    d.rectangle([x + 1, y + 1, x + 3, y + 5], fill=(240, 242, 246))
    d.point([(x + 2, y), (x, y + 3), (x + 4, y + 3), (x, y + 4), (x + 4, y + 4)], fill=(240, 242, 246))
    d.rectangle([x + 1, y + 6, x + 3, y + 16], fill=(228, 230, 236))
    d.line([x + 1, y + 6, x + 1, y + 16], fill=(160, 166, 178))
    d.line([x + 1, y + 8, x + 3, y + 8], fill=(30, 32, 40))
    d.point([(x + 2, y + 11), (x + 2, y + 13)], fill=(60, 90, 160))
    d.point([(x, y + 17), (x + 4, y + 17), (x, y + 18), (x + 4, y + 18)], fill=(60, 62, 72))
    d.line([x + 1, y + 17, x + 3, y + 17], fill=(60, 62, 72))


def _flame(d, x, y, f, size):
    for i in range(size):
        w = max(0, 2 - i * 2 // size) + (f + i) % 2 * (i < size - 2)
        d.line([x + 2 - w, y + i, x + 2 + w, y + i], fill=A.mix((255, 250, 200), (255, 90, 20), i / size))


def _two(s):
    """Mission name on up to two lines."""
    lines = S.wrap(s, 50)
    return lines[:2] if all(P.prose_w(x) <= 50 for x in lines[:2]) else [s[:9]]


def frames(q, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    secs, local = int((q["t"] - now).total_seconds()), q["t"].astimezone(PACIFIC)
    light = .9 if 8 <= local.hour < 16 else .32 if local.hour in (6, 7, 16, 17, 18) else 0   # the sky it will fly in
    ship, rng = "Starship" in q["rocket"], random.Random(2)
    puffs = [(rng.random() * 6.3, .3 + rng.random() * .8, rng.randrange(3)) for _ in range(26)]
    accent = S.GREEN if q["visible"] else S.AMBER
    big = f"{secs // 86400}d" if q["vague"] and secs >= 86400 else countdown(secs)
    lines, clock = _two(q["name"]), f"{local.hour % 12 or 12}:{local:%M}{'am' if local.hour < 12 else 'pm'}"
    out = []
    for f in range(72):                                          # on the pad
        img, d = S.canvas()
        A.sky(d, 64, 29, light)
        A.stars(d, 46, 18, f, light, 12)
        d.rectangle([0, 29, 63, 31], fill=A.mix((26, 26, 34), (96, 90, 84), light))
        d.line([61, 7, 61, 29], fill=(150, 60, 60))
        for y in range(8, 29, 3):
            d.line([60, y, 62, y + 1], fill=(120, 50, 54))
        d.line([58, 14, 60, 14], fill=(150, 60, 60))
        _rocket(d, 53, 10, ship)
        for i in range(5):                                       # cold vapour drifting off
            a = (f * .16 + i * 2.3) % 9
            d.point([(round(52 - a), round(18 + i * 2 + a * .3))], fill=A.mix((220, 228, 240), (30, 40, 70), a / 9))
        S.outlined(d, 1, 1, "SpaceX", accent)
        S.outlined(d, 1, 11, "T-" + big, S.WHITE)
        tag = "SEE IT!" if q["visible"] else q["state"]
        while P.prose_w(tag) > 48:
            tag = tag.rsplit(" ", 1)[0] if " " in tag else tag[:-1]
        if not q["visible"] or f % 24 < 17:
            S.outlined(d, 1, 21, tag, accent)
        out.append(img)
    for f in range(52):                                          # liftoff
        img, d = S.canvas()
        shake = (f % 2 if f < 26 else 0)
        up = 34 * (max(0, f - 12) / 26) ** 2
        A.sky(d, 64, 32, light * (1 - S.ease((f - 12) / 34)))
        A.stars(d, 64, 26, f, light * (1 - S.ease((f - 12) / 34)), 22)
        ground = 29 + round(up * .5)
        if ground < 32:
            d.rectangle([0, ground, 63, 40], fill=A.mix((26, 26, 34), (96, 90, 84), light))
        y = 10 - round(up)
        for ang, v, tone in puffs:
            r = min(f, 34) * v * .8
            px, py = 55 + math.cos(ang) * r * 1.4, ground - 1 - abs(math.sin(ang)) * r * .35
            q2 = 1.2 + min(f, 30) * .08
            if f < 46:
                c = A.mix((250, 200, 140) if f < 20 else (190, 194, 206), (40, 42, 60), f / 46)
                d.ellipse([px - q2, py - q2, px + q2, py + q2], fill=c)
        if y > -34:
            _flame(d, 53 + shake, y + 19, f, 5 + min(9, f // 3))
            _rocket(d, 53 + shake, y, ship)
        if f < 34:
            S.outlined(d, 1, 1, "SpaceX", accent)
            S.outlined(d, 1, 11, "Liftoff", S.WHITE if f % 8 < 5 else (255, 190, 90))
        out.append(img)
    for f in range(56):                                          # among the stars
        img, d = S.canvas((2, 3, 12))
        A.stars(d, 64, 32, f, 0, 26)
        for x in range(64):                                      # the limb of the Earth
            y = 30 - round(3 * math.sin(math.pi * (x + 6) / 76))
            d.line([x, y, x, 31], fill=(24, 74, 150))
            d.point([(x, y)], fill=(130, 200, 255))
        x = round(-6 + 74 * f / 56)
        y = round(26 - 6 * math.sin(math.pi * f / 56))
        d.line([x - 5, y + 1, x - 1, y], fill=(255, 160, 60))
        d.rectangle([x, y - 1, x + 3, y], fill=(245, 246, 250))
        for i, s in enumerate(lines):
            if f > i * 5:
                S.outlined(d, 1, 1 + i * 8, s, S.WHITE, (2, 3, 12))
        when = (f"{local:%b} ?" if q["month"] else f"{local.day} {local:%b}" if q["vague"] or secs > 6 * 86400 else f"{local:%a} {clock}")
        S.outlined(d, (65 - P.prose_w(when)) // 2, 1 + len(lines) * 8, when, accent, (2, 3, 12))
        out.append(img)
    return out


def run_once(log=print):
    try:
        q = fetch_next()
    except Exception as e:
        log(f"  Launch Library unreachable ({e}) - skipping push")
        return 1
    if not q:
        log("  no upcoming SpaceX launch found - skipping push")
        return 1
    log(f"spacex: {q['t'].isoformat()} site={q['site']!r} visible_IW={q['visible']} ({q['name']})")
    return tidbyt.show(frames(q), INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
