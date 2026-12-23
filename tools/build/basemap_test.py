"""
Φύλακας υποβάθρου χάρτη (`app/public/geo/basemap.json`, `tools/build/build_basemap.py`).

T0  το αρχείο == νέα έξοδος του generator (κανένα χειροποίητο άγγιγμα)
T1  στεριά: πολύγωνο μέσα στο bbox, κανένα γνωστό σημείο θάλασσας μέσα της
T2  οικισμοί: ονόματα, rank 1|2, μέσα στο bbox· η Θεσσαλονίκη υπάρχει και είναι rank 1
T3  άδεια: ODbL + απόδοση στο meta ΚΑΙ ορατή απόδοση OpenStreetMap στο /map
T4  η παλιά γραμμή Natural Earth δεν σερβίρεται ούτε ζητείται
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from shapely.geometry import Point, box, shape

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/build"), str(ROOT / "tools")]
import build_basemap as B  # noqa: E402
import regions as G  # noqa: E402

COAST = G.load().cfg["map"]["coast"]
SEA_POINTS = [(22.85, 40.45), (22.90, 40.60), (23.10, 40.20), (22.70, 40.30)]   # lon, lat — γραμμένα με το χέρι, ανεξάρτητα από τη μέθοδο

OUT = ROOT / "app/public/geo/basemap.json"
MAP = ROOT / "app/src/pages/thermaikos/map.astro"
ok = fail = 0


def check(cond: bool, msg: str) -> None:
    global ok, fail
    if cond:
        ok += 1
    else:
        fail += 1
        print(f"  ✗ {msg}")


cur = json.loads(OUT.read_text(encoding="utf-8"))
fresh = B.build(json.loads(B.RAW.read_text(encoding="utf-8")), COAST)
check(cur == fresh, "T0 basemap.json διαφέρει από την έξοδο του build_basemap.py")

land = shape(cur["land"]["geometry"])
frame = box(*(COAST[k] for k in ("west", "south", "east", "north")))
check(land.geom_type in ("Polygon", "MultiPolygon") and not land.is_empty, "T1 η στεριά δεν είναι πολύγωνο")
check(frame.buffer(1e-9).contains(land), "T1 η στεριά βγαίνει έξω από το bbox")
for x, y in SEA_POINTS:
    check(not land.contains(Point(x, y)), f"T1 σημείο θάλασσας {y},{x} μέσα στη στεριά")
check(0.2 < land.area / frame.area < 0.9, "T1 απίθανη αναλογία στεριάς/bbox")

places = cur["places"]
check(len(places) > 0, "T2 κανένας οικισμός")
check(all(p["name"] and p["rank"] in (1, 2) and frame.contains(Point(p["lon"], p["lat"])) for p in places),
      "T2 οικισμός χωρίς όνομα, με άκυρο rank ή εκτός bbox")
check(any(p["name"] == "Θεσσαλονίκη" and p["rank"] == 1 for p in places), "T2 λείπει η Θεσσαλονίκη (rank 1)")

meta = cur["meta"]
check(meta.get("licence") == "ODbL 1.0" and "OpenStreetMap" in meta.get("attribution", ""), "T3 λείπει άδεια/απόδοση στο meta")
src = MAP.read_text(encoding="utf-8")
check("openstreetmap.org/copyright" in src and "OpenStreetMap contributors" in src, "T3 το /map δεν δείχνει απόδοση OpenStreetMap")
check("/geo/basemap.json" in src, "T3 το /map δεν διαβάζει το basemap.json")

check(not (ROOT / "app/public/geo/coastline.geojson").exists(), "T4 σερβίρεται ακόμη το coastline.geojson")
check("coastline.geojson" not in src, "T4 το /map ζητά ακόμη το coastline.geojson")

print(f"{ok} πέρασαν · {fail} απέτυχαν")
sys.exit(1 if fail else 0)
