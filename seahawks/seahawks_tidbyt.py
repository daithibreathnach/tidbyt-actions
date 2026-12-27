#!/usr/bin/env python3
"""
Seattle Seahawks Tidbyt display -- slot `seahawks`. ESPN public API, no key.

Scene 1: a hawk over the stadium lights, with the season record.
Scene 2: the last result: the kick sails through the posts for a win, or comes back off one.
Scene 3: the next game: opponent, home or away, kick-off in Pacific time, days to go.
"""
import datetime as dt
import math
import os
import sys
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import pixelfont as P, sports, stage as S, tidbyt, weatherart as A  # noqa: E402

INSTALLATION_ID = "seahawks"
ME = "SEA"
SCHEDULE = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/teams/sea/schedule"
PACIFIC = ZoneInfo("America/Los_Angeles")
NAVY, ACTION, WOLF = (4, 22, 50), (122, 220, 40), (168, 176, 182)
NAMES = {"ARI": "Cardinals", "ATL": "Falcons", "BAL": "Ravens", "BUF": "Bills", "CAR": "Panthers", "CHI": "Bears", "CIN": "Bengals",
         "CLE": "Browns", "DAL": "Cowboys", "DEN": "Broncos", "DET": "Lions", "GB": "Packers", "HOU": "Texans", "IND": "Colts",
         "JAX": "Jaguars", "KC": "Chiefs", "LAC": "Chargers", "LAR": "Rams", "LV": "Raiders", "MIA": "Dolphins", "MIN": "Vikings",
         "NE": "Patriots", "NO": "Saints", "NYG": "Giants", "NYJ": "Jets", "PHI": "Eagles", "PIT": "Steelers", "SF": "49ers",
         "TB": "Bucs", "TEN": "Titans", "WSH": "Commanders"}


def fetch():
    """(last, next, record): last = (W/L/D, ours, theirs, opp); next = (opp, H/A, time, time is known)."""
    data = sports.get(SCHEDULE)
    last = nxt = None
    for e in sorted(data.get("events", []), key=lambda e: e.get("date", "")):
        comp = (e.get("competitions") or [{}])[0]
        cs = comp.get("competitors", [])
        try:
            me = next(c for c in cs if c["team"]["abbreviation"] == ME)
            opp = next(c for c in cs if c["team"]["abbreviation"] != ME)
        except StopIteration:
            continue
        if ((comp.get("status") or {}).get("type") or {}).get("completed"):
            last = (*sports.result_for(me, opp, win_in_score=False), opp["team"]["abbreviation"])
        elif nxt is None:
            nxt = (opp["team"]["abbreviation"], "H" if me.get("homeAway") == "home" else "A",
                   sports.parse_dt(e["date"]), comp.get("timeValid") is not False)
    return last, nxt, (data.get("team") or {}).get("recordSummary")


def _hawk(d, x, y, f):
    """Wings beat over 12 frames; about 26 px across."""
    flap = math.sin(f * .52)
    for side in (-1, 1):
        for i in range(1, 13):
            top = y + 3 - flap * i * .55 + (i > 7) * (i - 7) * .5 * (1 if flap > 0 else -.6)
            depth = 4 - i // 4
            for j in range(depth):
                d.point([(round(x + side * i), round(top + j))], fill=ACTION if j == depth - 1 and i % 2 else (70, 96, 150) if j == 0 else (30, 54, 104))
    d.rectangle([x - 1, y, x + 1, y + 7], fill=(44, 72, 128))
    d.rectangle([x - 1, y - 1, x + 1, y + 1], fill=WOLF)
    d.point([(x - 1, y), (x + 1, y)], fill=ACTION)
    d.point([(x, y + 2)], fill=(255, 190, 40))
    d.line([x - 2, y + 8, x + 2, y + 8], fill=WOLF)


