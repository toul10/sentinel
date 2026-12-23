#!/usr/bin/env python3
"""
Συγχωνεύει τις ΔΙΟΙΚΗΤΙΚΕΣ αποφάσεις της Διαύγειας σε ΒΙΟΛΟΓΙΚΑ επεισόδια.

ΤΟ ΠΡΟΒΛΗΜΑ. 279 έγγραφα ΔΕΝ είναι 279 γεγονότα. Παράδειγμα από τα ίδια τα δεδομένα:
2017-10-11 Χαλάστρα · 10-13 Περαία · 10-18 Αγία Τριάδα + Αγγελοχώρι + Επανομή · 10-19 Κύμινα —
**έξι αποφάσεις, έξι ζώνες, οκτώ ημέρες, ίδιο γένος (Dinophysis)**. Είναι μία άνθιση που
μετακινείται στον κόλπο, όχι έξι ανεξάρτητα γεγονότα. Όποιος τις μετρήσει ως έξι, εξαπατά
κάθε cross-validation που θα τρέξει μετά.

Ο ΚΑΝΟΝΑΣ, γραμμένος ώστε να μπορεί να αμφισβητηθεί:
  Δύο αποφάσεις ανήκουν στο ίδιο επεισόδιο αν
    (α) έχουν συμβατό **γένος** (Dinophysis / Alexandrium / Pseudo-nitzschia / Prorocentrum /
        Gonyaulax· το «άγνωστο» είναι συμβατό με όλα ΜΟΝΟ στην επιτρεπτική πολιτική), ΚΑΙ
    (β) απέχουν ≤ `gap` ημέρες από κάποια απόφαση που ήδη ανήκει στο επεισόδιο (single-linkage), ΚΑΙ
    (γ) — στη ΖΩΝΙΚΗ παραλλαγή — αφορούν την ίδια ζώνη.

Δύο χωρικές πολιτικές, επίτηδες:
  • `zone`  — συντηρητική: κάθε ζώνη μετράει χωριστά. Υπερεκτιμά το πλήθος επεισοδίων.
  • `gulf`  — ρεαλιστική: οι ζώνες απέχουν 8–24 km και η άνθιση μεταφέρεται με τα ρεύματα.

Καμία από τις δύο δεν είναι «η σωστή». Δημοσιεύονται **και οι δύο**, με σάρωση του `gap`, ώστε
να φαίνεται πόσο ευαίσθητο είναι το τελικό πλήθος στην επιλογή — που είναι το μόνο τίμιο
πράγμα να κάνει κανείς όταν ο κανόνας είναι κρίση και όχι μέτρηση.

ΔΕΝ ΑΝΑΜΕΙΓΝΥΟΝΤΑΙ τα `toxic_phytoplankton` (κύτταρα στο νερό) με τα `biotoxin_flesh` (τοξίνη
στη σάρκα). Χωρίζονται από την κινητική αποτοξίνωσης — ημέρες έως εβδομάδες. Είναι δύο στόχοι.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "data" / "curated" / "shellfish_closures.csv"

# Ο ΠΙΝΑΚΑΣ ΣΥΜΒΑΤΟΤΗΤΑΣ ΓΕΝΩΝ. Κάθε ετικέτα του `SPECIES` στον importer πρέπει να ταιριάζει
# εδώ — αλλιώς η απόφαση έχει κενό γένος και συγχωνεύεται με ό,τι βρεθεί κοντά (επιτρεπτική
# πολιτική). Φύλακας: `tools/import/import_diavgeia_shellfish_test.py`.
# `Protoceratium` προστέθηκε 2026-09-13 (4 αποφάσεις 2017–2024). Είναι συνώνυμο του *Gonyaulax
# grindleyi*, αλλά μένει ΧΩΡΙΣΤΟ γένος όπως το γράφουν οι αποφάσεις· μετρημένο, η ταύτιση με
# `Gonyaulax` δίνει ίδιο πλήθος επεισοδίων σε κάθε gap. `Lingulodinium`, `Karenia`: υπάρχουν στο
# `SPECIES` χωρίς καμία απόφαση ως σήμερα — εδώ ώστε η πρώτη να μη βγει «άγνωστο γένος».
GENERA = ["Dinophysis", "Alexandrium", "Pseudo-nitzschia", "Prorocentrum", "Gonyaulax",
          "Protoceratium", "Lingulodinium", "Karenia"]


def genera_of(species: str) -> frozenset[str]:
    found = {g for g in GENERA if g.lower() in (species or "").lower()}
    return frozenset(found)


def compatible(a: frozenset, b: frozenset, permissive: bool) -> bool:
    if not a or not b:                    # τουλάχιστον ένα άγνωστο
        return permissive
    return bool(a & b)


def load(reason: str) -> list[dict]:
    rows = []
    for x in csv.DictReader(SRC.open(encoding="utf-8")):
        if x["act_type"] != "λήψη" or x["reason_class"] != reason:
            continue
        rows.append(dict(
            ada=x["ada"], date=dt.date.fromisoformat(x["issue_date"]), zone=x["zone"],
            species=x["species"], genera=genera_of(x["species"]),
            cells=x["cells_per_l"], stations=x["station_codes"],
        ))
    rows.sort(key=lambda r: (r["date"], r["zone"]))
    return rows


def cluster(rows: list[dict], gap: int, spatial: str, permissive: bool) -> list[list[dict]]:
    """Single-linkage πάνω στον χρόνο, με φίλτρο γένους και (προαιρετικά) ζώνης."""
    eps: list[list[dict]] = []
    for r in rows:
        target = None
        for ep in eps:
            if spatial == "zone" and ep[0]["zone"] != r["zone"]:
                continue
            if (r["date"] - max(e["date"] for e in ep)).days > gap:
                continue
            gen = frozenset().union(*(e["genera"] for e in ep)) if ep else frozenset()
            if not compatible(gen, r["genera"], permissive):
                continue
            target = ep
            break
        (target if target is not None else eps.append([]) or eps[-1]).append(r)
    return eps


def max_cells(ep: list[dict]) -> int | None:
    vals = []
    for e in ep:
        for tok in re.findall(r"(\d+)", (e["cells"] or "").replace(".", "")):
            if len(tok) >= 3:
                vals.append(int(tok))
    return max(vals) if vals else None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reason", default="toxic_phytoplankton")
    ap.add_argument("--sweep", action="store_true", help="σάρωση gap × πολιτική")
    ap.add_argument("--gap", type=int, default=14)
    ap.add_argument("--spatial", choices=["zone", "gulf"], default="gulf")
    ap.add_argument("--permissive", action="store_true", default=True)
    a = ap.parse_args()

    rows = load(a.reason)
    print(f"αποφάσεις «{a.reason}» (act_type=λήψη): {len(rows)}")
    print(f"χρονικό εύρος: {rows[0]['date']} → {rows[-1]['date']}\n")

    if a.sweep:
        print(f"{'gap':>5} {'ΖΩΝΙΚΑ':>8} {'ΚΟΛΠΟΣ':>8}   επεισόδια μετά τη συγχώνευση")
        for gap in (3, 7, 10, 14, 21, 30):
            z = len(cluster(rows, gap, "zone", True))
            g = len(cluster(rows, gap, "gulf", True))
            print(f"{gap:5d} {z:8d} {g:8d}")
        print("\nΤο πλήθος ΔΕΝ είναι σταθερό — γι' αυτό δημοσιεύεται η σάρωση, όχι ένας αριθμός.")
        return 0

    eps = cluster(rows, a.gap, a.spatial, a.permissive)
    print(f"κανόνας: gap={a.gap} ημέρες · χωρικά={a.spatial} · άγνωστο γένος συμβατό={a.permissive}")
    print(f"ΕΠΕΙΣΟΔΙΑ: {len(eps)}  (από {len(rows)} αποφάσεις)\n")
    for i, ep in enumerate(sorted(eps, key=lambda e: e[0]["date"]), 1):
        d0, d1 = min(e["date"] for e in ep), max(e["date"] for e in ep)
        gen = sorted(frozenset().union(*(e["genera"] for e in ep)) or {"άγνωστο"})
        zones = sorted({e["zone"] for e in ep})
        mc = max_cells(ep)
        print(f"  E{i:02d}  {d0} → {d1}  ({(d1-d0).days+1:3d} ημ., {len(ep)} αποφ.)  "
              f"{'/'.join(gen):26s} {len(zones)} ζώνες  max={mc or '—'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
