#!/usr/bin/env python3
"""
Ενοποιεί κάθε ΕΞΩΤΕΡΙΚΗ πηγή σε ένα tidy πίνακα παρατηρήσεων: data/curated/observations.csv

ΓΙΑΤΙ TIDY ΚΑΙ ΟΧΙ WIDE: οι πηγές έχουν άλλες παραμέτρους η καθεμία (ο ΟΛΘ έχει 16, το
Open-Meteo 8, τα citizen reports καμία αριθμητική). Ένας wide πίνακας θα ήταν 90% κενός και
θα έσπαγε σε κάθε νέα πηγή. Το tidy σχήμα δέχεται νέα παράμετρο χωρίς migration.

ΤΙ ΔΕΝ ΜΠΑΙΝΕΙ ΕΔΩ: οι μετρήσεις του ίδιου του node. Είναι σταθερού σχήματος, 15λεπτες και
πολλές — ανήκουν στον wide `readings` hypertable του docs/20. Διαφορετικό access pattern.
"""
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CUR = ROOT / "data" / "curated"
OUT = CUR / "observations.csv"

FIELDS = [
    "source", "observation_class", "region",
    "station_id", "station_label", "lat", "lon", "depth_m",
    "time", "time_precision",
    "parameter", "value", "unit", "censor", "detection_limit",
    "uncertainty", "uncertainty_pct", "qc",
    "method", "licence", "source_file", "retrieved_at",
    # --- D1/D4/D7: ταυτότητα σταθμού και προέλευση ημερομηνίας (FINDINGS_pdf §1, §2, P-C, P-F)
    "station_key",              # S_1_2 | S_5_6 | S_KRIP | S_BREAK | '' — ΠΟΤΕ εικασία
    "station_label_canonical",
    "station_key_source",
    "coord_status",             # πώς προέκυψε το lat/lon της γραμμής
    "lat_refuted", "lon_refuted",   # συντεταγμένη απορριμμένη ως outlier — προέλευση, ΠΟΤΕ για χάρτη
    "measured_at_temp_c",       # θερμοκρασία στην οποία μετρήθηκε το pH (τεκμήριο DA-4)
    "time_source",              # report_meta | pdf_filename | '' (μη-ΟΛΘ πηγές)
]

# Όρια ευλογοφάνειας — ΟΧΙ για να «διορθώσουμε» την πηγή, αλλά για να μη διαβαστεί
# σιωπηλά ως έγκυρη μια τιμή που είναι φυσικά αδύνατη. Η τιμή μένει· αλλάζει το qc.
PLAUSIBLE = {
    "temp_c":   (0.0, 35.0),
    "ph":       (7.0, 9.5),
    "do_mg_l":  (0.0, 15.0),     # κορεσμός θαλασσινού ~7–9 mg/L στους 10–25 °C (docs/24 §2.18)· >15 αδύνατο
    "do_pct":   (0.0, 150.0),    # >150% κορεσμού δεν συντηρείται σε ανοιχτό νερό
    "tss_mg_l": (0.0, 500.0),
}


def qc_of(param: str, value: str) -> str:
    if value == "":
        return "unknown"
    lo_hi = PLAUSIBLE.get(param)
    if not lo_hi:
        return "ok"
    v = float(value)
    lo, hi = lo_hi
    return "ok" if lo <= v <= hi else "suspect"


