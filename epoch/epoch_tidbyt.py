#!/usr/bin/env python3
"""
Unix epoch clock Tidbyt display -- slot `epoc` (matches the original NAS slot).

The number is the true timestamp at push time and stays put: a card that ticked would loop
back and show seconds that had already gone. The motion is all in how it arrives.
  1  the digits spin and lock, over the same number as 32 bits (top bit unlit until 2038)
  2  the next round 100 million: how far off, and when
  3  a bug walking towards 19 Jan 2038, when 32-bit clocks run out
"""
import datetime as dt
import os
import random
import sys
import time
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import pixelfont as P, stage as S, tidbyt, weatherart as A  # noqa: E402

INSTALLATION_ID = "epoc"
PACIFIC = ZoneInfo("America/Los_Angeles")
TEAL, ROUND, Y2038 = (60, 230, 180), 100_000_000, 2 ** 31


def scene_now(ts, n=78):
    s, rng, out = str(ts), random.Random(ts), []
    for f in range(n):
        img, d = S.canvas()
        P.prose(d, 1, 0, "Epoch", TEAL)
        S.prose_r(d, 0, f"{dt.datetime.fromtimestamp(ts, PACIFIC):%H:%M}", S.DIM, 62)
        for i, ch in enumerate(s):
            done = f >= 8 + i * 3
            P.text(d, 2 + i * 6, 11, ch if done else str(rng.randrange(10)), S.WHITE if done else (70, 110, 110))
        for b in range(32):                                      # 32 bits, most significant first
            x, y = 1 + b % 16 * 4, 22 + b // 16 * 5
            on = ts >> (31 - b) & 1
            lit = on and f > 12 + b
            col = (50, 40, 46) if b == 0 else (28, 36, 40)
            if lit:
                col = A.mix(TEAL, (255, 255, 255), .5 if (f // 2 - b) % 40 == 0 else 0)
            d.rectangle([x, y, x + 1, y + 2], fill=col)
        out.append(img)
    return out


def _short(n):
    return f"{n / 1e9:.1f}"


def scene_round(ts, n=52):
    goal = (ts // ROUND + 1) * ROUND
    left, when = goal - ts, dt.datetime.fromtimestamp(goal, PACIFIC)
    big = f"{left // 86400}" if left >= 172800 else f"{left // 3600}"
    unit = "days" if left >= 172800 else "hours"
    frac, out = (ts % ROUND) / ROUND, []
    for f in range(n):
        img, d = S.canvas()
        S.prose_c(d, 0, _short(goal) + " billion", TEAL)
        w = len(big) * 12 + 2 + P.prose_w(unit)
        x = (64 - w) // 2
        P.big(d, x, 9, big, S.WHITE)
        P.prose(d, x + len(big) * 12 + 2, 16, unit, S.DIM)
        if f < n * .55:
            d.rectangle([1, 27, 62, 30], outline=(60, 70, 80))
            w = round(59 * frac * S.ease(f / 20))
            d.rectangle([2, 28, 2 + w, 29], fill=TEAL)
            if f % 10 < 5:
                d.line([2 + w, 28, 2 + w, 29], fill=(255, 255, 255))
        else:
            S.prose_c(d, 25, f"{when.day} {when:%b %Y}", S.AMBER)
        out.append(img)
    return out


def scene_2038(ts, n=46):
    left, out = max(0, Y2038 - ts), []
    k = min(1, ts / Y2038)
    for f in range(n):
        img, d = S.canvas()
        S.prose_c(d, 0, "2038 bug", (255, 110, 100))
        S.prose_c(d, 10, f"{left / 86400:,.0f} days", S.WHITE)
        edge = 58
        d.rectangle([0, 28, edge, 31], fill=(66, 58, 78))
        for x in range(edge + 1):                                # the ground is time already used up
            if x <= edge * k:
                d.point([(x, 28)], fill=TEAL)
        d.line([edge, 28, edge - 1, 31], fill=(110, 90, 110))
        x = round((edge - 6) * k - 14 * (1 - S.ease(f / 32)))
        leg = f // 3 % 2 if f < 32 else 0
        d.ellipse([x, 23, x + 5, 26], fill=(220, 60, 60))
        d.point([(x + 2, 24), (x + 4, 25)], fill=(30, 10, 10))
        d.rectangle([x + 6, 24, x + 7, 25], fill=(40, 34, 40))
        d.point([(x + 8, 22 + leg), (x + 7, 23)], fill=(150, 140, 150))
        d.point([(x + leg, 27), (x + 2 + leg, 27), (x + 4 + leg, 27)], fill=(150, 140, 150))
        out.append(img)
    return out


def run_once(log=print):
    now = int(time.time())
    log(f"epoch {now} ({time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime(now))})")
    return tidbyt.show(S.join(scene_now(now), scene_round(now), scene_2038(now), n=4), INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
