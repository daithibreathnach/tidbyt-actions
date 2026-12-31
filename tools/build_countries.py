#!/usr/bin/env python3
"""
Rebuild the picture data behind the `countries` card. Only needed when a country changes its
flag, name or capital: edit LIST below, then run  python tools/build_countries.py .

Writes countries/world.txt  (code|name|capital|lat|lon|map centre lat|map centre lon|map height)
       countries/flags.png  (one 62x29 tile per country, same order)
       countries/map.png    (the world at 0.25 degrees; pixel = country number, 0 sea, 255 other land)
Sources: flagcdn.com (flags), Natural Earth (shapes), Wikidata (where each capital is).
195 countries: the 193 UN members plus the two UN observer states, Vatican City and Palestine.
A "/" separates the cities of a country with more than one capital; the first goes on the map.
"""
import io
import json
import math
import os
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from PIL import Image, ImageDraw

LIST = """AF|Afghanistan|Kabul
AL|Albania|Tirana
DZ|Algeria|Algiers
AD|Andorra|Andorra la Vella
AO|Angola|Luanda
AG|Antigua and Barbuda|St John's
AR|Argentina|Buenos Aires
AM|Armenia|Yerevan
AU|Australia|Canberra
AT|Austria|Vienna
AZ|Azerbaijan|Baku
BS|Bahamas|Nassau
BH|Bahrain|Manama
BD|Bangladesh|Dhaka
BB|Barbados|Bridgetown
BY|Belarus|Minsk
BE|Belgium|Brussels
BZ|Belize|Belmopan
BJ|Benin|Porto-Novo
BT|Bhutan|Thimphu
BO|Bolivia|Sucre/La Paz
BA|Bosnia and Herzegovina|Sarajevo
BW|Botswana|Gaborone
BR|Brazil|Brasília
BN|Brunei|Bandar Seri Begawan
BG|Bulgaria|Sofia
BF|Burkina Faso|Ouagadougou
BI|Burundi|Gitega
KH|Cambodia|Phnom Penh
CM|Cameroon|Yaoundé
CA|Canada|Ottawa
CV|Cape Verde|Praia
CF|Central African Republic|Bangui
TD|Chad|N'Djamena
CL|Chile|Santiago
CN|China|Beijing
CO|Colombia|Bogotá
KM|Comoros|Moroni
CG|Congo|Brazzaville
CR|Costa Rica|San José
HR|Croatia|Zagreb
CU|Cuba|Havana
CY|Cyprus|Nicosia
CZ|Czechia|Prague
DK|Denmark|Copenhagen
DJ|Djibouti|Djibouti
DM|Dominica|Roseau
DO|Dominican Republic|Santo Domingo
CD|DR Congo|Kinshasa
EC|Ecuador|Quito
EG|Egypt|Cairo
SV|El Salvador|San Salvador
GQ|Equatorial Guinea|Ciudad de la Paz
ER|Eritrea|Asmara
EE|Estonia|Tallinn
SZ|Eswatini|Mbabane/Lobamba
ET|Ethiopia|Addis Ababa
FJ|Fiji|Suva
FI|Finland|Helsinki
FR|France|Paris
GA|Gabon|Libreville
GM|Gambia|Banjul
GE|Georgia|Tbilisi
DE|Germany|Berlin
GH|Ghana|Accra
GR|Greece|Athens
GD|Grenada|St George's
GT|Guatemala|Guatemala City
GN|Guinea|Conakry
GW|Guinea-Bissau|Bissau
GY|Guyana|Georgetown
HT|Haiti|Port-au-Prince
HN|Honduras|Tegucigalpa
HU|Hungary|Budapest
IS|Iceland|Reykjavík
IN|India|New Delhi
ID|Indonesia|Jakarta
IR|Iran|Tehran
IQ|Iraq|Baghdad
IE|Ireland|Dublin
IL|Israel|Jerusalem
IT|Italy|Rome
CI|Ivory Coast|Yamoussoukro
JM|Jamaica|Kingston
JP|Japan|Tokyo
JO|Jordan|Amman
KZ|Kazakhstan|Astana
KE|Kenya|Nairobi
KI|Kiribati|South Tarawa
KW|Kuwait|Kuwait City
KG|Kyrgyzstan|Bishkek
LA|Laos|Vientiane
LV|Latvia|Riga
LB|Lebanon|Beirut
LS|Lesotho|Maseru
LR|Liberia|Monrovia
LY|Libya|Tripoli
LI|Liechtenstein|Vaduz
LT|Lithuania|Vilnius
LU|Luxembourg|Luxembourg
MG|Madagascar|Antananarivo
MW|Malawi|Lilongwe
MY|Malaysia|Kuala Lumpur
MV|Maldives|Malé
ML|Mali|Bamako
MT|Malta|Valletta
MH|Marshall Islands|Majuro
MR|Mauritania|Nouakchott
MU|Mauritius|Port Louis
MX|Mexico|Mexico City
FM|Micronesia|Palikir
MD|Moldova|Chișinău
MC|Monaco|Monaco
MN|Mongolia|Ulaanbaatar
ME|Montenegro|Podgorica
MA|Morocco|Rabat
MZ|Mozambique|Maputo
MM|Myanmar|Naypyidaw
NA|Namibia|Windhoek
NR|Nauru|Yaren
NP|Nepal|Kathmandu
NL|Netherlands|Amsterdam
NZ|New Zealand|Wellington
NI|Nicaragua|Managua
NE|Niger|Niamey
NG|Nigeria|Abuja
KP|North Korea|Pyongyang
MK|North Macedonia|Skopje
NO|Norway|Oslo
OM|Oman|Muscat
PK|Pakistan|Islamabad
PW|Palau|Ngerulmud
PS|Palestine|Ramallah
PA|Panama|Panama City
PG|Papua New Guinea|Port Moresby
PY|Paraguay|Asunción
PE|Peru|Lima
PH|Philippines|Manila
PL|Poland|Warsaw
PT|Portugal|Lisbon
QA|Qatar|Doha
RO|Romania|Bucharest
RU|Russia|Moscow
RW|Rwanda|Kigali
KN|St Kitts and Nevis|Basseterre
LC|St Lucia|Castries
VC|St Vincent & Grenadines|Kingstown
WS|Samoa|Apia
SM|San Marino|San Marino
ST|São Tomé and Príncipe|São Tomé
SA|Saudi Arabia|Riyadh
SN|Senegal|Dakar
RS|Serbia|Belgrade
SC|Seychelles|Victoria
SL|Sierra Leone|Freetown
SG|Singapore|Singapore
SK|Slovakia|Bratislava
SI|Slovenia|Ljubljana
SB|Solomon Islands|Honiara
SO|Somalia|Mogadishu
ZA|South Africa|Pretoria/Cape Town/Bloemfontein
KR|South Korea|Seoul
SS|South Sudan|Juba
ES|Spain|Madrid
LK|Sri Lanka|Kotte/Colombo
SD|Sudan|Khartoum
SR|Suriname|Paramaribo
SE|Sweden|Stockholm
CH|Switzerland|Bern
SY|Syria|Damascus
TJ|Tajikistan|Dushanbe
TZ|Tanzania|Dodoma
TH|Thailand|Bangkok
TL|Timor-Leste|Dili
TG|Togo|Lomé
TO|Tonga|Nuku'alofa
TT|Trinidad and Tobago|Port of Spain
TN|Tunisia|Tunis
TR|Türkiye|Ankara
TM|Turkmenistan|Ashgabat
TV|Tuvalu|Funafuti
UG|Uganda|Kampala
UA|Ukraine|Kyiv
AE|United Arab Emirates|Abu Dhabi
GB|United Kingdom|London
US|United States|Washington, DC
UY|Uruguay|Montevideo
UZ|Uzbekistan|Tashkent
VU|Vanuatu|Port Vila
VA|Vatican City|Vatican City
VE|Venezuela|Caracas
VN|Vietnam|Hanoi
YE|Yemen|Sanaa
ZM|Zambia|Lusaka
ZW|Zimbabwe|Harare"""

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "countries")
UA = {"User-Agent": "tidbyt-countries/1.0 (personal use)"}
TILE = (62, 29)
STEP = 4                                    # map pixels per degree
SHAPES = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson"
QUERY = """SELECT ?iso ?capLabel ?coord WHERE { ?c wdt:P297 ?iso . ?c p:P36 ?s . ?s ps:P36 ?cap .
 FILTER NOT EXISTS {?s pq:P582 ?end} FILTER NOT EXISTS {?s wikibase:rank wikibase:DeprecatedRank}
 ?cap wdt:P625 ?coord . SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }"""
