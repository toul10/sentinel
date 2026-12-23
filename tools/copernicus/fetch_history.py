#!/usr/bin/env python3
"""
Κατεβάζει το ΜΑΚΡΥ ιστορικό (1987→2018) για θερμοκρασία και αλατότητα.

ΓΙΑΤΙ ΥΠΑΡΧΕΙ ΧΩΡΙΣΤΑ από το fetch_thermaikos.py: εκείνο κατεβάζει 2019→σήμερα για όλες τις
μεταβλητές (το «τώρα» του pilot). Αυτό εδώ κατεβάζει μόνο δύο μεταβλητές αλλά 32 επιπλέον χρόνια,
γιατί τρία πράγματα ΑΠΑΙΤΟΥΝ μακρά σειρά και δεν βγαίνουν με 7 χρόνια:

  1. Τάση θέρμανσης του Θερμαϊκού με διάστημα εμπιστοσύνης — 7 χρόνια δεν είναι κλίμα.
  2. Marine heatwaves κατά Hobday et al. 2016: το πρότυπο ΑΠΑΙΤΕΙ baseline ≥30 ετών.
     Με 7 χρόνια in-sample το κατώφλι φουσκώνει και οι μετρήσεις είναι κάτω όρια (docs/71 §2).
  3. Δική μας κλιματολογία αντί του προϊόντος 1993–2020, που είναι 0,88 °C ψυχρότερο
     από το 2019–2025 (docs/71 §1.3) — δηλαδή δεν περιγράφει το σημερινό κλίμα.

Ίδιο bbox, ίδιο βάθος, ίδιος φάκελος-ζώνη (data/external/, εκτός git) με το fetch_thermaikos.py.
Χρήση: tools/copernicus/.venv/bin/python tools/copernicus/fetch_history.py [--dry-run]
"""
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "data" / "external" / "copernicus"

START, END = "1987-01-01", "2018-12-31"
BBOX = dict(minimum_longitude=22.5, maximum_longitude=23.2,
            minimum_latitude=40.3, maximum_latitude=40.7,
            minimum_depth=0, maximum_depth=5)

JOBS = [
    ("cmems_mod_med_phy-temp_my_4.2km_P1D-m", ["thetao"], "temperature-history"),
    ("cmems_mod_med_phy-sal_my_4.2km_P1D-m", ["so"], "salinity-history"),
]


def main() -> int:
    dry = "--dry-run" in sys.argv
    creds = Path.home() / ".copernicusmarine" / ".copernicusmarine-credentials"
    if not creds.exists():
        print(f"Λείπουν credentials ({creds}). Τρέξε: copernicusmarine login", file=sys.stderr)
        return 2
    import copernicusmarine as cm
    for dataset_id, variables, folder in JOBS:
        d = OUT / folder
        d.mkdir(parents=True, exist_ok=True)
        print(f"→ {folder}: {dataset_id} {variables} {START}…{END}", flush=True)
        if dry:
            continue
        cm.subset(dataset_id=dataset_id, variables=variables,
                  start_datetime=START, end_datetime=END, **BBOX,
                  output_directory=str(d), file_format="csv",
                  overwrite=True, disable_progress_bar=True)
        n = sum(1 for f in d.glob("*.csv") for _ in f.open())
        print(f"  ✔ {folder}: {n:,} γραμμές", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
