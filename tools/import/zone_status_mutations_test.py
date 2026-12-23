#!/usr/bin/env python3
"""
ΜΕΤΑΛΛΑΞΕΙΣ ΤΟΥ ΚΑΘΕΣΤΩΤΟΣ ΖΩΝΩΝ — πέντε τρόποι να πει η σελίδα λάθος πράγμα.

ΓΙΑΤΙ ΤΩΡΑ. Με την προσθήκη της όγδοης ζώνης (`24` §2.91) το καθεστώς ξαναχτίστηκε από την πηγή.
Ένας έλεγχος που απλώς επιβεβαιώνει «τρέχει» δεν λέει τίποτα: το ερώτημα είναι **αν σπάει όταν
πρέπει**. Κάθε μετάλλαξη εδώ είναι ένα ρεαλιστικό λάθος — λάθος ζώνη, αντεστραμμένη πράξη,
διπλή εγγραφή, χαμένη τελευταία απόφαση, ζώνη που λείπει από την οθόνη.

Ο ΚΑΝΟΝΑΣ ΠΟΥ ΦΥΛΑΣΣΕΤΑΙ: **η τελευταία έγκυρη πράξη ορίζει το τρέχον καθεστώς** — και το
λεξιλόγιο είναι κλειστό: `RESTRICTED` · `NO_MEASURE` · `UNKNOWN`. **Ποτέ «ανοιχτή», ποτέ «ασφαλής».**

Τρέξιμο:  tools/copernicus/.venv/bin/python3 tools/import/zone_status_mutations_test.py
"""
from __future__ import annotations

import csv
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "data" / "curated" / "shellfish_closures.csv"
STATUSES = {"RESTRICTED", "NO_MEASURE", "UNKNOWN"}

fails: list[str] = []
n = 0


def ok(cond: bool, msg: str) -> None:
    global n
    n += 1
    if not cond:
        fails.append(msg)


