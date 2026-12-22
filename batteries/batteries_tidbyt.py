#!/usr/bin/env python3
"""
IW low-battery monitor Tidbyt display via the HA bridge. Replaces NAS 'batteries'.
Shows the house device with the LOWEST battery (the one to replace next), coloured
by level, with the device name scrolling. Phones/watches/vehicle are excluded.
"""
import os
import sys
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

INSTALLATION_ID = "batteries"
# (label, entity) -- curated house devices (not phones/watch/tablet/vehicle)
DEVICES = [
    ("Front door lock", "sensor.front_door_battery"),
    # Family-room "everything" presence sensor is USB-powered -- its battery
    # entity is a phantom, so it's excluded from the replace-next list. Its
    # occupancy is shown as a presence dot instead (see PRESENCE_ENTITY).
    ("Button", "sensor.button_battery"),
    ("Temp/humid sensor", "sensor.temperature_and_humidity_sensor_battery"),
    ("Sonos Move", "sensor.sonos_move_battery"),
]
# Family-room Everything Presence Lite -- occupancy, shown as a dot (not battery).
PRESENCE_ENTITY = "sensor.everything_presence_lite_8fab28_occupancy"
_OCCUPIED = {"on", "detected", "occupied", "true", "yes", "home"}
_CLEAR = {"off", "clear", "not_occupied", "false", "no", "away", "", "unknown", "unavailable"}
WHITE = (236, 240, 245)
DIM = (120, 130, 145)
GREEN = (0, 170, 120)
BAND_Y = 23
HOLD = 9


def level_color(p):
    if p is None:
        return DIM
    if p < 20:
        return (240, 60, 60)
    if p < 40:
        return (240, 140, 40)
    return (80, 200, 110)


def _presence():
    """True=occupied, False=clear, None=unknown, for the family-room EPL."""
    try:
        st = str(tidbyt.ha_state(PRESENCE_ENTITY).get("state", "")).strip().lower()
    except Exception:
        return None
    if st in _OCCUPIED:
        return True
    if st in _CLEAR:
        return False
    try:
        return float(st) > 0
    except ValueError:
        return None


def _top(pct, presence=None):
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((1, -1), "BATTERY", font=tidbyt.font(7), fill=GREEN)

    # Family-room presence dot, top-right: green occupied, grey clear.
    pf = tidbyt.font(6)
    cx, cy, r = tidbyt.W - 4, 3, 2
    pcol = (80, 200, 110) if presence else (95, 100, 115) if presence is False else DIM
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=pcol)
    lbl = "FR"
    lw = d.textlength(lbl, font=pf)
    d.text((cx - r - 2 - lw, 0), lbl, font=pf, fill=DIM)

    txt = "--" if pct is None else f"{round(pct)}%"
    f = tidbyt.fit_font(d, txt, tidbyt.W - 2, [15, 14, 13, 12])
    d.text((2, 7), txt, font=f, fill=level_color(pct))
    return img


def render(label, pct, presence=None):
    fnt = tidbyt.font(7)
    band_h = tidbyt.H - BAND_Y
    measure = ImageDraw.Draw(Image.new("RGB", (tidbyt.W, tidbyt.H)))
    pw = int(measure.textlength(label, font=fnt))
    if pw <= tidbyt.W - 2:
        img = _top(pct, presence)
        ImageDraw.Draw(img).text((1, BAND_Y), label, font=fnt, fill=WHITE)
        return [img]
    strip = Image.new("RGB", (pw + 2, band_h), (0, 0, 0))
    ImageDraw.Draw(strip).text((1, 0), label, font=fnt, fill=WHITE)
    max_off = strip.width - tidbyt.W

    def compose(off):
        img = _top(pct, presence)
        img.paste(strip.crop((off, 0, off + tidbyt.W, band_h)), (0, BAND_Y))
        return img
    return [compose(0)] * HOLD + [compose(o) for o in range(1, max_off + 1)] + [compose(max_off)] * HOLD


def run_once(log=print):
    if not tidbyt.ha_configured():
        log("  HA_URL/HA_TOKEN not set - skipping push")
        return 1
    try:
        readings = [(lbl, tidbyt.ha_float(ent)) for lbl, ent in DEVICES]
    except Exception as e:
        log(f"  IW HA unreachable ({e}) - skipping push")
        return 1
    valid = [(lbl, p) for lbl, p in readings if p is not None]
    if not valid:
        log("  no battery readings - skipping push")
        return 1
    label, pct = min(valid, key=lambda x: x[1])
    presence = _presence()  # shown as a dot only; never logged (public log)
    log(f"lowest battery: {label} {round(pct)}%")
    frames = render(f"{label} {round(pct)}%", pct, presence)
    if os.environ.get("SAVE_PREVIEW"):
        frames[len(frames) // 2].save("preview.png")
    return tidbyt.push_frames(frames, INSTALLATION_ID, frame_ms=110, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
