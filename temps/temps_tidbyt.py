#!/usr/bin/env python3
"""
IW indoor temperatures Tidbyt display (3 thermostat zones) via the HA bridge.
Replaces the NAS 'temps3' slot. Shows Master / Family / Guest zone temps in F.
"""
import os
import sys
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

INSTALLATION_ID = "temps3"
ZONES = [
    ("MBR", "sensor.iw_bedroom_master_bedroom_temperature"),
    ("FAM", "sensor.iw_family_room_family_room_thermostat_temperature"),
    ("GST", "sensor.iw_guest_hallway_guest_hallway_thermostat_temperature"),
]
GREEN = (80, 200, 110)
WHITE = (236, 240, 245)
DIM = (120, 130, 145)


def comfort_color(f):
    if f is None:
        return DIM
    if f < 65:
        return (90, 160, 240)
    if f > 75:
        return (240, 140, 40)
    return GREEN


def render(rows):
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, (label, f) in enumerate(rows):
        y = i * 11
        d.text((1, y), label, font=tidbyt.font(9), fill=DIM)
        txt = "--" if f is None else f"{round(f)}\u00b0"
        tf = tidbyt.font(10)
        d.text((tidbyt.W - d.textlength(txt, font=tf) - 1, y - 1), txt, font=tf, fill=comfort_color(f))
    return img


def run_once(log=print):
    if not tidbyt.ha_configured():
        log("  HA_URL/HA_TOKEN not set - skipping push")
        return 1
    try:
        rows = []
        for label, ent in ZONES:
            c = tidbyt.ha_float(ent)
            rows.append((label, None if c is None else c * 9 / 5 + 32))
    except Exception as e:
        log(f"  IW HA unreachable ({e}) - skipping push")
        return 1
    log("temps: " + ", ".join(f"{l} {('--' if f is None else round(f))}" for l, f in rows))
    img = render(rows)
    if os.environ.get("SAVE_PREVIEW"):
        img.save("preview.png")
    return tidbyt.push(img, INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
