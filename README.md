# tidbyt-actions

Tidbyt display loops, migrated off the NAS to **GitHub Actions cron** so they
survive NAS/power outages. Each app renders a 64×32 image and pushes it to the
Tidbyt HTTP API on a schedule — no always-on host.

**Status: proof-of-concept.** Only `iss` is migrated so far, to prove the
pattern before moving the rest.

## How it works

- Each app is a one-shot `render + push` script (no infinite loop — the cron
  schedule is the loop).
- Per-device push tokens come from **GitHub Secrets**, never from source.
- Mutable runtime state (ephemeris, cached API data) is persisted across the
  stateless runners with `actions/cache`.

## Setup (what you do)

The ISS workflow pushes to two devices. Add each device's push token as a
repo secret — **I never handle these; you paste them**:

```powershell
gh secret set TIDBYT_TOKEN_IW --repo daithibreathnach/tidbyt-actions
gh secret set TIDBYT_TOKEN_MANSON --repo daithibreathnach/tidbyt-actions
```

Each command prompts for the value. The tokens are the per-device `api_key`
JWTs — the same ones in the old `ISS-tidbyt` config (`SITES` in
`tidbyt_iss.py`), or re-mintable from your Tidbyt account. A site whose secret
is absent is simply skipped, so you can start with one device.

Then run it by hand from the **Actions → iss → Run workflow** button (or
`gh workflow run iss.yml`) and watch the Tidbyt update.

## Known limitations surfaced by this PoC

1. **Cadence.** GitHub cron is 5-min minimum and gets delayed under load. ISS
   runs every 30 min here, so the countdown steps in ~30-min jumps and a live
   overhead pass (~6 min) is usually missed. Fine for slow displays
   (bills, stock, firewatch); poor for time-sensitive ones (ISS live, Rivian
   "moving").
2. **Free-minutes budget.** On a **private** repo the free tier is ~2,000
   min/month. ISS alone at 30-min cadence (~1 min/run) is ~1,400 min/month —
   so a dozen apps won't fit. Options: make this repo **public** (unlimited
   Actions minutes; the code isn't sensitive, secrets stay in Secrets), stretch
   cadences, or keep the heavy/fast ones on a cheap always-on VM.
3. **State politeness.** Celestrak asks you not to re-fetch TLEs often. The
   12 h TLE cache is persisted via `actions/cache` (rolling key) so Celestrak
   is hit ~2×/day, not every run.

## Reconcile against the NAS (Jan 4)

This ISS code was migrated from the **2026-09-08 local archive**, not the live
NAS copy. When the NAS is back, diff `iss/iss_tidbyt.py` against
`/volume*/…/ISS-tidbyt/tidbyt_iss.py` and fold in any drift. Same applies to
every later app — PowerSentinel especially (it moved to the Healthchecks
heartbeat after the archive was taken).
