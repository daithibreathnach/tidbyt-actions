#!/usr/bin/env python3
"""
Utility bills Tidbyt display -- slot `utilitybills`.

The latest electricity bill for both homes, each with where its power comes from: the desert
line from SCE, the Columbia dams for Chelan PUD. A red amount means no new bill has arrived
for over 35 days; green is a credit. Amounts are drawn, never logged (the log is public).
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
import time
import imaplib
import math
import email
import re
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import pixelfont as P, stage as S, tidbyt, weatherart as A  # noqa: E402

INSTALLATION_ID = "utilitybills"
STALE_DAYS = 35

# A solar credit arrives as "$-16.99" (or "-$16.99"): the sign may sit either side of the $.
MONEY = r"([-\u2212]?)\$\s*([-\u2212]?)\s*([\d,]+\.\d{2})"

BILLS = [
    {
        "key": "SCE", "place": "Desert", "color": (255, 170, 70),
        "gmail": 'sce@message.sce.com',
        "amt_re": r"(?:amount due|total amount due|please pay)[^$]*?" + MONEY,
        "due_re": r"due (?:date|by)[:\s]*([0-9]{1,2}/[0-9]{1,2}(?:/[0-9]{2,4})?)",
    },
    {
        "key": "PUD", "place": "Manson", "color": (120, 190, 255),
        "gmail": '"Chelan County PUD bill is available"',
        "amt_re": r"amount due[:\s]*" + MONEY,
        "due_re": r"due date[:\s]*([0-9]{1,2}/[0-9]{1,2}/[0-9]{2,4})",
    },
]

GMAIL_USER = os.environ.get("GMAIL_USER", "")
GMAIL_APP_PASSWORD = os.environ.get("GMAIL_APP_PASSWORD", "")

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


def money(m):
    """Signed amount from a MONEY match; negative = the utility owes you."""
    v = float(m.group(3).replace(",", ""))
    return -v if m.group(1) or m.group(2) else v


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
                        res["amount"] = money(m)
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


def due_text(due):
    """'08/09/2026' -> 'due 9 Aug'."""
    try:
        m, d = (int(x) for x in due.split("/")[:2])
        return f"due {d} {datetime(2000, m, 1):%b}"
    except (AttributeError, ValueError):
        return ""


def _pylons(d, f):
    """SCE: a transmission line across the desert, current running along it."""
    A.sky(d, 22, 32, 1)
    A.sun(d, 5, 5, 2, f)
    A.ridge(d, 22, 27, [(6, 8, .6), (18, 11, .7)], (150, 104, 92))
    d.rectangle([0, 27, 21, 31], fill=(206, 168, 112))
    for x, h in ((4, 14), (17, 17)):
        c = (60, 64, 78)
        d.line([x - 2, 30, x, 30 - h], fill=c)
        d.line([x + 2, 30, x, 30 - h], fill=c)
        for y in range(30 - h + 3, 30, 4):
            d.line([x - 1, y, x + 1, y], fill=c)
        d.line([x - 3, 31 - h, x + 3, 31 - h], fill=c)
    for x in range(22):
        y = 17 - x * .2 + 2.2 * math.sin(math.pi * ((x - 4) % 13) / 13)
        d.point([(x, round(y))], fill=(255, 250, 150) if (x - f) % 11 < 2 else (60, 64, 78))


def _dam(d, f):
    """Chelan PUD: water over the dam, the turbine turning."""
    A.sky(d, 22, 12, 1)
    A.ridge(d, 22, 12, [(4, 8, .5), (17, 10, .6)], (74, 104, 78), 0)
    A.water(d, 22, 9, 13, f, 1)
    d.rectangle([0, 13, 21, 31], fill=(150, 154, 164))
    for x in (3, 9, 15):
        d.rectangle([x, 14, x + 3, 25], fill=(90, 170, 240))
        for y in range(14, 26):
            if (y - f // 2 + x) % 5 < 2:
                d.line([x, y, x + 3, y], fill=(220, 240, 255))
    d.rectangle([0, 26, 21, 31], fill=(40, 110, 190))
    for x in range(22):
        if (x * 5 + f // 3) % 4 < 2:
            d.point([(x, 26)], fill=(230, 244, 255))
    a = f * .22
    d.ellipse([7, 24, 14, 31], fill=(30, 40, 60))
    for i in range(4):
        d.line([10.5, 27.5, 10.5 + 3 * math.cos(a + i * math.pi / 2), 27.5 + 3 * math.sin(a + i * math.pi / 2)], fill=(255, 224, 110))


BILLS[0]["art"], BILLS[1]["art"] = _pylons, _dam


def scene(b, info, n=88):
    amt, age, due = info.get("amount"), info.get("age_days"), due_text(info.get("due"))
    credit = amt is not None and amt < 0
    stale, out = amt is not None and age is not None and age > STALE_DAYS, []
    for f in range(n):
        img, d = S.canvas()
        b["art"](d, f)
        d.rectangle([22, 0, 63, 31], fill=(0, 0, 0))
        S.prose_c(d, 0, b["place"], b["color"], 23)
        sign = "-" if credit else ""
        s = "--" if amt is None else f"{sign}${abs(amt) * S.ease(f / 34):,.2f}"
        full = "--" if amt is None else f"{sign}${abs(amt):,.2f}"
        if P.prose_w(full) > 40:
            s, full = s.rsplit(".", 1)[0], full.rsplit(".", 1)[0]
        S.tall(d, 63 - P.prose_w(s) if amt is not None else 40, 9, s, S.RED if stale else S.GREEN if credit else S.WHITE if amt is not None else S.DIM)
        if stale and f % 30 < 15:
            S.prose_c(d, 24, "old bill", S.RED, 23)
        elif credit and f > 30:
            S.prose_c(d, 24, "credit", S.GREEN, 23)
        elif due and f > 30:                                     # "due", then the date
            S.prose_c(d, 24, due[:3] if f < 48 else due[4:], S.AMBER, 23)
        out.append(img)
    return out


def frames(bills):
    return S.join(*(scene(b, bills.get(b["key"]) or {}) for b in BILLS))


def demo_state():
    return {"SCE": {"amount": 142.50, "due": "08/09/2026"},
            "PUD": {"amount": 159.15, "due": "08/11/2026"}}


def run_once(log=print, demo=False):
    try:
        bills = demo_state() if demo else fetch_bills()
    except Exception as e:
        log(f"  bills unavailable ({e}) - skipping push")
        return 1

    def _fmt(k):
        info = bills.get(k) or {}
        # amounts are private; never logged (public repo)
        s = f"{k}={'found' if info.get('amount') is not None else 'missing'}"
        age = info.get("age_days")
        if age is not None and age > STALE_DAYS:
            s += f"(STALE {age}d)"
        return s

    log(" ".join(_fmt(k) for k in ("SCE", "PUD")))
    return tidbyt.show(frames(bills), INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once(demo="--demo" in sys.argv))
