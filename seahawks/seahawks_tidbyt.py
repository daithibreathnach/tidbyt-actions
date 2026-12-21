#!/usr/bin/env python3
"""Seattle Seahawks (NFL) last result + next game. ESPN public API. Replaces NAS 'seahawks'."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt, sports  # noqa: E402

INSTALLATION_ID = "seahawks"
ME = "SEA"
SCHEDULE = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/teams/sea/schedule"


def fetch():
    evs = sorted(sports.get(SCHEDULE).get("events", []), key=lambda e: e.get("date", ""))
    last = nxt = None
    for e in evs:
        comp = (e.get("competitions") or [{}])[0]
        cs = comp.get("competitors", [])
        try:
            me = next(c for c in cs if c["team"]["abbreviation"] == ME)
            opp = next(c for c in cs if c["team"]["abbreviation"] != ME)
        except StopIteration:
            continue
        completed = ((comp.get("status") or {}).get("type") or {}).get("completed")
        if completed:
            res, ours, theirs = sports.result_for(me, opp, win_in_score=False)
            last = (res, ours, theirs, opp["team"]["abbreviation"])
        elif nxt is None:
            ha = "H" if me.get("homeAway") == "home" else "A"
            nxt = (opp["team"]["abbreviation"], ha, sports.parse_dt(e["date"]))
    return last, nxt


def run_once(log=print):
    try:
        last, nxt = fetch()
    except Exception as e:
        log(f"  ESPN unreachable ({e}) - skipping push")
        return 1
    log(f"seahawks: last={last} next={nxt}")
    img = sports.render("SEAHAWKS", last, nxt)
    if os.environ.get("SAVE_PREVIEW"):
        img.save("preview.png")
    return tidbyt.push(img, INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
