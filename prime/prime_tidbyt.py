#!/usr/bin/env python3
"""
Random prime -- slot `prime`.

A new prime every 15 minutes, from 2 digits up to 30 (usually short, now and then huge),
the same one in both houses. It goes on trial:
  1. The digits spin into place, then divisors attack one after another. Every one
     fails, the number turns gold, PRIME!
  2. Its neighbourhood as an Ulam spiral: our prime in the middle, the numbers after
     it winding outward, one per pixel, with every other prime lit. Primes fall into
     diagonal streaks, and nobody has fully explained why.
Underneath: true facts, worked out for this number (its place in the list, a twin,
a palindrome, a Mersenne prime...).

Primality by Miller-Rabin: exact below ~3.3e24, a strong probable-prime test above.
No API / HA / tailnet.
"""
import colorsys
import math
import os
import random
import sys
import time
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402
from lib.pixelfont import big, text  # noqa: E402
from lib.weatherart import mix  # noqa: E402

INSTALLATION_ID = "prime"
MAX_DIGITS = 30
SLOT_SEC = 900         # the number changes with the 15-minute slot
GROW = 0.80            # chance to add another digit; mean ~6 digits, long tail

FRAME_MS = 50
TRIAL_F, SPIRAL_F = 96, 90
SPIN_F, WIN_F = 16, 66       # digits settle by SPIN_F; the verdict lands at WIN_F

GOLD, WHITE = (255, 208, 70), (240, 244, 250)
STEEL, DIM, RED = (112, 128, 168), (120, 130, 145), (255, 70, 60)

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


