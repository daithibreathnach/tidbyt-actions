#!/usr/bin/env python3
"""
Thor, the thunder god of the old Norse stories -- slot `thor`. Drawn from the myths, not from
any comic or film: red hair and beard, green tunic, belt of strength, iron gloves, and the
short-handled hammer Mjolnir in the shape of the Viking-age pendants.

  1. He throws the hammer at a frost giant; lightning strikes, the giant shatters, and the
     hammer flies back to his hand.
  2. He rides over the clouds in the chariot pulled by his two goats, with the number of days
     to Thursday, which is named after him ("Thor's day").
"""
import datetime as dt
import math
import os
import random
import sys
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import pixelfont as P, stage as S, tidbyt  # noqa: E402
from lib.weatherart import mix  # noqa: E402

INSTALLATION_ID = "thor"
SCENE_F = 91                                      # two scenes + a 6-frame slide = 9.4 s
THROW, HIT, CATCH = 14, 27, 48
BOLT, ICE = (190, 220, 255), (120, 190, 235)
COL = {"R": (176, 54, 20), "B": (226, 88, 30), "F": (236, 184, 146), "E": (20, 30, 50), "T": (52, 112, 62),
       "t": (32, 74, 44), "G": (238, 190, 70), "L": (104, 72, 46), "K": (168, 142, 108), "k": (70, 48, 34),
       "H": (168, 176, 192), "h": (104, 112, 130), "W": (126, 80, 44), "I": ICE, "i": (70, 130, 190),
       "w": (226, 246, 255), "e": (255, 90, 40), "g": (226, 222, 210), "d": (160, 154, 146), "n": (150, 120, 70)}
BODY = ("....RRRRR.....", "...RRRRRRR....", "..RRRRFFFF....", "..RRRFFFFFF...", "..RRRFFEFEF...", "..RRRFFFFFFF..",
        "..RRBBFFFFB...", "..RRBBBBBBB...", "...RBBBBBBB...", "..TTBBBBBBBT..", ".TTTTBBBBBTTT.", ".TTTTTBBBTTTT.",
        ".TTTTTTBTTTTT.", ".FFTTTTTTTTT..", ".FFTTTTTTTTT..", ".FFtTTTTTTTt..", ".hhGGGGGGGGG..", ".hhTTTTTTTTT..",
        "..TTtTTTTtTTT.", "...LLLL.LLLL..", "...LLLL.LLLL..", "...KKKK.KKKK..", "...kkkk.kkkkk.", "...kkkk.kkkkk.")
HAMMER = ("hHHHHHh", "HHHHHHH", "hHHHHHh", "..hHh..", "...W...", "...W...", "...W...")
GIANT = ("....w..w..w..", "...wIwwIwwI..", "...IIIIIIII..", "..IIIIIIIIIi.", "..IeeIIeeIIi.", "..IIeIIeIIIi.", "..IIIIIIIIii.",
         "..IiiiiiIIii.", "..IwiwiwIIi..", ".wIIIIIIIIii.", "wIIIIIIIIIIii", "IIIIIIIIIIIii", "IIiIIIIIIiIii", "IIiIIwIIIiIii",
         "IIiIIIIIIiIii", "wIiIIIIwIiiii", ".w.IIIIIIi.i.", "...IIIIIIii..", "...IIIiIIii..", "...IIi.IIii..", "...IIi.IIii..",
         "..wIIi.IIiii.")
GOAT = (".......nn....", "......n..ggn.", ".........gEgg", "g.ggggggggg.d", ".ggggggggg...", ".gggggggg....", "..gggdggg....")


def sprite(d, rows, x, y, only=None):
    for j, row in enumerate(rows):
        for i, c in enumerate(row):
            if c != ".":
                d.point([(x + i, y + j)], fill=only or COL[c])


def turned(rows, n):
    for _ in range(n % 4):
        rows = ["".join(r) for r in zip(*rows[::-1])]
    return rows


