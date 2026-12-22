#!/usr/bin/env python3
"""
Bitcoin / Ethereum price Tidbyt display -- one-shot (GitHub Actions) edition.

Shows live BTC/USD + ETH/USD and 24h change; green up / red down. Data (free,
no key): CoinGecko simple price, Coinbase spot as a price-only fallback.

Migrated from the NAS loop version: no --loop/guard (cron is the loop), and the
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

INSTALLATION_ID = "btcprice"
W, H = 64, 32
UA = {"User-Agent": "btc-tidbyt/1.0"}

GOLD   = (247, 147, 26)
ETHCOL = (140, 160, 250)
WHITE  = (235, 238, 244)
GREEN  = (48, 209, 120)
RED    = (255, 74, 82)

COINS = [("BTC", "bitcoin", GOLD), ("ETH", "ethereum", ETHCOL)]

_BOLD_PATHS = ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
               "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
               "C:/Windows/Fonts/consolab.ttf", "C:/Windows/Fonts/arialbd.ttf")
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


def _get_json(url):
    with web.urlopen(urllib.request.Request(url, headers=UA), timeout=15) as r:
        return json.loads(r.read().decode())


def get_data():
    ids = ",".join(c[1] for c in COINS)
    try:
        d = _get_json("https://api.coingecko.com/api/v3/simple/price"
                      f"?ids={ids}&vs_currencies=usd&include_24hr_change=true")
        return {t: {"price": float(d[cid]["usd"]), "change": d[cid].get("usd_24h_change")}
                for (t, cid, _) in COINS}
    except Exception:
        out = {}
        for (t, _, _) in COINS:
            dd = _get_json(f"https://api.coinbase.com/v2/prices/{t}-USD/spot")
            out[t] = {"price": float(dd["data"]["amount"]), "change": None}
        return out


def render(data):
    img = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, (ticker, _, color) in enumerate(COINS):
        y = i * 16
        info = data.get(ticker) or {}
        price = info.get("price")
        chg = info.get("change")
        d.text((2, y + 3), ticker, font=bfont(11), fill=color)
        ps = f"${price:,.0f}" if price is not None else "--"
        pf = fit_font(d, ps, W - 24, (13, 12, 11, 10, 9))
        pcol = WHITE if chg is None else (GREEN if chg >= 0 else RED)
        pw = d.textlength(ps, font=pf)
        d.text((W - 2 - pw, y + 2), ps, font=pf, fill=pcol)
    d.line([(0, 15), (W, 15)], fill=(28, 32, 40))
    return img


def demo_state():
    return {"BTC": {"price": 63623, "change": -2.09},
            "ETH": {"price": 2634, "change": 1.4}}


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
                f"https://api.tidbyt.com/v0/devices/{device_id}/push",
                data=payload, method="POST",
                headers={"Authorization": f"Bearer {api_key}",
                         "Content-Type": "application/json"})
            with web.urlopen(req, timeout=15) as r:
                results.append((label, r.status, None))
        except Exception as e:
            results.append((label, None, str(e)))
    return results


def run_once(log=print, demo=False):
    try:
        data = demo_state() if demo else get_data()
    except Exception as e:
        log(f"  data unavailable ({e}) - skipping push")
        return 1
    img = render(data)
    if os.environ.get("SAVE_PREVIEW"):
        img.save(str(Path(__file__).parent / "preview.png"))
    parts = []
    for (t, _, _) in COINS:
        info = data.get(t) or {}
        c = info.get("change")
        parts.append(f"{t} ${info.get('price'):,.0f}"
                     + (f" {c:+.1f}%" if c is not None else ""))
    log(f"[{datetime.now():%H:%M:%S}] " + " | ".join(parts))
    results = push(img)
    for label, status, err in results:
        log(f"  {label} -> {'HTTP ' + str(status) if not err else 'ERROR: ' + err}")
    active = [r for r in results if not (r[2] and r[2].endswith("skipping"))]
    if not active:
        log("No devices configured (set TIDBYT_TOKEN_IW and/or TIDBYT_TOKEN_MANSON).")
        return 1
    return 1 if any(r[2] and not r[2].endswith("skipping") for r in results) else 0


if __name__ == "__main__":
    sys.exit(run_once(demo="--demo" in sys.argv))
