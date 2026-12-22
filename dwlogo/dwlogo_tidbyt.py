#!/usr/bin/env python3
"""
DW bike-logo Tidbyt display -- slot `dwlogo`.

Renders the hand-drawn DW/bicycle logo as white-on-black, cropped to the artwork
and scaled to fill the 64x32 panel. Static image bundled in the repo (source.png),
so there's no API / HA / tailnet dependency. Re-pushed by the slow loop so it
survives a device power-cycle.
"""
import os
import sys
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

INSTALLATION_ID = "dwlogo"
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "source.png")
THRESH = 150          # source pixels darker than this are "ink"
INK = (236, 240, 245)  # rendered colour of the logo (near-white)


def build():
    im = Image.open(SRC).convert("L")
    # Crop to the drawn artwork (ignore the white margins).
    ink = im.point(lambda p: 255 if p < THRESH else 0)
    bbox = ink.getbbox()
    if bbox:
        im = im.crop(bbox)

    # Scale to fill the panel, preserving aspect.
    w, h = im.size
    scale = min(tidbyt.W / w, tidbyt.H / h)
    nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
    small = im.resize((nw, nh), Image.LANCZOS)
    mask = small.point(lambda p: 255 if p < THRESH else 0)  # white where ink was

    canvas = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    fg = Image.new("RGB", (nw, nh), INK)
    canvas.paste(fg, ((tidbyt.W - nw) // 2, (tidbyt.H - nh) // 2), mask)
    return canvas


def run_once(log=print):
    img = build()
    if os.environ.get("SAVE_PREVIEW"):
        img.save("preview.png")
    log(f"dwlogo: pushed {tidbyt.W}x{tidbyt.H}")
    return tidbyt.push(img, INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
