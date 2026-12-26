#!/usr/bin/env python3
"""
8-bit binary counter Tidbyt display -- slot `binary`.

Counts 00000000 -> 11111111 on eight round lamps (ring = 0, filled = 1), one colour
per bit. Above them, the same byte three more ways: decimal, its ASCII character, and
hex. Below, a scrolling trace records every bit, one row per lamp and one column per
count, which draws the repeating pattern hidden inside binary. At 255 there is no
ninth bit, so it overflows and rolls back to zero.

The Tidbyt cuts every app off after a fixed time (App Cycle Speed in the phone app),
too short for 256 readable steps. So it counts slowly to 10, fast-forwards (>>)
through the middle, then slows down for the last few up to 11111111.
No API / HA / tailnet.
"""
import os
import sys
import colorsys
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

INSTALLATION_ID = "binary"

WHITE = (240, 244, 250)
AMBER = (255, 190, 50)
GREEN = (70, 225, 120)
RED = (255, 60, 50)
DIM = (58, 64, 76)

# Bit 7 (worth 128) is red on the left, through the rainbow to bit 0 on the right.
BIT = [tuple(round(c * 255) for c in colorsys.hsv_to_rgb(i * .78 / 7, .80, 1)) for i in range(8)]

LAMP_Y = 10
TRACE_Y = 21
DISC = ["0011100", "0111110", "1111111", "1111111", "1111111", "0111110", "0011100"]
RING = ["0011100", "0100010", "1000001", "1000001", "1000001", "0100010", "0011100"]

# Classic 5x7 character set, codes 32-126, five column bytes each (low bit at the top).
FONT = bytes.fromhex(
    "0000000000" "00005F0000" "0007000700" "147F147F14" "242A7F2A12" "2313086462" "3649562050" "0008070300"
    "001C224100" "0041221C00" "2A1C7F1C2A" "08083E0808" "0080703000" "0808080808" "0000606000" "2010080402"
    "3E5149453E" "00427F4000" "7249494946" "2141494D33" "1814127F10" "2745454539" "3C4A494931" "4121110907"
    "3649494936" "464949291E" "0000140000" "0040340000" "0008142241" "1414141414" "0041221408" "0201590906"
    "3E415D594E" "7C1211127C" "7F49494936" "3E41414122" "7F4141413E" "7F49494941" "7F09090901" "3E41415173"
    "7F0808087F" "00417F4100" "2040413F01" "7F08142241" "7F40404040" "7F021C027F" "7F0408107F" "3E4141413E"
    "7F09090906" "3E4151215E" "7F09192946" "2649494932" "03017F0103" "3F4040403F" "1F2040201F" "3F4038403F"
    "6314081463" "0304780403" "6159494D43" "007F414141" "0204081020" "004141417F" "0402010204" "4040404040"
    "0003070800" "2054547840" "7F28444438" "3844444428" "384444287F" "3854545418" "00087E0902" "18A4A49C78"
    "7F08040478" "00447D4000" "2040403D00" "7F10284400" "00417F4000" "7C04780478" "7C08040478" "3844444438"
    "FC18242418" "18242418FC" "7C08040408" "4854545424" "04043F4424" "3C4040207C" "1C2040201C" "3C4030403C"
    "4428102844" "4C9090907C" "4464544C44" "0008364100" "0000770000" "0041360800" "0201020402")


def text(d, x, y, s, col):
    for ch in s:
        o = (ord(ch) - 32) * 5
        d.point([(x + i, y + j) for i in range(5) for j in range(8) if FONT[o + i] >> j & 1], fill=col)
        x += 6


def _mix(a, b, k):
    return tuple(round(p + (q - p) * k) for p, q in zip(a, b))


def _scale(c, k):
    return tuple(round(p * k) for p in c)


def bits(n):
    return [n >> (7 - i) & 1 for i in range(8)]


