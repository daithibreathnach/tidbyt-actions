#!/usr/bin/env python3
"""
Oscar Wilde quote-of-the-day Tidbyt display -- slot `wilde`.

The curtain goes up, the quote is spoken a page at a time in the footlights, and Oscar takes
his bow with a green carnation in his buttonhole. The quote changes once a day by Pacific
date, so both houses show the same line. Built in: no API.
"""
import math
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import pixelfont as P, stage as S, tidbyt, weatherart as A  # noqa: E402

INSTALLATION_ID = "wilde"
PACIFIC = ZoneInfo("America/Los_Angeles")
CREAM, CARNATION = (250, 236, 196), (60, 214, 120)
VELVET = (150, 16, 32)

# Every line is in Wilde's own published work (checked 2026-12-26), short enough for a 64x32 panel.
QUOTES = [
    "To love oneself is the beginning of a life-long romance.",
    "I can resist everything except temptation.",
    "The truth is rarely pure and never simple.",
    "Experience is the name every one gives to their mistakes.",
    "I never travel without my diary.",
    "A little sincerity is a dangerous thing.",
    "Life is far too important a thing ever to talk seriously about it.",
    "Whatever is popular is wrong.",
    "One should always be a little improbable.",
    "This suspense is terrible. I hope it will last.",
    "Those whom the gods love grow young.",
    "If one tells the truth, one is sure, sooner or later, to be found out.",
    "Ambition is the last refuge of the failure.",
    "Friendship is far more tragic than love. It lasts longer.",
    "Moderation is a fatal thing.",
    "Hearts are made to be broken.",
    "Only the shallow know themselves.",
    "To live is the rarest thing in the world.",
    "Most people are other people.",
    "One should always be in love.",
    "Who, being loved, is poor?",
    "One can survive everything nowadays except death.",
    "Nothing can cure the soul but the senses.",
    "Nothing succeeds like excess.",
    "Consistency is the last refuge of the unimaginative.",
    "Every saint has a past and every sinner has a future.",
    "We are all in the gutter, but some of us are looking at the stars.",
    "The only way to get rid of a temptation is to yield to it.",
]


def _today():
    return datetime.now(PACIFIC).date()


def pick(day=None):
    day = day or _today()
    return QUOTES[day.toordinal() % len(QUOTES)]


def _curtain(d, gap, f):
    """Two velvet halves with `gap` pixels open between them."""
    for x in range(64):
        if abs(x - 31.5) >= gap / 2:
            fold = .5 + .5 * math.sin((x + (gap / 2 if x > 31 else -gap / 2)) * .9)
            d.line([x, 0, x, 31], fill=A.mix((70, 4, 14), VELVET, fold))
            d.point([(x, 30 - (x % 2))], fill=(226, 176, 60))
    if gap < 60:
        for x in range(64):
            d.line([x, 0, x, 1 + round(1.4 + 1.4 * math.cos(x * .39))], fill=(120, 10, 24))


def _stage(d, f):
    for y in range(32):                                          # footlights glowing from below
        d.line([0, y, 63, y], fill=A.mix((4, 2, 8), (54, 26, 18), max(0, y - 12) / 20))


def _oscar(d, x, y, f):
    """Head and shoulders, 22 x 27."""
    hair, face, coat = (74, 44, 30), (240, 202, 172), (40, 34, 58)
    d.ellipse([x + 3, y, x + 18, y + 14], fill=hair)
    d.rectangle([x + 3, y + 7, x + 5, y + 15], fill=hair)
    d.rectangle([x + 16, y + 7, x + 18, y + 15], fill=hair)
    d.ellipse([x + 6, y + 3, x + 15, y + 17], fill=face)
    d.polygon([(x + 6, y + 6), (x + 10, y + 2), (x + 15, y + 6), (x + 11, y + 4)], fill=hair)
    blink = f % 50 < 3
    for ex in (x + 8, x + 12):
        d.line([ex, y + 8, ex + 1, y + 8], fill=(150, 110, 90) if blink else (40, 40, 60))
        d.line([ex, y + 7, ex + 1, y + 7], fill=hair)
    d.line([x + 10, y + 9, x + 10, y + 11], fill=(214, 168, 140))
    d.line([x + 9, y + 14, x + 12, y + 14], fill=(196, 80, 84))
    d.point([(x + 13, y + 13)], fill=(196, 80, 84))              # half a smile
    d.polygon([(x, y + 27), (x + 2, y + 19), (x + 8, y + 17), (x + 13, y + 17), (x + 19, y + 19), (x + 21, y + 27)], fill=coat)
    d.polygon([(x + 8, y + 17), (x + 13, y + 17), (x + 10, y + 24)], fill=(236, 236, 240))
    d.polygon([(x + 8, y + 18), (x + 13, y + 20), (x + 13, y + 18), (x + 8, y + 20)], fill=(120, 60, 150))
    g = CARNATION if f % 16 < 11 else (170, 255, 200)
    d.point([(x + 16, y + 20), (x + 15, y + 21), (x + 16, y + 21), (x + 17, y + 21), (x + 16, y + 22), (x + 15, y + 20), (x + 17, y + 22)], fill=g)


def frames(quote):
    lines = S.wrap(quote, 62)
    pages = max(1, math.ceil(len(lines) / 4))                    # four lines a page, shared out evenly
    size, extra = divmod(len(lines), pages)
    groups, at = [], 0
    for i in range(pages):
        groups.append(lines[at:at + size + (i < extra)])
        at += size + (i < extra)
    talk = 184 - 16 - 34                                         # what the curtain and the bow leave
    share = [max(1, sum(map(len, g))) for g in groups]
    out = []
    for i, g in enumerate(groups):
        n = round(talk * (.35 / pages + .65 * share[i] / sum(share)))
        y0 = (32 - 8 * len(g)) // 2
        for f in range(n + (16 if i == 0 else 0)):
            img, d = S.canvas()
            _stage(d, f)
            t = f - (16 if i == 0 else 0)
            left = max(0, round(t * share[i] / max(1, n * .42)))
            for j, s in enumerate(g):
                x = (64 - P.prose_w(s)) // 2
                if left > 0:
                    P.prose(d, x, y0 + j * 8, s[:left], CREAM)
                left -= len(s)
            if i == 0 and f < 18:
                _curtain(d, 66 * S.ease(f / 17), f)
            out.append(img)
    for f in range(34):
        img, d = S.canvas()
        _stage(d, f)
        bow = round(1.5 * math.sin(math.pi * min(1, f / 14)))
        _oscar(d, 1, 5 + bow, f)
        P.prose(d, 27, 6, "Oscar", CREAM)
        P.prose(d, 27, 16, "Wilde", CARNATION)
        out.append(img)
    return out


def run_once(log=print):
    q = pick()
    log(f"wilde: {q}")
    return tidbyt.show(frames(q), INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
