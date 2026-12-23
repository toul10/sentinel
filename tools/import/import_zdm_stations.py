#!/usr/bin/env python3
"""
Τα 18 σταθερά σημεία δειγματοληψίας ΖΔΜ του Θερμαϊκού — με συντεταγμένες.

ΓΙΑΤΙ ΕΧΕΙ ΣΗΜΑΣΙΑ. Το `shellfish_closures.csv` (`70` §13) είναι η μόνη ποσοτική σειρά τοξικού
φυτοπλαγκτού του κόλπου — 279 αποφάσεις, 57 με αριθμό κυττάρων. Αλλά ως τώρα κάθε γραμμή έλεγε
μόνο **όνομα ζώνης** («Χαλάστρα», «Κύμινα»). Χωρίς συντεταγμένες δεν μπορεί να απαντηθεί το
μόνο ερώτημα που μας αφορά: **πόσο μακριά από το σημείο μας συνέβη;**

Η απόφαση `Β41Γ7ΛΛ-ΜΓΦ` (06-07-2012, Αντιπεριφερειάρχης Μ.Ε. Θεσσαλονίκης) — «Τροποποίηση –
Επικαιροποίηση της Απόφασης 13/5480/8-9-1995 για τον **καθορισμό σταθερών σημείων
δειγματοληψίας** των ζωνών παραγωγής και συλλογής ζώντων δίθυρων μαλακίων» — τα δίνει και τα 18,
σε μοίρες και **δεκαδικά πρωτόλεπτα**.

ΤΡΕΙΣ ΠΑΓΙΔΕΣ ΤΟΥ ΚΕΙΜΕΝΟΥ, ΚΩΔΙΚΟΠΟΙΗΜΕΝΕΣ:
  1. **Το σύμβολο των μοιρών δεν είναι σύμβολο.** Άλλοτε είναι `°` και άλλοτε το **ελληνικό
     πεζό όμικρον `ο`** («40ο 30,980΄Β»). Ένα regex με `°` πιάνει τα μισά σημεία.
  2. **Το σύμβολο των πρωτολέπτων έχει τρεις μορφές**: `΄` (ελληνικός τόνος), `'` (apostrophe)
     και **`Ά`** — κεφαλαίο άλφα με τόνο, όπου το `Α` του «Ανατολικό» έχει κολλήσει στον τόνο.
  3. **Δεκαδικό κόμμα, όχι τελεία.** «30,980» = 30,980 πρωτόλεπτα.

ΤΙ ΔΕΝ ΚΑΝΕΙ: δεν αποδίδει σημεία σε ζώνες αυτόματα. Η αντιστοίχιση ονόματος ζώνης → σημείο
γίνεται από το **τοπωνύμιο** που γράφει η ίδια η απόφαση, και όπου μια ζώνη έχει **δύο** σημεία
(π.χ. Χαλάστρα: Θ13, Θ14, Θ16) κρατιούνται **όλα** — η απόφαση απαγόρευσης δεν λέει ποιο
δειγματολήφθηκε.

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/import/import_zdm_stations.py
Έξοδος: data/curated/zdm_stations.csv
Πηγή:   data/raw/diavgeia_zones/Β41Γ7ΛΛ-ΜΓΦ.pdf · https://diavgeia.gov.gr/doc/Β41Γ7ΛΛ-ΜΓΦ
"""
from __future__ import annotations

import csv
import math
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "data" / "raw" / "diavgeia_zones" / "Β41Γ7ΛΛ-ΜΓΦ.pdf"
OUT = ROOT / "data" / "curated" / "zdm_stations.csv"
OUT_ZONES = ROOT / "data" / "curated" / "zdm_zone_distance.csv"
CLOSURES = ROOT / "data" / "curated" / "shellfish_closures.csv"

