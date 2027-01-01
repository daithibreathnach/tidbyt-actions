#!/usr/bin/env python3
"""
Dave's steps today -- slot `steps`, via the Home Assistant bridge.

A mountain with a flag on top: the summit is the day's goal. The climber sets off from the
left and stops as far up as today's steps have taken them, while the count runs up. Then the
count turns into how many are left. At the summit they jump and confetti falls. If the watch
has sent nothing since midnight there is a tent at the bottom; if it has gone quiet, the card
says when it last reported.

The run log is public: never print a step count, or anything that gives one away.
"""
import datetime as dt
import json
import os
import random
import sys
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import pixelfont as P, stage as S, tidbyt  # noqa: E402
from lib.weatherart import mix  # noqa: E402

INSTALLATION_ID = "steps"
WATCH = "sensor.galaxy_watch_ultra2_5f9z_daily_steps"
FRAMES = 188                                      # 9.4 s, like every other card
WALK, SWAP = 84, 116                              # frames: climbing until, then the second line of text
GOAL = 10000
QUIET = dt.timedelta(hours=2)                     # a watch silent for longer than this gets its time shown
TZ = ZoneInfo("America/Los_Angeles")
TEAL, GOLD, SKIN, LEGS = (60, 220, 210), (255, 208, 70), (240, 184, 142), (176, 186, 210)
SNOW, ROCK, DEEP = (226, 234, 250), (74, 76, 104), (22, 22, 38)
TOP, END = 15, 52                                 # height of the summit; where the climber stops

STRIDE = ("..ss..", "..ss..", ".cccc.", "c.cc.c", "..cc..", ".l..l.", "l....l")
PASS = ("..ss..", "..ss..", "..cc..", ".cccc.", "..cc..", "..ll..", "..ll..")
STAND = ("..ss..", "..ss..", ".cccc.", ".cccc.", "..cc..", ".l..l.", ".l..l.")
CHEER = ("c.ss.c", "c.ss.c", ".cccc.", "..cc..", "..cc..", ".l..l.", ".l..l.")
TENT = ("....o....", "...ooo...", "..ookoo..", ".ookkkoo.", "ookkkkkoo")
INK = {"s": SKIN, "c": TEAL, "l": LEGS, "o": (240, 140, 50), "k": (70, 36, 20)}


def ground(x):
    """Height of the mountain's surface: a bumpy climb, level at the top."""
    k = min(1, max(0, x - 2) / 48)
    return round(30 - (30 - TOP) * k + (0 if k >= 1 else .9 * ((x * 7 % 5) / 4 - .5)))


SURFACE = [ground(x) for x in range(64)]


def sprite(d, x, y, rows):
    for j, row in enumerate(rows):
        for i, c in enumerate(row):
            if c in INK:
                d.point([(x + i, y + j)], fill=INK[c])


def mountain(d, reached):
    """`reached`: the trail is lit up to this column."""
    for x, top in enumerate(SURFACE):
        snow = max(0, 3 - (top - TOP)) if x > 30 else 0
        for y in range(top, 32):
            c = mix(ROCK, DEEP, (y - top) / 12)
            if y - top < snow + (x * x * 7 % 5 < 2) * (snow > 0):
                c = SNOW if y > top else mix(SNOW, ROCK, .2)
            d.point([(x, y)], fill=c)
        if x <= reached:
            d.point([(x, top)], fill=TEAL)


