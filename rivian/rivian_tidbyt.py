#!/usr/bin/env python3
"""
Rivian R1S "SAOIRSE" Tidbyt display (Home Assistant) -- slot `rivianr1s`.

The car in the desert under the real sun: rolling when it is driving, plugged in with charge
running up the cable when it is charging, parked otherwise. Below: battery bar and %, with a
tick at the charge limit, then range in km and cabin temperature taking turns.
Bar colour: red < 20 %, yellow < 70 %, green from 70 %.
Only the battery % and cabin temperature are logged; what the car is doing is not.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import pixelfont as P, stage as S, tidbyt, weatherart as A  # noqa: E402

INSTALLATION_ID = "rivianr1s"
SOC = "sensor.saoirse_battery_state_of_charge"
LIMIT = "sensor.saoirse_battery_state_of_charge_limit"
RANGE = "sensor.saoirse_estimated_vehicle_range"
CABIN = ("sensor.saoirse_cabin_temperature", "sensor.saoirse_driver_temperature")
BODY, GLASS = (84, 128, 112), (24, 34, 46)


def soc_color(pct):
    return (255, 66, 66) if pct < 20 else (244, 204, 56) if pct < 70 else (72, 214, 112)


def _car(d, x, y, f, moving, L):
    """30 x 13 side view, nose to the right."""
    body = A.mix(A.mix(BODY, (0, 0, 0), .3), A.mix(BODY, (255, 255, 255), .12), L)
    d.rectangle([x, y + 4, x + 29, y + 9], fill=body)
    d.polygon([(x + 1, y + 4), (x + 2, y), (x + 19, y), (x + 23, y + 4)], fill=body)
    for a, b in ((3, 7), (9, 13), (15, 18)):
        d.rectangle([x + a, y + 1, x + b, y + 3], fill=GLASS)
    d.point([(x + 19, y + 2), (x + 19, y + 3), (x + 20, y + 3)], fill=GLASS)
    d.line([x + 3, y - 1, x + 18, y - 1], fill=A.mix(body, (0, 0, 0), .4))
    d.line([x, y + 6, x + 29, y + 6], fill=A.mix(body, (0, 0, 0), .2))
    d.line([x, y + 5, x, y + 6], fill=(255, 50, 50))
    d.line([x + 29, y + 4, x + 29, y + 7], fill=(255, 250, 215))  # the tall oval headlight
    for wx in (x + 6, x + 23):
        d.ellipse([wx - 3, y + 6, wx + 3, y + 12], fill=(16, 16, 20))
        a = f * .7 if moving else .6
        d.point([(wx, y + 9), (round(wx + 1.6 * math.cos(a)), round(y + 9 + 1.6 * math.sin(a))),
                 (round(wx - 1.6 * math.cos(a)), round(y + 9 - 1.6 * math.sin(a)))], fill=(170, 176, 186))


def frames(soc, limit=None, km=None, cabin=None, driving=False, charging=False, plugged=False, elevation=None, n=160):
    L, col = S.sun_light(elevation), soc_color(soc)
    out = []
    for f in range(n):
        img, d = S.canvas()
        A.sky(d, 64, 21, L)
        A.stars(d, 64, 10, f, L, 16)
        roll = f * 1.0 if driving else 0
        for x in range(64):                                      # two ridges sliding at different speeds
            a = 15 - 4 * abs(math.sin((x + roll * .25) * .07)) - 1.5 * math.sin((x + roll * .25) * .23)
            d.line([x, round(a), x, 19], fill=A.mix((40, 30, 62), (158, 112, 104), L))
        d.rectangle([0, 18, 63, 20], fill=A.mix((40, 38, 50), (108, 104, 108), L))
        for x in range(-8, 72, 10):
            q = x - int(roll * 1.6) % 10
            d.line([q, 20, q + 4, 20], fill=A.mix((90, 86, 80), (230, 220, 170), L))
        for i in range(3):                                       # desert scrub going by
            q = (i * 27 + 9 - roll * 1.1) % 74 - 6
            d.line([q, 16, q, 18], fill=A.mix((26, 70, 50), (60, 120, 60), L))
            d.point([(q - 1, 16), (q + 1, 17)], fill=A.mix((26, 70, 50), (60, 120, 60), L))
        x0 = 17 if not driving else 15 + round(2 * math.sin(f * .05))
        arrive = -34 + (x0 + 34) * S.ease(f / 30) if not driving else x0
        x = round(arrive)
        moving = driving or f < 30
        y = 7 + (1 if moving and f // 4 % 5 == 0 else 0)
        if L < .35:                                              # headlights
            for i in range(30, 30 + 12):
                d.line([x + i, y + 6 - (i - 30) // 4, x + i, y + 7 + (i - 30) // 4], fill=A.mix((250, 240, 170), (30, 26, 50), .35 + (i - 30) / 18))
        _car(d, x, y, f, moving, L)
        if (charging or plugged) and f >= 30:
            d.rectangle([4, 8, 8, 18], fill=(196, 202, 212))
            d.rectangle([5, 9, 7, 11], fill=S.GREEN if charging and f % 20 < 12 else (30, 60, 44))
            pts = [(9, 13), (10, 15), (12, 16), (14, 15), (16, 13), (17, 12)]
            d.line(pts, fill=(60, 64, 74))
            if charging:
                for p in range(0, 6, 3):
                    d.point([pts[(f // 3 + p) % 6]], fill=(120, 255, 170))
        S.outlined(d, 2, 0, "SAOIRSE", S.WHITE, A.mix((6, 6, 18), (30, 60, 100), L)) if f > 24 else None
        # gauges
        d.rectangle([0, 21, 63, 31], fill=(0, 0, 0))
        level = soc * S.ease((f - 6) / 40)
        d.rectangle([0, 21, 63, 23], fill=(30, 34, 44))
        w = round(63 * level / 100)
        if w:
            d.rectangle([0, 21, w, 23], fill=col)
        if charging:
            q = w + (f * 2) % max(6, 64 - w)
            d.line([w, 22, min(63, q), 22], fill=A.mix(col, (0, 0, 0), .4))
        if limit:
            d.line([round(63 * limit / 100), 21, round(63 * limit / 100), 23], fill=(255, 255, 255))
        P.text(d, 1, 25, f"{round(level)}%", col)
        bits = [b for b in ((f"{round(km)} km", S.WHITE) if km is not None else None,
                            (f"{round(cabin)}", A.temp_colour(cabin)) if cabin is not None else None) if b]
        if bits:
            i = min(len(bits) - 1, f * len(bits) // n)
            s, c = bits[i]
            if s.endswith("km"):
                S.prose_r(d, 25, s, c, 62)
            else:
                P.text(d, 54, 25, "C", c)
                P.degree(d, 50, 25, c)
                S.prose_r(d, 25, s, c, 48)
                S.prose_r(d, 25, "in", S.DIM, 46 - P.prose_w(s) - 2)
        out.append(img)
    return out


def run_once(log=print):
    if not tidbyt.ha_configured():
        log("  HA_URL/HA_TOKEN not set - skipping push")
        return 1

    def state(e):
        try:
            return tidbyt.ha_state(e)["state"]
        except Exception:
            return None
    try:
        soc = tidbyt.ha_float(SOC)
    except Exception as e:
        log(f"  HA unreachable ({e}) - skipping push")
        return 1
    if soc is None or not 0 <= soc <= 100:
        log("  no Rivian battery reading - skipping push")
        return 1
    cabin = next((v for v in map(tidbyt.ha_float, CABIN) if v is not None and -60 <= v <= 160), None)
    try:
        elevation = float(tidbyt.ha_state("sun.sun")["attributes"]["elevation"])
    except Exception:
        elevation = None
    log(f"rivianr1s: {round(soc)}%" + (f", {round(cabin)}C" if cabin is not None else ""))
    fr = frames(soc, tidbyt.ha_float(LIMIT), tidbyt.ha_float(RANGE), cabin,
                state("sensor.saoirse_gear_selector") in ("drive", "reverse"),
                state("binary_sensor.saoirse_charging_status") == "on",
                state("binary_sensor.saoirse_charger_connection") == "on", elevation)
    return tidbyt.show(fr, INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
