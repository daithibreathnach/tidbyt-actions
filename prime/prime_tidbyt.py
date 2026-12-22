#!/usr/bin/env python3
"""
Random prime Tidbyt display -- slot `prime`.

Each run picks a random prime from 2 upward with no fixed ceiling: the magnitude
is drawn from a long-tailed distribution (usually small, occasionally huge, capped
at 30 digits so generation stays fast). Primality by Miller-Rabin -- deterministic
below ~3.3e24 and a strong probable-prime test above. Short primes are shown big
and centred; long ones scroll across. No API / HA / tailnet.
"""
import os
import sys
import random
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

INSTALLATION_ID = "prime"
MAX_DIGITS = 30
GROW = 0.80            # chance to add another digit; mean ~5 digits, long tail

GOLD = (240, 210, 90)
DIM = (120, 130, 145)

_SMALL = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)


def _is_prime(n):
    if n < 2:
        return False
    for p in _SMALL:
        if n % p == 0:
            return n == p
    d, r = n - 1, 0
    while d % 2 == 0:
        d //= 2
        r += 1
    for a in _SMALL:
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(r - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def pick_prime():
    digits = 1
    while random.random() < GROW and digits < MAX_DIGITS:
        digits += 1
    if digits == 1:
        return random.choice([2, 3, 5, 7])
    lo, hi = 10 ** (digits - 1), 10 ** digits - 1
    while True:
        n = random.randrange(lo, hi) | 1
        if _is_prime(n):
            return n


def frames(n):
    s = str(n)
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)

    f = tidbyt.fit_font(d, s, tidbyt.W - 2, [20, 18, 16, 14, 13, 12, 11, 10, 9, 8])
    if d.textlength(s, font=f) <= tidbyt.W - 2:
        lab = tidbyt.font(7)
        lw = d.textlength("PRIME", font=lab)
        d.text(((tidbyt.W - lw) // 2, 0), "PRIME", font=lab, fill=DIM)
        bb = d.textbbox((0, 0), s, font=f)
        nw, nh = bb[2] - bb[0], bb[3] - bb[1]
        top, bot = 8, tidbyt.H - 1
        y = top + ((bot - top) - nh) // 2 - bb[1]
        d.text(((tidbyt.W - nw) // 2 - bb[0], y), s, font=f, fill=GOLD)
        return [img]

    # Too wide to fit: horizontal scroll at a readable size.
    f = tidbyt.font(16)
    tw = int(d.textlength(s, font=f))
    strip = Image.new("RGB", (tw + 2 * tidbyt.W, tidbyt.H), (0, 0, 0))
    sd = ImageDraw.Draw(strip)
    bb = sd.textbbox((0, 0), s, font=f)
    sy = (tidbyt.H - (bb[3] - bb[1])) // 2 - bb[1]
    sd.text((tidbyt.W, sy), s, font=f, fill=GOLD)
    out, off, step, end = [], 0, 2, tw + tidbyt.W
    while off <= end:
        out.append(strip.crop((off, 0, off + tidbyt.W, tidbyt.H)))
        off += step
    return out


def run_once(log=print):
    n = pick_prime()
    log(f"prime: {n} ({len(str(n))} digits)")
    fr = frames(n)
    if os.environ.get("SAVE_PREVIEW"):
        fr[len(fr) // 2].save("preview.png")
    return tidbyt.push_frames(fr, INSTALLATION_ID, frame_ms=80, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
