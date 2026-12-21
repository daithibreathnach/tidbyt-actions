#!/usr/bin/env python3
"""
IW water / leak monitor Tidbyt display via the HA bridge. Replaces NAS 'leaksensor'.
IW uses a Droplet flow monitor: big status (OK / ALERT / OFFLINE) + current flow rate.
"""
import os
import sys
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

INSTALLATION_ID = "leaksensor"
HIGH_ALERT = "binary_sensor.garage_droplet_d2f4_high_flow_alert"
UNUSUAL_ALERT = "binary_sensor.garage_droplet_d2f4_unusual_flow_alert"
FLOW_ENTITY = "sensor.droplet_d2f4_flow_rate"      # gal/min
SERVER_ENTITY = "sensor.droplet_d2f4_server_status"  # connected

WHITE = (236, 240, 245)
DIM = (120, 130, 145)
GREEN = (80, 200, 110)
RED = (240, 60, 60)
AMBER = (240, 160, 40)


def _on(entity):
    try:
        return tidbyt.ha_state(entity)["state"] == "on"
    except Exception:
        return None


def render(status, color, flow):
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((1, -1), "WATER", font=tidbyt.font(7), fill=(90, 170, 240))
    f = tidbyt.fit_font(d, status, tidbyt.W - 2, [16, 15, 14, 13, 12])
    d.text(((tidbyt.W - d.textlength(status, font=f)) // 2, 8), status, font=f, fill=color)
    sub = "-- gpm" if flow is None else f"{flow:.1f} gpm"
    sf = tidbyt.font(7)
    d.text(((tidbyt.W - d.textlength(sub, font=sf)) // 2, 24), sub, font=sf, fill=DIM)
    return img


def run_once(log=print):
    if not tidbyt.ha_configured():
        log("  HA_URL/HA_TOKEN not set - skipping push")
        return 1
    try:
        high = _on(HIGH_ALERT)
        unusual = _on(UNUSUAL_ALERT)
        flow = tidbyt.ha_float(FLOW_ENTITY)
        server = tidbyt.ha_state(SERVER_ENTITY)["state"]
    except Exception as e:
        log(f"  IW HA unreachable ({e}) - skipping push")
        return 1
    if high or unusual:
        status, color = "ALERT", RED
    elif server != "connected":
        status, color = "OFFLINE", AMBER
    else:
        status, color = "OK", GREEN
    log(f"water: {status} flow={flow} server={server}")
    img = render(status, color, flow)
    if os.environ.get("SAVE_PREVIEW"):
        img.save("preview.png")
    return tidbyt.push(img, INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
