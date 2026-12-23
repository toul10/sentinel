#!/usr/bin/env python3
"""
ΦΑΣΗ 1 — ποιοι σταθμοί ξηράς GHCNh υπάρχουν γύρω από τον Θερμαϊκό, και ποιοι αξίζουν.

ΤΙ ΚΑΝΕΙ. Κατεβάζει τον ΕΠΙΣΗΜΟ κατάλογο σταθμών και την επίσημη απογραφή, υπολογίζει απόσταση
από το σημείο αναφοράς (40,616 N / 22,936 E), βγάζει ζώνες CORE ≤ 50 km και REGIONAL 50–100 km,
και γράφει `data/source-audits/noaa_ghcnh_station_inventory.{csv,json}` με σύσταση ΝΑΙ/ΟΧΙ και
τον λόγο της. Καμία παρατήρηση δεν κατεβαίνει εδώ.

ΤΙ ΒΡΕΘΗΚΕ 2026-09-16 (και γιατί δεν ήταν προβλέψιμο):

  • Στα 100 km υπάρχουν **9** σταθμοί, από τους οποίους μόνο **2** στα 50 km. Ο κατάλογος έχει
    38.870 σταθμούς παγκοσμίως· ο Θερμαϊκός είναι φτωχός σε σταθμούς GHCNh, όχι πλούσιος.

  • Ο ΚΟΝΤΙΝΟΤΕΡΟΣ ΣΤΑΘΜΟΣ ΕΙΝΑΙ ΝΕΚΡΟΣ. Το `GRM00016620` «SEDES(GAFB)» είναι στα **10,03 km** —
    πιο κοντά από το αεροδρόμιο — αλλά η σειρά του σταματά το **1970**. Είναι ιστορικό υλικό,
    ποτέ ζωντανό κανάλι. Χωρίς την απογραφή θα είχε επιλεγεί ως «ο κοντινότερος».

  • Ο ΣΤΑΘΜΟΣ ΤΟΥ ΑΕΡΟΔΡΟΜΙΟΥ ΑΡΧΙΖΕΙ ΤΟ **1875**, όχι το 1960. Το μητρώο έγραφε 1960-07-01 —
    αυτό ήταν η αρχή του ISD, όχι του οργάνου. Οι 68 χρονιές είναι σε τρία μπλοκ: 1875–1876
    (119 records), 1960–1971, και 1973–2026. Το **1972 λείπει** ολόκληρο.

ΧΡΗΣΗ:
  discover_stations.py                 # ρωτά NOAA, γράφει το artefact
  discover_stations.py --from DIR      # χωρίς δίκτυο, από DIR/ghcnh-station-list.csv + inv.txt
  discover_stations.py --radius-km 150 # ευρύτερο πλαίσιο (το artefact σημειώνει τη ζώνη)
Έξοδος 3: η πηγή δεν απάντησε — το artefact ΔΕΝ αγγίζεται.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ghcnh as G  # noqa: E402

# Πόσα έτη πίσω μετρά το «ενεργός». Η φρεσκάδα του ΙΔΙΟΥ του GHCNh είναι ~2 εβδομάδες (μετρήθηκε:
# τελευταία παρατήρηση 2026-09-01 σε αρχείο που ξαναγράφτηκε 2026-09-16), άρα «φέτος ή πέρυσι»
# είναι το σωστό κατώφλι για «ζωντανός σταθμός», όχι ημέρες.
ACTIVE_WITHIN_YEARS = 1
# Κάτω από αυτό, η σειρά είναι θραύσμα και όχι σειρά. Το 1875–1876 του αεροδρομίου έχει 119
# records σε 2 έτη — υπαρκτό, αλλά δεν στηρίζει κανένα συμπέρασμα μόνο του.
MIN_RECORDS = 1000


def recommend(row: dict, this_year: int) -> tuple[str, str]:
    """ΝΑΙ/ΟΧΙ και ο λόγος. Η αρχή του brief: «store stations that materially improve historical
    meteorological context» — όχι ό,τι βρίσκεται μέσα στην ακτίνα."""
    d, tier = row["distance_km"], row["tier"]
    last, recs = row["last_year"], row["records"]
    if recs < MIN_RECORDS:
        return "no", f"θραύσμα σειράς: {recs} records σε {row['years_present']} έτη"
    if tier == "CORE":
        if last is not None and last >= this_year - ACTIVE_WITHIN_YEARS:
            return "yes", (f"CORE {d} km, ενεργός ως {last} — τοπικό πλαίσιο· ΑΡΧΕΙΟ με καθυστέρηση "
                           f"εβδομάδων, όχι τρέχουσα κατάσταση")
        return "yes", (f"CORE {d} km αλλά σιωπά από {last} — ΜΟΝΟ ιστορικό, ποτέ τρέχουσα "
                       f"κατάσταση")
    if last is None or last < this_year - ACTIVE_WITHIN_YEARS:
        return "no", f"REGIONAL {d} km και σιωπά από {last} — ούτε τοπικό ούτε τρέχον"
    if d <= 80.0:
        return "yes", (f"REGIONAL {d} km, ενεργός ως {last} — πλαίσιο λεκάνης "
                       f"(Αξιός/Αλιάκμονας/Στρυμόνας)")
    return "no", (f"REGIONAL {d} km, ενεργός ως {last} — πολύ μακριά για να προσθέσει στο "
                  f"τοπικό πλαίσιο· το brief απαγορεύει αυτόματη εισαγωγή στα 100 km")


def archived_facts() -> dict:
    """Μεταβλητές και πρώτη/τελευταία ΠΑΡΑΤΗΡΗΣΗ — από το δικό μας αρχείο, όχι από την απογραφή.

    Το brief ζητά «variables available» ανά σταθμό. Ο κατάλογος της NOAA ΔΕΝ τις δίνει, και η
    απογραφή μετρά μόνο records. Τις ξέρουμε ΜΟΝΟ για ό,τι κατεβάσαμε (`summarise.py`)· για τους
    σταθμούς που απορρίφθηκαν μένουν κενές — και αυτό γράφεται, δεν συμπληρώνεται.
    """
    if not G.SUMMARY.exists():
        return {}
    data = json.loads(G.SUMMARY.read_text(encoding="utf-8"))
    return {sid: {"variables": ";".join(v["variables"]),
                  "first_observation": v["first_observation"],
                  "last_observation": v["last_observation"]}
            for sid, v in data.get("stations", {}).items()}


def build(stations: list[dict], inv: dict, radius_km: float, this_year: int) -> list[dict]:
    rows = []
    facts = archived_facts()
    for s in G.near(stations, radius_km):
        sp = G.span(inv.get(s["station_id"], {}))
        row = {**s, **sp, "variables": None, "first_observation": None, "last_observation": None}
        row.update(facts.get(s["station_id"], {}))
        # Πληρότητα: έτη με records / έτη στο διάστημα. Μέτρο ΚΑΛΥΨΗΣ, όχι ποιότητας.
        span_years = (sp["last_year"] - sp["first_year"] + 1) if sp["first_year"] else 0
        row["year_completeness"] = round(sp["years_present"] / span_years, 3) if span_years else None
        row["recommended"], row["reason"] = recommend(row, this_year)
        rows.append(row)
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="src", type=Path, default=None)
    ap.add_argument("--radius-km", type=float, default=G.REGIONAL_KM)
    ap.add_argument("--this-year", type=int, default=None)
    ap.add_argument("--out", type=Path, default=G.INVENTORY_OUT)
    a = ap.parse_args()

    this_year = a.this_year or int(G.utcnow_iso()[:4])
    wanted_ids: set[str] | None = None

    try:
        if a.src:
            text = (a.src / "ghcnh-station-list.csv").read_text(encoding="utf-8", errors="replace")
            stations = G.parse_station_list(text)
            inv_lines = (a.src / "ghcnh-inventory.txt").read_text(
                encoding="utf-8", errors="replace").splitlines()
        else:
            with G._request(G.STATION_LIST_URL) as r:
                text = r.read().decode("utf-8", "replace")
            stations = G.parse_station_list(text)
            # Μόνο οι σταθμοί της ακτίνας ταξιδεύουν στη μνήμη: η απογραφή είναι 93 MB και
            # διαβάζεται ΡΟΪΚΑ, γραμμή-γραμμή, χωρίς να αποθηκευτεί.
            wanted_ids = {s["station_id"] for s in G.near(stations, a.radius_km)}
            inv_lines = _stream_inventory()
    except (urllib.error.URLError, OSError) as e:
        print(f"✗ η πηγή δεν απάντησε: {e}", file=sys.stderr)
        return 3

    if not stations:
        print("✗ άδειος κατάλογος σταθμών", file=sys.stderr)
        return 3

    inv = G.parse_inventory(inv_lines, wanted_ids)
    rows = build(stations, inv, a.radius_km, this_year)
    if not rows:
        print("✗ κανένας σταθμός στην ακτίνα — απροσδόκητο", file=sys.stderr)
        return 3

    cols = ["station_id", "station_name", "tier", "distance_km", "latitude", "longitude",
            "elevation_m", "wmo_id", "icao", "iso_code", "first_year", "last_year",
            "years_present", "missing_years", "year_completeness", "records",
            "first_observation", "last_observation", "variables", "recommended", "reason"]
    a.out.parent.mkdir(parents=True, exist_ok=True)
    tmp = a.out.with_suffix(".csv.part")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({c: ("" if r.get(c) is None else r.get(c)) for c in cols})
    tmp.replace(a.out)

    G.write_json({
        "generated": G.utcnow_iso(),
        "source": {"dataset": G.DATASET, "version": G.DATASET_VERSION,
                   "station_list": G.STATION_LIST_URL, "inventory": G.INVENTORY_URL,
                   "documentation": G.DOCUMENTATION_URL, "licence": G.LICENCE},
        "reference_point": {"lat": G.REF_LAT, "lon": G.REF_LON,
                            "note": "ίδιο με common.TARGETS['inner']"},
        "radius_km": a.radius_km,
        "tiers": {"CORE_km": G.CORE_KM, "REGIONAL_km": G.REGIONAL_KM},
        "note": ("Η απογραφή της NOAA μετρήθηκε ΠΑΛΙΑ ως προς το τρέχον έτος "
                 "(3.073 έναντι 13.317 πραγματικών records για το 2026 του GRMU0016622). "
                 "Χρησιμοποιείται για περίοδο και βάθος, ΟΧΙ για φρεσκάδα."),
        "stations": rows,
    }, a.out.with_suffix(".json"))

    sel = [r for r in rows if r["recommended"] == "yes"]
    print(f"σταθμοί ≤{a.radius_km:g} km: {len(rows)} — προτείνονται {len(sel)}")
    for r in rows:
        mark = "✓" if r["recommended"] == "yes" else "·"
        print(f"  {mark} {r['distance_km']:>6.2f} km  {r['station_id']:<13} {r['tier']:<8} "
              f"{str(r['first_year']):>4}-{str(r['last_year']):<4} {r['records']:>9,}  "
              f"{r['station_name'][:34]:<34} {r['reason']}")
    print(f"→ {G.rel(a.out)}")
    return 0


def _stream_inventory():
    with G._request(G.INVENTORY_URL) as r:
        for raw in r:
            yield raw.decode("utf-8", "replace")


if __name__ == "__main__":
    raise SystemExit(main())