def build(rows: list[dict]) -> dict:
    """Τρέχει τον ΠΡΑΓΜΑΤΙΚΟ builder πάνω σε δοσμένες γραμμές, σε προσωρινό χώρο."""
    spec = importlib.util.spec_from_file_location("bzs", ROOT / "tools/import/build_zone_status.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules["bzs"] = m
    spec.loader.exec_module(m)
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        src = t / "in.csv"
        with src.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        m.SRC, m.OUT_CSV, m.OUT_JSON = src, t / "iv.csv", t / "st.json"
        # Ο builder τυπώνει `relative_to(ROOT)`· με προσωρινό φάκελο αυτό σκάει. Το ROOT του
        # ΑΝΤΙΓΡΑΦΟΥ δείχνει στον προσωρινό χώρο — το πραγματικό repo δεν αγγίζεται ποτέ.
        m.ROOT = t
        m.main()
        return json.loads((t / "st.json").read_text(encoding="utf-8"))["zones"]


def main() -> int:
    rows = list(csv.DictReader(SRC.open(encoding="utf-8")))
    base = build(rows)

    ok(set(base), "ο builder δεν παρήγαγε καμία ζώνη")
    ok(all(v["status"] in STATUSES for v in base.values()),
       f"καθεστώς εκτός κλειστού λεξιλογίου: {[v['status'] for v in base.values()]}")
    ok("Παλιομάνα" in base, "η όγδοη ζώνη λείπει από το καθεστώς")
    ok(len(base) == 8, f"{len(base)} ζώνες αντί για 8")

    # ── Μ1: ΛΑΘΟΣ ΑΝΑΘΕΣΗ ΖΩΝΗΣ ────────────────────────────────────────────────────
    m1 = [dict(r) for r in rows]
    moved = 0
    for r in m1:
        if r["zone"] == "Παλιομάνα":
            r["zone"] = "Περαία"
            moved += 1
    ok(moved > 0, "Μ1: δεν βρέθηκε καμία γραμμή Παλιομάνας να μετακινηθεί")
    s1 = build(m1)
    ok("Παλιομάνα" not in s1 and len(s1) == 7,
       "Μ1 ΛΑΘΟΣ ΖΩΝΗ: οι αποφάσεις μετακινήθηκαν αλλού και το καθεστώς ΔΕΝ το έδειξε")

    # ── Μ2: ΑΝΤΙΣΤΡΟΦΗ ΠΕΡΙΟΡΙΣΜΟΥ/ΑΡΣΗΣ ──────────────────────────────────────────
    m2 = [dict(r) for r in rows]
    flip = {"λήψη": "άρση", "άρση": "λήψη"}
    for r in m2:
        r["act_type"] = flip.get(r["act_type"], r["act_type"])
    s2 = build(m2)
    diff = [z for z in base if z in s2 and base[z]["status"] != s2[z]["status"]]
    ok(bool(diff), "Μ2 ΑΝΤΙΣΤΡΟΦΗ: αντιστράφηκαν ΟΛΕΣ οι πράξεις και καμία ζώνη δεν άλλαξε "
                   "καθεστώς — ο κανόνας «η τελευταία πράξη ορίζει» δεν εφαρμόζεται")

    # ── Μ3: ΔΙΠΛΗ ΕΓΓΡΑΦΗ ──────────────────────────────────────────────────────────
    m3 = [dict(r) for r in rows] + [dict(r) for r in rows if r["zone"] == "Παλιομάνα"]
    s3 = build(m3)
    ok(s3["Παλιομάνα"]["n_decisions"] != base["Παλιομάνα"]["n_decisions"],
       "Μ3 ΔΙΠΛΗ ΕΓΓΡΑΦΗ: το πλήθος αποφάσεων δεν άλλαξε — οι διπλές περνούν αόρατα")

    # ── Μ4: ΧΑΜΕΝΗ ΤΕΛΕΥΤΑΙΑ ΑΠΟΦΑΣΗ ──────────────────────────────────────────────
    zp = [r for r in rows if r["zone"] == "Παλιομάνα"]
    last = max(zp, key=lambda r: r["issue_date"])
    m4 = [r for r in rows if not (r["zone"] == "Παλιομάνα" and r["ada"] == last["ada"])]
    s4 = build(m4)
    changed = (s4["Παλιομάνα"]["latest_decision_date"] != base["Παλιομάνα"]["latest_decision_date"])
    ok(changed, "Μ4 ΧΑΜΕΝΗ ΤΕΛΕΥΤΑΙΑ: αφαιρέθηκε η πιο πρόσφατη απόφαση και το "
                "`latest_decision_date` έμεινε ίδιο — το καθεστώς δεν παρακολουθεί την πηγή")

    # ── Μ5: Η ΖΩΝΗ ΠΡΕΠΕΙ ΝΑ ΦΤΑΝΕΙ ΣΤΗΝ ΟΘΟΝΗ ────────────────────────────────────
    dist = ROOT / "app" / "dist" / "thermaikos"
    # Χωρίς build ο έλεγχος δεν έχει αντικείμενο· με build, σελίδα που λείπει είναι αποτυχία — όχι σιωπή.
    pages = [dist / "index.html", dist / "map" / "index.html"] if dist.parent.exists() else []
    for p in pages:
        ok(p.exists(), f"Μ5 ΟΘΟΝΗ: λείπει το {p.relative_to(ROOT)} — άλλαξε διεύθυνση η σελίδα;")
        html = p.read_text(encoding="utf-8") if p.exists() else ""
        for zone in base:
            ok(zone in html, f"Μ5 ΟΘΟΝΗ: η ζώνη «{zone}» δεν εμφανίζεται στο {p.relative_to(dist)}")

    # Και το λεξιλόγιο δεν γίνεται ποτέ «ανοιχτή/ασφαλής»
    for p in pages:
        if p.exists():
            t = p.read_text(encoding="utf-8")
            for w in ("ανοιχτή ζώνη", "ασφαλής ζώνη", "ζώνη ασφαλής"):
                ok(w not in t, f"Μ5 ΛΕΞΙΛΟΓΙΟ: «{w}» στο {p.name} — καμία αρχή δεν το λέει")

    print(f"  {len(base)} ζώνες · καθεστώτα: "
          + " · ".join(f"{z} {v['status']}" for z, v in sorted(base.items())))
    if fails:
        print(f"\n✖ {len(fails)} από {n} έλεγχοι απέτυχαν:")
        for f in fails:
            print("  • " + f)
        return 1
    print(f"✓ καθεστώς ζωνών: {n} έλεγχοι, 5 μεταλλάξεις, όλοι πέρασαν")
    return 0


if __name__ == "__main__":
    sys.exit(main())
