#!/usr/bin/env python3
"""
Unix epoch clock Tidbyt display.

Shows a SNAPSHOT of the real Unix timestamp (int(time.time())) as a still image,
refreshed each push. No fake per-second ticking: the old build pushed a 60-frame
animation that ticked locally then LOOPED back to the start, so between pushes it
drifted and replayed seconds that no longer matched real epoch. A still is honest
-- it's the true epoch at push time and jumps forward to the new real value every
push. Granularity = the push cadence (currently the tick-fast loop, every 15 min);
give epoch its own tighter cron-job.org job if you want the number to move sooner.

Run locally with SAVE_PREVIEW=1 to drop a preview.png.
"""

import os
import sys
import time
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

INSTALLATION_ID = "epoc"   # matches the original NAS slot (not "epoch") so it adopts it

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
    now = int(time.time())
    img = _frame(now)
    log(f"epoch {now} ({time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime(now))})")
    if os.environ.get("SAVE_PREVIEW"):
        img.save("preview.png")
    return tidbyt.push(img, INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
