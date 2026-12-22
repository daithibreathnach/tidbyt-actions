#!/usr/bin/env python3
"""
Shared ESPN fetch helpers + renderer for the sports apps (seahawks, manutd,
rugby). Layout matches the original NAS 'rugby' slot:

    TITLE            (green)
    W 25-17 PHI      (last result: W/L/D coloured, our-their score, opp)
    NEXT LAR (H)     ("NEXT" amber, opponent, home/away)
    SAT 26 DEC  5d   (date + days away)
"""
import datetime
import json
import urllib.request
from lib import web

from PIL import Image, ImageDraw

from . import tidbyt

GREEN = (80, 200, 110)
RED = (240, 60, 60)
AMBER = (240, 160, 40)
WHITE = (236, 240, 245)
DIM = (120, 130, 145)
RESCOL = {"W": GREEN, "L": RED, "D": AMBER}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with web.urlopen(req, timeout=25) as r:
        return json.load(r)


def parse_dt(s):
    s = s.replace("Z", "+00:00")
    try:
        return datetime.datetime.fromisoformat(s)
    except ValueError:
        return datetime.datetime.fromisoformat(s[:19])


def render(title, last, nxt):
    """last = (res, ours, theirs, opp) or None; nxt = (opp, 'H'/'A', dt) or None."""
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    tf = tidbyt.fit_font(d, title, tidbyt.W - 2, [8, 7, 6])
    d.text((1, 0), title, font=tf, fill=GREEN)

    f7 = tidbyt.font(7)
    if last:
        res, ours, theirs, opp = last
        d.text((1, 8), res, font=f7, fill=RESCOL.get(res, WHITE))
        rest = f" {ours}-{theirs} {opp}"
        d.text((1 + d.textlength(res, font=f7), 8), rest, font=f7, fill=WHITE)

    if nxt:
        opp, ha, dt = nxt
        d.text((1, 16), "NEXT", font=f7, fill=AMBER)
        d.text((1 + d.textlength("NEXT", font=f7), 16), f" {opp} ({ha})", font=f7, fill=WHITE)
        days = (dt.date() - datetime.date.today()).days
        ds = f"{dt.strftime('%a').upper()} {dt.day} {dt.strftime('%b').upper()} {days}d"
        df = tidbyt.fit_font(d, ds, tidbyt.W - 2, [7, 6])
        d.text((1, 24), ds, font=df, fill=DIM)
    return img


def _score_val(c):
    s = c.get("score")
    if isinstance(s, dict):
        return int(float(s.get("value")))
    return int(float(s))


def result_for(me, opp, win_in_score):
    ours, theirs = _score_val(me), _score_val(opp)
    if win_in_score:
        won = bool((me.get("score") or {}).get("winner"))
        lost = bool((opp.get("score") or {}).get("winner"))
    else:
        won, lost = bool(me.get("winner")), bool(opp.get("winner"))
    res = "W" if won else ("L" if lost else "D")
    return res, ours, theirs
