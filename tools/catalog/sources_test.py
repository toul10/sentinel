#!/usr/bin/env python3
"""
ΦΥΛΑΚΑΣ ΤΟΥ ΜΗΤΡΩΟΥ ΠΗΓΩΝ (`data/catalog/sources.json`).

ΤΙ ΦΥΛΑΕΙ, ΚΑΙ ΓΙΑΤΙ ΚΑΘΕ ΚΑΝΟΝΑΣ ΕΧΕΙ ΛΟΓΟ:

 1. ΚΛΕΙΣΤΑ ΛΕΞΙΛΟΓΙΑ (`status`, `origin_type`, `geometry_type`). Η οθόνη επιβάλλει ήδη chip
    προέλευσης σε κάθε σειρά· το μητρώο είναι η ίδια αρχή μια στάθμη πιο κάτω. Μια νέα τιμή
    «measured» ή «datasheet» δεν μπαίνει σιωπηλά.
 2. ΤΟ ΟΡΓΑΝΟ ΔΕΝ ΠΑΙΡΝΕΙ ΚΑΤΑΣΚΕΥΑΣΜΕΝΗ ΑΝΑΛΥΣΗ. Κανόνας από 2026-09-12: μια
    δειγματοληψία **δεν έχει ανάλυση, έχει σημείο**. Άρα `geometry_type in (POINT, PROFILE)`
    ⇒ το `spatial_support` ΠΡΕΠΕΙ να αρχίζει με «POINT», και ΑΠΑΓΟΡΕΥΕΤΑΙ αριθμός μέτρων.
 3. ΑΓΝΩΣΤΟ ΜΕΝΕΙ ΑΓΝΩΣΤΟ. Κενό πεδίο γράφεται `null` — ποτέ 0, ποτέ «άγνωστο», ποτέ «—».
    Το έργο έχει ήδη τυπώσει «0 επίσημες αποφάσεις» από `catch { return 0 }`.
 4. ΚΑΘΕ ΚΑΤΕΧΟΜΕΝΗ ΠΗΓΗ ΔΕΙΧΝΕΙ ΣΕ ΥΠΑΡΚΤΟ ΜΟΝΟΠΑΤΙ. Μια πηγή που λέει «held» και δεν
    υπάρχει στον δίσκο είναι ψέμα στο ίδιο μας το μητρώο. Μονοπάτια με `{...}` ή `*` είναι
    πρότυπα πολλαπλών φακέλων — ελέγχεται ο γονέας τους. Οι λήψεις (`data/external/`, `data/raw/`) και
    ό,τι έχει `published: false` δεν είναι στο δημόσιο repo: σε καθαρό clone λείπουν και μετριούνται, σε
    μηχάνημα που τις έχει (οι περισσότερες υπάρχουν) λείψη μίας είναι αποτυχία.
 5. ΚΑΘΕ ΠΗΓΗ ΕΧΕΙ ΑΔΕΙΑ ΓΡΑΜΜΕΝΗ — έστω «καμία δηλωμένη». Το DA-1 (`80` §5) κρίνεται πάνω σε
    αυτό το πεδίο, και η σιωπή δεν είναι άδεια.
 6. ΟΙ ΦΡΑΓΜΕΝΕΣ ΚΑΙ ΟΙ ΑΠΟΡΡΙΦΘΕΙΣΕΣ ΓΡΑΦΟΥΝ ΤΟΝ ΛΟΓΟ. Μια πηγή που λέει «blocked» χωρίς
    `access.state` ή «rejected» χωρίς `value`/`caveats` είναι μια απόφαση χωρίς αιτιολογία.

Τρέξιμο:  tools/copernicus/.venv/bin/python3 tools/catalog/sources_test.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REG = ROOT / "data" / "catalog" / "sources.json"

STATUS = {"held", "candidate", "blocked", "rejected"}
ORIGIN = {"in_situ", "lab", "model", "reanalysis", "satellite", "official", "derived", "citizen"}
GEOM = {"POINT", "PROFILE", "GRID_CELL", "POLYGON/ZONE", "TRAJECTORY"}
REQUIRED = ("id", "name", "operator", "status", "origin_type", "domain",
            "geometry_type", "spatial_support", "temporal", "variables", "licence")
INSTRUMENT = {"POINT", "PROFILE"}
DOWNLOADED = ("data/external/", "data/raw/")
METRES = re.compile(r"\d+\s*(m|km|μm)\b")

fails: list[str] = []
notes: list[str] = []


def fail(msg: str) -> None:
    fails.append(msg)


def main() -> int:
    doc = json.loads(REG.read_text(encoding="utf-8"))
    srcs = doc["sources"]

    seen: set[str] = set()
    absent: list[str] = []
    downloads = 0
    for s in srcs:
        sid = s.get("id", "<χωρίς id>")

        for f in REQUIRED:                                              # (1)
            if f not in s:
                fail(f"{sid}: λείπει το πεδίο `{f}`")
        if sid in seen:
            fail(f"{sid}: διπλό id")
        seen.add(sid)

        if s.get("status") not in STATUS:
            fail(f"{sid}: status `{s.get('status')}` εκτός λεξιλογίου")
        if s.get("origin_type") not in ORIGIN:
            fail(f"{sid}: origin_type `{s.get('origin_type')}` εκτός λεξιλογίου")
        if s.get("geometry_type") not in GEOM:
            fail(f"{sid}: geometry_type `{s.get('geometry_type')}` εκτός λεξιλογίου")

        sup = str(s.get("spatial_support", ""))                          # (2)
        if s.get("geometry_type") in INSTRUMENT:
            if not sup.startswith("POINT"):
                fail(f"{sid}: όργανο ({s.get('geometry_type')}) με spatial_support `{sup}` — "
                     "πρέπει να αρχίζει με «POINT / local sample»")
            head = sup.split("(")[0]
            if METRES.search(head):
                fail(f"{sid}: ΚΑΤΑΣΚΕΥΑΣΜΕΝΗ ΑΝΑΛΥΣΗ σε όργανο — `{sup}`. "
                     "Μια δειγματοληψία έχει σημείο, όχι ακτίνα")
        elif s.get("geometry_type") == "GRID_CELL" and not METRES.search(sup):
            fail(f"{sid}: GRID_CELL χωρίς πραγματικό μέγεθος κελιού στο spatial_support — `{sup}`")

        for path, val in (("distance_km_ref", s.get("distance_km_ref")),):   # (3)
            if val is None:
                continue
            if not isinstance(val, list) or len(val) != 2:
                fail(f"{sid}: `{path}` πρέπει να είναι [min, max] με null όπου άγνωστο")
            elif any(v == 0 and s.get("geometry_type") != "POLYGON/ZONE" for v in val if v is not None):
                fail(f"{sid}: `{path}` περιέχει 0 — άγνωστη απόσταση γράφεται null, όχι μηδέν")
        for k, v in (s.get("temporal") or {}).items():
            if isinstance(v, str) and v.strip() in {"—", "άγνωστο", "unknown", "?", ""}:
                fail(f"{sid}: temporal.{k} = `{v}` — άγνωστο γράφεται null")

        if s.get("status") == "held":                                    # (4)
            loc = (s.get("local") or {}).get("path")
            if not loc:
                fail(f"{sid}: status=held χωρίς `local.path`")
            else:
                head = re.split(r"[{*]", loc)[0].rstrip("/")
                outside = loc.startswith(DOWNLOADED) or s["local"].get("published") is False
                downloads += outside
                if not (ROOT / head).exists():
                    if outside:
                        absent.append(f"{sid}: {loc}")
                    else:
                        fail(f"{sid}: held αλλά το μονοπάτι δεν υπάρχει: {loc}")

        if not str(s.get("licence", "")).strip():                        # (5)
            fail(f"{sid}: κενή άδεια — γράψε «καμία δηλωμένη» αν δεν υπάρχει")

        if s.get("status") in {"blocked", "rejected"}:                   # (6)
            if not (s.get("access") or {}).get("state") and not s.get("value"):
                fail(f"{sid}: {s['status']} χωρίς γραμμένο λόγο (access.state ή value)")

    if absent and len(absent) * 2 < downloads:                          # (4) μηχάνημα με τις λήψεις
        for a in absent:
            fail(f"{a} — οι άλλες λήψεις υπάρχουν, αυτή όχι")
    elif absent:
        notes.append(f"{len(absent)} από {downloads} πηγές εκτός repo δεν είναι εδώ (καθαρό clone): κατεβαίνουν με script")

    # Ο φύλακας τυφλώνεται αν το μητρώο αδειάσει.
    if len(srcs) < 20:
        fail(f"μόνο {len(srcs)} πηγές — ο έλεγχος τυφλώνεται")
    held = [s for s in srcs if s["status"] == "held"]
    if len(held) < 8:
        fail(f"μόνο {len(held)} κατεχόμενες πηγές — περίμενα ≥8")

    by = {}
    for s in srcs:
        by[s["status"]] = by.get(s["status"], 0) + 1
    notes.append(f"{len(srcs)} πηγές: " + " · ".join(f"{k} {v}" for k, v in sorted(by.items())))
    notes.append("άδειες «καμία δηλωμένη»: " +
                 str(sum(1 for s in srcs if "καμία" in str(s.get("licence", "")).lower())))

    for n in notes:
        print("  " + n)
    if fails:
        print(f"\n✖ {len(fails)} ΑΠΟΤΥΧΙΕΣ:")
        for f in fails:
            print("  • " + f)
        return 1
    print(f"\n✓ μητρώο πηγών: {len(srcs)} εγγραφές, όλοι οι έλεγχοι πέρασαν")
    return 0


if __name__ == "__main__":
    sys.exit(main())
