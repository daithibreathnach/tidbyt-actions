#!/usr/bin/env python3
"""
Countries of the world -- slot `countries`. One country per run, in random order.

Scene 1: the world map closes in on the country, lit in gold, with a star on its capital.
Scene 2: its flag fills the screen, flying in the wind. A second or two to guess it.
Scene 3: the flag dims and the name, then the capital, take the whole display.
All 195 come up once, in a shuffled order, before any repeats; then a new shuffle. The clock
picks the country, so nothing is saved, and both displays show the same one. No network: the
flags and map were made ahead of time by tools/build_countries.py.
"""
import math
import os
import random
import sys
import time

from PIL import Image, ImageChops, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from lib import pixelfont as P, stage as S, tidbyt  # noqa: E402

INSTALLATION_ID = "countries"
SLOT_SEC = 15 * 60                      # a new country with every 15-minute update
TILE = (62, 29)                         # one flag in flags.png
STEP = 4                                # map.png pixels per degree
MAP_N, FLAG_N, NAME_N = 58, 40, 90      # frames in each scene
MAX_BYTES = 138_000                     # Tidbyt refuses big cards: 142 KB went through, 252 KB did not
# How often the flag moves while it fills the screen, how often behind the words, and how
# often the map redraws (in frames). Detailed flags step down this list until they fit.
CALM = ((1, 3, 1), (2, 3, 1), (2, 6, 1), (3, 6, 1), (3, 9, 2), (4, 15, 2), (5, 90, 3))
SEA, LAND, HERE_COL = (7, 20, 50), (44, 84, 66), (255, 178, 44)
GOLD, POLE = (255, 206, 84), (176, 182, 194)


def load():
    keys = ("code", "name", "capital", "lat", "lon", "cy", "cx", "tall")
    with open(os.path.join(HERE, "world.txt"), encoding="utf-8") as f:
        rows = [dict(zip(keys, line.rstrip("\n").split("|"))) for line in f if line.strip()]
    for i, r in enumerate(rows):
        r.update({k: float(r[k]) for k in keys[3:]}, n=i + 1)
    return rows


