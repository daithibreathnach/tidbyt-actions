#!/usr/bin/env python3
"""
Countdown to Niki's birthday -- slot `nikibday`.

  1. A cherry tree in its real season (snow, blossom, fruit, autumn leaves) with the
     days left. In the last week it becomes sleeps, with balloons.
  2. A birthday cake that bakes a little more every day of the year.
On the day: the finished cake, the cherry on top, and confetti.

The date is the NIKIBDAY secret (MM-DD). The day count is not logged: this repo is
public and the count alone would give the date away.
"""
import datetime as dt
import math
import os
import random
import sys
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import countdown, tidbyt  # noqa: E402
from lib.pixelfont import text, big  # noqa: E402
from lib.weatherart import mix  # noqa: E402

INSTALLATION_ID = "nikibday"
FRAME_MS = 50
TREE_F, CAKE_F, PARTY_F = 108, 76, 180

WHITE, DIM = (240, 244, 250), (125, 135, 155)
PINK, HOT = (255, 170, 205), (255, 90, 150)
CHERRY, LEAF = (226, 24, 52), (52, 158, 70)
CONFETTI = [(255, 90, 150), (255, 206, 60), (90, 215, 240), (120, 225, 110), (190, 130, 255)]


def season(day):
    """What a cherry tree at Lake Chelan is doing on this date."""
    n = day.month * 100 + day.day
    return ("snow" if n >= 1120 or n < 315 else "bud" if n < 410 else "blossom" if n < 510 else "leaf" if n < 610
            else "cherry" if n < 805 else "leaf" if n < 1001 else "autumn")


