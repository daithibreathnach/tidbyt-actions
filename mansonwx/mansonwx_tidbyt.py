#!/usr/bin/env python3
"""
Manson weather Tidbyt display -- slot `mansonwx` (Manson device only).

Current temperature (big), a condition icon, and today's hi/lo for Manson, WA.
Open-Meteo (free, no API key), Celsius to match the temps app. No HA / tailnet, so
it survives the IW bridge / NAS being down.
"""
import os
import sys
import json
import math
import urllib.request
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

INSTALLATION_ID = "mansonwx"
LAT, LON = 47.89, -120.16   # Manson, WA (town-level public coords)

WHITE  = (236, 240, 245)
DIM    = (120, 130, 145)
WARM   = (240, 140, 40)
COLD   = (90, 160, 240)
SUN    = (250, 205, 60)
CLOUD  = (150, 160, 175)
BOLT   = (245, 215, 70)


def temp_color(c):
    if c is None:
        return DIM
    if c < 8:
        return COLD
    if c > 22:
        return WARM
    return (80, 200, 110)


def fetch():
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={LAT}&longitude={LON}"
           "&current=temperature_2m,weather_code"
           "&daily=temperature_2m_max,temperature_2m_min"
           "&temperature_unit=celsius&timezone=America%2FLos_Angeles&forecast_days=1")
    req = urllib.request.Request(url, headers={"User-Agent": "tidbyt-actions"})
    with urllib.request.urlopen(req, timeout=15) as r:
        d = json.load(r)
    cur = d.get("current", {})
    daily = d.get("daily", {})
    hi = (daily.get("temperature_2m_max") or [None])[0]
    lo = (daily.get("temperature_2m_min") or [None])[0]
    return cur.get("temperature_2m"), cur.get("weather_code"), hi, lo


# --- tiny condition icons, drawn into a ~16x12 box at (ox, oy) ---
def _cloud(d, ox, oy, col=CLOUD):
    d.ellipse([ox + 1, oy + 3, ox + 8, oy + 10], fill=col)
    d.ellipse([ox + 5, oy + 1, ox + 13, oy + 9], fill=col)
    d.ellipse([ox + 8, oy + 3, ox + 15, oy + 10], fill=col)
    d.rectangle([ox + 3, oy + 6, ox + 13, oy + 10], fill=col)


def _sun(d, ox, oy, col=SUN, r=3):
    cx, cy = ox + 8, oy + 6
    for a in range(0, 360, 45):
        dx, dy = math.cos(math.radians(a)), math.sin(math.radians(a))
        d.line([cx + dx * (r + 2), cy + dy * (r + 2),
                cx + dx * (r + 4), cy + dy * (r + 4)], fill=col)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)


def _precip(d, ox, oy, col, snow=False):
    _cloud(d, ox, oy)
    for i, px in enumerate((ox + 4, ox + 8, ox + 12)):
        py = oy + 11 + (i % 2)
        if snow:
            d.point([(px, py), (px, py + 1)], fill=col)
        else:
            d.line([px, py, px - 1, py + 2], fill=col)


def draw_icon(d, code, ox, oy):
    c = code if code is not None else -1
    if c == 0:
        _sun(d, ox, oy)
    elif c in (1, 2):
        _sun(d, ox + 1, oy - 1, (225, 190, 80), r=2)
        _cloud(d, ox, oy + 2)
    elif c in (3, 45, 48):
        _cloud(d, ox, oy)
    elif (51 <= c <= 67) or (80 <= c <= 82):
        _precip(d, ox, oy, COLD)
    elif (71 <= c <= 77) or c in (85, 86):
        _precip(d, ox, oy, WHITE, snow=True)
    elif 95 <= c <= 99:
        _cloud(d, ox, oy)
        d.line([ox + 8, oy + 10, ox + 6, oy + 14], fill=BOLT)
        d.line([ox + 6, oy + 14, ox + 9, oy + 13], fill=BOLT)
    else:
        _cloud(d, ox, oy)


def render(temp, code, hi, lo):
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)

    d.text((1, 0), "MANSON", font=tidbyt.font(8), fill=DIM)
    draw_icon(d, code, 47, 1)

    # Big current temp, fit into the left column so it never reaches the hi/lo.
    txt = "--" if temp is None else f"{round(temp)}\u00b0"
    tf = tidbyt.fit_font(d, txt, 36, [16, 15, 14, 13, 12, 11])
    d.text((1, 10), txt, font=tf, fill=temp_color(temp))

    # Hi/Lo stacked on the right, each right-aligned so it can't run off-screen.
    sf = tidbyt.font(8)
    hs = "--" if hi is None else f"{round(hi)}\u00b0"
    ls = "--" if lo is None else f"{round(lo)}\u00b0"

    def rline(y, label, val, vcol):
        vw = d.textlength(val, font=sf)
        d.text((tidbyt.W - 1 - vw, y), val, font=sf, fill=vcol)
        lw = d.textlength(label, font=sf)
        d.text((tidbyt.W - 2 - vw - lw, y), label, font=sf, fill=DIM)

    rline(12, "H", hs, WARM)
    rline(22, "L", ls, COLD)
    return img


def run_once(log=print):
    try:
        temp, code, hi, lo = fetch()
    except Exception as e:
        log(f"  Open-Meteo unreachable ({e}) - skipping push")
        return 1
    log(f"mansonwx: {temp}C code={code} hi={hi} lo={lo}")
    img = render(temp, code, hi, lo)
    if os.environ.get("SAVE_PREVIEW"):
        img.save("preview.png")
    return tidbyt.push(img, INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
