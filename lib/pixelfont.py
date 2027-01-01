"""
Pixel fonts drawn dot by dot, so text is crisp and identical on every machine.

  text(d, x, y, "ABC", colour)         7 px tall, 6 px per character
  small(d, x, y, "12cm", colour)       5 px tall, digits and a few symbols
  prose(d, x, y, "Gardaí", colour)     7 px tall, letters only as wide as they need, with fadas
"""
import unicodedata

# Classic 5x7 character set, codes 32-126, five column bytes each (low bit at the top).
FONT = bytes.fromhex(
    "0000000000" "00005F0000" "0007000700" "147F147F14" "242A7F2A12" "2313086462" "3649562050" "0008070300"
    "001C224100" "0041221C00" "2A1C7F1C2A" "08083E0808" "0080703000" "0808080808" "0000606000" "2010080402"
    "3E5149453E" "00427F4000" "7249494946" "2141494D33" "1814127F10" "2745454539" "3C4A494931" "4121110907"
    "3649494936" "464949291E" "0000140000" "0040340000" "0008142241" "1414141414" "0041221408" "0201590906"
    "3E415D594E" "7C1211127C" "7F49494936" "3E41414122" "7F4141413E" "7F49494941" "7F09090901" "3E41415173"
    "7F0808087F" "00417F4100" "2040413F01" "7F08142241" "7F40404040" "7F021C027F" "7F0408107F" "3E4141413E"
    "7F09090906" "3E4151215E" "7F09192946" "2649494932" "03017F0103" "3F4040403F" "1F2040201F" "3F4038403F"
    "6314081463" "0304780403" "6159494D43" "007F414141" "0204081020" "004141417F" "0402010204" "4040404040"
    "0003070800" "2054547840" "7F28444438" "3844444428" "384444287F" "3854545418" "00087E0902" "18A4A49C78"
    "7F08040478" "00447D4000" "2040403D00" "7F10284400" "00417F4000" "7C04780478" "7C08040478" "3844444438"
    "FC18242418" "18242418FC" "7C08040408" "4854545424" "04043F4424" "3C4040207C" "1C2040201C" "3C4030403C"
    "4428102844" "4C9090907C" "4464544C44" "0008364100" "0000770000" "0041360800" "0201020402")


def text(d, x, y, s, col):
    for ch in s:
        o = (ord(ch) - 32) * 5
        d.point([(x + i, y + j) for i in range(5) for j in range(8) if FONT[o + i] >> j & 1], fill=col)
        x += 6


def big(d, x, y, s, col, edge=(0, 0, 0)):
    """Double size: 14 px tall, 12 px per character, with a dark edge so it reads over a picture."""
    dots = [(x + n * 12 + i * 2, y + j * 2) for n, ch in enumerate(s) for i in range(5) for j in range(8)
            if FONT[(ord(ch) - 32) * 5 + i] >> j & 1]
    for px, py in dots:
        d.rectangle([px - 1, py - 1, px + 2, py + 2], fill=edge)
    for px, py in dots:
        d.rectangle([px, py, px + 1, py + 1], fill=col)


def degree(d, x, y, col):
    """A 3 px degree ring."""
    d.point([(x + 1, y), (x, y + 1), (x + 2, y + 1), (x + 1, y + 2)], fill=col)


_SMALL = {
    "0": "111 101 101 101 111", "1": "010 110 010 010 111", "2": "111 001 111 100 111",
    "3": "111 001 111 001 111", "4": "101 101 111 001 001", "5": "111 100 111 001 111",
    "6": "111 100 111 101 111", "7": "111 001 001 010 010", "8": "111 101 111 101 111",
    "9": "111 101 111 001 111", "-": "00 00 11 00 00", "+": "000 010 111 010 000",
    ".": "0 0 0 0 1", "%": "101 001 010 100 101", " ": "0 0 0 0 0",
    "c": "000 111 100 100 111", "m": "00000 11111 10101 10101 10101",
    ":": "0 1 0 1 0", "a": "000 011 101 101 011", "p": "000 110 101 110 100", "h": "100 100 110 101 101",
    "v": "00000 11111 01110 00100 00000", "^": "00000 00100 01110 11111 00000",   # down / up arrows
}