def pick(rows, now=None):
    """This slot's country: a fresh shuffle for each trip round the world."""
    trip, i = divmod(int((time.time() if now is None else now) // SLOT_SEC), len(rows))
    return random.Random(f"trip {trip}").sample(rows, len(rows))[i]


def flag_of(c):
    i = c["n"] - 1
    x, y = i % 15 * TILE[0], i // 15 * TILE[1]
    with Image.open(os.path.join(HERE, "flags.png")) as sheet:
        tile = sheet.convert("RGBA").crop((x, y, x + TILE[0], y + TILE[1]))
    return tile.crop(tile.getchannel("A").getbbox())


# --- scene 1: the map -----------------------------------------------------------
def world_of(c):
    """Three copies of the coloured map side by side, so a window can cross the date line."""
    with Image.open(os.path.join(HERE, "map.png")) as m:
        idx = m.convert("L")
    pal = [LAND] * 256
    pal[0], pal[c["n"]] = SEA, HERE_COL
    idx = idx.copy()
    idx.putpalette([v for p in pal for v in p])
    one = idx.convert("RGB")
    out = Image.new("RGB", (one.width * 3, one.height + 80 * STEP), SEA)
    for i in range(3):
        out.paste(one, (one.width * i, 40 * STEP))
    return out


def star(d, x, y, col, big):
    d.point((x, y), fill=(255, 255, 255))
    if big:
        d.point([(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)], fill=col)


def map_frames(c, n=MAP_N):
    world, out = world_of(c), []
    wide = min(300.0, 2 * c["tall"] / max(.3, math.cos(math.radians(c["cy"]))))
    for f in range(n):
        k = S.ease((f - 8) / (n - 24))
        tall = 150 * (c["tall"] / 150) ** k
        across = 300 * (wide / 300) ** k
        # Slide in step with the zoom, so the country never leaves the screen on the way in
        t = (150 - tall) / (150 - c["tall"])
        cy, cx = 8 + (c["cy"] - 8) * t, 8 + (c["cx"] - 8) * t
        x0, y0 = (cx + 540 - across / 2) * STEP, (130 - cy - tall / 2) * STEP
        box = (x0, max(0, y0), x0 + across * STEP, min(world.height, y0 + tall * STEP))
        img = world.resize((S.W, S.H), Image.BOX if across > 32 else Image.NEAREST, box=box)
        d = ImageDraw.Draw(img)
        x = round((c["lon"] + 540 - x0 / STEP) / across * S.W - .5)
        y = round((130 - c["lat"] - y0 / STEP) / tall * S.H - .5)
        ring = f % 16
        if ring < 12:
            r = 2 + ring * .7 if k < .98 else 1 + ring * .5
            glow = tuple(round(v * (1 - ring / 12)) for v in (190, 225, 255))
            halo = Image.new("RGB", (S.W, S.H))
            ImageDraw.Draw(halo).ellipse([x - r, y - r, x + r, y + r], outline=glow)
            img = ImageChops.lighter(img, halo)
            d = ImageDraw.Draw(img)
        star(d, x, y, (255, 255, 255), f % 16 < 8)
        out.append(img)
    return out


# --- the flag, in the wind --------------------------------------------------------
def sky():
    img, d = S.canvas()
    for y in range(S.H):
        d.line([0, y, S.W, y], fill=S.mix((10, 24, 58), (34, 66, 112), y / (S.H - 1)))
    return img


def fly(tile, f, back):
    """The flag as big as the screen allows, rippling away from its pole."""
    img = back.copy()
    x0, y0 = (S.W - tile.width + 2) // 2, (S.H - tile.height + 1) // 2
    d = ImageDraw.Draw(img)
    d.line([x0 - 2, 0, x0 - 2, S.H], fill=POLE)
    d.point((x0 - 2, 0), fill=GOLD)
    for i in range(tile.width):
        a = i * .24 - f * .34
        grip = min(1.0, i / 12)
        light = 1 + .20 * math.cos(a) * grip
        col = tile.crop((i, 0, i + 1, tile.height))
        rgb = col.convert("RGB").point(lambda v: min(255, round(v * light)))
        img.paste(rgb, (x0 + i, y0 + round(math.sin(a) * 1.4 * grip)), col.getchannel("A"))
    return img


def flag_frames(tile, last, calm=1, n=FLAG_N):
    back, out = sky(), []
    for f in range(n):
        img = fly(tile, f // calm * calm, back)
        if f < 9:                                               # open out from the map
            mask = Image.new("L", (S.W, S.H), 0)
            r = 4 + 38 * S.ease(f / 8)
            ImageDraw.Draw(mask).ellipse([32 - r, 16 - r, 32 + r, 16 + r], fill=255)
            img = Image.composite(img, last, mask)
        out.append(img)
    return out


# --- scene 3: name and capital ------------------------------------------------------
def fit(text, width):
    """[(text, slim?)] rows: normal letters if they fit, else slim ones, else more rows."""
    if P.prose_w(text) <= width:
        return [(text, False)]
    if P.slim_w(text) <= width:
        return [(text, True)]
    rows = []
    for w in text.replace("-", "- ").split():                   # Port-au-Prince may break at a hyphen
        gap = "" if rows and rows[-1].endswith("-") else " "
        if rows and P.slim_w(rows[-1] + gap + w) <= S.W:
            rows[-1] += gap + w
        else:
            rows.append(w)
    return [(r, P.prose_w(r) > S.W) for r in rows]


def layout(c):
    """[(row mask, x, y, part)] filling the screen; part 0 is the name, 1 the capital."""
    name = fit(c["name"], S.W - 2)
    cities = [fit(t, S.W - 9) for t in c["capital"].split("/")]
    caps = [r for t in cities for r in t]
    big_name = len(name) == 1 and len(caps) <= 2                # double height where there is room
    big_cap = len(caps) == 1 and len(name) <= 2
    rows = [(t, thin, 16 if big_name else 8, 0, False) for t, thin in name]
    for t in cities:
        rows += [(s, thin, 16 if big_cap else 8, 1, j == 0) for j, (s, thin) in enumerate(t)]
    if any(r[4] and (P.slim_w if r[1] else P.prose_w)(r[0]) > S.W - 8 for r in rows):
        rows = [r[:4] + (False,) for r in rows]                 # all the capitals get a star, or none
    y = gap = (S.H - sum(r[2] for r in rows)) // 3
    out = []
    for i, (text, thin, tall, part, starred) in enumerate(rows):
        if i and part != rows[i - 1][3]:
            y += gap
        width = (P.slim_w if thin else P.prose_w)(text)
        pad = 7 if starred and width <= S.W - 8 else 0
        mask = Image.new("1", (width + pad, 8))
        d = ImageDraw.Draw(mask)
        (P.slim if thin else P.prose)(d, pad, 0, text, 1)
        mask = mask.resize((mask.width, tall), Image.NEAREST)
        if pad:
            cy = tall // 2 - 1
            ImageDraw.Draw(mask).point([(2, cy - 2), (2, cy - 1), (0, cy), (1, cy), (2, cy), (3, cy), (4, cy), (2, cy + 1), (2, cy + 2)], fill=1)
        out.append((mask, (S.W - mask.width) // 2, y, part))
        y += tall
    return out


def name_frames(c, tile, calm=3, n=NAME_N):
    out, plan, back = [], layout(c), sky()
    starts = (3, 26)                                            # the name first, then the answer
    for f in range(n):
        dim = 1 - .72 * S.ease(f / 10)
        wave = f if f < 10 else 10 + (f - 10) // calm * calm   # calmer behind the words, and a smaller file
        img = fly(tile, wave + FLAG_N, back).point(lambda v: round(v * dim))
        d = ImageDraw.Draw(img)
        shown = [(m, x + round((1 - S.ease((f - starts[p] + 1) / 7)) * S.W), y, p) for m, x, y, p in plan if f >= starts[p]]
        for m, x, y, _ in shown:                                # a dark edge first, so rows never clip each other
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    d.bitmap((x + dx, y + dy), m, fill=(0, 0, 0))
        for m, x, y, p in shown:
            d.bitmap((x, y), m, fill=GOLD if p else S.WHITE)
        out.append(img)
    return out


def size_of(frames):
    return len(tidbyt._encode(frames, S.FRAME_MS)) * 3 // 4


def build(c):
    """The card, as lively as will fit in MAX_BYTES."""
    tile, a = flag_of(c), map_frames(c)
    for flag, name, world in CALM:
        still = [a[min(MAP_N - 1, f // world * world)] for f in range(MAP_N - 1)] + a[-1:]
        frames = still + flag_frames(tile, a[-1], flag) + name_frames(c, tile, name)
        if size_of(frames) <= MAX_BYTES:
            break
    return frames


def main():
    c = pick(load())
    print(f"countries: {c['name']} -- {c['capital']}")
    return tidbyt.show(build(c), INSTALLATION_ID, frame_ms=S.FRAME_MS)


if __name__ == "__main__":
    sys.exit(main())
