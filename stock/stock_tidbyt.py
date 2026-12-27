#!/usr/bin/env python3
"""
Microsoft share price Tidbyt display -- slot `msftstock`.

Scene 1: the four-pane window, the price, and the latest trading day's line against the
previous close (dotted). Scene 2: the last five trading days. When the market is shut it says
so, with the day the price is from, so a weekend price doesn't look stuck.
Data: Yahoo Finance chart feed, one request, no key. Stateless.
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.request
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import pixelfont as P, stage as S, tidbyt, web  # noqa: E402

TICKER = "MSFT"
INSTALLATION_ID = "msftstock"
NEW_YORK = ZoneInfo("America/New_York")
PANES = [(0, 0, (242, 80, 34)), (6, 0, (127, 186, 0)), (0, 6, (0, 164, 239)), (6, 6, (255, 185, 0))]


def get_quote(ticker=TICKER):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?interval=15m&range=5d"
    with web.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=15) as r:
        return parse(json.load(r)["chart"]["result"][0], time.time())


def parse(res, now):
    m, days = res["meta"], {}
    for t, c in zip(res["timestamp"], res["indicators"]["quote"][0]["close"]):
        if c is not None:
            days.setdefault(dt.datetime.fromtimestamp(t, NEW_YORK).date(), []).append(c)
    dates = sorted(days)
    last, price = dates[-1], m["regularMarketPrice"]
    prev = m.get("previousClose") or (days[dates[-2]][-1] if len(dates) > 1 else m["chartPreviousClose"])
    reg = (m.get("currentTradingPeriod") or {}).get("regular") or {}
    fresh = now - m.get("regularMarketTime", 0) < 1800
    return {"price": price, "prev": prev, "today": [prev] + days[last] + [price], "last": last,
            "week": [days[x] for x in dates], "before": m.get("chartPreviousClose") or days[dates[0]][0],
            "open": reg.get("start", 0) <= now < reg.get("end", 0) and fresh}


def _logo(d, x, y, f):
    for i, (dx, dy, col) in enumerate(PANES):
        q = S.ease((f - i * 4) / 10)
        w = round(4 * q)
        if q > 0:
            d.rectangle([x + dx + 2 - w // 2, y + dy, x + dx + 2 - w // 2 + w, y + dy + 4], fill=col)


def scene_day(q, n=96):
    up = q["price"] >= q["prev"]
    col, pct = S.GREEN if up else S.RED, (q["price"] / q["prev"] - 1) * 100
    out = []
    for f in range(n):
        img, d = S.canvas()
        k = S.ease((f - 6) / 40)
        _logo(d, 1, 2, f)
        S.prose_r(d, 1, f"{q['today'][round(k * (len(q['today']) - 1))]:,.2f}", S.WHITE, 62)
        t = f"{abs(pct):.2f}%"
        if k == 1:
            S.prose_r(d, 10, t, col, 62)
            S.arrow(d, 62 - P.prose_w(t) - 7, 12 + (f // 6 % 2) * (-1 if up else 1), up, col)
        else:
            S.text_r(d, 10, TICKER, S.DIM, 62)
        S.plot(d, q["today"], (0, 19, 63, 31), k, col, f, q["prev"])
        out.append(img)
    return out


def scene_week(q, n=80):
    first = q["before"]
    vals, marks = [first], []
    for day in q["week"]:
        marks.append(len(vals))
        vals += day
    vals.append(q["price"])
    up = q["price"] >= first
    col, pct = S.GREEN if up else S.RED, (q["price"] / first - 1) * 100
    tag = f"{q['last']:%a} close"
    out = []
    for f in range(n):
        img, d = S.canvas()
        k = S.ease(f / 34)
        P.prose(d, 1, 1, f"{len(q['week'])} days", S.DIM)
        t = f"{pct:+.1f}%"
        S.prose_r(d, 1, t, col, 62)
        if q["open"]:
            d.ellipse([1, 12, 4, 15], fill=S.GREEN if f % 20 < 12 else (20, 80, 45))
            P.prose(d, 7, 10, "OPEN NOW", S.GREEN)
        else:
            P.prose(d, 1, 10, tag, S.AMBER)
        for m in marks[1:]:
            x = round(m / (len(vals) - 1) * 63)
            d.line([x, 19, x, 31], fill=(34, 38, 50))
        S.plot(d, vals, (0, 19, 63, 31), k, col, f)
        out.append(img)
    return out


def run_once(log=print):
    try:
        q = get_quote()
    except Exception as e:
        log(f"  quote fetch failed ({e}) - skipping push")
        return 1
    log(f"{TICKER} {q['price']:.2f} ({'UP' if q['price'] >= q['prev'] else 'DOWN'}), market "
        f"{'open' if q['open'] else 'shut'}, last traded {q['last']}")
    return tidbyt.show(S.join(scene_day(q), scene_week(q)), INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
