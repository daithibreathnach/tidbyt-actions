#!/usr/bin/env python3
"""
Rivian R1S "SAOIRSE" status Tidbyt display -- slot `rivianr1s`.

Matches the original NAS card: the plate big across the top, a horizontal
battery-level bar, and the state-of-charge % with a temperature at the bottom.
The bar is coloured by charge: RED < 20%, YELLOW < 70%, GREEN >= 70%.

Battery (and temperature) come from Home Assistant over the tailnet -- the Rivian
integration's `saoirse_*` entities. The exact entity ids aren't known for certain,
so a few likely names are tried and the first usable one is used; the chosen SoC
entity is logged so it can be pinned later if needed.
"""
import os
import sys
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

INSTALLATION_ID = "rivianr1s"
PLATE = "SAOIRSE"

# Candidate HA entities for state-of-charge (%). First one that returns a number
# in 0..100 wins. Pin to the real entity once confirmed from the run log.
SOC_ENTITIES = [
    "sensor.saoirse_battery",
    "sensor.saoirse_battery_level",
    "sensor.saoirse_state_of_charge",
    "sensor.saoirse_soc",
    "sensor.saoirse_charge",
    "sensor.rivian_r1s_battery",
]
# Candidate temperature entities (shown bottom-right); omitted if none match.
TEMP_ENTITIES = [
    "sensor.saoirse_cabin_temperature",
    "sensor.saoirse_interior_temperature",
    "sensor.saoirse_temperature",
    "sensor.saoirse_exterior_temperature",
    "sensor.saoirse_outside_temperature",
]

RED    = (235, 60, 60)
YELLOW = (240, 200, 50)
GREEN  = (70, 200, 110)
WHITE  = (236, 240, 245)
TITLE  = (175, 182, 194)
DIM    = (120, 130, 145)
FRAME  = (95, 102, 115)


def soc_color(pct):
    if pct < 20:
        return RED
    if pct < 70:
        return YELLOW
    return GREEN


def _first_number(entities, lo=None, hi=None):
    for e in entities:
        v = tidbyt.ha_float(e)
        if v is not None and (lo is None or v >= lo) and (hi is None or v <= hi):
            return v, e
    return None, None


def render(soc, temp):
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    col = soc_color(soc)

    # Plate big across the top.
    tf = tidbyt.fit_font(d, PLATE, tidbyt.W - 2, [13, 12, 11, 10, 9])
    bb = d.textbbox((0, 0), PLATE, font=tf)
    d.text(((tidbyt.W - (bb[2] - bb[0])) // 2 - bb[0], 0), PLATE, font=tf, fill=TITLE)

    # Battery bar, full width, coloured by SoC.
    bx, by0, by1 = 1, 14, 20
    bw = tidbyt.W - 2
    d.rectangle([bx, by0, bx + bw - 1, by1], outline=FRAME)
    frac = max(0.0, min(1.0, soc / 100.0))
    fw = int((bw - 2) * frac)
    if fw > 0:
        d.rectangle([bx + 1, by0 + 1, bx + fw, by1 - 1], fill=col)

    # Bottom: SoC % (left), temperature (right).
    bf = tidbyt.font(10)
    d.text((1, 22), f"{round(soc)}%", font=bf, fill=WHITE)
    if temp is not None:
        ttxt = f"{round(temp)}\u00b0C"
        d.text((tidbyt.W - 1 - d.textlength(ttxt, font=bf), 22), ttxt, font=bf, fill=WHITE)
    return img


def run_once(log=print):
    if not tidbyt.ha_configured():
        log("  HA_URL/HA_TOKEN not set - skipping push")
        return 1
    try:
        soc, ent = _first_number(SOC_ENTITIES, 0, 100)
    except Exception as e:
        log(f"  HA unreachable ({e}) - skipping push")
        return 1
    if soc is None:
        log("  no Rivian SoC entity matched - tried: " + ", ".join(SOC_ENTITIES))
        return 1
    temp, _ = _first_number(TEMP_ENTITIES, -60, 160)
    log(f"rivianr1s: {round(soc)}% (from {ent})" + (f", {round(temp)}C" if temp is not None else ""))
    img = render(soc, temp)
    if os.environ.get("SAVE_PREVIEW"):
        img.save("preview.png")
    return tidbyt.push(img, INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