def pick_prime(slot=None):
    """The slot decides the number, so both houses agree. Never one digit: with only 2, 3, 5
    and 7 to choose from, the card kept landing on the same number and looked stuck."""
    rng = random.Random(int(time.time() // SLOT_SEC) if slot is None else slot)
    digits = 2
    while rng.random() < GROW and digits < MAX_DIGITS:
        digits += 1
    lo, hi = 10 ** (digits - 1), 10 ** digits - 1
    while True:
        n = rng.randrange(lo, hi) | 1
        if _is_prime(n):
            return n


# --- facts -----------------------------------------------------------------------
def nth(n):
    """n is the how-manyth prime? (n up to 2 million)"""
    sieve = bytearray([1]) * (n + 1)
    sieve[:2] = b"\0\0"
    for i in range(2, math.isqrt(n) + 1):
        if sieve[i]:
            sieve[i * i::i] = bytes(len(range(i * i, n + 1, i)))
    return sum(sieve)


def facts(n):
    """Two short true things about n, each at most 10 characters."""
    s = str(n)
    out = [f"PRIME #{nth(n)}" if n < 7919 else f"NO.{nth(n)}" if n <= 2 * 10 ** 6 else f"{len(s)} DIGITS"]
    twin = next((m for m in (n + 2, n - 2) if _is_prime(m)), None)
    if n == 2:
        out.append("ONLY EVEN!")
    elif n & (n + 1) == 0:
        out.append("MERSENNE!")
    elif n in (5, 17, 257, 65537):
        out.append("FERMAT!")
    elif len(s) > 1 and s == s[::-1]:
        out.append("PALINDROME")
    elif twin:
        out.append(f"TWIN {twin}" if len(str(twin)) <= 5 else "TWIN PRIME")
    elif len(s) > 1 and _is_prime(int(s[::-1])):
        out.append("EMIRP!")                       # prime backwards, too
    elif _is_prime(2 * n + 1):
        out.append("GERMAIN!")                     # Sophie Germain: 2n + 1 is prime as well
    else:
        gap = next(k for k in range(1, 10 ** 6) if _is_prime(n + k))
        out.append(f"NEXT +{gap}")
    return out


# --- drawing -----------------------------------------------------------------------
def _number(d, s, col_of):
    """The number as large as it fits, in rows 8-31. col_of(i) colours digit i."""
    if len(s) <= 5:
        x = (64 - len(s) * 12 + 2) // 2
        for i, ch in enumerate(s):
            big(d, x + i * 12, 13, ch, col_of(i))
        return
    rows = [s[i:i + 10] for i in range(0, len(s), 10)] if len(s) > 10 else [s]
    y = 8 + (24 - len(rows) * 8) // 2 + 1
    for r, row in enumerate(rows):
        for i, ch in enumerate(row):
            text(d, (65 - len(rows[0]) * 6) // 2 + i * 6, y + r * 8, ch, col_of(r * 10 + i))


def _divide(d, x, y, col):
    d.line([x, y + 3, x + 4, y + 3], fill=col)
    d.point([(x + 2, y + 1), (x + 2, y + 5)], fill=col)


def trial_frames(n):
    s = str(n)
    rng = random.Random(n)
    tests = [p for p in range(2, 80) if _is_prime(p) and p * p <= n]
    span = WIN_F - SPIN_F
    # Later divisors come faster and faster.
    start = [SPIN_F + span * (1 - (1 - i / len(tests)) ** 1.7) for i in range(len(tests))] if tests else []
    sparks = [(rng.uniform(-2.2, 2.2), rng.uniform(-1.6, 1.0), rng.choice([GOLD, WHITE, (255, 150, 40)])) for _ in range(44)]
    win = WIN_F if tests else SPIN_F + 6
    out = []
    for f in range(TRIAL_F):
        img = Image.new("RGB", (tidbyt.W, tidbyt.H))
        d = ImageDraw.Draw(img)
        won = f >= win
        now = max([i for i, t in enumerate(start) if t <= f], default=None)
        if won:                                                      # rays and sparks behind the winner
            k = f - win
            for i in range(12):
                a = i * math.pi / 6 + f * .03
                d.line([32 + math.cos(a) * 12, 19 + math.sin(a) * 8, 32 + math.cos(a) * 60, 19 + math.sin(a) * 60], fill=(40, 28, 6))
            for vx, vy, c in sparks:
                x, y = 32 + vx * k * 1.4, 19 + vy * k + .05 * k * k
                if k < 26:
                    d.point([(round(x), round(y))], fill=mix(c, (0, 0, 0), k / 26))
        hot = 0 if now is None else (now + 1) / len(tests)
        beam = None
        if now is not None and not won:
            end = start[now + 1] if now + 1 < len(start) else win
            k = (f - start[now]) / max(1, end - start[now])
            beam = -4 + 72 * k
        shown = "".join(ch if f >= SPIN_F * (i + 1) / len(s) else str(rng.randrange(10)) for i, ch in enumerate(s))

        def colour(i):
            if won:
                return WHITE if (f * 2 - win * 2 - i * 3) % 40 < 3 else GOLD
            c = mix(STEEL, GOLD, hot * .55)
            if beam is not None and len(s) <= 5:
                x = (64 - len(s) * 12 + 2) // 2 + i * 12 + 5
                c = mix(c, WHITE, .8 - abs(beam - x) / 10)
            return c
        if beam is not None:                                         # the divisor's cut, which never bites
            d.line([beam, 9, beam, 31], fill=RED)
            d.line([beam - 1, 9, beam - 1, 31], fill=(90, 20, 20))
        _number(d, shown, colour)
        d.rectangle([0, 0, 63, 7], fill=(0, 0, 0))
        if won:
            text(d, 14, 0, "PRIME!", WHITE if (f - win) // 3 % 2 and f - win < 14 else GOLD)
        elif now is not None:
            t = str(tests[now])
            _divide(d, 6, 0, WHITE)
            text(d, 13, 0, t, WHITE)
            text(d, 41, 0, "NO", RED)
        else:
            text(d, 8, 0, "PRIME?" if f // 4 % 2 else "PRIME", DIM)
        out.append(img)
    return out


def spiral():
    """Offsets of the Ulam spiral from the middle outward, enough to cover the display."""
    x = y = 0
    dx, dy, run = 1, 0, 1
    yield 0, 0
    while run < 66:
        for _ in range(2):
            for _ in range(run):
                x, y = x + dx, y + dy
                yield x, y
            dx, dy = dy, -dx
        run += 1


CX, CY = 32, 11


def spiral_frames(n):
    dots = []                                                        # (ring, x, y, k) of each prime in view
    for k, (x, y) in enumerate(spiral()):
        px, py = CX + x, CY + y
        if 0 <= px < 64 and 0 <= py < 24 and k and _is_prime(n + k):
            dots.append((max(abs(x), abs(y)), px, py))
    lines = facts(n)
    out = []
    for f in range(SPIRAL_F):
        img = Image.new("RGB", (tidbyt.W, tidbyt.H))
        d = ImageDraw.Draw(img)
        edge = (f + 1) * .85                                         # how far the spiral has wound
        for ring, x, y in dots:
            if ring <= edge:
                wave = max(0, 1 - abs((f * .7) % 44 - ring) / 4) if edge > 32 else 0
                c = tuple(int(v * 255) for v in colorsys.hsv_to_rgb((.5 + ring * .011) % 1, .75, .8))
                d.point([(x, y)], fill=mix(c, WHITE, max(wave * .8, 1 - (edge - ring) / 3)))
        if edge < 34:
            d.rectangle([CX - edge, CY - edge, CX + edge, CY + edge], outline=(26, 40, 74))
        glow = GOLD if f // 5 % 2 else (255, 244, 190)
        d.rectangle([CX - 1, CY - 1, CX + 1, CY + 1], fill=(90, 66, 10))
        d.point([(CX, CY)], fill=glow)
        d.rectangle([0, 24, 63, 31], fill=(0, 0, 0))
        t = lines[0] if f < SPIRAL_F // 2 else lines[1]
        text(d, (65 - len(t) * 6) // 2, 25, t, WHITE if f < SPIRAL_F // 2 else GOLD)
        out.append(img)
    return out


def frames(n):
    return trial_frames(n) + spiral_frames(n)


def run_once(log=print):
    n = pick_prime()
    log(f"prime: {n} ({len(str(n))} digits) {' / '.join(facts(n))}")
    fr = frames(n)
    if os.environ.get("SAVE_PREVIEW"):
        fr[TRIAL_F - 5].save("preview.png")
    # PIN_FOREGROUND=<device label> shows the card on that one display right now.
    pin = os.environ.get("PIN_FOREGROUND")
    opts = {"background": False, "only": pin} if pin else {}
    return tidbyt.push_frames(fr, INSTALLATION_ID, frame_ms=FRAME_MS, log=log, **opts)


if __name__ == "__main__":
    sys.exit(run_once())
