#!/usr/bin/env python3
"""Ireland men's rugby -- last result + next fixture. Replaces NAS 'rugby' slot.

Source: TheSportsDB (free public key). Unlike ESPN -- whose rugby schedule
endpoint 500s for national teams and whose core API doesn't ingest a Six Nations
season until a few weeks before it starts -- TheSportsDB already carries the
announced Six Nations fixtures months ahead (e.g. the 2027 opener Ireland v
England on 5 Feb 2027 shows up in Dec 2026). One provider gives both the last
result (with scores) and the next fixture, so this is simpler and more current
than the ESPN approach it replaces.

    eventslast.php?id=137130  -> recent completed results (scores inline)
    eventsnext.php?id=137130  -> upcoming fixtures

137130 = "Ireland Rugby". Key "123" is TheSportsDB's public test key (not a
secret; fine in a public repo). Layout is lib/sports.render (TITLE / last / next).
"""
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt, sports  # noqa: E402

INSTALLATION_ID = "rugby"
TITLE = "IRISH RUGBY"
TEAM_ID = "137130"          # "Ireland Rugby" on TheSportsDB
ME = "Ireland Rugby"
API = "https://www.thesportsdb.com/api/v1/json/123"

# Country -> 3-letter code; falls back to first 3 letters of the country name.
ABBR = {
    "England": "ENG", "Scotland": "SCO", "Wales": "WAL", "France": "FRA",
    "Italy": "ITA", "Australia": "AUS", "New Zealand": "NZL",
    "South Africa": "RSA", "Argentina": "ARG", "Portugal": "POR",
    "Japan": "JPN", "Fiji": "FIJ", "Samoa": "SAM", "Tonga": "TON",
    "Georgia": "GEO", "Romania": "ROU", "Uruguay": "URU", "USA": "USA",
    "Canada": "CAN", "Chile": "CHI", "Namibia": "NAM", "Spain": "ESP",
}


def _abbr(team_name):
    name = (team_name or "").replace(" Rugby", "").strip()
    return ABBR.get(name, name[:3].upper() or "?")


def _dt(e):
    s = f"{e.get('dateEvent', '')} {e.get('strTime') or '00:00:00'}".strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(s, fmt)
        except ValueError:
            continue
    return datetime.datetime.strptime(e["dateEvent"], "%Y-%m-%d")


def _last():
    res = sports.get(f"{API}/eventslast.php?id={TEAM_ID}").get("results") or []
    done = [e for e in res if str(e.get("intHomeScore")).strip() not in ("", "None")]
    if not done:
        return None
    e = max(done, key=lambda x: x.get("dateEvent", ""))
    home = e.get("strHomeTeam") == ME
    hs, as_ = int(e["intHomeScore"]), int(e["intAwayScore"])
    ours, theirs = (hs, as_) if home else (as_, hs)
    opp = e.get("strAwayTeam") if home else e.get("strHomeTeam")
    res_c = "W" if ours > theirs else ("L" if ours < theirs else "D")
    return (res_c, ours, theirs, _abbr(opp))


def _next():
    evs = sports.get(f"{API}/eventsnext.php?id={TEAM_ID}").get("events") or []
    fut = [e for e in evs if e.get("dateEvent")]
    if not fut:
        return None
    e = min(fut, key=lambda x: x["dateEvent"])
    home = e.get("strHomeTeam") == ME
    opp = e.get("strAwayTeam") if home else e.get("strHomeTeam")
    return (_abbr(opp), "H" if home else "A", _dt(e))


def fetch():
    last = nxt = None
    try:
        last = _last()
    except Exception as e:
        print(f"  (last unavailable: {e})")
    try:
        nxt = _next()
    except Exception as e:
        print(f"  (next unavailable: {e})")
    return last, nxt


def run_once(log=print):
    last, nxt = fetch()
    if last is None and nxt is None:
        log("  TheSportsDB unreachable - skipping push")
        return 1
    log(f"rugby: last={last} next={nxt}")
    img = sports.render(TITLE, last, nxt)
    if os.environ.get("SAVE_PREVIEW"):
        img.save("preview.png")
    return tidbyt.push(img, INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
