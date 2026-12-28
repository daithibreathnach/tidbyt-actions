"""
Shared "word of the day" card (irishword, spanishword), played as a tiny quiz: the word
spells itself out over its country's flag, a "?" gives you a moment to guess, then a moving
picture and the English appear.

Each app passes a bundled list of (word, english) pairs; this picks one per 8-hour slot from
the date and time (SLOTS_PER_DAY per day), so both houses show the same word and it changes
3 times a day. Fully offline. Add pairs any time; give new ones a picture in lib/pictures.py
(without one, the English just gets the space).
"""
import datetime
import math
from zoneinfo import ZoneInfo

from lib import pictures, pixelfont as P, stage as S, tidbyt, weatherart as A

_PACIFIC = ZoneInfo("America/Los_Angeles")
SLOTS_PER_DAY = 3           # a new word every 8 hours (Pacific)
_SLOT_HOURS = 24 // SLOTS_PER_DAY


def pick(words, now=None):
    """Deterministic word for the current 8-hour slot: SLOTS_PER_DAY per day.

    The lists are grouped by theme (animals, family, colours...), so step through them in big
    hops rather than in order. A hop sharing no factor with the length still visits every word
    once before any repeats; about 0.618 of the list keeps each theme well spread out.
    """
    now = now or datetime.datetime.now(_PACIFIC)
    n = len(words)
    hop = next(h for h in range(max(1, round(n * .618)), n + 2) if math.gcd(h, n) == 1)
    slot = now.toordinal() * SLOTS_PER_DAY + now.hour // _SLOT_HOURS
    return words[slot * hop % n]


def _flag(d, y, h, flag, f):
    """A flag rippling across the full width. flag = ("|" or "-", [(colour, share)])."""
    way, bands = flag
    for x in range(64):
        ripple = math.sin(x * .2 - f * .16)
        for j in range(h):
            q = (x / 64) if way == "|" else j / h
            at = 0
            for col, share in bands:
                at += share
                if q < at:
                    break
            yy = y + j + round(ripple * .8)
            d.point([(x, yy)], fill=A.mix(col, (0, 0, 0), .22 - .2 * ripple))


def scene_quiz(label, accent, flag, word, n=64):
    out = []
    for f in range(n):
        img, d = S.canvas()
        _flag(d, 25, 6, flag, f)
        P.prose(d, 1, 0, label, accent)
        _spell(d, word, f // 2)
        if f > 24 and f % 14 < 9:
            P.prose(d, 58, 0, "?", (255, 224, 90))
        out.append(img)
    return out


def _spell(d, word, k):
    """The first k letters, sitting where they will be in the finished word."""
    w = P.prose_w(word)
    wide = w * 2 <= 62
    if k:
        S.tall(d, (64 - w * (2 if wide else 1)) // 2, 8, word[:k], S.WHITE, wide)


def scene_answer(accent, word, english, n=112):
    pic, out = pictures.draw(english), []
    for f in range(n):
        img, d = S.canvas()
        if pic:
            pic(d, 8, f)
            d.rectangle([0, 0, 63, 7], fill=(0, 0, 0))
            d.rectangle([0, 24, 63, 31], fill=(0, 0, 0))
            S.prose_c(d, 0, word, S.WHITE)
            S.prose_c(d, 24, english, accent)
        else:
            S.prose_c(d, 1, word, S.WHITE)
            S.tall_c(d, 12, english, accent)
        out.append(img)
    return out


def frames(label, accent, flag, word, english):
    return S.join(scene_quiz(label, accent, flag, word), scene_answer(accent, word, english))


def run(installation_id, label, accent, flag, words, log=print):
    word, english = pick(words)
    log(f"{installation_id}: {word} = {english}")
    return tidbyt.show(frames(label, accent, flag, word, english), installation_id, log=log)
