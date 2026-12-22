#!/usr/bin/env python3
"""
Irish (Gaeilge) word of the day Tidbyt display -- slot `irishword`.

Rebuilds the legacy NAS app, NAS-free: a bundled list of common Irish words with
English meanings, one per day (see lib.wordaday). Add pairs freely. Fadas (a e i
o u with accents) render fine in the DejaVu font.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import wordaday  # noqa: E402

INSTALLATION_ID = "irishword"
LABEL = "GAEILGE"
ACCENT = (0, 175, 95)   # Irish green

WORDS = [
    ("madra", "dog"), ("cat", "cat"), ("capall", "horse"), ("bó", "cow"),
    ("caora", "sheep"), ("muc", "pig"), ("éan", "bird"), ("iasc", "fish"),
    ("uisce", "water"), ("bainne", "milk"), ("arán", "bread"), ("tae", "tea"),
    ("leabhar", "book"), ("scoil", "school"), ("obair", "work"), ("teach", "house"),
    ("doras", "door"), ("bóthar", "road"), ("baile", "town"), ("cathair", "city"),
    ("grian", "sun"), ("gealach", "moon"), ("réalta", "star"), ("spéir", "sky"),
    ("sliabh", "mountain"), ("abhainn", "river"), ("farraige", "sea"),
    ("loch", "lake"), ("crann", "tree"), ("bláth", "flower"), ("duilleog", "leaf"),
    ("cara", "friend"), ("máthair", "mother"), ("athair", "father"),
    ("deirfiúr", "sister"), ("deartháir", "brother"), ("páiste", "child"),
    ("fear", "man"), ("bean", "woman"), ("grá", "love"),
    ("lá", "day"), ("oíche", "night"), ("maidin", "morning"), ("inniu", "today"),
    ("amárach", "tomorrow"), ("inné", "yesterday"), ("anois", "now"),
    ("ceol", "music"), ("amhrán", "song"), ("damhsa", "dance"),
    ("fáilte", "welcome"), ("sláinte", "cheers"), ("slán", "goodbye"),
    ("dearg", "red"), ("gorm", "blue"), ("glas", "green"), ("buí", "yellow"),
    ("dubh", "black"), ("bán", "white"),
]


def run_once(log=print):
    return wordaday.run(INSTALLATION_ID, LABEL, ACCENT, WORDS, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
