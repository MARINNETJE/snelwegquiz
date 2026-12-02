"""Haal snelwegen uit OpenStreetMap en maak er een GeoJSON per niveau van.

Gebruik:
    python tools/osm_naar_geojson.py              # alle niveaus, downloadt via Overpass
    python tools/osm_naar_geojson.py 2            # alleen niveau 2
    python tools/osm_naar_geojson.py 2 osm.json   # niveau 2 uit een eerder opgeslagen Overpass-antwoord
    python tools/osm_naar_geojson.py 5 a.json b.json  # meerdere opgeslagen antwoorden samen
    python tools/osm_naar_geojson.py --opslaan nl.json  # alleen downloaden en bewaren

De download bevat alle A-snelwegen van heel Nederland. Quizwegen komen er altijd helemaal
in (ook buiten het gebied van het niveau, zodat je ze bij uitzoomen heel ziet); contextwegen
worden bijgesneden tot het gebied ("bbox") van het niveau.

Schrijft per niveau data/niveauN.geojson (de bron) en data/niveauN.js (dezelfde data
als script, zodat index.html ook werkt als je hem gewoon dubbelklikt, zonder webserver).

Data: (c) OpenStreetMap-bijdragers, ODbL.
"""
import json
import math
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Per niveau: gebied, wegen, plek van de A-schildjes en de knooppunten.
#   quiz:     wegen die overhoord worden
#   context:  andere snelwegen in het gebied, wel getekend (grijs), niet overhoord
#   labels:   plek voor het A-schildje (wordt naar het dichtstbijzijnde punt van de weg getrokken)
#   junctions: (naam in de quiz, naam in OSM, weg 1, weg 2)
LEVELS = {
    1: {
        "name": "Ring Rotterdam",
        # Zuidgrens tot onder knooppunt Sabina (Willemstad), zodat de A59 (contextweg) zichtbaar is waar de A29 en A4 erop aansluiten.
        "bbox": (51.6, 4.0, 52.1, 4.8),  # zuid, west, noord, oost
        "tolerance": 25,  # Douglas-Peucker, meters
        "quiz": ["A4", "A13", "A15", "A16", "A20", "A24", "A29"],
        "context": ["A12", "A38", "A59"],
        "labels": {
            "A4": (4.375, 51.897), "A13": (4.42, 51.95), "A20": (4.49, 51.945),
            "A16": (4.572, 51.915), "A15": (4.45, 51.868), "A29": (4.505, 51.85),
            "A12": (4.55, 52.03), "A24": (4.28, 51.905), "A38": (4.576, 51.88),
            "A59": (4.6, 51.67),
        },
        "junctions": [
            ("Kethelplein", "Knooppunt Kethelplein", "A4", "A20"),
            ("Kleinpolderplein", "Knooppunt Kleinpolderplein", "A13", "A20"),
            ("Terbregseplein", "Knooppunt Terbregseplein", "A16", "A20"),
            ("Zestienhoven", "Knooppunt Zestienhoven", "A13", "A16"),
            ("Beneluxplein", "Knooppunt Benelux", "A4", "A15"),
            ("Vaanplein", "Knooppunt Vaanplein", "A15", "A29"),
            ("Ridderkerk", "Knooppunt Ridderkerk", "A15", "A16"),
            ("Vlaardingen", "Knooppunt Vlaardingen", "A20", "A24"),
            ("Rozenburg", "Knooppunt Rozenburg", "A15", "A24"),
        ],
    },
    2: {
        "name": "Zuid-Holland",
        "bbox": (51.6, 3.95, 52.32, 5.1),
        "tolerance": 50,
        "quiz": ["A4", "A12", "A13", "A15", "A16", "A20", "A24", "A27", "A29", "A44"],
        "context": ["A1", "A2", "A5", "A9", "A17", "A38", "A59"],
        "labels": {
            "A4": (4.47, 52.125), "A12": (4.57, 52.04), "A13": (4.42, 51.965),
            "A15": (4.78, 51.84), "A16": (4.62, 51.76), "A20": (4.55, 51.965),
            "A24": (4.27, 51.905), "A27": (4.94, 51.9), "A29": (4.45, 51.76),
            "A44": (4.5, 52.215), "A1": (5.08, 52.32), "A2": (5.03, 52.15),
            "A5": (4.73, 52.31), "A9": (4.9, 52.3), "A17": (4.63, 51.69),
            "A38": (4.576, 51.88), "A59": (4.95, 51.69),
        },
        # Alleen de nieuwe knooppunten; die van niveau 1 ken je dan al.
        "junctions": [
            ("Prins Clausplein", "Knooppunt Prins Clausplein", "A4", "A12"),
            ("Ypenburg", "Knooppunt Ypenburg", "A4", "A13"),
            ("Gouwe", "Knooppunt Gouwe", "A12", "A20"),
            ("Gorinchem", "Knooppunt Gorinchem", "A15", "A27"),
            ("Burgerveen", "Knooppunt Burgerveen", "A4", "A44"),
        ],
    },
    3: {
        "name": "Amsterdam en omgeving",
        "bbox": (52.2, 4.55, 52.56, 5.2),
        "tolerance": 40,
        "quiz": ["A1", "A2", "A4", "A5", "A6", "A7", "A8", "A9", "A10", "A22", "A200"],
        "context": ["A44"],  # A208 is sinds 2009 geen snelweg meer (70 km/u)
        "labels": {
            "A1": (5.07, 52.32), "A2": (4.96, 52.26), "A4": (4.7, 52.27), "A5": (4.725, 52.32),
            "A6": (5.15, 52.36), "A7": (4.9, 52.5), "A8": (4.85, 52.445), "A9": (4.68, 52.4),
            "A10": (4.92, 52.4), "A22": (4.68, 52.47), "A44": (4.62, 52.23),
            "A200": (4.72, 52.385), "A208": (4.655, 52.445),
        },
        "junctions": [
            ("Coenplein", "Knooppunt Coenplein", "A8", "A10"),
            ("Zaandam", "Knooppunt Zaandam", "A7", "A8"),
            ("Watergraafsmeer", "Knooppunt Watergraafsmeer", "A1", "A10"),
            ("Amstel", "Knooppunt Amstel", "A2", "A10"),
            ("De Nieuwe Meer", "Knooppunt De Nieuwe Meer", "A4", "A10"),
            ("Badhoevedorp", "Knooppunt Badhoevedorp", "A4", "A9"),
            ("Holendrecht", "Knooppunt Holendrecht", "A2", "A9"),
            ("Diemen", "Knooppunt Diemen", "A1", "A9"),
            ("Raasdorp", "Knooppunt Raasdorp", "A5", "A9"),
            ("De Hoek", "Knooppunt De Hoek", "A4", "A5"),
            ("Muiderberg", "Knooppunt Muiderberg", "A1", "A6"),
            ("Rottepolderplein", "Knooppunt Rottepolderplein", "A9", "A200"),
            ("Velsen", "Knooppunt Velsen", "A9", "A22"),
            ("Beverwijk", "Knooppunt Beverwijk", "A9", "A22"),
        ],
    },
    4: {
        "name": "Utrecht en het Gooi",
        "bbox": (51.93, 4.85, 52.42, 5.55),
        "tolerance": 40,
        "quiz": ["A1", "A2", "A6", "A12", "A27", "A28"],
        "context": ["A9", "A10"],
        "labels": {
            "A1": (5.3, 52.22), "A2": (4.99, 52.18), "A6": (5.2, 52.36), "A12": (4.95, 52.05),
            "A27": (5.2, 52.17), "A28": (5.3, 52.13), "A4": (4.86, 52.3), "A9": (4.98, 52.31),
            "A10": (4.95, 52.36),
        },
        "junctions": [
            ("Oudenrijn", "Knooppunt Oudenrijn", "A2", "A12"),
            ("Lunetten", "Knooppunt Lunetten", "A12", "A27"),
            ("Rijnsweerd", "Knooppunt Rijnsweerd", "A27", "A28"),
            ("Everdingen", "Knooppunt Everdingen", "A2", "A27"),
            ("Eemnes", "Knooppunt Eemnes", "A1", "A27"),
            ("Hoevelaken", "Knooppunt Hoevelaken", "A1", "A28"),
            ("Almere", "Knooppunt Almere", "A6", "A27"),
        ],
    },
    5: {
        "name": "Herhaling Randstad",
        "bbox": (51.6, 4.0, 52.56, 5.5),
        "tolerance": 50,
        "quiz": ["A1", "A2", "A4", "A5", "A6", "A7", "A8", "A9", "A10", "A12", "A13", "A15",
                 "A16", "A20", "A22", "A24", "A27", "A28", "A29", "A44", "A200"],
        "context": ["A38", "A59"],
        "labels": {},  # hieronder samengesteld uit niveau 2, 3 en 4
        "junctions": [],  # hieronder: alle knooppunten van niveau 1 t/m 4
    },
    # Niveau 6 t/m 9: schildjes zonder opgegeven plek komen midden op het langste stuk van de weg.
    6: {
        "name": "Noord",
        "bbox": (52.4, 4.7, 53.5, 7.3),
        "tolerance": 60,
        "quiz": ["A6", "A7", "A28", "A31", "A32", "A37"],
        "context": ["A9", "A50"],
        "labels": {"A31": (5.6, 53.18), "A37": (6.75, 52.76)},
        "junctions": [
            ("Joure", "Knooppunt Joure", "A6", "A7"),
            ("Zurich", "Knooppunt Zurich", "A7", "A31"),
            ("Lankhorst", "Knooppunt Lankhorst", "A28", "A32"),
            ("Hoogeveen", "Knooppunt Hoogeveen", "A28", "A37"),
        ],
    },
    7: {
        "name": "Oost",
        "bbox": (51.75, 5.3, 52.55, 7.1),
        "tolerance": 60,
        "quiz": ["A1", "A12", "A15", "A18", "A30", "A35", "A50", "A325", "A326", "A348"],
        "context": ["A2", "A27", "A28", "A73"],
        "labels": {"A1": (6.35, 52.26), "A30": (5.6, 52.12)},
        "junctions": [
            ("Beekbergen", "Knooppunt Beekbergen", "A1", "A50"),
            ("Azelo", "Knooppunt Azelo", "A1", "A35"),
            ("Buren", "Knooppunt Buren", "A1", "A35"),
            ("Grijsoord", "Knooppunt Grijsoord", "A12", "A50"),
            ("Waterberg", "Knooppunt Waterberg", "A12", "A50"),
            ("Oud-Dijk", "Knooppunt Oud-Dijk", "A12", "A18"),
            ("Maanderbroek", "Knooppunt Maanderbroek", "A12", "A30"),
            ("Valburg", "Knooppunt Valburg", "A15", "A50"),
            ("Velperbroek", "Knooppunt Velperbroek", "A12", "A348"),
            ("Ressen", "Knooppunt Ressen", "A15", "A325"),
            ("Bankhoef", "Knooppunt Bankhoef", "A50", "A326"),
        ],
    },
    8: {
        "name": "Zuid",
        "bbox": (50.7, 3.3, 51.9, 6.3),
        "tolerance": 60,
        "quiz": ["A2", "A4", "A16", "A17", "A27", "A50", "A58", "A59", "A65", "A67", "A73", "A76", "A77", "A79",
                 "A256", "A270"],
        "context": ["A15", "A29"],
        "labels": {},
        "junctions": [
            ("Markiezaat", "Knooppunt Markiezaat", "A4", "A58"),
            ("Sabina", "Knooppunt Sabina", "A4", "A59"),
            ("De Stok", "Knooppunt De Stok", "A17", "A58"),
            ("Zonzeel", "Knooppunt Zonzeel", "A16", "A59"),
            ("Princeville", "Knooppunt Princeville", "A16", "A58"),
            ("Sint Annabosch", "Knooppunt Sint Annabosch", "A27", "A58"),
            ("Hooipolder", "Knooppunt Hooipolder", "A27", "A59"),
            ("De Baars", "Knooppunt De Baars", "A58", "A65"),
            ("Vught", "Knooppunt Vught", "A2", "A65"),
            ("Empel", "Knooppunt Empel", "A2", "A59"),
            ("Paalgraven", "Knooppunt Paalgraven", "A50", "A59"),
            ("Ewijk", "Knooppunt Ewijk", "A50", "A73"),
            ("Ekkersweijer", "Knooppunt Ekkersweijer", "A2", "A50"),
            ("Batadorp", "Knooppunt Batadorp", "A2", "A58"),
            ("Leenderheide", "Knooppunt Leenderheide", "A2", "A67"),
            ("Zaarderheiken", "Knooppunt Zaarderheiken", "A67", "A73"),
            ("Het Vonderen", "Knooppunt Het Vonderen", "A2", "A73"),
            ("Kerensheide", "Knooppunt Kerensheide", "A2", "A76"),
            ("Kunderberg", "Knooppunt Kunderberg", "A76", "A79"),
            ("Galder", "Knooppunt Galder", "A16", "A58"),
            ("Klaverpolder", "Knooppunt Klaverpolder", "A16", "A17"),
            ("Noordhoek", "Knooppunt Noordhoek", "A17", "A59"),
            ("Zoomland", "Knooppunt Zoomland", "A4", "A58"),
            ("De Hogt", "Knooppunt De Hogt", "A2", "A67"),
            ("Hintham", "Knooppunt Hintham", "A2", "A59"),
            ("Kruisdonk", "Knooppunt Kruisdonk", "A2", "A79"),
            ("Rijkevoort", "Knooppunt Rijkevoort", "A73", "A77"),
            ("De Poel", "Knooppunt De Poel", "A58", "A256"),
        ],
    },
    9: {
        "name": "Herhaling heel Nederland",
        "bbox": (50.7, 3.3, 53.6, 7.3),
        "tolerance": 120,
        "quiz": [],  # hieronder: alle quizwegen van niveau 1 t/m 8
        "context": ["A38"],
        "labels": {},
        "junctions": [],  # hieronder: alle knooppunten van niveau 1 t/m 8
    },
}
LEVELS[5]["labels"] = {**LEVELS[2]["labels"], **LEVELS[4]["labels"], **LEVELS[3]["labels"],
                       "A38": (4.576, 51.88), "A12": (4.57, 52.04)}
