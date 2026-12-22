#!/usr/bin/env python3
"""
Outdoor temperatures Tidbyt display -- Manson, Indian Wells, Dublin (slot temps3).

Current outdoor temp for the three places, in Celsius, from Open-Meteo (free, no
API key). No Home Assistant / tailnet dependency, so it keeps working when the IW
HA bridge or the NAS is down -- unlike the old HA-bridged indoor-zones version.
One request fetches all three locations.

Run locally with SAVE_PREVIEW=1 to drop a preview.png.
"""
import os
import sys
import json
import urllib.request
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

INSTALLATION_ID = "temps3"

# (label, lat, lon) -- town-level public coords. Order = display order.
CITIES = [
    ("MAN", 47.89, -120.16),      # Manson, WA
    ("IW",  33.72, -116.34),      # Indian Wells, CA
    ("DUB", 53.3498, -6.2603),    # Dublin, Ireland
]

WHITE = (236, 240, 245)
DIM   = (120, 130, 145)


def temp_color(c):
    if c is None:
        return DIM
    if c < 8:
        return (90, 160, 240)     # cold -> blue
    if c > 22:
        return (240, 140, 40)     # warm -> orange
    return (80, 200, 110)         # mild -> green


def fetch_temps():
    """Current temperature_2m (C) for every city, in CITIES order; None on gaps."""
    lats = ",".join(str(c[1]) for c in CITIES)
    lons = ",".join(str(c[2]) for c in CITIES)
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={lats}&longitude={lons}"
           f"&current=temperature_2m&temperature_unit=celsius")
    req = urllib.request.Request(url, headers={"User-Agent": "tidbyt-actions"})
    with urllib.request.urlopen(req, timeout=15) as r:
        data = json.load(r)
    if isinstance(data, dict):      # single-location response is a dict, not a list
        data = [data]
    return [d.get("current", {}).get("temperature_2m") for d in data]


def render(rows):
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, (label, c) in enumerate(rows):
        y = i * 11
        d.text((1, y), label, font=tidbyt.font(9), fill=DIM)
        txt = "--" if c is None else f"{round(c)}\u00b0"
        tf = tidbyt.font(10)
        d.text((tidbyt.W - d.textlength(txt, font=tf) - 1, y - 1), txt,
               font=tf, fill=temp_color(c))
    return img


def run_once(log=print):
    try:
        temps = fetch_temps()
    except Exception as e:
        log(f"  Open-Meteo unreachable ({e}) - skipping push")
        return 1
    rows = [(CITIES[i][0], temps[i] if i < len(temps) else None)
            for i in range(len(CITIES))]
    log("temps: " + ", ".join(f"{l} {('--' if c is None else round(c))}" for l, c in rows))
    img = render(rows)
    if os.environ.get("SAVE_PREVIEW"):
        img.save("preview.png")
    return tidbyt.push(img, INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
