"""
Run a list of cards one after another; one failing never stops the others.

  python tools/run_cards.py <state.json> solar temps batteries ...

GitHub emails whenever a run goes red, so a single slow answer from a free data service
should not turn it red: the card keeps its last picture and is usually fine next time.
The state file remembers how many runs in a row each card has missed, and the run only
goes red once a card reaches ALERT_AFTER. The workflow carries that file between runs.

If the state file is missing, unreadable or old, there is no way to tell a first miss
from a tenth, so any miss goes red. Losing the memory can never hide a real problem.
"""

import json
import os
import subprocess
import sys
import time

ALERT_AFTER = 2             # misses in a row before the run goes red
STATE_MAX_AGE = 2 * 3600    # seconds; older than this, the memory is not trusted


def load(path, now):
    """{card: misses in a row} from the previous run, or None if it can't be trusted."""
    try:
        with open(path, encoding="utf-8") as f:
            state = json.load(f)
        if not 0 <= now - state["saved"] <= STATE_MAX_AGE:
            return None
        return {str(card): int(n) for card, n in state["misses"].items()}
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None


def save(path, misses, now):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"saved": now, "misses": misses}, f)


def run_card(card):
    print(f"::group::{card}", flush=True)
    ok = subprocess.run([sys.executable, f"{card}/{card}_tidbyt.py"]).returncode == 0
    if not ok:
        print(f"!! {card} failed")
    print("::endgroup::", flush=True)
    return ok


def main(path, cards):
    before = load(path, time.time())
    if before is None:
        print("No recent record of the last run: any miss counts as a failure this time.")
    misses, alert = {}, False
    for card in cards:
        if run_card(card):
            continue
        misses[card] = n = (before or {}).get(card, 0) + 1
        if before is None or n >= ALERT_AFTER:
            alert = True
            print(f"::error::{card} failed ({n} in a row)", flush=True)
        else:
            print(f"::warning::{card} missed one update; the next run will retry it", flush=True)
    save(path, misses, time.time())
    print(f"{len(cards) - len(misses)} of {len(cards)} cards updated")
    return 1 if alert else 0


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1], sys.argv[2:]))
