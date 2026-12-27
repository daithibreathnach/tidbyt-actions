#!/usr/bin/env python3
"""
IW pool -- slot `pool`, via the Home Assistant bridge.

  1. Poolside, in the real daylight. Somebody suited to the water temperature walks
     the diving board and jumps: a penguin (cold), a rubber duck (cool) or a
     swimmer (warm). The pool glows at night when its light is on.
  2. Under water: the pump turning (or stopped), its hours so far today, and a flame
     or a sun if a heater is running.

The pool thermometer only works while the pump runs, and reads falsely cold for the
first minutes after it starts, so the last settled reading is kept, with its time.
The pool light is drawn but never logged (public repo).
"""
import datetime as dt
import json
import math
import os
import random
import sys
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt, weatherart as art  # noqa: E402
from lib.pixelfont import text, small, small_w, degree  # noqa: E402

INSTALLATION_ID = "pool"
TEMP, PUMP = "sensor.pool_temp", "switch.pool_pump"
TZ = ZoneInfo("America/Los_Angeles")
SETTLE = dt.timedelta(minutes=15)       # pump running this long before a reading counts

FRAME_MS = 50
DIVE_F, UNDER_F = 112, 70
WHITE, DIM = (240, 244, 250), (125, 135, 155)
GREEN, RED = (80, 215, 120), (255, 100, 80)

PENGUIN = (["..kkk..", ".kkwkw.", ".kkkooo", "kkwwwk.", "kkwwwk.", ".kwwwk.", ".oo.oo."],
           ["..kkk..", ".kkwkw.", ".kkkooo", ".kwwwkk", ".kwwwkk", ".kwwwk.", "..ooo.."])
DUCK = (["...yyy.", "...ykyo", "...yyy.", "y.yyyy.", "yyyYYyy", ".yyyyy."],) * 2
SWIMMER = (["..hh..", "..ss..", ".ssss.", "s.ss.s", "..rr..", "..rr..", ".s..s."],
           ["..hh..", "..ss..", ".ssss.", ".sssss", "..rr..", "..rr..", "..ss.."])
INK = {"k": (44, 50, 78), "w": (244, 246, 250), "o": (255, 150, 40), "y": (255, 214, 50), "Y": (225, 165, 25),
       "h": (110, 66, 36), "s": (236, 176, 132), "r": (232, 60, 70)}


# --- data ----------------------------------------------------------------------
def last_reading(now):
    """(Celsius, when) of the newest settled reading in the past two days, or (None, None)."""
    q = urllib.parse.urlencode({"filter_entity_id": f"{TEMP},{PUMP}", "end_time": now.isoformat()})
    url = (os.environ["HA_URL"].rstrip("/") + "/api/history/period/"
           + urllib.parse.quote((now - dt.timedelta(hours=48)).isoformat()) + "?minimal_response&no_attributes&" + q)
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + os.environ["HA_TOKEN"]})
    with urllib.request.urlopen(req, timeout=20) as r:
        rows = {h[0]["entity_id"]: h for h in json.load(r) if h}
    return settled(rows.get(TEMP, []), rows.get(PUMP, []), now)


def settled(temps, pump, now):
    at = lambda x: dt.datetime.fromisoformat(x["last_changed"]).astimezone(TZ)
    starts = [at(b) for a, b in zip(pump, pump[1:]) if b["state"] == "on" and a["state"] == "off"]
    best = (None, None)
    for i, x in enumerate(temps):
        try:
            c = float(x["state"])
        except (TypeError, ValueError):
            continue
        until = at(temps[i + 1]) if i + 1 < len(temps) else now     # a reading holds until the next one
        started = max([t for t in starts if t <= until], default=None)
        if started is None or until - started >= SETTLE:
            best = (c, until)
    return best


def fetch(now=None):
    now = now or dt.datetime.now(TZ)
    onoff = lambda e: {"on": True, "off": False}.get(tidbyt.ha_state(e)["state"])
    s = {"pump": onoff(PUMP), "heat": onoff("switch.pool_heater"), "solar": onoff("switch.solar_heater"),
         "lit": False, "hours": tidbyt.ha_float("sensor.pool_pump_runtime_today")}
    try:
        s["temp"], s["when"] = last_reading(now)
    except Exception as e:
        print(f"  no pool history ({type(e).__name__}) - using the live reading")
        s["temp"], s["when"] = tidbyt.ha_float(TEMP), now
    if s["when"] and now - s["when"] < dt.timedelta(minutes=20):
        s["when"] = None                                             # current, so no time shown
    try:
        s["lit"] = tidbyt.ha_state("light.pool_light")["state"] == "on"
        sun = tidbyt.ha_state("sun.sun")
        t = lambda k: dt.datetime.fromisoformat(sun["attributes"][k]).astimezone(TZ)
        day, up = dt.timedelta(days=1), sun["state"] == "above_horizon"
        rise = t("next_rising") - (day if up or t("next_rising").date() > now.date() else dt.timedelta(0))
        sset = t("next_setting") - (day if t("next_setting").date() > now.date() else dt.timedelta(0))
        s["light"], s["day"], s["up"] = art.daylight(now, rise, sset), max(0, min(1, (now - rise) / (sset - rise))), up
    except Exception as e:
        print(f"  no sun position ({type(e).__name__}) - drawing a daytime pool")
        s["light"], s["day"], s["up"] = 1, .5, True
    return s


