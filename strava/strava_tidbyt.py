#!/usr/bin/env python3
"""
Strava -- slot `strava`. Two of these three scenes at a time: the latest ride, then
2 and 3 by turns, changing every 15 minutes. All three at once went by too fast to read.

  1. The latest ride: its route traced by a bright dot, with distance, climb and any PRs.
     (Several rides on that day: the longest one.)
  2. The year so far: distance adding up day by day, raced against last year's ghost.
     On 1 January the race starts again from the bottom-left corner.
  3. The year's climbing as mountains: Errigal, then Rainier, then Everest.

Rides come from the Strava API with my own key (Secrets STRAVA_CLIENT_ID,
STRAVA_CLIENT_SECRET, STRAVA_REFRESH_TOKEN; see tools/strava_connect.py).
The run log is public: never print distances, dates, places or names from a ride.
"""
import datetime as dt
import json
import math
import os
import sys
import time
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import pixelfont as P, stage as S, tidbyt, web  # noqa: E402
from lib.weatherart import mix  # noqa: E402

INSTALLATION_ID = "strava"
API = "https://www.strava.com/api/v3"
RIDES = {"Ride", "VirtualRide", "GravelRide", "MountainBikeRide", "EBikeRide", "EMountainBikeRide"}
SCENE_F = 91                                      # two scenes + a 6-frame slide = 9.4 s
ORANGE, HOT, GHOST, GOLD = (252, 82, 0), (255, 196, 90), (104, 122, 168), (255, 208, 70)
PEAKS = [("Errigal", 751), ("Rainier", 4392), ("Everest", 8849)]     # metres


# --- data ----------------------------------------------------------------------------
def _call(url, token=None, form=None):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(form).encode() if form else None,
                                 headers={"Authorization": f"Bearer {token}"} if token else {})
    with web.urlopen(req, timeout=20) as r:
        return json.load(r)


def fetch(today):
    """Every ride since 1 January last year, oldest first."""
    key = _call(API + "/oauth/token", form={
        "client_id": os.environ["STRAVA_CLIENT_ID"], "client_secret": os.environ["STRAVA_CLIENT_SECRET"],
        "refresh_token": os.environ["STRAVA_REFRESH_TOKEN"], "grant_type": "refresh_token"})
    if key.get("refresh_token") != os.environ["STRAVA_REFRESH_TOKEN"]:
        print("::warning::Strava replaced the key: run tools/strava_connect.py again")
    token = key["access_token"]
    since = int(dt.datetime(today.year - 1, 1, 1, tzinfo=dt.timezone.utc).timestamp()) - 86400
    rides, page = [], 1
    while True:
        got = _call(f"{API}/athlete/activities?after={since}&per_page=200&page={page}", token)
        rides += [{"day": dt.date.fromisoformat(a["start_date_local"][:10]), "km": a["distance"] / 1000,
                   "up": a["total_elevation_gain"] or 0, "min": a["moving_time"] / 60, "prs": a.get("pr_count") or 0,
                   "line": (a.get("map") or {}).get("summary_polyline") or ""}
                  for a in got if a.get("sport_type") in RIDES]
        if len(got) < 200:
            return sorted(rides, key=lambda r: r["day"])
        page += 1


def fetch_once(today):
    """fetch(), asked of Strava once per GitHub run and shared by the strava and rideyear cards, to
    stay well inside Strava's daily limit. The file dies with the run: never cache or upload it."""
    home = os.environ.get("RUNNER_TEMP")
    path = os.path.join(home, "rides.json") if home else None
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return [{**r, "day": dt.date.fromisoformat(r["day"])} for r in json.load(f)]
    rides = fetch(today)
    if path:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(rides, f, default=str)
    return rides


def decode(line):
    """Strava's packed route -> [(lat, lon)]."""
    out, at, i = [], [0, 0], 0
    while i < len(line):
        for axis in (0, 1):
            n = shift = 0
            while True:
                b = ord(line[i]) - 63
                i += 1
                n |= (b & 31) << shift
                shift += 5
                if b < 32:
                    break
            at[axis] += ~(n >> 1) if n & 1 else n >> 1
        out.append((at[0] / 1e5, at[1] / 1e5))
    return out


# --- 1. the latest ride --------------------------------------------------------------
def _fit(pts, box):
    """Route points -> pixels, north up, centred in `box`."""
    x0, y0, x1, y1 = box
    c = math.cos(math.radians(pts[0][0]))
    q = [(lon * c, -lat) for lat, lon in pts]
    lo = [min(p[k] for p in q) for k in (0, 1)]
    hi = [max(p[k] for p in q) for k in (0, 1)]
    w, h = max(hi[0] - lo[0], 1e-6), max(hi[1] - lo[1], 1e-6)
    k = min((x1 - x0) / w, (y1 - y0) / h)
    ox, oy = (x0 + x1 - w * k) / 2, (y0 + y1 - h * k) / 2
    return [(ox + (x - lo[0]) * k, oy + (y - lo[1]) * k) for x, y in q], w / h


