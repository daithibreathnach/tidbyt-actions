#!/usr/bin/env python3
"""
Zihuatanejo (MX) 3-day high-temp Tidbyt display. Replaces the NAS 'zihua' slot.
Public open-meteo forecast; highs in Celsius. No NAS, no secrets beyond push tokens.
"""
import datetime
import json
import os
import sys
import urllib.request

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

INSTALLATION_ID = "zihua"
LAT, LON = 17.64, -101.55  # Zihuatanejo, Guerrero
URL = (
    "https://api.open-meteo.com/v1/forecast"
    f"?latitude={LAT}&longitude={LON}&daily=temperature_2m_max"
    "&timezone=America/Mexico_City&forecast_days=3"
)
AMBER = (240, 160, 40)
WHITE = (236, 240, 245)
DIM = (120, 130, 145)


def fetch():
    req = urllib.request.Request(URL, headers={"User-Agent": "tidbyt-actions"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.load(r)["daily"]
    return list(zip(d["time"], d["temperature_2m_max"]))


def render(days):
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((1, 0), "ZIHUA", font=tidbyt.font(7), fill=AMBER)
    colw = tidbyt.W // 3
    for i, (iso, hi) in enumerate(days[:3]):
        x0 = i * colw
        wd = datetime.date.fromisoformat(iso).strftime("%a")
        tf = tidbyt.font(6)
        d.text((x0 + (colw - d.textlength(wd, font=tf)) // 2, 10), wd, font=tf, fill=DIM)
        t = f"{round(hi)}\u00b0"
        nf = tidbyt.font(10)
        d.text((x0 + (colw - d.textlength(t, font=nf)) // 2, 18), t, font=nf, fill=WHITE)
    return img


def run_once(log=print):
    try:
        days = fetch()
    except Exception as e:
        log(f"  open-meteo unreachable ({e}) - skipping push")
        return 1
    log("zihua: " + ", ".join(f"{iso[5:]} {round(hi)}C" for iso, hi in days))
    img = render(days)
    if os.environ.get("SAVE_PREVIEW"):
        img.save("preview.png")
    return tidbyt.push(img, INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
