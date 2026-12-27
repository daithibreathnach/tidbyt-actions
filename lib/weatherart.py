"""
Live weather as pixel scenery, shared by the weather and pool cards.

  fetch(places)                 current + next 24 h from Open-Meteo (free, no key), one request
  sky / clouds / falling ...    layers drawn from the data; each takes the picture's own w, h
  manson / desert / dublin      the three places
"""
import datetime as dt
import json
import math
import random
import urllib.request

from lib import web

RAIN = (95, 165, 245)
SNOW = (240, 245, 252)


# --- data ----------------------------------------------------------------------
def kind(code):
    c = -1 if code is None else code
    return ("CLEAR" if c in (0, 1) else "FOG" if c in (45, 48) else "SNOW" if 71 <= c <= 77 or c in (85, 86)
            else "RAIN" if 51 <= c <= 67 or 80 <= c <= 82 else "STORM" if c >= 95 else "CLOUDY")


def daylight(now, rise, sset):
    """0 = night, about .3 = sunrise / sunset, 1 = full day."""
    dusk = dt.timedelta(minutes=45)
    if rise <= now <= sset:
        return .3 + .7 * min(1, 2 * math.sin(math.pi * ((now - rise) / (sset - rise))))
    gap = min(abs(now - rise), abs(now - sset))
    return max(0, .3 * (1 - gap / dusk))


def fetch(places):
    """[(lat, lon)] -> one dict per place, Celsius, km/h, cm of snow, mm of rain."""
    url = ("https://api.open-meteo.com/v1/forecast?latitude=" + ",".join(str(p[0]) for p in places)
           + "&longitude=" + ",".join(str(p[1]) for p in places)
           + "&current=temperature_2m,apparent_temperature,weather_code,wind_speed_10m,cloud_cover,snow_depth"
             "&hourly=temperature_2m,weather_code,snowfall,rain,showers,is_day"
             "&daily=sunrise,sunset&timezone=auto&forecast_days=3")
    req = urllib.request.Request(url, headers={"User-Agent": "tidbyt-actions"})
    with web.urlopen(req, timeout=15) as r:
        data = json.load(r)
    out = []
    for p in data if isinstance(data, list) else [data]:
        cur, hr, day = p["current"], p["hourly"], p["daily"]
        now = dt.datetime.fromisoformat(cur["time"])
        rise, sset = (dt.datetime.fromisoformat(day[k][0]) for k in ("sunrise", "sunset"))
        i = next(n for n, t in enumerate(hr["time"]) if dt.datetime.fromisoformat(t) > now)
        nxt = lambda key: [v if v is not None else 0 for v in hr[key][i:i + 24]]
        out.append({
            "temp": cur["temperature_2m"], "feels": cur.get("apparent_temperature"),
            "kind": kind(cur.get("weather_code")), "wind": cur.get("wind_speed_10m") or 0,
            "cloud": cur.get("cloud_cover") or 0, "snowy": (cur.get("snow_depth") or 0) >= .01,
            "light": daylight(now, rise, sset), "day": max(0, min(1, (now - rise) / (sset - rise))),
            "up": rise <= now <= sset, "offset": p.get("utc_offset_seconds", 0),
            "temps": [cur["temperature_2m"]] + nxt("temperature_2m"), "kinds": [kind(c) for c in nxt("weather_code")],
            "days": nxt("is_day"), "snow_cm": sum(nxt("snowfall")), "rain_mm": sum(nxt("rain")) + sum(nxt("showers")),
        })
    return out


def moon_phase(now=None):
    """0 = new, .5 = full."""
    now = now or dt.datetime.now(dt.timezone.utc)
    new = dt.datetime(2000, 1, 6, 18, 14, tzinfo=dt.timezone.utc)
    return ((now - new).total_seconds() / 86400 / 29.530588) % 1


# --- drawing -------------------------------------------------------------------
def mix(a, b, k):
    k = max(0.0, min(1.0, k))
    return tuple(round(p + (q - p) * k) for p, q in zip(a, b))


def temp_colour(c):
    stops = [(-12, (190, 170, 255)), (0, (90, 165, 255)), (10, (70, 215, 200)), (18, (110, 220, 100)),
             (26, (255, 200, 60)), (34, (255, 125, 40)), (42, (255, 60, 50))]
    if c is None:
        return (120, 130, 145)
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if c <= t1:
            return mix(c0, c1, (c - t0) / (t1 - t0))
    return stops[-1][1]


def sky(d, w, h, light, grey=0):
    """Night to dusk to midday, washed out by `grey` (0..1)."""
    for y in range(h):
        k = y / max(1, h - 1)
        night, dusk, noon = mix((3, 5, 18), (14, 18, 46), k), mix((44, 26, 84), (205, 92, 52), k), mix((22, 84, 170), (96, 168, 220), k)
        c = mix(night, dusk, light / .3) if light < .3 else mix(dusk, noon, (light - .3) / .45)
        d.line([0, y, w, y], fill=mix(c, mix((16, 18, 28), (112, 122, 138), light), grey * .75))


