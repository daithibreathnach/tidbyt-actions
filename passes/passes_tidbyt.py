#!/usr/bin/env python3
"""
WA mountain pass status Tidbyt display -- slot `passes`.

Rebuilds the legacy NAS app, NAS-free. Shows Stevens and Blewett passes; the pass
NAME turns RED when the pass is closed, GREEN when open, with an OPEN/CLOSED tag.
Data: WSDOT's public ArcGIS mountain-pass FeatureServer (no API key).
"""
import os
import sys
import json
import urllib.request
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

INSTALLATION_ID = "passes"

# (display label, substring to match WSDOT PassName). Add rows here to show more.
PASSES = [
    ("STEVENS", "Stevens"),
    ("BLEWETT", "Blewett"),
]

URL = ("https://data.wsdot.wa.gov/arcgis/rest/services/TravelInformation/"
       "TravelInfoMtPassReports/FeatureServer/0/query"
       "?where=1%3D1&outFields=PassName,RoadCondition,PublicMessage1&f=json")

RED   = (235, 60, 60)
GREEN = (70, 200, 110)
DIM   = (120, 130, 145)


def _closed(attrs):
    text = ((attrs.get("RoadCondition") or "") + " "
            + (attrs.get("PublicMessage1") or "")).lower()
    return "closed" in text


def fetch_status():
    """Map each configured pass label -> is_closed (True/False), None if missing."""
    req = urllib.request.Request(URL, headers={"User-Agent": "tidbyt-actions"})
    with urllib.request.urlopen(req, timeout=20) as r:
        feats = json.load(r).get("features", [])
    out = {}
    for label, match in PASSES:
        hit = next((f["attributes"] for f in feats
                    if match.lower() in str(f["attributes"].get("PassName", "")).lower()), None)
        out[label] = (None if hit is None else _closed(hit))
    return out


def render(status):
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, (label, _m) in enumerate(PASSES):
        y = i * 16
        closed = status.get(label)
        if closed is None:
            col, tag = DIM, "--"
        else:
            col, tag = (RED, "CLOSED") if closed else (GREEN, "OPEN")
        d.text((1, y + 2), label, font=tidbyt.font(10), fill=col)
        tf = tidbyt.font(8)
        d.text((tidbyt.W - 1 - d.textlength(tag, font=tf), y + 4), tag, font=tf, fill=col)
    return img


def run_once(log=print):
    try:
        status = fetch_status()
    except Exception as e:
        log(f"  WSDOT unreachable ({e}) - skipping push")
        return 1
    log("passes: " + ", ".join(
        f"{l} {('?' if status[l] is None else ('CLOSED' if status[l] else 'open'))}"
        for l, _ in PASSES))
    img = render(status)
    if os.environ.get("SAVE_PREVIEW"):
        img.save("preview.png")
    return tidbyt.push(img, INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