def _along(path, n=400):
    """The same path as n + 1 evenly spaced points."""
    ends = [0.0]
    for a, b in zip(path, path[1:]):
        ends.append(ends[-1] + math.dist(a, b))
    out, j = [], 0
    for i in range(n + 1):
        t = ends[-1] * i / n
        while j < len(ends) - 2 and ends[j + 1] < t:
            j += 1
        k = (t - ends[j]) / ((ends[j + 1] - ends[j]) or 1)
        out.append(tuple(round(a + (b - a) * k) for a, b in zip(path[j], path[j + 1])))
    return out


def when(day, today):
    n = (today - day).days
    return "today" if n <= 0 else day.strftime("%a") if n < 7 else f"{day.day} {day:%b}"


def ride_frames(ride, today):
    pts = decode(ride["line"])
    if len(pts) < 2:                                              # no GPS: a lap of an oval track
        pts = [(math.sin(a / 20 * math.tau) * .5, math.cos(a / 20 * math.tau)) for a in range(21)]
    _, shape = _fit(pts, (0, 0, 10, 10))
    wide = shape > 1.5
    path = _along(_fit(pts, (1, 1, 62, 21) if wide else (1, 1, 33, 30))[0])
    out = []
    for f in range(SCENE_F):
        img, d = S.canvas()
        k = S.ease((f - 3) / 40)
        n = round(k * 400)
        d.point(path, fill=(42, 48, 66))
        for i in range(n + 1):
            d.point([path[i]], fill=mix((150, 34, 0), ORANGE, .35 + .65 * i / 400))
        for i in range(max(0, n - 26), n + 1):                    # the hot tail behind the dot
            d.point([path[i]], fill=mix(ORANGE, HOT, 1 - (n - i) / 26))
        x, y = path[n]
        if k < 1:
            d.rectangle([x - 1, y - 1, x + 1, y + 1], fill=S.WHITE)
        elif f // 4 % 2:
            d.point([(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1), (x, y)], fill=GOLD)
        km = f"{ride['km'] * k:.1f}" if ride["km"] < 100 else f"{ride['km'] * k:.0f}"
        prs = ride["prs"] if k >= 1 else 0
        label, col = when(ride["day"], today), S.DIM
        if prs and (f - 43) // 16 % 2 == 1:
            label, col = f"{prs} PR" + ("s" if prs > 1 else ""), GOLD
        up = f"{round(ride['up'] * k)}m"
        if wide:                                                  # map above, one line below
            d.rectangle([0, 23, 63, 31], fill=(0, 0, 0))
            if f < 68:
                P.prose(d, 0, 25, f"{km} km", ORANGE)
                P.small(d, 64 - P.small_w(up), 27, up, S.WHITE)
                S.arrow(d, 57 - P.small_w(up), 28, True, ORANGE)
            elif prs:
                P.prose(d, 0, 25, when(ride["day"], today), S.WHITE)
                S.prose_r(d, 25, f"{prs} PR" + ("s" if prs > 1 else ""), GOLD)
            else:
                S.prose_c(d, 25, when(ride["day"], today), S.WHITE)
        else:                                                     # map on the left
            S.prose_r(d, 0, label, col)
            S.prose_r(d, 9, km, ORANGE)
            S.prose_r(d, 17, "km", S.DIM)
            P.small(d, 64 - P.small_w(up), 27, up, S.WHITE)
            S.arrow(d, 57 - P.small_w(up), 28, True, ORANGE)
        out.append(img)
    return out


# --- 2. this year against last year --------------------------------------------------
def running(rides, year, last):
    """Total km at the end of each day, 1 January .. `last` (day of year)."""
    day = [0.0] * 367
    for r in rides:
        if r["day"].year == year:
            day[r["day"].timetuple().tm_yday] += r["km"]
    out = [0.0]
    for n in range(1, last + 1):
        out.append(out[-1] + day[n])
    return out