def scene_hawk(record, n=54):
    out = []
    for f in range(n):
        img, d = S.canvas(NAVY)
        for y in range(32):
            d.line([0, y, 63, y], fill=A.mix((2, 8, 22), (8, 44, 86), y / 31))
        for x in (6, 57):                                        # floodlights
            for i in range(3):
                d.line([x - 3, i * 2, x + 3, i * 2], fill=(255, 255, 230) if (f // 3 + i) % 9 else (180, 190, 170))
        k = f / 26
        _hawk(d, round(32 + 26 * math.sin(k * 1.9 + 2.2) * (1 - S.ease(k))), round(8 + 3 * math.sin(f * .16)), f)
        d.rectangle([0, 21, 63, 31], fill=(2, 8, 22))
        d.line([0, 20, 63, 20], fill=ACTION)
        s = "SEAHAWKS" if f < n * .6 or not record else record
        shown = s[:max(1, f // 2)] if s == "SEAHAWKS" else s
        P.text(d, (65 - len(s) * 6) // 2, 23, shown, S.WHITE if s == "SEAHAWKS" else ACTION)
        out.append(img)
    return out


def _ball(d, x, y, a):
    for i in range(-3, 4):
        q = 1.6 if abs(i) < 2 else .8 if abs(i) < 3 else 0
        for j in range(-2, 3):
            if abs(j) <= q:
                d.point([(round(x + i * math.cos(a) - j * math.sin(a)), round(y + i * math.sin(a) + j * math.cos(a)))], fill=(176, 96, 44))
    d.point([(round(x), round(y))], fill=(255, 255, 255))


def scene_last(last, n=62):
    res, ours, theirs, opp = last
    col, out = {"W": ACTION, "L": S.RED}.get(res, S.AMBER), []
    for f in range(n):
        img, d = S.canvas((3, 12, 26))
        d.rectangle([0, 28, 63, 31], fill=(24, 96, 44))
        for x in (45, 60):                                       # the posts
            d.line([x, 4, x, 17], fill=(255, 224, 70))
        d.line([45, 17, 60, 17], fill=(255, 224, 70))
        d.line([52, 17, 52, 28], fill=(255, 224, 70))
        k = min(1, f / 26)
        good = res == "W"
        tx = 52.5 if good else 60
        if f < 26:
            _ball(d, 10 + (tx - 10) * k, 26 - 18 * math.sin(k * 1.75), f * .6)
        elif good:
            q = (f - 26) / 10
            if q < 1:
                _ball(d, 52.5, 8.4 - q * 3, f * .6)
            if f % 10 < 6:
                for i in range(8):
                    a, r = i * .785, 3 + (f - 26) % 16 * .6
                    d.point([(round(52 + math.cos(a) * r), round(9 + math.sin(a) * r))], fill=ACTION)
        else:
            q = (f - 26) / 16
            if q < 1:
                _ball(d, 60 - q * 16, 8.4 + q * q * 19, -f * .5)
        S.outlined(d, 1, 1, "Last", S.DIM, (3, 12, 26))
        if f > 24:
            S.outlined(d, 1, 10, f"{res} {ours}-{theirs}", col, (3, 12, 26), P.text)
            S.outlined(d, 1, 19, NAMES.get(opp, opp) if P.prose_w(NAMES.get(opp, opp)) < 48 else opp, S.WHITE, (3, 12, 26))
        out.append(img)
    return out


def scene_next(nxt, now=None, n=60):
    opp, ha, when, sure = nxt
    now = now or dt.datetime.now(PACIFIC)
    when = when.astimezone(PACIFIC) if when.tzinfo else when
    days = (when.date() - now.astimezone(PACIFIC).date()).days
    day = f"{when:%a}" if days < 7 else f"{when.day} {when:%b}"
    clock = f" {when.hour % 12 or 12}{f':{when:%M}' if when.minute else ''}{'am' if when.hour < 12 else 'pm'}" if sure else ""
    left = "Today!" if days <= 0 else "Tomorrow" if days == 1 else f"{days} days"
    out = []
    for f in range(n):
        img, d = S.canvas((10, 58, 28))
        for x in range(-1, 9):                                   # the field sliding past
            q = x * 12 - f // 3 % 12
            d.rectangle([q, 0, q + 5, 31], fill=(14, 72, 34)) if (x + f // 36) % 2 else None
            d.line([q, 0, q, 31], fill=(60, 120, 76))
        for x in range(0, 64, 4):
            d.point([((x - f // 3) % 64, 15)], fill=(120, 170, 130))
        d.rectangle([0, 0, 63, 8], fill=(2, 14, 34))
        S.prose_c(d, 1, ("vs " if ha == "H" else "at ") + NAMES.get(opp, opp), ACTION)
        t = day + clock
        S.outlined(d, (65 - P.prose_w(t)) // 2, 12, t, S.WHITE, (4, 34, 16))
        if f > 8:
            S.outlined(d, (65 - P.prose_w(left)) // 2, 22, left, (255, 224, 70), (4, 34, 16))
        out.append(img)
    return out


def frames(last, nxt, record=None, now=None):
    return S.join(scene_hawk(record), scene_last(last) if last else [], scene_next(nxt, now) if nxt else [])


def run_once(log=print):
    try:
        last, nxt, record = fetch()
    except Exception as e:
        log(f"  ESPN unreachable ({e}) - skipping push")
        return 1
    log(f"seahawks {record}: last={last} next={nxt and (nxt[0], nxt[1], nxt[2].isoformat())}")
    return tidbyt.show(frames(last, nxt, record), INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
