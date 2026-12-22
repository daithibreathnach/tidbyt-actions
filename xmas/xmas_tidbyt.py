#!/usr/bin/env python3
"""
Christmas countdown Tidbyt display -- slot `xmas`.

Rebuilds the legacy NAS app, NAS-free. Christmas is a fixed public date (12-25),
so no secret needed -- reuses the shared countdown renderer with a festive red
title. On Dec 25 it shows TODAY.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import countdown  # noqa: E402

INSTALLATION_ID = "xmas"
RED = (225, 60, 60)


def run_once(log=print):
    return countdown.run(INSTALLATION_ID, "XMAS", log=log, mmdd="12-25", accent=RED)


if __name__ == "__main__":
    sys.exit(run_once())
