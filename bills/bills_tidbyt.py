#!/usr/bin/env python3
"""
Utility Bills Tidbyt display -- one-shot (GitHub Actions) edition.

Latest electricity bill total for both homes:
  IW  -> SCE (Southern California Edison)
  MAN -> Chelan County PUD
Neither utility has an API, so totals are read from the monthly "bill available"
emails via Gmail IMAP (read-only). Both bills are forwarded into the Gmail
account; we grab the newest of each and parse the amount + due date.

Migrated from the NAS loop: no --loop (cron is the loop). ALL credentials come
from ENVIRONMENT VARIABLES (GitHub Secrets), never from source -- this repo is
public, so no email, password, or push token lives in the code:
  GMAIL_USER, GMAIL_APP_PASSWORD, TIDBYT_TOKEN_IW, TIDBYT_TOKEN_MANSON
"""

import os
import sys
import json
import base64
import time
import imaplib
import email
import re
import urllib.request
from io import BytesIO
from datetime import datetime
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import web  # noqa: E402

# (device_id, token_env, label) -- device_id is not secret; token from env.
DEVICES = [
    ("motherly-merciful-ultimate-fulmar-362", "TIDBYT_TOKEN_IW", "Indian Wells"),
    ("unstintingly-blameless-optimistic-takin-59a", "TIDBYT_TOKEN_MANSON", "Manson"),
]

INSTALLATION_ID = "utilitybills"
STALE_DAYS = 35
W, H = 64, 32

BILLS = [
    {
        "key": "SCE", "color": (255, 150, 40),
        "gmail": 'sce@message.sce.com',
        "amt_re": r"(?:amount due|total amount due|please pay)[^$]*\$\s*([\d,]+\.\d{2})",
        "due_re": r"due (?:date|by)[:\s]*([0-9]{1,2}/[0-9]{1,2}(?:/[0-9]{2,4})?)",
    },
    {
        "key": "PUD", "color": (96, 165, 250),
        "gmail": '"Chelan County PUD bill is available"',
        "amt_re": r"amount due[:\s]*\$\s*([\d,]+\.\d{2})",
        "due_re": r"due date[:\s]*([0-9]{1,2}/[0-9]{1,2}/[0-9]{2,4})",
    },
]

WHITE = (235, 238, 244)
GREY  = (110, 118, 130)
RED   = (240, 70, 60)

GMAIL_USER = os.environ.get("GMAIL_USER", "")
GMAIL_APP_PASSWORD = os.environ.get("GMAIL_APP_PASSWORD", "")

_BOLD_PATHS = ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
               "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
               "C:/Windows/Fonts/consolab.ttf", "C:/Windows/Fonts/arialbd.ttf")
_font_cache = {}


def bfont(size):
    if size not in _font_cache:
        f = None
        for p in _BOLD_PATHS:
            try:
                f = ImageFont.truetype(p, size); break
            except Exception:
                continue
        _font_cache[size] = f or ImageFont.load_default()
    return _font_cache[size]


def _body_text(msg):
    parts = []
    if msg.is_multipart():
        for p in msg.walk():
            if p.get_content_type() in ("text/plain", "text/html"):
                try:
                    parts.append(p.get_payload(decode=True).decode(errors="ignore"))
                except Exception:
                    pass
    else:
        try:
            parts.append(msg.get_payload(decode=True).decode(errors="ignore"))
        except Exception:
            pass
    return "\n".join(parts)


