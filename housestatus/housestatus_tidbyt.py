#!/usr/bin/env python3
"""
IW house-at-a-glance Tidbyt display via the HA bridge. Replaces NAS 'housestatus'.
Shows front-door lock state and occupancy (home/away). (First cut -- easy to add
garage/shades/alarm later; those entities exist in HA.)
"""
import os
import sys
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

INSTALLATION_ID = "housestatus"
LOCK_ENTITY = "lock.front_door"
OCCUPANCY_ENTITY = "binary_sensor.everything_presence_lite_8fab28_occupancy"

WHITE = (236, 240, 245)
DIM = (120, 130, 145)
GREEN = (80, 200, 110)
RED = (240, 60, 60)
AMBER = (240, 160, 40)


def render(lock_state, occupied):
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((1, -1), "HOUSE", font=tidbyt.font(7), fill=(0, 170, 120))

    d.text((1, 10), "DOOR", font=tidbyt.font(8), fill=DIM)
    if lock_state == "locked":
        lt, lc = "LOCKED", GREEN
    elif lock_state == "unlocked":
        lt, lc = "UNLOCK", RED
    else:
        lt, lc = "?", AMBER
    lf = tidbyt.font(8)
    d.text((tidbyt.W - d.textlength(lt, font=lf) - 1, 10), lt, font=lf, fill=lc)

    if occupied is True:
        ot, oc = "DAITHI", GREEN
    elif occupied is False:
        ot, oc = "AWAY", DIM
    else:
        ot, oc = "?", AMBER
    d.text((1, 22), "WHO", font=tidbyt.font(8), fill=DIM)
    of = tidbyt.font(8)
    d.text((tidbyt.W - d.textlength(ot, font=of) - 1, 22), ot, font=of, fill=oc)
    return img


def run_once(log=print):
    if not tidbyt.ha_configured():
        log("  HA_URL/HA_TOKEN not set - skipping push")
        return 1
    try:
        lock_state = tidbyt.ha_state(LOCK_ENTITY)["state"]
        occ = tidbyt.ha_state(OCCUPANCY_ENTITY)["state"]
        occupied = {"on": True, "off": False}.get(occ)
    except Exception as e:
        log(f"  IW HA unreachable ({e}) - skipping push")
        return 1
    log("house: pushed")  # lock/occupancy are sensitive; never logged (public repo)
    img = render(lock_state, occupied)
    if os.environ.get("SAVE_PREVIEW"):
        img.save("preview.png")
    return tidbyt.push(img, INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
