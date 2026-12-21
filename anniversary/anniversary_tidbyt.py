#!/usr/bin/env python3
"""Countdown to the wedding anniversary. Date from the ANNIVERSARY secret (MM-DD)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import countdown  # noqa: E402

INSTALLATION_ID = "anniversary"


def run_once(log=print):
    return countdown.run(INSTALLATION_ID, "ANNIVERSARY", "ANNIVERSARY", log=log)


if __name__ == "__main__":
    sys.exit(run_once())
