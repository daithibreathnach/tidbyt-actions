#!/usr/bin/env python3
"""
ISS visible pass Tidbyt display -- slot `iss`. Each house gets its own passes.

Scene 1: the station over the turning Earth, with when the next NAKED-EYE pass starts.
Scene 2: that pass from the house: where it rises, how high it climbs, where it sets.
Passes are computed LOCALLY with skyfield from Celestrak TLEs -- no API key, no rate limit.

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
import math
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import pixelfont as P, stage as S, tidbyt, weatherart as A, web  # noqa: E402
from skyfield.api import Loader, wgs84, EarthSatellite

# -- Sites -------------------------------------------------------------------
# label -> (altitude_m, timezone, landscape); the rest comes from tidbyt.DEVICES.
SITES = {
    "Indian Wells": (130, "America/Los_Angeles", A.desert),
    "Manson": (360, "America/Los_Angeles", A.manson),
}

TLE_URL          = "https://celestrak.org/NORAD/elements/gp.php?CATNR=25544&FORMAT=TLE"
TLE_MAX_AGE_SEC  = 12 * 3600
SEARCH_DAYS      = 45
MIN_ELEVATION    = 10.0
SUN_MAX_ALT      = -6.0
RECOMPUTE_SEC    = 6 * 3600
SOON_SEC         = 60 * 60
INSTALLATION_ID  = "iss"

STATE = Path(os.environ.get("ISS_STATE_DIR", Path(__file__).parent / ".state"))
STATE.mkdir(parents=True, exist_ok=True)
TLE_PATH = STATE / "iss_tle.json"

UA = {"User-Agent": "iss-tidbyt/2.0 (personal use)"}

_loader = Loader(str(STATE), verbose=False)
_ts = _loader.timescale()
_eph = None


def ephemeris():
    global _eph
    if _eph is None:
        _eph = _loader("de421.bsp")   # ~17 MB; downloads into STATE once
    return _eph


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


def when(p, live, tzname):
    """(line 1, line 2, colour) for the next pass."""
    start, now = p["startUTC"], time.time()
    if live:
        return "NOW", "look up!", (255, 224, 80)
    if start - now <= SOON_SEC:
        return "in", fmt_countdown(start - now), (255, 224, 80)
    tz = ZoneInfo(tzname)
    t, today = datetime.fromtimestamp(start, tz), datetime.now(tz).date()
    days = (t.date() - today).days
    day = "Today" if days == 0 else f"{t:%a}" if days < 7 else f"{t.day} {t:%b}"
    return day, f"{t.hour % 12 or 12}:{t:%M}{'am' if t.hour < 12 else 'pm'}", (130, 205, 255)


def _station(d, x, y, f):
    """27 x 15: truss, four pairs of solar wings, the modules in the middle."""
    gold = A.mix((214, 140, 40), (255, 226, 130), .5 + .5 * math.sin(f * .09))
    for px in (0, 5, 19, 24):
        for py in (0, 9):
            d.rectangle([x + px, y + py, x + px + 2, y + py + 5], fill=gold)
            d.line([x + px + 1, y + py, x + px + 1, y + py + 5], fill=A.mix(gold, (60, 30, 10), .55))
    d.line([x, y + 7, x + 26, y + 7], fill=(196, 202, 214))
    d.rectangle([x + 12, y + 3, x + 14, y + 12], fill=(238, 240, 246))
    d.line([x + 14, y + 3, x + 14, y + 12], fill=(160, 166, 180))
    d.rectangle([x + 10, y + 5, x + 16, y + 6], fill=(220, 224, 232))
    d.line([x + 9, y + 9, x + 9, y + 11], fill=(236, 236, 240))
    d.line([x + 17, y + 9, x + 17, y + 11], fill=(236, 236, 240))
    if f % 24 < 3:
        d.point([(x + 13, y + 13)], fill=(255, 60, 60))


def scene_station(p, live, tzname, n=84):
    top, line, col = when(p, live, tzname)
    out = []
    for f in range(n):
        img, d = S.canvas((2, 3, 12))
        A.stars(d, 64, 22, f, 0, 20)
        for x in range(64):                                      # the Earth turning underneath
            y = 27 - round(4 * math.sin(math.pi * (x + 4) / 72))
            for yy in range(y, 32):
                land = math.sin((x + f * .35) * .19 + yy * .5) + math.sin((x + f * .35) * .07 - yy) > .75
                cloud = math.sin((x + f * .45) * .31 + yy * 1.7) > .86
                d.point([(x, yy)], fill=(214, 226, 240) if cloud else (44, 122, 74) if land else (22, 70, 156))
            d.point([(x, y - 1)], fill=(110, 190, 255))
        k = S.ease(f / 30)
        _station(d, round(66 - 31 * k + math.sin(f * .05) * 1.2), round(3 + math.sin(f * .07) * 1.2), f)
        S.outlined(d, 1, 0, "ISS", S.WHITE, (2, 3, 12), P.text)
        if f > 14:
            S.outlined(d, 1, 9, top, col, (2, 3, 12))
        if f > 20:
            S.outlined(d, 1, 18, line, col if not live or f % 12 < 8 else S.WHITE, (2, 3, 12))
        out.append(img)
    return out


def scene_pass(p, live, land, n=96):
    el, s = float(p.get("maxEl") or 0), {"light": 0, "temp": 5, "snowy": False, "wind": 4}
    peak = 6 + 12 * min(1, el / 90)
    mins = max(1, round((p["endUTC"] - p["startUTC"]) / 60))
    a, b = p.get("startAzCompass") or "", p.get("endAzCompass") or ""
    arc = lambda k: (4 + 55 * k, 22 - peak * math.sin(math.pi * k))
    out = []
    for f in range(n):
        img, d = S.canvas()
        A.sky(d, 64, 32, 0)
        A.stars(d, 64, 20, f, 0, 18)
        land(d, 64, 32, f, s)
        for i in range(0, 41, 2):
            d.point([tuple(map(round, arc(i / 40)))], fill=(70, 86, 130))
        k = min(1, max(0, f - 6) / 66)
        for i in range(10):                                      # the fading trail, then the station
            q = k - i * .018
            if 0 < q:
                d.point([tuple(map(round, arc(q)))], fill=A.mix((255, 250, 210), (40, 50, 90), i / 10))
        x, y = map(round, arc(k))
        d.point([(x, y), (x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)], fill=(255, 250, 210))
        S.outlined(d, 1, 24, a, (120, 230, 160))
        S.outlined(d, 63 - P.prose_w(b), 24, b, (255, 150, 120))
        if f < n // 2:
            t = f"{el:.0f}"
            x = (64 - P.prose_w(t) - 7 - P.prose_w("up")) // 2    # "high" ran into NW / SE
            S.outlined(d, x, 24, t, S.WHITE)
            P.degree(d, x + P.prose_w(t) + 1, 24, S.WHITE)
            S.outlined(d, x + P.prose_w(t) + 7, 24, "up", S.WHITE)
        else:
            t = f"{mins} min"
            S.outlined(d, (64 - P.prose_w(t)) // 2, 24, t, S.WHITE)
        out.append(img)
    return out


def scene_none(n=100):
    out = []
    for f in range(n):
        img, d = S.canvas((2, 3, 12))
        A.stars(d, 64, 32, f, 0, 26)
        _station(d, round(70 - f), 12, f)
        S.outlined(d, 1, 0, "No passes", S.DIM, (2, 3, 12))
        S.outlined(d, 1, 25, f"for {SEARCH_DAYS} days", S.DIM, (2, 3, 12))
        out.append(img)
    return out


def frames(p, live, tzname, land):
    return S.join(scene_station(p, live, tzname), scene_pass(p, live, land)) if p else scene_none()


def run_once(log=print):
    def build(label, lat, lon):
        alt, tzname, land = SITES[label]
        p, live = pick(get_passes(label, lat, lon, alt, log))
        if p is None:
            log(f"{label}: no visible passes in {SEARCH_DAYS}d")
        else:
            local = datetime.fromtimestamp(p["startUTC"], ZoneInfo(tzname))
            log(f"{label}: {'LIVE' if live else local.strftime('%a %d %b %I:%M%p')} "
                f"{p.get('startAzCompass')}-{p.get('endAzCompass')} {round(float(p.get('maxEl') or 0))}deg "
                f"(in {fmt_countdown(p['startUTC'] - time.time())})")
        return frames(p, live, tzname, land)
    return tidbyt.push_each(build, INSTALLATION_ID, frame_ms=S.FRAME_MS, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
