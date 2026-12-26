#!/usr/bin/env python3
"""
Lake Chelan level Tidbyt display -- slot `lake`.

Two short scenes:
  1. The surface. A dock, a boat and the shoreline, with the water drawn to scale
     inside the lake's yearly range. Text: the level in metres, how far that is below
     summer full (the dashed line), and the change over the past week.
  2. The dive. A submarine sinks to the bottom with a live depth counter, past sea
     level and a Space Needle drawn to the same scale, to meet Tsilly, the white
     dragon of local legend.

Level: USGS NWIS gauge 12452000, "Lake Chelan at Chelan, WA", parameter 00062 (no key).
Sky: Open-Meteo at Chelan (optional; the card still goes out without it).
Depth: the deepest point is 453 m at full pool, which puts the floor 118 m below sea
level, so today's depth is the level plus 118. Pushed to both devices.
"""
import os
import sys
import json
import math
import random
import datetime
import urllib.request
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt, web  # noqa: E402
from lib.pixelfont import text, small, small_w  # noqa: E402

INSTALLATION_ID = "lake"
SITE = "12452000"
FT_M = 0.3048                      # USGS reports feet; the display is metric
FULL, LOW = 1100 * FT_M, 1079 * FT_M   # Chelan PUD licence range: full / minimum pool
FLOOR_BELOW_SEA = 118              # metres
NEEDLE = 184                       # Space Needle height, metres

FRAME_MS = 50
SURFACE, DIVE, HOLD = 80, 70, 36   # frames
M_PER_PX = 3                       # scale of the dive

WHITE = (240, 244, 250)
BLUE = (95, 170, 250)
AMBER = (255, 180, 45)
GREEN = (80, 215, 120)
YELLOW = (255, 205, 40)
RED = (235, 60, 50)


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "tidbyt-actions"})
    with web.urlopen(req, timeout=20) as r:
        return json.load(r)


def _readings(when=""):
    """[(time, metres)] from the gauge: the latest reading, or a window given by `when`."""
    data = _get(f"https://waterservices.usgs.gov/nwis/iv/?format=json&sites={SITE}&parameterCd=00062{when}")
    vals = [(datetime.datetime.fromisoformat(v["dateTime"]), float(v["value"]) * FT_M)
            for v in data["value"]["timeSeries"][0]["values"][0]["value"]]
    return [(t, v) for t, v in vals if 300 < v < 360]     # drops USGS "no data" markers


def fetch_level():
    """(level now, change over the past 7 days or None), in metres."""
    # Two small requests: asking for the whole week in one reply was big enough to stall.
    now_t, now = _readings()[-1]
    try:
        week = now_t.astimezone(datetime.timezone.utc) - datetime.timedelta(days=7)
        span = [(week + datetime.timedelta(hours=h)).strftime("%Y-%m-%dT%H:%MZ") for h in (-1, 1)]
        then = min(_readings(f"&startDT={span[0]}&endDT={span[1]}"), key=lambda p: abs(p[0] - week))[1]
        return now, now - then
    except Exception as e:
        print(f"  no reading from a week ago ({type(e).__name__}) - leaving out the change")
        return now, None


def fetch_sky():
    """(kind, is_day); kind is snow, rain, cloud or clear."""
    c = _get("https://api.open-meteo.com/v1/forecast?latitude=47.84&longitude=-120.02"
             "&current=weather_code,is_day")["current"]
    code = c["weather_code"]
    kind = ("snow" if 71 <= code <= 77 or code in (85, 86) else "rain" if code >= 51
            else "cloud" if code >= 2 else "clear")
    return kind, bool(c["is_day"])


def _mix(a, b, k):
    k = max(0.0, min(1.0, k))
    return tuple(round(p + (q - p) * k) for p, q in zip(a, b))


def _water(depth_m):
    return _mix((22, 104, 190), (2, 6, 20), (max(0, depth_m) / 260) ** 0.6)


def _sprite(d, x, y, rows, palette):
    for j, row in enumerate(rows):
        for i, c in enumerate(row):
            if c in palette:
                d.point([(x + i, y + j)], fill=palette[c])