def fetch_bills():
    if not (GMAIL_USER and GMAIL_APP_PASSWORD):
        raise RuntimeError("Gmail creds not set (GMAIL_USER / GMAIL_APP_PASSWORD)")
    out = {}
    M = imaplib.IMAP4_SSL("imap.gmail.com")
    try:
        # App passwords never contain whitespace; Gmail shows them spaced and a
        # paste can smuggle in spaces/newlines. imaplib doesn't quote the user,
        # so any stray whitespace breaks LOGIN ("too many arguments"). Strip both.
        u = GMAIL_USER.strip()
        p = re.sub(r"\s+", "", GMAIL_APP_PASSWORD)
        try:
            M.login(u, p)
        except imaplib.IMAP4.error as e:
            # Leak-free shape report: a swap (app-pw in GMAIL_USER) shows up as a
            # username with spaces / no '@'; a good app password is 16 chars.
            raise RuntimeError(
                f"Gmail login failed: {e} | GMAIL_USER len={len(u)} "
                f"has_at={'@' in u} has_space={' ' in u}; "
                f"GMAIL_APP_PASSWORD len={len(p)} has_at={'@' in p}"
            )
        M.select("INBOX", readonly=True)
        for b in BILLS:
            res = {"amount": None, "due": None, "age_days": None}
            try:
                typ, data = M.search(None, "X-GM-RAW", b["gmail"])
                ids = data[0].split()
                for mid in reversed(ids[-8:]):
                    typ, md = M.fetch(mid, "(INTERNALDATE RFC822)")
                    text = _body_text(email.message_from_bytes(md[0][1]))
                    m = re.search(b["amt_re"], text, re.I)
                    if m:
                        res["amount"] = float(m.group(1).replace(",", ""))
                        dm = re.search(b["due_re"], text, re.I)
                        if dm:
                            res["due"] = dm.group(1)
                        idate = imaplib.Internaldate2tuple(md[0][0])
                        if idate:
                            res["age_days"] = int((time.time() - time.mktime(idate)) / 86400)
                        break
            except Exception as e:
                res["error"] = str(e)
            out[b["key"]] = res
    finally:
        try:
            M.logout()
        except Exception:
            pass
    return out


def _amount_str(v):
    return f"${v:,.2f}" if v is not None else "--"


def render(bills):
    img = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    rows = [(0, BILLS[0]), (16, BILLS[1])]
    for y, b in rows:
        info = bills.get(b["key"], {}) or {}
        amt = info.get("amount")
        age = info.get("age_days")
        stale = amt is not None and age is not None and age > STALE_DAYS
        d.text((2, y + 3), b["key"], font=bfont(11), fill=RED if stale else b["color"])
        s = _amount_str(amt)
        af = bfont(13)
        while d.textlength(s, font=af) > W - 26 and af.size > 9:
            af = bfont(af.size - 1)
        col = RED if stale else (WHITE if amt is not None else GREY)
        d.text((W - 2 - d.textlength(s, font=af), y + 2), s, font=af, fill=col)
    d.line([(0, 15), (W, 15)], fill=(28, 32, 40))
    return img


def demo_state():
    return {"SCE": {"amount": 142.50, "due": "08/09/2026"},
            "PUD": {"amount": 159.15, "due": "08/11/2026"}}


def push(img, background=True):
    buf = BytesIO()
    img.save(buf, format="WebP", lossless=True)
    image_b64 = base64.b64encode(buf.getvalue()).decode()
    payload = json.dumps({"image": image_b64, "installationID": INSTALLATION_ID,
                          "background": background}).encode()
    results = []
    for device_id, token_env, label in DEVICES:
        api_key = os.environ.get(token_env)
        if not api_key:
            results.append((label, None, f"no {token_env} set - skipping"))
            continue
        try:
            req = urllib.request.Request(
                f"https://api.tidbyt.com/v0/devices/{device_id}/push",
                data=payload, method="POST",
                headers={"Authorization": f"Bearer {api_key}",
                         "Content-Type": "application/json"})
            with web.urlopen(req, timeout=15) as r:
                results.append((label, r.status, None))
        except Exception as e:
            results.append((label, None, str(e)))
    return results


def run_once(log=print, demo=False):
    try:
        bills = demo_state() if demo else fetch_bills()
    except Exception as e:
        log(f"  bills unavailable ({e}) - skipping push")
        return 1
    img = render(bills)
    if os.environ.get("SAVE_PREVIEW"):
        img.save(str(Path(__file__).parent / "preview.png"))

    def _fmt(k):
        info = bills.get(k) or {}
        # amounts are private; never logged (public repo)
        s = f"{k}={'found' if info.get('amount') is not None else 'missing'}"
        age = info.get("age_days")
        if age is not None and age > STALE_DAYS:
            s += f"(STALE {age}d)"
        return s

    log(f"[{datetime.now():%H:%M:%S}] " + " ".join(_fmt(k) for k in ("SCE", "PUD")))
    results = push(img)
    for label, status, err in results:
        log(f"  {label} -> {'HTTP ' + str(status) if not err else 'ERROR: ' + err}")
    active = [r for r in results if not (r[2] and r[2].endswith("skipping"))]
    if not active:
        log("No devices configured (set TIDBYT_TOKEN_IW and/or TIDBYT_TOKEN_MANSON).")
        return 1
    return 1 if any(r[2] and not r[2].endswith("skipping") for r in results) else 0


if __name__ == "__main__":
    sys.exit(run_once(demo="--demo" in sys.argv))
