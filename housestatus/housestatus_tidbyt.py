#!/usr/bin/env python3
"""
IW house at a glance Tidbyt display (Home Assistant) -- slot `housestatus`.

The house as it is now: the sky follows the real sun, the front door is shut or standing open
with its padlock, and the window is lit with DAITHI in it when the family-room sensor sees
someone, dark when nobody is there.
Lock and occupancy are sensitive: drawn, never logged (the log is public).
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import pixelfont as P, stage as S, tidbyt, weatherart as A  # noqa: E402

INSTALLATION_ID = "housestatus"
LOCK_ENTITY = "lock.front_door"
OCCUPANCY_ENTITY = "binary_sensor.everything_presence_lite_8fab28_occupancy"


def _house(d, f, L, lock, home):
    wall, roof = A.mix((74, 62, 78), (232, 208, 170), L), A.mix((56, 34, 42), (176, 92, 62), L)
    dark = A.mix((22, 18, 30), (92, 72, 62), L)
    d.rectangle([16, 9, 60, 21], fill=wall)
    d.rectangle([13, 6, 62, 8], fill=roof)
    d.line([15, 5, 61, 5], fill=A.mix(roof, (255, 255, 255), .2))
    # window
    glow = (255, 206, 104)
    flick = .06 * math.sin(f * .4) if home else 0
    d.rectangle([20, 11, 35, 18], fill=A.mix(glow, (255, 160, 60), .15 + flick) if home else A.mix((14, 18, 34), (86, 120, 150), L))
    if home:                                                     # someone in, who waves now and then
        dark_fig = (60, 34, 30)
        S.person(d, 25, 12, dark_fig)
        if f % 60 < 24:
            d.point([(30, 14), (31, 13 if f // 4 % 2 else 12)], fill=dark_fig)
    d.rectangle([19, 10, 36, 19], outline=dark)
    if not home:
        d.line([27, 11, 27, 18], fill=dark)
    # door
    if lock == "unlocked":
        d.rectangle([43, 10, 50, 21], fill=(255, 196, 96))
        d.polygon([(43, 10), (39, 12), (39, 23), (43, 21)], fill=A.mix((120, 40, 40), (190, 60, 54), L))
    else:
        d.rectangle([43, 10, 50, 21], fill=A.mix((34, 74, 92), (40, 128, 150), L))
        d.point([(49, 16)], fill=(255, 220, 120))
    d.rectangle([42, 9, 51, 21], outline=dark)


def frames(lock, home, elevation=None, n=160):
    L = S.sun_light(elevation)
    door = {"locked": ("LOCKED", S.GREEN), "unlocked": ("UNLOCKED", S.RED)}.get(lock, ("DOOR ?", S.AMBER))
    who = {True: ("DAITHI IN", S.GREEN), False: ("AWAY", (150, 160, 182))}.get(home, ("WHO ?", S.AMBER))
    out = []
    for f in range(n):
        img, d = S.canvas()
        A.sky(d, 64, 22, L)
        A.stars(d, 64, 9, f, L, 12)
        if L >= .3:
            A.sun(d, 6, 5, 2, f)
        else:
            A.moon(d, 6, 4, 2)
        A.palm(d, 8, 21, 11, A.mix((20, 84, 58), (30, 130, 62), L), round(math.sin(f * .07) * .8))
        _house(d, f, L, lock, home)
        if lock == "unlocked":
            if f % 16 < 9:
                S.padlock(d, 54, 11, False, S.RED)
        elif lock == "locked":
            S.padlock(d, 54, 11, True, S.GREEN)
        d.rectangle([0, 22, 63, 31], fill=(0, 0, 0))
        d.line([0, 22, 63, 22], fill=A.mix((60, 52, 60), (196, 158, 104), L))
        half = n // 2                                            # the caption takes turns: door, then who
        (s, col), g = (door, f) if f < half else (who, f - half)
        shown = s[:max(1, g // 2)]
        icon = (9 if lock != "unlocked" else 12) if f < half else 7
        x = (64 - len(s) * 6 + 1 - icon) // 2
        if f < half:
            S.padlock(d, x, 24, lock != "unlocked", col)
        else:
            S.person(d, x, 24, col)
        P.text(d, x + icon, 24, shown, col)
        out.append(img)
    return out


def run_once(log=print):
    if not tidbyt.ha_configured():
        log("  HA_URL/HA_TOKEN not set - skipping push")
        return 1
    try:
        lock = tidbyt.ha_state(LOCK_ENTITY)["state"]
        home = {"on": True, "off": False}.get(tidbyt.ha_state(OCCUPANCY_ENTITY)["state"])
    except Exception as e:
        log(f"  IW HA unreachable ({e}) - skipping push")
        return 1
    try:
        elevation = float(tidbyt.ha_state("sun.sun")["attributes"]["elevation"])
    except Exception:
        elevation = None
    log("house: pushed")
    return tidbyt.show(frames(lock, home, elevation), INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
