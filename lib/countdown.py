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


def _fit(d, text, max_w, max_h, sizes):
    for s in sizes:
        f = tidbyt.font(s)
        bb = d.textbbox((0, 0), text, font=f)
        if (bb[2] - bb[0]) <= max_w and (bb[3] - bb[1]) <= max_h:
            return f
    return tidbyt.font(sizes[-1])


def _centered(d, text, f, y, h, fill):
    bb = d.textbbox((0, 0), text, font=f)
    x = (tidbyt.W - (bb[2] - bb[0])) // 2 - bb[0]
    d.text((x, y + (h - (bb[3] - bb[1])) // 2 - bb[1]), text, font=f, fill=fill)


def render(title, mmdd, accent=GREEN):
    days, target = _days_until(mmdd)
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((1, 0), title, font=tidbyt.font(7), fill=accent)

    if days == 0:
        _centered(d, "TODAY!", _fit(d, "TODAY!", tidbyt.W - 2, 22,
                                    [20, 18, 16, 14, 13, 12]), 9, 22, WHITE)
        return img, days, target

    # Big bold number on the left; "DAYS" + date stacked bright on the right.
    big = str(days)
    nf = _fit(d, big, 30, 24, [26, 24, 22, 20, 18, 16, 14, 13])
    nbb = d.textbbox((0, 0), big, font=nf)
    nx, nband_top, nband_h = 2, 8, 24
    ny = nband_top + (nband_h - (nbb[3] - nbb[1])) // 2 - nbb[1]
    d.text((nx, ny), big, font=nf, fill=WHITE)

    rx = nx + (nbb[2] - nbb[0]) + 5
    rw = tidbyt.W - rx - 1
    lab = "DAY" if days == 1 else "DAYS"
    lf = _fit(d, lab, rw, 13, [13, 12, 11, 10, 9, 8])
    d.text((rx, 9), lab, font=lf, fill=WHITE)
    datestr = f"{target.day} {target.strftime('%b').upper()}"
    df = _fit(d, datestr, rw, 10, [10, 9, 8, 7, 6])
    d.text((rx, 22), datestr, font=df, fill=accent)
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
