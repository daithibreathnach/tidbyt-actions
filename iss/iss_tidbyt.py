#!/usr/bin/env python3
"""
ISS Visible Pass Tidbyt Display -- one-shot (GitHub Actions) edition.

Shows the next NAKED-EYE visible pass of the ISS over each house: local time,
ground track, peak elevation, and a countdown. Passes are computed LOCALLY with
skyfield from Celestrak TLEs -- no API key, no rate limit.

Differences from the NAS loop version this was migrated from:
  * No --loop / single-instance guard. Runs once and exits; the GitHub Actions
    cron schedule is the loop now.
  * Per-device push tokens come from ENVIRONMENT VARIABLES (GitHub Secrets),
    never from source. A site with no token set is skipped, so you can start
    with one device and add the other later.
  * All mutable state (de421.bsp ephemeris, cached TLE, computed passes) lives
    under $ISS_STATE_DIR (default ./.state). On Actions this directory is
    restored/saved by actions/cache so the 17 MB ephemeris downloads once and
    the TLE is fetched only when >12 h stale -- which keeps us polite to
    Celestrak even though the job runs every 30 minutes.

Exit status: 0 if every configured site pushed OK, 1 if any push failed (so a
failed run is visible in the Actions UI).
"""

import os
import sys
import json
import base64
import time
import urllib.request
from io import BytesIO
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import web  # noqa: E402
from skyfield.api import Loader, wgs84, EarthSatellite

# -- Sites -------------------------------------------------------------------
# device_id and geo are NOT secret and stay in source. The per-device push
# token is read from the named environment variable (a GitHub Secret).
# (device_id, token_env, label, lat, lon, altitude_m, timezone)
SITES = [
    ("motherly-merciful-ultimate-fulmar-362", "TIDBYT_TOKEN_IW",
     "Indian Wells", 33.72, -116.34, 130, "America/Los_Angeles"),
    ("unstintingly-blameless-optimistic-takin-59a", "TIDBYT_TOKEN_MANSON",
     "Manson", 47.89, -120.16, 360, "America/Los_Angeles"),
]

TLE_URL          = "https://celestrak.org/NORAD/elements/gp.php?CATNR=25544&FORMAT=TLE"
TLE_MAX_AGE_SEC  = 12 * 3600
SEARCH_DAYS      = 45
MIN_ELEVATION    = 10.0
SUN_MAX_ALT      = -6.0
RECOMPUTE_SEC    = 6 * 3600
SOON_SEC         = 60 * 60
DAY_SEC          = 24 * 3600
INSTALLATION_ID  = "iss"
W, H = 64, 32

STATE = Path(os.environ.get("ISS_STATE_DIR", Path(__file__).parent / ".state"))
STATE.mkdir(parents=True, exist_ok=True)
TLE_PATH = STATE / "iss_tle.json"

BLUE_BRIGHT = (124, 196, 255)
YELLOW      = (255, 214, 10)
WHITE       = (228, 235, 248)
DIM         = (120, 128, 140)
BLUE        = (59, 130, 246)

UA = {"User-Agent": "iss-tidbyt/2.0 (personal use)"}

_BOLD_PATHS = ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
               "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
               "C:/Windows/Fonts/consolab.ttf", "C:/Windows/Fonts/arialbd.ttf")
_font_cache = {}

_loader = Loader(str(STATE), verbose=False)
_ts = _loader.timescale()
_eph = None


def ephemeris():
    global _eph
    if _eph is None:
        _eph = _loader("de421.bsp")   # ~17 MB; downloads into STATE once
    return _eph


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


def get_tle(log):
    if TLE_PATH.exists():
        try:
            blob = json.loads(TLE_PATH.read_text(encoding="utf-8"))
            if time.time() - blob.get("fetched_at", 0) < TLE_MAX_AGE_SEC:
                return blob["line1"], blob["line2"]
        except Exception:
            pass
    req = urllib.request.Request(TLE_URL, headers=UA)
    with web.urlopen(req, timeout=25) as r:
        lines = [ln.strip() for ln in r.read().decode().splitlines() if ln.strip()]
    if len(lines) < 3 or not lines[1].startswith("1 "):
        raise RuntimeError(f"unexpected TLE payload: {lines[:2]}")
    TLE_PATH.write_text(json.dumps({"fetched_at": time.time(),
                                    "line1": lines[1], "line2": lines[2]}), encoding="utf-8")
    log(f"  fetched fresh ISS TLE (epoch line: {lines[1][18:32]})")
    return lines[1], lines[2]


def compute_passes(line1, line2, lat, lon, alt_m, days):
    sat = EarthSatellite(line1, line2, "ISS", _ts)
    observer = wgs84.latlon(lat, lon, elevation_m=alt_m)
    eph = ephemeris()
    sun, earth = eph["sun"], eph["earth"]
    t0 = _ts.from_datetime(datetime.now(timezone.utc))
    t1 = _ts.from_datetime(datetime.now(timezone.utc) + timedelta(days=days))
    times, events = sat.find_events(observer, t0, t1, altitude_degrees=MIN_ELEVATION)

    passes, cur = [], {}
    for t, e in zip(times, events):
        if e == 0:
            cur = {"rise": t}
        elif e == 1 and cur:
            cur["culm"] = t
        elif e == 2 and cur.get("culm") is not None:
            cur["set"] = t
            passes.append(cur)
            cur = {}

    out = []
    for p in passes:
        tc = p["culm"]
        if not bool(sat.at(tc).is_sunlit(eph)):
            continue
        sun_alt = (earth + observer).at(tc).observe(sun).apparent().altaz()[0].degrees
        if sun_alt > SUN_MAX_ALT:
            continue
        max_el = (sat - observer).at(tc).altaz()[0].degrees
        _, rise_az, _ = (sat - observer).at(p["rise"]).altaz()
        _, set_az, _ = (sat - observer).at(p["set"]).altaz()
        out.append({
            "startUTC": p["rise"].utc_datetime().timestamp(),
            "endUTC": p["set"].utc_datetime().timestamp(),
            "maxEl": float(max_el),
            "startAzCompass": compass(rise_az.degrees),
            "endAzCompass": compass(set_az.degrees),
        })
    return out


