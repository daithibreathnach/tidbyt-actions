#!/usr/bin/env python3
"""
House device batteries Tidbyt display (IW Home Assistant) -- slot `batteries`.

Scene 1: the device with the LOWEST battery, the one to deal with next: a cell filling with
sloshing charge. The small figure top right is green when someone is in the family room.
Scene 2: every device side by side. Phones, watches and the car are not included.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import pixelfont as P, stage as S, tidbyt, weatherart as A  # noqa: E402

INSTALLATION_ID = "batteries"
# (log name, short name, entity). The family-room presence sensor runs on USB, so its battery
# reading is a phantom and is left out.
DEVICES = [
    ("Front door lock", "LOCK", "sensor.front_door_battery"),
    ("Button", "BUTTON", "sensor.button_battery"),
    ("Temp/humid sensor", "CLIMATE", "sensor.temperature_and_humidity_sensor_battery"),
    ("Sonos Move", "SONOS", "sensor.sonos_move_battery"),
]
PRESENCE_ENTITY = "binary_sensor.everything_presence_lite_8fab28_occupancy"


def level_color(p):
    return (255, 66, 66) if p < 20 else (250, 150, 44) if p < 40 else (72, 214, 112)


def _presence():
    try:
        return {"on": True, "off": False}.get(tidbyt.ha_state(PRESENCE_ENTITY)["state"])
    except Exception:
        return None


def scene_lowest(name, pct, someone, n=100):
    col, rng = level_color(pct), random.Random(3)
    bubbles = [(rng.randrange(3, 20), rng.random() * 20, .2 + rng.random() * .3) for _ in range(7)]
    out = []
    for f in range(n):
        img, d = S.canvas()
        level = pct * S.ease(f / 34)
        shell = (255, 66, 66) if pct < 20 and f % 14 < 7 else (150, 158, 176)
        d.rectangle([8, 0, 15, 2], fill=shell)
        d.rectangle([1, 2, 22, 31], outline=shell)
        full = 27 * level / 100
        for x in range(3, 21):
            top = 30 - full + math.sin(x * .5 + f * .22) * (.9 if 3 < level < 97 else 0)
            for y in range(max(4, round(top)), 30):
                d.point([(x, y)], fill=A.mix(A.mix(col, (255, 255, 255), .45 if y - top < 1 else 0), (0, 0, 0), (y - 4) / 60))
        for bx, by, v in bubbles:
            y = 29 - (by + f * v) % 26
            if y > 31 - full:
                d.point([(bx, round(y))], fill=A.mix(col, (255, 255, 255), .6))
        if pct < 40:                                             # a bolt asking to be charged
            if f % 20 < 12:
                d.line([13, 9, 9, 16], fill=(255, 230, 90))
                d.line([9, 16, 14, 16], fill=(255, 230, 90))
                d.line([14, 16, 10, 23], fill=(255, 230, 90))
        P.prose(d, 26, 0, "Lowest", S.DIM)
        s = str(round(level))
        if len(s) < 3:
            P.big(d, 26, 8, s, col)
            P.text(d, 26 + 12 * len(s), 15, "%", col)
        else:
            P.text(d, 26, 12, s + "%", col)
        if f > 12:
            P.prose(d, min(26, 64 - P.prose_w(name)), 25, name, S.WHITE)
        if someone is not None:
            S.person(d, 58, 6, (72, 214, 112) if someone else (62, 68, 82))
        out.append(img)
    return out


def scene_all(rows, n=76):
    out = []
    for f in range(n):
        img, d = S.canvas()
        for i, (name, p) in enumerate(rows):
            x, k = i * 16 + 2, S.ease((f - i * 5) / 22)
            d.rectangle([x + 4, 0, x + 7, 0], fill=(150, 158, 176))
            d.rectangle([x, 1, x + 11, 17], outline=(110, 118, 136))
            if p is None:
                P.text(d, x + 3, 6, "?", S.DIM)
            else:
                h, col = p / 100 * 14 * k, level_color(p)
                for s in range(5):                               # five lit segments
                    y1 = 16 - s * 3
                    if h >= s * 3 + 1:
                        glow = .35 if f > 40 and (f // 3 - i * 2) % 16 == s else 0
                        d.rectangle([x + 2, y1 - 1, x + 9, y1], fill=A.mix(col, (255, 255, 255), glow))
                s = str(round(p))
                P.small(d, x + 6 - P.small_w(s) // 2, 19, s, S.WHITE)
        i = min(len(rows) - 1, f * len(rows) // n)               # name each in turn
        x = i * 16 + 2
        w = P.prose_w(rows[i][0])
        P.prose(d, max(0, min(64 - w, x + 6 - w // 2)), 25, rows[i][0], S.DIM if rows[i][1] is None else level_color(rows[i][1]))
        out.append(img)
    return out


def run_once(log=print):
    if not tidbyt.ha_configured():
        log("  HA_URL/HA_TOKEN not set - skipping push")
        return 1
    try:
        rows = [(log_name, short, tidbyt.ha_float(ent)) for log_name, short, ent in DEVICES]
    except Exception as e:
        log(f"  IW HA unreachable ({e}) - skipping push")
        return 1
    valid = [r for r in rows if r[2] is not None]
    if not valid:
        log("  no battery readings - skipping push")
        return 1
    low = min(valid, key=lambda r: r[2])
    log(f"lowest battery: {low[0]} {round(low[2])}%")             # presence is drawn, never logged
    fr = S.join(scene_lowest(low[1], low[2], _presence()), scene_all([r[1:] for r in rows]))
    return tidbyt.show(fr, INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