def stars(d, w, h, f, light, n=16):
    rng = random.Random(7)
    for _ in range(n):
        x, y, p = rng.randrange(w), rng.randrange(h), rng.randrange(20)
        if light < .2:
            d.point([(x, y)], fill=mix((50, 60, 100), (225, 230, 250), .5 + .5 * math.sin(f * .18 + p)))


def sun(d, x, y, r, f):
    for i in range(8):
        a = i * math.pi / 4 + f * .05
        q = r + 2 + (1 if (f // 5 + i) % 2 else 0)
        d.point([(round(x + math.cos(a) * q), round(y + math.sin(a) * q))], fill=(255, 170, 40))
    d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 216, 70))


def moon(d, x, y, r, phase=None):
    p = moon_phase() if phase is None else phase
    edge = math.cos(2 * math.pi * p)
    for j in range(-r, r + 1):
        half = math.sqrt(max(0, (r + .4) ** 2 - j * j))
        for i in range(-r, r + 1):
            if abs(i) <= half:
                lit = i >= edge * half if p < .5 else i <= -edge * half
                d.point([(x + i, y + j)], fill=(232, 234, 215) if lit else (38, 42, 66))


def clouds(d, w, f, cover, light, top=1, wind=8, scale=1.0):
    n = 0 if cover < 15 else max(1, round(cover / 100 * w / 13))
    rng = random.Random(4)
    for i in range(n):
        size = (5 + rng.random() * 4) * scale
        speed = .04 + min(wind, 60) * .005
        x = (rng.random() * .6 + i) * (w + 16) / n + f * speed
        x, y = x % (w + 16) - 14, top + rng.randrange(4)
        base = mix((34, 38, 58), (222, 228, 238), light)
        for dx, dy, q in ((0, 1.5, .6), (.75, 0, .85), (1.5, 1.5, .6)):
            cx, rr = x + size * dx, size * q / 1.6
            d.ellipse([cx - rr, y + dy, cx + rr, y + dy + rr * 1.5], fill=mix(base, (120, 128, 150), .25 if dx == 0 else 0))


