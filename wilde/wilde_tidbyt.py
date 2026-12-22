#!/usr/bin/env python3
"""
Oscar Wilde quote-of-the-day Tidbyt display -- slot `wilde`.

Shows one accurate Wilde epigram, word-wrapped and auto-sized to the 64x32
display, with a small "-- WILDE" in green-carnation green. The quote rotates once
a day by Pacific date, so both houses show the same line. No API / HA / tailnet.
"""
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402

INSTALLATION_ID = "wilde"
PACIFIC = ZoneInfo("America/Los_Angeles")

QUOTE = (236, 220, 165)        # warm cream
GREEN = (0, 175, 95)           # the green carnation
AUTHOR = "\u2014 WILDE"

# Accurate Wilde epigrams, kept short enough to read on a 64x32 panel.
QUOTES = [
    "Be yourself; everyone else is already taken.",
    "I can resist everything except temptation.",
    "The truth is rarely pure and never simple.",
    "Experience is simply the name we give our mistakes.",
    "I have nothing to declare except my genius.",
    "A little sincerity is a dangerous thing.",
    "Life is far too important to be taken seriously.",
    "Everything popular is wrong.",
    "Work is the curse of the drinking classes.",
    "The suspense is terrible. I hope it will last.",
    "I am not young enough to know everything.",
    "No good deed goes unpunished.",
    "Ambition is the last refuge of the failure.",
    "True friends stab you in the front.",
    "Illusion is the first of all pleasures.",
    "The heart was made to be broken.",
    "Patriotism is the virtue of the vicious.",
    "To live is the rarest thing in the world.",
    "Quotation is a serviceable substitute for wit.",
    "One should always be in love.",
    "Who, being loved, is poor?",
    "Genius is born, not paid.",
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


def _wrap(d, text, f, max_w):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if not cur or d.textlength(t, font=f) <= max_w:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def render(quote):
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    af = tidbyt.font(6)
    ah = 8  # author strip height

    # Largest font whose wrapped quote + author strip fits the panel.
    chosen = None
    for sz in (11, 10, 9, 8, 7, 6):
        f = tidbyt.font(sz)
        lines = _wrap(d, quote, f, tidbyt.W - 2)
        if any(d.textlength(l, font=f) > tidbyt.W - 2 for l in lines):
            continue  # an unbreakable word still overflows at this size
        lh = sz + 2
        if len(lines) * lh <= tidbyt.H - ah:
            chosen = (f, lines, lh)
            break
    if chosen is None:  # very long: smallest font, drop author, allow tight fit
        f = tidbyt.font(6)
        lines = _wrap(d, quote, f, tidbyt.W - 2)
        chosen = (f, lines, 7)
        ah = 0

    f, lines, lh = chosen
    block = len(lines) * lh
    y = max(0, (tidbyt.H - ah - block) // 2)
    for l in lines:
        w = d.textlength(l, font=f)
        d.text(((tidbyt.W - w) // 2, y), l, font=f, fill=QUOTE)
        y += lh
    if ah:
        aw = d.textlength(AUTHOR, font=af)
        d.text((tidbyt.W - 1 - aw, tidbyt.H - 7), AUTHOR, font=af, fill=GREEN)
    return img


def run_once(log=print):
    q = pick()
    log(f"wilde: {q}")
    img = render(q)
    if os.environ.get("SAVE_PREVIEW"):
        img.save("preview.png")
    return tidbyt.push(img, INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
