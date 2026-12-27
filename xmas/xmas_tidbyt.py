#!/usr/bin/env python3
"""
Christmas countdown Tidbyt display -- slot `xmas`. A fixed public date, so no secret needed.

What Santa is up to depends on the calendar: on a beach until the end of September, packing the
sleigh in October and November, out on a test flight over the rooftops in December. The tree
gets another bauble roughly every eighteen days. On the day: Nollaig shona.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import countdown, pixelfont as P, stage as S, tidbyt, weatherart as A  # noqa: E402

INSTALLATION_ID = "xmas"
XRED, SKIN, FUR = (226, 48, 48), (246, 196, 160), (250, 250, 252)
BAUBLES = [(255, 70, 70), (255, 210, 60), (90, 170, 255), (255, 120, 220), (120, 255, 150)]


def _santa(d, x, y, shades=False):
    """8 x 9 head and hat."""
    d.polygon([(x + 1, y + 3), (x + 4, y), (x + 7, y + 3)], fill=XRED)
    d.rectangle([x, y + 3, x + 7, y + 4], fill=FUR)
    d.point([(x + 7, y + 1), (x + 8, y + 2)], fill=FUR)
    d.rectangle([x + 1, y + 5, x + 6, y + 6], fill=SKIN)
    d.rectangle([x + 1, y + 7, x + 6, y + 9], fill=FUR)
    d.point([(x + 2, y + 5), (x + 5, y + 5)], fill=(20, 20, 30))
    if shades:
        d.line([x + 1, y + 5, x + 6, y + 5], fill=(20, 20, 30))
    d.point([(x + 3, y + 7), (x + 4, y + 7)], fill=(210, 90, 90))


def _beach(d, f):
    A.sky(d, 64, 20, 1)
    A.sun(d, 7, 6, 3, f)
    A.water(d, 64, 18, 24, f, 1, (30, 150, 190))
    d.rectangle([0, 25, 63, 31], fill=(238, 206, 140))
    for x in range(64):
        d.point([(x, 25 + round(.6 * math.sin(x * .2 + f * .08)))], fill=FUR)
    d.line([20, 11, 20, 29], fill=(150, 110, 80))                # parasol
    for i in range(5):
        d.line([20 - i * 2, 9 + i, 20 + i * 2, 9 + i], fill=XRED if i % 2 else FUR)
    d.line([9, 30, 24, 30], fill=(90, 120, 200))                 # towel, Santa, one boot
    _santa(d, 6, 20, True)
    d.rectangle([14, 26, 21, 29], fill=XRED)
    d.rectangle([17, 26, 18, 29], fill=(30, 30, 34))
    d.rectangle([22, 26 + (f // 12 % 2), 23, 29], fill=(30, 30, 34))


def _workshop(d, f):
    d.rectangle([0, 0, 63, 31], fill=(52, 32, 26))
    for y in range(0, 32, 5):
        d.line([0, y, 63, y], fill=(40, 24, 20))
    d.rectangle([2, 3, 12, 12], fill=(14, 22, 48))
    A.falling(d, 13, 12, f, "SNOW", 3, 5)
    d.rectangle([2, 3, 12, 12], outline=(120, 80, 54))
    d.rectangle([0, 24, 63, 25], fill=(130, 88, 54))
    _santa(d, 4, 14)
    for i in range(3):                                           # parcels along the bench
        x = (i * 14 + f * .4) % 44 + 14
        c = BAUBLES[i]
        d.rectangle([x, 19, x + 6, 23], fill=c)
        d.line([x + 3, 19, x + 3, 23], fill=FUR)
        d.point([(round(x + 2), 18), (round(x + 4), 18)], fill=FUR)


def _sleigh(d, x, y, f):
    for i in range(3):                                           # three reindeer, the first with the nose
        rx, ry = x + 16 + i * 8, y + round(math.sin(f * .3 + i) * .9)
        d.rectangle([rx, ry + 3, rx + 4, ry + 4], fill=(150, 96, 60))
        d.point([(rx + 5, ry + 2), (rx + 5, ry + 1), (rx + 4, ry), (rx + 6, ry)], fill=(150, 96, 60))
        g = f // 3 % 2
        d.point([(rx - g, ry + 5), (rx + 4 + g, ry + 5)], fill=(110, 70, 44))
        d.point([(rx + 6, ry + 2)], fill=(255, 40, 40) if i == 2 else (150, 96, 60))
    d.line([x + 10, y + 4, x + 32, y + 4], fill=(120, 90, 50))
    d.rectangle([x, y + 3, x + 9, y + 6], fill=(190, 34, 40))
    d.line([x - 1, y + 8, x + 11, y + 8], fill=(240, 200, 80))
    d.rectangle([x, y, x + 3, y + 3], fill=(120, 80, 50))
    d.rectangle([x + 5, y + 1, x + 7, y + 3], fill=XRED)
    d.rectangle([x + 5, y - 1, x + 7, y], fill=FUR)
    d.point([(x + 6, y - 2)], fill=XRED)


def _night(d, f):
    A.sky(d, 64, 32, 0)
    A.stars(d, 64, 20, f, 0, 18)
    A.moon(d, 50, 17, 3, .5)
    for i, (x, h) in enumerate(((0, 6), (12, 8), (27, 6), (40, 9), (54, 7))):
        d.rectangle([x, 31 - h, x + 9, 31], fill=(34, 30, 46))
        d.polygon([(x - 1, 31 - h), (x + 5, 27 - h), (x + 10, 31 - h)], fill=(214, 222, 238))
        d.rectangle([x + 3, 33 - h, x + 5, 35 - h], fill=(255, 204, 96) if (f // 20 + i) % 4 else (70, 60, 50))
    _sleigh(d, round((f * 1.1) % 110 - 42), round(16 + 1.5 * math.sin(f * .06)), f)
    A.falling(d, 64, 32, f, "SNOW", 4, 16)


def _tree(d, x, y, f, lit):
    """17 x 25 tree with `lit` of its twenty baubles hung."""
    for i in range(20):
        q = i % 7 + i // 7 * 2
        d.line([x - q // 1.2, y + 3 + i, x + q // 1.2, y + 3 + i], fill=A.mix((18, 96, 48), (10, 64, 36), i % 7 / 7))
    d.rectangle([x - 1, y + 23, x + 1, y + 25], fill=(110, 72, 44))
    rng = random.Random(8)
    for i in range(lit):
        row = 4 + rng.randrange(18)
        q = int((row % 7 + row // 7 * 2) / 1.3)
        c = BAUBLES[i % 5]
        d.point([(x + rng.randint(-q, q), y + 3 + row)], fill=c if (f // 5 + i) % 6 else FUR)
    star = (255, 230, 90) if lit == 20 or f % 20 < 10 else (150, 130, 60)
    d.point([(x, y), (x - 1, y + 1), (x, y + 1), (x + 1, y + 1), (x, y + 2)], fill=star)


def scene_santa(days, n=104):
    draw = _beach if days > 85 else _workshop if days > 24 else _night
    out, s = [], str(days)
    for f in range(n):
        img, d = S.canvas()
        draw(d, f)
        t = "days" if days > 24 else "sleeps" if days > 1 else "sleep"
        w = len(s) * 12 + 1 + P.prose_w(t)
        x, at = (62 - len(s) * 12, (63 - P.prose_w(t), 17)) if days > 24 else ((64 - w) // 2, ((64 - w) // 2 + len(s) * 12 + 1, 6))
        P.big(d, x, 1 if days > 24 else -1, s, FUR, (110, 14, 20))
        S.outlined(d, *at, t, (255, 224, 110), (60, 10, 16))
        out.append(img)
    return out


def scene_tree(days, target, n=74):
    lit, out = max(0, min(20, round(20 * (1 - days / 365)))), []
    for f in range(n):
        img, d = S.canvas((6, 10, 26))
        d.rectangle([0, 29, 63, 31], fill=(214, 224, 240))
        A.falling(d, 64, 30, f, "SNOW", 4, 18)
        _tree(d, 12, 3, f, min(lit, f // 2))
        P.prose(d, 28, 2, "25 Dec", FUR)
        P.prose(d, 28, 11, f"{target:%a}", (255, 224, 110))
        P.prose(d, 28, 20, f"{lit}/20", BAUBLES[f // 10 % 5])
        out.append(img)
    return out


def scene_day(n=170):
    out = []
    for f in range(n):
        img, d = S.canvas((6, 10, 26))
        d.rectangle([0, 29, 63, 31], fill=(214, 224, 240))
        A.falling(d, 64, 30, f, "SNOW", 4, 24)
        _tree(d, 10, 3, f, 20)
        for i, (x, c) in enumerate(((20, 0), (52, 2))):
            d.rectangle([x, 24, x + 6, 28], fill=BAUBLES[c])
            d.line([x + 3, 23, x + 3, 28], fill=FUR)
        lines = ("Nollaig", "shona!") if f % 100 < 60 else ("Merry", "Christmas")
        for i, t in enumerate(lines):
            S.outlined(d, max(0, min(63 - P.prose_w(t), 42 - P.prose_w(t) // 2)), 4 + i * 9, t, (255, 224, 110) if i else FUR, (90, 12, 20))
        out.append(img)
    return out


def frames(days, target):
    return scene_day() if days == 0 else S.join(scene_santa(days), scene_tree(days, target))


def run_once(log=print):
    days, target = countdown._days_until("12-25")
    log(f"xmas: {days}d until {target.isoformat()}")
    return tidbyt.show(frames(days, target), INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
