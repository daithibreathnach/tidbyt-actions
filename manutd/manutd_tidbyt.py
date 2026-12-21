#!/usr/bin/env python3
"""Manchester United (EPL) last result + next match. ESPN public API. Replaces NAS 'manutd'.

The ESPN team schedule only returns completed matches, so the next fixture comes
from the team endpoint's nextEvent (EPL only -- cup ties aren't shown).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt, sports  # noqa: E402

INSTALLATION_ID = "manutd"
ME = "MAN"
SCHEDULE = "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/teams/360/schedule"
TEAM = "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/teams/360"


def _me_opp(comp):
    cs = comp.get("competitors", [])
    me = next(c for c in cs if c["team"]["abbreviation"] == ME)
    opp = next(c for c in cs if c["team"]["abbreviation"] != ME)
    return me, opp


def fetch():
    evs = sorted(sports.get(SCHEDULE).get("events", []), key=lambda e: e.get("date", ""))
    last = None
    for e in evs:
        comp = (e.get("competitions") or [{}])[0]
        if not ((comp.get("status") or {}).get("type") or {}).get("completed"):
            continue
        try:
            me, opp = _me_opp(comp)
        except StopIteration:
            continue
        res, ours, theirs = sports.result_for(me, opp, win_in_score=True)
        last = (res, ours, theirs, opp["team"]["abbreviation"])

    nxt = None
    ne = ((sports.get(TEAM).get("team") or {}).get("nextEvent")) or []
    if ne:
        comp = (ne[0].get("competitions") or [{}])[0]
        try:
            me, opp = _me_opp(comp)
            ha = "H" if me.get("homeAway") == "home" else "A"
            nxt = (opp["team"]["abbreviation"], ha, sports.parse_dt(ne[0]["date"]))
        except StopIteration:
            pass
    return last, nxt


def run_once(log=print):
    try:
        last, nxt = fetch()
    except Exception as e:
        log(f"  ESPN unreachable ({e}) - skipping push")
        return 1
    log(f"manutd: last={last} next={nxt}")
    img = sports.render("MAN UTD", last, nxt)
    if os.environ.get("SAVE_PREVIEW"):
        img.save("preview.png")
    return tidbyt.push(img, INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
