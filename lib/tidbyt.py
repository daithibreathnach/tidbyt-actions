"""
Shared Tidbyt helpers for every app in this repo.

An app builds a 64x32 PIL image (or a list of frames for animation) and calls
tidbyt.push(img, "<installid>")  /  tidbyt.push_frames(frames, "<installid>").
Device list + push + fonts + exit-code logic live here, so apps don't copy-paste
them. Per-device tokens come from the environment (GitHub Secrets); a device with
no token set is skipped. Nothing here touches the NAS or any local service.
"""

import os
import json
import base64
import urllib.request
from io import BytesIO
from PIL import ImageFont

W, H = 64, 32

# (device_id, token_env, label). device_id is not secret; the token is read from
# the named env var. Add a device here and every app pushes to it.
DEVICES = [
    ("motherly-merciful-ultimate-fulmar-362", "TIDBYT_TOKEN_IW", "Indian Wells"),
    ("unstintingly-blameless-optimistic-takin-59a", "TIDBYT_TOKEN_MANSON", "Manson"),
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


def _push_all(image_b64, installation_id, background, log):
    configured = failed = 0
    for device_id, token_env, label in DEVICES:
        api_key = os.environ.get(token_env)
        if not api_key:
            log(f"  {label}: no {token_env} set - skipping")
            continue
        configured += 1
        try:
            payload = json.dumps({"image": image_b64, "installationID": installation_id,
                                  "background": background}).encode()
            req = urllib.request.Request(
                f"https://api.tidbyt.com/v0/devices/{device_id}/push",
                data=payload, method="POST",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=15) as r:
                log(f"  {label} -> HTTP {r.status}")
        except Exception as e:
            failed += 1
            log(f"  {label} -> ERROR: {e}")
    if configured == 0:
        log("No devices configured (set TIDBYT_TOKEN_IW and/or TIDBYT_TOKEN_MANSON).")
        return 1
    return 1 if failed else 0


def push(img, installation_id, *, background=False, log=print):
    """
    Push one still `img` to every configured device under `installation_id`.
    Returns a 0/1 exit code: 0 if every configured device pushed OK, 1 if any
    push failed or no device is configured (a skipped device is not a failure).
    """
    if os.environ.get("SAVE_PREVIEW"):
        img.save("preview.png")
    buf = BytesIO()
    img.save(buf, format="WebP", lossless=True)
    return _push_all(base64.b64encode(buf.getvalue()).decode(), installation_id,
                     background, log)


def push_frames(frames, installation_id, *, frame_ms=120, background=False, log=print):
    """
    Push an animated WebP (list of 64x32 frames, `frame_ms` each, looping) to
    every configured device. Same return contract as push().
    """
    buf = BytesIO()
    frames[0].save(buf, format="WebP", save_all=True, append_images=frames[1:],
                   duration=frame_ms, loop=0, lossless=True)
    return _push_all(base64.b64encode(buf.getvalue()).decode(), installation_id,
                     background, log)
