#!/usr/bin/env python3
"""
Stock-ticker Tidbyt display (default MSFT) -- one-shot (GitHub Actions) edition.

Fetches the live price + previous close from Yahoo Finance (no API key) and
pushes a 64x32 frame to the Tidbyt devices. Price/change are GREEN when up on
the day and RED when down.

Migrated from the NAS loop version: no --loop (cron is the loop), and the
per-device push tokens come from ENVIRONMENT VARIABLES (GitHub Secrets), never
from source. Stateless -- nothing cached between runs.
"""

import os
import sys
import json
import base64
import urllib.request
from io import BytesIO
from datetime import datetime
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import web  # noqa: E402

# (device_id, token_env, label) -- device_id is not secret; the push token is
# read from the named env var. A device with no token set is skipped.
DEVICES = [
    ("motherly-merciful-ultimate-fulmar-362", "TIDBYT_TOKEN_IW", "Indian Wells"),
    ("unstintingly-blameless-optimistic-takin-59a", "TIDBYT_TOKEN_MANSON", "Manson"),
]

TICKER            = "MSFT"
INSTALLATION_ID   = "msftstock"
W, H = 64, 32

WHITE = (228, 235, 248)
GREY  = (120, 130, 150)
GREEN = (34, 214, 94)
RED   = (255, 64, 72)

_BOLD_PATHS = ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
               "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
               "C:/Windows/Fonts/consolab.ttf", "C:/Windows/Fonts/arialbd.ttf",
               "C:/Windows/Fonts/consola.ttf")
_font_cache = {}


def bfont(size):
    if size not in _font_cache:
        f = None
        for p in _BOLD_PATHS:
            try:
                f = ImageFont.truetype(p, size); break
            except Exception:
                continue
        _font_cache[size] = f or ImageFont.load_default()
    return _font_cache[size]


def fit_font(draw, text, max_w, sizes):
    for sz in sizes:
        f = bfont(sz)
        if draw.textlength(text, font=f) <= max_w:
            return f
    return bfont(sizes[-1])


def get_quote(ticker):
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/%s"
           "?interval=1d&range=1d" % ticker)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with web.urlopen(req, timeout=15) as r:
        d = json.loads(r.read().decode())
    m = d["chart"]["result"][0]["meta"]
    price = m.get("regularMarketPrice")
    prev = m.get("chartPreviousClose") or m.get("previousClose")
    return price, prev


def _arrow(d, x, y, up, color):
    if up:
        d.polygon([(x, y + 6), (x + 7, y + 6), (x + 3, y)], fill=color)
    else:
        d.polygon([(x, y), (x + 7, y), (x + 3, y + 6)], fill=color)


def render(ticker, price, prev):
    img = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(img)

    if price is None or prev is None:
        d.text((1, 11), ticker, font=bfont(11), fill=WHITE)
        d.text((1, 0), "no data", font=bfont(7), fill=GREY)
        return img

    up = price >= prev
    col = GREEN if up else RED
    chg = price - prev
    pct = (chg / prev * 100) if prev else 0.0

    # Row 1: ticker (white) + up/down arrow (green/red)
    d.text((1, 0), ticker, font=bfont(10), fill=WHITE)
    _arrow(d, W - 9, 2, up, col)

    # Row 2: big price, colored
    pstr = f"{price:,.2f}"
    pf = fit_font(d, pstr, W - 3, (15, 14, 13, 12, 11))
    d.text((1, 10), pstr, font=pf, fill=col)

    # Row 3: $ change (left) + percent (right), small, colored
    cf = bfont(9)
    chg_s = "%+.2f" % chg
    pct_s = "%+.2f%%" % pct
    d.text((1, 23), chg_s, font=cf, fill=col)
    pw = d.textlength(pct_s, font=cf)
    d.text((W - 1 - pw, 23), pct_s, font=cf, fill=col)

    return img


def push(img, background=True):
    buf = BytesIO()
    img.save(buf, format="WebP", lossless=True)
    image_b64 = base64.b64encode(buf.getvalue()).decode()
    payload = json.dumps({"image": image_b64, "installationID": INSTALLATION_ID,
                          "background": background}).encode()
    results = []
    for device_id, token_env, label in DEVICES:
        api_key = os.environ.get(token_env)
        if not api_key:
            results.append((label, None, f"no {token_env} set - skipping"))
            continue
        try:
            req = urllib.request.Request(
                "https://api.tidbyt.com/v0/devices/%s/push" % device_id,
                data=payload, method="POST",
                headers={"Authorization": "Bearer %s" % api_key,
                         "Content-Type": "application/json"})
            with web.urlopen(req, timeout=15) as r:
                results.append((label, r.status, None))
        except Exception as e:
            results.append((label, None, str(e)))
    return results


def run_once(log=print):
    try:
        price, prev = get_quote(TICKER)
    except Exception as e:
        log("  quote fetch failed (%s) - skipping push" % e)
        return 1
    img = render(TICKER, price, prev)
    if os.environ.get("SAVE_PREVIEW"):
        img.save(str(Path(__file__).parent / "preview.png"))
    arrow = "UP" if (price is not None and prev is not None and price >= prev) else "DOWN"
    log("[%s] %s %.2f (%s)" % (datetime.now().strftime("%H:%M:%S"), TICKER,
                               price if price else 0, arrow))
    results = push(img)
    for label, status, err in results:
        log("  %s -> %s" % (label, ("HTTP " + str(status)) if not err else "ERROR: " + err))
    active = [r for r in results if not (r[2] and r[2].endswith("skipping"))]
    if not active:
        log("No devices configured (set TIDBYT_TOKEN_IW and/or TIDBYT_TOKEN_MANSON).")
        return 1
    return 1 if any(r[2] and not r[2].endswith("skipping") for r in results) else 0


if __name__ == "__main__":
    sys.exit(run_once())