def cyclist(d, x, y, f, col, wheel):
    """9 x 8 rider heading right; (x, y) is where the back wheel meets the road."""
    for wx in (x, x + 6):
        d.point([(wx, y - 2), (wx - 1, y - 1), (wx + 1, y - 1), (wx, y)], fill=wheel)
    d.line([x + 2, y - 5, x + 5, y - 5], fill=col)                # back, arms
    d.point([(x + 2, y - 4), (x + 5, y - 7), (x + 6, y - 7), (x + 5, y - 6), (x + 6, y - 6), (x + 6, y - 4), (x + 6, y - 3)], fill=col)
    d.point([(x + 3, y - 3), (x + (2 if f // 3 % 2 else 4), y - 2)], fill=col)     # the pedalling leg


def year_frames(rides, today):
    day = today.timetuple().tm_yday
    mine, ghost = running(rides, today.year, day), running(rides, today.year - 1, 366)
    top = max(mine[-1], ghost[-1], 1)
    lead = round(mine[-1]) - round(ghost[day])
    px = lambda n: round(n / 366 * 55)
    py = lambda v: 30 - v / top * 20
    out = []
    for f in range(SCENE_F):
        img, d = S.canvas()
        k = S.ease((f - 2) / 36)
        now = k * day
        i = int(now)
        for x in range(56):                                       # last year, the whole of it
            v = ghost[min(366, round(x / 55 * 366))]
            d.point([(x, round(py(v)))], fill=GHOST if x <= px(now) else mix(GHOST, (0, 0, 0), .55))
        for x in range(px(now) + 1):
            y = round(py(mine[min(i, round(x / 55 * 366))]))
            for yy in range(y + 1, 31):
                d.point([(x, yy)], fill=mix(ORANGE, (0, 0, 0), .62 + .3 * (yy - y) / 21))
            d.point([(x, y)], fill=ORANGE)
        d.line([0, 31, 63, 31], fill=(54, 60, 78))
        for m in range(12):
            d.point([(px(m * 30.5), 31)], fill=(120, 128, 150))
        if f < 64:
            s = f"{round(mine[i]):,}"
            n = sum(r["day"].year == today.year and r["day"].timetuple().tm_yday <= i for r in rides)
            S.outlined(d, 0, 0, s, ORANGE)
            S.outlined(d, P.prose_w(s) + 3, 0, "km", S.DIM)
            S.outlined(d, 0, 9, f"{n} ride" + ("s" if n != 1 else ""), S.WHITE)
        else:
            S.outlined(d, 0, 0, f"{lead:+,} km", S.GREEN if lead >= 0 else S.RED)
            S.outlined(d, 0, 9, f"v {today.year - 1}", GHOST)
        gap = 9 * math.tanh((mine[i] - ghost[i]) / 60)            # whoever has more km rides in front
        for track, back, step, body, wheel in ((ghost, max(0, gap), 2, GHOST, mix(GHOST, (0, 0, 0), .35)),
                                               (mine, max(0, -gap), 0, S.WHITE, HOT)):
            x = max(1, px(now) - round(back))
            y = round(py(track[min(i, round(x / 55 * 366))])) - 1
            for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):     # dark edge, so they read over the words
                cyclist(d, x + ox, y + oy, f + step, (0, 0, 0), (0, 0, 0))
            cyclist(d, x, y, f + step, body, wheel)
        out.append(img)
    return out


# --- 3. the climbing -----------------------------------------------------------------
def climb_frames(rides, today):
    total = sum(r["up"] for r in rides if r["day"].year == today.year)
    name, high = next((p for p in reversed(PEAKS) if total >= p[1]), PEAKS[0])
    times = total / high
    n = max(1, math.ceil(times - 1e-9))
    w = 64 / n
    tall = min(17, round(w * .62) + 4)
    out = []
    for f in range(SCENE_F):
        img, d = S.canvas((4, 6, 16))
        k = S.ease((f - 2) / 28)
        for j in range(n):
            lit = max(0, min(1, times * k - j))
            cx = w * (j + .5)
            for x in range(math.floor(w * j), math.ceil(w * (j + 1))):
                q = abs(x + .5 - cx) / (w / 2)
                rough = (x * 7 + j * 3) % 5 % 3 - 1 if .12 < q < .9 else 0
                h = round(tall * max(0, 1 - q) + rough)
                for up in range(max(1, h)):
                    y, snow = 22 - up, up > tall * .62 + (x % 3)
                    dark = (70, 78, 104) if snow else (32, 38, 58)
                    on = (240, 244, 252) if snow else mix((150, 40, 0), ORANGE, up / tall + (.25 if x < cx else 0))
                    d.point([(x, y)], fill=on if up <= lit * tall else dark)
            if lit >= 1:                                          # a flag for every summit
                x, y = round(cx - .5), 22 - tall
                d.line([x, y - 3, x, y], fill=S.WHITE)
                d.point([(x + 1, y - 3), (x + 2, y - 3), (x + 1, y - 2)] + ([(x + 2, y - 2)] if f // 4 % 2 else []), fill=GOLD)
        if f < 56:
            S.prose_c(d, 24, f"{round(total * k):,} m up", S.WHITE)
        else:
            s = f"{times:.0%} {name}" if times < 1 else f"{times:.1f} {name}s"
            S.prose_c(d, 24, s if P.prose_w(s) <= 64 else s[:-1], GOLD)
        out.append(img)
    return out


def build(rides, today, turn=0):
    """`turn` picks the second scene: even = the year race, odd = the climbing."""
    if not rides:
        return S.join(year_frames(rides, today), climb_frames(rides, today))
    last = max(r["day"] for r in rides)
    ride = max((r for r in rides if r["day"] == last), key=lambda r: r["km"])
    return S.join(ride_frames(ride, today), (climb_frames if turn % 2 else year_frames)(rides, today))


def run_once(log=print):
    if not os.environ.get("STRAVA_REFRESH_TOKEN"):
        log("  Strava key not set - skipping push")
        return 1
    today = dt.datetime.now(ZoneInfo("America/Los_Angeles")).date()
    try:
        rides = fetch_once(today)
    except Exception as e:                                        # the type only: the log is public
        log(f"  Strava unavailable ({type(e).__name__} {getattr(e, 'code', '')}) - skipping push")
        return 1
    return tidbyt.show(build(rides, today, int(time.time() // 900)), INSTALLATION_ID, frame_ms=S.FRAME_MS, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
