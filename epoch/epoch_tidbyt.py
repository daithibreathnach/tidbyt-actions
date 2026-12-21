#!/usr/bin/env python3
"""
Unix epoch clock Tidbyt display.

Rebuilt from scratch (the NAS original wasn't in the archive) on the NAS-free
pattern. CAVEAT: a pushed animation is a snapshot that loops, so this ticks
once per second (looks live) but only re-syncs the true value at each push
(cron */5). Between pushes it can read up to ~5 min behind -- the one display
the Actions cadence can't make second-accurate the way a local loop did.

Shows the current Unix timestamp big, with the matching UTC wall-clock under it.
Run locally with SAVE_PREVIEW=1 to drop a preview.png.
"""

import os
import sys
import time
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

INSTALLATION_ID = "epoc"   # matches the original NAS slot (not "epoch") so it adopts it
FRAMES = 60              # seconds of ticking per push (loops after this)
FRAME_MS = 1000

GREEN = (0, 170, 120)
WHITE = (236, 240, 245)
DIM   = (120, 130, 145)


def _frame(ts):
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((1, -1), "EPOCH", font=tidbyt.font(7), fill=GREEN)
    num = str(ts)
    f = tidbyt.fit_font(d, num, tidbyt.W - 2, [16, 14, 13, 12, 11, 10])
    bbox = d.textbbox((0, 0), num, font=f)
    x = (tidbyt.W - (bbox[2] - bbox[0])) // 2 - bbox[0]
    y = 9 + (tidbyt.H - 9 - (bbox[3] - bbox[1])) // 2 - bbox[1]
    d.text((x, y), num, font=f, fill=WHITE)
    return img


def run_once(log=print):
    start = int(time.time())
    frames = [_frame(start + i) for i in range(FRAMES)]
    log(f"epoch {start} ({time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime(start))}), {FRAMES} ticks")
    if os.environ.get("SAVE_PREVIEW"):
        frames[0].save("preview.png")
    return tidbyt.push_frames(frames, INSTALLATION_ID, frame_ms=FRAME_MS, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
