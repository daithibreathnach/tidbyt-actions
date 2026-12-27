#!/usr/bin/env python3
"""
WA mountain pass Tidbyt display -- slot `passes`.

One animated scene per pass (Stevens, then Blewett): the pass name and current
temperature on top, a little mountain road with live weather in the middle, and
the driving rule for right now at the bottom, with the snow due in the next 24 h.
Both passes always use the same layout: in snow season each shows its snow figure,
even when it is +0cm, and a rule with a second half flips to it part-way.

    OPEN     green   no restrictions
    TIRES    amber   traction tires (flips to ADVISED or REQ'D)
    CHAINS   orange  chains required (flips to AWD OK when all wheel drive is exempt)
    CLOSED   red     road closed; the car waits at a barrier
    NOTICE   amber   a message this app does not recognise -- check WSDOT

If the two directions differ, the worse one is shown with its letter (CLOSED W).

Status: WSDOT's public ArcGIS mountain-pass FeatureServer (no API key).
Weather: Open-Meteo at the summit (no API key; modelled, not a roadside sensor).
If the weather is unavailable the road status still goes out without it.
"""
import os
import re
import sys
import json
import random
import urllib.request
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib import tidbyt, web  # noqa: E402

INSTALLATION_ID = "passes"

# label, substring of WSDOT PassName, summit lat/lon, ridge line [(x, y)...]
PASSES = [
    ("STEVENS", "Stevens", 47.745, -121.093,
     [(0, 19), (7, 13), (11, 16), (20, 8), (26, 14), (31, 11), (38, 18), (47, 9), (54, 15), (58, 12), (63, 17)]),
    ("BLEWETT", "Blewett", 47.335, -120.581,
     [(0, 15), (8, 12), (17, 15), (27, 11), (36, 13), (45, 17), (54, 13), (63, 16)]),
]

WSDOT_URL = ("https://data.wsdot.wa.gov/arcgis/rest/services/TravelInformation/"
             "TravelInfoMtPassReports/FeatureServer/0/query?where=1%3D1&outFields="
             "PassName,Weather,RoadCondition,TravelDirection1,PublicMessage1,"
             "TravelDirection2,PublicMessage2&f=json")

FRAME_MS = 100
SCENE = 45            # frames per pass (4.5 s)
ROAD_Y = 22

GREEN  = (70, 210, 110)
AMBER  = (250, 190, 40)
ORANGE = (255, 125, 25)
RED    = (240, 55, 55)
WHITE  = (236, 240, 245)
COLD   = (100, 170, 250)
DIM    = (120, 130, 145)

OPEN, NOTICE, TIRES, CHAINS_AWD, CHAINS, CLOSED = range(6)
STYLE = {OPEN: ("OPEN", GREEN), NOTICE: ("NOTICE", AMBER), TIRES: ("TIRES", AMBER),
         CHAINS_AWD: ("CHAINS", ORANGE), CHAINS: ("CHAINS", ORANGE), CLOSED: ("CLOSED", RED)}


# --- road status -------------------------------------------------------------
# "right lane closed" is not a closed pass, but "all lanes closed" is.
_PARTIAL = re.compile(r"(?<!all )(?<!both )\b(?:lanes?|shoulders?|ramps?|rest areas?|chain-?up areas?)"
                      r"\b[^.;,]{0,25}\bclosed")


def _is_closed(text):
    return "closed" in _PARTIAL.sub(" ", (text or "").lower())


def classify(message):
    """One direction's WSDOT message -> restriction level."""
    t = " ".join((message or "").lower().split())
    if _is_closed(t):
        return CLOSED
    # The truck-only chain rule (over 10,000 lb) does not apply to a car.
    car = re.sub(r"chains required on vehicles over [\d,]+[^.;]*", " ", t)
    if "chains required" in car:
        return CHAINS_AWD if re.search(r"except all[- ]wheel", car) else CHAINS
    if "traction tire" in car or "chains" in car:
        return TIRES
    rest = re.sub(r"oversize vehicles prohibited|no restrictions?|\bnone\b|[\s.,;]", "", car)
    return NOTICE if rest else OPEN


def status_of(attrs):
    """(level, direction letter or '') -- the worse direction wins."""
    if _is_closed(attrs.get("RoadCondition")):
        return CLOSED, ""
    a, b = classify(attrs.get("PublicMessage1")), classify(attrs.get("PublicMessage2"))
    if a == b:
        return a, ""
    side = attrs.get("TravelDirection1") if a > b else attrs.get("TravelDirection2")
    return max(a, b), (side or "")[:1].upper()


