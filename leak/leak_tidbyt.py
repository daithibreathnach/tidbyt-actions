#!/usr/bin/env python3
"""
IW water monitor Tidbyt display (Droplet flow meter via Home Assistant) -- slot `leaksensor`.

OK       a calm pool under a tap: still when nothing runs, a stream matching the live flow
ALERT    red, flashing, the water rising up the screen
OFFLINE  the meter isn't reporting; never shown as OK, because then nobody is watching
Flow is shown in litres a minute.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import pixelfont as P, stage as S, tidbyt, weatherart as A  # noqa: E402

INSTALLATION_ID = "leaksensor"
ALERTS = ("binary_sensor.garage_droplet_d2f4_high_flow_alert", "binary_sensor.garage_droplet_d2f4_unusual_flow_alert")
FLOW_ENTITY = "sensor.droplet_d2f4_flow_rate"        # US gallons a minute
SERVER_ENTITY = "sensor.droplet_d2f4_server_status"  # "connected"
LITRES = 3.785412
WATER = (52, 140, 230)


def status(alerts, server):
    """Any alert wins; OK only when the meter is connected and both alarms are readable."""
    if "on" in alerts:
        return "ALERT"
    return "OK" if server == "connected" and all(a == "off" for a in alerts) else "OFFLINE"


def _tap(d, x, y, col):
    d.rectangle([x - 9, y + 2, x + 2, y + 5], fill=col)
    d.rectangle([x, y + 5, x + 3, y + 8], fill=col)
    d.line([x - 4, y, x + 1, y], fill=A.mix(col, (255, 255, 255), .4))
    d.line([x - 2, y, x - 2, y + 2], fill=col)


def _pool(d, f, top, tint, rough=1.0):
    for x in range(64):
        y = top + math.sin(x * .28 + f * .13) * .8 * rough + math.sin(x * .11 - f * .09) * .7 * rough
        for yy in range(max(0, round(y)), 32):
            d.point([(x, yy)], fill=A.mix(A.mix(tint, (255, 255, 255), .5) if yy == round(y) else tint, (2, 8, 30), min(.75, max(0, yy - y) / 12)))


def _boat(d, x, y):
    d.line([x - 3, y, x + 3, y], fill=(240, 236, 220))
    d.line([x - 2, y + 1, x + 2, y + 1], fill=(200, 196, 180))
    for i in range(3):
        d.line([x, y - 1 - i, x + 2 - i, y - 1 - i], fill=(250, 248, 238))


def scene_ok(flow, n=150):
    running = flow is not None and flow >= .1
    width = 0 if not running else 1 if flow < 4 else 2 if flow < 12 else 3
    out = []
    for f in range(n):
        img, d = S.canvas((3, 7, 16))
        _tap(d, 9, 0, (150, 160, 178))
        _pool(d, f, 28, WATER, 1.3 if running else .8)
        if running:
            for y in range(9, 29):
                for i in range(width):
                    lit = (y - f * 2 + i * 3) % 7 < 2
                    d.point([(10 + i, y)], fill=(200, 230, 255) if lit else (90, 170, 245))
            for i in range(4):
                a = (f * .5 + i * 1.7) % 6
                d.point([(round(11 + (i - 1.5) * a * .7), round(27 - a + a * a * .3))], fill=(190, 225, 255))
        else:                                                    # one bead that never falls
            glint = f % 60
            d.point([(10, 9), (11, 9)], fill=(90, 170, 245))
            if glint < 6:
                d.point([(11, 9)], fill=(255, 255, 255))
        bx = 50 + 5 * math.sin(f * .03)
        _boat(d, round(bx), round(27 + math.sin(f * .1) * .9))
        P.big(d, 21, 1, "OK", S.GREEN, (3, 7, 16))
        if f > 8:                                                # a tick drawn beside it
            for i in range(min(10, (f - 8) // 2)):
                x, y = (47 + i, 7 + i) if i < 4 else (50 + i - 3, 10 - (i - 3))
                d.rectangle([x, y, x + 1, y + 1], fill=S.GREEN)
        s = "no flow" if flow is not None and not running else "-- L/min" if flow is None else f"{flow:.1f} L/min"
        P.prose(d, min(21, 64 - P.prose_w(s)), 16, s, (150, 200, 240))
        out.append(img)
    return out


def scene_alert(flow, n=150):
    rng = random.Random(5)
    drops = [(rng.randrange(64), rng.random() * 32, 1 + rng.random()) for _ in range(14)]
    out = []
    for f in range(n):
        on = f % 16 < 9
        img, d = S.canvas((70, 0, 6) if on else (14, 0, 4))
        for x, y, v in drops:
            yy = (y + f * v) % 34
            d.line([x, yy - 2, x, yy], fill=(110, 180, 250))
        _pool(d, f, 30 - 6 * S.ease(f / 60), (60, 130, 235), 1.8)
        S.outlined(d, 5, 1, "WATER", S.WHITE, (30, 0, 4))
        s = "ALERT"
        P.big(d, 3, 9, s, (255, 255, 255) if on else S.RED, (60, 0, 4))
        t = "flow --" if flow is None else f"{flow:.0f} L/min"
        S.outlined(d, 62 - P.prose_w(t), 1 if P.prose_w(t) < 28 else 24, t, (255, 226, 120), (30, 0, 4))
        if f % 16 < 9:
            d.rectangle([0, 0, 63, 31], outline=S.RED)
        out.append(img)
    return out


def scene_offline(n=100):
    out = []
    for f in range(n):
        img, d = S.canvas()
        _tap(d, 9, 0, (84, 90, 104))
        for x in range(0, 64):                                   # a flat, dashed line instead of water
            if (x + f // 4) % 6 < 3:
                d.point([(x, 29)], fill=(90, 80, 50))
        P.prose(d, 24, 1, "Water", S.DIM)
        S.text_c(d, 12, "OFFLINE", S.AMBER if f % 24 < 16 else (120, 84, 24), 16, 64)
        S.prose_c(d, 21, "meter silent", S.DIM)
        out.append(img)
    return out


def frames(state, flow):
    return scene_alert(flow) if state == "ALERT" else scene_offline() if state == "OFFLINE" else scene_ok(flow)


def run_once(log=print):
    if not tidbyt.ha_configured():
        log("  HA_URL/HA_TOKEN not set - skipping push")
        return 1
    try:
        server = tidbyt.ha_state(SERVER_ENTITY)["state"]
        flow = tidbyt.ha_float(FLOW_ENTITY)
        alerts = []
        for e in ALERTS:
            try:
                alerts.append(tidbyt.ha_state(e)["state"])
            except Exception:
                alerts.append(None)
    except Exception as e:
        log(f"  IW HA unreachable ({e}) - skipping push")
        return 1
    state, flow = status(alerts, server), None if flow is None else max(0, flow * LITRES)
    log(f"water: {state} flow={'--' if flow is None else round(flow, 1)} L/min server={server}")
    return tidbyt.show(frames(state, flow), INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
