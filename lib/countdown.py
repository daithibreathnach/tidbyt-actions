#!/usr/bin/env python3
"""
Shared countdown renderer for the date-countdown apps (nikibday, anniversary).
The date is read from an env var (a GitHub Secret) as MM-DD, so personal dates
never live in this public repo. Shows days until the next occurrence.
"""
import datetime
import os

from PIL import Image, ImageDraw

from . import tidbyt

GREEN = (0, 170, 120)
WHITE = (236, 240, 245)
DIM = (120, 130, 145)

# Houses are US Pacific; the runner is UTC, so date.today() there rolls to
# "tomorrow" during the local evening and the countdown would drop a day early.
try:
    from zoneinfo import ZoneInfo
    _PACIFIC = ZoneInfo("America/Los_Angeles")
except Exception:
    _PACIFIC = None


def _today():
    if _PACIFIC is not None:
        return datetime.datetime.now(_PACIFIC).date()
    return datetime.date.today()


def _days_until(mmdd):
    m, d = (int(x) for x in mmdd.replace("/", "-").split("-"))
    today = _today()
    target = datetime.date(today.year, m, d)
    if target < today:
        target = datetime.date(today.year + 1, m, d)
    return (target - today).days, target


def render(title, mmdd, accent=GREEN):
    days, target = _days_until(mmdd)
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((1, 0), title, font=tidbyt.font(7), fill=accent)

    big = "TODAY" if days == 0 else str(days)
    has_sub = days != 0
    # Vertical band for the big number: below the title, above the sub line when
    # there is one. Keeps the number from overlapping the date text at the bottom.
    band_top = 9
    band_bottom = 23 if has_sub else 31
    band_h = band_bottom - band_top + 1

    # Largest font that fits BOTH the width and the band height.
    f = tidbyt.font(12)
    for size in (22, 20, 18, 16, 14, 12, 11, 10):
        cand = tidbyt.font(size)
        bb = d.textbbox((0, 0), big, font=cand)
        if (bb[2] - bb[0]) <= tidbyt.W - 2 and (bb[3] - bb[1]) <= band_h:
            f = cand
            break

    bb = d.textbbox((0, 0), big, font=f)
    x = (tidbyt.W - (bb[2] - bb[0])) // 2 - bb[0]
    y = band_top + (band_h - (bb[3] - bb[1])) // 2 - bb[1]
    d.text((x, y), big, font=f, fill=WHITE)

    if has_sub:
        sub = f"days  {target.day} {target.strftime('%b')}"
        sf = tidbyt.font(6)
        d.text(((tidbyt.W - d.textlength(sub, font=sf)) // 2, 26), sub, font=sf, fill=DIM)
    return img, days, target


def run(installation_id, title, date_env=None, log=print, mmdd=None, accent=GREEN):
    # mmdd given directly (public date like Christmas) OR read from a secret env.
    if mmdd is None:
        mmdd = os.environ.get(date_env)
        if not mmdd:
            log(f"  {date_env} secret not set yet - skipping (set it to go live)")
            return 0  # expected until Dave sets the date secret; not an error
    img, days, target = render(title, mmdd, accent=accent)
    log(f"{installation_id}: {days}d until {target.isoformat()}")
    if os.environ.get("SAVE_PREVIEW"):
        img.save("preview.png")
    return tidbyt.push(img, installation_id, log=log)