def tree(d, f, kind):
    sky0, sky1 = {"snow": ((16, 24, 56), (62, 78, 118)), "autumn": ((56, 40, 70), (190, 116, 78))}.get(kind, ((26, 86, 160), (120, 184, 224)))
    for y in range(32):
        d.line([0, y, 25, y], fill=mix(sky0, sky1, y / 31))
    ground = {"snow": (226, 234, 246), "autumn": (142, 112, 58)}.get(kind, (62, 134, 62))
    d.ellipse([-10, 26, 36, 44], fill=ground)
    bark = (112, 72, 50) if kind != "snow" else (132, 92, 72)
    d.rectangle([12, 18, 13, 28], fill=bark)
    d.point([(11, 28), (14, 28)], fill=bark)
    sway = math.sin(f * .07) * .6
    limbs = [((12, 20), (5, 12)), ((13, 19), (20, 11)), ((12, 18), (12, 6)), ((8, 15), (4, 16)), ((17, 14), (22, 16)), ((12, 11), (8, 6)), ((13, 11), (17, 5))]
    for (x0, y0), (x1, y1) in limbs:
        d.line([x0, y0, x1 + sway, y1], fill=bark)
        if kind == "snow":
            d.point([(round(x1 + sway), y1 - 1), (round((x0 + x1) / 2 + sway), (y0 + y1) // 2 - 1)], fill=WHITE)
    rng = random.Random(11)
    tufts = [(5, 12, 4), (12, 7, 5), (19, 11, 4), (8, 8, 4), (17, 7, 4), (12, 13, 4), (4, 16, 2), (21, 15, 2)]
    if kind not in ("snow", "bud"):
        base = {"blossom": PINK, "autumn": (232, 122, 36)}.get(kind, LEAF)
        for x, y, r in tufts:
            d.ellipse([x - r + sway, y - r, x + r + sway, y + r], fill=mix(base, (20, 30, 40), .25))
        for x, y, r in tufts:
            for _ in range(r * 5):
                a, q = rng.random() * 6.3, rng.random() * r
                d.point([(round(x + math.cos(a) * q + sway), round(y + math.sin(a) * q))], fill=mix(base, WHITE, rng.random() * .5))
    if kind == "bud":
        for x, y, r in tufts:
            d.point([(round(x + sway), y), (round(x + sway) + 1, y - 2)], fill=HOT)
    if kind == "cherry":
        for i, (x, y) in enumerate([(4, 13), (8, 10), (11, 6), (15, 10), (18, 13), (20, 9), (12, 14), (7, 6), (16, 5)]):
            x = round(x + sway)
            d.rectangle([x, y, x + 1, y + 1], fill=CHERRY)
            if (f // 5 + i) % 9 == 0:
                d.point([(x, y)], fill=WHITE)
    fall = {"snow": WHITE, "blossom": PINK, "autumn": (240, 150, 50)}.get(kind)
    if fall:
        for i in range(16 if kind == "snow" else 9):
            x, y, v = rng.random() * 26, rng.random() * 30, .16 + rng.random() * .2
            d.point([(int((x + math.sin(f * .08 + i) * 2) % 26), int((y + f * v) % 30))], fill=fall)


def tree_frames(days, today):
    kind, last_week = season(today), days <= 7
    unit = ("SLEEP" if days == 1 else "SLEEPS") if last_week else "DAYS"
    out = []
    for f in range(TREE_F):
        img = Image.new("RGB", (tidbyt.W, tidbyt.H))
        d = ImageDraw.Draw(img)
        tree(d, f, kind)
        d.rectangle([26, 0, 63, 31], fill=(0, 0, 0))
        if last_week:
            for i, x in enumerate((29, 59, 34, 54)):
                y = 34 - (f * .5 + i * 11) % 44
                d.line([x + 1, y + 4, x + 1, y + 8], fill=DIM)
                d.ellipse([x - 1, y - 1, x + 3, y + 4], fill=CONFETTI[i])
            d.rectangle([26, 0, 63, 7], fill=(0, 0, 0))              # keep the words clear
            d.rectangle([26, 24, 63, 31], fill=(0, 0, 0))
        n = str(days + max(0, 14 - f // 2) if days > 14 else days)   # the count ticks down to today
        big(d, 27 + (37 - len(n) * 12 + 2) // 2, 9, n, WHITE)
        text(d, 33, 0, "NIKI", HOT)
        text(d, 27 + (37 - len(unit) * 6 + 1) // 2, 25, unit, DIM if not last_week else CONFETTI[1])
        out.append(img)
    return out


# --- the cake --------------------------------------------------------------------
CAKE_TOP, CAKE_LOW = 11, 24


def _cake():
    """{(x, y): colour} of the finished cake, 30 wide, rows 11-24."""
    px = {}
    for y in range(CAKE_TOP, CAKE_LOW + 1):
        upper = y < 17
        x0, x1 = (23, 40) if upper else (18, 45)
        for x in range(x0, x1 + 1):
            row = y - (CAKE_TOP if upper else 17)
            drip = row < 2 or (row == 2 and x % 4 < 2)
            c = (255, 246, 236) if drip else (216, 150, 84) if row != 4 else CHERRY
            px[x, y] = mix(c, (60, 30, 30), .18) if x in (x0, x1) else c
    for x in range(15, 49):
        px[x, CAKE_LOW + 1] = (170, 180, 200)
    return px


CAKE = _cake()
CANDLES = (25, 29, 34, 38)


def candles(d, f, lit=True):
    for i, x in enumerate(CANDLES):
        d.line([x, 8, x, 10], fill=CONFETTI[i])
        if lit:
            d.point([(x, 7)], fill=(255, 240, 170))
            d.point([(x + (f // 4 + i) % 3 - 1, 6)], fill=(255, 170, 40))


def cake_frames(pct):
    order = sorted(CAKE, key=lambda p: (-p[1], p[0]))
    out = []
    for f in range(CAKE_F):
        img = Image.new("RGB", (tidbyt.W, tidbyt.H))
        d = ImageDraw.Draw(img)
        done = pct * min(1, (f + 1) / 40)
        n = round(done * len(order))
        for i, p in enumerate(order):
            edge = any((p[0] + a, p[1] + b) not in CAKE for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            if i < n:
                d.point([p], fill=CAKE[p])
            elif edge and (p[0] + p[1] + f // 5) % 2:
                d.point([p], fill=(92, 78, 112))                     # the cake still to come
        if 0 < n < len(order):
            x, y = order[n - 1]
            d.point([(x, y)], fill=WHITE)
            for i in range(3):
                k = (f + i * 5) % 14
                d.point([(20 + i * 10 + round(math.sin(k * .6)), y - 2 - k // 2)], fill=mix((210, 216, 230), (0, 0, 0), k / 14))
        text(d, 0, 0, "CAKE", HOT)
        lab = f"{int(done * 100)}%"
        text(d, 65 - len(lab) * 6, 0, lab, WHITE)
        d.rectangle([0, 28, 63, 31], outline=(96, 104, 126))
        d.rectangle([1, 29, 1 + round(61 * done), 30], fill=HOT)
        out.append(img)
    return out


def party_frames():
    rng = random.Random(8)
    bits = [(rng.random() * 64, rng.random() * 34, .3 + rng.random() * .4, rng.choice(CONFETTI)) for _ in range(34)]
    out = []
    for f in range(PARTY_F):
        img = Image.new("RGB", (tidbyt.W, tidbyt.H))
        d = ImageDraw.Draw(img)
        word = ("HAPPY", "BIRTHDAY", "NIKI!")[f // 30 % 3]
        for x, y, v, c in bits:
            d.point([(round(x + math.sin(f * .1 + y) * 1.5) % 64, int((y + f * v) % 32))], fill=c)
        for p, c in CAKE.items():
            d.point([p], fill=c)
        candles(d, f)
        y = min(9, -4 + f * .5)                                      # the cherry on top
        d.rectangle([31, y - 1, 32, y + 1], fill=CHERRY)
        d.point([(32, y - 2), (33, y - 3)], fill=LEAF)
        w = len(word) * 6 - 1
        d.rectangle([31 - w // 2 - 1, 24, 32 + w // 2 + 1, 31], fill=(0, 0, 0))
        text(d, 32 - w // 2 - w % 2, 25, word, CONFETTI[f // 6 % 5] if word == "NIKI!" else WHITE)
        out.append(img)
    return out


def build_frames(days, target):
    if days == 0:
        return party_frames()
    year = (target - target.replace(year=target.year - 1)).days
    return tree_frames(days, target - dt.timedelta(days=days)) + cake_frames(1 - days / year)


def run_once(log=print):
    mmdd = os.environ.get("NIKIBDAY")
    if not mmdd:
        log("  NIKIBDAY secret not set yet - skipping (set it to go live)")
        return 0
    fr = build_frames(*countdown._days_until(mmdd))
    log(f"nikibday: {len(fr)} frames")
    if os.environ.get("SAVE_PREVIEW"):
        fr[40].save("preview.png")
    # PIN_FOREGROUND=<device label> shows the card on that one display right now.
    pin = os.environ.get("PIN_FOREGROUND")
    opts = {"background": False, "only": pin} if pin else {}
    return tidbyt.push_frames(fr, INSTALLATION_ID, frame_ms=FRAME_MS, log=log, **opts)


if __name__ == "__main__":
    sys.exit(run_once())
