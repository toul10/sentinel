"""
build_geometry.py — παράγει το data/derived/geometry.json: το ΜΟΝΑΔΙΚΟ μέρος όπου ζει
«ποιο σημείο είναι πού» (σταθμοί) και «ποιο κελί Copernicus είναι πού» (πλέγμα).

ΓΙΑΤΙ ΥΠΑΡΧΕΙ: οι συντεταγμένες είναι σκορπισμένες σε config.ts (σημείο αναφοράς), common.py
(TARGETS/CELLS), docs/70 §4.5 (πλωτοί ΠΚΜ) και πουθενά (ΟΛΘ). Κάθε φορά που κάποιος τις
ξαναγράφει, μια ΕΚΤΙΜΗΣΗ γίνεται σιωπηλά «δεδομένο». Εδώ κάθε θέση κουβαλά ρητό
`position_quality` και, όπου δεν ξέρουμε, `lat`/`lon` = null — ΠΟΤΕ επινοημένος αριθμός.

ΤΙ ΔΕΝ ΚΑΝΕΙ: δεν αποφασίζει τίποτα. Το `region` των πλωτών ΠΚΜ είναι ανοιχτό (docs/23 §12
M-02: `outer_gulf` vs νέο `west_coast`) και γράφεται ως `pending-M-02` — τιμή ΕΚΤΟΣ του enum
του docs/80:90 επίτηδες, ώστε κανένας importer να μην τη δεχτεί ως έγκυρη κατά λάθος.

Ντετερμινιστικό: καμία σφραγίδα ώρας. Το `derived/` οφείλει να ξαναχτίζεται ίδιο (docs/80 §2).

Τρέξιμο (από οπουδήποτε):
  tools/copernicus/.venv/bin/python \
      tools/build/build_geometry.py

ΠΡΟΣΟΧΗ: το Copernicus είναι ΜΟΝΤΕΛΟ (reanalysis), όχι μέτρηση — βλ. common.CAVEAT.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "analysis"))

import numpy as np  # noqa: E402
import common as C  # noqa: E402

OUT = ROOT / "data" / "derived" / "geometry.json"
CONFIG_TS = ROOT / "app" / "src" / "lib" / "config.ts"

# Λεξιλόγιο ποιότητας θέσης. ΜΟΝΟ αυτές οι τρεις τιμές· ο έλεγχος (build_test.py) απαιτεί
# lat/lon != null ⇒ quality ∈ {chosen, estimated_from_map} και lat/lon == null ⇒ "unknown".
Q_CHOSEN = "chosen"                    # σημείο που ορίσαμε εμείς ως αναφορά — ΟΧΙ θέση οργάνου (D-60)
Q_ESTIMATED = "estimated_from_map"     # διαβασμένο από χάρτη — δεν το έδωσε ο φορέας
Q_UNKNOWN = "unknown"                  # δεν το ξέρουμε· lat/lon = null


def read_ref_point_from_config() -> dict:
    """Διαβάζει το REF_POINT από app/src/lib/config.ts (READ-ONLY).

    Αποτυγχάνει θορυβωδώς αν αλλάξει το config.ts: σιωπηλό fallback σε hardcoded 40.616/22.936
    θα ήταν ακριβώς η «επινοημένη συντεταγμένη» που απαγορεύει αυτό το αρχείο."""
    src = CONFIG_TS.read_text(encoding="utf-8")
    m = re.search(r"export const REF_POINT = \{(.*?)\}\s*as const;", src, re.S)
    if not m:
        raise RuntimeError(f"{CONFIG_TS}: δεν βρέθηκε το block `export const REF_POINT = {{...}} as const;`")
    body = m.group(1)

    def field(name: str, pattern: str) -> str:
        f = re.search(rf"\b{name}\s*:\s*{pattern}", body)
        if not f:
            raise RuntimeError(f"{CONFIG_TS}: το REF_POINT δεν έχει πεδίο `{name}` — μη μαντεύεις τιμή")
        return f.group(1)

    return dict(
        label=field("label", r"'([^']*)'"),
        lat=float(field("lat", r"(-?\d+(?:\.\d+)?)")),
        lon=float(field("lon", r"(-?\d+(?:\.\d+)?)")),
    )


def sites(site_cfg: dict) -> list[dict]:
    """Οι 7 θέσεις: το σημείο αναφοράς + 2 πλωτοί ΠΚΜ + 4 σταθμοί ΟΛΘ.

    Κανόνας: ό,τι δεν έχει δημοσιευμένη συντεταγμένη μένει null. Η Μακρύγιαλος είναι η ΜΟΝΗ
    εκτίμηση και είναι σημαδεμένη ως τέτοια (common.TARGETS['buoy'], docs/70 §4.5 «η θέση δεν
    δημοσιεύεται»)."""
    buoy_lat, buoy_lon = C.TARGETS["buoy"]
    olth_labels = {
        # Ονόματα σταθμών όπως εμφανίζονται στο data/curated/observations.csv (ΟΛΘ εκθέσεις).
        "olth-1": "Μεταξύ 1ου και 2ου προβλήτα (Between 1st and 2nd Pier)",
        "olth-2": "13ος προβλήτας / λιμενολεκάνη (13th Pier — Inside Harbor Basin)",
        "olth-3": "Μεταξύ 5ου και 6ου προβλήτα (Between 5th and 6th Pier)",
        "olth-4": "3ος προβλήτας / έξω από τη λιμενολεκάνη (Outside Port Basin)",
    }

    out: list[dict] = [
        {
            "site_id": "ref-point",
            "label": site_cfg["label"],
            "kind": "reference",
            "operator": None,
            "lat": site_cfg["lat"],
            "lon": site_cfg["lon"],
            "position_quality": Q_CHOSEN,
            "position_source": "app/src/lib/config.ts REF_POINT (μπροστά από τη Νέα Παραλία)",
            "region": "inner_bay",
            "region_status": "assigned",
            "open_items": [],
            "note": (
                "Σημείο αναφοράς, ΟΧΙ θέση οργάνου (D-60): από εδώ μετριούνται οι αποστάσεις των πηγών. Πέφτει σε mask "
                "στεριάς του Copernicus 4,2 km: το κοντινότερο υγρό κελί είναι 19,5 km ΝΔ (named_cells.inner_nearest)."
            ),
        },
        {
            "site_id": "pkm-makrygialos",
            "label": "Πλωτός τηλεμετρικός σταθμός ΠΚΜ — Μακρύγιαλος (Πιερία)",
            "kind": "buoy",
            "operator": "Περιφέρεια Κεντρικής Μακεδονίας",
            "lat": buoy_lat,
            "lon": buoy_lon,
            "position_quality": Q_ESTIMATED,
            "position_source": (
                "ΕΚΤΙΜΗΣΗ από χάρτη (common.TARGETS['buoy']). Οι επίσημες συντεταγμένες ΔΕΝ "
                "δημοσιεύονται (docs/70 §4.5)."
            ),
            "region": "pending-M-02",
            "region_status": "pending",
            "open_items": ["M-02", "DA-6"],
            "note": (
                "Ενεργός από Σεπ 2019, YSI EXO 15΄ (temp, cond, turbidity, DO, chl, PE — ΟΧΙ pH). "
                "Άλλη υδάτινη μάζα από τον μυχό (docs/70 §7.4) — ποτέ baseline του μυχού."
            ),
        },
        {
            "site_id": "pkm-michaniona",
            "label": "Πλωτός τηλεμετρικός σταθμός ΠΚΜ — Μηχανιώνα",
            "kind": "buoy",
            "operator": "Περιφέρεια Κεντρικής Μακεδονίας",
            "lat": None,
            "lon": None,
            "position_quality": Q_UNKNOWN,
            "position_source": (
                "ΑΓΝΩΣΤΕΣ. Το docs/70 §4.5 δίνει μόνο «ανατολική είσοδος, ~18 km» — περιγραφή, "
                "όχι συντεταγμένη. Δεν παράγεται αριθμός από περιγραφή."
            ),
            "region": "pending-M-02",
            "region_status": "pending",
            "open_items": ["M-02", "DA-6"],
            "note": (
                "Από 2012 (τηλεμετρία ίσως 2022, ανεπιβεβαίωτο). Όργανα/περίοδος/παράμετροι άγνωστα "
                "— ερώτημα M-14 στην επιστολή ΠΚΜ."
            ),
        },
    ]

    # Το πλήθος και το εύρος ΜΕΤΡΙΟΥΝΤΑΙ από το CSV (ήταν hardcoded «20 δειγματοληψίες» και ξαναγράφτηκε
    # αυτούσιο σε κάθε αναγέννηση — audit «consistency» 2026-09-07, CON-10).
    obs = C.observations()
    obs = obs[obs.source == "olth"]
    n_camp = int(obs.time.nunique())
    y0, y1 = int(obs.time.dt.year.min()), int(obs.time.dt.year.max())
    n_keyed_camp = int(obs.loc[obs.station_key.notna() & (obs.station_key != ""), "time"].nunique())
    for sid, label in olth_labels.items():
        out.append(
            {
                "site_id": sid,
                "label": f"ΟΛΘ — {label}",
                "kind": "port_station",
                "operator": "Οργανισμός Λιμένος Θεσσαλονίκης (ΟΛΘ)",
                "lat": None,
                "lon": None,
                "position_quality": Q_UNKNOWN,
                "position_source": (
                    "ΚΕΝΕΣ ΕΔΩ ΕΠΙΤΗΔΕΣ: το station_id (olth-1…4) είναι σειρά στην έκθεση, όχι ταυτότητα, και "
                    "η σειρά αλλάζει πέντε φορές στα 2014–2016 (FINDINGS_pdf §1). Οι συντεταγμένες υπάρχουν "
                    f"ανά station_key (S_1_2/S_5_6/S_KRIP/S_BREAK) σε {n_keyed_camp} από {n_camp} δειγματοληψίες "
                    "στο data/curated/observations.csv (docs/80 DA-2, docs/24 §2.17) — εκεί, όχι εδώ."
                ),
                "region": "inner_bay",
                "region_status": "assigned",
                "open_items": ["DA-2"],
                "note": (
                    f"{n_camp} δειγματοληψίες {y0}–{y1} (data/curated/observations.csv). Το region είναι "
                    "γνωστό (εντός λιμένα) ακόμη κι όταν η ακριβής θέση δεν είναι."
                ),
            }
        )
    return out


def grid_cells(site_rows: list[dict]) -> list[dict]:
    """Τα 37 υγρά κελιά του Copernicus με απόσταση προς ΚΑΘΕ θέση που έχει συντεταγμένες.

    Θέση χωρίς συντεταγμένες δεν παίρνει κλειδί στο dist_km: μια απόσταση προς τη Μηχανιώνα θα
    ήταν επινοημένη συντεταγμένη περασμένη μέσα από πράξη."""
    located = [s for s in site_rows if s["lat"] is not None and s["lon"] is not None]
    cells = C.cells()
    rows: list[dict] = []
    for r in cells.itertuples(index=False):
        rows.append(
            {
                "cell_id": r.cell_id,
                "lat": round(float(r.lat), 6),
                "lon": round(float(r.lon), 6),
                "i": int(r.i),
                "j": int(r.j),
                "dist_km": {
                    s["site_id"]: round(float(C.dist_km(r.lat, r.lon, s["lat"], s["lon"])), 3)
                    for s in located
                },
            }
        )
    return rows


def named_cells() -> dict:
    """Τα 4 ονομαστικά κελιά του common.CELLS — ίδια ταυτότητα σε αναλύσεις και build."""
    out: dict[str, dict] = {}
    for name, c in C.CELLS.items():
        row = {
            "cell_id": c["cell_id"],
            "lat": round(float(c["lat"]), 6),
            "lon": round(float(c["lon"]), 6),
            "estimate": bool(c["estimate"]),
            "note": c["note"],
        }
        if "cell_ids" in c:
            # clim_cell: το climatology.json είναι μέσος όρος ΤΕΣΣΑΡΩΝ κελιών, όχι ενός.
            row["cell_ids"] = list(c["cell_ids"])
            row["lon_range"] = [round(float(x), 6) for x in c["lon_range"]]
        if "target" in c:
            row["target"] = [float(c["target"][0]), float(c["target"][1])]
            row["dist_km"] = round(float(c["dist_km"]), 3)
        out[name] = row
    return out


def build() -> dict:
    site_cfg = read_ref_point_from_config()
    site_rows = sites(site_cfg)
    cells = grid_cells(site_rows)
    return {
        "_meta": {
            "generator": "tools/build/build_geometry.py",
            "generated_from": [
                "app/src/lib/config.ts (REF_POINT)",
                "tools/analysis/common.py (CELLS, cells(), TARGETS, dist_km)",
                "data/external/copernicus/temperature/temperature.csv (mask των υγρών κελιών)",
                "docs/70-data-sources.md §4.5 (πλωτοί ΠΚΜ)",
                "docs/80-data-architecture.md §2, DA-2, DA-6",
                "data/curated/observations.csv (station_id ΟΛΘ)",
            ],
            "deterministic": True,
            "deterministic_note": (
                "Καμία σφραγίδα ώρας μέσα στο αρχείο: το data/derived/ οφείλει να ξαναχτίζεται "
                "byte-identical (docs/80 §2)."
            ),
            "caveat": C.CAVEAT,
            "position_quality_vocab": {
                Q_CHOSEN: "σημείο που ορίσαμε εμείς ως αναφορά — όχι θέση οργάνου",
                Q_ESTIMATED: "διαβασμένη από χάρτη — ΔΕΝ την έδωσε ο φορέας",
                Q_UNKNOWN: "άγνωστη· lat/lon = null. Καμία τιμή δεν επινοείται.",
            },
            "region_vocab_doc": "docs/80-data-architecture.md:90 — inner_bay · mid_gulf · outer_gulf · river_mouth · unknown",
            "region_pending": {
                "value": "pending-M-02",
                "status": "PROPOSED / OPEN",
                "applies_to": ["pkm-makrygialos", "pkm-michaniona"],
                "proposed_default": "west_coast",
                "alternative": "outer_gulf",
                "doc_ref": "docs/23-models-and-ai.md §12 M-02",
                "note": (
                    "ΕΚΤΟΣ του enum του docs/80:90 ΕΠΙΤΗΔΕΣ. Όσο το M-02 είναι ανοιχτό, κανένας "
                    "importer δεν πρέπει να δεχτεί αυτή την τιμή ως έγκυρο region."
                ),
            },
            "grid": {
                "product": "Copernicus Marine MEDSEA MULTIYEAR reanalysis 4,2 km (1/24°)",
                "lat0": C.LAT0,
                "lon0": C.LON0,
                "step_deg": C.STEP,
                "cell_id_scheme": "r{i}c{j} — i = γραμμή από νότο (0 = 40,3125 N), j = στήλη από δύση (0 = 22,5 E)",
                "wet_cells": 37,
                "grid_cells_total": 170,
                "depth_level_m": C.DEPTH_M,
            },
        },
        "sites": site_rows,
        "grid_cells": cells,
        "named_cells": named_cells(),
    }


def main() -> None:
    obj = build()
    text = json.dumps(obj, ensure_ascii=False, indent=1) + "\n"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")

    located = [s for s in obj["sites"] if s["lat"] is not None]
    unknown = [s for s in obj["sites"] if s["lat"] is None]
    print(f"→ {OUT.relative_to(ROOT)}  ({len(text.encode('utf-8')):,} bytes)")
    print(f"  sites: {len(obj['sites'])}  (με συντεταγμένες: {len(located)}, άγνωστες: {len(unknown)})")
    for s in obj["sites"]:
        pos = "null/null" if s["lat"] is None else f"{s['lat']}/{s['lon']}"
        print(f"    {s['site_id']:<22} {pos:<16} {s['position_quality']:<18} region={s['region']}")
    print(f"  grid_cells: {len(obj['grid_cells'])}  named_cells: {len(obj['named_cells'])}")
    d = np.array([c["dist_km"][obj["sites"][0]["site_id"]] for c in obj["grid_cells"]])
    print(f"  απόσταση σημείου αναφοράς ↔ κελιά: min {d.min():.3f} km, max {d.max():.3f} km")


if __name__ == "__main__":
    main()