# Capitals Wikidata does not list as current for the country, or spells another way
PLACES = {"LK": (6.911, 79.888), "PS": (31.90, 35.20), "NR": (-0.547, 166.921), "GQ": (1.589, 10.823)}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def flag(code):
    """The flag fitted into a tile, top left, on a clear background."""
    src = Image.open(io.BytesIO(get(f"https://flagcdn.com/w320/{code.lower()}.png"))).convert("RGBA")
    k = min(TILE[0] / src.width, TILE[1] / src.height)
    small = src.resize((round(src.width * k), round(src.height * k)), Image.LANCZOS)
    small.putalpha(small.getchannel("A").point(lambda a: 255 if a > 127 else 0))
    tile = Image.new("RGBA", TILE)
    tile.paste(small, (0, 0))
    return tile


def rings(geom):
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    return [p[0] for p in polys]


def area(ring):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:]))) / 2


def view(polys, lat, lon):
    """Centre and height (degrees) of a map window round the part of the country with the capital."""
    # Islands past the date line are measured from the capital's side of it
    polys = [[(p[0] + 360 * round((lon - r[0][0]) / 360), p[1]) for p in r] for r in polys]

    def gap(r):
        xs, ys = [p[0] for p in r], [p[1] for p in r]
        return max(min(xs) - lon, lon - max(xs), 0) + max(min(ys) - lat, lat - max(ys), 0)
    near = sorted(polys, key=lambda r: (gap(r) > .3, -area(r)))[0] if polys else [(lon, lat)]
    big = max(polys, key=area) if polys else near
    use = near if area(near) > .25 * area(big) else near + big
    xs, ys = [p[0] for p in use] + [lon], [p[1] for p in use] + [lat]
    cy = (min(ys) + max(ys)) / 2
    tall = max(max(ys) - min(ys), (max(xs) - min(xs)) * math.cos(math.radians(cy)) / 2) * 1.35
    return cy, (min(xs) + max(xs)) / 2, max(8.0, min(tall, 80.0))


