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

## Apps

Apps run in two batched loops — `tick-fast` and `tick-slow` — triggered externally
by [cron-job.org](https://cron-job.org) hitting each workflow's `workflow_dispatch`,
plus two apps on their own schedule. One app failing doesn't stop the others; the
`tick-fast` loop goes red (and GitHub emails) once the same card misses two runs in
a row (`tools/run_cards.py`); `tick-slow` goes red on any miss. All push to **both** Tidbyts unless noted.

### `tick-fast` — every 15 min

| app | installID | source |
|---|---|---|
| solar | solarprod | IW HA over tailnet (animated: day curve, all 24 panels, Rivian km) |
| temps | temps3 | open-meteo (animated: Manson / IW / Dublin live weather, °C) |
| batteries | batteries | IW HA over tailnet (animated: lowest device battery as a filling cell, then all four) |
| pool | pool | IW HA over tailnet (animated: diver picked by water temp, pump hours, heater) |
| leak | leaksensor | IW HA over tailnet (animated: Droplet flow monitor, OK / ALERT / OFFLINE, litres a minute) |
| housestatus | housestatus | IW HA over tailnet (animated: the house, front door + padlock, DAITHI in the window on presence) |
| rivian | rivianr1s | IW HA over tailnet (animated: SAOIRSE parked / driving / charging, battery %, range km, cabin °C) |
| crewtemp | crewtemp | open-meteo (animated: a tiny crew with ladders swaps the bars from the last temperature to the one now; each display shows its own house) |
| mansonwx | mansonwx | open-meteo (animated: live lake scene, feels-like, next 24 h) |
| passes | passes | WSDOT ArcGIS (Stevens / Blewett driving rules) + Open-Meteo summit weather |
| btc | btcprice | CoinGecko / Coinbase (animated: spinning coin, 24 h chart, BTC + ETH) |
| stock | msftstock | Yahoo Finance (animated: MSFT today vs previous close, then 5 days) |
| planes | planes | adsb.lol (animated: radar of all aircraft within 56 km, then the nearest one) |
| firewatch | firewatch | NIFC + open-meteo (animated: nearest wildfire in km, containment, air quality) |
| quakes | quakes | USGS earthquake feed (animated: seismograph, map with bearing in km, place) |
| rte | rtenews | RTÉ News RSS (animated: globe intro, top stories by page) |
| strava | strava | Strava API (animated: latest ride's route, then by turns this year racing last year's ghost or climbing as mountains) |
| rideyear | rideyear | Strava API (one screen: rides, km, climbing and hours so far this year v the same date last year; red behind, yellow level, green ahead) |
| steps | steps | Home Assistant bridge (today's steps from the watch, as a climb to the 10,000 flag; the count is never logged) |
| spacex | spacex | Launch Library 2 (animated: next launch countdown, liftoff, mission; green = visible from IW) |
| epoch | epoc | Unix epoch clock (animated: true timestamp + 32 bits, next 100 million, 2038 bug) |
| prime | prime | built-in (animated: random prime vs divisors, Ulam spiral, facts) |
| countries | countries | built-in (animated: a random country each time; map, flag, name and capital; all 195 before any repeat). Data built by `tools/build_countries.py` from flagcdn.com, Natural Earth and Wikidata |

### `tick-slow` — every 2 h

| app | installID | source |
|---|---|---|
| rugby | rugby | ESPN core API (Ireland men: last + next) |
| seahawks | seahawks | ESPN NFL (animated: record, last result, next game) |
| manutd | manutd | ESPN EPL (last + next) |
| zihua | zihua | open-meteo + marine (animated: Zihuatanejo beach now, 3-day highs, sea °C) |
| daylight | daylight | built-in sun maths (animated: day in time-lapse per house, year curve) |
| nikibday | nikibday | countdown to date in `NIKIBDAY` Secret (cherry tree by season, days left, cake progress) |
| xmas | xmas | built-in countdown to 25 Dec (animated: Santa by season, tree filling with baubles) |
| thor | thor | built-in (animated: Thor from the Norse myths v a frost giant, then his goat chariot and the days to Thursday, "Thor's day") |
| irishword | irishword | built-in (animated: Irish word quiz with a picture for each word) |
| spanishword | spanishword | built-in (animated: Spanish word quiz with a picture for each word) |
| lake | lake | USGS NWIS (Lake Chelan level, metres) + Open-Meteo sky; animated surface scene and dive |
| wilde | wilde | built-in (animated: Oscar Wilde quote on stage, by page) |
| pi | pi | built-in (animated: rolling wheel, digit walk, today's date found in Pi) |
| dwlogo | dwlogo | bundled image (DW bike logo, animated: bike rolls in, DW drops on) |
| binary | binary | built-in (8-bit binary counter to 255, fast-forwards the middle) |

### Own schedule

| app | installID | source | cadence |
|---|---|---|---|
| iss | iss | Celestrak (skyfield; animated: the station, then the next visible pass over each house) | 30 min |
| bills | utilitybills | Gmail IMAP (SCE + Chelan PUD; animated) | weekly (Mon) |

### HA-bridge apps (solar, batteries, pool, leak, housestatus, rivian)

These read IW Home Assistant, which is **Tailscale-only** (off Nabu Casa). `tick-fast`
runs a `tailscale/github-action` step to join the tailnet, then reads HA's REST API.
They need three extra Secrets — `TS_AUTHKEY` (reusable+ephemeral, `tag:ci`),
`HA_URL` (`http://<ha-tailnet-ip>:8123`), `HA_TOKEN` (HA long-lived token). The auth
key expires 90 days out; switch it to a non-expiring Tailscale OAuth client before then.
Occupancy/presence is only ever drawn on the display, never logged (public repo).

### Tooling

`maint` lists/deletes installation slots (`gh workflow run maint.yml -f action=list`),
and `ha-find` lists HA entity ids matching search terms — ids + units only, never
state values, so it's safe in the public log.

## Secrets (you set these; code never contains them)

```powershell
gh secret set TIDBYT_TOKEN_IW --repo daithibreathnach/tidbyt-actions
gh secret set TIDBYT_TOKEN_MANSON --repo daithibreathnach/tidbyt-actions
gh secret set GMAIL_USER --repo daithibreathnach/tidbyt-actions          # bills
gh secret set GMAIL_APP_PASSWORD --repo daithibreathnach/tidbyt-actions  # bills
gh secret set NIKIBDAY --repo daithibreathnach/tidbyt-actions            # countdown date MM-DD
python tools/strava_connect.py                                           # strava (sets all three)
```

The personal countdown date lives only in the `NIKIBDAY` Secret, never in the repo;
an unset date makes that app skip cleanly instead of failing. (`xmas` is a public
date, so it's in code.)

`TIDBYT_TOKEN_*` are the per-device push JWTs. A device with no token is skipped,
so you can run one house only.

## Notes

- **Public repo** → unlimited free Actions minutes. No credentials or precise
  locations live in the code (tokens/creds in Secrets; coordinates are town-level).
- **Cadence** is GitHub-cron limited: 5-min floor, often late under load. Fine for
  slow displays; time-sensitive ones (planes, a live ISS pass) degrade.
- **Card length**: `lib/tidbyt.py` makes every animated card exactly 9.4 s (`CARD_MS`). How long the display
  stays on each app is the App Cycle Speed setting in the Tidbyt phone app, per device.
- **iss** persists its ephemeris/TLE cache via `actions/cache`; the rest are stateless.
- Every legacy NAS push slot is now either rebuilt here or retired — the migration
  off the power-fragile NAS is complete.
