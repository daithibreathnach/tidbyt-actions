#!/usr/bin/env python3
"""
DW bike-logo Tidbyt display -- slot `dwlogo`.

A short scene built from the hand-drawn DW logo (source.png): the empty bike rolls
in from right to left and stops, DW drops onto it from above, and the front tyre
goes flat on impact -- which is how the logo is drawn. It holds on the logo, then every
lit pixel of it blows outward in a starburst.

DW is cut straight from the artwork; the bike is redrawn over the same lines so its
wheels can turn and the tyre can deflate. The bike faces the way it travels, so the
picture is mirrored except for the D, which stays readable.
No API / HA / tailnet. Re-pushed by the slow loop so it survives a power-cycle.
"""
import os
import sys
import math
import random
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

INSTALLATION_ID = "dwlogo"
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "source.png")
INK = (240, 244, 250)      # the D, and the paint that splashes off it
GOLD = (255, 176, 30)      # the W: arms, middle v and legs
BIKE = (45, 165, 235)
AIR = (150, 160, 175)

FRAME_MS = 50
ROLL, WAIT, FALL, LAND, HOLD, BURST = 30, 10, 9, 26, 76, 44   # frames in each act

# Everything is drawn large, in the artwork's own pixels, then shrunk to 64x32.
SCALE = 13.5
CW, CH = round(tidbyt.W * SCALE), round(tidbyt.H * SCALE)
GROUND = 440
R = 58                                   # wheel radius
REAR, FRONT = (125, 381), (346, 381)     # hubs

# One point inside each stroke of DW: arms, the middle v and the legs, then the D.
LIMBS = [(83, 90), (337, 90), (180, 112), (262, 268), (287, 302)]
LETTER_D = (150, 120)


def _x(x):
    return 682 - x                       # artwork x -> mirrored canvas x


def _y(y):
    return y - 20


def _strokes(seeds):
    """Canvas-sized mask of the artwork strokes that contain the seed points."""
    ink = Image.open(SRC).convert("L").point(lambda p: 255 if p < 128 else 0)
    for s in seeds:
        if ink.getpixel(s) != 255:
            raise ValueError(f"no ink at {s} in source.png")
        ImageDraw.floodfill(ink, s, 128)
    return ink.point(lambda p: 255 if p == 128 else 0)


def _rider():
    """(W mask, D mask), each canvas-sized and in place on the bike."""
    limbs = _strokes(LIMBS).transpose(Image.FLIP_LEFT_RIGHT)
    d = _strokes([LETTER_D])
    w_mask, d_mask = Image.new("L", (CW, CH), 0), Image.new("L", (CW, CH), 0)
    w_mask.paste(limbs, (682 - 479, -20))
    d_mask.paste(d, (262, -20))          # not mirrored: a D has to read as a D
    return w_mask, d_mask


def _bike(dx, dy, flat):
    """Mask of the bike, `dx` px right of its final spot. flat: 0 round .. 1 flat tyre."""
    m = Image.new("L", (CW, CH), 0)
    d = ImageDraw.Draw(m)
    P = lambda pts: [(_x(x) + dx, _y(y) + dy) for x, y in pts]
    line = lambda pts, w=11: d.line(P(pts), fill=255, width=w, joint="curve")
    turn = -dx / R
    sag = 24 * flat
    for (hx, hy), drop in ((REAR, 0), (FRONT, sag)):
        hy += drop
        for k in range(3):               # spokes
            a = turn + k * math.pi / 3
            c, s = math.cos(a) * (R - 6), math.sin(a) * (R - 6)
            d.line(P([(hx - c, max(-999, hy - s)), (hx + c, min(GROUND - 6, hy + s))]), fill=95, width=7)
        rim = []
        for i in range(49):
            a = i * math.pi / 24
            rim.append((hx + math.cos(a) * R * (1 + drop / 220), min(GROUND - 5, hy + math.sin(a) * R)))
        d.line(P(rim), fill=235, width=11, joint="curve")
    line([(147, 263), (174, 266)], 14)                                       # saddle
    line([(174, 268), (183, 288), (225, 381)])                               # seat tube
    line([(183, 288), REAR, (225, 383)], 9)                                  # stays
    line([(183, 288), (228, 301), (265, 299), (303, 286)])                   # top tube
    line([(225, 381), (307, 310)])                                           # down tube
    line([(299, 255), (303, 286), (318, 340), (FRONT[0], FRONT[1] + sag)])   # fork
    line([(299, 255), (298, 245), (308, 237), (322, 236), (333, 244), (328, 254)], 10)  # bars
    cx, cy = P([(225, 381)])[0]
    d.ellipse([cx - 12, cy - 12, cx + 12, cy + 12], fill=255)
    return m


def _shrink(mask, lift):
    # Thin strokes cover only part of a pixel once shrunk; lift them so they stay visible,
    # and drop the faint leftovers that would fill in the gaps between strokes.
    return mask.resize((tidbyt.W, tidbyt.H), Image.BOX).point(
        lambda p: 0 if p < 40 else min(255, round(p * lift)))


def _compose(bike, rider, extras=()):
    """Shrink and colour the layers. `extras` are (x, y, colour) panel pixels."""
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    img.paste(BIKE, (0, 0), _shrink(bike, 1.75))
    if rider is not None:
        img.paste(GOLD, (0, 0), _shrink(rider[0], 1.5))
        img.paste(INK, (0, 0), _shrink(rider[1], 1.2))
    for x, y, col in extras:
        x, y = round(x), round(y)
        if 0 <= x < tidbyt.W and 0 <= y < tidbyt.H:
            img.putpixel((x, y), col)
    return img


def _fade(col, k):
    return tuple(round(c * max(0, min(1, k))) for c in col)