def bolt(d, x0, y0, x1, y1, seed, fade=1):
    """A forked lightning bolt."""
    r, pts = random.Random(seed), [(x0, y0)]
    for i in range(1, 6):
        pts.append((round(x0 + (x1 - x0) * i / 6 + r.randint(-3, 3)), round(y0 + (y1 - y0) * i / 6)))
    pts.append((x1, y1))
    bx, by = pts[3]
    d.line([(bx, by), (bx + r.choice((-5, 5)), by + 4), (bx + r.choice((-6, 6)), by + 7)], fill=mix((30, 40, 80), BOLT, .5 * fade))
    d.line([(x + 1, y) for x, y in pts], fill=mix((30, 40, 80), (110, 140, 255), fade))
    d.line(pts, fill=mix((60, 70, 110), (255, 255, 255), fade))


def storm(d, f, flash):
    for y in range(32):
        d.line([0, y, 63, y], fill=mix(mix((8, 10, 26), (30, 36, 66), y / 31), (150, 165, 215), flash))
    for i, (w, y) in enumerate(((17, 0), (23, 1), (19, 0), (26, 0))):
        x = (i * 21 + f // 6) % 88 - 24
        d.ellipse([x, y - 5, x + w, y + 3], fill=mix((44, 48, 72), (190, 200, 235), flash))


def thor(d, x, y, hand, hammer):
    sprite(d, BODY, x, y)
    sx, sy = x + 11, y + 11
    hx, hy = x + hand[0], y + hand[1]
    for o in (0, 1):
        d.line([sx + o, sy, hx + o, hy], fill=COL["F"])
        d.line([sx, sy + o, hx, hy + o], fill=COL["F"])
    d.rectangle([sx - 1, sy - 1, sx + 1, sy + 1], fill=COL["T"])
    if hammer:
        sprite(d, HAMMER, hx - 3, hy - 6)
    d.rectangle([hx, hy, hx + 1, hy + 1], fill=COL["h"])          # iron glove


def battle():
    r = random.Random(7)
    bits = [(i, j, c, r.uniform(-.2, 1.0), r.uniform(-1.5, .2)) for j, row in enumerate(GIANT) for i, c in enumerate(row) if c != "."]
    up, out_ = (14, 1), (19, 12)
    out = []
    for f in range(SCENE_F):
        img, d = S.canvas()
        flash = max(0, 1 - abs(f - HIT) / 4) * .8 + (.35 if f in (64, 65, 78) else 0)
        storm(d, f, flash)
        d.rectangle([0, 29, 63, 31], fill=(206, 222, 238))        # snow
        d.point([(x, 29) for x in range(0, 64) if x * 5 % 7 < 2], fill=(150, 172, 204))
        if f < HIT:
            sprite(d, GIANT, 49 + (f // 5 % 2 if f > 4 else 0), 8)
        else:
            t = f - HIT
            for i, j, c, vx, vy in bits:
                x, y = 49 + i + vx * t, 8 + j + vy * t + .09 * t * t
                if y < 29 and t < 40:
                    d.point([(round(x), round(y))], fill=COL[c] if t > 2 else (255, 255, 255))
        if HIT - 1 <= f < HIT + 9:
            bolt(d, 50, 0, 54, 18, f // 2, 1 - max(0, f - HIT) / 11)
        for i in range(12):                                       # falling snow
            d.point([((i * 23 + f // 3) % 64, (i * 11 + f // 2) % 29)], fill=(150, 165, 200))
        if f < THROW:
            k = S.ease(f / 8)
            hand, held = (round(17 - 3 * k), round(12 - 11 * k)), True
        elif f < CATCH:
            k = S.ease((f - THROW) / 4)
            hand, held = (round(up[0] + (out_[0] - up[0]) * k), round(up[1] + (out_[1] - up[1]) * k)), False
        else:
            k = S.ease((f - CATCH) / 10)
            hand, held = (round(out_[0] + (14 - out_[0]) * k), round(out_[1] + (1 - out_[1]) * k)), True
        if f > 60 and f // 3 % 3 != 2:                            # lightning leaps from the raised hammer
            bolt(d, 24, 4, (40, 57, 48, 60)[f // 9 % 4], 28, f // 3)
        thor(d, 5, 6, hand, held)
        if f > 60:
            d.point([(5 + hand[0] + q, 6 + hand[1] - 5 + w) for q, w in ((-4, 0), (4, 1), (0, -2), (-3, 3), (4, -2)) if (q + w + f) % 3], fill=BOLT)
        if THROW <= f < CATCH:                                    # out fast, back a little slower
            k = (f - THROW) / (HIT - THROW) if f < HIT else 1 - S.ease((f - HIT) / (CATCH - HIT))
            hx, hy = 22 + 30 * k, 14 - 4 * math.sin(k * math.pi)
            sprite(d, turned(HAMMER, f // 2), round(hx), round(hy))
        out.append(img)
    return out


def chariot(words):
    out = []
    for f in range(SCENE_F):
        img, d = S.canvas()
        for y in range(32):
            d.line([0, y, 63, y], fill=mix((14, 12, 40), (150, 70, 60), max(0, (y - 6) / 25)))
        for i in range(9):
            d.point([((i * 29 + 5) % 64, (i * 5) % 12)], fill=(150, 156, 190))
        x0 = round(-62 + 64 * S.ease(f / 30))
        bob = f // 4 % 2
        y = 13 - bob
        for lane, shift in ((1, 0), (0, 1)):                      # two goats, side by side
            gx, gy = x0 + 33 + 12 * lane, 17 + (bob if lane else 1 - bob)
            sprite(d, GOAT, gx, gy)
            k = (f // 3 + shift) % 2
            for lx, go in ((2, 1), (4, -1), (6, 1), (8, -1)):
                d.line([gx + lx, gy + 7, gx + lx + (go if k else 0), gy + 9], fill=COL["d"])
        d.line([x0 + 19, y + 9, x0 + 36, 21], fill=COL["W"])      # the shaft
        sprite(d, ("..RRR..", ".RRFFF.", ".RRFEF.", ".RBBBB.", "TTBBBTT", "TTTBTTT", "TTTTTT.", "GGGGGG."), x0 + 6, y - 2)
        d.line([x0 + 12, y + 2, x0 + 15, y + 1], fill=COL["F"])
        sprite(d, ("hHHHh", "HHHHH", "..W..", "..W.."), x0 + 13, y - 3)
        d.polygon([(x0 + 2, y + 4), (x0 + 3, y + 10), (x0 + 18, y + 10), (x0 + 19, y + 5), (x0 + 15, y + 6)], fill=(132, 84, 40), outline=COL["G"])
        d.ellipse([x0 + 5, 20, x0 + 13, 28], outline=COL["G"])
        a = f * .35
        for s in (0, math.pi / 2):
            d.line([round(x0 + 9 - 3 * math.cos(a + s)), round(24 - 3 * math.sin(a + s)),
                    round(x0 + 9 + 3 * math.cos(a + s)), round(24 + 3 * math.sin(a + s))], fill=COL["n"])
        for i in range(8):                                        # the clouds they ride on
            cx = (i * 13 - f) % 104 - 20
            d.ellipse([cx, 27 + i % 2, cx + 17, 37], fill=(150, 150, 184) if i % 2 else (186, 184, 212))
        if f % 30 in (9, 10):
            bolt(d, x0 + 8, 28, x0 + 2, 31, f)
        s = words[0] if f < 50 else words[1]
        S.outlined(d, (64 - P.prose_w(s)) // 2, 0, s, (255, 214, 90) if f < 50 else S.WHITE)
        out.append(img)
    return out


def message(today):
    n = (3 - today.weekday()) % 7
    return "Thor's day", "is today!" if n == 0 else "is tomorrow" if n == 1 else f"in {n} days"


def build(today):
    return S.join(battle(), chariot(message(today)))


def run_once(log=print):
    today = dt.datetime.now(ZoneInfo("America/Los_Angeles")).date()
    return tidbyt.show(build(today), INSTALLATION_ID, frame_ms=S.FRAME_MS, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
