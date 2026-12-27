#!/usr/bin/env python3
"""
Daylight gain/loss Tidbyt display -- slot `daylight`. Each house shows its own figures.

Scene 1: today in time-lapse over that house: the sun crosses the sky and the counter runs up
to today's day length, then the change since yesterday (green = gaining, red = losing).
Scene 2: the whole year's day length, with a sun rolling along to today, and the year's
shortest and longest days.

Day LENGTH depends on latitude + date, so this needs no sunrise/sunset API: it's
the standard sunrise equation with the -0.833 deg horizon (refraction + sun
radius) and NOAA's sun position, taken at each house's own midday (the only use
of longitude). Checked against a year of Open-Meteo: daily change within 4 s. Location-aware via tidbyt.push_each, so each house shows its own figures.
"""

import os
import sys
import math
import datetime as dt

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import pixelfont as P, stage as S, tidbyt, weatherart as A  # noqa: E402

INSTALLATION_ID = "daylight"   # adopts the existing NAS slot of the same name

# Both houses are US Pacific. The runner is UTC, so date.today() there rolls to
# "tomorrow" during the local evening (16:00-24:00 PT = 00:00-08:00 UTC) -- which
# near a solstice flips the gain/lose sign a day early. Use the houses' local date.
try:
    from zoneinfo import ZoneInfo
    _PACIFIC = ZoneInfo("America/Los_Angeles")
except Exception:
    _PACIFIC = None


def _local_today():
    if _PACIFIC is not None:
        return dt.datetime.now(_PACIFIC).date()
    return dt.date.today()

GAIN, LOSE, BLUE, AMBER = S.GREEN, S.RED, (120, 180, 255), (255, 190, 70)
PLACES = {"Indian Wells": A.desert, "Manson": A.manson}


def _declination(when):
    """Solar declination (radians) at UTC datetime `when` -- NOAA/Meeus, ~0.01 deg."""
    t = (when - dt.datetime(2000, 1, 1, 12)).total_seconds() / 86400 / 36525
    mean_lon = 280.46646 + 36000.76983 * t
    m = math.radians(357.52911 + 35999.05029 * t)
    centre = ((1.914602 - 0.004817 * t) * math.sin(m)
              + 0.019993 * math.sin(2 * m) + 0.000289 * math.sin(3 * m))
    omega = math.radians(125.04 - 1934.136 * t)
    lam = math.radians(mean_lon + centre - 0.00569 - 0.00478 * math.sin(omega))
    tilt = math.radians(23.439291 - 0.0130042 * t + 0.00256 * math.cos(omega))
    return math.asin(math.sin(tilt) * math.sin(lam))


def day_length_seconds(lat_deg, lon_deg, date):
    """Seconds of daylight on `date`, using the sun's position at local midday."""
    midday_utc = (dt.datetime(date.year, date.month, date.day)
                  + dt.timedelta(hours=12 - lon_deg / 15))
    decl = _declination(midday_utc)
    lat = math.radians(lat_deg)
    cos_h = ((math.sin(math.radians(-0.833)) - math.sin(lat) * math.sin(decl))
             / (math.cos(lat) * math.cos(decl)))
    cos_h = max(-1.0, min(1.0, cos_h))          # clamp: polar day / night
    h = math.degrees(math.acos(cos_h))          # half-day arc, degrees
    return 2.0 * h / 15.0 * 3600.0


def _year(lat_deg, lon_deg, year):
    """Day length in seconds for every day of the year."""
    first = dt.date(year, 1, 1)
    return [day_length_seconds(lat_deg, lon_deg, first + dt.timedelta(days=i)) for i in range((dt.date(year + 1, 1, 1) - first).days)]


def _hms(secs):
    secs = int(round(secs))
    return f"{secs // 3600}:{secs % 3600 // 60:02d}:{secs % 60:02d}"


def _delta_text(secs):
    secs = int(round(secs))
    sign = "+" if secs >= 0 else "-"
    a = abs(secs)
    return f"{sign}{a // 60}m {a % 60:02d}s"