def build(steps, seen, now):
    """`steps` is None when the watch has sent nothing today; `seen` is when it last did."""
    share = min(1, steps / GOAL) if steps is not None else 0
    won, rnd = share >= 1, random.Random(7)
    stars = [(rnd.randrange(64), rnd.randrange(15), rnd.randrange(40)) for _ in range(9)]
    bits = [(rnd.randrange(64), rnd.randrange(60), rnd.uniform(.25, .5), rnd.choice((GOLD, TEAL, S.WHITE, (255, 110, 170))))
            for _ in range(46)]
    out = []
    for f in range(FRAMES):
        img, d = S.canvas()
        k = S.ease((f - 4) / (WALK - 4))
        x, there = round(END * share * k), f >= WALK
        for sx, sy, t in stars:
            d.point([(sx, sy)], fill=(70, 78, 110) if (f + t) % 40 > 6 else (30, 34, 52))
        mountain(d, x + 2 if steps else -1)
        for q in (1, 2, 3):                                       # a post at each quarter, lit once passed
            px = round(3 + END * q / 4)
            d.line([px, SURFACE[px] - 2, px, SURFACE[px] - 1], fill=GOLD if steps and x + 3 >= px else (86, 90, 116))
        d.line([60, TOP - 8, 60, TOP - 1], fill=(200, 206, 220))  # the flag
        for i in range(3):
            up = (f // 5 + i) % 4 == 0
            d.line([61 + i, TOP - 8 + up, 61 + i, TOP - 6 + up], fill=GOLD if won and there else (220, 70, 70))
        if won and there:                                         # confetti
            for cx, start, speed, c in bits:
                cy = int((f - WALK - start) * speed)
                if 0 <= cy < SURFACE[cx]:
                    d.point([(cx, cy)], fill=mix(c, (0, 0, 0), .25))

        feet = min(SURFACE[x + 1:x + 5])
        if steps is None:
            sprite(d, 2, 25, TENT)
        elif won and there:
            sprite(d, x, feet - 7 - (1 if f // 5 % 2 else 0), CHEER)
        else:
            sprite(d, x, feet - 7, (STRIDE if f // 4 % 2 else PASS) if not there and share else STAND)
        if steps is not None:
            extra = won and f >= SWAP and now - seen <= QUIET
            s = f"+{steps - GOAL}" if extra else f"{int(100 * steps / GOAL * k)}%"
            P.small(d, 63 - P.small_w(s), 26, s, TEAL if extra else mix(S.WHITE, DEEP, .2))

        fade = max(0, 1 - abs(f - SWAP) / 5)                      # out and in at the swap
        big = lambda s, c: S.tall(d, 1, 0, s, mix(c, (0, 0, 0), fade), edge=(0, 0, 0))
        if steps is None:
            S.tall(d, 1, 0, "Zzz"[:1 + f // 14 % 4], S.DIM)
        elif f < SWAP:
            big(f"{round(steps * k):,}", GOLD if won and there else S.WHITE)
        elif now - seen > QUIET:
            P.prose(d, 1, 0, "as of", mix(S.AMBER, (0, 0, 0), fade))
            P.prose(d, 1, 8, f"{seen:%H:%M}", mix(S.AMBER, (0, 0, 0), fade))
        elif won:
            big("Goal!", GOLD)
        else:
            big(f"{GOAL - steps:,}", TEAL)
            P.prose(d, 4 + P.prose_w(f"{GOAL - steps:,}"), 0, "left", mix(TEAL, (0, 0, 0), fade))
        out.append(img)
    return out


def number(state):
    try:
        return int(float(state))
    except (TypeError, ValueError):
        return None


def todays(history, now):
    """Today's steps, or None if the watch has sent nothing since midnight. Home Assistant brings
    yesterday's total back after a restart, so a value only counts once it has moved today."""
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    before, after = [], []
    for x in history:
        n = number(x["state"])
        if n is not None:
            (before if dt.datetime.fromisoformat(x["last_changed"]) < midnight else after).append(n)
    if not after or (before and all(n == before[-1] for n in after)):
        return None
    return after[-1]


def fetch(now):
    """(steps or None, when the watch last reported)."""
    url = (os.environ["HA_URL"].rstrip("/") + "/api/history/period/"
           + urllib.parse.quote((now - dt.timedelta(hours=36)).isoformat()) + "?minimal_response&no_attributes&"
           + urllib.parse.urlencode({"filter_entity_id": WATCH, "end_time": now.isoformat()}))
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + os.environ["HA_TOKEN"]})
    with urllib.request.urlopen(req, timeout=20) as r:
        rows = json.load(r)
    s = tidbyt.ha_state(WATCH)
    seen = dt.datetime.fromisoformat(s.get("last_reported") or s["last_updated"]).astimezone(TZ)
    return todays(rows[0] if rows else [], now), seen


def run_once(log=print):
    if not tidbyt.ha_configured():
        log("  Home Assistant not set - skipping push")
        return 1
    now = dt.datetime.now(TZ)
    try:
        steps, seen = fetch(now)
    except Exception as e:                                        # the type only: the log is public
        log(f"  Home Assistant unavailable ({type(e).__name__}) - skipping push")
        return 1
    return tidbyt.show(build(steps, seen, now), INSTALLATION_ID, frame_ms=S.FRAME_MS, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
