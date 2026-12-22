#!/usr/bin/env python3
"""Countdown to Niki's birthday. Date from the NIKIBDAY secret (MM-DD)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import countdown  # noqa: E402

INSTALLATION_ID = "nikibday"


def run_once(log=print):
    return countdown.run(INSTALLATION_ID, "NIKI BDAY", "NIKIBDAY", log=log,
                         show_date=False)


if __name__ == "__main__":
    sys.exit(run_once())