def cache_path(label):
    return STATE / f"passes_{label.split()[0].lower()}.json"


def get_passes(label, lat, lon, alt, log):
    path = cache_path(label)
    cached, computed_at = [], 0
    if path.exists():
        try:
            blob = json.loads(path.read_text(encoding="utf-8"))
            cached, computed_at = blob.get("passes") or [], blob.get("computed_at", 0)
        except Exception:
            pass
    now = time.time()
    if any(p.get("endUTC", 0) > now for p in cached) and (now - computed_at) < RECOMPUTE_SEC:
        return cached
    try:
        line1, line2 = get_tle(log)
        passes = compute_passes(line1, line2, lat, lon, alt, SEARCH_DAYS)
        path.write_text(json.dumps({"computed_at": now, "passes": passes}), encoding="utf-8")
        log(f"  {label}: computed {len(passes)} visible passes over {SEARCH_DAYS}d")
        return passes
    except Exception as e:
        log(f"  {label}: compute failed ({e}) - using cached")
        return cached


def pick(passes):
    now = time.time()
    for p in sorted(passes, key=lambda x: x.get("startUTC", 0)):
        if p.get("startUTC", 0) <= now <= p.get("endUTC", 0):
            return p, True
        if p.get("startUTC", 0) > now:
            return p, False
    return None, False


def fmt_countdown(secs):
    secs = max(0, int(secs))
    d, rem = divmod(secs, 86400)
    h, rem = divmod(rem, 3600)
    m, s = divmod(rem, 60)
    if d:
        return f"{d}d {h}h {m}m"
    if h:
        return f"{h}h {m}m"
    if m:
        return f"{m}m"
    return f"{s}s"


def render(p, is_live, tzname):
    img = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    if p is None:
        t = "NO PASSES"
        f = fit_font(d, t, W - 2, (10, 9, 8, 7))
        d.text(((W - d.textlength(t, font=f)) / 2, 6), t, font=f, fill=DIM)
        sub = f"next {SEARCH_DAYS}d"
        sf = fit_font(d, sub, W - 2, (8, 7, 6))
        d.text(((W - d.textlength(sub, font=sf)) / 2, 18), sub, font=sf, fill=BLUE)
        return img

    now = time.time()
    until = p.get("startUTC", 0) - now
    tz = ZoneInfo(tzname)
    accent = YELLOW if (is_live or until <= SOON_SEC) else BLUE_BRIGHT

    d.text((2, -1), "ISS NOW" if is_live else "ISS", font=bfont(9), fill=accent)
    el = p.get("maxEl")
    if el is not None:
        es = f"{round(float(el))}\N{DEGREE SIGN}"
        d.text((W - 2 - d.textlength(es, font=bfont(9)), -1), es, font=bfont(9), fill=DIM)

    if is_live:
        hero = "OVERHEAD"
    elif until <= SOON_SEC or until >= DAY_SEC:
        hero = fmt_countdown(until)
    else:
        local = datetime.fromtimestamp(p["startUTC"], tz)
        hero = local.strftime("%I:%M%p").lstrip("0").replace("AM", "A").replace("PM", "P")
    hf = fit_font(d, hero, W - 4, (15, 14, 13, 12, 11, 10, 9))
    d.text(((W - d.textlength(hero, font=hf)) / 2, 10), hero, font=hf, fill=WHITE)

    start = (p.get("startAzCompass") or "").strip()
    end = (p.get("endAzCompass") or "").strip()
    path = f"{start}-{end}" if start and end else (start or end)
    if not is_live and until > SOON_SEC:
        begins = datetime.fromtimestamp(p["startUTC"], tz)
        if begins.date() != datetime.now(tz).date():
            day = begins.strftime("%a").upper()
            path = f"{day} {path}" if path else day
    if path:
        pf = fit_font(d, path, W - 2, (9, 8, 7, 6))
        d.text(((W - d.textlength(path, font=pf)) / 2, 22), path, font=pf, fill=accent)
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
    stamp = f"[{datetime.now(timezone.utc):%H:%M:%S}]"
    configured = failed = 0
    for device_id, token_env, label, lat, lon, alt, tzname in SITES:
        api_key = os.environ.get(token_env)
        if not api_key:
            log(f"{stamp} {label}: no {token_env} set - skipping")
            continue
        configured += 1
        passes = get_passes(label, lat, lon, alt, log)
        p, is_live = pick(passes)
        img = render(p, is_live, tzname)
        if os.environ.get("ISS_SAVE_PREVIEW"):
            img.save(str(STATE / f"preview_{label.split()[0].lower()}.png"))
        if p is None:
            log(f"{stamp} {label}: no visible passes in {SEARCH_DAYS}d")
        else:
            local = datetime.fromtimestamp(p["startUTC"], ZoneInfo(tzname))
            log(f"{stamp} {label}: {'LIVE' if is_live else local.strftime('%a %d %b %I:%M%p')} "
                f"{p.get('startAzCompass')}-{p.get('endAzCompass')} "
                f"{round(float(p.get('maxEl') or 0))}deg "
                f"(in {fmt_countdown(p['startUTC'] - time.time())})")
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
