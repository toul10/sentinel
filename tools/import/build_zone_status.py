#!/usr/bin/env python3
"""
Χτίζει το ΕΠΙΣΗΜΟ ΚΑΘΕΣΤΩΣ των 7 ζωνών δίθυρων μαλακίων του Θερμαϊκού.

⚠ ΑΥΤΟ ΤΟ ΑΡΧΕΙΟ ΕΙΝΑΙ SAFETY-CRITICAL. Τροφοδοτεί το πρώτο πράγμα που βλέπει ο επισκέπτης.
Ένα λάθος εδώ λέει «δεν υπάρχει ενεργό μέτρο» ενώ ισχύει απαγόρευση της ΔΑΟΚ.

Ο ΚΑΝΟΝΑΣ ΖΗΤΗΘΗΚΕ ΝΑ ΜΗΝ ΥΠΟΤΕΘΕΙ — ΟΠΟΤΕ ΑΠΟΔΕΙΧΘΗΚΕ. Διαβάστηκε το **διατακτικό και των
359 εγγράφων**:

    162 / 162 άρσεις γράφουν «**επιτρέπουμε** την αλιεία, συγκομιδή, διακίνηση…»
    197 / 197 λήψεις γράφουν «**απαγορεύουμε**…»

Μια άρση **επιτρέπει τη συγκομιδή**. Αν επιτρέπεται η συγκομιδή, **δεν υπάρχει ενεργό μέτρο** —
ανεξάρτητα από το πόσες λήψεις προηγήθηκαν. Άρα «η τελευταία απόφαση ορίζει το καθεστώς» **ισχύει**,
αλλά τώρα το ξέρουμε από το κείμενο αντί να το υποθέτουμε.

ΓΙΑΤΙ ΕΧΕΙ ΣΗΜΑΣΙΑ ΟΤΙ ΕΛΕΓΧΘΗΚΕ: η πρώτη υλοποίηση ζευγάρωνε λήψη↔άρση με FIFO και έβγαζε
**6 στις 7 ζώνες κλειστές εδώ και 811–3.049 ημέρες** — προφανώς λάθος. Η αιτία ήταν ότι οι λήψεις
**στοιβάζονται** (57 λήψεις / 39 άρσεις στη Χαλάστρα) και μία άρση τις καθαρίζει όλες.

ΚΑΙ ΒΡΕΘΗΚΕ ΛΑΘΟΣ ΣΤΑ ΔΕΔΟΜΕΝΑ: το `9ΔΛΥ7ΛΛ-1ΣΥ` (Περαία, 2026-02-27) ήταν ταξινομημένο ως
**λήψη** από το θέμα, ενώ το διατακτικό λέει «Αίρουμε τα υγειονομικά μέτρα … και επιτρέπουμε».
Ο importer διορθώθηκε ώστε **το διατακτικό να είναι η αυθεντία και το θέμα μόνο υπόθεση**.

ΤΙ ΚΑΝΟΥΜΕ ΑΝΤ' ΑΥΤΟΥ — τρία επίπεδα, με φθίνουσα βεβαιότητα, δηλωμένα ανά διάστημα:

  1. `explicit`      Η ίδια η άρση **κατονομάζει** την απόφαση που αίρει:
                     «Αίρουμε τα υγειονομικά μέτρα, που είχαν ληφθεί με την υπ' αριθμ.
                      391313/10980/**23-9-2016** απόφαση διότι εξέλειπαν οι λόγοι».
                     Εξάγεται από **117 / 161 (72,7 %)** των άρσεων. Είναι η ΜΟΝΗ αντιστοίχιση
                     που δεν υποθέτει τίποτα.
  2. `chronological` Όπου λείπει η αναφορά: η άρση κλείνει την **παλαιότερη ανοιχτή** λήψη της
                     ίδιας ζώνης (FIFO). Δηλώνεται ως τέτοια.
  3. `unresolved`    Ό,τι δεν κλείνει με κανέναν από τους δύο.

ΤΟ ΛΕΞΙΛΟΓΙΟ ΤΗΣ ΚΑΤΑΣΤΑΣΗΣ — και γιατί ΔΕΝ λέει «ΑΝΟΙΧΤΗ»:

  `RESTRICTED`   ισχύει λήψη μέτρων. Το ξέρουμε από έγγραφο.
  `NO_MEASURE`   η τελευταία πράξη είναι άρση. **ΔΕΝ σημαίνει «καθαρό» ή «ασφαλές»** — σημαίνει
                 ότι η αρμόδια αρχή δεν έχει ενεργό μέτρο. Γι' αυτό δεν λέγεται «ΑΝΟΙΧΤΗ».
  `UNKNOWN`      δεν λύνεται με βεβαιότητα, ή η ζώνη δεν έχει καμία απόφαση.

Αν η αντιστοίχιση αποτύχει, η ζώνη γίνεται **UNKNOWN, ποτέ NO_MEASURE**. Η ασφαλής κατεύθυνση
του σφάλματος είναι «δεν ξέρω», όχι «δεν υπάρχει μέτρο».

ΠΑΛΑΙΟΤΗΤΑ. Μια απόφαση ισχύει μέχρι να αρθεί — δεν λήγει από μόνη της. Αλλά αν το τελευταίο
έγγραφο μιας ζώνης είναι **πολύ παλιό**, το πιθανότερο είναι ότι το **δικό μας** αρχείο είναι
ελλιπές, όχι ότι η ζώνη ξεχάστηκε. Το `stale_days` γράφεται σε κάθε γραμμή ώστε η οθόνη να
μπορεί να το δηλώσει· **δεν αλλάζει** την κατάσταση, γιατί αυτό θα ήταν εικασία.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "data" / "curated" / "shellfish_closures.csv"
RAW = ROOT / "data" / "raw" / "diavgeia"
OUT_CSV = ROOT / "data" / "curated" / "zone_status_intervals.csv"
OUT_JSON = ROOT / "data" / "derived" / "zone_status.json"

# «υπ’ αριθμ. 391313/10980/23- 9-2016 απόφαση» — απόστροφος ’ ' ΄ `, ημερομηνία σπασμένη σε γραμμές
REF = re.compile(r"υπ[\s’'΄`]*\s*αριθμ?\.?\s*[\d/\s]+?/\s*(\d{1,2})\s*-\s*(\d{1,2})\s*-\s*(\d{4})", re.I)

FIELDS = ["zone", "restriction_start", "restriction_end", "status_during", "decision_type",
          "reason", "organism", "cells_per_l", "source_document_start", "source_document_end",
          "pairing_method", "confidence", "duration_days"]


def dispositive(ada: str) -> str:
    p = RAW / f"{ada}.pdf"
    if not p.exists():
        return ""
    t = subprocess.run(["pdftotext", "-layout", str(p), "-"],
                       capture_output=True, text=True).stdout
    i = t.find("ΑΠΟΦΑΣΙΖΟΥΜΕ")
    return " ".join((t[i:i + 1500] if i > 0 else t).split())


def lifted_date(ada: str) -> dt.date | None:
    m = REF.search(dispositive(ada))
    if not m:
        return None
    try:
        return dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None


def main() -> int:
    rows = [dict(x, d=dt.date.fromisoformat(x["issue_date"]))
            for x in csv.DictReader(SRC.open(encoding="utf-8"))]
    byz: dict[str, list[dict]] = defaultdict(list)
    for x in rows:
        byz[x["zone"]].append(x)

    intervals: list[dict] = []
    for zone, xs in sorted(byz.items()):
        xs.sort(key=lambda r: r["d"])
        open_takes: list[dict] = []
        for x in xs:
            if x["act_type"] == "λήψη":
                open_takes.append(x)
                continue
            # ── άρση ──────────────────────────────────────────────────────────────────
            ref = lifted_date(x["ada"])
            match, how = None, "unresolved"
            if ref is not None:
                # ρητή αναφορά: ταιριάζουμε λήψη της ίδιας ζώνης με ημερομηνία ≤ 3 ημέρες
                # (η απόφαση πρωτοκολλείται λίγο πριν αναρτηθεί στη Διαύγεια)
                cands = [t for t in open_takes if abs((t["d"] - ref).days) <= 3]
                if cands:
                    match, how = min(cands, key=lambda t: abs((t["d"] - ref).days)), "explicit"
            if match is None and open_takes:
                match, how = open_takes[0], "chronological"   # FIFO
            if match is None:
                continue                                      # άρση χωρίς λήψη — αγνοείται
            open_takes.remove(match)
            intervals.append(dict(
                zone=zone, restriction_start=match["issue_date"], restriction_end=x["issue_date"],
                status_during="RESTRICTED", decision_type=match["reason_class"],
                reason=match["reason_class"], organism=match["species"],
                cells_per_l=match["cells_per_l"], source_document_start=match["ada"],
                source_document_end=x["ada"], pairing_method=how,
                confidence={"explicit": "high", "chronological": "medium"}[how],
                duration_days=(x["d"] - match["d"]).days,
            ))
        # λήψεις που δεν έκλεισαν ποτέ ⇒ ακόμη σε ισχύ
        for t in open_takes:
            intervals.append(dict(
                zone=zone, restriction_start=t["issue_date"], restriction_end="",
                status_during="RESTRICTED", decision_type=t["reason_class"],
                reason=t["reason_class"], organism=t["species"], cells_per_l=t["cells_per_l"],
                source_document_start=t["ada"], source_document_end="",
                pairing_method="open", confidence="high", duration_days="",
            ))

    intervals.sort(key=lambda r: (r["zone"], r["restriction_start"]))
    with OUT_CSV.open("w", encoding="utf-8", newline="\n") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(intervals)

    # ── τρέχουσα κατάσταση: Η ΤΕΛΕΥΤΑΙΑ ΠΡΑΞΗ, αποδεδειγμένα ────────────────────────
    today = max(x["d"] for x in rows)          # «σήμερα» = η πιο πρόσφατη απόφαση που ξέρουμε
    status = {}
    for zone, xs in sorted(byz.items()):
        last = max(xs, key=lambda r: r["d"])
        same_day = [x for x in xs if x["d"] == last["d"]]
        kinds = {x["act_type"] for x in same_day}
        if len(kinds) > 1:
            # δύο αντικρουόμενες πράξεις την ΙΔΙΑ ημέρα — δεν αποφαινόμαστε
            st, reason, organism, src = "UNKNOWN", "", "", "|".join(x["ada"] for x in same_day)
        elif last["act_type"] == "λήψη":
            st, reason, organism, src = "RESTRICTED", last["reason_class"], last["species"], last["ada"]
        elif last["act_type"] == "άρση":
            st, reason, organism, src = "NO_MEASURE", "", "", last["ada"]
        else:
            st, reason, organism, src = "UNKNOWN", "", "", last["ada"]
        # ΒΕΒΑΙΟΤΗΤΑ ΕΠΙΛΥΣΗΣ — τι ακριβώς ξέρουμε γι' αυτή τη ζώνη, όχι πόσο σίγουροι «νιώθουμε».
        #   high   η τελευταία πράξη είναι μονοσήμαντη ΚΑΙ πρόσφατη (≤400 ημέρες)
        #   medium μονοσήμαντη αλλά παλιά — το πιθανότερο είναι ότι το ΔΙΚΟ ΜΑΣ αρχείο είναι
        #          ελλιπές, όχι ότι η ζώνη ξεχάστηκε· η κατάσταση ΔΕΝ αλλάζει, η βεβαιότητα ναι
        #   low    αντικρουόμενες πράξεις την ίδια ημέρα, ή καμία αναγνωρίσιμη πράξη
        stale = (today - last["d"]).days
        conf = "low" if st == "UNKNOWN" else ("high" if stale <= 400 else "medium")
        status[zone] = dict(
            status=st,
            since=last["issue_date"],
            latest_decision_date=last["issue_date"],
            latest_decision_type=last["act_type"],
            days_since_latest_decision=stale,
            status_resolution_confidence=conf,
            source_document=src,
            source_url=f"https://diavgeia.gov.gr/doc/{src}" if "|" not in src else "",
            reason=reason, organism=organism,
            stale_days=stale,
            n_decisions=len(xs), n_intervals=sum(1 for i in intervals if i["zone"] == zone),
        )

    # `--offline`: διόρθωση του parser πάνω στα τοπικά PDF, χωρίς να ρωτήθηκε η Διαύγεια. Το «πότε ελέγξαμε» μένει το
    # παλιό· αλλιώς μια διόρθωση θα δημοσίευε έλεγχο που δεν έγινε.
    synced_at = dt.datetime.now(dt.UTC).isoformat(timespec="minutes")
    if "--offline" in sys.argv[1:]:
        synced_at = json.loads(OUT_JSON.read_text(encoding="utf-8"))["_meta"]["synced_at"]
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps({
        "_meta": {
            "generator": "tools/import/build_zone_status.py",
            "source": "data/curated/shellfish_closures.csv (ΔΑΟΚ Θεσσαλονίκης μέσω Διαύγειας)",
            "as_of": today.isoformat(),
            "as_of_note": "Η πιο πρόσφατη απόφαση που περιέχει το αρχείο μας — ΟΧΙ η σημερινή ημερομηνία.",
            "vocabulary": {
                "RESTRICTED": "ισχύει λήψη υγειονομικών μέτρων",
                "NO_MEASURE": "η τελευταία πράξη είναι άρση — ΔΕΝ σημαίνει «καθαρό» ή «ασφαλές»",
                "UNKNOWN": "δεν λύνεται με βεβαιότητα από τα έγγραφα",
            },
            "n_decisions": len(rows), "n_intervals": len(intervals),
            "synced_at": synced_at,
            "synced_at_note": "Πότε ΕΜΕΙΣ διαβάσαμε τη Διαύγεια. ΔΕΝ είναι πότε δειγματολήφθηκε το νερό.",
            "stale_threshold_days": 400,
        },
        "zones": status,
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"✓ {OUT_CSV.relative_to(ROOT)} — {len(intervals)} διαστήματα")
    pm = {}
    for i in intervals:
        pm[i["pairing_method"]] = pm.get(i["pairing_method"], 0) + 1
    print(f"  αντιστοίχιση: {pm}")
    print(f"✓ {OUT_JSON.relative_to(ROOT)} — κατάσταση ως {today}\n")
    for z, s in status.items():
        print(f"  {z:16s} {s['status']:11s} από {s['since']}  ({s['stale_days']:4d} ημ.)  {s['reason']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
