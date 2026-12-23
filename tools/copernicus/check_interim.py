#!/usr/bin/env python3
"""
E-06 — ΠΟΥ τελειώνει το consolidated reanalysis και πού αρχίζει το interim.

ΓΙΑΤΙ ΥΠΑΡΧΕΙ (2026-09-09). Το `docs/24` §8 E-06 έλεγε ότι «το ακριβές όριο του consolidated
τμήματος δεν εκτίθεται στον κατάλογο» και γι' αυτό το 2025 έφερε † προληπτικά. Ο κατάλογος
όντως δεν το εκθέτει ως πεδίο — αλλά **τα ίδια τα ονόματα των αρχείων το γράφουν**:

    20250731_d-CMCC--TEMP-MFSe3r1 -MED-b20240131_re-sv01.00.nc   ← re  = reanalysis
    20250801_d-CMCC--TEMP-MFSe3r1i-MED-b20250907_in-sv01.00.nc   ← in  = interim
                              ^ το «i» του μοντέλου αλλάζει κι αυτό

Η περιγραφή του προϊόντος το επιβεβαιώνει με λόγια: «The datasets are extended every year as
well as on a monthly basis through one-month extensions in **interim mode**, reaching one month
before present» — και το interim έχει **δικό του DOI** (10.48670/mds-00375).

ΤΟ ΕΡΓΑΛΕΙΟ ΔΕΝ ΚΑΤΕΒΑΖΕΙ ΤΙΠΟΤΑ: `get --dry-run` ζητά μόνο τη λίστα αρχείων.

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/copernicus/check_interim.py [--json]
Έξοδος: πίνακας ανά dataset — όριο re/in, πλήθος interim ημερών, bulletins.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLI = HERE / ".venv" / "bin" / "copernicusmarine"

# Τα ίδια datasets με το fetch_thermaikos.py + fetch_history.py, ώστε το όριο να ελέγχεται
# για ό,τι πραγματικά χρησιμοποιεί το repo.
DATASETS = [
    "cmems_mod_med_phy-temp_my_4.2km_P1D-m",
    "cmems_mod_med_phy-sal_my_4.2km_P1D-m",
    "cmems_mod_med_phy-wflux_my_4.2km_P1D-m",
    "cmems_mod_med_phy-mld_my_4.2km_P1D-m",
    "cmems_mod_med_bgc-plankton_my_4.2km_P1D-m",
    "cmems_mod_med_bgc-nut_my_4.2km_P1D-m",
    "cmems_mod_med_bgc-bio_my_4.2km_P1D-m",
    "cmems_mod_med_bgc-car_my_4.2km_P1D-m",
]

# 20250801_d-CMCC--TEMP-MFSe3r1i-MED-b20250907_in-sv01.00.nc
NAME = re.compile(r"(\d{8})_d-\S*?-(\S+?)-MED-b(\d{8})_(re|in|dt|nrt)-")


def files_of(ds: str) -> list[tuple[str, str, str, str]]:
    if not CLI.exists():
        sys.exit(f"Λείπει το {CLI} — δες tools/copernicus/README.md §Χρήση.")
    p = subprocess.run(
        [str(CLI), "get", "-i", ds, "--dry-run", "-r", "file_path"],
        capture_output=True, text=True,
    )
    if p.returncode != 0:
        sys.exit(f"{ds}: το copernicusmarine απέτυχε\n{p.stderr[-800:]}")
    out = []
    for f in json.loads(p.stdout).get("files", []):
        m = NAME.match(f["file_path"].split("/")[-1])
        if m:
            out.append(m.groups())
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rows = []
    for ds in DATASETS:
        fs = files_of(ds)
        rea = sorted(d for d, _, _, k in fs if k == "re")
        inte = sorted(d for d, _, _, k in fs if k == "in")
        overlap = sorted(set(rea) & set(inte))
        rows.append({
            "dataset_id": ds,
            "reanalysis_first": rea[0] if rea else None,
            "reanalysis_last": rea[-1] if rea else None,
            "interim_first": inte[0] if inte else None,
            "interim_last": inte[-1] if inte else None,
            "n_interim_days": len(inte),
            "overlap_days": len(overlap),
            "models": sorted({m for _, m, _, _ in fs}),
            "interim_bulletins": sorted({b for _, _, b, k in fs if k == "in"}),
        })
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return 0
    print(f"{'dataset':46s} {'reanalysis':23s} {'interim':23s}  ημ.  overlap")
    for r in rows:
        print(
            f"{r['dataset_id']:46s} "
            f"{str(r['reanalysis_first']):8s}→{str(r['reanalysis_last']):8s}      "
            f"{str(r['interim_first']):8s}→{str(r['interim_last']):8s}      "
            f"{r['n_interim_days']:4d}  {r['overlap_days']}"
        )
    bounds = {(r["reanalysis_last"], r["interim_first"]) for r in rows if r["interim_first"]}
    print()
    if len(bounds) == 1:
        last, first = bounds.pop()
        print(f"ΟΡΙΟ, ίδιο σε όλα: reanalysis έως **{last}** · interim από **{first}**")
    else:
        print(f"ΠΡΟΣΟΧΗ — διαφορετικά όρια ανά dataset: {sorted(bounds)}")
    if any(r["overlap_days"] for r in rows):
        print("ΠΡΟΣΟΧΗ — υπάρχουν ημέρες με ΚΑΙ τα δύο αρχεία· δες ποιο διάβασε το subset.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