def small_w(s):
    return sum(len(_SMALL[c].split()[0]) + 1 for c in s) - 1


def small(d, x, y, s, col):
    for c in s:
        rows = _SMALL[c].split()
        d.point([(x + i, y + j) for j, r in enumerate(rows) for i, p in enumerate(r) if p == "1"], fill=col)
        x += len(rows[0]) + 1


# --- running text: proportional, with fadas -------------------------------------
_PLAIN = {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-", "\u2026": "...", "\u00a0": " "}
_EXTRA = {"\u20ac": "00111 01000 11110 01000 11110 01000 00111", "\u00a3": "00110 01001 01000 11100 01000 01000 11111"}
_ACCENTS = {"\u0301": [(3, 0), (2, 1)], "\u0300": [(1, 0), (2, 1)], "\u0308": [(1, 0), (3, 0)], "\u0302": [(2, 0), (1, 1), (3, 1)], "\u0303": [(1, 1), (2, 0), (3, 1)]}


def _glyph(ch):
    """[(x, y)] dots of one character, starting at column 0, and its width."""
    if ch == " ":
        return [], 2
    if ch in _EXTRA:
        dots = [(i, j) for j, r in enumerate(_EXTRA[ch].split()) for i, p in enumerate(r) if p == "1"]
    else:
        base, *marks = unicodedata.normalize("NFKD", ch)
        if not " " < base <= "~":
            return [], -1
        o = (ord(base) - 32) * 5
        dots = [(i, j) for i in range(5) for j in range(8) if FONT[o + i] >> j & 1]
        mark = next((_ACCENTS[m] for m in marks if m in _ACCENTS), None)
        if mark:
            if base.isupper():                                   # squeeze a capital to fit its accent
                keep = {0: 2, 2: 3, 3: 4, 4: 5, 6: 6}
                dots = [(i, keep[j]) for i, j in dots if j in keep]
                mark = [(4, 0), (3, 0), (2, 1)] if mark[0] == (3, 0) else mark
            elif base == "i":
                dots = [(i, j) for i, j in dots if j > 1]        # the accent replaces the dot
                mark = [(4, 0), (3, 1)] if mark[0] == (3, 0) else mark
            dots = dots + mark
    left = min(i for i, _ in dots)
    return [(i - left, j) for i, j in dots], max(i for i, _ in dots) - left + 1


def plain(s):
    """Curly quotes and dashes made simple; letters with accents left alone."""
    return " ".join("".join(_PLAIN.get(c, c) for c in s).split())


def prose_w(s):
    return sum(_glyph(c)[1] + 1 for c in s) - 1 if s else 0


def prose(d, x, y, s, col):
    for ch in s:
        dots, w = _glyph(ch)
        if dots:
            d.point([(x + i, y + j) for i, j in dots], fill=col)
        x += w + 1


# --- the same letters a dot slimmer, for words that only just miss -------------------
_SLIM = set("abcdeghnopqsuzABCDEFGHKLOPRSUZ")   # these read the same without their middle column


def slim_glyph(ch):
    dots, w = _glyph(ch)
    if w == 5 and unicodedata.normalize("NFKD", ch)[0] in _SLIM:
        dots, w = [(i - (i > 2), j) for i, j in dots if i != 2], 4
    return dots, w


def slim_w(s):
    return sum(slim_glyph(c)[1] + 1 for c in s) - 1 if s else 0


def slim(d, x, y, s, col):
    for ch in s:
        dots, w = slim_glyph(ch)
        if dots:
            d.point([(x + i, y + j) for i, j in dots], fill=col)
        x += w + 1
