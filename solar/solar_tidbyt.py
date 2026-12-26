#!/usr/bin/env python3
"""
IW solar Tidbyt display -- slot `solarprod`.

Three short scenes, all from live Home Assistant data:
  1. The day. The sun rides today's real power curve from sunrise to now, with
     yesterday's curve as a dotted ghost ahead of it. Power now, energy so far.
  2. The roof. All 24 panels, grouped by roof plane (new array, south, west), each
     lit by its own output, with each plane's kW underneath. A panel making under a
     quarter of its plane's typical output is flagged red and drops the count.
  3. The drive. How far today's energy would take Saoirse (the Rivian), using the
     car's own range and battery figures.
After dark, scene 2 becomes the sleeping sun and tomorrow's sunrise time.

HA is reached over the tailnet (the Actions runner joins it in the workflow).
Env: HA_URL (http://<tailnet-ip>:8123), HA_TOKEN, plus the Tidbyt device tokens.
Only solar figures are logged; nothing about the car or the house (public repo).
"""
import os
import sys
import json
import math
import random
import datetime as dt
import urllib.parse
import urllib.request
from statistics import median
from zoneinfo import ZoneInfo
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402
from lib.pixelfont import text, small, small_w  # noqa: E402

INSTALLATION_ID = "solarprod"
TZ = ZoneInfo("America/Los_Angeles")
POWER = "sensor.solar_total_power"   # W, both arrays
TODAY = "sensor.solar_total_today"   # kWh today

# Last four digits of each microinverter serial, by roof plane, in display order.
PLANES = [
    ("new", ["9883", "9125", "6678", "4511", "9120",
             "2155", "4640", "2130", "5727", "5701"], 5),
    ("south", ["8192", "9047", "9204", "2804",
               "0037", "1204", "6456"], 4),
    ("west", ["7316", "1781", "3137", "9549",
              "3389", "7531", "3829"], 4),
]

FRAME_MS = 50
DAY_F, ROOF_F, DRIVE_F = 72, 60, 54     # frames per scene

WHITE = (240, 244, 250)
GOLD = (255, 196, 40)
AMBER = (255, 170, 40)
GREEN = (80, 215, 120)
RED = (255, 60, 50)
DIM = (110, 120, 140)


# --- data --------------------------------------------------------------------
def _ha(path):
    req = urllib.request.Request(os.environ["HA_URL"].rstrip("/") + path,
                                 headers={"Authorization": "Bearer " + os.environ["HA_TOKEN"]})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def _num(v):
    try:
        v = float(v)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def _energy(curve):
    """kWh under a [(time, W)] curve."""
    return sum(p * (t1 - t0).total_seconds() for (t0, p), (t1, _) in zip(curve, curve[1:])) / 3.6e6


def fetch(now=None):
    now = now or dt.datetime.now(TZ)
    states = {s["entity_id"]: s for s in _ha("/api/states")}
    val = lambda e: _num(states.get(e, {}).get("state"))
    power = val(POWER)
    if power is None:
        raise ValueError("no solar power reading")

    sun = states["sun.sun"]
    up = sun["state"] == "above_horizon"
    t = lambda k: dt.datetime.fromisoformat(sun["attributes"][k]).astimezone(TZ)
    day = dt.timedelta(days=1)
    next_rise = t("next_rising")
    rise = next_rise - day                               # of the day being shown
    sset = t("next_setting") if up else t("next_setting") - day

    today, before = [], []
    try:
        q = urllib.parse.urlencode({"filter_entity_id": POWER, "end_time": now.isoformat()})
        hist = _ha("/api/history/period/" + urllib.parse.quote((rise - day).isoformat())
                   + "?minimal_response&no_attributes&" + q)
        pts = [(dt.datetime.fromisoformat(x["last_changed"]).astimezone(TZ), _num(x["state"]))
               for x in (hist[0] if hist else [])]
        pts = [(a, p) for a, p in pts if p is not None]
        today = [(a, p) for a, p in pts if rise <= a <= sset]
        before = [(a + day, p) for a, p in pts if rise - day <= a <= sset - day]
    except Exception as e:
        print(f"  no solar history ({type(e).__name__}) - drawing without the curve")
    if up:
        today.append((now, power))

    # The daily counter keeps yesterday's total until it resets, so check it against the curve.
    kwh, made = val(TODAY), _energy(today)
    if today and (kwh is None or abs(kwh - made) > 1 + .15 * made):
        kwh = made

    inverter = {e[-4:]: e for e in states if e.startswith("sensor.inverter_")}
    planes = [(name, [val(inverter.get(s)) for s in serials], cols) for name, serials, cols in PLANES]

    km = None
    soc, cap, rng = (val("sensor.saoirse_battery_state_of_charge"), val("sensor.saoirse_battery_capacity"),
                     val("sensor.saoirse_estimated_vehicle_range"))
    unit = states.get("sensor.saoirse_estimated_vehicle_range", {}).get("attributes", {}).get("unit_of_measurement")
    if kwh and soc and cap and rng and soc >= 10 and unit in ("km", "mi"):
        per = rng * (1.609344 if unit == "mi" else 1) / (cap * soc / 100)
        if 1.5 < per < 6:
            km = kwh * per
    return {"power": power, "kwh": kwh or 0, "up": up, "rise": rise, "set": sset, "next_rise": next_rise,
            "now": now, "today": today, "before": before, "planes": planes, "km": km}