def _lamp(d, i, on, hot=0.0):
    """Lamp i. hot 0..1 = how recently it switched on (whiter)."""
    x = i * 8
    col = _mix(BIT[i], WHITE, .5 * hot) if on else _scale(BIT[i], .45)
    d.point([(x + c, LAMP_Y + r) for r, row in enumerate(DISC if on else RING)
             for c, p in enumerate(row) if p == "1"], fill=col)
    if on:                                          # the glint on a glass lamp
        d.point([(x + 2, LAMP_Y + 1), (x + 1, LAMP_Y + 2)], fill=_mix(col, WHITE, .75))


def _trace(d, last):
    """History of every bit, newest count at the right edge."""
    for x in range(64):
        n = last - (63 - x)
        if n < 0:
            continue
        for i, b in enumerate(bits(n & 255)):
            if b:
                d.point([(x, TRACE_Y + i)], fill=WHITE if x == 63 else _scale(BIT[i], .35 + .5 * x / 63))


def _blank():
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    return img, ImageDraw.Draw(img)


def count_frame(n, fast=False):
    img, d = _blank()
    dec = f"{n:03d}"
    lead = len(dec) - len(str(n))
    text(d, 0, 0, dec[:lead], DIM)
    text(d, lead * 6, 0, dec[lead:], WHITE)
    if fast:
        text(d, 24, 0, ">>", AMBER)
    elif 33 <= n <= 126:
        text(d, 27, 0, chr(n), AMBER)
    else:
        d.point([(29, 3)], fill=DIM)                # no printable character
    text(d, 41, 0, "0x", DIM)
    text(d, 53, 0, f"{n:02X}", GREEN)
    was = bits(n - 1) if n else [0] * 8
    for i, b in enumerate(bits(n)):
        _lamp(d, i, b, hot=1.0 if b and not was[i] else 0.0)
    _trace(d, n)
    # Progress bar: how much of the byte has been counted.
    d.line([0, 31, 63, 31], fill=(22, 25, 32))
    d.line([0, 31, n * 63 // 255, 31], fill=DIM)
    return img


def overflow_frames():
    """255 + 1: flash, then the carry sweeps every lamp out and falls off the left end."""
    out = []
    for k in range(6):                              # 11111111 celebrates
        img = count_frame(255)
        d = ImageDraw.Draw(img)
        for i in range(8):
            _lamp(d, i, 1, hot=1.0 if (i + k) % 2 else 0.0)
        out.append((img, 90))
    for k in range(9):                              # the carry ripples right to left
        img, d = _blank()
        text(d, 8, 0, "OVERFLOW", RED if k % 2 == 0 else _scale(RED, .55))
        for i in range(8):
            _lamp(d, i, i < 8 - k, hot=1.0 if i == 7 - k else 0.0)
        _trace(d, 255 + k)
        out.append((img, 70))
    img, d = _blank()
    text(d, 2, 0, "255+1=0 ?!", AMBER)
    for i in range(8):
        _lamp(d, i, 0)
    _trace(d, 264)
    out.append((img, 1000))
    return out


def frames():
    """[(image, milliseconds)] for one full run, about 9 s."""
    slow = [(count_frame(n), 320) for n in range(11)]
    skip = [(count_frame(n, fast=True), 50) for n in range(17, 249, 11)]
    end = [(count_frame(n), 320) for n in range(251, 255)] + [(count_frame(255), 900)]
    return slow + skip + end + overflow_frames()


def run_once(log=print):
    images, times = zip(*frames())
    log(f"binary: {len(images)} frames, {sum(times) / 1000:.1f}s")
    if os.environ.get("SAVE_PREVIEW"):
        images[6].save("preview.png")
    # PIN_FOREGROUND=<device label> shows the card on that one display right now.
    pin = os.environ.get("PIN_FOREGROUND")
    opts = {"background": False, "only": pin} if pin else {}
    return tidbyt.push_frames(list(images), INSTALLATION_ID, frame_ms=list(times), log=log, **opts)


if __name__ == "__main__":
    sys.exit(run_once())
