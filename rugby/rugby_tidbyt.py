#!/usr/bin/env python3
"""Ireland men's rugby -- last result + next fixture. Replaces NAS 'rugby' slot.

ESPN's rugby *schedule* endpoint 500s for national teams and the bare
*scoreboard* only returns a league's current matchday (stale, often no Ireland),
so this uses ESPN's core API, which cleanly enumerates Ireland's events across
every competition:

    core.api .../leagues/{coreLeague}/seasons/{year}/teams/3/events

Ireland (team id 3) plays across three competitions: Six Nations (core 8323),
the Nations Championship / summer+autumn tests (24400) and the Rugby World Cup
(8337). We gather Ireland's events across those leagues for a small window of
seasons, then pick the most recent completed match (LAST) and the earliest
upcoming one (NEXT). Picking the earliest future event across all three leagues
-- rather than hardcoding one -- means the Six Nations fixtures automatically
become "next" as soon as ESPN ingests them, ahead of the distant RWC pool games.

Date/home-away/winner come inline on the event; only the two score numbers for
the LAST match need a follow-up fetch.
"""
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt, sports  # noqa: E402

INSTALLATION_ID = "rugby"
TITLE = "IRISH RUGBY"
TEAM = 3
ME = "IRE"
CORE_LEAGUES = ["8323", "24400", "8337"]  # Six Nations, Nations Championship, RWC
CORE = "https://sports.core.api.espn.com/v2/sports/rugby/leagues/{lg}/seasons/{yr}/teams/{t}/events?limit=50"


def _https(ref):
    return ref.replace("http://", "https://") if ref else ref


def _is_me(competitor):
    ref = ((competitor.get("team") or {}).get("$ref") or "")
    tail = ref.split("/teams/")[-1].split("?")[0].rstrip("/")
    return tail == str(TEAM)


def _opp_abbr(short):
    """'IRE VS AUS' / 'AUS VS IRE' -> the non-IRE abbreviation."""
    for part in short.upper().replace(" VS ", " | ").split(" | "):
        part = part.strip()
        if part and part != ME:
            return part
    return "?"


def _score(competitor):
    ref = _https((competitor.get("score") or {}).get("$ref"))
    if not ref:
        return None
    try:
        s = sports.get(ref)
    except Exception:
        return None
    v = s.get("value")
    if v is None:
        v = s.get("displayValue")
    try:
        return int(round(float(v)))
    except (TypeError, ValueError):
        return None


def _seasons(now):
    yr = now.year
    seasons = [yr, yr + 1]
    if now.month <= 6:  # early year: most recent match may be last autumn
        seasons.insert(0, yr - 1)
    return seasons


def collect_events(now):
    events = []
    for lg in CORE_LEAGUES:
        for yr in _seasons(now):
            try:
                items = sports.get(CORE.format(lg=lg, yr=yr, t=TEAM)).get("items", [])
            except Exception:
                continue
            for it in items:
                ev = None
                try:
                    ev = sports.get(_https(it.get("$ref")))
                    dt = sports.parse_dt(ev["date"])
                except Exception:
                    continue
                events.append((dt, ev))
    return events


def _me_opp(ev):
    cs = ((ev.get("competitions") or [{}])[0]).get("competitors", [])
    me = next((c for c in cs if _is_me(c)), None)
    opp = next((c for c in cs if c is not me), None)
    return me, opp


def fetch():
    now = datetime.datetime.now(datetime.timezone.utc)
    events = collect_events(now)
    past = [(dt, ev) for dt, ev in events if dt <= now]
    future = [(dt, ev) for dt, ev in events if dt > now]

    last = None
    if past:
        dt, ev = max(past, key=lambda x: x[0])
        me, opp = _me_opp(ev)
        if me and opp:
            res = "W" if me.get("winner") else ("L" if opp.get("winner") else "D")
            last = (res, _score(me), _score(opp), _opp_abbr(ev.get("shortName", "")))

    nxt = None
    if future:
        dt, ev = min(future, key=lambda x: x[0])
        me, _ = _me_opp(ev)
        ha = "H" if (me and me.get("homeAway") == "home") else "A"
        nxt = (_opp_abbr(ev.get("shortName", "")), ha, dt)
    return last, nxt


def run_once(log=print):
    try:
        last, nxt = fetch()
    except Exception as e:
        log(f"  ESPN unreachable ({e}) - skipping push")
        return 1
    log(f"rugby: last={last} next={nxt}")
    img = sports.render(TITLE, last, nxt)
    if os.environ.get("SAVE_PREVIEW"):
        img.save("preview.png")
    return tidbyt.push(img, INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