# --- scene 1: the surface ------------------------------------------------------
FULL_Y = 13                        # screen row of the full-pool line
RIDGE = [(0, 14), (6, 10), (11, 13), (18, 8), (25, 13), (31, 10), (37, 14), (44, 9), (52, 13), (63, 8)]


def surface_y(level):
    return FULL_Y + round(max(-0.5, min(1.05, (FULL - level) / (FULL - LOW))) * 10)


def _bank_x(y):
    return 62 - round((y - 8) * 1.25)


def _surface(level, sky, f, flakes, winter, full_lit):
    """The view from the shore. Water fills everything below the surface line."""
    kind, day = sky
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    air = ((24, 84, 150) if kind == "clear" else (36, 46, 62)) if day else (5, 8, 22)
    d.rectangle([0, 8, 63, 31], fill=air)
    if not day and kind == "clear":
        d.point([(9, 9), (28, 9), (36, 10), (50, 9)], fill=(190, 200, 225))
    rock = (58, 72, 88) if day else (30, 38, 56)
    for (x0, y0), (x1, y1) in zip(RIDGE, RIDGE[1:]):
        for x in range(x0, x1 + 1):
            top = round(y0 + (y1 - y0) * (x - x0) / (x1 - x0))
            d.line([x, top, x, 24], fill=rock)
            if winter and top < 13:
                d.line([x, top, x, top + (13 - top) // 2 + x % 2], fill=(205, 216, 232) if day else (135, 150, 180))

    top = surface_y(level)
    for y in range(top, 32):                                   # water
        d.line([0, y, 63, y], fill=_water((y - top) * 7))
    for x in range(64):                                        # ripples
        if math.sin(x * .55 + f * .16) + math.sin(x * .23 - f * .11) > .75:
            d.point([(x, top)], fill=(150, 205, 250))

    for y in range(8, 32):                                     # shore: snow or grass, then bare lake bed
        col = ((210, 220, 234) if winter else (62, 128, 62)) if y < FULL_Y else (168, 136, 92) if y % 2 else (140, 110, 74)
        if y >= top:
            col = _mix(col, _water((y - top) * 7), .62)
        d.line([_bank_x(y), y, 63, y], fill=col)

    for x in (2, 8, 14):                                       # dock legs show how far it has dropped
        for y in range(12, 25):
            d.point([(x, y)], fill=_mix((150, 112, 70), _water((y - top) * 7), .7 if y >= top else 0))
    d.line([0, 11, 16, 11], fill=(190, 145, 92))

    for x in range(18, _bank_x(FULL_Y), 4):                    # summer-full line
        d.line([x, FULL_Y, x + 1, FULL_Y], fill=AMBER if full_lit else (120, 88, 30))
    if full_lit and top - FULL_Y >= 4:
        d.line([20, FULL_Y + 1, 20, top - 1], fill=AMBER)
        ends = (top - 2, FULL_Y + 2) if top - FULL_Y >= 7 else (top - 2,)   # no room for two arrowheads
        d.point([(x, y) for x in (19, 21) for y in ends], fill=AMBER)

    by = top - 1 + (1 if math.sin(f * .14) > .55 else 0)       # boat and angler
    d.line([30, by, 38, by], fill=RED)
    d.line([31, by + 1, 37, by + 1], fill=(150, 30, 28))
    d.line([33, by - 3, 33, by - 1], fill=(60, 90, 160))
    d.point([(33, by - 4)], fill=(240, 195, 155))
    d.line([34, by - 2, 37, by - 4], fill=(215, 215, 215))
    d.line([38, by - 3, 38, min(31, by + 5)], fill=(84, 112, 142))
    fx = 46 - (f * .22) % 26                                   # a fish that keeps its distance
    fy = min(24, top + 5)
    d.line([fx, fy, fx + 3, fy], fill=(250, 150, 60))
    d.point([(fx + 4, fy - 1), (fx + 4, fy + 1)], fill=(250, 150, 60))

    for x, y, v in flakes if kind in ("snow", "rain") else ():
        span = max(1, top - 8)
        yy = 8 + int(y + f * v * (1 if kind == "snow" else 3)) % span
        d.point([(int(x), yy)], fill=WHITE if kind == "snow" else (110, 165, 235))
    return img, d


def surface_frames(level, week, sky, winter):
    rng = random.Random(4)
    flakes = [(rng.random() * 64, rng.random() * 20, .2 + rng.random() * .25) for _ in range(12)]
    below = FULL - level
    out = []
    for f in range(SURFACE):
        second = f >= SURFACE // 2
        img, d = _surface(level, sky, f, flakes, winter, full_lit=second)
        d.rectangle([0, 0, 63, 7], fill=(0, 0, 0))
        d.rectangle([0, 25, 63, 31], fill=(0, 0, 0))
        text(d, 0, 0, "CHELAN", BLUE)
        if week is not None:
            cm = round(week * 100)
            s = f"^{cm}cm" if cm > 0 else f"v{-cm}cm" if cm < 0 else "0cm"
            small(d, 63 - small_w(s), 1, s, GREEN if cm > 0 else AMBER if cm < 0 else WHITE)
        if not second:
            text(d, 0, 25, f"{level:.1f}m", WHITE)
        elif below < 0.15:
            text(d, 0, 25, "FULL", GREEN)
        else:
            text(d, 0, 25, f"{below:.1f}m LOW", AMBER)
        out.append(img)
    return out


# --- scene 2: the dive -----------------------------------------------------------
SUB = ["...pp....", "...p.....", ".yyyyyyy.", "yyywywywy", "yyyyyyyyy", ".yyyyyyy."]
TSILLY = ["......w...........",
          ".....ww...bbbb....",
          "....www..bbebbb...",
          "...wwww..bbbbbbbbb",
          "..wwwww..bbbb.b.b.",
          "...wwww..bbbbbbb..",
          "....www..bbb......",
          "bb...ww.bbbb......",
          ".bb...bbbbb...bb..",
          "..bb.bbbbb...bbbb.",
          "...bbbbb....bb..bb"]


def _needle(d, x, foot, f):
    """The Space Needle, NEEDLE metres tall at the dive's scale, standing on row `foot`."""
    steel, h = (92, 116, 150), NEEDLE / M_PER_PX
    for y in range(round(foot - h), round(foot)):
        up = (foot - y) / h                                    # 0 at the ground, 1 at the tip
        if up > .92:
            half = 0
        elif up > .82:                                         # the saucer, about 42 m across
            half = round(7 * (1 - abs(up - .855) / .075)) if up < .9 else 2
        else:
            half = round(1 + 5 * abs(up - .55) ** 1.7 * 2)
        if up > .82 or half <= 1:
            d.line([x - half, y, x + half, y], fill=steel)
        else:
            d.point([(x - half, y), (x + half, y), (x, y)], fill=steel)
    deck = round(foot - h * .855)
    d.point([(x + i, deck) for i in range(-5, 6, 2)], fill=(255, 205, 120))
    d.point([(x, round(foot - h) - 1)], fill=(255, 60, 50) if f // 6 % 2 else (90, 20, 20))


def dive_frames(level, sky, winter):
    depth = level + FLOOR_BELOW_SEA
    top = surface_y(level)
    floor_w = depth / M_PER_PX                                 # rows from surface to lake floor
    cam_end = top + floor_w - 28
    rng = random.Random(9)
    motes = [(rng.randrange(64), rng.uniform(4, floor_w)) for _ in range(70)]
    out = []
    for f in range(DIVE + HOLD):
        t = min(1, (f + 1) / DIVE)
        t = t * t * (3 - 2 * t)
        cam = round(cam_end * t)
        row = lambda m: round(top + m / M_PER_PX - cam)        # depth in metres -> screen row
        img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
        d = ImageDraw.Draw(img)
        for y in range(32):
            d.line([0, y, 63, y], fill=_water((y + cam - top) * M_PER_PX))
        if cam < top + 2:                                      # the surface slides out of view
            view, _ = _surface(level, sky, SURFACE + f, [], winter, False)
            img.paste(view.crop((0, cam, 64, max(cam + 1, top + 1))), (0, 0))
        for x, w in motes:                                     # specks give a sense of speed
            y = round(top + w - cam)
            if 0 <= y < 32 and w > 2:
                d.point([(x, y)], fill=_mix(_water(w * M_PER_PX), (150, 190, 220), .28))
        for i, (m, col) in enumerate([(24, (250, 150, 60)), (40, (215, 225, 235)), (66, (250, 150, 60)), (92, (150, 170, 190))]):
            y, x = row(m), (12 + i * 17 + f * (1 if i % 2 else -1) * .3) % 64
            d.line([x, y, x + 3, y], fill=col)
            d.point([(x - 1, y - 1), (x - 1, y + 1)] if i % 2 else [(x + 4, y - 1), (x + 4, y + 1)], fill=col)

        _needle(d, 56, row(depth), f)
        sea = row(level)                                       # sea level is `level` metres down
        if -9 < sea < 32:
            d.line([0, sea, 63, sea], fill=(80, 210, 225))
            text(d, 0, sea + 2, "SEA LEVEL", (80, 210, 225))

        ground = row(depth)
        if ground < 32:
            for x in range(64):
                d.line([x, ground + (1 if x * 5 % 11 < 4 else 0), x, 31], fill=(74, 62, 50))

        sub_y = round(top + t * (floor_w - 5) - cam) - 2
        landed = f - DIVE
        look_left = landed >= 12
        lamp = min(1, t * 1.6)
        for i in range(1, 15):                                 # headlight
            x = 22 - i if look_left else 32 + i
            for y in range(sub_y + 3 - i // 3, sub_y + 4 + i // 3):
                if 0 <= y < min(32, ground):
                    img.putpixel((x, y), _mix(img.getpixel((x, y)), (255, 240, 170), .34 * lamp * (1 - i / 15)))
        if landed >= 3:                                        # something is down here
            if look_left:
                shown = min(1, (landed - 11) / 5)
                _sprite(d, 2, ground - 11, TSILLY, {"b": _mix((6, 10, 24), (232, 238, 246), shown),
                                                    "w": _mix((6, 10, 24), (140, 165, 200), shown)})
            if landed not in (7, 8):
                d.point([(13, ground - 9)] + ([] if look_left else [(15, ground - 9)]), fill=(255, 70, 40) if look_left else (170, 255, 90))
        _sprite(d, 23, sub_y, [r[::-1] for r in SUB] if look_left else SUB,
                {"y": YELLOW, "w": (90, 200, 240), "p": (200, 150, 30)})
        for i in range(3):                                     # bubbles
            by = sub_y - 1 - (f * 1.1 + i * 5) % 15
            if by > max(8, row(0)):
                d.point([(22 + (i * 2 + f // 4) % 4, by)], fill=(150, 205, 240))
        if look_left and landed < 24:
            d.line([27, sub_y - 6, 27, sub_y - 4], fill=RED)
            d.point([(27, sub_y - 2)], fill=RED)

        s = f"{round(depth * t)}m"
        d.rectangle([0, 0, len(s) * 6, 8], fill=_water((cam - top + 4) * M_PER_PX) if cam > top else (0, 0, 0))
        text(d, 1, 1, s, WHITE)
        out.append(img)
    return out


def build_frames(level, week, sky, month):
    winter = month in (11, 12, 1, 2, 3)
    return surface_frames(level, week, sky, winter) + dive_frames(level, sky, winter)


def run_once(log=print):
    try:
        level, week = fetch_level()
    except Exception as e:
        log(f"  USGS unreachable ({e}) - skipping push")
        return 1
    try:
        sky = fetch_sky()
    except Exception as e:
        log(f"  Open-Meteo unreachable ({e}) - drawing a plain sky")
        sky = ("cloud", True)
    log(f"lake: {level:.2f} m, {FULL - level:.1f} m below full, "
        + ("week n/a" if week is None else f"week {week * 100:+.0f} cm") + f", sky {sky[0]}")
    fr = build_frames(level, week, sky, datetime.date.today().month)
    if os.environ.get("SAVE_PREVIEW"):
        fr[SURFACE // 4].save("preview.png")
    # PIN_FOREGROUND=<device label> shows the card on that one display right now.
    # Normal runs push to both devices into the background rotation.
    pin = os.environ.get("PIN_FOREGROUND")
    opts = {"background": False, "only": pin} if pin else {}
    return tidbyt.push_frames(fr, INSTALLATION_ID, frame_ms=FRAME_MS, log=log, **opts)


if __name__ == "__main__":
    sys.exit(run_once())
