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


def _days_until(mmdd):
    m, d = (int(x) for x in mmdd.replace("/", "-").split("-"))
    today = datetime.date.today()
    target = datetime.date(today.year, m, d)
    if target < today:
        target = datetime.date(today.year + 1, m, d)
    return (target - today).days, target


def render(title, mmdd):
    days, target = _days_until(mmdd)
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((1, 0), title, font=tidbyt.font(7), fill=GREEN)
    big = "TODAY" if days == 0 else str(days)
    f = tidbyt.fit_font(d, big, tidbyt.W - 2, [20, 18, 16, 14, 12])
    d.text(((tidbyt.W - d.textlength(big, font=f)) // 2, 8), big, font=f, fill=WHITE)
    if days != 0:
        sub = f"days  {target.day} {target.strftime('%b')}"
        sf = tidbyt.font(6)
        d.text(((tidbyt.W - d.textlength(sub, font=sf)) // 2, 25), sub, font=sf, fill=DIM)
    return img, days, target


def run(installation_id, title, date_env, log=print):
    mmdd = os.environ.get(date_env)
    if not mmdd:
        log(f"  {date_env} secret not set yet - skipping (set it to go live)")
        return 0  # expected until Dave sets the date secret; not an error
    img, days, target = render(title, mmdd)
    log(f"{installation_id}: {days}d until {target.isoformat()}")
    if os.environ.get("SAVE_PREVIEW"):
        img.save("preview.png")
    return tidbyt.push(img, installation_id, log=log)
