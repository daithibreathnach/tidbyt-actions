#!/usr/bin/env python3
"""
Crew temperature -- slot `crewtemp`. Each display shows its own house.

The card opens on the last different outside temperature and the time it was last
that. A tiny crew with ladders swaps the bars until it reads the temperature now.
A bar that comes down is put back up where a new one is needed; spare bars are
carried off and missing ones are carried on.

Open-Meteo (free, no key). No Home Assistant or tailnet needed, and nothing is
stored between runs: the earlier reading comes from the same reply.

The idea is from SegmentCrew by Peter David Cupit (github.com/pcupit/SegmentCrew).
"""
import datetime as dt
import json
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import pixelfont as P, stage as S, tidbyt, web, weatherart as A  # noqa: E402

INSTALLATION_ID = "crewtemp"
FRAMES = 188                                 # 9.4 s
OPEN_F, CLEAR_F = 20, 152                    # crew walks on / has left by
FLOOR = 30                                   # row the crew's boots are on
MASKS = {"0": 63, "1": 6, "2": 91, "3": 79, "4": 102, "5": 109, "6": 125, "7": 7, "8": 127, "9": 111, "-": 64, " ": 0}
CELLS = (0, 10, 24)                          # left edge of the minus sign, tens and units
# Bars a-g: centre within a digit, and whether it stands upright.
BARS = ((5.5, 1, 0), (10, 5.5, 1), (10, 14.5, 1), (5.5, 19, 0), (1, 14.5, 1), (1, 5.5, 1), (5.5, 10, 0))
UNLIT, STEEL = (15, 20, 32), (74, 104, 134)
WARM, COLD = (255, 160, 60), (110, 175, 255)


# ---- the readings ----------------------------------------------------------------
def fetch():
    """label -> (temperature now, last different whole-degree reading or None, "HH:MM" it was last that)."""
    places = [(d[2], d[3], d[4]) for d in tidbyt.DEVICES]
    url = ("https://api.open-meteo.com/v1/forecast?latitude=" + ",".join(str(p[1]) for p in places)
           + "&longitude=" + ",".join(str(p[2]) for p in places)
           + "&current=temperature_2m&minutely_15=temperature_2m&past_minutely_15=96&forecast_minutely_15=1&timezone=auto")
    with web.urlopen(urllib.request.Request(url, headers={"User-Agent": "tidbyt-actions"}), timeout=20) as r:
        data = json.load(r)
    return {label: reading(p) for (label, *_), p in zip(places, data)}


def reading(p):
    now, at = p["current"]["temperature_2m"], p["current"]["time"]
    if now is None:
        raise ValueError("no temperature")
    past = [(t, v) for t, v in zip(p["minutely_15"]["time"], p["minutely_15"]["temperature_2m"]) if t < at and v is not None]
    for t, v in reversed(past):
        if round(v) != round(now):
            return round(now), round(v), dt.datetime.fromisoformat(t).strftime("%H:%M")
    return round(now), None, None


# ---- the crew's plan ---------------------------------------------------------------
def cells(t):
    """The three characters shown; a minus sits right beside a single digit."""
    return str(t).rjust(3)[-3:]


def bars_of(t):
    return {(c, i) for c, ch in enumerate(cells(t)) for i in range(7) if MASKS[ch] >> i & 1}


def spot(bar):
    """Bar -> centre x, centre y, upright."""
    x, y, up = BARS[bar[1]]
    return CELLS[bar[0]] + x - (3 if bar[0] == 0 else 0), y, up


def stand(bar):
    """Where the boots go to hold this bar up in place."""
    x, y, up = spot(bar)
    return x, min(FLOOR, y + (11 if up else 8))


def plan(old, new):
    """[(bar to take down or None, bar to put up or None)], nearest pairs first."""
    down, up, jobs = bars_of(old) - bars_of(new), bars_of(new) - bars_of(old), []
    while down and up:
        a, b = min(((a, b) for a in sorted(down) for b in sorted(up)),
                   key=lambda q: (spot(q[0])[0] - spot(q[1])[0]) ** 2 + (spot(q[0])[1] - spot(q[1])[1]) ** 2)
        jobs.append((a, b))
        down.remove(a)
        up.remove(b)
    return jobs + [(a, None) for a in sorted(down)] + [(None, b) for b in sorted(up)]


