#!/usr/bin/env python3
"""
HA entity discovery helper: list entity_ids whose id OR friendly-name matches any
of the given terms. Prints ONLY entity_id + unit_of_measurement -- never state
values or friendly names -- so it is safe to run in a public Actions log.

  python tools/ha_find.py saoirse rivian r1s battery

Run via the ha-find workflow (tailnet + HA secrets in scope).
"""
import os
import sys
import json
import urllib.request


def main():
    terms = [t.lower() for t in sys.argv[1:]] or ["battery"]
    url = os.environ["HA_URL"].rstrip("/") + "/api/states"
    req = urllib.request.Request(
        url, headers={"Authorization": "Bearer " + os.environ["HA_TOKEN"]})
    with urllib.request.urlopen(req, timeout=25) as r:
        states = json.load(r)
    hits = []
    for s in states:
        eid = s.get("entity_id", "")
        fname = str(s.get("attributes", {}).get("friendly_name", ""))
        hay = (eid + " " + fname).lower()
        if any(t in hay for t in terms):
            unit = s.get("attributes", {}).get("unit_of_measurement", "") or ""
            hits.append(f"{eid}  [{unit}]")
    print(f"{len(hits)} entities matching {terms}:")
    for h in sorted(hits):
        print("  " + h)
    return 0


if __name__ == "__main__":
    sys.exit(main())