LEVELS[5]["junctions"] = [j for n in (1, 2, 3, 4) for j in LEVELS[n]["junctions"]]
LEVELS[9]["quiz"] = sorted({r for n in range(1, 9) for r in LEVELS[n]["quiz"]}, key=lambda r: int(r[1:]))
LEVELS[9]["context"] = [r for r in LEVELS[9]["context"] if r not in LEVELS[9]["quiz"]]
LEVELS[9]["labels"] = {**LEVELS[5]["labels"], **LEVELS[6]["labels"], **LEVELS[7]["labels"]}
LEVELS[9]["junctions"] = list({j[0]: j for n in range(1, 9) for j in LEVELS[n]["junctions"]}.values())
# Knooppunten tussen twee gebieden (de ene weg is in het ene niveau quizweg, de andere in het andere):
# alleen in het herhalingsniveau, waar beide wegen quizweg zijn. Nodig voor kloppende routevragen.
LEVELS[9]["junctions"] += [
    ("Hattemerbroek", "Knooppunt Hattemerbroek", "A28", "A50"),
    ("Deil", "Knooppunt Deil", "A2", "A15"),
]  # Hellegatsplein niet: volgens Rijkswaterstaat begint de A59 pas bij Sabina

QUERY = """[out:json][timeout:300];
area["ISO3166-1"="NL"]["admin_level"="2"]->.nl;
(way["highway"="motorway"]["ref"~"^A ?[0-9]+"](area.nl);
 node["highway"="motorway_junction"]["name"~"^Knooppunt"](area.nl););
out geom;"""