def second_word(level, attrs):
    """(word, colour) the rule flips to half-way through, or None."""
    if level == CHAINS_AWD:
        return "AWD OK", GREEN
    if level == TIRES:
        said = f"{attrs.get('PublicMessage1')} {attrs.get('PublicMessage2')}".lower()
        said = re.sub(r"chains required on vehicles over [\d,]+[^.;]*", " ", said)     # trucks only
        if "required" in said:
            return "REQ'D", AMBER
        if "advised" in said:
            return "ADVISED", AMBER
    return None


def snow_season(status, weather):
    """True if either pass has snow about, so both show a snow figure or neither does."""
    return any(wx["snow24"] >= .5 or wx["temp"] <= 2 for wx in weather.values()) or any(
        "snow" in str((a or {}).get("RoadCondition")).lower() for a in status.values())


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "tidbyt-actions"})
    with web.urlopen(req, timeout=20) as r:
        return json.load(r)


def fetch_status():
    """Pass label -> WSDOT attributes, or None if the pass is missing."""
    feats = [f["attributes"] for f in _get(WSDOT_URL).get("features", [])]
    if not feats:
        raise ValueError("no passes in reply")
    return {label: next((a for a in feats if match.lower() in str(a.get("PassName", "")).lower()), None)
            for label, match, *_ in PASSES}


def fetch_weather():
    """Pass label -> {temp, code, wind, day, snow24}; snow24 is cm over the next 24 h."""
    lats = ",".join(str(p[2]) for p in PASSES)
    lons = ",".join(str(p[3]) for p in PASSES)
    data = _get("https://api.open-meteo.com/v1/forecast?latitude=" + lats + "&longitude=" + lons
                + "&current=temperature_2m,weather_code,wind_speed_10m,is_day"
                  "&hourly=snowfall&forecast_hours=24&timezone=America%2FLos_Angeles")
    out = {}
    for (label, *_), d in zip(PASSES, data):
        c = d["current"]
        out[label] = {"temp": c["temperature_2m"], "code": c["weather_code"],
                      "wind": c["wind_speed_10m"] or 0, "day": bool(c["is_day"]),
                      "snow24": sum(v or 0 for v in d["hourly"]["snowfall"])}
    return out


def sky_kind(wx, attrs):
    """snow / rain / fog / cloud / clear, from Open-Meteo or else WSDOT's wording."""
    if wx:
        c = wx["code"]
        if 71 <= c <= 77 or c in (85, 86):
            return "snow"
        if 51 <= c <= 67 or 80 <= c <= 82 or c >= 95:
            return "rain"
        return "fog" if c in (45, 48) else "cloud" if c in (2, 3) else "clear"
    t = str((attrs or {}).get("Weather") or "").lower()
    return "snow" if "snow" in t else "rain" if "rain" in t else "cloud"


# --- pixel text: drawn by hand so it is crisp and identical on every machine ---
_BIG = {   # 7 px tall
    "A": "01110 10001 10001 11111 10001 10001 10001", "B": "11110 10001 10001 11110 10001 10001 11110",
    "C": "01110 10001 10000 10000 10000 10001 01110", "D": "11110 10001 10001 10001 10001 10001 11110",
    "E": "11111 10000 10000 11110 10000 10000 11111", "H": "10001 10001 10001 11111 10001 10001 10001",
    "I": "111 010 010 010 010 010 111", "K": "10001 10010 10100 11000 10100 10010 10001",
    "L": "1000 1000 1000 1000 1000 1000 1111", "N": "10001 11001 11001 10101 10011 10011 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110", "P": "11110 10001 10001 11110 10000 10000 10000",
    "R": "11110 10001 10001 11110 10100 10010 10001", "S": "01111 10000 10000 01110 00001 00001 11110",
    "T": "11111 00100 00100 00100 00100 00100 00100", "V": "10001 10001 10001 10001 10001 01010 00100",
    "W": "10001 10001 10001 10101 10101 10101 01010", "Q": "01110 10001 10001 10001 10101 10010 01101",
    "'": "1 1 0 0 0 0 0", " ": "00 00 00 00 00 00 00",
}
_SMALL = {  # 5 px tall
    "0": "111 101 101 101 111", "1": "010 110 010 010 111", "2": "111 001 111 100 111",
    "3": "111 001 111 001 111", "4": "101 101 111 001 001", "5": "111 100 111 001 111",
    "6": "111 100 111 101 111", "7": "111 001 001 010 010", "8": "111 101 111 101 111",
    "9": "111 101 111 001 111", "-": "00 00 11 00 00", "\u00b0": "11 11 00 00 00",
    "c": "000 111 100 100 111", "m": "00000 11111 10101 10101 10101", "+": "000 010 111 010 000",
}


