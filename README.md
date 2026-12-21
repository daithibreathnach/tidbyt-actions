# tidbyt-actions

Tidbyt displays that run on **GitHub Actions cron** instead of an always-on host.
Each app fetches public data, renders a 64×32 image, and pushes it to the Tidbyt
HTTP API on a schedule. No NAS, no server, no local dependency — the schedule is
the only "always-on" part, and GitHub provides it for free.

## Layout

```
lib/tidbyt.py        shared: device list, push(), fonts, exit-code logic
<app>/<app>_tidbyt.py one app = fetch + render; calls tidbyt.push()
.github/workflows/<app>.yml  when to run it (cron) + its secrets
requirements.txt     pillow (+ iss/requirements.txt adds skyfield)
```

## Adding an app (the pattern)

An app only fetches data and builds a 64×32 PIL image, then hands it to the lib:

```python
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt

def run_once():
    img = render(fetch())          # your code: build a tidbyt.W x tidbyt.H image
    return tidbyt.push(img, "myinstallid")   # pushes to every configured device

if __name__ == "__main__":
    sys.exit(run_once())
```

`tidbyt.push()` reads each device's token from a Secret, skips any device whose
token isn't set, and returns a 0/1 exit code so a bad run shows red in Actions.
Then add a `.github/workflows/<app>.yml` (copy an existing one, change the path +
cron) and you're done. Run `SAVE_PREVIEW=1 python <app>/<app>_tidbyt.py` locally
to drop a `preview.png` without pushing.

> The six migrated apps (below) are still self-contained copies; they'll move onto
> `lib/` during the Jan-4 reconcile. New apps (e.g. `rte`) use `lib/` from the start.

## Apps

| app | installID | source | cadence |
|---|---|---|---|
| iss | iss | Celestrak (skyfield) | 30 min |
| btc | btcprice | CoinGecko / Coinbase | 15 min |
| stock | msftstock | Yahoo Finance | 15 min |
| firewatch | firewatch | NIFC + open-meteo | 30 min |
| planes | planes | adsb.lol | 10 min |
| bills | utilitybills | Gmail IMAP (SCE + Chelan PUD) | daily |
| rte | rtenews | RTÉ News RSS | 20 min |
| quakes | quakes | USGS earthquake feed | 20 min |
| epoch | epoc | Unix epoch clock (no data) | 5 min |
| solar | solarprod | IW HA over tailnet (Tailscale step) | 15 min |
| temps | temps3 | IW HA over tailnet (3 thermostat zones, °C) | 15 min |
| batteries | batteries | IW HA over tailnet (lowest device battery) | 30 min |
| pool | pool | IW HA over tailnet (pool temp °C + pump/heater) | 15 min |
| leak | leaksensor | IW HA over tailnet (Droplet flow monitor) | 15 min |
| housestatus | housestatus | IW HA over tailnet (door lock + occupancy) | 15 min |
| zihua | zihua | open-meteo (Zihuatanejo 3-day highs, °C) | 6 h |
| spacex | spacex | Launch Library 2 (next launch + IW-visibility flag) | 30 min |
| seahawks | seahawks | ESPN NFL (last result + next game) | 2 h |
| manutd | manutd | ESPN EPL (last result + next match) | 2 h |
| rugby | rugby | ESPN core API (Ireland men: last result + next fixture) | 2 h |
| nikibday | nikibday | countdown to date in `NIKIBDAY` Secret | daily |
| anniversary | anniversary | countdown to date in `ANNIVERSARY` Secret | daily |

### HA-bridge apps (solar, temps, batteries, pool, leak, housestatus)

These read IW Home Assistant, which is **Tailscale-only** (off Nabu Casa). Their
workflow runs a `tailscale/github-action` step to join the tailnet, then reads HA's
REST API. They need three extra Secrets — `TS_AUTHKEY` (reusable+ephemeral, `tag:ci`),
`HA_URL` (`http://<ha-tailnet-ip>:8123`), `HA_TOKEN` (HA long-lived token). The auth
key expires 90 days out; switch it to a non-expiring Tailscale OAuth client before then.

## Secrets (you set these; code never contains them)

```powershell
gh secret set TIDBYT_TOKEN_IW --repo daithibreathnach/tidbyt-actions
gh secret set TIDBYT_TOKEN_MANSON --repo daithibreathnach/tidbyt-actions
gh secret set GMAIL_USER --repo daithibreathnach/tidbyt-actions          # bills
gh secret set GMAIL_APP_PASSWORD --repo daithibreathnach/tidbyt-actions  # bills
gh secret set NIKIBDAY --repo daithibreathnach/tidbyt-actions            # countdown date MM-DD
gh secret set ANNIVERSARY --repo daithibreathnach/tidbyt-actions         # countdown date MM-DD
```

Personal countdown dates live only in Secrets (`NIKIBDAY`, `ANNIVERSARY`), never in
the repo; an unset date makes that app skip cleanly instead of failing.

`TIDBYT_TOKEN_*` are the per-device push JWTs. A device with no token is skipped,
so you can run one house only.

## Notes

- **Public repo** → unlimited free Actions minutes. No credentials or precise
  locations live in the code (tokens/creds in Secrets; coordinates are town-level).
- **Cadence** is GitHub-cron limited: 5-min floor, often late under load. Fine for
  slow displays; time-sensitive ones (planes, a live ISS pass) degrade.
- **iss** persists its ephemeris/TLE cache via `actions/cache`; the rest are stateless.
- **Jan-4 reconcile:** the six migrated apps came from the 2026-09-08 NAS archive,
  not live source — diff each against the NAS copy when it's back (PowerSentinel
  especially). See `house-monitoring/tidbyt-nas-reconcile.md`.