def from_olth() -> list[dict]:
    src = CUR / "olth_measurements.csv"
    if not src.exists():
        return []
    rows = []
    for r in csv.DictReader(src.open(encoding="utf-8")):
        rows.append({
            "source": "olth",
            "observation_class": "lab",
            # Δειγματοληψία εντός λιμένος — η ίδια περιοχή με το node.
            "region": "inner_bay",
            # ΠΡΟΣΟΧΗ: το station_id είναι η ΣΕΙΡΑ στην έκθεση, όχι ταυτότητα — η διάταξη
            # των τεσσάρων σταθμών αλλάζει στα 2014–2016 (FINDINGS_pdf §1). Η ταυτότητα
            # είναι το `station_key`· κάθε ανάλυση «ανά σταθμό» δουλεύει σε ΑΥΤΟ.
            "station_id": f"olth-{r['station']}",
            "station_label": r.get("location", ""),
            # 17 από τις 21 εκθέσεις ΔΙΝΟΥΝ συντεταγμένες (DA-2 μερικώς κλειστό, FINDINGS_pdf §2).
            # ΚΑΝΟΝΑΣ: μια συντεταγμένη που απορρίφθηκε ως outlier ΔΕΝ ταξιδεύει στις στήλες
            # lat/lon — ένα flag δεν αρκεί, γιατί κάθε καταναλωτής θα έπρεπε να θυμηθεί να το
            # ελέγξει. Μένει στις lat_refuted/lon_refuted ώστε να μη χαθεί η προέλευση, και οι
            # lat/lon είναι κενές. Ο S_KRIP των 2014–2016: 1.781 m από τη modal θέση και 1.125 m
            # έξω από το πλέγμα των άλλων τριών σταθμών της ίδιας σελίδας.
            "lat": "" if r.get("coord_status") == "refuted_outlier" else r.get("lat", ""),
            "lon": "" if r.get("coord_status") == "refuted_outlier" else r.get("lon", ""),
            "lat_refuted": r.get("lat", "") if r.get("coord_status") == "refuted_outlier" else "",
            "lon_refuted": r.get("lon", "") if r.get("coord_status") == "refuted_outlier" else "",
            "depth_m": "",                 # επιφανειακή λήψη, βάθος μη δηλωμένο
            "time": r["sampled_at"],
            "time_precision": "day" if len(r["sampled_at"]) == 10 else "month",
            "parameter": r["parameter"],
            "value": r["value"],
            "unit": r["unit"],
            "censor": r["censor"],
            "detection_limit": r["detection_limit"],
            "uncertainty": r["uncertainty"],
            "uncertainty_pct": r["uncertainty_pct"],
            "qc": qc_of(r["parameter"], r["value"]),
            "method": r["method"],
            "licence": "CC BY-SA 4.0",
            "source_file": r["source_file"],
            "retrieved_at": "2026-09-04",
            "station_key": r.get("station_key", ""),
            "station_label_canonical": r.get("station_label_canonical", ""),
            "station_key_source": r.get("station_key_source", ""),
            "coord_status": r.get("coord_status", ""),
            "measured_at_temp_c": r.get("measured_at_temp_c", ""),
            "time_source": r.get("sampled_at_source", ""),
        })
    return rows


def from_bathing() -> list[dict]:
    src = ROOT / "app" / "data" / "reference" / "bathing-water.csv"
    if not src.exists():
        return []
    rows = []
    for r in csv.DictReader(src.open(encoding="utf-8")):
        for param, key, unit in [
            ("enterococci_cfu_100ml", "enterococci_cfu_100ml", "cfu/100ml"),
            ("ecoli_cfu_100ml", "ecoli_cfu_100ml", "cfu/100ml"),
        ]:
            if not r.get(key):
                continue
            rows.append({
                "source": "bathingwaterprofiles", "observation_class": "lab",
                "region": "outer_gulf",
                "station_id": r["beach_code"], "station_label": r["beach_name"],
                "lat": "", "lon": "", "depth_m": "",
                "time": r["sampled_at"], "time_precision": "minute",
                "parameter": param, "value": r[key], "unit": unit,
                "censor": "", "detection_limit": "", "uncertainty": "", "uncertainty_pct": "",
                "qc": "ok", "method": "",
                "licence": "ΥΠΕΝ — χωρίς δηλωμένη άδεια επαναχρησιμοποίησης",
                "source_file": r["source_url"], "retrieved_at": r["retrieved_at"],
                "station_key": "", "station_label_canonical": "", "station_key_source": "",
                "coord_status": "", "measured_at_temp_c": "", "time_source": "",
                "lat_refuted": "", "lon_refuted": "",
            })
    return rows


def main() -> int:
    rows = from_olth() + from_bathing()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)

    by_src: dict[str, int] = {}
    qc: dict[str, int] = {}
    keys: dict[str, int] = {}
    cstat: dict[str, int] = {}
    coords = 0
    for r in rows:
        by_src[r["source"]] = by_src.get(r["source"], 0) + 1
        qc[r["qc"]] = qc.get(r["qc"], 0) + 1
        if r["lat"]:
            coords += 1
            cstat[r["coord_status"]] = cstat.get(r["coord_status"], 0) + 1
        if r["station_key"]:
            keys[r["station_key"]] = keys.get(r["station_key"], 0) + 1
    print(f"{len(rows)} παρατηρήσεις → {OUT}")
    for k, v in sorted(by_src.items()):
        print(f"  {k:22} {v}")
    print("  qc:                  ", ", ".join(f"{k}={v}" for k, v in sorted(qc.items())))
    print(f"  δειγματοληψίες ΟΛΘ:   {len({r['time'] for r in rows if r['source'] == 'olth'})}")
    print("  station_key:         ", ", ".join(f"{k}={v}" for k, v in sorted(keys.items()))
          or "καμία")
    print(f"  με συντεταγμένες:     {coords}/{len(rows)}")
    for k, v in sorted(cstat.items()):
        flag = "  ← ΔΕΝ μπαίνει σε χάρτη χωρίς φίλτρο" if k == "refuted_outlier" else ""
        print(f"      {k:24} {v}{flag}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
