#!/usr/bin/env python3
"""
This year's riding against last year's, on one screen -- slot `rideyear`.

Four rows: rides, distance (km), climbing (m), moving time (hours:minutes). The big number is
this year so far; the small grey one is last year up to the same date. The big number is
  red     behind last year
  yellow  level: within 1 ride, 5 km, 10 m or 10 minutes either way
  green   ahead
The years roll over by themselves on 1 January.

Rides come from the strava card's fetch (same Secrets). The run log is public: never print
any of these numbers.
"""
import datetime as dt
import math
import os
import sys
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import pixelfont as P, stage as S, tidbyt  # noqa: E402
from strava import strava_tidbyt as strava  # noqa: E402

INSTALLATION_ID = "rideyear"
FRAMES = 188                                      # 9.4 s, like every other card
YELLOW, LAST = (255, 214, 0), (124, 142, 186)
LEVEL = (1, 5, 10, 10)                            # rides, km, metres, minutes


def totals(rides, year, today):
    """(rides, km, metres, minutes) from 1 January to today's date in `year`."""
    r = [r for r in rides if r["day"].year == year and (r["day"].month, r["day"].day) <= (today.month, today.day)]
    return len(r), sum(x["km"] for x in r), sum(x["up"] for x in r), sum(x["min"] for x in r)


def colour(now, last, level):
    return YELLOW if abs(now - last) <= level else S.GREEN if now > last else S.RED


def hm(minutes):
    return f"{int(minutes) // 60}:{int(minutes) % 60:02d}"


# --- the four icons, each 7 x 7 with its top left at (0, y) --------------------------
def bike(d, y, f):
    for x in (1, 5):
        d.point([(x, y + 4), (x - 1, y + 5), (x + 1, y + 5), (x, y + 6)], fill=S.WHITE)
    d.point([(2, y + 3), (3, y + 3), (4, y + 3), (4, y + 2), (5, y + 1), (1, y + 2), (2, y + 2)], fill=strava.ORANGE)
    d.point([(3, y + (4 if f // 4 % 2 else 5))], fill=strava.HOT)


def road(d, y, f):
    for j in range(7):
        half = 1 + j // 2 if j < 6 else 3
        d.line([3 - half, y + j, 3 + half, y + j], fill=(70, 78, 98))
    d.point([(3, y + j) for j in range(7) if (j - f // 4) % 3], fill=S.WHITE)


PEAK = ("..W....", ".WWW...", ".WOO.W.", "OOOOWWW", "OOOOOOO", "OOOOOOO", "OOOOOOO")


def peak(d, y, f):
    for j, row in enumerate(PEAK):
        for x, c in enumerate(row):
            if c != ".":
                d.point([(x, y + j)], fill=S.WHITE if c == "W" else strava.ORANGE)


def clock(d, y, f):
    d.ellipse([0, y, 6, y + 6], outline=S.WHITE)
    a = f / FRAMES * 2 * math.tau
    d.line([3, y + 3, round(3 + 2 * math.sin(a)), round(y + 3 - 2 * math.cos(a))], fill=strava.ORANGE)


def build(rides, today):
    now, last = totals(rides, today.year, today), totals(rides, today.year - 1, today)
    show = (lambda v: f"{round(v)}",) * 3 + (hm,)
    out = []
    for f in range(FRAMES):
        img, d = S.canvas()
        k = S.ease((f - 2) / 26)                                  # count up once, then hold still
        for i, icon in enumerate((bike, road, peak, clock)):
            y = i * 8
            icon(d, y, f)
            big, small = show[i](now[i] * k), show[i](last[i])
            col = colour(now[i], last[i], LEVEL[i])
            if P.prose_w(show[i](now[i])) <= 31:
                S.prose_r(d, y, big, col, 40)
            else:                                                 # six figures: small digits, so both fit
                P.small(d, 40 - P.small_w(big), y + 2, big, col)
            P.small(d, 64 - P.small_w(small), y + 2, small, LAST)
        out.append(img)
    return out


def run_once(log=print):
    if not os.environ.get("STRAVA_REFRESH_TOKEN"):
        log("  Strava key not set - skipping push")
        return 1
    today = dt.datetime.now(ZoneInfo("America/Los_Angeles")).date()
    try:
        rides = strava.fetch_once(today)
    except Exception as e:                                        # the type only: the log is public
        log(f"  Strava unavailable ({type(e).__name__} {getattr(e, 'code', '')}) - skipping push")
        return 1
    return tidbyt.show(build(rides, today), INSTALLATION_ID, frame_ms=S.FRAME_MS, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
