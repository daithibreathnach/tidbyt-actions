#!/usr/bin/env python3
"""
Next SpaceX launch Tidbyt display. Shows the countdown to the next upcoming
SpaceX launch and flags when it's launching from the West Coast (Vandenberg),
which is the case that's actually visible from Indian Wells. Florida/Texas
launches are not visible from IW.

Data: Launch Library 2 (thespacedevs), public, no key. Replaces the flaky
app-store SpaceX app, which only counted 'notable' launches.
"""
import datetime
import json
import os
import sys
import urllib.request

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

INSTALLATION_ID = "spacex"
# SpaceX = launch-service-provider id 121
URL = "https://ll.thespacedevs.com/2.2.0/launch/upcoming/?limit=10&lsp__id=121"
# Visible from IW only for West-Coast pads (Vandenberg). IW is lon -116.34;
# CA pads sit west of -119, Florida ~-80, Texas ~-97. Threshold -115 isolates CA.
VISIBLE_LON = -115.0

AMBER = (240, 160, 40)
GREEN = (80, 200, 110)
WHITE = (236, 240, 245)
DIM = (120, 130, 145)


def fetch_next():
    req = urllib.request.Request(URL, headers={"User-Agent": "tidbyt-actions"})
    with urllib.request.urlopen(req, timeout=25) as r:
        results = json.load(r)["results"]
    now = datetime.datetime.now(datetime.timezone.utc)
    for L in results:
        net = L.get("net")
        if not net:
            continue
        t = datetime.datetime.fromisoformat(net.replace("Z", "+00:00"))
        if t > now:
            pad = L.get("pad") or {}
            try:
                lon = float(pad.get("longitude"))
            except (TypeError, ValueError):
                lon = 0.0
            site = ((pad.get("location") or {}).get("name") or "").split(",")[0]
            return t, (lon < VISIBLE_LON), site, (L.get("name") or "")
    return None


def fmt_delta(secs):
    if secs < 3600:
        return f"{secs // 60}m"
    if secs < 86400:
        return f"{secs // 3600}h {secs % 3600 // 60}m"
    return f"{secs // 86400}d {secs % 86400 // 3600}h"


def render(t, visible, site):
    now = datetime.datetime.now(datetime.timezone.utc)
    secs = max(0, int((t - now).total_seconds()))
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((1, 0), "SPACEX", font=tidbyt.font(7), fill=GREEN if visible else AMBER)

    big = "T-" + fmt_delta(secs)
    f = tidbyt.fit_font(d, big, tidbyt.W - 2, [15, 14, 13, 12, 11])
    d.text(((tidbyt.W - d.textlength(big, font=f)) // 2, 9), big, font=f, fill=WHITE)

    if visible:
        bot, col = "VISIBLE IW", GREEN
    else:
        bot, col = (site or "launch")[:12], DIM
    bf = tidbyt.font(6)
    d.text(((tidbyt.W - d.textlength(bot, font=bf)) // 2, 25), bot, font=bf, fill=col)
    return img


def run_once(log=print):
    try:
        nxt = fetch_next()
    except Exception as e:
        log(f"  Launch Library unreachable ({e}) - skipping push")
        return 1
    if not nxt:
        log("  no upcoming SpaceX launch found - skipping push")
        return 1
    t, visible, site, name = nxt
    log(f"spacex: {t.isoformat()} site={site!r} visible_IW={visible} ({name})")
    img = render(t, visible, site)
    if os.environ.get("SAVE_PREVIEW"):
        img.save("preview.png")
    return tidbyt.push(img, INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
