#!/usr/bin/env python3
"""
Maintenance: list or delete Tidbyt installations (slots) on every configured device.

  python tools/installations.py list
  python tools/installations.py delete <slot>

Per-device tokens come from the same env vars the apps use (GitHub Secrets), so
run this through the `maint` workflow (workflow_dispatch) where those secrets are
in scope. Never prints a token. A device with no token set is skipped.

Why this exists: pushed apps live as named "installations" (slots) on each device.
Renaming an app's INSTALLATION_ID or an old build leaves the previous slot behind,
and nothing overwrites it -- so a stale slot keeps showing its last pushed content
(e.g. the old looping `epoch` animation after the app moved to `epoc`). Deleting
the orphan slot clears it.
"""

import os
import sys
import json
import urllib.request
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt  # noqa: E402  (only DEVICES is used)

API = "https://api.tidbyt.com/v0/devices/{dev}/installations"


def _req(url, token, method="GET"):
    req = urllib.request.Request(url, method=method,
                                 headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.status, (r.read().decode() or "{}")


def do_list():
    for dev, env, label, *_ in tidbyt.DEVICES:
        token = os.environ.get(env)
        if not token:
            print(f"{label}: no {env} set - skipping")
            continue
        try:
            _, body = _req(API.format(dev=dev), token)
            items = json.loads(body).get("installations", [])
            print(f"{label}: {len(items)} slots")
            for i in sorted(items, key=lambda x: x.get("id", "")):
                print(f"    {i.get('id','?'):<28} appID={i.get('appID','') or '(push)'}")
        except Exception as e:
            print(f"{label}: ERROR {e}")
    return 0


def do_delete(slot):
    rc = 0
    for dev, env, label, *_ in tidbyt.DEVICES:
        token = os.environ.get(env)
        if not token:
            print(f"{label}: no {env} set - skipping")
            continue
        url = API.format(dev=dev) + "/" + slot
        try:
            status, _ = _req(url, token, method="DELETE")
            print(f"{label}: delete '{slot}' -> HTTP {status}")
        except urllib.error.HTTPError as e:
            # 404 = slot already gone; treat as success so the run stays green.
            print(f"{label}: delete '{slot}' -> HTTP {e.code}"
                  + (" (already absent)" if e.code == 404 else ""))
            if e.code not in (200, 204, 404):
                rc = 1
        except Exception as e:
            print(f"{label}: delete '{slot}' -> ERROR {e}")
            rc = 1
    return rc


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0] == "list":
        sys.exit(do_list())
    if args[0] == "delete" and len(args) == 2 and args[1].strip():
        sys.exit(do_delete(args[1].strip()))
    print("usage: installations.py list | delete <slot>")
    sys.exit(2)
