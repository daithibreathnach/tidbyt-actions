#!/usr/bin/env python3
"""
Irish (Gaeilge) word of the day Tidbyt display -- slot `irishword`.

A bundled list of common Irish words with English meanings, a new one every 8 hours, shown as
a little picture quiz over the tricolour (see lib.wordaday). Add pairs freely.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import wordaday  # noqa: E402

INSTALLATION_ID = "irishword"
LABEL = "Gaeilge"
ACCENT = (70, 220, 130)
FLAG = ("|", [((22, 155, 98), 1 / 3), ((250, 250, 250), 1 / 3), ((255, 136, 62), 1)])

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
    return wordaday.run(INSTALLATION_ID, LABEL, ACCENT, FLAG, WORDS, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
