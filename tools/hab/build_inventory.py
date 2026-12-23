#!/usr/bin/env python3
"""
Παράγει το μητρώο ΕΠΕΙΣΟΔΙΩΝ (όχι εγγράφων) από τις αποφάσεις της Διαύγειας.

Κάθε πεδίο εδώ προέρχεται από έγγραφο. Ό,τι δεν προκύπτει από έγγραφο **μένει κενό** — δεν
υπάρχει στήλη που να γεμίζει με εκτίμηση. Ειδικά:

  • `event_start` είναι η ημερομηνία της **ΑΠΟΦΑΣΗΣ**, όχι της δειγματοληψίας. Η δειγματοληψία
    προηγείται κατά άγνωστο διάστημα (ο importer του `data/curated/` το δηλώνει ως 1–7 ημέρες
    χωρίς να το μετρά). **Αυτή η αβεβαιότητα είναι μεγαλύτερη από τον ορίζοντα πρόβλεψης
    24/48/72 h** — γι' αυτό η στήλη λέγεται `decision_start`, όχι `event_start`.
  • `event_peak` ΔΕΝ παράγεται. Καμία απόφαση δεν δηλώνει κορύφωση· θα ήταν κατασκευή.
  • `event_end` ΔΕΝ ταυτίζεται με βιολογικό τέλος — είναι η **άρση**, διοικητική πράξη που
    απαιτεί καθαρά δείγματα και άρα **έπεται** του βιολογικού τέλους.
  • `confidence` είναι συνάρτηση του ΤΙ ΓΡΑΦΕΙ το έγγραφο (είδος, κύτταρα, σταθμοί), όχι της
    βιολογικής βεβαιότητας.
"""
from __future__ import annotations

import csv
import datetime as dt
import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "analysis" / "hab"

spec = importlib.util.spec_from_file_location("ce", Path(__file__).parent / "consolidate_events.py")
ce = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ce)

GAP, SPATIAL = 14, "gulf"


def zone_km() -> dict[str, float | None]:
    p = ROOT / "data" / "curated" / "zdm_zone_distance.csv"
    return {x["zone"]: (float(x["km_min"]) if x["km_min"] else None)
            for x in csv.DictReader(p.open(encoding="utf-8"))}


def band(km: float | None) -> str:
    if km is None:
        return "unknown"
    for lo, hi, name in [(0, 3, "0-3km"), (3, 10, "3-10km"), (10, 25, "10-25km"), (25, 50, "25-50km")]:
        if lo <= km < hi:
            return name
    return ">50km"


def liftings() -> list[dict]:
    src = ROOT / "data" / "curated" / "shellfish_closures.csv"
    return [dict(zone=x["zone"], d=dt.date.fromisoformat(x["issue_date"]), ada=x["ada"])
            for x in csv.DictReader(src.open(encoding="utf-8")) if x["act_type"] == "άρση"]


def main() -> int:
    import pandas as pd

    zkm, lifts = zone_km(), liftings()
    recs = []
    for reason in ("toxic_phytoplankton", "biotoxin_flesh"):
        rows = ce.load(reason)
        for i, ep in enumerate(sorted(ce.cluster(rows, GAP, SPATIAL, True),
                                      key=lambda e: min(x["date"] for x in e)), 1):
            d0 = min(e["date"] for e in ep)
            d1 = max(e["date"] for e in ep)
            zones = sorted({e["zone"] for e in ep})
            kms = [zkm.get(z) for z in zones if zkm.get(z) is not None]
            gen = sorted(frozenset().union(*(e["genera"] for e in ep)))
            # η πρώτη άρση μετά το τέλος, σε οποιαδήποτε από τις ζώνες του επεισοδίου
            after = [l["d"] for l in lifts if l["zone"] in zones and l["d"] > d1]
            cells = ce.max_cells(ep)
            n_sp = sum(1 for e in ep if e["species"])
            n_cl = sum(1 for e in ep if e["cells"])
            recs.append(dict(
                event_id=f"{'TOX' if reason=='toxic_phytoplankton' else 'FLESH'}-{i:02d}",
                target_class=reason,
                decision_start=d0.isoformat(),
                decision_last=d1.isoformat(),
                span_days=(d1 - d0).days + 1,
                n_decisions=len(ep),
                zones="|".join(zones),
                n_zones=len(zones),
                min_km_to_node=min(kms) if kms else None,
                distance_band=band(min(kms) if kms else None),
                genera="|".join(gen) if gen else "",
                max_cells_l=cells,
                n_with_species=n_sp,
                n_with_cells=n_cl,
                lifting_date=after[0].isoformat() if after else "",
                closure_days=(after[0] - d0).days if after else None,
                confidence=("high" if (n_sp and n_cl) else "medium" if (n_sp or n_cl) else "low"),
                source_documents="|".join(e["ada"] for e in ep),
                sampling_date="",          # ΣΚΟΠΙΜΑ ΚΕΝΟ — βλ. docstring
                event_peak="",             # ΣΚΟΠΙΜΑ ΚΕΝΟ
                official_threshold="",     # συμπληρώνεται μόνο αν βρεθεί στα έγγραφα
            ))
    df = pd.DataFrame(recs)
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT / "03_event_inventory.parquet", index=False)
    df.to_csv(OUT / "03_event_inventory.csv", index=False)
    print(f"✓ {len(df)} επεισόδια → analysis/hab/03_event_inventory.{{parquet,csv}}")
    for k, g in df.groupby("target_class"):
        print(f"\n  {k}: {len(g)} επεισόδια από {g.n_decisions.sum()} αποφάσεις")
        print("   ", dict(g.distance_band.value_counts()))
        print("    confidence:", dict(g.confidence.value_counts()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
