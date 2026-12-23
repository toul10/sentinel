"""
ΥΠΟΒΑΘΡΟ ΧΑΡΤΗ — στεριά (πολύγωνο) και ονόματα οικισμών μιας περιοχής, από OpenStreetMap.

Γιατί: η προηγούμενη «γη» ήταν μια γραμμή Natural Earth 1:10m (2,5 KB) χωρίς γέμισμα· στεριά και
θάλασσα είχαν το ίδιο χρώμα και δεν υπήρχε κανένα όνομα τόπου (αίτημα owner 2026-09-13).

Είσοδος του Θερμαϊκού (σταθερή, στο repo): `data/raw/osm/overpass_thermaikos_2026-09-13.json` — απάντηση Overpass για
`way["natural"="coastline"]` και `node["place"~"^(city|town)$"]` στο κουτί `map.coast` της περιοχής.
Έξοδος του Θερμαϊκού: `app/public/geo/basemap.json` (σερβίρεται από το δικό μας origin — κανένα tile, καμία αλλαγή CSP).
Κάθε άλλη περιοχή: `--fetch` κατεβάζει την είσοδο στο `data/external/regions/<slug>/osm/`, και το αποτέλεσμα μένει στον φάκελό της, όχι
στο `app/public`: αρχείο αδημοσίευτης περιοχής δεν σερβίρεται ποτέ.

Μέθοδος στεριάς: οι γραμμές ακτής ενώνονται με το περίγραμμα του κουτιού και πολυγωνοποιούνται. Τι είναι στεριά το λέει η ΦΟΡΑ της
γραμμής: στο OpenStreetMap η στεριά είναι πάντα αριστερά της ακτής. Έτσι δεν χρειάζονται γνωστά σημεία θάλασσας, και δύο θάλασσες στο
ίδιο κουτί (Σαρωνικός και Κορινθιακός) μένουν και οι δύο θάλασσα. Απλοποίηση 0,0003° (~30 m), συντεταγμένες 5 δεκαδικών. Ο φύλακας
`basemap_test.py` ελέγχει ότι κανένα γνωστό σημείο θάλασσας του Θερμαϊκού δεν πέφτει σε στεριά.

Άδεια: © OpenStreetMap contributors, ODbL 1.0 — η απόδοση εμφανίζεται στον χάρτη και γράφεται στο meta.

    tools/copernicus/.venv/bin/python3 tools/build/build_basemap.py [--region <slug> [--fetch]]
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from shapely import STRtree
from shapely.geometry import LineString, Point, box, mapping
from shapely.ops import polygonize, unary_union

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import regions as G  # noqa: E402

RAW = ROOT / "data/raw/osm/overpass_thermaikos_2026-09-13.json"
OUT = ROOT / "app/public/geo/basemap.json"
OVERPASS = "https://overpass-api.de/api/interpreter"
SIMPLIFY_DEG = 0.0003
ATTRIBUTION = "© OpenStreetMap contributors (ODbL 1.0)"


def paths(region: G.Region) -> tuple[Path, Path]:
    """(είσοδος, έξοδος)."""
    if region.slug == G.HOME:
        return RAW, OUT
    return region.external("osm") / "overpass.json", region.derived / "basemap.json"


def fetch(region: G.Region) -> None:
    b = region.cfg["map"]["coast"]
    at = f"({b['south']},{b['west']},{b['north']},{b['east']})"
    q = f'[out:json][timeout:120];(way["natural"="coastline"]{at};node["place"~"^(city|town)$"]{at};);out geom;'
    req = urllib.request.Request(OVERPASS, data=urllib.parse.urlencode({"data": q}).encode(), headers={"User-Agent": "open-data-platform/1.0"})
    with urllib.request.urlopen(req, timeout=150) as r:
        body = r.read()
    if not json.loads(body).get("elements"):
        raise SystemExit("basemap: κενή απάντηση από το Overpass")
    path = paths(region)[0]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
    print(f"✓ {path.relative_to(ROOT)} ({len(body):,} bytes)")


def land_faces(lines: list[LineString], frame) -> list:
    """Οι όψεις που βρίσκονται αριστερά από κάποια γραμμή ακτής. Κάθε τμήμα ψηφίζει για την όψη που έχει δίπλα του, από την κάθε πλευρά."""
    faces = [f for f in polygonize(unary_union(lines + [frame.boundary])) if frame.contains(f.representative_point())]
    tree, votes = STRtree(faces), [0] * len(faces)
    for line in lines:
        xy = list(line.coords)
        for (x1, y1), (x2, y2) in zip(xy, xy[1:]):
            n = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
            if n < 1e-5:
                continue
            mx, my, dx, dy = (x1 + x2) / 2, (y1 + y2) / 2, (x2 - x1) / n * 1e-6, (y2 - y1) / n * 1e-6
            for side, p in ((1, Point(mx - dy, my + dx)), (-1, Point(mx + dy, my - dx))):      # αριστερά στεριά, δεξιά νερό
                for k in tree.query(p, predicate="within"):
                    votes[k] += side
    # Κηλίδα χωρίς ψήφο (όλες οι πλευρές κάτω από 1 m) χάνεται ούτως ή άλλως στην απλοποίηση. Μεγάλη όψη χωρίς ψήφο = η ακτή δεν κλείνει.
    lost = [f for f, v in zip(faces, votes) if v == 0 and f.area > SIMPLIFY_DEG ** 2]
    if lost:
        raise SystemExit(f"basemap: {len(lost)} όψεις χωρίς ακτή δίπλα τους — η ακτή δεν κλείνει στο κουτί")
    return [f for f, v in zip(faces, votes) if v > 0]


def rnd(o):
    if isinstance(o, (list, tuple)):
        if o and isinstance(o[0], (int, float)):
            return [round(o[0], 5), round(o[1], 5)]
        return [rnd(x) for x in o]
    return o


def build(raw: dict, coast: dict) -> dict:
    ways = [e for e in raw["elements"] if e["type"] == "way" and e.get("tags", {}).get("natural") == "coastline"]
    lines = [LineString([(p["lon"], p["lat"]) for p in w["geometry"]]) for w in ways if len(w["geometry"]) > 1]
    if not lines:
        raise SystemExit("basemap: καμία γραμμή ακτής στην είσοδο")
    bbox = [coast[k] for k in ("west", "south", "east", "north")]
    frame = box(*bbox)
    land = unary_union(land_faces(lines, frame)).intersection(frame).simplify(SIMPLIFY_DEG, preserve_topology=True)

    places = []
    for n in raw["elements"]:
        if n["type"] != "node":
            continue
        t = n.get("tags", {})
        name = t.get("name:el") or t.get("name")
        if not name or t.get("place") not in ("city", "town"):
            continue
        pop = t.get("population", "")
        places.append({"name": name, "rank": 1 if t["place"] == "city" else 2,
                       "pop": int(pop) if pop.isdigit() else None,   # μόνο για προτεραιότητα ετικέτας
                       "lat": round(n["lat"], 5), "lon": round(n["lon"], 5), "osm_id": n["id"]})
    places.sort(key=lambda p: (p["rank"], -(p["pop"] or 0), p["name"]))
    return {
        "meta": {
            "generator": "tools/build/build_basemap.py",
            "source": "OpenStreetMap — Overpass API (natural=coastline, place=city|town)",
            "osm_base": raw.get("osm3s", {}).get("timestamp_osm_base"),
            "licence": "ODbL 1.0",
            "attribution": ATTRIBUTION,
            "bbox": bbox,
            "simplify_deg": SIMPLIFY_DEG,
        },
        "land": {"type": "Feature", "properties": {}, "geometry": {"type": land.geom_type, "coordinates": rnd(mapping(land)["coordinates"])}},
        "places": places,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Ακτογραμμή και οικισμοί μιας περιοχής")
    ap.add_argument("--region", **G.ARG)
    ap.add_argument("--fetch", action="store_true", help="πρώτα λήψη από το Overpass (όχι για τον Θερμαϊκό: η είσοδός του είναι στο git)")
    a = ap.parse_args()
    region = G.load(a.region)
    if a.fetch:
        if region.slug == G.HOME:
            ap.error("η είσοδος του Θερμαϊκού είναι στο git και δεν ξανακατεβαίνει")
        fetch(region)
    raw, out = paths(region)
    doc = build(json.loads(raw.read_text(encoding="utf-8")), region.cfg["map"]["coast"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"basemap: στεριά {doc['land']['geometry']['type']} · οικισμοί {len(doc['places'])} · {out.stat().st_size} B → {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
