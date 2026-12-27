"""
A little moving picture for every word on the Irish and Spanish cards, 64 x 16, keyed by the
English meaning. draw(name) returns a function (d, y, f): top row y, frame f. None = no picture.
"""
import math

from lib import stage as S, weatherart as A

INK, CREAM, WOOD, GRASS = (24, 22, 30), (244, 238, 220), (150, 98, 58), (54, 150, 70)
SKIN = (236, 184, 146)


def _ground(d, y, col=GRASS):
    d.line([0, y + 15, 63, y + 15], fill=col)


def _beast(body, ears, head=None, long=False, tail="line", spots=None, fluffy=False):
    """A four-legged animal trotting on the spot, facing right."""
    head = head or body

    def go(d, y, f):
        _ground(d, y)
        x, t = 24, f // 4 % 4
        top = y + (3 if long else 6)
        low = top + 5
        for i, lx in enumerate((x + 1, x + 3, x + 10, x + 12)):
            swing = (1 if (t + i) % 4 < 2 else 0) - (i % 2)
            d.line([lx, low, lx + swing, y + 14], fill=A.mix(body, (0, 0, 0), .25 if i % 2 else .1))
        d.rectangle([x, top, x + 13, low], fill=body)
        if fluffy:
            for i in range(0, 14, 3):
                d.ellipse([x + i - 1, top - 2, x + i + 2, top + 1], fill=body)
        if spots:
            d.rectangle([x + 2, top + 1, x + 5, top + 3], fill=spots)
            d.rectangle([x + 9, top + 2, x + 11, top + 4], fill=spots)
        hy = top - (4 if long else 3) + (f // 12 % 2)
        if long:
            d.polygon([(x + 11, top + 2), (x + 14, hy), (x + 17, hy + 2), (x + 14, top + 3)], fill=head)
        d.rectangle([x + 13, hy, x + 18, hy + 4], fill=head)
        d.rectangle([x + 18, hy + 2, x + 20, hy + 4], fill=A.mix(head, (255, 190, 180), .35))
        d.point([(x + 16, hy + 1)], fill=INK)
        d.point([(x + 20, hy + 2)], fill=INK)
        if ears == "point":
            d.point([(x + 13, hy - 1), (x + 14, hy - 2), (x + 17, hy - 1), (x + 17, hy - 2)], fill=head)
        elif ears == "flop":
            d.line([x + 13, hy, x + 13, hy + 4], fill=A.mix(head, (0, 0, 0), .4))
            d.line([x + 12, hy + 1, x + 12, hy + 3], fill=A.mix(head, (0, 0, 0), .4))
        else:
            d.point([(x + 13, hy - 1), (x + 16, hy - 1), (x + 12, hy)], fill=(230, 220, 190))
        w = round(math.sin(f * .6) * 1.4)
        if tail == "curl":
            d.point([(x - 1, top + 1), (x - 2, top), (x - 1, top - 1 + (f // 6 % 2))], fill=body)
        elif tail == "up":
            d.line([x, top, x - 3 + w // 2, top - 5], fill=body)
        else:
            d.line([x, top + 1, x - 3, top + (4 if long else -2) + w], fill=A.mix(body, (0, 0, 0), .35 if long else 0))
    return go


def _bird(d, y, f):
    A.sky(d, 64, y + 16, .9) if y == 0 else d.rectangle([0, y, 63, y + 15], fill=(80, 150, 210))
    x, w = 30 + 14 * math.sin(f * .05), math.sin(f * .5)
    yy = y + 8 + math.sin(f * .1) * 2
    d.ellipse([x - 4, yy - 2, x + 4, yy + 2], fill=(220, 70, 60))
    d.ellipse([x + 3, yy - 4, x + 7, yy], fill=(220, 70, 60))
    d.point([(round(x + 6), round(yy - 3))], fill=INK)
    d.line([x + 8, yy - 2, x + 9, yy - 2], fill=(255, 190, 40))
    d.polygon([(x - 2, yy), (x + 2, yy), (x - 1, yy - 6 * w)], fill=(150, 40, 44))
    d.line([x - 4, yy, x - 7, yy - 2], fill=(150, 40, 44))


def _fish(d, y, f):
    d.rectangle([0, y, 63, y + 15], fill=(14, 66, 120))
    x, yy = (f * .5) % 80 - 8, y + 8 + math.sin(f * .12) * 2
    d.ellipse([x - 6, yy - 3, x + 5, yy + 3], fill=(255, 150, 40))
    w = 2 + (f // 4 % 2) * 2
    d.polygon([(x - 5, yy), (x - 10, yy - w), (x - 10, yy + w)], fill=(255, 190, 70))
    for i in (0, 3):
        d.line([x - 2 - i, yy - 2, x - 2 - i, yy + 2], fill=(255, 240, 220))
    d.point([(round(x + 3), round(yy - 1))], fill=INK)
    for i in range(3):
        d.point([(round(x + 8 + i % 2), round(yy - (f * .3 + i * 4) % 12))], fill=(170, 220, 250))


def _glass(col, foam=None):
    def go(d, y, f):
        lvl = 11 * S.ease(f / 40)
        d.rectangle([28, y + 14 - round(lvl), 36, y + 14], fill=col)
        if foam and lvl > 9:
            d.rectangle([28, y + 3, 36, y + 5], fill=foam)
        if f < 40:
            d.line([32, y, 32, y + 14 - round(lvl)], fill=col)
        d.line([27, y + 1, 27, y + 15], fill=(170, 200, 224))
        d.line([37, y + 1, 37, y + 15], fill=(170, 200, 224))
        d.line([27, y + 15, 37, y + 15], fill=(170, 200, 224))
        d.line([29, y + 6, 29, y + 11], fill=A.mix(col, (255, 255, 255), .5))
    return go


def _cup(col):
    def go(d, y, f):
        d.rectangle([25, y + 7, 36, y + 13], fill=CREAM)
        d.rectangle([26, y + 7, 35, y + 8], fill=col)
        d.line([22, y + 15, 39, y + 15], fill=(190, 184, 170))
        d.line([27, y + 14, 34, y + 14], fill=CREAM)
        d.rectangle([37, y + 8, 39, y + 11], outline=CREAM)
        for i in range(3):
            for j in range(6):
                d.point([(round(28 + i * 3 + math.sin(j * .9 + f * .15 + i) * 1.1), y + 5 - j)], fill=A.mix((190, 196, 210), (10, 10, 14), j / 6))
    return go


def _bread(d, y, f):
    d.rectangle([18, y + 6, 44, y + 14], fill=(206, 140, 70))
    d.ellipse([18, y + 2, 44, y + 11], fill=(222, 158, 84))
    for x in (24, 30, 36):
        d.line([x, y + 4, x + 3, y + 8], fill=(255, 220, 160))
    k = round(5 * S.ease((f % 60) / 30))
    d.rectangle([44 + k, y + 4, 47 + k, y + 14], fill=(250, 226, 178), outline=(190, 124, 60))


def _book(d, y, f):
    d.polygon([(31, y + 3), (14, y + 1), (14, y + 13), (31, y + 15)], fill=CREAM)
    d.polygon([(33, y + 3), (50, y + 1), (50, y + 13), (33, y + 15)], fill=CREAM)
    for i in range(4):
        d.line([17, y + 4 + i * 2, 28, y + 5 + i * 2], fill=(150, 146, 140))
        d.line([36, y + 5 + i * 2, 47, y + 4 + i * 2], fill=(150, 146, 140))
    a = (f % 50) / 26
    if a < 1:                                                    # a page turning
        x = 32 + 17 * math.cos(math.pi * a)
        d.polygon([(32, y + 3), (x, y + 1 - 3 * math.sin(math.pi * a)), (x, y + 13 - 3 * math.sin(math.pi * a)), (32, y + 15)], fill=(255, 252, 240), outline=(180, 176, 166))
    d.line([32, y + 3, 32, y + 15], fill=(170, 60, 60))


def _house(x, w, h, wall, roof, lit=(255, 210, 110)):
    def go(d, y, f=0):
        d.rectangle([x, y + 15 - h, x + w, y + 14], fill=wall)
        d.polygon([(x - 2, y + 15 - h), (x + w // 2, y + 15 - h - w // 2), (x + w + 2, y + 15 - h)], fill=roof)
        d.rectangle([x + w // 2 - 1, y + 11, x + w // 2 + 1, y + 14], fill=(90, 50, 40))
        if w > 8:
            for q in (x + 2, x + w - 4):
                d.rectangle([q, y + 16 - h + 1, q + 2, y + 16 - h + 3], fill=lit)
    return go


def _home(d, y, f):
    _ground(d, y)
    _house(25, 14, 8, (230, 214, 184), (180, 70, 56))(d, y)
    d.rectangle([34, y + 1, 36, y + 5], fill=(150, 60, 50))
    for i in range(5):
        a = (f * .12 + i) % 5
        d.point([(round(36 + a * 1.6), round(y + 1 - a * .3))], fill=A.mix((200, 204, 214), (0, 0, 0), a / 5))


def _school(d, y, f):
    _ground(d, y)
    d.rectangle([14, y + 6, 48, y + 14], fill=(196, 90, 66))
    d.rectangle([28, y + 2, 34, y + 14], fill=(214, 110, 80))
    d.rectangle([30, y + 10, 32, y + 14], fill=(70, 44, 40))
    for x in (17, 22, 38, 43):
        d.rectangle([x, y + 8, x + 2, y + 10], fill=(190, 226, 250))
    d.ellipse([29, y + 3, 33, y + 7], fill=CREAM)
    d.line([31, y + 5, 31, y + 4], fill=INK)
    d.line([31, y + 5, 32, y + 5], fill=INK)
    d.line([51, y, 51, y + 14], fill=(170, 176, 190))
    for i in range(7):
        q = round(math.sin(i * .9 - f * .25) * .8)
        d.line([52 + i, y + 1 + q, 52 + i, y + 4 + q], fill=(70, 150, 250))


def _work(d, y, f):
    a = -1.0 + 1.0 * abs(math.sin(f * .14))                      # a hammer and a nail
    px, py = 20, y + 13
    hx, hy = px + 15 * math.cos(a), py + 15 * math.sin(a) * .8
    d.line([px, py, hx, hy], fill=WOOD, width=2)
    d.rectangle([hx - 2, hy - 2, hx + 3, hy + 3], fill=(170, 178, 192))
    d.rectangle([28, y + 14, 48, y + 15], fill=(176, 122, 74))
    d.line([37, y + 11, 37, y + 14], fill=(220, 224, 232))
    if a > -.12:
        d.point([(41, y + 9), (42, y + 12), (33, y + 9)], fill=(255, 230, 90))


def _door(d, y, f):
    k = S.ease(.5 - .5 * math.cos(f * .06))
    d.rectangle([25, y, 38, y + 15], fill=(255, 214, 120))
    w = round(12 * (1 - .75 * k))
    d.polygon([(26, y + 1), (26 + w, y + 1 + round(2 * k)), (26 + w, y + 15), (26, y + 15)], fill=(60, 120, 180))
    d.point([(26 + max(1, w - 2), y + 8)], fill=(255, 226, 120))
    d.rectangle([24, y, 39, y + 15], outline=(140, 96, 64))


def _road(d, y, f):
    d.rectangle([0, y + 5, 63, y + 15], fill=(48, 110, 60))
    d.rectangle([0, y, 63, y + 5], fill=(90, 160, 214))
    d.polygon([(30, y + 5), (34, y + 5), (56, y + 15), (8, y + 15)], fill=(78, 80, 90))
    for i in range(5):
        z = ((i + f * .06) % 5) / 5
        yy, h = y + 5 + 10 * z * z, 1 + 2 * z
        if yy + h < y + 16:
            d.rectangle([32 - z * 1.2, yy, 32 + z * 1.2, yy + h], fill=(250, 236, 150))


def _town(d, y, f):
    _ground(d, y)
    for x, w, h, c in ((5, 8, 5, (230, 200, 160)), (18, 8, 6, (170, 200, 220)), (44, 8, 6, (232, 170, 150)), (56, 6, 4, (200, 214, 170))):
        _house(x, w, h, c, (170, 74, 60))(d, y)
    d.rectangle([32, y + 5, 37, y + 14], fill=(200, 196, 186))
    d.polygon([(31, y + 5), (34, y - 1), (38, y + 5)], fill=(100, 110, 130))
    if f % 40 < 20:
        d.point([(34, y + 7), (35, y + 7)], fill=(255, 220, 110))


def _city(d, y, f):
    for i, (x, h) in enumerate(((2, 8), (10, 12), (18, 9), (25, 15), (33, 11), (40, 14), (48, 8), (55, 12))):
        d.rectangle([x, y + 15 - h, x + 6, y + 15], fill=(44 + i % 3 * 12, 52 + i % 3 * 12, 84))
        for wy in range(y + 17 - h, y + 15, 3):
            for wx in (x + 1, x + 4):
                if (wx * 7 + wy * 13 + f // 14 * (wx % 3)) % 5 > 1:
                    d.point([(wx, wy), (wx + 1, wy)], fill=(255, 214, 110))


def _sun(d, y, f):
    A.sun(d, 32, y + 8, 5, f)


def _moon(d, y, f):
    for i, (x, q) in enumerate(((10, 3), (20, 11), (46, 4), (54, 12), (4, 12))):
        d.point([(x, y + q)], fill=(230, 234, 250) if (f // 6 + i) % 4 else (80, 90, 130))
    A.moon(d, 32, y + 8, 6, .3)


def _star(d, y, f):
    k = .75 + .25 * math.sin(f * .15)
    pts = []
    for i in range(10):
        r = (8 if i % 2 == 0 else 3.4) * k
        pts.append((32 + math.sin(i * math.pi / 5) * r, y + 8 - math.cos(i * math.pi / 5) * r))
    d.polygon(pts, fill=(255, 220, 80))


def _sky(d, y, f):
    for i in range(16):
        d.line([0, y + i, 63, y + i], fill=A.mix((40, 110, 200), (140, 200, 240), i / 15))
    for x0, q, v in ((0, 3, .25), (30, 8, .4), (50, 1, .3)):
        x = (x0 + f * v) % 80 - 14
        d.ellipse([x, y + q + 1, x + 6, y + q + 5], fill=(244, 248, 255))
        d.ellipse([x + 4, y + q, x + 11, y + q + 5], fill=(244, 248, 255))


def _mountain(d, y, f):
    A.ridge(d, 64, y + 15, [(14, 10, .7), (34, 15, .85), (54, 9, .6)], (86, 98, 130), 5)
    x = (f * .3) % 84 - 12
    d.ellipse([x, y + 4, x + 11, y + 6], fill=(210, 216, 228))


def _waves(tint, extra=None):
    def go(d, y, f):
        for x in range(64):
            top = y + 5 + 1.6 * math.sin(x * .22 + f * .1) + .9 * math.sin(x * .5 - f * .07)
            for yy in range(round(top), y + 16):
                d.point([(x, yy)], fill=(230, 244, 255) if yy == round(top) else A.mix(tint, (4, 14, 40), (yy - top) / 13))
        if extra == "boat":
            yy = round(y + 4 + 1.4 * math.sin(32 * .22 + f * .1))
            d.polygon([(27, yy), (38, yy), (36, yy + 3), (29, yy + 3)], fill=(190, 60, 54))
            d.polygon([(33, yy - 1), (33, yy - 6), (38, yy - 1)], fill=CREAM)
    return go


def _river(d, y, f):
    d.rectangle([0, y, 63, y + 15], fill=(50, 128, 66))
    for i in range(16):
        c = 32 + 12 * math.sin(i * .42 + .6)
        w = 3 + i * .45
        d.line([c - w, y + i, c + w, y + i], fill=(50, 130, 220))
        d.point([(round(c - w + (i * 5 + f * .4) % (2 * w)), y + i)], fill=(190, 226, 255))


def _lake(d, y, f):
    A.ridge(d, 64, y + 8, [(12, 6, .4), (46, 7, .4)], (70, 110, 84))
    A.water(d, 64, y + 8, y + 15, f, 1, (40, 120, 190))


def _drop(d, y, f):
    q = f % 40
    if q < 22:
        yy = y + 11 * (q / 22) ** 2
        d.point([(32, round(yy))], fill=(130, 200, 255))
        d.rectangle([31, yy + 1, 33, yy + 3], fill=(80, 160, 250))
    for i in range(2):
        w = (q - 22 - i * 5) * 1.1
        if 0 < w:
            d.ellipse([32 - w, y + 14 - w * .15, 32 + w, y + 14 + w * .1], outline=A.mix((130, 200, 255), (0, 0, 0), w / 20))
    d.line([20, y + 15, 44, y + 15], fill=(40, 100, 190))


def _tree(d, y, f):
    _ground(d, y)
    d.rectangle([31, y + 9, 33, y + 14], fill=WOOD)
    s = math.sin(f * .08)
    for dx, dy, r, c in ((-5, 6, 4, (40, 130, 58)), (5, 6, 4, (40, 130, 58)), (0, 4, 5, (62, 160, 74))):
        d.ellipse([32 + dx + s - r, y + dy - r + 1, 32 + dx + s + r, y + dy + r], fill=c)


def _flower(d, y, f):
    _ground(d, y)
    k = S.ease(f / 36)
    top = y + 14 - round(8 * k)
    d.line([32, top, 32, y + 14], fill=(60, 170, 76))
    if k > .5:
        d.line([33, y + 11, 35, y + 9], fill=(60, 170, 76))
    r = 3.4 * S.ease((f - 20) / 24)
    if r > .5:
        for i in range(6):
            a = i * math.pi / 3 + f * .01
            d.ellipse([32 + math.cos(a) * r - 1.4, top + math.sin(a) * r - 1.4, 32 + math.cos(a) * r + 1.4, top + math.sin(a) * r + 1.4], fill=(244, 120, 190))
        d.rectangle([31, top - 1, 33, top + 1], fill=(255, 220, 80))


def _leaf(d, y, f):
    q = (f % 70) / 70
    x, yy, a = 32 + 14 * math.sin(q * 7), y + 1 + 12 * q, .7 * math.cos(q * 7)
    for i in range(-5, 6):
        w = 2.8 * math.sqrt(max(0, 1 - (i / 5.5) ** 2))
        for j in (-2, -1, 0, 1, 2):
            if abs(j) <= w:
                d.point([(round(x + i * math.cos(a) - j * math.sin(a)), round(yy + i * math.sin(a) + j * math.cos(a)))], fill=(200, 90, 34) if j else (250, 170, 70))
    _ground(d, y)


def _body(d, x, y, h, top, legs, hair=None, dress=False, wave=0, long=False):
    """A person `h` tall with feet on row y + 14."""
    t = y + 15 - h
    d.rectangle([x - 1, t, x + 2, t + 3], fill=SKIN)
    if hair:
        d.line([x - 1, t, x + 2, t], fill=hair)
        if long:
            d.line([x - 2, t, x - 2, t + 5], fill=hair)
            d.line([x + 3, t, x + 3, t + 5], fill=hair)
    b = t + 4
    mid = b + (h - 4) // 2
    d.rectangle([x - 1, b, x + 2, mid], fill=top)
    if dress:
        d.polygon([(x - 1, b + 1), (x + 2, b + 1), (x + 4, y + 12), (x - 3, y + 12)], fill=top)
        d.point([(x - 1, y + 13), (x + 2, y + 13), (x - 1, y + 14), (x + 2, y + 14)], fill=SKIN)
    else:
        d.line([x - 1, mid, x - 1, y + 14], fill=legs)
        d.line([x + 2, mid, x + 2, y + 14], fill=legs)
        d.line([x, mid, x + 1, mid], fill=legs)
    d.line([x - 2, b, x - 3, b + 3], fill=SKIN)
    d.line([x + 3, b, x + 5, b - wave] if wave else [x + 3, b, x + 4, b + 3], fill=SKIN)


def _people(*who):
    """who = (x, height, kind); kinds: man woman boy girl. The first one waves."""
    look = {"man": ((60, 110, 190), (50, 54, 70), (70, 46, 34), False), "woman": ((200, 70, 110), None, (120, 66, 34), True),
            "boy": ((240, 180, 50), (60, 80, 130), (90, 56, 36), False), "girl": ((130, 90, 210), None, (210, 150, 70), True)}

    def go(d, y, f):
        _ground(d, y)
        for i, (x, h, kind) in enumerate(who):
            top, legs, hair, dress = look[kind]
            hop = 1 if kind in ("boy", "girl") and (f // 6 + i) % 3 == 0 else 0
            _body(d, x, y - hop, h, top, legs, hair, dress, (2 + f // 5 % 2) if i == 0 and f % 50 < 30 else 0, dress)
    return go


def _heart(d, y, f):
    k = 1 + .22 * max(0, math.sin(f * .3)) ** 3
    for x in range(-10, 11):
        for j in range(-8, 9):
            u, v = x / (6.6 * k), -(j - .5) / (6.2 * k)
            if (u * u + v * v - 1) ** 3 - u * u * v ** 3 <= 0:
                d.point([(32 + x, y + 8 + j)], fill=(255, 150, 160) if x in (-4, -3) and j in (-4, -3) else (232, 40, 70))


def _daylight(k0, k1):
    """A sun or moon over a hill, from height k0 to k1."""
    def go(d, y, f):
        k = k0 + (k1 - k0) * S.ease(f / 60)
        for i in range(16):
            d.line([0, y + i, 63, y + i], fill=A.mix(A.mix((60, 40, 100), (240, 140, 70), i / 15), A.mix((50, 130, 214), (150, 206, 244), i / 15), k))
        A.sun(d, 32, round(y + 15 - 10 * k), 4, f)
        for x in range(64):
            d.line([x, y + 15 - round(3 * math.sin(math.pi * x / 63)), x, y + 15], fill=(44, 120, 64))
    return go


def _night(d, y, f):
    d.rectangle([0, y, 63, y + 15], fill=(8, 10, 34))
    _moon(d, y, f)
    for x in range(64):
        d.line([x, y + 15 - round(2 * math.sin(math.pi * x / 63)), x, y + 15], fill=(18, 34, 44))


def _calendar(which):
    """Three calendar pages; yesterday, today or tomorrow is the lit one."""
    def go(d, y, f):
        for i in range(3):
            on, x = i == which, 12 + i * 15
            up = 1 if on and f % 24 < 12 else 0
            c = CREAM if on else (70, 72, 84)
            d.rectangle([x, y + 3 - up, x + 10, y + 14 - up], fill=c)
            d.rectangle([x, y + 3 - up, x + 10, y + 5 - up], fill=(224, 60, 60) if on else (96, 54, 60))
            for q in range(6):
                d.point([(x + 2 + q % 3 * 3, y + 8 + q // 3 * 3 - up)], fill=(90, 90, 100) if on else (40, 42, 50))
            if on:
                d.rectangle([x + 4, y + 7 - up, x + 6, y + 9 - up], fill=(224, 60, 60))
    return go


def _clock(fast):
    def go(d, y, f):
        d.ellipse([24, y, 39, y + 15], fill=CREAM, outline=(200, 160, 70))
        for i in range(12):
            a = i * math.pi / 6
            d.point([(round(31.5 + math.sin(a) * 6), round(y + 7.5 - math.cos(a) * 6))], fill=(140, 136, 130))
        a, b = (f * .16, f * .16 / 12 + 1) if fast else (0, 0)
        d.line([31.5, y + 7.5, 31.5 + math.sin(a) * 5, y + 7.5 - math.cos(a) * 5], fill=INK)
        d.line([31.5, y + 7.5, 31.5 + math.sin(b) * 3, y + 7.5 - math.cos(b) * 3], fill=(220, 50, 50))
        if not fast and f % 20 < 12:                             # now: the alarm is going
            for s in (-1, 1):
                d.arc([31.5 + s * 12 - 3, y + 3, 31.5 + s * 12 + 3, y + 12], 300 if s > 0 else 120, 60 if s > 0 else 240, fill=(255, 210, 80))
    return go


def _note(d, x, y, c):
    d.ellipse([x, y + 5, x + 3, y + 7], fill=c)
    d.line([x + 3, y, x + 3, y + 6], fill=c)
    d.line([x + 3, y, x + 6, y + 2], fill=c)


def _music(d, y, f):
    for i in range(5):
        d.line([4, y + 2 + i * 3, 59, y + 2 + i * 3], fill=(60, 64, 80))
    for i, (x, q, c) in enumerate(((6, 5, (120, 220, 255)), (20, 2, (255, 200, 90)), (34, 6, (250, 120, 170)), (48, 1, (140, 240, 150)))):
        _note(d, x, y + q + round(math.sin(f * .2 + i * 1.4) * 1.2), c)


def _song(d, y, f):
    _people((22, 14, "woman"))(d, y, 40)
    d.rectangle([22, y + 3, 23, y + (3 if f % 12 < 6 else 4)], fill=(150, 30, 40))
    for i in range(3):
        q = (f * .5 + i * 11) % 33
        _note(d, round(28 + q), round(y + 6 - q * .16 + math.sin(q * .4) * 1.4), A.mix((255, 210, 90), (40, 30, 20), q / 33))


def _dance(d, y, f):
    _ground(d, y)
    b = f // 7 % 2
    _body(d, 25 + b, y - b, 13, (60, 110, 190), (50, 54, 70), (70, 46, 34), False, 4)
    _body(d, 37 - b, y - (1 - b), 13, (220, 70, 90), None, (120, 66, 34), True, 4, True)


def _welcome(d, y, f):
    _door(d, y, 52)
    _body(d, 34, y, 12, (60, 160, 90), (50, 54, 70), (170, 80, 40), False, 2 + f // 5 % 2)


def _cheers(d, y, f):
    k = max(0, math.sin(f * .16))
    for s in (-1, 1):
        x = 31.5 + s * (5 + 5 * (1 - k))
        d.rectangle([x - 4, y + 4, x + 4, y + 15], fill=(48, 26, 20))
        d.rectangle([x - 4, y + 2, x + 4, y + 5], fill=(250, 240, 214))
        d.line([x - 3, y + 7, x - 3, y + 13], fill=(110, 70, 50))
    if k > .85:
        for i in range(5):
            d.point([(29 + i * 1.4, y + (i * 3) % 4 - 1)], fill=(255, 240, 200))


def _goodbye(d, y, f):
    _ground(d, y)
    _body(d, round(26 + f * .12), y, 13, (60, 110, 190), (50, 54, 70), (70, 46, 34), False, 2 + f // 4 % 3)


def _colour(c):
    """A roller painting the wall."""
    def go(d, y, f):
        x = round(63 * S.ease(f / 44))
        d.rectangle([0, y + 2, x, y + 13], fill=c)
        for i in range(0, x, 5):
            q = (i * 7) % 4
            d.line([i, y + 13, i, y + 13 + q // 2], fill=c)
        if x < 62:
            d.rectangle([x - 1, y + 1, x + 2, y + 14], fill=A.mix(c, (255, 255, 255), .35), outline=(120, 124, 136))
            d.line([x + 3, y + 8, x + 8, y + 8], fill=(170, 176, 188))
        else:
            q = (f * 1.2) % 90 - 10
            d.line([q, y + 3, q - 6, y + 12], fill=A.mix(c, (255, 255, 255), .3 if sum(c) < 600 else 0))
    return go


PICTURES = {
    "dog": _beast((190, 130, 76), "flop"), "cat": _beast((120, 124, 138), "point", tail="up"),
    "horse": _beast((140, 84, 50), "point", long=True), "cow": _beast((240, 238, 232), "horn", spots=(40, 36, 40)),
    "sheep": _beast((244, 242, 236), "flop", head=(60, 54, 58), fluffy=True, tail="curl"), "pig": _beast((244, 160, 170), "point", tail="curl"),
    "bird": _bird, "fish": _fish, "water": _drop, "milk": _glass((248, 248, 244)), "bread": _bread, "tea": _cup((170, 96, 40)),
    "coffee": _cup((70, 42, 26)), "book": _book, "school": _school, "work": _work, "house": _home, "door": _door, "road": _road,
    "town": _town, "city": _city, "sun": _sun, "moon": _moon, "star": _star, "sky": _sky, "mountain": _mountain, "river": _river,
    "sea": _waves((30, 110, 190), "boat"), "lake": _lake, "tree": _tree, "flower": _flower, "leaf": _leaf,
    "friend": _people((27, 13, "man"), (36, 13, "woman")), "mother": _people((27, 14, "woman"), (36, 9, "boy")),
    "father": _people((27, 14, "man"), (36, 9, "girl")), "sister": _people((27, 12, "girl"), (36, 10, "boy")),
    "brother": _people((27, 12, "boy"), (36, 10, "girl")), "child": _people((31, 9, "boy")), "man": _people((31, 14, "man")),
    "woman": _people((31, 14, "woman")), "love": _heart, "day": _daylight(1, 1), "night": _night, "morning": _daylight(0, .8),
    "today": _calendar(1), "tomorrow": _calendar(2), "yesterday": _calendar(0), "now": _clock(False), "time": _clock(True),
    "music": _music, "song": _song, "dance": _dance, "welcome": _welcome, "cheers": _cheers, "goodbye": _goodbye,
    "red": _colour((224, 44, 48)), "blue": _colour((44, 104, 230)), "green": _colour((40, 170, 76)), "yellow": _colour((250, 214, 50)),
    "black": _colour((46, 46, 52)), "white": _colour((246, 248, 252)),
}


def draw(name):
    return PICTURES.get(name)