# ΖΩΝΗ ΑΠΟΦΑΣΗΣ → ΣΗΜΕΙΑ ΔΕΙΓΜΑΤΟΛΗΨΙΑΣ. Η αντιστοίχιση γίνεται από το **τοπωνύμιο** που γράφει
# η ίδια η απόφαση καθορισμού, όχι από εικασία. Μια ζώνη μπορεί να έχει έως **τέσσερα** σημεία,
# και η απόφαση απαγόρευσης **δεν λέει ποιο** δειγματολήφθηκε — γι' αυτό κρατιούνται όλα και
# αναφέρεται εύρος, όχι μία απόσταση.
ZONE_PLACES = {
    "Χαλάστρα": ["ΝΑΖΙΚΙ - ΧΑΛΑΣΤΡΑΣ", "ΛΕΥΚΟΥΔΙ - ΧΑΛΑΣΤΡΑΣ", "ΚΑΒΟΥΡΑ - ΧΑΛΑΣΤΡΑΣ",
                 "ΛΕΥΚΟΥΔΙ (ΠΑΣΣΑΛΩΤΑ)"],
    "Κύμινα": ["ΚΥΜΙΝΑ", "ΚΥΜΙΝΑ (ΠΑΣΣΑΛΩΤΑ)"],
    "Περαία": ["ΠΕΡΑΙΑ", "ΠΕΡΑΙΑ (ΙΚΕΑ)"],
    "Αγγελοχώρι": ["ΑΓΓΕΛΟΧΩΡΙ (ΤΟΥΖΛΑ)", "ΑΓΓΕΛΟΧΩΡΙ (ΑΛΥΚΗ)"],
    "Επανομή": ["ΕΠΑΝΩΜΗ", "ΕΠΑΝΩΜΗ (ΜΠΑΡΑ)"],
    "Αγία Τριάδα": ["ΑΓΙΑ ΤΡΙΑΔΑ", "ΑΓΙΑ ΤΡΙΑΔΑ (ΣΚΑΛΑ)"],
    # ΠΡΟΣΤΕΘΗΚΕ 2026-09-12 μαζί με τη ζώνη (`24` §2.91). Δύο σταθμοί: Θ11 ΠΑΛΙΟΜΑΝΑ (6,344 km —
    # **η κοντινότερη ζώνη με αποφάσεις**) και Θ12 ΠΑΛΙΟΜΑΝΑ (ΝΑΖΙΚΙ). Χωρίς αυτή τη γραμμή η
    # ζώνη έμπαινε στο CSV με **κενή απόσταση** και το `build_closure_events` έγραφε «άγνωστη
    # απόσταση (ζώνη εκτός μητρώου)» για 21 γεγονότα.
    "Παλιομάνα": ["ΠΑΛΙΟΜΑΝΑ", "ΠΑΛΙΟΜΑΝΑ (ΝΑΖΙΚΙ)"],
    # «Κλειδί Ημαθίας» ΔΕΝ υπάρχει: η απόφαση καλύπτει την Π.Ε. Θεσσαλονίκης, το Κλειδί είναι
    # Π.Ε. Ημαθίας. Γράφεται κενό — ΟΧΙ εικασία από τον χάρτη.
}
ADA = "Β41Γ7ΛΛ-ΜΓΦ"
SITE_LAT, SITE_LON = 40.616, 22.936      # Νέα Παραλία — το σημείο του σταθμού

# Μοίρες: `°` Ή ελληνικό πεζό όμικρον. Πρωτόλεπτα: `΄` Ή `'` Ή `Ά`. Δεκαδικό κόμμα.
DEG = r"[°ο]"
MIN = r"[΄'’Ά]"
ROW = re.compile(
    rf"Θ\s*(\d{{1,2}})\s+(\d{{2}})\s*{DEG}\s*(\d{{1,2}},\d+)\s*{MIN}?\s*Β\s+"
    rf"(\d{{2}})\s*{DEG}\s*(\d{{1,2}},\d+)\s*{MIN}?\s*(?:Α|Ά)\s+(.+?)\s*$")


def dm(deg: str, minutes: str) -> float:
    """Μοίρες + δεκαδικά πρωτόλεπτα → δεκαδικές μοίρες. Το κόμμα είναι δεκαδικό."""
    return round(int(deg) + float(minutes.replace(",", ".")) / 60.0, 6)


def km(lat1, lon1, lat2, lon2) -> float:
    p = math.pi / 180
    a = (math.sin((lat2 - lat1) * p / 2) ** 2
         + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2)
    return round(2 * 6371 * math.asin(math.sqrt(a)), 3)


