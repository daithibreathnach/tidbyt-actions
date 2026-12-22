#!/usr/bin/env python3
"""
Planes Overhead Tidbyt Display -- one-shot (GitHub Actions) edition.

Shows the nearest aircraft to each house: callsign, altitude, type, distance
and bearing. Data from adsb.lol (free, no API key).

Unlike the other Tidbyt apps, this renders a DIFFERENT frame per device -
each display shows the sky above its own house.

Differences from the NAS loop version this was migrated from:
  * No --loop / single-instance guard. Runs once and exits; the GitHub Actions
    cron schedule is the loop now.
  * Per-device push tokens come from ENVIRONMENT VARIABLES (GitHub Secrets),
    never from source. A site with no token set is skipped, so you can start
    with one device and add the other later.
  * Stateless -- nothing cached between runs.

Exit status: 0 if every configured site pushed OK, 1 if any push failed or no
site is configured (so a failed run is visible in the Actions UI).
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

# ── Config ────────────────────────────────────────────────────
# device_id and geo are NOT secret and stay in source. The per-device push
# token is read from the named environment variable (a GitHub Secret).
# (device_id, token_env, label, latitude, longitude)
SITES = [
    (
        "motherly-merciful-ultimate-fulmar-362",
        "TIDBYT_TOKEN_IW",
        "Indian Wells", 33.72, -116.34,
    ),
    (
        "unstintingly-blameless-optimistic-takin-59a",
        "TIDBYT_TOKEN_MANSON",
        "Manson", 47.89, -120.16,
    ),
]

API           = "https://api.adsb.lol/v2/point/{lat}/{lon}/{nm}"
RADIUS_NM     = 30           # how far out to look
INSTALLATION_ID   = "planes"
NM_TO_MI      = 1.15078
W, H = 64, 32

HERE = Path(__file__).parent

BLUE        = (59, 130, 246)
BLUE_BRIGHT = (124, 196, 255)
YELLOW      = (255, 214, 10)
WHITE       = (228, 235, 248)
DIM         = (120, 128, 140)

UA = {"User-Agent": "planes-tidbyt/1.0 (personal use)"}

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


def compass(bearing):
    if bearing is None:
        return ""
    dirs = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
    return dirs[int((float(bearing) % 360) / 45.0 + 0.5) % 8]


def fetch_nearest(lat, lon):
    """Nearest airborne aircraft within RADIUS_NM, or None."""
    url = API.format(lat=lat, lon=lon, nm=RADIUS_NM)
    req = urllib.request.Request(url, headers=UA)
    with web.urlopen(req, timeout=20) as r:
        data = json.loads(r.read().decode())

    airborne = []
    for ac in data.get("ac") or []:
        # alt_baro is the string "ground" for aircraft on the tarmac.
        if str(ac.get("alt_baro")).lower() == "ground":
            continue
        if ac.get("dst") is None:
            continue
        airborne.append(ac)
    if not airborne:
        return None
    return min(airborne, key=lambda a: a["dst"])


def fmt_alt(alt):
    try:
        alt = float(alt)
    except (TypeError, ValueError):
        return None
    if alt >= 10000:
        return f"{round(alt / 1000)}K"
    if alt >= 1000:
        return f"{alt / 1000:.1f}K"
    return str(int(alt))


def render(ac):
    img = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(img)

    if ac is None:
        t = "NO TRAFFIC"
        f = fit_font(d, t, W - 2, (10, 9, 8, 7))
        d.text(((W - d.textlength(t, font=f)) / 2, 6), t, font=f, fill=DIM)
        sub = f"within {round(RADIUS_NM * NM_TO_MI)}mi"
        sf = fit_font(d, sub, W - 2, (8, 7, 6))
        d.text(((W - d.textlength(sub, font=sf)) / 2, 18), sub, font=sf, fill=BLUE)
        return img

    # ── Row 1: callsign (fall back to registration) ───────────────────────
    call = (ac.get("flight") or ac.get("r") or "?").strip() or "?"
    cf = fit_font(d, call, W - 2, (12, 11, 10, 9, 8))
    d.text(((W - d.textlength(call, font=cf)) / 2, -1), call, font=cf, fill=BLUE_BRIGHT)

    # ── Row 2: altitude (big) + aircraft type (right) ─────────────────────
    y2 = 11
    typ = (ac.get("t") or "").strip()
    tf = bfont(8)
    tw = d.textlength(typ, font=tf) if typ else 0
    if typ:
        d.text((W - 1 - tw, y2 + 3), typ, font=tf, fill=BLUE)

    alt = fmt_alt(ac.get("alt_baro"))
    if alt:
        af = fit_font(d, alt, W - 3 - (tw + 2 if typ else 0), (12, 11, 10, 9))
        d.text((2, y2), alt, font=af, fill=WHITE)

    # ── Row 3: distance + bearing from the house ──────────────────────────
    dst = ac.get("dst")
    if dst is not None:
        line = f"{round(float(dst) * NM_TO_MI)}mi {compass(ac.get('dir'))}".strip()
        lf = fit_font(d, line, W - 2, (9, 8, 7))
        d.text(((W - d.textlength(line, font=lf)) / 2, 22), line, font=lf, fill=YELLOW)

    return img


def push(img, device_id, api_key):
    buf = BytesIO()
    img.save(buf, format="WebP", lossless=True)
    payload = json.dumps({
        "image": base64.b64encode(buf.getvalue()).decode(),
        "installationID": INSTALLATION_ID,
        "background": True,
    }).encode()
    req = urllib.request.Request(
        f"https://api.tidbyt.com/v0/devices/{device_id}/push",
        data=payload, method="POST",
        headers={"Authorization": f"Bearer {api_key}",
                 "Content-Type": "application/json"})
    with web.urlopen(req, timeout=15) as r:
        return r.status


def run_once(log=print):
    stamp = f"[{datetime.now():%H:%M:%S}]"
    configured = failed = 0
    for device_id, token_env, label, lat, lon in SITES:
        api_key = os.environ.get(token_env)
        if not api_key:
            log(f"{stamp} {label}: no {token_env} set - skipping")
            continue
        configured += 1
        try:
            ac = fetch_nearest(lat, lon)
        except Exception as e:
            failed += 1
            log(f"{stamp} {label}: fetch failed ({e}) - skipping")
            continue

        img = render(ac)
        if os.environ.get("SAVE_PREVIEW"):
            img.save(str(HERE / f"tidbyt_planes_{label.split()[0].lower()}_preview.png"))
        if ac:
            log(f"{stamp} {label}: {(ac.get('flight') or ac.get('r') or '?').strip()} "
                f"{fmt_alt(ac.get('alt_baro'))} {ac.get('t') or ''} "
                f"{round(float(ac['dst']) * NM_TO_MI)}mi {compass(ac.get('dir'))}")
        else:
            log(f"{stamp} {label}: no traffic within {RADIUS_NM}nm")
        try:
            log(f"  {label} -> HTTP {push(img, device_id, api_key)}")
        except Exception as e:
            failed += 1
            log(f"  {label} -> ERROR: {e}")
    if configured == 0:
        log("No sites configured (set TIDBYT_TOKEN_IW and/or TIDBYT_TOKEN_MANSON).")
        return 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(run_once())
