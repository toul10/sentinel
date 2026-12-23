#!/usr/bin/env python3
"""
Κατεβάζει ιστορικά δεδομένα Copernicus Marine για τον Θερμαϊκό σε CSV.

ΑΠΑΙΤΕΙ ΛΟΓΑΡΙΑΣΜΟ (δωρεάν): https://marine.copernicus.eu/
Μία φορά:  tools/copernicus/.venv/bin/copernicusmarine login
Μετά:      tools/copernicus/.venv/bin/python tools/copernicus/fetch_thermaikos.py

Επαληθευμένο 2026-09-04 με copernicusmarine 2.4.1:
  - `describe` δουλεύει ΧΩΡΙΣ login· `subset` ΟΧΙ.
  - cmems_mod_med_phy-temp_my_4.2km_P1D-m: time 1987-01-01 → 2026-07-31, ημερήσιο,
    πλέγμα 1/24° (~4 km), κάλυψη 30,19–45,98 N / −6–36,3 E ⇒ ο Θερμαϊκός είναι μέσα.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import copernicusmarine as cm

CRED_FILE = Path.home() / ".copernicusmarine" / ".copernicusmarine-credentials"


def have_credentials() -> bool:
    """`subset` ζητά διαδραστικά username αν λείπουν credentials — και το script κολλάει.

    Επαληθεύτηκε 2026-09-04: χωρίς login, η πρώτη κλήση τυπώνει
    «Copernicus Marine username:» και περιμένει stdin. Οπότε ελέγχουμε πρώτα.
    """
    if os.environ.get("COPERNICUSMARINE_SERVICE_USERNAME") and os.environ.get(
        "COPERNICUSMARINE_SERVICE_PASSWORD"
    ):
        return True
    return CRED_FILE.exists()

# --- Θερμαϊκός: bounding box του κόλπου ---------------------------------------
BBOX = dict(
    minimum_longitude=22.5,
    maximum_longitude=23.2,
    minimum_latitude=40.3,
    maximum_latitude=40.7,
)
# Το ρηχότερο επίπεδο του μοντέλου είναι **1,018 m** — σχεδόν ακριβώς το βάθος του node (1,0 m).
# Κρατάμε ΜΟΝΟ αυτό: το δεύτερο επίπεδο (3,166 m) διπλασιάζει τον όγκο χωρίς να προσθέτει
# κάτι για τη σύγκριση με το node.
DEPTH = dict(minimum_depth=0.0, maximum_depth=2.0)

# ΠΕΡΙΟΡΙΣΜΟΣ ΠΟΥ ΕΠΑΛΗΘΕΥΤΗΚΕ (2026-09-04): στο bbox μας υπάρχουν 37 κελιά με νερό και το
# βορειότερο είναι **40,479 N**. Ο εσωτερικός μυχός (~40,6 N, όπου πάει το node) είναι mask
# στεριάς στα 4,2 km. Άρα τα δεδομένα αυτά είναι **περιφερειακό context και κλιματολογία**,
# ΟΧΙ σύγκριση σημείου-προς-σημείο με το node.

START = "2019-01-01"   # βλ. README: το πλήρες 1993→ είναι ~1 GB CSV και δεν χρειάζεται για το pilot
END = "2026-07-31"

# data/external/ — ΕΚΤΟΣ git (docs/80 §2). Το app/ δεν διαβάζει ποτέ από εδώ· το baseline φτάνει
# στο app μέσω data/derived/climatology.json.
OUT = Path(__file__).resolve().parents[2] / "data" / "external" / "copernicus"

# (dataset_id, variables, φάκελος) — όλα daily-mean reanalysis, 4.2 km
JOBS: list[tuple[str, list[str], str]] = [
    # ΦΥΣΙΚΗ
    ("cmems_mod_med_phy-temp_my_4.2km_P1D-m", ["thetao"], "temperature"),
    ("cmems_mod_med_phy-sal_my_4.2km_P1D-m", ["so"], "salinity"),
    # friver = εισροή γλυκού νερού από ποτάμια — ο βασικός οδηγός του Pollution Anomaly
    # `friver`: ΕΠΟΧΙΚΟ ΠΛΑΙΣΙΟ ΜΟΝΤΕΛΟΥ — ΟΧΙ παρατηρούμενη παροχή. Ανακατασκευάζεται από τη δική του
    # κλιματολογία ημέρας-του-έτους με R² = 0,99990· τα «γεγονότα» είναι 15–17 Απριλίου κάθε
    # έτους. Ως δυναμικός predictor ισοδυναμεί με dummy μήνα (`24` §2.92).
    ("cmems_mod_med_phy-wflux_my_4.2km_P1D-m", ["friver", "pr", "evs"], "waterflux"),
    # mlotst = βάθος στρώματος ανάμειξης — δείκτης στρωμάτωσης για το Bloom Risk
    ("cmems_mod_med_phy-mld_my_4.2km_P1D-m", ["mlotst"], "mixedlayer"),
    # ΡΕΥΜΑΤΑ — ΠΡΟΣΤΕΘΗΚΑΝ 2026-09-12. Η τεκμηρίωση (`70` γρ. 17) διαφήμιζε «ρεύματα» επί μήνες
    # ενώ το script ΔΕΝ τα ζητούσε ποτέ και ο δίσκος δεν τα είχε. Είναι ο predictor που λείπει από
    # κάθε μετρική πλουμίου: χωρίς uo/vo, «πού πάει το γλυκό νερό» δεν απαντιέται — και το `friver`
    # δεν βοηθά, γιατί είναι ημερολόγιο (C-2). Ένα επίπεδο, ημερήσιο: ~20–25 MB.
    ("cmems_mod_med_phy-cur_my_4.2km_P1D-m", ["uo", "vo"], "currents"),
    # ΒΙΟΓΕΩΧΗΜΕΙΑ
    ("cmems_mod_med_bgc-plankton_my_4.2km_P1D-m", ["chl", "phyc"], "chlorophyll"),
    ("cmems_mod_med_bgc-nut_my_4.2km_P1D-m", ["no3", "po4", "nh4"], "nutrients"),
    ("cmems_mod_med_bgc-bio_my_4.2km_P1D-m", ["o2"], "oxygen"),
    ("cmems_mod_med_bgc-car_my_4.2km_P1D-m", ["ph"], "ph"),
]

# Μηνιαία κλιματολογία με avg ΚΑΙ std ανά μήνα — αυτό είναι το εποχικό baseline
# που ένα 4μηνο pilot δεν μπορεί να φτιάξει μόνο του (βλ. docs/21 §cold-start).
CLIMATOLOGY: list[tuple[str, list[str], str]] = [
    (
        "cmems_mod_med_phy_my_4.2km-climatology_P1M-m",
        ["thetao_avg", "thetao_std", "so_avg", "so_std", "mlotst_avg", "mlotst_std"],
        "climatology-phy",
    ),
    (
        "cmems_mod_med_bgc_my_4.2km-climatology_P1M-m",
        ["chl_avg", "chl_std", "no3_avg", "no3_std", "o2_avg", "o2_std"],
        "climatology-bgc",
    ),
]


def run(dataset_id: str, variables: list[str], folder: str, *, timed: bool, dry: bool) -> bool:
    out_dir = OUT / folder
    out_dir.mkdir(parents=True, exist_ok=True)
    kwargs = dict(
        dataset_id=dataset_id,
        variables=variables,
        file_format="csv",
        output_directory=str(out_dir),
        output_filename=f"{folder}.csv",
        overwrite=True,
        dry_run=dry,
        **BBOX,
        **DEPTH,
    )
    if timed:
        kwargs.update(start_datetime=START, end_datetime=END)
    print(f"→ {dataset_id}  vars={','.join(variables)}")
    try:
        cm.subset(**kwargs)
        return True
    except Exception as exc:  # noqa: BLE001 — θέλουμε να συνεχίσει στα υπόλοιπα
        print(f"   ✗ {type(exc).__name__}: {exc}")
        return False


def main() -> int:
    dry = "--dry-run" in sys.argv
    if not have_credentials():
        print(
            "✗ Λείπουν credentials Copernicus Marine.\n"
            "  1. Δωρεάν εγγραφή: https://data.marine.copernicus.eu/register\n"
            "  2. Μία φορά:  tools/copernicus/.venv/bin/copernicusmarine login\n"
            "  (ή env: COPERNICUSMARINE_SERVICE_USERNAME / _PASSWORD)\n\n"
            "  Το `describe` δουλεύει χωρίς login· το `subset` όχι.",
            file=sys.stderr,
        )
        return 2
    ok = 0
    total = 0
    for ds, vars_, folder in JOBS:
        total += 1
        ok += run(ds, vars_, folder, timed=True, dry=dry)
    for ds, vars_, folder in CLIMATOLOGY:
        total += 1
        ok += run(ds, vars_, folder, timed=False, dry=dry)
    print(f"\n{ok}/{total} επιτυχή. Έξοδος: {OUT}")
    if ok < total:
        print("Αν βλέπεις σφάλμα σύνδεσης, τρέξε πρώτα:  copernicusmarine login")
    return 0 if ok == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
