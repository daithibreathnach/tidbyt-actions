#!/usr/bin/env python3
"""
IW solar production Tidbyt display.

Reads IW Home Assistant over the tailnet (the Actions runner joins the tailnet
via the Tailscale step in the workflow; HA itself is Tailscale-only, off Nabu
Casa). Shows current total PV power big, with today's energy under it. Replaces
the NAS 'solarprod' app (installID 'solarprod') that froze when the NAS went down.

Env: HA_URL (http://<tailnet-ip>:8123), HA_TOKEN (long-lived), plus the Tidbyt
device tokens. Run locally with HA_URL/HA_TOKEN set and SAVE_PREVIEW=1.
"""

import os
import sys
import json
import urllib.request
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

INSTALLATION_ID = "solarprod"
POWER_ENTITY = "sensor.solar_total_power"   # W, both arrays
TODAY_ENTITY = "sensor.solar_total_today"   # kWh today

AMBER = (255, 190, 40)
WHITE = (236, 240, 245)
DIM   = (120, 130, 145)


def ha_state(entity):
    url = os.environ["HA_URL"].rstrip("/") + "/api/states/" + entity
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + os.environ["HA_TOKEN"]})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)


def _num(state):
    try:
        return float(state["state"])
    except (TypeError, ValueError):
        return None


def render(power_w, today_kwh):
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((1, -1), "SOLAR", font=tidbyt.font(7), fill=AMBER)

    if power_w is None:
        ptxt = "--"
    elif power_w >= 1000:
        ptxt = f"{power_w / 1000:.2f}kW"
    else:
        ptxt = f"{int(round(power_w))}W"
    f = tidbyt.fit_font(d, ptxt, tidbyt.W - 2, [16, 15, 14, 13, 12, 11])
    bbox = d.textbbox((0, 0), ptxt, font=f)
    d.text(((tidbyt.W - (bbox[2] - bbox[0])) // 2 - bbox[0], 9), ptxt, font=f,
           fill=AMBER if power_w else DIM)

    today = "-- today" if today_kwh is None else f"{today_kwh:.1f} kWh today"
    tf = tidbyt.font(7)
    d.text(((tidbyt.W - d.textlength(today, font=tf)) // 2, 24), today, font=tf, fill=DIM)
    return img


def run_once(log=print):
    if not (os.environ.get("HA_URL") and os.environ.get("HA_TOKEN")):
        log("  HA_URL/HA_TOKEN not set - cannot reach IW HA, skipping push")
        return 1
    try:
        power_w = _num(ha_state(POWER_ENTITY))
        today_kwh = _num(ha_state(TODAY_ENTITY))
    except Exception as e:
        log(f"  IW HA unreachable ({e}) - skipping push")
        return 1
    log(f"solar: {power_w} W now, {today_kwh} kWh today")
    img = render(power_w, today_kwh)
    if os.environ.get("SAVE_PREVIEW"):
        img.save("preview.png")
    return tidbyt.push(img, INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
