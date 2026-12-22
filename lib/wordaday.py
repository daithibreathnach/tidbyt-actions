#!/usr/bin/env python3
"""
Shared "word of the day" renderer (irishword, spanishword).

Each app passes a bundled list of (word, english) pairs; this picks one per
8-hour slot deterministically from the date+time (SLOTS_PER_DAY per day), so
every device shows the same word and it changes 3 times a day. No dictionary
API / key -- fully offline and NAS-free. Expand a list any time; the rotation
just gets longer before it repeats.
"""
import datetime
import os

from PIL import Image, ImageDraw

from . import tidbyt

try:
    from zoneinfo import ZoneInfo
    _PACIFIC = ZoneInfo("America/Los_Angeles")
except Exception:
    _PACIFIC = None

WHITE = (236, 240, 245)
DIM = (120, 130, 145)

SLOTS_PER_DAY = 3           # a new word every 8 hours (Pacific)
_SLOT_HOURS = 24 // SLOTS_PER_DAY


def _now():
    if _PACIFIC is not None:
        return datetime.datetime.now(_PACIFIC)
    return datetime.datetime.now()


def pick(words, now=None):
    """Deterministic word for the current 8-hour slot: SLOTS_PER_DAY per day."""
    now = now or _now()
    slot = now.toordinal() * SLOTS_PER_DAY + now.hour // _SLOT_HOURS
    return words[slot % len(words)]


def _fit_h(d, text, max_w, max_h, sizes):
    """Largest font (sizes descending) whose `text` fits both width and height."""
    for s in sizes:
        f = tidbyt.font(s)
        bb = d.textbbox((0, 0), text, font=f)
        if (bb[2] - bb[0]) <= max_w and (bb[3] - bb[1]) <= max_h:
            return f
    return tidbyt.font(sizes[-1])


def _place(d, text, font, y_top, band_h, color):
    """Center `text` horizontally and within the vertical band [y_top, +band_h)."""
    bb = d.textbbox((0, 0), text, font=font)
    x = (tidbyt.W - (bb[2] - bb[0])) // 2 - bb[0]
    y = y_top + (band_h - (bb[3] - bb[1])) // 2 - bb[1]
    d.text((x, y), text, font=font, fill=color)


def render(label, accent, word, english):
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((1, 0), label, font=tidbyt.font(7), fill=accent)
    wf = _fit_h(d, word, tidbyt.W - 2, 12, [16, 15, 14, 13, 12, 11, 10, 9])
    _place(d, word, wf, 9, 12, WHITE)             # word band y9..20
    ef = _fit_h(d, english, tidbyt.W - 2, 9, [10, 9, 8, 7, 6])
    _place(d, english, ef, 22, 10, DIM)           # english band y22..31
    return img


def run(installation_id, label, accent, words, log=print):
    word, english = pick(words)
    img = render(label, accent, word, english)
    log(f"{installation_id}: {word} = {english}")
    if os.environ.get("SAVE_PREVIEW"):
        img.save("preview.png")
    return tidbyt.push(img, installation_id, log=log)