# --- drawing -----------------------------------------------------------------
def _mix(a, b, k):
    k = max(0.0, min(1.0, k))
    return tuple(round(p + (q - p) * k) for p, q in zip(a, b))


def _blank():
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    return img, ImageDraw.Draw(img)


def _sky(d, top, bottom, light):
    """light 0 = night, 1 = midday."""
    for y in range(top, bottom + 1):
        k = (y - top) / max(1, bottom - top)
        dusk = _mix((40, 22, 70), (190, 78, 40), k)
        noon = _mix((14, 58, 128), (58, 120, 178), k)
        d.line([0, y, 63, y], fill=_mix((4, 6, 20), dusk, light * 2) if light < .5 else _mix(dusk, noon, light * 2 - 1))


def _sun(d, x, y, r, f, shades=False):
    for i in range(8):
        a = i * math.pi / 4 + f * .05
        r1 = r + 2 + (1 if (f // 5 + i) % 2 else 0)
        d.point([(round(x + math.cos(a) * r1), round(y + math.sin(a) * r1))], fill=(255, 150, 30))
    d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 214, 60))
    if shades:
        d.line([x - r, y - 1, x + r, y - 1], fill=(20, 20, 30))
        d.rectangle([x - 3, y - 1, x - 1, y], fill=(20, 20, 30))
        d.rectangle([x + 1, y - 1, x + 3, y], fill=(20, 20, 30))
        d.line([x - 1, y + 2, x + 1, y + 2], fill=(170, 90, 20))


def _palm(d, x, y, h, col):
    d.line([x, y - h, x, y], fill=col)
    d.point([(x - 1, y - h), (x + 1, y - h), (x - 2, y - h - 1), (x - 1, y - h - 1), (x + 1, y - h - 1), (x + 2, y - h - 1),
             (x - 3, y - h), (x + 3, y - h)], fill=col)


def _columns(curve, rise, span):
    """[(time, W)] -> average watts for each of the 64 columns (None where there is no data)."""
    cols, i, last = [], 0, None
    for x in range(64):
        end, got = rise + span * ((x + 1) / 64), []
        while i < len(curve) and curve[i][0] <= end:
            got.append(curve[i][1])
            i += 1
        last = sum(got) / len(got) if got else last
        cols.append(last if i < len(curve) or got else None)
    return cols


BASE = 24        # bottom row of the picture area


def day_frames(s):
    span = s["set"] - s["rise"]
    now_x = 63 if not s["up"] else max(0, min(63, int(64 * ((s["now"] - s["rise"]) / span))))
    cur = _columns(s["today"], s["rise"], span)
    ghost = _columns(s["before"], s["rise"], span)
    cur = [c if x <= now_x else None for x, c in enumerate(cur)]
    top_w = max([1000] + [c for c in cur + ghost if c])
    y_of = lambda w: BASE - round(w / top_w * 13)
    known = [c or 0 for c in cur[:now_x + 1]]
    total = sum(known) or 1
    shown = "TODAY" if s["now"].date() == s["rise"].date() else "YESTERDAY"
    move = 46
    out = []
    for f in range(DAY_F):
        k = min(1, (f + 1) / move)
        x_sun = round(now_x * (1 - (1 - k) ** 2))
        img, d = _blank()
        high = math.sin(math.pi * (x_sun + .5) / 64)
        _sky(d, 8, BASE, .25 + .75 * high)
        for x in range(64):                                     # San Jacinto-style ridge
            h = 4 + round(2.6 * math.sin(x * .13 + 1) + 1.6 * math.sin(x * .37))
            d.line([x, BASE - h, x, BASE], fill=_mix((30, 22, 48), (46, 58, 92), high))
        for x, w in enumerate(ghost):
            if w is not None and x > x_sun and x % 2 == 0:
                d.point([(x, y_of(w))], fill=(200, 205, 220))
        for x in range(x_sun + 1):
            w = cur[x]
            if w:
                y = y_of(w)
                for yy in range(y, BASE + 1):
                    d.point([(x, yy)], fill=_mix((255, 205, 60), (190, 70, 20), (yy - y) / 14))
        _palm(d, 4, BASE, 5, (12, 30, 24))
        _palm(d, 59, BASE, 7, (12, 30, 24))
        y_sun = y_of(cur[x_sun] or 0)
        if s["up"] or f < move:
            _sun(d, x_sun, max(9, y_sun), 2, f)
        d.rectangle([0, 0, 63, 7], fill=(0, 0, 0))
        d.rectangle([0, BASE + 1, 63, 31], fill=(0, 0, 0))
        if s["up"]:
            text(d, 0, 0, f"{s['power'] / 1000:.1f}kW", WHITE)
        else:
            text(d, 0, 0, shown, DIM)
        so_far = s["kwh"] * sum(known[:x_sun + 1]) / total if x_sun < now_x else s["kwh"]
        text(d, 0, 25, f"{so_far:.1f}kWh", GOLD)
        out.append(img)
    return out


