#!/usr/bin/env python3
"""
Τα τοξικά επεισόδια της Διαύγειας ως γραμμές event ledger (`22` §8.1).

ΓΙΑΤΙ ΧΩΡΙΣΤΟ ΑΡΧΕΙΟ ΚΑΙ ΟΧΙ ΠΡΟΣΘΗΚΗ ΣΤΟ `event_ledger.csv`. Εκείνο είναι **χειρόγραφο**, με γεγονότα
διαβασμένα ένα-ένα από δημοσιεύσεις και ανακοινώσεις: δεν αναπαράγεται από τίποτα και δεν είναι στο ανοιχτό
repo. Αυτό εδώ είναι **παράγωγο**: βγαίνει μηχανικά από το `shellfish_closures.csv` + `zdm_zone_distance.csv`
και ξαναφτιάχνεται όποτε θέλεις. Στο ίδιο αρχείο, μια αναπαραγωγή θα έσβηνε τα χειρόγραφα. Οι στήλες τους είναι
ίδιες (`FIELDS`).

ΤΙ ΕΙΝΑΙ ΚΑΘΕ ΓΡΑΜΜΗ. Μια απόφαση **λήψης** υγειονομικών μέτρων για **τοξικό φυτοπλαγκτόν** —
δηλαδή το εργαστήριο του ΑΠΘ μέτρησε κύτταρα πάνω από το όριο. Είναι το **σκληρότερο** ground
truth που έχει το έργο: εργαστηριακή μέτρηση, με είδος και αριθμό, σε νομική πράξη.

ΤΙ ΔΕΝ ΕΙΝΑΙ, ΚΑΙ ΓΡΑΦΕΤΑΙ ΣΕ ΚΑΘΕ ΓΡΑΜΜΗ:
  • **Δεν είναι γεγονός στο σημείο μας.** Η κοντινότερη ζώνη (Παλιομάνα) απέχει **6,3 km**, η πιο
    ενεργή (Χαλάστρα) **13,5–16,6 km** (`70` §13.1). Το `km_from_site` μπαίνει στο `notes` ώστε να
    μπορεί να φιλτραριστεί — και ο κανόνας του `research` §7.1 («πρώτο φίλτρο: τοποθεσία, όχι
    αισθητήρας») να εφαρμοστεί από όποιον το διαβάσει.
  • **Η ημερομηνία είναι της απόφασης**, όχι της δειγματοληψίας — που προηγείται 1–7 ημέρες.
    Το παράθυρο `t_start`/`t_end` ανοίγει **7 ημέρες πίσω** γι' αυτόν ακριβώς τον λόγο.
  • **`detected_by_engine: n/a`** — δεν υπάρχει engine, δεν υπάρχει node. Είναι seed για
    μελλοντική αξιολόγηση, όχι αποτέλεσμα.

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/import/build_closure_events.py
Έξοδος: data/curated/event_ledger_closures.csv
"""
from __future__ import annotations

import csv
import sys
from datetime import timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CLOSURES = ROOT / "data" / "curated" / "shellfish_closures.csv"
ZONES = ROOT / "data" / "curated" / "zdm_zone_distance.csv"
OUT = ROOT / "data" / "curated" / "event_ledger_closures.csv"
FIELDS = ["event_id", "t_start_utc", "t_end_utc", "source", "engine_state", "label", "evidence", "visit_id",
          "detected_by_engine", "latency_h", "threshold_version", "notes"]
LOOKBACK_DAYS = 7          # η δειγματοληψία προηγείται 1–7 ημέρες της απόφασης
IN_RANGE_KM = 10.0         # «εντός εμβέλειας» κατά `research` §7.1


def main() -> int:
    for f in (CLOSURES, ZONES):
        if not f.exists():
            sys.exit(f"Λείπει {f}")
    cl = pd.read_csv(CLOSURES)
    zd = pd.read_csv(ZONES).set_index("zone")

    tox = cl[(cl.reason_class == "toxic_phytoplankton") & (cl.act_type == "λήψη")].copy()
    tox["date"] = pd.to_datetime(tox.issue_date)
    tox = tox.sort_values(["date", "zone", "ada"])

    rows, n_range = [], 0
    for i, e in enumerate(tox.itertuples(), 1):
        km = zd.km_min.get(e.zone)
        km_s = f"{km:.1f} km" if pd.notna(km) else "άγνωστη απόσταση (ζώνη εκτός μητρώου)"
        in_range = pd.notna(km) and km <= IN_RANGE_KM
        n_range += in_range
        # ΚΕΙΜΕΝΟ, ΟΧΙ ΑΡΙΘΜΟΣ, ΚΑΙ ΕΠΙΤΗΔΕΣ: μια απόφαση μπορεί να καλύπτει **πολλά σημεία**
        # της ίδιας ζώνης και τότε γράφει «1957 · 1565». Μια στήλη float θα τα έχανε ή θα
        # διάλεγε ένα αυθαίρετα.
        cells = f" · {e.cells_per_l} κύτ./L" if isinstance(e.cells_per_l, str) and e.cells_per_l else ""
        sp = e.species if isinstance(e.species, str) and e.species else "είδος μη καταγεγραμμένο"
        rows.append({
            "event_id": f"C-{i:03d}",
            "t_start_utc": (e.date - timedelta(days=LOOKBACK_DAYS)).strftime("%Y-%m-%dT00:00:00Z"),
            "t_end_utc": e.date.strftime("%Y-%m-%dT23:59:59Z"),
            "source": "shellfish_closure",
            "engine_state": "none",
            "label": "real_event",
            "evidence": f"Απόφαση ΠΚΜ {e.ada} — λήψη υγειονομικών μέτρων, ζώνη {e.zone}: "
                        f"{sp}{cells}. {e.url}",
            "visit_id": "",
            "detected_by_engine": "n/a",
            "latency_h": "",
            "threshold_version": "pre-deployment",
            "notes": f"ΑΝΘ τοξικό (εργαστήριο ΑΠΘ) · {km_s} από τη Νέα Παραλία · "
                     f"{'ΕΝΤΟΣ' if in_range else 'ΕΚΤΟΣ'} {IN_RANGE_KM:.0f} km · "
                     f"ημερομηνία ΑΠΟΦΑΣΗΣ — δειγματοληψία 1–7 ημ. νωρίτερα",
        })

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, quoting=csv.QUOTE_MINIMAL)
        w.writeheader()
        w.writerows(rows)

    print(f"παράγωγο από Διαύγεια: {len(rows)} τοξικά επεισόδια")
    print(f"  εντός {IN_RANGE_KM:.0f} km από το σημείο μας: **{n_range}/{len(rows)}**")
    by_zone = pd.DataFrame(rows).notes.str.extract(r"· ([\d,.]+ km|άγνωστη[^·]*)")[0]
    print("  ανά απόσταση:", by_zone.value_counts().to_dict())
    print(f"→ {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
