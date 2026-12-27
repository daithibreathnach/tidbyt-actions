#!/usr/bin/env python3
"""
Bitcoin / Ethereum Tidbyt display -- slot `btcprice`.

A spinning coin per currency; the price runs along the last 24 hours of its own chart and
lands on the live figure. Starry night when it is up 5 %+, rain when it is down 5 %+.
Data (free, no key): CoinGecko price + 24 h change (Coinbase spot as fallback), Coinbase
15-minute candles for the chart. Stateless.
"""
import json
import math
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import pixelfont as P, stage as S, tidbyt, weatherart as A, web  # noqa: E402

INSTALLATION_ID = "btcprice"
COINS = [("BTC", "bitcoin", (247, 147, 26)), ("ETH", "ethereum", (140, 160, 250))]


def _get(url):
    with web.urlopen(urllib.request.Request(url, headers={"User-Agent": "btc-tidbyt/2.0"}), timeout=15) as r:
        return json.load(r)


def _day(ticker):
    """Closing prices of the last 24 h, oldest first; [] when Coinbase won't say."""
    try:
        rows = _get(f"https://api.exchange.coinbase.com/products/{ticker}-USD/candles?granularity=900")
        return [float(r[4]) for r in sorted(rows)[-97:]]
    except Exception:
        return []


def get_data():
    out = {}
    try:
        d = _get("https://api.coingecko.com/api/v3/simple/price?ids=" + ",".join(c[1] for c in COINS)
                 + "&vs_currencies=usd&include_24hr_change=true")
        for t, cid, _ in COINS:
            out[t] = {"price": float(d[cid]["usd"]), "change": d[cid].get("usd_24h_change")}
    except Exception:
        for t, _, _ in COINS:
            out[t] = {"price": float(_get(f"https://api.coinbase.com/v2/prices/{t}-USD/spot")["data"]["amount"]), "change": None}
    for t in out:
        day = _day(t)
        out[t]["day"] = day[:-1] + [out[t]["price"]] if len(day) > 10 else []
        if out[t]["change"] is None and out[t]["day"]:
            out[t]["change"] = (out[t]["price"] / day[0] - 1) * 100
    return out


def _coin(d, ticker, col, f):
    c = math.cos(f * .11)
    hw, cx, cy = abs(c) * 7, 8, 8
    if ticker == "BTC":
        d.ellipse([cx - hw + (1 if c > 0 else -1), cy - 7, cx + hw + (1 if c > 0 else -1), cy + 7], fill=A.mix(col, (0, 0, 0), .55))
        d.ellipse([cx - hw, cy - 7, cx + hw, cy + 7], fill=col)
        if hw > 4:
            P.text(d, 6, 5, "B", (255, 255, 255))
            d.point([(7, 3), (9, 3), (7, 12), (9, 12)], fill=(255, 255, 255))
    else:                                                        # the two-part diamond
        for j in range(-7, 8):
            w = hw * .75 * (1 - abs(j) / 8)
            if j != 2:
                shade = A.mix(col, (255, 255, 255), .35) if j < 2 else A.mix(col, (0, 0, 0), .25)
                d.line([cx - w, cy + j, cx, cy + j], fill=shade)
                d.line([cx, cy + j, cx + w, cy + j], fill=A.mix(shade, (0, 0, 0), .35))


def scene(ticker, col, info, n=88):
    price, chg, day = info["price"], info["change"], info["day"]
    tone = S.WHITE if chg is None else S.GREEN if chg >= 0 else S.RED
    out = []
    for f in range(n):
        img, d = S.canvas()
        if chg is not None and chg >= 5:
            A.stars(d, 64, 18, f, 0, 22)
        elif chg is not None and chg <= -5:
            A.falling(d, 19, 18, f, "RAIN", 10, 9)
        k = S.ease(f / 44) if day else 1
        now = day[round(k * (len(day) - 1))] if day and k < 1 else price
        pct = chg if k == 1 or not day else (now / day[0] - 1) * 100
        _coin(d, ticker, col, f)
        s = f"${now:,.0f}" if now >= 100 else f"${now:,.2f}"
        S.prose_r(d, 1, s, S.WHITE, 62)
        if pct is not None:
            t, c = f"{abs(pct):.1f}%", S.GREEN if pct >= 0 else S.RED
            S.prose_r(d, 10, t, c, 62)
            S.arrow(d, 62 - P.prose_w(t) - 7, 12 + (f // 6 % 2 if f > 44 else 0) * (-1 if pct >= 0 else 1), pct >= 0, c)
        if day:
            S.plot(d, day, (0, 19, 63, 31), k, tone, f)
        else:
            S.text_c(d, 22, ticker, col)
        out.append(img)
    return out


def frames(data):
    return S.join(*(scene(t, col, data[t]) for t, _, col in COINS))


def run_once(log=print):
    try:
        data = get_data()
    except Exception as e:
        log(f"  data unavailable ({e}) - skipping push")
        return 1
    log(" | ".join(f"{t} ${v['price']:,.0f}" + (f" {v['change']:+.1f}%" if v["change"] is not None else "")
                   + ("" if v["day"] else " (no chart)") for t, v in data.items()))
    return tidbyt.show(frames(data), INSTALLATION_ID, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
