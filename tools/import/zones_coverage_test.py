#!/usr/bin/env python3
"""
ΦΥΛΑΚΑΣ ΚΑΛΥΨΗΣ ΖΩΝΩΝ ΖΔΜ — ώστε να μην ξαναλείψει ζώνη επί δεκαετία.

ΤΟ ΣΦΑΛΜΑ ΠΟΥ ΤΟΝ ΓΕΝΝΗΣΕ (`24` §2.91). Το `ZONES` του `import_diavgeia_shellfish.py` είχε
**επτά** κλειδιά. Το `data/curated/zdm_stations.csv` — που το ίδιο το έργο έχει ήδη εισαγάγει —
απαριθμεί σταθμούς σε ζώνες που **δεν υπήρχαν στο dict**, και ανάμεσά τους η **ΠΑΛΙΟΜΑΝΑ, στα
6,344 km από το σημείο του σταθμού**, με **67 αποφάσεις** στη Διαύγεια. Καμία τους δεν έφτασε
ποτέ στο `shellfish_closures.csv`. Δεν ήταν σφάλμα parser ούτε δικτύου: **η ζώνη δεν ζητήθηκε ποτέ.**

ΤΙ ΕΛΕΓΧΕΙ. Κάθε τόπος του μητρώου σταθμών ΖΔΜ πρέπει να αντιστοιχεί σε **γνωστή** ζώνη — είτε
στο `ZONES` (ζητείται από τη Διαύγεια) είτε στο `ZONES_NO_DECISIONS` (ελέγχθηκε, δεν έχει
αποφάσεις, και ο λόγος είναι γραμμένος). Ένας τόπος που δεν ανήκει σε καμία από τις δύο λίστες
είναι **σιωπηλή απώλεια ground truth** και σπάει το test.

Η αντιστοίχιση γίνεται με **ρητό πίνακα**, όχι με εξυπνάδα: τα ονόματα του μητρώου είναι
ονομαστικές («ΠΑΛΙΟΜΑΝΑ», «ΕΠΑΝΩΜΗ») και τα κλειδιά της Διαύγειας γενικές («ΠΑΛΙΟΜΑΝΑΣ»,
«ΕΠΑΝΟΜΗΣ» — με διαφορετική ορθογραφία, ω/ο). Κάθε νέα γραμμή στο μητρώο χρειάζεται μία
γραμμή εδώ, και αυτό είναι το ζητούμενο: **η προσθήκη πρέπει να είναι συνειδητή.**

Τρέξιμο:  tools/copernicus/.venv/bin/python3 tools/import/zones_coverage_test.py
"""
from __future__ import annotations

import csv
import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

spec = importlib.util.spec_from_file_location("imp", ROOT / "tools/import/import_diavgeia_shellfish.py")
imp = importlib.util.module_from_spec(spec)
sys.modules['imp'] = imp
spec.loader.exec_module(imp)

# τόπος μητρώου ΖΔΜ  →  κλειδί αναζήτησης Διαύγειας
PLACE_TO_ZONE = {
    "ΚΑΡΑΜΠΟΥΡΝΑΚΙ": "ΚΑΡΑΜΠΟΥΡΝΑΚΙ",
    "ΧΗΝΑΡΟΥ": "ΧΗΝΑΡΟΥ",
    "ΠΑΛΙΟΜΑΝΑ": "ΠΑΛΙΟΜΑΝΑΣ",
    "ΠΕΡΑΙΑ": "ΠΕΡΑΙΑΣ",
    "ΑΓΙΑ ΤΡΙΑΔΑ": "ΑΓΙΑΣ ΤΡΙΑΔΑΣ",
    "ΝΑΖΙΚΙ - ΧΑΛΑΣΤΡΑΣ": "ΧΑΛΑΣΤΡΑΣ",
    "ΛΕΥΚΟΥΔΙ - ΧΑΛΑΣΤΡΑΣ": "ΧΑΛΑΣΤΡΑΣ",
    "ΛΕΥΚΟΥΔΙ": "ΧΑΛΑΣΤΡΑΣ",
    "ΚΑΒΟΥΡΑ - ΧΑΛΑΣΤΡΑΣ": "ΧΑΛΑΣΤΡΑΣ",
    "ΑΓΓΕΛΟΧΩΡΙ": "ΑΓΓΕΛΟΧΩΡΙΟΥ",
    "ΕΠΑΝΩΜΗ": "ΕΠΑΝΟΜΗΣ",
    "ΚΥΜΙΝΑ": "ΚΥΜΙΝΩΝ",
}

fails: list[str] = []


def base(place: str) -> str:
    """«ΠΕΡΑΙΑ (ΙΚΕΑ)» → «ΠΕΡΑΙΑ». Η παρένθεση είναι υπο-θέση, όχι ζώνη."""
    return re.sub(r"\s*\([^)]*\)", "", place).strip()


def main() -> int:
    known = set(imp.ZONES) | set(imp.ZONES_NO_DECISIONS)

    rows = list(csv.DictReader((ROOT / "data/curated/zdm_stations.csv").open(encoding="utf-8")))
    assert rows, "κενό μητρώο σταθμών ΖΔΜ"

    places = sorted({base(r["place"]) for r in rows})
    for place in places:
        zone = PLACE_TO_ZONE.get(place)
        if zone is None:
            fails.append(f"σταθμός ΖΔΜ «{place}» δεν αντιστοιχεί σε καμία ζώνη — "
                         "πρόσθεσε γραμμή στο PLACE_TO_ZONE ΚΑΙ στο ZONES/ZONES_NO_DECISIONS")
        elif zone not in known:
            fails.append(f"«{place}» δείχνει στη ζώνη «{zone}», που ΔΕΝ υπάρχει ούτε στο ZONES "
                         "ούτε στο ZONES_NO_DECISIONS — σιωπηλή απώλεια ground truth")

    # Το αντίστροφο: κάθε ζώνη χωρίς αποφάσεις πρέπει να έχει ΓΡΑΜΜΕΝΟ λόγο, όχι κενό string.
    for key, why in imp.ZONES_NO_DECISIONS.items():
        if len(str(why).strip()) < 20:
            fails.append(f"ZONES_NO_DECISIONS[{key}] χωρίς λόγο — «μηδέν αποφάσεις» χωρίς "
                         "εξήγηση διαβάζεται ως «καθαρό νερό», που είναι λάθος")

    # Και ο φύλακας δεν επιτρέπεται να τυφλωθεί αν αδειάσει το μητρώο.
    if len(places) < 10:
        fails.append(f"μόνο {len(places)} τόποι στο μητρώο — ο έλεγχος τυφλώνεται")
    if len(imp.ZONES) < 8:
        fails.append(f"μόνο {len(imp.ZONES)} ζώνες στο ZONES — περίμενα ≥8 μετά τη διόρθωση της §2.91")

    print(f"  {len(places)} τόποι ΖΔΜ · {len(imp.ZONES)} ζώνες με αποφάσεις · "
          f"{len(imp.ZONES_NO_DECISIONS)} χωρίς, με γραμμένο λόγο")
    if fails:
        print(f"\n✖ {len(fails)} ΑΠΟΤΥΧΙΕΣ:")
        for f in fails:
            print("  • " + f)
        return 1
    print("✓ κάλυψη ζωνών ΖΔΜ: κάθε τόπος του μητρώου αντιστοιχεί σε γνωστή ζώνη")
    return 0


if __name__ == "__main__":
    sys.exit(main())