LAT0 = math.radians(51.92)
M_LAT = 111_320.0
M_LON = 111_320.0 * math.cos(LAT0)


def meters(p, q):
    return math.hypot((p[0] - q[0]) * M_LON, (p[1] - q[1]) * M_LAT)


def download():
    body = urllib.parse.urlencode({"data": QUERY}).encode()
    req = urllib.request.Request("https://overpass-api.de/api/interpreter", body,
                                 headers={"User-Agent": "snelwegquiz-dataprep/1.0"})
    with urllib.request.urlopen(req, timeout=400) as r:
        return json.load(r)


def norm_refs(ref):
    """'A 2;A 67' -> ['A2', 'A67']: een stuk dat twee wegen delen, hoort bij allebei."""
    return [r.replace(" ", "") for r in ref.split(";") if r.strip()]


def merge_chains(ways):
    """Plak losse OSM-wegdelen aan elkaar waar ze precies op elkaar aansluiten."""
    chains = [list(w) for w in ways if len(w) > 1]
    changed = True
    while changed:
        changed = False
        ends = {}
        for i, c in enumerate(chains):
            ends.setdefault(c[0], []).append(i)
            ends.setdefault(c[-1], []).append(i)
        for pt, idx in ends.items():
            idx = sorted(set(idx))
            if len(idx) != 2:
                continue  # splitsing of los eind: niet samenvoegen
            a, b = chains[idx[0]], chains[idx[1]]
            if a[-1] != pt:
                a.reverse()
            if b[0] != pt:
                b.reverse()
            if a[-1] != pt or b[0] != pt:
                continue
            chains[idx[0]] = a + b[1:]
            del chains[idx[1]]
            changed = True
            break
    return chains


