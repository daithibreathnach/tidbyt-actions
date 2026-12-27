"""
Small animation kit shared by the cards: canvas, easing, slides between scenes, charts.
Every scene is a plain list of 64x32 frames, FRAME_MS each; keep a whole card under ~9.4 s.
"""
from PIL import Image, ImageDraw

from lib import pixelfont as P
from lib.weatherart import mix

W, H = 64, 32
FRAME_MS = 50
WHITE, DIM = (236, 240, 245), (130, 140, 158)
GREEN, RED, AMBER = (60, 220, 120), (255, 74, 78), (250, 176, 48)


def canvas(bg=(0, 0, 0)):
    img = Image.new("RGB", (W, H), bg)
    return img, ImageDraw.Draw(img)


def ease(k):
    k = max(0.0, min(1.0, k))
    return k * k * (3 - 2 * k)


def text_c(d, y, s, col, x0=0, x1=W):
    P.text(d, x0 + (x1 - x0 - len(s) * 6 + 1) // 2, y, s, col)


def text_r(d, y, s, col, right=W - 1):
    P.text(d, right - len(s) * 6 + 2, y, s, col)


def prose_c(d, y, s, col, x0=0, x1=W):
    P.prose(d, x0 + (x1 - x0 - P.prose_w(s)) // 2, y, s, col)


def prose_r(d, y, s, col, right=W - 1):
    P.prose(d, right - P.prose_w(s) + 1, y, s, col)


def outlined(d, x, y, s, col, edge=(0, 0, 0), draw=P.prose):
    """Text with a dark edge, readable over a picture."""
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if dx or dy:
                draw(d, x + dx, y + dy, s, edge)
    draw(d, x, y, s, col)


def arrow(d, x, y, up, col):
    """5 x 3 up or down arrow."""
    for i in range(3):
        j = i if up else 2 - i
        d.line([x + 2 - j, y + i, x + 2 + j, y + i], fill=col)


def wrap(s, width):
    """Words onto lines no wider than `width` in prose()."""
    lines, words = [], []
    for w in P.plain(s).split():
        while P.prose_w(w) > W:                                  # wider than the screen: hyphenate
            i = max((i for i in range(2, len(w) - 4) if P.prose_w(w[:i] + "-") <= width), default=len(w))
            words.append(w[:i] + "-" if i < len(w) else w)
            w = w[i:]
        words.append(w)
    for w in filter(None, words):
        if lines and P.prose_w(lines[-1] + " " + w) <= width:
            lines[-1] += " " + w
        else:
            lines.append(w)
    return lines


def join(*scenes, n=6):
    """Scenes one after another, each pushed on from the right."""
    out = []
    for s in scenes:
        if not s:
            continue
        if out:
            a, b = out[-1], s[0]
            for i in range(1, n + 1):
                x = round(W * ease(i / (n + 1)))
                img = Image.new("RGB", (W, H))
                img.paste(a, (-x, 0))
                img.paste(b, (W - x, 0))
                out.append(img)
        out += s
    return out


def plot(d, vals, box, k, col, f, level=None):
    """A filled line chart drawn left to right (k = 0..1) with a glowing tip. `level` = dotted line."""
    x0, y0, x1, y1 = box
    lo, hi = min(vals + ([level] if level is not None else [])), max(vals + ([level] if level is not None else []))
    span = (hi - lo) or 1
    ypos = lambda v: round(y1 - 1 - (v - lo) / span * (y1 - y0 - 1))
    if level is not None:
        for x in range(x0, x1 + 1, 3):
            d.point([(x, ypos(level))], fill=(120, 128, 145))
    last = None
    for x in range(x0, x0 + round((x1 - x0) * k) + 1):
        q = (x - x0) / max(1, x1 - x0) * (len(vals) - 1)
        i = min(int(q), len(vals) - 2) if len(vals) > 1 else 0
        v = vals[i] + (vals[min(i + 1, len(vals) - 1)] - vals[i]) * (q - i)
        y = ypos(v)
        for yy in range(y + 1, y1 + 1):
            d.point([(x, yy)], fill=mix(col, (0, 0, 0), .72 + .2 * (yy - y) / (y1 - y0 + 1)))
        d.line([x, y if last is None else last + (last < y) - (last > y), x, y], fill=col)
        last = y
    if last is not None:
        x = x0 + round((x1 - x0) * k)
        if f % 16 < 8:
            d.point([(x - 1, last), (x + 1, last), (x, last - 1), (x, last + 1)], fill=mix(col, (255, 255, 255), .3))
        d.point([(x, last)], fill=(255, 255, 255))


def sun_light(elevation):
    """Home Assistant's sun elevation -> 0 night, .3 sunset, 1 day (what weatherart.sky wants)."""
    if elevation is None:
        return .6
    return max(0, .3 + elevation / 8 * .3) if elevation < 0 else min(1, .3 + elevation / 25 * .7)


def padlock(d, x, y, shut, col):
    """7 x 8 padlock."""
    d.rectangle([x, y + 3, x + 6, y + 7], fill=col)
    d.point([(x + 3, y + 5)], fill=(20, 20, 24))
    q = 0 if shut else 3
    d.line([x + 1 + q, y, x + 5 + q, y], fill=col)
    d.line([x + 1 + q, y, x + 1 + q, y + 3], fill=col)
    d.line([x + 5 + q, y, x + 5 + q, y + (2 if shut else 1)], fill=col)


def person(d, x, y, col):
    """5 x 8 standing figure."""
    d.rectangle([x + 1, y, x + 3, y + 1], fill=col)
    d.line([x, y + 3, x + 4, y + 3], fill=col)
    d.rectangle([x + 1, y + 3, x + 3, y + 5], fill=col)
    d.line([x + 1, y + 6, x + 1, y + 7], fill=col)
    d.line([x + 3, y + 6, x + 3, y + 7], fill=col)


def tall(d, x, y, s, col, wide=False, edge=None):
    """prose() drawn double height, or double both ways when `wide`. 14 px tall plus descenders."""
    w = P.prose_w(s)
    mask = Image.new("1", (max(1, w), 8))
    P.prose(ImageDraw.Draw(mask), 0, 0, s, 1)
    mask = mask.resize((w * (2 if wide else 1), 16), 0)
    if edge is not None:
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1), (-1, 1), (1, -1)):
            d.bitmap((x + dx, y + dy), mask, fill=edge)
    d.bitmap((x, y), mask, fill=col)


def tall_c(d, y, s, col, x0=0, x1=W, edge=None):
    """Centred tall text, double width as well when it fits."""
    w = P.prose_w(s)
    wide = w * 2 <= x1 - x0 - 2
    tall(d, x0 + (x1 - x0 - w * (2 if wide else 1)) // 2, y, s, col, wide, edge)