def text_w(s, face):
    return sum(len(face[c].split()[0]) + 1 for c in s) - 1


def text(d, x, y, s, face, col):
    for c in s:
        rows = face[c].split()
        d.point([(x + i, y + j) for j, r in enumerate(rows) for i, p in enumerate(r) if p == "1"], fill=col)
        x += len(rows[0]) + 1


# --- scenery -----------------------------------------------------------------
def _ridge_y(ridge, x):
    for (x0, y0), (x1, y1) in zip(ridge, ridge[1:]):
        if x0 <= x <= x1:
            return round(y0 + (y1 - y0) * (x - x0) / (x1 - x0))
    return ridge[-1][1]


def _backdrop(ridge, kind, day, snowy):
    """Everything in the scene that does not move."""
    img = Image.new("RGB", (tidbyt.W, tidbyt.H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    clear = kind == "clear"
    sky = ((18, 60, 120) if clear else (30, 38, 52)) if day else (4, 7, 20)
    d.rectangle([0, 8, 63, ROAD_Y], fill=sky)
    if clear and day:
        d.ellipse([53, 9, 58, 14], fill=(250, 205, 60))
    elif clear:
        d.point([(3, 9), (14, 10), (29, 9), (36, 12), (43, 10), (61, 9)], fill=(170, 180, 210))
        d.ellipse([52, 9, 56, 13], fill=(225, 228, 210))
        d.ellipse([54, 8, 58, 12], fill=sky)
    rock = (58, 70, 92) if day else (38, 47, 68)
    cap = (222, 232, 245) if day else (165, 180, 210)
    for x in range(64):
        top = _ridge_y(ridge, x)
        d.line([x, top, x, ROAD_Y - 1], fill=rock)
        depth = (7 if snowy else 3) - max(0, top - 8) // 2 + (x * 7 % 3) - 1
        if depth > 0:
            d.line([x, top, x, min(ROAD_Y - 1, top + depth - 1)], fill=cap)
    for x in (4, 14, 24, 35, 43, 51, 60):                 # roadside pines
        d.point([(x, 18)], fill=cap if snowy else (30, 105, 62))
        d.line([x - 1, 20, x + 1, 20], fill=(30, 105, 62))
        d.line([x, 19, x, 21], fill=(30, 105, 62))
    d.rectangle([0, ROAD_Y, 63, ROAD_Y + 1], fill=(175, 188, 205) if snowy else (75, 78, 86))
    return img


def _car(d, x, brake=False):
    y = ROAD_Y - 3
    d.line([x + 2, y, x + 4, y], fill=(150, 205, 235))
    d.rectangle([x, y + 1, x + 6, y + 2], fill=(60, 135, 245))
    d.point([(x, y + 1)], fill=RED if brake else (150, 40, 40))
    d.point([(x + 6, y + 1)], fill=(255, 240, 170))
    d.point([(x + 1, y + 3), (x + 5, y + 3)], fill=(15, 15, 18))


def _plow(d, x, f):
    y = ROAD_Y - 4
    d.rectangle([x, y + 1, x + 5, y + 3], fill=(245, 130, 20))
    d.rectangle([x + 6, y, x + 8, y + 3], fill=(245, 130, 20))
    d.point([(x + 8, y + 1)], fill=(150, 205, 235))
    d.point([(x + 7, y - 1)], fill=(255, 220, 60) if f // 3 % 2 else (110, 70, 10))
    d.line([x + 10, y + 1, x + 10, y + 4], fill=(210, 215, 220))
    d.point([(x + 1, y + 4), (x + 7, y + 4)], fill=(15, 15, 18))
    d.point([(x + 11 + f % 3, y + 3 - f % 2), (x + 12, y + 4)], fill=WHITE)   # snow it throws


def _barrier(d, f):
    y = ROAD_Y - 4
    for i in range(12):
        d.line([40 + i, y, 40 + i, y + 1], fill=RED if i // 3 % 2 == 0 else WHITE)
    for x in (41, 50):
        d.line([x, y + 2, x, y + 4], fill=(150, 155, 165))
    d.point([(40, y - 1), (51, y - 1)], fill=(255, 60, 60) if f // 4 % 2 else (70, 10, 10))


def _weather(d, kind, wind, heavy, flakes, f):
    span = ROAD_Y - 8
    if kind == "snow":
        drift = min(1.2, wind / 30)
        for x, y, v in flakes[:26 if heavy else 14]:
            d.point([(int(x + f * drift) % 64, 8 + int(y + f * v) % span)], fill=WHITE)
    elif kind == "rain":
        for x, y, v in flakes[:14]:
            yy = 8 + int(y + f * (v + 1.2)) % (span - 1)
            d.line([int(x) % 64, yy, int(x) % 64, yy + 1], fill=(90, 150, 235))
    elif kind == "fog":
        for i, y in enumerate((12, 16, 19)):
            x = (i * 23 + f // 2) % 90 - 26
            d.line([x, y, x + 26, y], fill=(130, 138, 150))
    elif kind == "cloud":
        for x0, y in ((6, 9), (40, 10)):
            x = (x0 + f // 4) % 80 - 12
            d.rectangle([x, y + 1, x + 11, y + 2], fill=(125, 134, 150))
            d.rectangle([x + 3, y, x + 8, y], fill=(125, 134, 150))


def scene(label, ridge, attrs, wx, show_snow=False):
    """All frames for one pass. `show_snow` puts the 24 h snow figure up even if it is +0cm."""
    level, side = status_of(attrs) if attrs else (None, "")
    word, col = STYLE[level] if attrs else ("NO DATA", DIM)
    kind = sky_kind(wx, attrs)
    snow24 = wx["snow24"] if wx else 0
    road = str((attrs or {}).get("RoadCondition") or "").lower()
    snowy = kind == "snow" or "snow" in road or "ice" in road.split()
    base = _backdrop(ridge, kind, wx["day"] if wx else True, snowy)
    d = ImageDraw.Draw(base)
    text(d, 1, 0, label, _BIG, WHITE)
    if wx:
        t = round(wx["temp"])
        s = f"{t}\u00b0"
        text(d, 63 - text_w(s, _SMALL), 1, s, _SMALL, COLD if t <= 0 else AMBER if t > 22 else GREEN)
    if side:
        word += " " + side
    second = second_word(level, attrs) if attrs and not side else None
    if wx and (show_snow or snow24 >= .5):
        s = f"+{round(snow24)}cm"
        widest = max(text_w(w, _BIG) for w in (word, second[0] if second else ""))
        if widest + text_w(s, _SMALL) + 3 <= 64:
            text(d, 63 - text_w(s, _SMALL), 26, s, _SMALL, WHITE)

    rng = random.Random(label)
    flakes = [(rng.random() * 64, rng.random() * 14, 0.35 + rng.random() * 0.5) for _ in range(26)]
    frames = []
    for f in range(SCENE):
        img = base.copy()
        d = ImageDraw.Draw(img)
        if level == CLOSED:
            x = min(30, -7 + f * 2)
            _car(d, x, brake=x == 30)
            _barrier(d, f)
        elif attrs:
            x = round(f * 88 / SCENE)
            if snowy:                        # the plow clears the way for the car
                _plow(d, x - 13, f)
                _car(d, x - 24)
            else:
                _car(d, x - 12)
        _weather(d, kind, wx["wind"] if wx else 0, snow24 >= 10, flakes, f)
        w, c = second if second and f >= SCENE // 2 else (word, col)
        text(d, 1, 25, w, _BIG, c)
        frames.append(img)
    return frames


def build_frames(status, weather):
    snow = snow_season(status, weather)
    return [fr for label, _m, _la, _lo, ridge in PASSES
            for fr in scene(label, ridge, status.get(label), weather.get(label), snow)]


def run_once(log=print):
    try:
        status = fetch_status()
    except Exception as e:
        log(f"  WSDOT unreachable ({e}) - skipping push")
        return 1
    try:
        weather = fetch_weather()
    except Exception as e:
        log(f"  Open-Meteo unreachable ({e}) - showing road status only")
        weather = {}
    for label, *_ in PASSES:
        a, wx = status[label], weather.get(label)
        if a is None:
            log(f"passes: {label} missing from WSDOT feed")
            continue
        level, side = status_of(a)
        log(f"passes: {label} {STYLE[level][0]} {side}".rstrip()
            + (f" {wx['temp']}C snow24={wx['snow24']:.0f}cm" if wx else "")
            + f" | {a.get('PublicMessage1')} / {a.get('PublicMessage2')}")
    frames = build_frames(status, weather)
    if os.environ.get("SAVE_PREVIEW"):
        frames[SCENE // 3].save("preview.png")
    # PIN_FOREGROUND=<device label> shows the card on that one display right now.
    pin = os.environ.get("PIN_FOREGROUND")
    if pin:
        return tidbyt.push_frames(frames, INSTALLATION_ID, frame_ms=FRAME_MS,
                                  background=False, only=pin, log=log)
    return tidbyt.push_frames(frames, INSTALLATION_ID, frame_ms=FRAME_MS, log=log)


if __name__ == "__main__":
    sys.exit(run_once())