def _panel_colour(w):
    k = (w or 0) / 330                                          # about one panel's full output
    return (_mix((14, 22, 56), (40, 90, 190), k * 4) if k < .25 else
            _mix((40, 90, 190), (255, 170, 30), (k - .25) / .35) if k < .6 else
            _mix((255, 170, 30), (255, 244, 190), (k - .6) / .4))


def weak_panels(planes):
    """{(plane, index)} of panels reading under a quarter of their plane's median."""
    bad = set()
    for p, (_n, watts, _c) in enumerate(planes):
        mid = median([w for w in watts if w is not None] or [0])
        bad |= {(p, i) for i, w in enumerate(watts) if w is None or (mid >= 40 and w < mid / 4)}
    return bad


def roof_frames(s):
    bad = weak_panels(s["planes"])
    count = sum(len(w) for _n, w, _c in s["planes"])
    rng = random.Random(3)
    spots, x0 = [], 1
    for p, (_n, watts, cols) in enumerate(s["planes"]):
        for i, w in enumerate(watts):
            spots.append((p, i, x0 + (i % cols) * 4, 13 + (i // cols) * 6, w))
        x0 += cols * 4 + 5
    photons = [(rng.choice(spots), rng.randrange(20)) for _ in range(18)]
    sx, sy = 57, 4
    out = []
    for f in range(ROOF_F):
        img, d = _blank()
        good = f"{count - len(bad)}/{count}"
        text(d, 0, 0, good + (" OK" if not bad else ""), GREEN if not bad else RED if f // 6 % 2 else AMBER)
        x0 = 1
        for _n, watts, cols in s["planes"]:                     # roof planes under the panels
            d.rectangle([x0 - 1, 12, x0 + cols * 4 - 1, 24], fill=(58, 34, 28))
            kw = sum(w or 0 for w in watts) / 1000
            lab = f"{kw:.1f}"
            small(d, x0 + (cols * 4 - 1 - small_w(lab)) // 2, 26, lab, WHITE)
            x0 += cols * 4 + 5
        for p, i, x, y, w in spots:                             # panels switch on in a wave
            on = max(0, min(1, (f - (x + (y - 13)) * .3) / 5))
            col = _mix((10, 14, 34), _panel_colour(w), on)
            if (f * 1.6 - 30) % 76 - (x + y - 13) in range(0, 4):
                col = _mix(col, WHITE, .4)                      # glint sweeping across the glass
            if (p, i) in bad:
                col = RED if f // 6 % 2 else (70, 12, 12)
            d.rectangle([x, y, x + 2, y + 4], fill=col)
            d.point([(x + 1, y + 2)], fill=_mix(col, (0, 0, 0), .25))
        for (p, i, x, y, w), off in photons:                    # light arriving
            k = ((f + off) % 20) / 20
            if (w or 0) > 20:
                px, py = round(sx + (x + 1 - sx) * k), round(sy + (y + 2 - sy) * k)
                if py > 7:
                    d.point([(px, py)], fill=(255, 240, 170))
        _sun(d, sx, sy, 3, f)
        out.append(img)
    return out


def sleep_frames(s):
    rng = random.Random(5)
    stars = [(rng.randrange(64), rng.randrange(9, 22), rng.randrange(20)) for _ in range(22)]
    rise = s["next_rise"]
    out = []
    for f in range(ROOF_F):
        img, d = _blank()
        _sky(d, 0, 31, 0)
        for x, y, p in stars:
            d.point([(x, y)], fill=_mix((60, 70, 110), (225, 230, 250), .5 + .5 * math.sin(f * .2 + p)))
        for x in range(64):
            h = 3 + round(1.6 * math.sin(x * .13 + 1) + 1.2 * math.sin(x * .37))
            d.line([x, 24 - h, x, 24], fill=(18, 18, 38))
        breathe = 1 if math.sin(f * .16) > 0 else 0
        d.ellipse([25, 13 - breathe, 37, 25 - breathe], fill=(190, 120, 40))   # the sun, asleep
        d.line([27, 18 - breathe, 29, 18 - breathe], fill=(60, 30, 10))
        d.line([33, 18 - breathe, 35, 18 - breathe], fill=(60, 30, 10))
        d.point([(31, 21 - breathe)], fill=(60, 30, 10))
        for i in range(3):
            k = (f * .5 + i * 6) % 18
            zx, zy = round(39 + k * .8), round(17 - k * .55)
            c = _mix((190, 205, 245), (4, 6, 20), k / 20)
            d.line([zx, zy, zx + 2, zy], fill=c)
            d.point([(zx + 1, zy + 1)], fill=c)
            d.line([zx, zy + 2, zx + 2, zy + 2], fill=c)
        d.rectangle([0, 24, 63, 31], fill=(0, 0, 0))
        text(d, 0, 0, "SUNRISE", DIM)
        text(d, 0, 25, f"{rise.hour}:{rise.minute:02d} AM", GOLD)
        out.append(img)
    return out


R1S = ["..ggggggggggg.....",
       ".gwwwgwwwwgwwg....",
       ".gwwwgwwwwgwwwg...",
       "rggggggggggggggggl",
       "ggggggggggggggggGl",
       "ggkkkgggggggkkkggG",
       "..kok.......kok..."]


def drive_frames(s):
    km = s["km"]
    out = []
    for f in range(DRIVE_F):
        img, d = _blank()
        light = 1 if s["up"] else 0
        _sky(d, 8, 23, .8 if light else .3)
        for x in range(64):
            h = 5 + round(2.4 * math.sin((x + f * .3) * .13) + 1.5 * math.sin((x + f * .3) * .31))
            d.line([x, 22 - h, x, 22], fill=(70, 58, 88) if light else (22, 22, 44))
        if light:
            _sun(d, 54, 13, 4, f, shades=True)
        else:
            d.ellipse([52, 9, 57, 14], fill=(225, 228, 210))
        for i in range(3):
            _palm(d, 70 - (f * 1.4 + i * 27) % 81, 22, 4 + i % 2 * 2, (20, 88, 52) if light else (10, 34, 26))
        d.rectangle([0, 22, 63, 24], fill=(52, 54, 62))
        for x in range(-8, 72, 8):
            d.line([x - f * 2 % 8, 23, x + 3 - f * 2 % 8, 23], fill=(225, 190, 60))
        x0 = round(min(18, -20 + f * 2.2))
        y0 = 16 - (1 if f % 9 == 0 else 0)
        pal = {"g": (44, 132, 104), "G": (30, 92, 74), "w": (150, 200, 220), "k": (16, 16, 20), "o": (130, 135, 145),
               "l": (255, 246, 190), "r": (235, 50, 40)}
        for j, row in enumerate(R1S):
            for i, c in enumerate(row):
                if c in pal and x0 + i >= 0:
                    d.point([(x0 + i, y0 + j)], fill=pal[c])
        d.rectangle([0, 0, 63, 7], fill=(0, 0, 0))
        d.rectangle([0, 25, 63, 31], fill=(0, 0, 0))
        text(d, 0, 0, "SAOIRSE", (90, 215, 170))
        k = min(1, (f + 1) / 34)
        text(d, 0, 25, f"+{round(km * (1 - (1 - k) ** 2))}km", GOLD)
        out.append(img)
    return out


def build_frames(s):
    out = day_frames(s)
    lit = [w for _n, ws, _c in s["planes"] for w in ws if w is not None]
    if not s["up"]:
        out += sleep_frames(s)
    elif lit:
        out += roof_frames(s)
    if s["km"] and s["km"] >= 1:
        out += drive_frames(s)
    return out


def run_once(log=print):
    if not (os.environ.get("HA_URL") and os.environ.get("HA_TOKEN")):
        log("  HA_URL/HA_TOKEN not set - cannot reach IW HA, skipping push")
        return 1
    try:
        s = fetch()
    except Exception as e:
        log(f"  IW HA unreachable ({type(e).__name__}) - skipping push")
        return 1
    log(f"solar: {s['power']:.0f} W now, {s['kwh']:.1f} kWh"
        + (f", {24 - len(weak_panels(s['planes']))}/24 panels" if s["up"] else ""))
    fr = build_frames(s)
    if os.environ.get("SAVE_PREVIEW"):
        fr[DAY_F - 1].save("preview.png")
    # PIN_FOREGROUND=<device label> shows the card on that one display right now.
    pin = os.environ.get("PIN_FOREGROUND")
    opts = {"background": False, "only": pin} if pin else {}
    return tidbyt.push_frames(fr, INSTALLATION_ID, frame_ms=FRAME_MS, log=log, **opts)


if __name__ == "__main__":
    sys.exit(run_once())
