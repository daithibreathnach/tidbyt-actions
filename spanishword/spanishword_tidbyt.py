#!/usr/bin/env python3
"""
Spanish (Español) word of the day Tidbyt display -- slot `spanishword`.

A bundled list of common Spanish words with English meanings, a new one every 8 hours, shown
as a little picture quiz over the flag (see lib.wordaday). Add pairs freely.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import wordaday  # noqa: E402

INSTALLATION_ID = "spanishword"
LABEL = "Español"
ACCENT = (255, 176, 60)
FLAG = ("-", [((198, 11, 30), 1 / 4), ((255, 196, 0), 1 / 2), ((198, 11, 30), 1)])

WORDS = [
    ("perro", "dog"), ("gato", "cat"), ("caballo", "horse"), ("vaca", "cow"),
    ("oveja", "sheep"), ("cerdo", "pig"), ("pájaro", "bird"), ("pez", "fish"),
    ("agua", "water"), ("leche", "milk"), ("pan", "bread"), ("café", "coffee"),
    ("libro", "book"), ("escuela", "school"), ("trabajo", "work"), ("casa", "house"),
    ("puerta", "door"), ("camino", "road"), ("pueblo", "town"), ("ciudad", "city"),
    ("sol", "sun"), ("luna", "moon"), ("estrella", "star"), ("cielo", "sky"),
    ("montaña", "mountain"), ("río", "river"), ("mar", "sea"), ("lago", "lake"),
    ("árbol", "tree"), ("flor", "flower"), ("hoja", "leaf"),
    ("amigo", "friend"), ("madre", "mother"), ("padre", "father"),
    ("hermana", "sister"), ("hermano", "brother"), ("niño", "child"),
    ("hombre", "man"), ("mujer", "woman"), ("amor", "love"),
    ("día", "day"), ("noche", "night"), ("mañana", "morning"), ("hoy", "today"),
    ("ayer", "yesterday"), ("ahora", "now"), ("tiempo", "time"),
    ("música", "music"), ("canción", "song"), ("baile", "dance"),
    ("bienvenido", "welcome"), ("salud", "cheers"), ("adiós", "goodbye"),
    ("rojo", "red"), ("azul", "blue"), ("verde", "green"), ("amarillo", "yellow"),
    ("negro", "black"), ("blanco", "white"),
]


def run_once(log=print):
    return wordaday.run(INSTALLATION_ID, LABEL, ACCENT, FLAG, WORDS, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