def dp(pts, tol):
    """Douglas-Peucker in meters."""
    if len(pts) < 3:
        return pts
    a, b = pts[0], pts[-1]
    ax, ay = a[0] * M_LON, a[1] * M_LAT
    bx, by = b[0] * M_LON, b[1] * M_LAT
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    best, bi = -1.0, 0
    for i in range(1, len(pts) - 1):
        px, py = pts[i][0] * M_LON, pts[i][1] * M_LAT
        if L2 == 0:
            d = math.hypot(px - ax, py - ay)
        else:
            t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L2))
            d = math.hypot(px - ax - t * dx, py - ay - t * dy)
        if d > best:
            best, bi = d, i
    if best <= tol:
        return [a, b]
    return dp(pts[:bi + 1], tol)[:-1] + dp(pts[bi:], tol)


# OSM-wegdelen die wel een A-nummer hebben, maar niet bij de Nederlandse weg met dat nummer horen.
EXCLUDE_WAYS = {
    4326961: "Belgische A12 (Havenweg) die net over de grens bij Putte doorloopt",
    1429242156: "Duitse A30 bij de grens (Bad Bentheim), los van de Nederlandse A30 bij Ede",
}


def near_points(lines, c, radius=2500, step=100):
    """Hoekpunten en tussenpunten (elke ~100 m) van de lijnen binnen `radius` meter van c."""
    out = []
    for ln in lines:
        for i in range(len(ln) - 1):
            a, b = ln[i], ln[i + 1]
            n = max(1, int(meters(a, b) // step))
            for k in range(n + (i == len(ln) - 2)):
                p = (a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
                if meters(p, c) < radius:
                    out.append(p)
    return out


def build(level, cfg, osm):
    print(f"--- Niveau {level}: {cfg['name']}")
    by_ref, jnodes = {}, {}
    S, W, N, E = cfg["bbox"]
    inside = lambda p: S <= p[1] <= N and W <= p[0] <= E
    for el in osm["elements"]:
        if el["type"] == "way" and el["id"] in EXCLUDE_WAYS:
            continue
        if el["type"] == "way":
            pts = [(round(g["lon"], 7), round(g["lat"], 7)) for g in el["geometry"]]
            for ref in norm_refs(el["tags"].get("ref", "")):
                if ref not in cfg["context"]:
                    by_ref.setdefault(ref, []).append(pts)
                    continue
                # Contextwegen: alleen de stukken binnen het gebied van dit niveau.
                run = []
                for q in pts + [None]:
                    if q is not None and inside(q):
                        run.append(q)
                    else:
                        if len(run) > 1:
                            by_ref.setdefault(ref, []).append(run)
                        run = []
        elif el["type"] == "node":
            jnodes.setdefault(el["tags"].get("name"), []).append((el["lon"], el["lat"]))

    feats, roads = [], {}
    for ref in cfg["quiz"] + cfg["context"]:
        chains = merge_chains(by_ref.get(ref, []))
        lines = []
        for c in chains:
            s = dp(c, cfg["tolerance"])
            if sum(meters(s[i], s[i + 1]) for i in range(len(s) - 1)) < 60:
                continue  # kruimels bij knooppunten
            lines.append([[round(x, 5), round(y, 5)] for x, y in s])
        roads[ref] = lines
        allpts = [p for ln in lines for p in ln]
        if not allpts:
            if ref in cfg["quiz"]:
                sys.exit(f"Quizweg {ref} valt helemaal buiten het gebied van niveau {level}")
            print(f"Let op: {ref} valt buiten het gebied, overgeslagen")
            continue
        if ref in cfg["labels"]:
            lab = min(allpts, key=lambda p: meters(p, cfg["labels"][ref]))
        else:  # geen plek opgegeven: midden van het langste stuk
            longest = max(lines, key=lambda ln: sum(meters(ln[i], ln[i + 1]) for i in range(len(ln) - 1)))
            lab = longest[len(longest) // 2]
        feats.append({
            "type": "Feature",
            "properties": {"ref": ref, "quiz": ref in cfg["quiz"], "label": lab},
            "geometry": {"type": "MultiLineString", "coordinates": lines},
        })
        print(f"{ref}: {len(by_ref.get(ref, []))} wegdelen -> {len(lines)} lijnen, "
              f"{len(allpts)} punten")

    for name, osm_name, r1, r2 in cfg["junctions"]:
        nodes = jnodes.get(osm_name)
        if not nodes:
            sys.exit(f"Knooppunt {osm_name} niet gevonden in OSM-data")
        cx = sum(p[0] for p in nodes) / len(nodes)
        cy = sum(p[1] for p in nodes) / len(nodes)
        # Punt waar de twee wegen elkaar het dichtst naderen, vlak bij de OSM-knooppuntnodes.
        # Ook tussenpunten op de lijnstukken, want bij een grove vereenvoudiging liggen hoekpunten ver uit elkaar.
        p1, p2 = near_points(roads[r1], (cx, cy)), near_points(roads[r2], (cx, cy))
        if not p1 or not p2:
            sys.exit(f"Knooppunt {name}: {r1 if not p1 else r2} komt niet binnen 2,5 km")
        pairs = [(a, b, meters(a, b)) for a in p1 for b in p2]
        dmin = min(p[2] for p in pairs)
        # Lopen de wegen een stuk samen (A1/A35 tussen Azelo en Buren), neem dan het punt het dichtst bij het knooppunt.
        a, b, _ = min((p for p in pairs if p[2] <= dmin + 50),
                      key=lambda p: meters(((p[0][0] + p[1][0]) / 2, (p[0][1] + p[1][1]) / 2), (cx, cy)))
        pt = [round((a[0] + b[0]) / 2, 5), round((a[1] + b[1]) / 2, 5)]
        print(f"{name}: {r1}/{r2} op {pt} (afstand wegen {meters(a, b):.0f} m)")
        # Wegen die vlak voor het knooppunt ophouden (de verbindingsbogen zijn geen
        # 'motorway' in OSM) doortrekken tot het knooppunt, zodat ze zichtbaar aansluiten.
        for r in (r1, r2):
            for ln in roads[r]:
                for end, at in ((ln[0], 0), (ln[-1], len(ln))):
                    if 30 < meters(end, pt) < 900:
                        ln.insert(at, pt)
                        break
            # Raakt de weg het knooppunt nog steeds niet (grotere gaten, bijv. A8 bij het
            # Coenplein): trek het dichtstbijzijnde losse eind door, tot 1,5 km.
            if min(meters(p, pt) for ln in roads[r] for p in ln) > 100:
                ends = [(meters(ln[i], pt), ln, i) for ln in roads[r] for i in (0, -1)]
                d, ln, i = min(ends, key=lambda e: e[0])
                if d < 1500:
                    ln.insert(0 if i == 0 else len(ln), pt)
        feats.append({
            "type": "Feature",
            "properties": {"junction": name, "roads": [r1, r2]},
            "geometry": {"type": "Point", "coordinates": pt},
        })

    gj = {
        "type": "FeatureCollection",
        "properties": {"level": level, "name": cfg["name"],
                       "source": "(c) OpenStreetMap-bijdragers, ODbL",
                       "osm_timestamp": osm.get("osm3s", {}).get("timestamp_osm_base")},
        "features": feats,
    }
    out = ROOT / "data"
    out.mkdir(exist_ok=True)
    text = json.dumps(gj, ensure_ascii=False, separators=(",", ":"))
    (out / f"niveau{level}.geojson").write_text(text, encoding="utf-8")
    (out / f"niveau{level}.js").write_text(
        "// Gegenereerd door tools/osm_naar_geojson.py, niet met de hand aanpassen.\n"
        f"window.NIVEAUS=window.NIVEAUS||{{}};NIVEAUS[{level}]=" + text + ";\n", encoding="utf-8")
    print(f"Geschreven: data/niveau{level}.geojson ({len(text) // 1024} kB)")


def main():
    args = sys.argv[1:]
    if args[:1] == ["--opslaan"]:
        Path(args[1]).write_text(json.dumps(download()), encoding="utf-8")
        print(f"Bewaard: {args[1]}")
        return
    levels = [int(args.pop(0))] if args and args[0].isdigit() else sorted(LEVELS)
    if args:
        # Een of meer eerder opgeslagen Overpass-antwoorden; dubbele elementen tellen één keer.
        seen, elements = set(), []
        for f in args:
            for el in json.loads(Path(f).read_text(encoding="utf-8"))["elements"]:
                if (el["type"], el["id"]) not in seen:
                    seen.add((el["type"], el["id"]))
                    elements.append(el)
        first = json.loads(Path(args[0]).read_text(encoding="utf-8"))
        osm = {"elements": elements, "osm3s": first.get("osm3s", {})}
    else:
        osm = download()  # één keer heel Nederland, voor alle niveaus
    for level in levels:
        build(level, LEVELS[level], osm)


if __name__ == "__main__":
    main()