def scene_today(label, tlen, delta, n=104):
    col, place, out = GAIN if delta >= 0 else LOSE, PLACES[label], []
    span = tlen / 86400
    rise, sset = dt.datetime(2000, 1, 1) + dt.timedelta(days=.5 - span / 2), dt.datetime(2000, 1, 1) + dt.timedelta(days=.5 + span / 2)
    run = 66                                                     # frames from first light to last light
    for f in range(n):
        img, d = S.canvas()
        q = -.08 + 1.16 * min(1, f / run)
        now = rise + (sset - rise) * q
        s = {"light": A.daylight(now, rise, sset), "kind": "CLEAR", "cloud": 20, "temp": 5, "snowy": False,
             "wind": 6, "day": max(0, min(1, q)), "up": 0 <= q <= 1}
        A.scene(d, 64, 32, f, s, place)
        t = _hms(tlen * max(0, min(1, q)))
        S.outlined(d, (65 - len(t) * 6) // 2, 13, t, S.WHITE, (8, 14, 34), P.text)
        if f > run + 2:
            t = _delta_text(delta)
            w = P.prose_w(t) + 7
            x = (64 - w) // 2
            d.rectangle([x - 2, 22, x + w + 1, 31], fill=(4, 8, 20))
            S.arrow(d, x, 25 + (f // 6 % 2) * (-1 if delta >= 0 else 1), delta >= 0, col)
            P.prose(d, x + 7, 24, t, col)
        out.append(img)
    return out


def scene_year(year, day_no, n=76):
    lo, hi, out = min(year), max(year), []
    ypos = lambda i: 30 - (year[i] - lo) / (hi - lo) * 17
    idx = [min(len(year) - 1, round(x / 63 * (len(year) - 1))) for x in range(64)]
    hm = lambda v: f"{int(v) // 3600}h{int(v) % 3600 // 60:02d}m"
    for f in range(n):
        img, d = S.canvas()
        here = day_no * S.ease(f / 44)
        for x in range(64):
            y = ypos(idx[x])
            c = A.mix(BLUE, AMBER, (year[idx[x]] - lo) / (hi - lo))
            past = idx[x] <= here
            for yy in range(round(y), 32):
                d.point([(x, yy)], fill=A.mix(c, (0, 0, 0), (0 if yy == round(y) else .55 + (yy - y) / 40) if past else .68 if yy == round(y) else .9))
        x, y = here / (len(year) - 1) * 63, ypos(round(here))
        x = max(2, min(61, x))
        d.ellipse([x - 2, y - 3, x + 2, y + 1], fill=(255, 220, 80))
        if f % 12 < 6:
            d.point([(round(x), round(y - 5)), (round(x - 4), round(y - 1)), (round(x + 4), round(y - 1))], fill=(255, 170, 40))
        if f < n // 2:
            P.prose(d, 1, 0, "Short", BLUE)
            S.prose_r(d, 0, hm(lo), S.WHITE, 62)
        else:
            P.prose(d, 1, 0, "Long", AMBER)
            S.prose_r(d, 0, hm(hi), S.WHITE, 62)
        out.append(img)
    return out


def build(label, lat, lon, today=None, log=print):
    today = today or _local_today()
    tlen = day_length_seconds(lat, lon, today)
    delta = tlen - day_length_seconds(lat, lon, today - dt.timedelta(days=1))
    year = _year(lat, lon, today.year)
    log(f"{label}: today {_hms(tlen)}  {_delta_text(delta)}  short {_hms(min(year))}  long {_hms(max(year))}")
    return S.join(scene_today(label, tlen, delta), scene_year(year, (today - dt.date(today.year, 1, 1)).days))


def run_once(log=print):
    return tidbyt.push_each(lambda label, lat, lon: build(label, lat, lon, log=log), INSTALLATION_ID, frame_ms=S.FRAME_MS, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
