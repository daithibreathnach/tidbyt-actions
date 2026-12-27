#!/usr/bin/env python3
"""
Manson, Indian Wells and Dublin weather -- slot `temps3`.

Opens on three windows side by side so the temperatures compare at a glance, then
visits each place: its own landmark, with its real light, clouds, rain or snow.

Open-Meteo only (free, no key), one request for all three. No Home Assistant or
tailnet, so it keeps working when a house is offline.
"""
import os
import sys
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt, weatherart as art  # noqa: E402
from lib.pixelfont import text, small, small_w, degree  # noqa: E402

INSTALLATION_ID = "temps3"

# (short label, name, lat, lon, scenery) -- town-level public coords. Order = display order.
CITIES = [
    ("MAN", "MANSON", 47.89, -120.16, art.manson),
    ("IW", "IND WELLS", 33.72, -116.34, art.desert),
    ("DUB", "DUBLIN", 53.3498, -6.2603, art.dublin),
]
FRAME_MS = 50
ALL_F, CITY_F = 58, 42
WHITE = (240, 244, 250)
DIM = (125, 135, 155)


def all_frames(rows):
    out = []
    for f in range(ALL_F):
        img = Image.new("RGB", (tidbyt.W, tidbyt.H))
        d = ImageDraw.Draw(img)
        for i, ((label, _n, _a, _o, place), s) in enumerate(zip(CITIES, rows)):
            x = i * 22
            win = Image.new("RGB", (20, 16))
            art.scene(ImageDraw.Draw(win), 20, 16, f, s, place)
            img.paste(win, (x, 8))
            text(d, x + (20 - len(label) * 6 + 1) // 2, 0, label, WHITE)
            t, col = str(round(s["temp"])), art.temp_colour(s["temp"])
            if len(t) < 3:
                tx = x + (20 - len(t) * 6 - 3) // 2
                text(d, tx, 25, t, col)
                degree(d, tx + len(t) * 6, 25, col)
            else:
                tx = x + (20 - small_w(t) - 4) // 2
                small(d, tx, 26, t, col)
                degree(d, tx + small_w(t) + 1, 26, col)
        px = 66 - f * 1.35                                       # a plane on its way over
        for dx, dy in ((0, 0), (1, 0), (2, 0), (3, 0), (4, 0), (4, -1), (2, 1), (2, -1)):
            q = int(px + dx)
            if 0 <= q < 64 and q % 22 < 20:
                d.point([(q, 11 + dy)], fill=WHITE)
        out.append(img)
    return out


def city_frames(i, s, home):
    _l, name, _a, _o, place = CITIES[i]
    out = []
    for f in range(CITY_F):
        img = Image.new("RGB", (tidbyt.W, tidbyt.H))
        win = Image.new("RGB", (64, 17))
        art.scene(ImageDraw.Draw(win), 64, 17, f + 20, s, place)
        img.paste(win, (0, 8))
        d = ImageDraw.Draw(img)
        text(d, 0, 0, name, WHITE)
        ahead = round((s["offset"] - home) / 3600)
        if ahead:
            lab = f"{ahead:+d}h"
            small(d, 64 - small_w(lab), 1, lab, DIM)
        t, col = str(round(s["temp"])), art.temp_colour(s["temp"])
        text(d, 0, 25, t, col)
        degree(d, len(t) * 6, 25, col)
        text(d, 65 - len(s["kind"]) * 6, 25, s["kind"], DIM)
        out.append(img)
    return out


def build_frames(rows):
    out = all_frames(rows)
    for i, s in enumerate(rows):
        out += city_frames(i, s, rows[0]["offset"])
    return out


def run_once(log=print):
    try:
        rows = art.fetch([(c[2], c[3]) for c in CITIES])
        if len(rows) != len(CITIES) or any(s["temp"] is None for s in rows):
            raise ValueError("incomplete reply")
    except Exception as e:
        log(f"  Open-Meteo unreachable ({e}) - skipping push")
        return 1
    log("temps: " + ", ".join(f"{c[0]} {round(s['temp'])} {s['kind'].lower()}" for c, s in zip(CITIES, rows)))
    fr = build_frames(rows)
    if os.environ.get("SAVE_PREVIEW"):
        fr[20].save("preview.png")
    # PIN_FOREGROUND=<device label> shows the card on that one display right now.
    pin = os.environ.get("PIN_FOREGROUND")
    opts = {"background": False, "only": pin} if pin else {}
    return tidbyt.push_frames(fr, INSTALLATION_ID, frame_ms=FRAME_MS, log=log, **opts)


if __name__ == "__main__":
    sys.exit(run_once())
