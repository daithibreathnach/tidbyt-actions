#!/usr/bin/env python3
"""
Lake Chelan level Tidbyt display -- slot `lake`.

Current lake-surface elevation from USGS NWIS (gauge 12452000, "Lake Chelan at
Chelan, WA", parameter 00062). No key. Shows the elevation and a fill bar across
the lake's regulated operating range. Pushed to both devices.
"""
import os
import sys
import json
import urllib.request
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

INSTALLATION_ID = "lake"
SITE = "12452000"
FT_M = 0.3048                # USGS reports feet; the display is metric (metres)
FULL_FT, LOW_FT = 1100.0, 1079.0   # Chelan PUD regulated range: full / min pool (ft)
FULL, LOW = FULL_FT * FT_M, LOW_FT * FT_M   # same range, in metres

BLUE  = (90, 160, 240)
WHITE = (236, 240, 245)
DIM   = (120, 130, 145)
GREEN = (80, 200, 110)
AMBER = (240, 150, 50)


def fetch_elev():
    url = (f"https://waterservices.usgs.gov/nwis/iv/?format=json&sites={SITE}"
           f"&parameterCd=00062")
    req = urllib.request.Request(url, headers={"User-Agent": "tidbyt-actions"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.load(r)
    vals = data["value"]["timeSeries"][0]["values"][0]["value"]
    return float(vals[-1]["value"])


def render(elev):
    frac = max(0.0, min(1.0, (elev - LOW) / (FULL - LOW)))
    below = FULL - elev
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)

    # Header: "CHELAN" left, "-N m below full" (or FULL) right.
    hf = tidbyt.font(7)
    d.text((1, 0), "CHELAN", font=hf, fill=BLUE)
    cap = f"-{below:.1f}m" if below >= 0.15 else "FULL"
    d.text((tidbyt.W - d.textlength(cap, font=hf) - 1, 0), cap, font=hf, fill=DIM)

    # Elevation, big and centered. Width-fit keeps it inside the band above the bar.
    big = f"{elev:.1f} m"
    f = tidbyt.fit_font(d, big, tidbyt.W - 2, [14, 13, 12, 11, 10])
    bb = d.textbbox((0, 0), big, font=f)
    y = 9 + (14 - (bb[3] - bb[1])) // 2 - bb[1]
    d.text(((tidbyt.W - (bb[2] - bb[0])) // 2 - bb[0], y), big, font=f, fill=WHITE)

    # Fill bar across the regulated operating range (LOW..FULL).
    x0, x1, yb0, yb1 = 1, tidbyt.W - 2, 25, 30
    d.rectangle([x0, yb0, x1, yb1], outline=DIM)
    fill_w = int((x1 - x0 - 1) * frac)
    bar = AMBER if frac < 0.33 else (GREEN if frac < 0.80 else BLUE)
    if fill_w > 0:
        d.rectangle([x0 + 1, yb0 + 1, x0 + fill_w, yb1 - 1], fill=bar)
    return img, frac, below


def run_once(log=print):
    try:
        elev = fetch_elev() * FT_M   # feet -> metres
    except Exception as e:
        log(f"  USGS unreachable ({e}) - skipping push")
        return 1
    img, frac, below = render(elev)
    log(f"lake: {elev:.2f} m ({frac * 100:.0f}% of range, {below:.1f} m below full)")
    if os.environ.get("SAVE_PREVIEW"):
        img.save("preview.png")
    # PIN_FOREGROUND=<device label> jumps the card to the front of that device's
    # rotation now (background=False), to verify it's installed. Normal runs push
    # to both devices into the background rotation.
    pin = os.environ.get("PIN_FOREGROUND")
    if pin:
        return tidbyt.push(img, INSTALLATION_ID, background=False, only=pin, log=log)
    return tidbyt.push(img, INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
