#!/usr/bin/env python3
"""
IW pool status Tidbyt display via the HA bridge. Replaces the NAS 'pool' slot.
Shows pool water temp (F) big, with pump and heater status.
"""
import os
import sys
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

INSTALLATION_ID = "pool"
TEMP_ENTITY = "sensor.pool_temp"       # C
PUMP_ENTITY = "switch.pool_pump"
HEATER_ENTITY = "switch.pool_heater"

BLUE = (90, 170, 240)
WHITE = (236, 240, 245)
DIM = (120, 130, 145)
GREEN = (80, 200, 110)


def _onoff(entity):
    try:
        return tidbyt.ha_state(entity)["state"] == "on"
    except Exception:
        return None


def render(temp_f, pump, heater):
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((1, -1), "POOL", font=tidbyt.font(7), fill=BLUE)
    txt = "--" if temp_f is None else f"{round(temp_f)}\u00b0F"
    f = tidbyt.fit_font(d, txt, tidbyt.W - 2, [16, 15, 14, 13])
    d.text((2, 7), txt, font=f, fill=BLUE if temp_f is not None else DIM)

    def chip(x, name, on):
        col = GREEN if on else DIM
        d.text((x, 24), f"{name} {'on' if on else 'off'}", font=tidbyt.font(7), fill=col)
    chip(1, "PUMP", pump)
    chip(34, "HEAT", heater)
    return img


def run_once(log=print):
    if not tidbyt.ha_configured():
        log("  HA_URL/HA_TOKEN not set - skipping push")
        return 1
    try:
        c = tidbyt.ha_float(TEMP_ENTITY)
        temp_f = None if c is None else c * 9 / 5 + 32
        pump = _onoff(PUMP_ENTITY)
        heater = _onoff(HEATER_ENTITY)
    except Exception as e:
        log(f"  IW HA unreachable ({e}) - skipping push")
        return 1
    log(f"pool: {None if temp_f is None else round(temp_f)}F pump={pump} heater={heater}")
    img = render(temp_f, pump, heater)
    if os.environ.get("SAVE_PREVIEW"):
        img.save("preview.png")
    return tidbyt.push(img, INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
