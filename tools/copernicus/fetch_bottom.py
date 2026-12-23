#!/usr/bin/env python3
"""
E-10 — το οξυγόνο του ΠΥΘΜΕΝΑ. Το φαινόμενο που ρωτά πρώτο ένας ειδικός για τον Θερμαϊκό.

ΓΙΑΤΙ ΥΠΑΡΧΕΙ (2026-09-09). Όλα τα Copernicus δεδομένα του repo κατέβηκαν **μόνο** στο επίπεδο
**1,018 m** (`fetch_thermaikos.py`: «κρατάμε ΜΟΝΟ αυτό»), γιατί εκεί κάθεται ο αισθητήρας του
node. Σωστό για τη σύγκριση με το node — αλλά αφήνει το `docs/24` §8 **E-10** ανοιχτό: η
**υποξία πυθμένα** δεν καλύπτεται καθόλου, και το `FINDINGS_a3` §7 μπορούσε να πει μόνο ότι το
μοντέλο δίνει ≥6,5 mg/L **στο 1 m** — που δεν λέει τίποτα για τον πυθμένα.

ΤΙ ΞΕΡΟΥΜΕ ΓΙΑ ΤΟ ΠΛΕΓΜΑ (μετρημένο 2026-09-09, δοκιμαστικό subset 2 ημερών):
  17 επίπεδα στα 0–60 m: 1,018 · 3,166 · 5,465 · 7,920 · 10,537 · 13,318 · 16,271 · 19,398 ·
  22,706 · 26,200 · 29,886 · 33,768 · 37,852 · 42,145 · 46,652 · 51,380 · 56,334
  Η βαθυμετρία κόβει: από τα 37 υγρά κελιά της επιφάνειας, στα 22,7 m μένουν 27, στα 33,8 m 16,
  στα 46,7 m **2**, στα 51,4 m **1**, στα 56,3 m **κανένα**. Ο κόλπος είναι ρηχός — γι' αυτό ο
  «πυθμένας» ορίζεται **ανά κελί** ως το βαθύτερο επίπεδο με τιμή, όχι ως σταθερό βάθος.

ΠΡΟΣΟΧΗ ΣΤΗ ΣΗΜΑΝΣΗ (`80` A2): παραμένει **ΜΟΝΤΕΛΟ**. Ένα reanalysis 4,2 km με 141 επίπεδα δεν
«μετράει» υποξία· δίνει την υπόθεση. Και ο μυχός είναι mask στεριάς — ό,τι λέγεται εδώ αφορά τα
υγρά κελιά του κόλπου, στα ≥19,5 km.

ΧΡΗΣΗ:
  tools/copernicus/.venv/bin/python tools/copernicus/fetch_bottom.py [--dry-run] [--var o2|thetao|so]

Έξοδος: data/external/copernicus/bottom-<var>/<var>_profile.csv (ΕΚΤΟΣ git, `80` §2)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import copernicusmarine as cm

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_thermaikos import BBOX, END, START, have_credentials  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "data" / "external" / "copernicus"

# Ως τα 60 m: κάτω από αυτό δεν υπάρχει υγρό κελί στο bbox μας.
MAX_DEPTH = 60.0

JOBS = {
    "o2": ("cmems_mod_med_bgc-bio_my_4.2km_P1D-m", "o2"),
    "thetao": ("cmems_mod_med_phy-temp_my_4.2km_P1D-m", "thetao"),
    "so": ("cmems_mod_med_phy-sal_my_4.2km_P1D-m", "so"),
}


def run(var: str, dry: bool) -> bool:
    ds, v = JOBS[var]
    folder = OUT / f"bottom-{var}"
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{var}_profile.csv"
    print(f"→ {ds}  v={v}  z=0–{MAX_DEPTH} m  {START}…{END}")
    try:
        cm.subset(
            dataset_id=ds,
            variables=[v],
            **BBOX,
            minimum_depth=0.0,
            maximum_depth=MAX_DEPTH,
            start_datetime=START,
            end_datetime=END,
            output_directory=str(folder),
            output_filename=name,
            file_format="csv",
            overwrite=True,
            dry_run=dry,
        )
    except Exception as e:  # noqa: BLE001 — θέλουμε το μήνυμα, όχι stack
        print(f"  ΑΠΕΤΥΧΕ: {e}", file=sys.stderr)
        return False
    if not dry:
        p = folder / name
        print(f"  ✓ {p} ({p.stat().st_size / 1e6:.0f} MB)")
    return True


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--var", choices=sorted(JOBS), default="o2")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if not have_credentials():
        sys.exit("Λείπουν credentials Copernicus — δες tools/copernicus/README.md.")
    sys.exit(0 if run(a.var, a.dry_run) else 1)
