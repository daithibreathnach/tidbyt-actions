#!/usr/bin/env python3
"""
Daylight gain/loss Tidbyt display -- NAS-free (GitHub Actions) edition.

Rebuilds the old NAS `daylight` API push app. Shows, per house:
  header  : change in day length vs yesterday, e.g. "-0m 05s" (red, down arrow =
            losing) or "+1m 23s" (green, up arrow = gaining)
  TODAY   : today's daylight duration (H:MM:SS)
  SHORT   : the year's shortest day length (winter solstice)
  LONG    : the year's longest day length (summer solstice)

Day LENGTH depends on latitude + date, so this needs no sunrise/sunset API: it's
the standard sunrise equation with the -0.833 deg horizon (refraction + sun
radius) and NOAA's sun position, taken at each house's own midday (the only use
of longitude). Checked against a year of Open-Meteo: daily change within 4 s. Location-aware via tidbyt.push_each, so each house shows its own figures.

Run locally with SAVE_PREVIEW=1 to drop a preview.png.
"""

import os
import sys
import math
import datetime as dt
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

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

GAIN  = (0, 200, 120)
LOSE  = (240, 70, 70)
WHITE = (236, 240, 245)
BLUE  = (95, 155, 255)
AMBER = (242, 178, 60)
DIM   = (120, 130, 145)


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


def _year_extremes(lat_deg, lon_deg, year):
    """(shortest, longest) day length in seconds across the whole year."""
    d = dt.date(year, 1, 1)
    lo = hi = day_length_seconds(lat_deg, lon_deg, d)
    while True:
        d += dt.timedelta(days=1)
        if d.year != year:
            break
        s = day_length_seconds(lat_deg, lon_deg, d)
        lo, hi = min(lo, s), max(hi, s)
    return lo, hi


def _hms(secs):
    secs = int(round(secs))
    return f"{secs // 3600}:{secs % 3600 // 60:02d}:{secs % 60:02d}"


def _delta_text(secs):
    secs = int(round(secs))
    sign = "+" if secs >= 0 else "-"
    a = abs(secs)
    return f"{sign}{a // 60}m {a % 60:02d}s"


def _row(d, y, label, value, color):
    d.text((1, y), label, font=tidbyt.font(7), fill=color)
    f = tidbyt.font(7)
    w = d.textlength(value, font=f)
    d.text((tidbyt.W - 1 - w, y), value, font=f, fill=WHITE)


def build(label, lat, lon, today=None):
    today = today or _local_today()
    yday = today - dt.timedelta(days=1)
    tlen = day_length_seconds(lat, lon, today)
    delta = tlen - day_length_seconds(lat, lon, yday)
    short, long = _year_extremes(lat, lon, today.year)

    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)

    # Header: direction arrow + change vs yesterday.
    up = delta >= 0
    col = GAIN if up else LOSE
    if up:
        d.polygon([(2, 6), (8, 6), (5, 1)], fill=col)      # up triangle
    else:
        d.polygon([(2, 1), (8, 1), (5, 6)], fill=col)      # down triangle
    txt = _delta_text(delta)
    f = tidbyt.font(7)
    w = d.textlength(txt, font=f)
    d.text((tidbyt.W - 1 - w, 0), txt, font=f, fill=col)

    _row(d, 8,  "TODAY", _hms(tlen),  WHITE)
    _row(d, 16, "SHORT", _hms(short), BLUE)
    _row(d, 24, "LONG",  _hms(long),  AMBER)
    return img


def run_once(log=print):
    def _build(label, lat, lon):
        img = build(label, lat, lon)
        return img
    # Log each house's figures for the Actions console.
    for _dev, _env, label, lat, lon in tidbyt.DEVICES:
        today = _local_today()
        tlen = day_length_seconds(lat, lon, today)
        delta = tlen - day_length_seconds(lat, lon, today - dt.timedelta(days=1))
        short, long = _year_extremes(lat, lon, today.year)
        log(f"{label}: today {_hms(tlen)}  {_delta_text(delta)}  "
            f"short {_hms(short)}  long {_hms(long)}")
    if os.environ.get("SAVE_PREVIEW"):
        d0 = tidbyt.DEVICES[0]
        build(d0[2], d0[3], d0[4]).save("preview.png")
    return tidbyt.push_each(_build, INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