class Worker:
    """One person's whole visit, as a list of moves: (kind, frames, from x, from y, to x, to y, bar)."""

    def __init__(self, n, take, put):
        self.take, self.put, self.n = take, put, n
        self.moves, first, last = [], stand(take or put), stand(put or take)
        left = n % 2 == 0                                        # the two sides take turns
        x, y = (-6 if left else 70), FLOOR
        for bar, kind in ((take, "take"), (put, "put")):
            if not bar:
                continue
            tx, ty = stand(bar)
            self._go("walk", x, y, tx, y)
            self._go("climb", tx, y, tx, ty)
            self.moves.append((kind, 8, tx, ty, tx, ty, bar))
            self._go("climb", tx, ty, tx, FLOOR)
            x = tx
        self._go("walk", x, FLOOR, -8 if x < 24 else 72, FLOOR)
        self.length = sum(m[1] for m in self.moves)

    def _go(self, kind, x0, y0, x1, y1):
        n = abs(x1 - x0) + abs(y1 - y0) * 1.15
        if n:
            self.moves.append((kind, n, x0, y0, x1, y1, None))

    def at(self, t):
        """Position and state `t` into the visit, or None when not on the card."""
        if t < 0 or t >= self.length:
            return None
        took = placed = False
        for m, (kind, n, x0, y0, x1, y1, bar) in enumerate(self.moves):
            if t < n:
                break
            t -= n
            took, placed = took or kind == "take", placed or kind == "put"
        k = t / n
        s = {"x": x0 + (x1 - x0) * k, "y": y0 + (y1 - y0) * k, "kind": kind, "k": k, "ladder": None,
             "dir": 1 if x1 > x0 else -1 if x1 < x0 else 0, "load": None}
        # The ladder stands from the start of the climb up to the end of the climb down.
        if kind != "walk":
            s["ladder"] = min(y0, y1, *(q[5] for q in self.moves[max(0, m - 1):m + 1] if q[0] != "walk" and q[4] == x1))
        head = (s["x"], s["y"] - 8, 0)                           # carried flat, above the hat
        if kind == "take":
            s["load"] = _swing(spot(self.take), head, k)
        elif kind == "put":
            s["load"] = _swing(head, spot(self.put), k)
        elif (took or not self.take) and not placed:
            s["load"] = head
        return s

    def done(self, t):
        """(has taken the old bar down, has put the new one up) by `t`."""
        took = placed = False
        for kind, n, *_ in self.moves:
            took = took or (kind == "take" and t >= 0)
            t -= n
            placed = placed or (kind == "put" and t >= 0)
        return took, placed


def _swing(a, b, k):
    """A bar part-way between two places; `turn` 0 flat, .5 slanted, 1 upright."""
    k = S.ease(k)
    return a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k


# ---- drawing -----------------------------------------------------------------------
def draw_bar(d, x, y, turn, col):
    """A 3 px thick bar, 8 px long with pointed ends."""
    if turn < .34:
        x, y = round(x - 3.5), round(y)
        d.line([x, y, x + 7, y], fill=col)
        d.rectangle([x + 1, y - 1, x + 6, y + 1], fill=col)
    elif turn > .66:
        x, y = round(x), round(y - 3.5)
        d.line([x, y, x, y + 7], fill=col)
        d.rectangle([x - 1, y + 1, x + 1, y + 6], fill=col)
    else:
        x, y = round(x), round(y)
        for i in range(-2, 4):
            d.line([x + i - 1, y - i, x + i, y - i], fill=col)
            d.point([(x + i, y - i + 1)], fill=col)


