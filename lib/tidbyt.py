"""
Shared Tidbyt helpers for every app in this repo.

An app builds a 64x32 PIL image (or a list of frames for animation) and calls:
  tidbyt.push(img, "<installid>")             one still -> every device
  tidbyt.push_frames(frames, "<installid>")   animation -> every device
  tidbyt.push_each(build, "<installid>")       per-device render (location-aware)

Device list + coords + push + fonts + exit-code logic live here, so apps don't
copy-paste them. Per-device tokens come from the environment (GitHub Secrets); a
device with no token set is skipped. Nothing here touches the NAS or any local
service. Coordinates are town-level (public), used by location-aware apps.
"""

import os
import json
import base64
import urllib.request
from lib import web
from io import BytesIO
from PIL import ImageFont

W, H = 64, 32

# (device_id, token_env, label, lat, lon). device_id is not secret; the token is
# read from the named env var. Add a device here and every app pushes to it.
DEVICES = [
    ("motherly-merciful-ultimate-fulmar-362", "TIDBYT_TOKEN_IW", "Indian Wells", 33.72, -116.34),
    ("unstintingly-blameless-optimistic-takin-59a", "TIDBYT_TOKEN_MANSON", "Manson", 47.89, -120.16),
]

_FONT_PATHS = ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
               "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
               "C:/Windows/Fonts/consolab.ttf", "C:/Windows/Fonts/arialbd.ttf")
_font_cache = {}


def font(size):
    """A cached bold TrueType font at the given pixel size (DejaVu on the runner)."""
    if size not in _font_cache:
        f = None
        for p in _FONT_PATHS:
            try:
                f = ImageFont.truetype(p, size); break
            except Exception:
                continue
        _font_cache[size] = f or ImageFont.load_default()
    return _font_cache[size]


def fit_font(draw, text, max_w, sizes):
    """Largest font from `sizes` (descending) whose rendered `text` fits `max_w`."""
    for s in sizes:
        if draw.textlength(text, font=font(s)) <= max_w:
            return font(s)
    return font(sizes[-1])


# --- Home Assistant over the tailnet (for HA-bridged apps) ---------------------
# The workflow joins the tailnet (Tailscale step); HA_URL/HA_TOKEN are secrets.

def ha_configured():
    return bool(os.environ.get("HA_URL") and os.environ.get("HA_TOKEN"))


def ha_state(entity_id):
    """Full state dict for one HA entity: {state, attributes:{...}, ...}."""
    url = os.environ["HA_URL"].rstrip("/") + "/api/states/" + entity_id
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + os.environ["HA_TOKEN"]})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)


def ha_float(entity_id, default=None):
    """Numeric state of one HA entity, or `default` if missing/non-numeric."""
    try:
        return float(ha_state(entity_id)["state"])
    except (urllib.error.URLError, ValueError, TypeError, KeyError):
        return default


CARD_MS = 9400      # every animated card runs exactly this long


def _even(frames, frame_ms):
    """Milliseconds per frame, adding up to CARD_MS so all cards get the same time: a shorter
    card rests on its last frame, a longer one plays slightly faster."""
    ms = list(frame_ms) if isinstance(frame_ms, (list, tuple)) else [frame_ms] * len(frames)
    total = sum(ms)
    if total > CARD_MS:
        ends, at = [], 0
        for m in ms:
            at += m
            ends.append(round(at * CARD_MS / total))
        ms = [e - s for s, e in zip([0] + ends, ends)]
    ms[-1] += CARD_MS - sum(ms)
    return ms


def _encode(frames, frame_ms):
    """A list of 1+ frames -> base64 WebP (still if one frame, animated if more)."""
    buf = BytesIO()
    if len(frames) == 1:
        frames[0].save(buf, format="WebP", lossless=True)
    else:
        frames[0].save(buf, format="WebP", save_all=True, append_images=frames[1:],
                       duration=_even(frames, frame_ms), loop=0, lossless=True)
    return base64.b64encode(buf.getvalue()).decode()


def _post(device_id, api_key, image_b64, installation_id, background):
    payload = json.dumps({"image": image_b64, "installationID": installation_id,
                          "background": background}).encode()
    req = urllib.request.Request(
        f"https://api.tidbyt.com/v0/devices/{device_id}/push",
        data=payload, method="POST",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"})
    with web.urlopen(req, timeout=15) as r:
        return r.status


def _push_all(image_b64, installation_id, background, log, only=None):
    if isinstance(only, str):
        only = {only}
    configured = failed = 0
    for device_id, token_env, label, *_ in DEVICES:
        if only and label not in only and token_env not in only:
            continue  # device-filtered push (e.g. a Manson-only app)
        api_key = os.environ.get(token_env)
        if not api_key:
            log(f"  {label}: no {token_env} set - skipping")
            continue
        configured += 1
        try:
            log(f"  {label} -> HTTP {_post(device_id, api_key, image_b64, installation_id, background)}")
        except Exception as e:
            failed += 1
            log(f"  {label} -> ERROR: {e}")
    if configured == 0:
        log("No devices configured (set TIDBYT_TOKEN_IW and/or TIDBYT_TOKEN_MANSON).")
        return 1
    return 1 if failed else 0


def push(img, installation_id, *, background=True, log=print, only=None):
    """Push one still `img` to every configured device. Returns 0/1 exit code.

    background=True updates the app's slot silently; the Tidbyt keeps its own
    rotation. background=False forces the app to the foreground immediately --
    don't batch-push many apps with that or the display flips through them fast.
    `only` limits the push to a device label/token_env (or set of them), e.g.
    only="Manson" for a Manson-only app so no slot is created on the other device.
    """
    if os.environ.get("SAVE_PREVIEW"):
        img.save("preview.png")
    return _push_all(_encode([img], 0), installation_id, background, log, only)


def push_frames(frames, installation_id, *, frame_ms=120, background=True, log=print, only=None):
    """Push an animated WebP (looping, `frame_ms` each) to every device, or just `only`. 0/1 exit code."""
    return _push_all(_encode(frames, frame_ms), installation_id, background, log, only)


def show(frames, installation_id, *, frame_ms=50, log=print):
    """Push to both devices quietly; or, when PIN_FOREGROUND names one, put it on that screen now."""
    pin = os.environ.get("PIN_FOREGROUND")
    return push_frames(frames, installation_id, frame_ms=frame_ms, background=not pin, log=log, only=pin or None)


def push_each(build, installation_id, *, frame_ms=120, background=True, log=print):
    """
    Location-aware push: for each configured device call build(label, lat, lon),
    which returns a still PIL image or a list of frames, and push THAT to only
    that device -- so each house shows its own location. Returns 0/1 exit code.
    PIN_FOREGROUND works here too: only that device, on screen now.
    """
    pin = os.environ.get("PIN_FOREGROUND")
    configured = failed = 0
    for device_id, token_env, label, lat, lon in DEVICES:
        if pin and pin != label:
            continue
        api_key = os.environ.get(token_env)
        if not api_key:
            log(f"  {label}: no {token_env} set - skipping")
            continue
        configured += 1
        try:
            out = build(label, lat, lon)
            frames = out if isinstance(out, list) else [out]
            log(f"  {label} -> HTTP {_post(device_id, api_key, _encode(frames, frame_ms), installation_id, background and not pin)}")
        except Exception as e:
            failed += 1
            log(f"  {label} -> ERROR: {e}")
    if configured == 0:
        log("No devices configured (set TIDBYT_TOKEN_IW and/or TIDBYT_TOKEN_MANSON).")
        return 1
    return 1 if failed else 0