def falling(d, w, h, f, what, wind=8, n=None):
    """Rain, snow, fog or a storm in front of the scene."""
    rng = random.Random(9)
    lean = min(wind, 60) / 60
    if what == "SNOW":
        for _ in range(n or w * h // 45):
            x, y, v, p = rng.random() * w, rng.random() * h, .25 + rng.random() * .3, rng.random() * 6
            d.point([(int((x + f * lean * .7 + math.sin(f * .1 + p) * 1.3) % w), int((y + f * v) % h))],
                    fill=SNOW if v > .38 else (165, 175, 200))
    elif what in ("RAIN", "STORM"):
        for _ in range(n or w * h // 50):
            x, y, v = rng.random() * w, rng.random() * h, 1.1 + rng.random() * .7
            px, py = (x + f * lean) % w, (y + f * v) % (h + 3)
            d.line([px, py - 2, px + lean * 2, py], fill=RAIN)
        if what == "STORM" and f % 44 in (3, 4, 8):
            x = 6 + (f // 44 * 23) % max(1, w - 10)
            d.line([x, 0, x - 3, 6, x + 1, 6, x - 3, 14], fill=(255, 245, 150))
    elif what == "FOG":
        for y in range(2, h, 4):
            off = math.sin(f * .04 + y) * 5
            for x in range(w):
                if math.sin((x + off) * .22 + y * 1.7) > -.2:
                    d.point([(x, y + (x + y) % 2)], fill=(140, 148, 162))


def ridge(d, w, base, peaks, col, snow=0):
    """Mountains: peaks are (x, height, slope). `snow` = how far the white cap reaches down."""
    for x in range(w):
        up = max(int(ph - abs(x - px) * sl + .7 * math.sin(x * 1.9)) for px, ph, sl in peaks)
        if up > 0:
            d.line([x, base - up, x, base], fill=col)
            cap = snow - (max(p[1] for p in peaks) - up) + x % 2
            if snow and cap > 0:
                d.line([x, base - up, x, base - up + min(cap, up)], fill=mix(col, SNOW, .8))


def palm(d, x, y, h, col, sway=0):
    d.line([x, y, x + sway, y - h], fill=mix(col, (120, 80, 40), .4))
    x, y = x + sway, y - h
    d.point([(x - 1, y - 1), (x, y - 1), (x + 1, y - 1), (x - 2, y - 1), (x + 2, y - 1), (x - 3, y), (x + 3, y), (x - 1, y), (x + 1, y), (x - 2, y + 1), (x + 2, y + 1)], fill=col)


def pine(d, x, y, h, col, snowy):
    for i in range(h):
        q = (i + 1) // 2 if h > 4 else i // 2
        d.line([x - q, y - h + i, x + q, y - h + i], fill=col)
        if snowy and i % 2 == 0:
            d.point([(x - q, y - h + i)], fill=SNOW)


def water(d, w, y0, y1, f, light, tint=(30, 104, 170)):
    for y in range(y0, y1 + 1):
        d.line([0, y, w, y], fill=mix((6, 14, 36), tint, light * .9 - (y - y0) * .05))
        for x in range(w):
            if math.sin(x * .55 + y * 2.1 + f * .12) > .93:
                d.point([(x, y)], fill=mix((40, 60, 110), (170, 215, 240), light))


def manson(d, w, h, f, s):
    """Lake Chelan under the Cascades."""
    L, base = s["light"], h - 6
    far = [(w * .3, h * .52, .55), (w * .78, h * .6, .6)]
    near = [(w * .05, h * .34, .4), (w * .55, h * .28, .35), (w, h * .36, .45)]
    ridge(d, w, base, far, mix((44, 52, 88), (92, 108, 142), L), max(3, h // 5) if s["temp"] < 8 or s["snowy"] else 2)
    ridge(d, w, base, near, mix((26, 38, 58), (58, 84, 68), L), round(h * .3) if s["snowy"] else 0)
    water(d, w, base, h - 1, f, L)
    for x, q in ((2, 5), (w - 4, 6)) + (((7, 4), (w - 10, 4), (w - 15, 3)) if w > 30 else ()):
        pine(d, x, h - 3, q, mix((12, 48, 40), (26, 92, 54), L), s["snowy"])


def desert(d, w, h, f, s):
    """Indian Wells: palms and the bare desert mountains."""
    L = s["light"]
    ridge(d, w, h - 4, [(w * .2, h * .5, .5), (w * .7, h * .62, .55)], mix((58, 42, 78), (150, 104, 92), L))
    d.rectangle([0, h - 4, w, h], fill=mix((74, 62, 72), (206, 168, 112), L))
    sway = round(math.sin(f * .1) * min(1, s["wind"] / 18))
    green = mix((20, 84, 58), (30, 130, 62), L)
    for x, q in ((4, 9), (w - 5, 7)) + (((13, 7), (w - 14, 10)) if w > 30 else ()):
        palm(d, x, h - 2, q, green, sway)


def dublin(d, w, h, f, s):
    """The Poolbeg chimneys over the water, and the Ha'penny Bridge when there is room."""
    L, base = s["light"], h - 5
    ridge(d, w, base, [(w * .1, h * .2, .1), (w * .8, h * .28, .14)], mix((28, 44, 56), (74, 112, 84), L))
    water(d, w, base, h - 1, f, L, (56, 92, 112))
    x0 = w - 15 if w > 30 else w // 2 - 5
    for i, x in enumerate((x0, x0 + 7)):
        top = base - round(h * .72)
        for y in range(top, base):
            red = (y - top) // 2 % 2 == 0 and y - top < 8
            d.line([x, y, x + 2, y], fill=mix((130, 36, 44), (214, 60, 56), L) if red else mix((112, 116, 138), (226, 224, 216), L))
        if L < .3 and f % 24 < 12:
            d.point([(x + 1, top - 1)], fill=(255, 50, 40))
    if w > 30:
        c = mix((140, 144, 172), (244, 246, 240), L)
        for x in range(3, 40):
            y = base - 1 - round(5 * math.sin(math.pi * (x - 3) / 36))
            d.point([(x, y), (x, y - 3)], fill=c)
            if x % 3 == 0:
                d.line([x, y - 3, x, y], fill=c)
        for x in (12, 21, 30):
            d.line([x, base - 11, x, base - 7], fill=c)
            d.point([(x, base - 12)], fill=(255, 214, 110) if L < .5 else c)


def scene(d, w, h, f, s, place):
    """The whole picture for one place, from its live weather."""
    L, grey = s["light"], 0 if s["kind"] == "CLEAR" else .5 if s["kind"] == "CLOUDY" and s["cloud"] < 80 else 1
    sky(d, w, h, L, grey)
    if grey < 1:
        stars(d, w, h // 2, f, L, w // 3)
        r = 3 if w > 30 else 2
        if s["up"]:
            sun(d, round(r + 3 + (w - 2 * r - 6) * s["day"]), round(h * .55 - h * .32 * math.sin(math.pi * s["day"])), r, f)
        else:
            moon(d, round(w * (.71 if place is dublin and w > 30 else .52)), r + 1, r)
    clouds(d, w, f, s["cloud"], L, 0 if h < 20 else 1, s["wind"], .7 if w < 30 else 1)
    place(d, w, h, f, s)
    falling(d, w, h, f, s["kind"], s["wind"])