def draw_worker(d, s, n, f):
    x, y = round(s["x"]), round(s["y"])
    hat, vest = ((244, 248, 252) if n % 3 == 2 else (255, 214, 30)), (255, 112, 34)
    step = s["kind"] in ("walk", "climb") and f // 3 % 2
    lean = s["dir"]
    d.line([x - 1, y - 6, x + 1, y - 6], fill=hat)
    d.line([x - 1 - (lean < 0), y - 5, x + 1 + (lean > 0), y - 5], fill=hat)
    d.line([x - 1, y - 4, x + 1, y - 4], fill=(246, 203, 164))
    d.rectangle([x - 1, y - 3, x + 1, y - 2], fill=vest)
    blue, glove = (74, 130, 200), (240, 244, 248)
    if s["load"]:                                                # arms up, holding the bar
        d.line([x - 2, y - 6, x - 2, y - 3], fill=blue)
        d.line([x + 2, y - 6, x + 2, y - 3], fill=blue)
        d.point([(x - 2, y - 7), (x + 2, y - 7)], fill=glove)
    else:
        d.point([(x - 2, y - 3 + step), (x + 2, y - 2 - step)], fill=blue)
    d.line([x - 1, y - 1, x - 1, y - step], fill=blue)
    d.line([x + 1, y - 1, x + 1, y - 1 + step], fill=blue)


def draw_ladder(d, x, top):
    x, top = round(x), max(0, round(top) - 5)
    for q in (x - 2, x + 2):
        d.line([q, top, q, FLOOR], fill=STEEL)
    for y in range(FLOOR - 2, top, -3):
        d.line([x - 1, y, x + 1, y], fill=STEEL)


def frames(label, now, old, when):
    same = old is None
    before, after = bars_of(now if same else old), bars_of(now)
    crew = [] if same else [Worker(n, a, b) for n, (a, b) in enumerate(plan(old, now))]
    gap = 0 if len(crew) < 2 else min(26, 90 / (len(crew) - 1))
    # Everyone keeps the same pace: brisk for a big job, unhurried for a small one.
    pace = max(.6, max((n * gap + w.length for n, w in enumerate(crew)), default=1) / (CLEAR_F - OPEN_F))
    ends = max((OPEN_F + (n * gap + w.length) / pace for n, w in enumerate(crew)), default=0)
    ghost = {(c, i) for c in (1, 2) for i in range(7)}
    up = not same and now > old
    out = []
    for f in range(FRAMES):
        img, d = S.canvas()
        times = [(f - OPEN_F) * pace - n * gap for n in range(len(crew))]
        lit = set(before)
        for w, t in zip(crew, times):
            took, placed = w.done(t)
            if w.take and took:
                lit.discard(w.take)
            if w.put and placed:
                lit.add(w.put)
        finished = same or lit == after and all(w.done(t)[1] or not w.put for w, t in zip(crew, times))
        k = 1 if same else S.ease((f - OPEN_F) / max(1, ends - OPEN_F))
        col = A.mix(A.temp_colour(now if same else old), A.temp_colour(now), k)
        for bar in sorted(ghost - lit):
            draw_bar(d, *spot(bar), UNLIT)
        for bar in sorted(lit):
            draw_bar(d, *spot(bar), col)
        # Beside the digits: the unit, then when this reading was taken.
        P.degree(d, 41, 0, S.WHITE)
        P.text(d, 46, 0, "C", S.WHITE)
        if finished:
            P.prose(d, 41, 11, "now", S.WHITE)
            if not same:
                S.arrow(d, 56, 2 + (f // 8 % 2) * (-1 if up else 1), up, WARM if up else COLD)
        else:
            P.small(d, 41, 12, when, S.DIM)
        d.line([0, 31, 63, 31], fill=(44, 66, 90))
        seen = [(n, w.at(t)) for n, (w, t) in enumerate(zip(crew, times))]
        seen = [(n, s) for n, s in seen if s]
        for n, s in seen:
            if s["ladder"] is not None:
                draw_ladder(d, s["x"], s["ladder"])
        for n, s in seen:
            draw_worker(d, s, n, f)
            if s["load"]:
                draw_bar(d, *s["load"], col)
        if not seen and f >= ends and (finished or same):        # the floor is clear: say which house
            S.prose_c(d, round(24 + 8 * (1 - S.ease((f - ends) / 8))), label, S.DIM)
        out.append(img)
    return out


def run_once(log=print):
    try:
        now = fetch()
    except Exception as e:
        log(f"  Open-Meteo unreachable ({e}) - skipping push")
        return 1

    def build(label, lat, lon):
        t, old, when = now[label]
        log(f"{label}: {t}C" + (f", was {old}C at {when}" if old is not None else ", no change in the past day"))
        return frames(label, t, old, when)
    return tidbyt.push_each(build, INSTALLATION_ID, frame_ms=S.FRAME_MS, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
