#!/usr/bin/env python3
"""
Oscar Wilde quote-of-the-day Tidbyt display -- slot `wilde`.

Shows one accurate Wilde epigram in a large font, scrolling UP the 64x32 display,
with a "-- WILDE" in green-carnation green at the end. The quote rotates once a day
by Pacific date, so both houses show the same line. No API / HA / tailnet.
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


SIZE = 11          # large, readable quote font
HOLD = 7           # frames to pause at top and bottom
FRAME_MS = 110     # per-frame duration


def frames(quote):
    """A list of 64x32 frames that scroll the quote (large font) up the panel."""
    f = tidbyt.font(SIZE)
    af = tidbyt.font(7)
    lh = SIZE + 3

    measure = ImageDraw.Draw(Image.new("RGB", (tidbyt.W, tidbyt.H)))
    lines = _wrap(measure, quote, f, tidbyt.W - 2)

    top_pad, gap, author_h, bot_pad = 3, 5, 10, 3
    tall_h = max(tidbyt.H, top_pad + len(lines) * lh + gap + author_h + bot_pad)
    tall = Image.new("RGB", (tidbyt.W, tall_h), (0, 0, 0))
    d = ImageDraw.Draw(tall)

    y = top_pad
    for l in lines:
        w = d.textlength(l, font=f)
        d.text(((tidbyt.W - w) // 2, y), l, font=f, fill=QUOTE)
        y += lh
    y += gap
    aw = d.textlength(AUTHOR, font=af)
    d.text((tidbyt.W - 1 - aw, y), AUTHOR, font=af, fill=GREEN)

    max_off = tall_h - tidbyt.H
    if max_off <= 0:
        return [tall.crop((0, 0, tidbyt.W, tidbyt.H))]

    out = [tall.crop((0, 0, tidbyt.W, tidbyt.H))] * HOLD
    off = 0
    while off < max_off:
        off = min(off + 1, max_off)
        out.append(tall.crop((0, off, tidbyt.W, off + tidbyt.H)))
    out += [tall.crop((0, max_off, tidbyt.W, max_off + tidbyt.H))] * HOLD
    return out


def run_once(log=print):
    q = pick()
    log(f"wilde: {q}")
    fr = frames(q)
    if os.environ.get("SAVE_PREVIEW"):
        for i, im in enumerate(fr):
            im.save(f"frame_{i:03d}.png")
    return tidbyt.push_frames(fr, INSTALLATION_ID, frame_ms=FRAME_MS, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