def frames():
    rider = _rider()
    out = []
    place = lambda dy: tuple(_shift(m, dy) for m in rider)

    for f in range(ROLL):                                   # 1. empty bike rolls in
        left = (1 - (f + 1) / ROLL) ** 1.8
        dx = left * 640
        dust = [(_x(125) / SCALE + dx / SCALE + 5 + i * 2, 30 - i % 2, _fade(AIR, .7 - i * .2))
                for i in range(3)] if f > ROLL - 9 else []
        out.append(_compose(_bike(dx, 0, 0), None, dust))

    still = _bike(0, 0, 0)
    for f in range(WAIT):                                   # 2. a drip of paint gives it away
        out.append(_compose(still, None, [(37, f * 3 - 2, INK), (37, f * 3 - 3, _fade(INK, .4))]))

    for f in range(FALL):                                   # 3. DW drops in, arms up
        dy = round(-430 * (1 - ((f + 1) / FALL) ** 2))
        streaks = [(x, y + dy / SCALE - 1 - j, _fade(INK, .35 - j * .12))
                   for x, y in ((26, 5), (45, 5), (35, 0)) for j in range(3)] if dy else []
        out.append(_compose(still, place(dy), streaks))

    rng = random.Random(8)                                  # 4. splat, bounce, pfft
    drops = [(35.0, 15.0, math.cos(a) * v, -abs(math.sin(a)) * v)
             for a, v in ((rng.uniform(.1, 3.04), rng.uniform(.8, 1.9)) for _ in range(16))]
    bounce = [16, 24, 14, -8, -26, -32, -24, -8, 6, 10, 4, -5, -8, -3, 2, 0]
    tyre = _x(346) / SCALE
    for f in range(LAND):
        flat = min(1, max(0, (f - 1) / 15))
        dy = bounce[f] if f < len(bounce) else 0
        extras = [(x + vx * f, y + vy * f + .09 * f * f, _fade(INK, 1.1 - f / 16))
                  for x, y, vx, vy in drops] if f < 17 else []
        if 2 <= f < 22:                                     # air rushing out of the tyre
            for i in range(5):
                k = (f * 1.3 + i * 2.4) % 11
                extras.append((tyre - 5 - k, 29 - (i % 3) - k * (.12 * i), _fade(AIR, (1 - k / 11) * (1 - (f - 10) / 14))))
        out.append(_compose(_bike(0, max(0, dy) // 3, flat), place(dy), extras))

    logo = _compose(_bike(0, 0, 1), place(0))
    out += [logo] * HOLD                                    # 5. hold on the logo
    return out + _starburst(logo)                           # 6. blow it to bits


RAYS = 28


def _starburst(logo):
    """Every lit pixel of `logo` flies outward from the middle in its own colour."""
    lit = [(x, y, logo.getpixel((x, y))) for y in range(tidbyt.H) for x in range(tidbyt.W)
           if max(logo.getpixel((x, y)))]
    cx, cy = (sum(p[i] for p in lit) / len(lit) for i in (0, 1))
    # Taken in order round the middle, the pixels are shared out evenly between the rays, so
    # each one heads roughly the way it already lay and no direction is left empty.
    lit.sort(key=lambda p: math.atan2(p[1] - cy, p[0] - cx))
    rng = random.Random(4)
    bits = []
    for i, (x, y, col) in enumerate(lit):
        ray = i * RAYS // len(lit)
        start = math.atan2(y - cy, x - cx)
        turn = (2 * math.pi * (ray + .5) / RAYS - math.pi - start + math.pi) % (2 * math.pi) - math.pi
        reach = (46 if ray % 2 else 30) * rng.uniform(.12, 1)      # long and short points, like a star
        vivid = tuple(c * 255 / max(col) for c in col)
        bits.append((math.hypot(x - cx, y - cy), start, turn, reach, col, vivid))

    def at(bit, t):
        r0, start, turn, reach = bit[:4]
        a = start + turn * min(1, t * 4)
        r = r0 * max(0, 1 - t * 2) + reach * (1 - (1 - t) ** 3) + 14 * t * t
        return round(cx + math.cos(a) * r), round(cy + math.sin(a) * r)

    out = [logo.point(lambda p: min(255, p * 2))]                  # a flash as it goes off
    for f in range(1, BURST):
        t = f / (BURST - 1)
        img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
        for back, dim in ((.05, .22), (.025, .45), (0, 1)):        # tail first, bright head on top
            for bit in bits:
                x, y = at(bit, max(0, t - back))
                if 0 <= x < tidbyt.W and 0 <= y < tidbyt.H:
                    glow = min(1, (1 - t) * 2.2) * dim
                    new = tuple(round(c * glow) for c in bit[5])
                    img.putpixel((x, y), tuple(map(max, img.getpixel((x, y)), new)))
        out.append(img)
    return out


def _shift(mask, dy):
    out = Image.new("L", mask.size, 0)
    out.paste(mask, (0, dy))
    return out


def run_once(log=print):
    fr = frames()
    log(f"dwlogo: {len(fr)} frames, {len(fr) * FRAME_MS / 1000:.1f}s")
    if os.environ.get("SAVE_PREVIEW"):
        fr[-BURST - 1].save("preview.png")               # the finished logo
    # PIN_FOREGROUND=<device label> shows the card on that one display right now.
    pin = os.environ.get("PIN_FOREGROUND")
    if pin:
        return tidbyt.push_frames(fr, INSTALLATION_ID, frame_ms=FRAME_MS,
                                  background=False, only=pin, log=log)
    return tidbyt.push_frames(fr, INSTALLATION_ID, frame_ms=FRAME_MS, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
