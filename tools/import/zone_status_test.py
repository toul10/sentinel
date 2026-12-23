#!/usr/bin/env python3
"""
Φύλακας του ΕΠΙΣΗΜΟΥ ΚΑΘΕΣΤΩΤΟΣ. Safety-critical: τροφοδοτεί το πρώτο πράγμα στην αρχική.

Ελέγχει τις **αναλλοίωτες**, όχι τιμές: αν αύριο η ΔΑΟΚ αλλάξει διατύπωση, αυτό το αρχείο
πρέπει να **σκάσει**, όχι να παράγει σιωπηλά «δεν υπάρχει ενεργό μέτρο».
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "diavgeia"
OK = [0]
FAIL: list[str] = []


def check(cond: bool, msg: str) -> None:
    if cond:
        OK[0] += 1
        print(f"  ✓ {msg}")
    else:
        FAIL.append(msg)
        print(f"  ✗ {msg}")


def unaccent(x: str) -> str:
    """Οι τόνοι ΣΠΑΝΕ το ταίριασμα: «επιτρέπουμε» δεν ταιριάζει με /ΕΠΙΤΡΕΠ/i λόγω του έ.
    Η πρώτη γραφή αυτού του ελέγχου απέτυχε ακριβώς εδώ — και ήταν ο ΕΛΕΓΧΟΣ που είχε λάθος,
    όχι τα δεδομένα."""
    return "".join(c for c in unicodedata.normalize("NFD", x)
                   if unicodedata.category(c) != "Mn")


def disp(ada: str) -> str:
    p = RAW / f"{ada}.pdf"
    if not p.exists():
        return ""
    t = subprocess.run(["pdftotext", "-layout", str(p), "-"],
                       capture_output=True, text=True).stdout
    i = t.find("ΑΠΟΦΑΣΙΖΟΥΜΕ")
    return unaccent(" ".join((t[i:i + 900] if i > 0 else t).split())).upper()


def main() -> int:
    rows = list(csv.DictReader((ROOT / "data" / "curated" / "shellfish_closures.csv")
                               .open(encoding="utf-8")))
    ivs = list(csv.DictReader((ROOT / "data" / "curated" / "zone_status_intervals.csv")
                              .open(encoding="utf-8")))
    js = json.loads((ROOT / "data" / "derived" / "zone_status.json").read_text(encoding="utf-8"))

    # ── 1. Η ΣΗΜΑΣΙΑ ΤΗΣ ΠΡΑΞΗΣ. Αυτή στηρίζει ΟΛΟ το μοντέλο κατάστασης. ────────────
    # Τα PDF δεν μπαίνουν σε git. Παραλείπεται ΜΟΝΟ στο ανοιχτό repo, που δεν έχει κανένα. Εκεί όπου τρέχει η ανανέωση υπάρχει το
    # `tools/publish/`, που δεν εξάγεται ποτέ: εκεί ο έλεγχος σπάει αν χαθούν τα PDF, δεν σωπαίνει.
    if any(RAW.glob("*.pdf")) or (ROOT / "tools" / "publish").exists():
        PERMIT, BAN = re.compile(r"ΕΠΙΤΡΕΠ", re.I), re.compile(r"ΑΠΑΓΟΡΕΥ", re.I)
        bad_lift = [x["ada"] for x in rows if x["act_type"] == "άρση" and not PERMIT.search(disp(x["ada"]))]
        bad_ban = [x["ada"] for x in rows if x["act_type"] == "λήψη" and not BAN.search(disp(x["ada"]))]
        check(not bad_lift, f"ΚΑΘΕ άρση γράφει «επιτρέπουμε» στο διατακτικό — παραβάσεις: {bad_lift[:3]}")
        check(not bad_ban, f"ΚΑΘΕ λήψη γράφει «απαγορεύουμε» στο διατακτικό — παραβάσεις: {bad_ban[:3]}")
    else:
        print("  · κανένα PDF στο data/raw/diavgeia — ο έλεγχος του διατακτικού παραλείπεται")

    # ── 2. Η ΚΑΤΑΣΤΑΣΗ ΑΚΟΛΟΥΘΕΙ ΤΗΝ ΤΕΛΕΥΤΑΙΑ ΠΡΑΞΗ ───────────────────────────────
    byz: dict[str, list[dict]] = {}
    for x in rows:
        byz.setdefault(x["zone"], []).append(x)
    wrong = []
    for z, s in js["zones"].items():
        last = max(byz[z], key=lambda r: r["issue_date"])
        if last["act_type"] == "λήψη" and s["status"] != "RESTRICTED":
            wrong.append(f"{z}: τελευταία λήψη αλλά status={s['status']}")
        if last["act_type"] == "άρση" and s["status"] not in ("NO_MEASURE", "UNKNOWN"):
            wrong.append(f"{z}: τελευταία άρση αλλά status={s['status']}")
    check(not wrong, f"η κατάσταση ακολουθεί την τελευταία πράξη — {wrong}")

    # ── 3. ΤΟ ΑΣΦΑΛΕΣ ΛΑΘΟΣ. Ποτέ «δεν υπάρχει μέτρο» από άγνοια. ───────────────────
    check(all(s["status"] in ("RESTRICTED", "NO_MEASURE", "UNKNOWN") for s in js["zones"].values()),
          "καμία κατάσταση εκτός του λεξιλογίου {RESTRICTED, NO_MEASURE, UNKNOWN}")
    check(not any("OPEN" in s["status"] for s in js["zones"].values()),
          "ΚΑΜΙΑ ζώνη δεν χαρακτηρίζεται «OPEN» — το λεξιλόγιο λέει NO_MEASURE, που δεν σημαίνει ασφαλές")
    check("NO_MEASURE" in js["_meta"]["vocabulary"]
          and "ΔΕΝ σημαίνει" in js["_meta"]["vocabulary"]["NO_MEASURE"],
          "το ίδιο το αρχείο γράφει ότι NO_MEASURE ≠ ασφαλές")

    # ── 4. ΚΑΘΕ ΖΩΝΗ ΕΧΕΙ ΚΑΤΑΣΤΑΣΗ ΚΑΙ ΤΕΚΜΗΡΙΟ ───────────────────────────────────
    check(set(js["zones"]) == set(byz), "κάθε ζώνη του dataset έχει εγγραφή κατάστασης")
    check(all(s["source_document"] for s in js["zones"].values()),
          "κάθε κατάσταση δείχνει το έγγραφο από το οποίο προκύπτει")
    check(all(s["stale_days"] >= 0 for s in js["zones"].values()),
          "κανένα stale_days δεν είναι αρνητικό (η κατάσταση δεν προέρχεται από το μέλλον)")

    # ── 5. ΔΙΑΣΤΗΜΑΤΑ ───────────────────────────────────────────────────────────────
    check(all(i["pairing_method"] in ("explicit", "chronological", "open") for i in ivs),
          "κάθε διάστημα δηλώνει ΠΩΣ ζευγαρώθηκε")
    bad = [i for i in ivs if i["restriction_end"]
           and i["restriction_end"] < i["restriction_start"]]
    check(not bad, f"κανένα διάστημα δεν τελειώνει πριν αρχίσει — {len(bad)}")
    check(sum(1 for i in ivs if i["pairing_method"] == "explicit") >= 100,
          f"≥100 διαστήματα ζευγαρώθηκαν από ΡΗΤΗ αναφορά του εγγράφου "
          f"({sum(1 for i in ivs if i['pairing_method'] == 'explicit')})")

    # ── 6. Η ΗΜΕΡΟΜΗΝΙΑ ΑΝΑΦΟΡΑΣ ΔΕΝ ΕΙΝΑΙ «ΣΗΜΕΡΑ» ───────────────────────────────
    check("ΟΧΙ η σημερινή" in js["_meta"]["as_of_note"],
          "το αρχείο δηλώνει ότι το `as_of` είναι η τελευταία γνωστή απόφαση, όχι η σημερινή μέρα")

    print(f"\n{OK[0]} πέρασαν · {len(FAIL)} απέτυχαν")
    for m in FAIL:
        print("  ΑΠΕΤΥΧΕ:", m)
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