def main() -> int:
    if not SRC.exists():
        sys.exit(f"Λείπει {SRC} — κατέβασέ το από https://diavgeia.gov.gr/doc/{ADA}")
    text = subprocess.run(["pdftotext", "-q", "-layout", str(SRC), "-"],
                          capture_output=True, text=True, timeout=60).stdout
    # Η ζώνη Α΄ και η ζώνη Β΄ είναι δύο ξεχωριστές λίστες μέσα στην ίδια απόφαση.
    zone_class, rows = "", []
    for line in text.splitlines():
        st = line.strip()
        if re.match(r"^A\.\s*Θ", st) or re.fullmatch(r"A\.?", st):
            zone_class = "Α"
        elif re.match(r"^B\.\s*Θ", st) or re.fullmatch(r"B\.?", st):
            zone_class = "Β"
        m = ROW.search(st)
        if not m:
            continue
        code, dla, mla, dlo, mlo, name = m.groups()
        lat, lon = dm(dla, mla), dm(dlo, mlo)
        rows.append(dict(station=f"Θ{int(code)}", zone_class=zone_class,
                         place=re.sub(r"\s+", " ", name).strip(),
                         lat=lat, lon=lon,
                         km_from_site=km(lat, lon, SITE_LAT, SITE_LON),
                         ada=ADA, url=f"https://diavgeia.gov.gr/doc/{ADA}"))
    if len(rows) < 18:
        sys.exit(f"Βρέθηκαν μόνο {len(rows)}/18 σημεία — άλλαξε η μορφή του PDF, δες docstring")
    rows.sort(key=lambda r: r["km_from_site"])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    print(f"{len(rows)} σημεία δειγματοληψίας ΖΔΜ, ταξινομημένα κατά απόσταση από τη Νέα Παραλία:")
    for r in rows:
        print(f"  {r['station']:4s} ζώνη {r['zone_class']}  {r['lat']:.5f}/{r['lon']:.5f}  "
              f"{r['km_from_site']:6.2f} km  {r['place']}")
    near = [r for r in rows if r["km_from_site"] <= 10]
    print(f"\nεντός 10 km από το σημείο μας: {len(near)}/{len(rows)}")
    print(f"→ {OUT}")

    # ── ΓΕΩΑΝΑΦΟΡΑ ΤΗΣ ΣΕΙΡΑΣ ΑΠΑΓΟΡΕΥΣΕΩΝ ──────────────────────────────────────────
    if not CLOSURES.exists():
        print(f"(παραλείπεται η γεωαναφορά: λείπει {CLOSURES})")
        return 0
    by_place = {r["place"]: r for r in rows}
    counts: dict[str, dict[str, int]] = {}
    with CLOSURES.open() as fh:
        for rec in csv.DictReader(fh):
            z = rec["zone"]
            c = counts.setdefault(z, {"n": 0, "toxic": 0})
            c["n"] += 1
            c["toxic"] += rec["reason_class"] == "toxic_phytoplankton"
    zrows = []
    for z, c in sorted(counts.items()):
        places = [by_place[p] for p in ZONE_PLACES.get(z, []) if p in by_place]
        d = sorted(p["km_from_site"] for p in places)
        zrows.append(dict(zone=z, n_decisions=c["n"], n_toxic=c["toxic"],
                          n_stations=len(places),
                          km_min=d[0] if d else "", km_max=d[-1] if d else "",
                          stations=" ".join(p["station"] for p in places),
                          note="" if d else "εκτός Π.Ε. Θεσσαλονίκης — δεν υπάρχει στο μητρώο"))
    with OUT_ZONES.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(zrows[0]))
        w.writeheader()
        w.writerows(sorted(zrows, key=lambda r: (r["km_min"] == "", r["km_min"])))

    print("\nΓΕΩΑΝΑΦΟΡΑ ΤΗΣ ΣΕΙΡΑΣ ΑΠΑΓΟΡΕΥΣΕΩΝ — πόσο μακριά συνέβη το καθένα:")
    known = [r for r in zrows if r["km_min"] != ""]
    for r in sorted(known, key=lambda x: x["km_min"]):
        print(f"  {r['zone']:14s} {r['n_decisions']:3} αποφ. ({r['n_toxic']:2} τοξικές)  "
              f"{r['km_min']:5.1f}–{r['km_max']:5.1f} km  [{r['stations']}]")
    for r in zrows:
        if r["km_min"] == "":
            print(f"  {r['zone']:14s} {r['n_decisions']:3} αποφ. ({r['n_toxic']:2} τοξικές)  "
                  f"— {r['note']}")
    print(f"\n  ΤΟ ΝΟΥΜΕΡΟ ΠΟΥ ΜΕΤΡΑΕΙ: καμία ζώνη δεν έχει σημείο κοντύτερα από "
          f"**{min(r['km_min'] for r in known):.1f} km** από τη Νέα Παραλία.")
    print("  Η σειρά είναι ΠΕΡΙΦΕΡΕΙΑΚΟ ground truth, όχι σημειακό.")
    print(f"→ {OUT_ZONES}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
