#!/usr/bin/env python3
"""
Digits-of-Pi Tidbyt display -- slot `pi`.

A fixed "pi" glyph on the left; the digits of Pi scroll endlessly across the rest
and loop seamlessly. Each run starts from a different offset into 200+ digits, so
over time the ticker marches further through Pi rather than repeating the same run.
No API / HA / tailnet.
"""
import os
import sys
import time
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

INSTALLATION_ID = "pi"

# Pi to 200 decimal places (a public constant).
PI = ("3.1415926535897932384626433832795028841971693993751"
      "0582097494459230781640628620899862803482534211706798"
      "2148086513282306647093844609550582231725359408128481"
      "11745028410270193852110555964462294895493038196")

GOLD = (240, 210, 90)
DIGIT = (205, 225, 248)
DIM = (70, 78, 92)

SEG = 40          # digits in one scroll loop
STEP = 2          # pixels per frame
FRAME_MS = 70
DIGIT_SIZE = 14


def _segment(n=SEG):
    off = (int(time.time()) // 60) % len(PI)   # advances over time
    return (PI + PI)[off:off + n]


def frames():
    seq = _segment()
    f = tidbyt.font(DIGIT_SIZE)
    region_x = 12
    region_w = tidbyt.W - region_x

    measure = ImageDraw.Draw(Image.new("RGB", (tidbyt.W, tidbyt.H)))
    tw = int(measure.textlength(seq, font=f))
    bb = measure.textbbox((0, 0), seq, font=f)
    sy = (tidbyt.H - (bb[3] - bb[1])) // 2 - bb[1]

    # Strip holds the sequence twice so any window wraps seamlessly.
    strip = Image.new("RGB", (tw + region_w, tidbyt.H), (0, 0, 0))
    sd = ImageDraw.Draw(strip)
    sd.text((0, sy), seq, font=f, fill=DIGIT)
    sd.text((tw, sy), seq, font=f, fill=DIGIT)

    pf = tidbyt.font(20)
    pbb = measure.textbbox((0, 0), "\u03c0", font=pf)
    px = (region_x - (pbb[2] - pbb[0])) // 2 - pbb[0]
    py = (tidbyt.H - (pbb[3] - pbb[1])) // 2 - pbb[1]

    def compose(off):
        img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
        img.paste(strip.crop((off, 0, off + region_w, tidbyt.H)), (region_x, 0))
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, region_x - 2, tidbyt.H], fill=(0, 0, 0))  # mask under label
        d.line([region_x - 1, 2, region_x - 1, tidbyt.H - 3], fill=DIM)
        d.text((px, py), "\u03c0", font=pf, fill=GOLD)
        return img

    return [compose(off) for off in range(0, tw, STEP)]


def run_once(log=print):
    fr = frames()
    log(f"pi: {len(fr)} frames scrolling Pi")
    if os.environ.get("SAVE_PREVIEW"):
        fr[len(fr) // 3].save("preview.png")
    return tidbyt.push_frames(fr, INSTALLATION_ID, frame_ms=FRAME_MS, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
