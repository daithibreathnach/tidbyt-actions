#!/usr/bin/env python3
"""
Manson weather -- slot `mansonwx`.

  1. The lake right now: real light, moon phase, cloud cover, wind, rain or snow,
     with the temperature big and what it feels like.
  2. The next 24 hours: the temperature line drawn hour by hour, night shaded, a
     dotted freezing line, rain or snow falling at the hours it is due.

Open-Meteo (free, no key). No Home Assistant or tailnet needed.
"""
import os
import sys
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt, weatherart as art  # noqa: E402
from lib.pixelfont import text, big, small, small_w, degree  # noqa: E402

INSTALLATION_ID = "mansonwx"
LAT, LON = 47.89, -120.16   # Manson, WA (town-level public coords)

FRAME_MS = 50
NOW_F, NEXT_F = 96, 86
WHITE = (240, 244, 250)
DIM = (125, 135, 155)
WARM, COLD = (255, 160, 60), (110, 175, 255)


def now_frames(s):
    t, col = str(round(s["temp"])), art.temp_colour(s["temp"])
    out = []
    for f in range(NOW_F):
        img = Image.new("RGB", (tidbyt.W, tidbyt.H))
        win = Image.new("RGB", (64, 24))
        art.scene(ImageDraw.Draw(win), 64, 24, f, s, art.manson)
        img.paste(win, (0, 0))
        d = ImageDraw.Draw(img)
        big(d, 2, 1, t, col)
        x = 2 + len(t) * 12
        d.rectangle([x - 1, 0, x + 4, 5], fill=(0, 0, 0))
        d.rectangle([x, 1, x + 3, 4], outline=col)
        if f < NOW_F * .42 or s["feels"] is None:
            text(d, 0, 25, "MANSON", WHITE)
        elif f < NOW_F * .7:
            text(d, 0, 25, s["kind"], WHITE)
        else:
            feels = f"FEELS {round(s['feels'])}"
            text(d, 0, 25, feels, WHITE)
            degree(d, len(feels) * 6, 25, WHITE)
        out.append(img)
    return out


def next_frames(s):
    temps, n = s["temps"], len(s["temps"]) - 1
    lo, hi = min(temps), max(temps)
    mid, span = (lo + hi) / 2, max(6, hi - lo)
    y_of = lambda t: round(17 - (t - mid) / span * 11)
    at = []
    for x in range(64):
        k = x / 63 * n
        i = min(int(k), n - 1)
        at.append(temps[i] + (temps[i + 1] - temps[i]) * (k - i))
    hour = [min(n - 1, x * n // 64) for x in range(64)]
    totals = ([(f"{s['snow_cm']:.0f}cm", art.SNOW)] if s["snow_cm"] >= .5 else
              [(f"{s['rain_mm']:.0f}mm", art.RAIN)] if s["rain_mm"] >= .5 else [])
    out = []
    for f in range(NEXT_F):
        img = Image.new("RGB", (tidbyt.W, tidbyt.H))
        d = ImageDraw.Draw(img)
        head = min(63, int(f * 1.35))
        for x in range(64):                                      # day and night behind the line
            d.line([x, 8, x, 24], fill=(18, 40, 74) if s["days"][hour[x]] else (7, 9, 24))
        if 9 <= y_of(0) <= 23:
            for x in range(0, 64, 3):
                d.point([(x, y_of(0))], fill=(120, 150, 200))
        for x in range(head + 1):
            y = y_of(at[x])
            col = art.temp_colour(at[x])
            for yy in range(y, 25):
                d.point([(x, yy)], fill=art.mix(col, (6, 10, 24), .45 + (yy - y) / 22) if yy > y else col)
            if s["kinds"][hour[x]] in ("SNOW", "RAIN", "STORM"):
                snow = s["kinds"][hour[x]] == "SNOW"
                yy = 8 + int(x * 7.3 + f * (.3 if snow else .8)) % 17
                if yy < y:
                    d.point([(x, yy)], fill=art.SNOW if snow else art.RAIN)
        y = y_of(at[head])
        if head < 63 or f // 6 % 2:
            d.rectangle([head - 1, y - 1, head + 1, y + 1], fill=WHITE)
        text(d, 0, 0, "NEXT 24H", DIM)
        x = 0
        for lab, val, col in (("^", hi, WARM), ("v", lo, COLD)):
            t = lab + str(round(val))
            small(d, x, 26, t, col)
            degree(d, x + small_w(t) + 1, 26, col)
            x += small_w(t) + 8
        for t, col in totals:
            small(d, 64 - small_w(t), 26, t, col)
        out.append(img)
    return out


def build_frames(s):
    return now_frames(s) + next_frames(s)


def run_once(log=print):
    try:
        s = art.fetch([(LAT, LON)])[0]
        if s["temp"] is None:
            raise ValueError("no temperature")
    except Exception as e:
        log(f"  Open-Meteo unreachable ({e}) - skipping push")
        return 1
    log(f"mansonwx: {s['temp']}C feels {s['feels']} {s['kind'].lower()}, next 24h {min(s['temps'])} to {max(s['temps'])}")
    fr = build_frames(s)
    if os.environ.get("SAVE_PREVIEW"):
        fr[20].save("preview.png")
    # PIN_FOREGROUND=<device label> shows the card on that one display right now.
    pin = os.environ.get("PIN_FOREGROUND")
    opts = {"background": False, "only": pin} if pin else {}
    return tidbyt.push_frames(fr, INSTALLATION_ID, frame_ms=FRAME_MS, log=log, **opts)


if __name__ == "__main__":
    sys.exit(run_once())
