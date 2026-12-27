#!/usr/bin/env python3
"""
Pi -- slot `pi`.

  1. What it is: a wheel one unit wide rolls once along a ruler and stops at 3.14159...
  2. A walk: each digit is a direction, a tenth of a turn apart, so Pi draws its own
     path (turned to fill the display). Every run carries on from a different stretch.
  3. Today's date hunted down inside Pi, day then month (26 Dec = 2612), with the
     digit it starts at. Every four-digit number turns up in the first 100,000.
On 14 March the first scene says so.

The digits are computed here, fresh each run (Chudnovsky). No API / HA / tailnet.
"""
import colorsys
import datetime as dt
import math
import os
import sys
import time
from zoneinfo import ZoneInfo
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402
from lib.pixelfont import big, prose, prose_w, small, text  # noqa: E402
from lib.weatherart import mix  # noqa: E402

INSTALLATION_ID = "pi"
PLACES = 100_000
FRAME_MS = 50
ROLL_F, WALK_F, HUNT_F = 66, 56, 64
WALK_N = 560                 # digits in one walk

GOLD, WHITE = (255, 208, 70), (240, 244, 250)
DIM, TEAL, ROSE = (120, 130, 150), (60, 220, 210), (255, 96, 130)


# --- the digits ----------------------------------------------------------------------
def pi_digits(places=PLACES):
    """The digits after the decimal point, as a string."""
    def split(a, b):
        if b - a == 1:
            if a == 0:
                p = q = 1
            else:
                p = (6 * a - 5) * (2 * a - 1) * (6 * a - 1)
                q = a ** 3 * (640320 ** 3 // 24)
            t = p * (13591409 + 545140134 * a)
            return p, q, -t if a & 1 else t
        m = (a + b) // 2
        p1, q1, t1 = split(a, m)
        p2, q2, t2 = split(m, b)
        return p1 * p2, q1 * q2, q2 * t1 + p1 * t2

    extra = 12
    _p, q, t = split(0, int((places + extra) / 14.18) + 2)
    root = math.isqrt(10005 * 10 ** (2 * (places + extra)))
    if hasattr(sys, "set_int_max_str_digits"):
        sys.set_int_max_str_digits(0)
    return str(q * 426880 * root // t)[1:places + 1]


# --- drawing -------------------------------------------------------------------------
def _pi(d, x, y, col):
    """The symbol, 7 x 7."""
    d.line([x, y, x + 6, y], fill=col)
    d.line([x, y + 1, x + 6, y + 1], fill=col)
    d.line([x + 1, y + 2, x + 1, y + 6], fill=col)
    d.line([x + 5, y + 2, x + 5, y + 6], fill=col)
    d.point([(x, y + 6), (x + 6, y + 6)], fill=col)


def _hue(k, v=1.0, s=.75):
    return tuple(int(c * 255) for c in colorsys.hsv_to_rgb(k % 1, s, v))


UNIT, X0, FLOOR = 14, 9, 23


def roll_frames(pi_day=False):
    r, turn = UNIT / 2, math.pi * UNIT
    out = []
    for f in range(ROLL_F):
        img = Image.new("RGB", (tidbyt.W, tidbyt.H))
        d = ImageDraw.Draw(img)
        k = max(0, min(1, (f - 4) / 40))
        k = k * k * (3 - 2 * k)
        gone, done = turn * k, k >= 1
        d.line([0, FLOOR + 1, 63, FLOOR + 1], fill=(64, 72, 92))     # the ruler
        for i in range(40):
            x = X0 + i * UNIT / 10
            if x < 64:
                d.line([x, FLOOR + 2, x, FLOOR + (4 if i % 10 == 0 else 2)], fill=DIM if i % 10 == 0 else (52, 58, 76))
        for i in range(4):
            small(d, X0 + i * UNIT - 1 - (i == 3), 27, str(i), WHITE if gone >= i * UNIT - .5 else DIM)
        d.line([X0, FLOOR, X0 + gone, FLOOR], fill=ROSE)             # the rim laid out flat
        cx, cy = X0 + gone, FLOOR - r - .5
        a0 = math.pi / 2 + gone / r                                  # where the painted mark is now
        for i in range(90):                                          # rim: rose until it has touched down
            a = i * math.pi / 45
            left = (a0 - math.pi / 2 + (math.pi / 2 - a)) % (2 * math.pi) >= gone / r
            d.point([(round(cx + math.cos(a) * r), round(cy + math.sin(a) * r))], fill=ROSE if left and not done else (96, 106, 134))
        for i in range(3):
            a = a0 + i * math.pi / 3
            c = (54, 62, 86)
            d.line([cx - math.cos(a) * (r - 2), cy - math.sin(a) * (r - 2), cx + math.cos(a) * (r - 2), cy + math.sin(a) * (r - 2)], fill=c)
        d.rectangle([cx - .5, cy - .5, cx + .5, cy + .5], fill=WHITE)
        d.point([(round(cx + math.cos(a0) * r), round(cy + math.sin(a0) * r))], fill=GOLD)
        if done:
            x = round(X0 + turn)
            if (f - 44) // 3 % 2 == 0 or f > 56:
                d.line([x, FLOOR - 1, x, FLOOR + 8], fill=GOLD)
        d.rectangle([0, 0, 63, 7], fill=(0, 0, 0))
        _pi(d, 0, 0, GOLD)
        if done and pi_day:
            text(d, 13, 0, "PI DAY!", _hue(f * .05))
        elif done:
            s = "3.14159265"[:2 + (f - 44)]
            prose(d, 11, 0, s, GOLD)
        else:
            prose(d, 11, 0, f"{math.pi * k:.2f}", WHITE)
        out.append(img)
    return out


def _path(digits):
    """The walk as points fitted to 64 x 23."""
    pts, x, y = [(0.0, 0.0)], 0.0, 0.0
    for ch in digits:
        a = int(ch) * math.pi / 5
        x, y = x + math.cos(a), y - math.sin(a)
        pts.append((x, y))
    best = None
    for turn in range(0, 180, 6):                                    # the angle that lets it draw largest
        c, n = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        q = [(a * c - b * n, a * n + b * c) for a, b in pts]
        x0, x1 = min(p[0] for p in q), max(p[0] for p in q)
        y0, y1 = min(p[1] for p in q), max(p[1] for p in q)
        k = min(61 / max(1, x1 - x0), 21 / max(1, y1 - y0))
        if best is None or k > best[0]:
            best = k, q, (x0 + x1) / 2, (y0 + y1) / 2
    k, pts, mx, my = best
    ox, oy = 32 - mx * k, 11 - my * k
    return [(ox + a * k, oy + b * k) for a, b in pts]


def walk_frames(digits, start):
    pts = _path(digits[start:start + WALK_N])
    img = Image.new("RGB", (tidbyt.W, tidbyt.H))
    trail = ImageDraw.Draw(img)
    out, drawn = [], 0
    for f in range(WALK_F):
        n = min(WALK_N, round(WALK_N * (f + 1) / (WALK_F - 10)))
        for i in range(drawn, n):
            trail.line([*pts[i], *pts[i + 1]], fill=_hue(.5 + .55 * i / WALK_N, .9))
        drawn = n
        fr = img.copy()
        d = ImageDraw.Draw(fr)
        x, y = pts[n]
        if n < WALK_N or f // 3 % 2:
            d.rectangle([x - 1, y - 1, x + 1, y + 1], fill=WHITE)
        d.rectangle([0, 24, 63, 31], fill=(0, 0, 0))
        _pi(d, 0, 25, GOLD)
        for j in range(8):                                           # the digits doing the steering
            i = start + n - 8 + j
            if i >= 0:
                text(d, 13 + j * 6, 25, digits[i], mix((60, 66, 84), WHITE, (j + 1) / 8))
        out.append(fr)
    return out


def hunt_frames(digits, day):
    want = f"{day.day:02d}{day.month:02d}"
    at = digits.find(want)
    name = f"{day.day} {day.strftime('%b').upper()}"
    if at < 0:
        return []
    out = []
    far = min(at, 260)                                               # digits that fly past on the way
    for f in range(HUNT_F):
        img = Image.new("RGB", (tidbyt.W, tidbyt.H))
        d = ImageDraw.Draw(img)
        k = min(1, f / 36)
        pos = at - far * (1 - k) ** 3                                # the digit at the left of the window
        found = k >= 1
        first = math.floor(pos) - 1
        for i in range(first, first + 8):
            if 0 <= i < len(digits):
                x = round(9 + (i - pos) * 12)
                hit = at <= i < at + 4
                c = (GOLD if not found or (f - 36) // 3 % 2 or f > 48 else WHITE) if hit and k > .8 else mix((44, 52, 78), TEAL, .25 + .3 * (1 - k))
                if -12 < x < 64:
                    big(d, x, 9, digits[i], c)
        if found:
            g = min(1, (f - 36) / 5)
            d.rectangle([32 - 26 * g, 8, 32 + 26 * g, 24], outline=ROSE)
        d.rectangle([0, 0, 63, 7], fill=(0, 0, 0))
        d.rectangle([0, 25, 63, 31], fill=(0, 0, 0))
        prose(d, 0, 0, name, WHITE)
        prose(d, 43, 0, "in", DIM)
        _pi(d, 55, 0, GOLD)
        s = f"DIGIT {at + 1 if found else max(1, round(pos) + 1):,}"
        prose(d, (64 - prose_w(s)) // 2, 25, s, WHITE if found else DIM)
        out.append(img)
    return out


def build_frames(now=None, digits=None):
    now = now or dt.datetime.now(ZoneInfo("America/Los_Angeles"))
    digits = digits or pi_digits()
    start = int(now.timestamp()) // 7200 * WALK_N % (len(digits) - WALK_N)
    return roll_frames((now.month, now.day) == (3, 14)) + walk_frames(digits, start) + hunt_frames(digits, now.date())


def run_once(log=print):
    t = time.monotonic()
    digits = pi_digits()
    log(f"pi: {len(digits)} digits in {time.monotonic() - t:.1f}s, ends ...{digits[-6:]}")
    fr = build_frames(digits=digits)
    if os.environ.get("SAVE_PREVIEW"):
        fr[ROLL_F - 1].save("preview.png")
    # PIN_FOREGROUND=<device label> shows the card on that one display right now.
    pin = os.environ.get("PIN_FOREGROUND")
    opts = {"background": False, "only": pin} if pin else {}
    return tidbyt.push_frames(fr, INSTALLATION_ID, frame_ms=FRAME_MS, log=log, **opts)


if __name__ == "__main__":
    sys.exit(run_once())