# --- drawing -------------------------------------------------------------------
def cast(c):
    """(sprite, verdict) for the water temperature."""
    if c is None:
        return DUCK, "NO DATA"
    return ((PENGUIN, "PENGUIN OK") if c < 16 else (DUCK, "DUCKS ONLY") if c < 22 else
            (SWIMMER, "REFRESHING") if c < 26 else (SWIMMER, "JUMP IN!") if c < 32 else (SWIMMER, "HOT TUB!"))


def _sprite(d, x, y, rows, cut=99, flip=False):
    """Draw rows with the feet on y; nothing below the line `cut`."""
    for j, row in enumerate(rows):
        for i, c in enumerate(row[::-1] if flip else row):
            q = round(y) - len(rows) + 1 + j
            if c in INK and q < cut:
                d.point([(round(x) + i, q)], fill=INK[c])


def _clock(t):
    return f"{t.hour % 12 or 12}:{t.minute:02d}{'am' if t.hour < 12 else 'pm'}"


SURFACE, BOARD = 18, 14


def dive_frames(s):
    who, verdict = cast(s["temp"])
    L = s["light"]
    glow = s["lit"] and L < .5
    t = "--" if s["temp"] is None else str(round(s["temp"]))
    col = art.temp_colour(s["temp"])
    rng = random.Random(2)
    drops = [(rng.uniform(-1.3, 1.3), rng.uniform(1.2, 2.6)) for _ in range(22)]
    out = []
    for f in range(DIVE_F):
        img = Image.new("RGB", (tidbyt.W, tidbyt.H))
        view = Image.new("RGB", (64, 17))                            # rows 8-24 of the display
        v = ImageDraw.Draw(view)
        art.sky(v, 64, 11, L)
        art.stars(v, 64, 6, f, L, 18)
        if s["up"]:
            art.sun(v, round(22 + 38 * s["day"]), round(8 - 5 * math.sin(math.pi * s["day"])), 2, f)
        else:
            art.moon(v, 45, 3, 2)
        art.ridge(v, 64, 10, [(30, 5, .35), (58, 7, .4)], art.mix((58, 42, 78), (150, 104, 92), L))
        art.palm(v, 60, 10, 6, art.mix((20, 84, 58), (30, 130, 62), L), round(math.sin(f * .1)))
        img.paste(view, (0, 8))
        d = ImageDraw.Draw(img)
        for y in range(SURFACE, 25):                                 # water, moving; lit from below at night
            for x in range(16, 64):
                k = (y - SURFACE) / 7
                deep = art.mix((60, 190, 225), (20, 110, 185), k)
                c = art.mix((8, 26, 60), deep, max(L, .15))
                if glow:
                    c = art.mix(c, (70, 235, 230), .75 - math.hypot((x - 42) / 26, (y - 24) / 8) * .55)
                if math.sin(x * .6 + y * 1.9 + f * .16) > .9:
                    c = art.mix(c, WHITE, .35)
                d.point([(x, y)], fill=c)
        stone = art.mix((70, 66, 80), (214, 196, 168), L)
        d.rectangle([0, 17, 15, 24], fill=stone)
        d.line([0, 17, 16, 17], fill=art.mix(stone, WHITE, .3))
        d.line([12, 15, 12, 17], fill=(150, 156, 170))
        bend = 1 if 54 <= f < 60 else 0
        d.line([5, BOARD + 1, 18, BOARD + 1], fill=(226, 232, 240))
        d.line([18, BOARD + 1 + bend, 26, BOARD + 1 + bend], fill=(226, 232, 240))

        if f < 34:                                                   # walk out along the board
            _sprite(d, -7 + f * .82, BOARD, who[f // 4 % 2])
        elif f < 54:                                                 # have a look; shiver if it is cold
            cold = s["temp"] is not None and s["temp"] < 16
            _sprite(d, 21 + (f % 2 if cold and f > 38 else 0), BOARD, who[0])
        elif f < 74:                                                 # jump
            k = (f - 54) / 20
            _sprite(d, 21 + 16 * k, BOARD - 26 * k * (1 - k) * 1.0 + 11 * k * k, who[1], cut=SURFACE + 1)
        else:                                                        # surface and swim off
            k = f - 74
            if k > 9:
                x = min(56, 36 + (k - 9) * .55)
                _sprite(d, x, SURFACE + 3 + round(math.sin(f * .3) * .6), who[0], cut=SURFACE + 1)
                d.line([x - 4, SURFACE + 1, x - 1, SURFACE + 1], fill=WHITE)
            for vx, vy in drops:
                x, y = 40 + vx * k, SURFACE - vy * k + .13 * k * k
                if y <= SURFACE and k < 26:
                    d.point([(round(x), round(y))], fill=(190, 235, 250))
        text(d, 0, 0, t, col)
        degree(d, len(t) * 6, 0, col)
        if s["when"]:
            lab = _clock(s["when"])
            small(d, 64 - small_w(lab), 1, lab, DIM)
        text(d, 0, 25, verdict, WHITE)
        out.append(img)
    return out


def under_frames(s):
    who, _v = cast(s["temp"])
    L = max(s["light"], .75 if s["lit"] else .25)
    on = s["pump"]
    rng = random.Random(6)
    bubbles = [(rng.random() * 40, rng.random() * 17, .25 + rng.random() * .4) for _ in range(20)]
    out = []
    for f in range(UNDER_F):
        img = Image.new("RGB", (tidbyt.W, tidbyt.H))
        d = ImageDraw.Draw(img)
        for y in range(8, 25):
            for x in range(64):
                ray = .12 if math.sin((x + y * .7) * .28 + f * .03) > .6 else 0
                d.point([(x, y)], fill=art.mix((4, 14, 40), (36, 140, 200), L * (1 - (y - 8) / 26) + ray * L))
        cx, cy, a = 9, 16, f * .32 if on else .5                     # the pump
        d.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], fill=(26, 32, 48), outline=(150, 160, 178))
        for q in range(5):
            b = a + q * 2 * math.pi / 5
            for r in range(1, 7):
                w = b + r * .13
                d.point([(round(cx + math.cos(w) * r), round(cy + math.sin(w) * r))], fill=GREEN if on else (96, 104, 122))
        d.rectangle([cx - 1, cy - 1, cx + 1, cy + 1], fill=(200, 208, 220))
        if on:                                                       # the stream it pushes out
            for x, y, v in bubbles:
                q = 18 + (x + f * v * 2.6) % 46
                d.point([(round(q), 16 + round(math.sin(q * .3 + y) * (1 + (q - 18) * .14)))], fill=(200, 240, 252))
        else:
            for x, y, v in bubbles[:6]:
                d.point([(round(20 + x), round(24 - (y + f * v * .5) % 16))], fill=(120, 170, 200))
        x = 70 - f * .62                                             # the swimmer after a fish
        _sprite(d, x + 4, 20 + math.sin(f * .16) * 1.6, who[f // 5 % 2], flip=True)
        fx, fy = round(x - 7), round(17 + math.sin(f * .22) * 2)
        d.line([fx, fy, fx + 3, fy], fill=(255, 130, 60))
        d.point([(fx + 1, fy - 1), (fx + 1, fy + 1), (fx + 4, fy - 1), (fx + 4, fy + 1)], fill=(255, 170, 80))
        d.rectangle([0, 0, 63, 7], fill=(0, 0, 0))
        d.rectangle([0, 25, 63, 31], fill=(0, 0, 0))
        text(d, 0, 0, "PUMP " + {True: "ON", False: "OFF"}.get(on, "?"), {True: GREEN, False: RED}.get(on, DIM))
        if s["heat"]:
            for i, h in enumerate((3, 5, 7, 5, 3)):
                h -= (f // 3 + i) % 2
                d.line([57 + i, 7 - h, 57 + i, 6], fill=(255, 110 + h * 12, 30))
        elif s["solar"]:
            art.sun(d, 59, 3, 1, f)
        if s["hours"] is not None:
            text(d, 0, 25, f"{s['hours']:.1f}h TODAY", WHITE)
        out.append(img)
    return out


def build_frames(s):
    return dive_frames(s) + under_frames(s)


def run_once(log=print):
    if not tidbyt.ha_configured():
        log("  HA_URL/HA_TOKEN not set - skipping push")
        return 1
    try:
        s = fetch()
    except Exception as e:
        log(f"  IW HA unreachable ({type(e).__name__}) - skipping push")
        return 1
    log(f"pool: {None if s['temp'] is None else round(s['temp'])}C pump={s['pump']} heater={s['heat']}")
    fr = build_frames(s)
    if os.environ.get("SAVE_PREVIEW"):
        fr[45].save("preview.png")
    # PIN_FOREGROUND=<device label> shows the card on that one display right now.
    pin = os.environ.get("PIN_FOREGROUND")
    opts = {"background": False, "only": pin} if pin else {}
    return tidbyt.push_frames(fr, INSTALLATION_ID, frame_ms=FRAME_MS, log=log, **opts)


if __name__ == "__main__":
    sys.exit(run_once())