def main():
    rows = [r.split("|") for r in LIST.splitlines()]
    spots = {}
    for b in json.loads(get("https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(QUERY)))["results"]["bindings"]:
        lon, lat = b["coord"]["value"][6:-1].split()
        spots.setdefault(b["iso"]["value"], []).append((b["capLabel"]["value"], float(lat), float(lon)))
    shapes = {}
    for f in json.loads(get(SHAPES))["features"]:
        shapes.setdefault(f["properties"]["ISO_A2_EH"], []).extend(rings(f["geometry"]))

    number = {r[0]: i + 1 for i, r in enumerate(rows)}
    world = Image.new("L", (360 * STEP, 180 * STEP), 0)
    d = ImageDraw.Draw(world)
    for ring, n in sorted(((r, number.get(c, 255)) for c, rs in shapes.items() for r in rs), key=lambda t: -area(t[0])):
        d.polygon([((x + 180) * STEP, (90 - y) * STEP) for x, y, *_ in ring], fill=n)
    world.save(os.path.join(OUT, "map.png"), optimize=True)

    lines = []
    for code, name, capital in rows:
        first = capital.split("/")[0]
        found = spots.get(code, [])
        if code in PLACES:
            lat, lon = PLACES[code]
        else:
            _, lat, lon = next((s for s in found if s[0].lower()[:5] == first.lower()[:5]), found[0])
        cy, cx, tall = view(shapes.get(code, []), lat, lon)
        lines.append(f"{code}|{name}|{capital}|{lat:.2f}|{lon:.2f}|{cy:.1f}|{cx:.1f}|{tall:.1f}")
    with open(os.path.join(OUT, "world.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")

    with ThreadPoolExecutor(8) as pool:
        tiles = list(pool.map(flag, [r[0] for r in rows]))
    sheet = Image.new("RGBA", (TILE[0] * 15, TILE[1] * -(-len(tiles) // 15)))
    for i, t in enumerate(tiles):
        sheet.paste(t, (i % 15 * TILE[0], i // 15 * TILE[1]))
    sheet.save(os.path.join(OUT, "flags.png"), optimize=True)
    print(len(rows), "countries written")


if __name__ == "__main__":
    main()
