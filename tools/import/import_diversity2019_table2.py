#!/usr/bin/env python3
"""
Table 2 του Diversity 2019, 11, 136 → `data/curated/diversity2019_table2.csv`.

ΓΙΑΤΙ ΥΠΑΡΧΕΙ ΑΥΤΟ ΤΟ ΑΡΧΕΙΟ. Είναι η **μοναδική** πηγή του έργου με θρεπτικά **ακριβείας
ημέρας**. Κάθε άλλη μέτρηση θρεπτικών που κατέχουμε (ΕΚΒΥ, 164–169 τιμές ανά παράμετρο) φέρει
ετικέτα **μήνα** — μηδέν ακριβείας ημέρας. Αυτός ο πίνακας δίνει 83.

Ο ΚΑΝΟΝΑΣ ΠΟΥ ΟΡΙΖΕΙ ΤΗΝ ΥΛΟΠΟΙΗΣΗ: **η τυπωμένη στήλη ημερομηνίας είναι η πηγή αλήθειας.**
Ο κωδικός δείγματος (`15MarWT`) **δεν είναι**. Στη γραμμή 56 ο πίνακας τυπώνει «25 October 2017»
με κωδικό `18OctWT` — αν εμπιστευόμασταν τον κωδικό θα είχαμε δύο δείγματα WT στις 18/10 και
κανένα στις 25/10, δηλαδή **σφάλμα 7 ημερών σε στόχο ακριβείας ημέρας**. Γι' αυτό:

  • Η `date` προκύπτει **μόνο** από την τυπωμένη ημερομηνία (ημέρα+μήνας) και το τυπωμένο έτος.
  • Ο κωδικός αποκωδικοποιείται **χωριστά** και συγκρίνεται· η διαφωνία **καταγράφεται** στο
    `code_date_mismatch`, δεν σιωπά και δεν διορθώνει.
  • Αν **καμία** γραμμή δεν έχει τυπωμένη ημερομηνία, το script **αποτυγχάνει**. Η προέλευση
    ημερομηνίας δεν επιτρέπεται να πέσει ποτέ πίσω στον κωδικό.

ΓΕΩΜΕΤΡΙΑ ΤΟΥ PDF — ΔΥΟ ΔΙΑΤΑΞΕΙΣ, ΟΧΙ ΜΙΑ. Κάθε γραμμή του πίνακα σπάει σε τρεις γραμμές
κειμένου, αλλά **το σημείο που σπάει εξαρτάται από το μήκος του ονόματος του μήνα**:

    56. 25 October                         ← κοντός μήνας: αριθμός + ημέρα + μήνας
                    18OctWT  19.8  36.7 …    κωδικός + εννέα αριθμοί
    2017–W. Tower                            έτος + σταθμός

    69. 13                                 ← μακρύς μήνας: αριθμός + ημέρα ΜΟΝΟ
    December 2017–  13DecHB  12.5  37.8 …    μήνας + έτος **στην ίδια γραμμή** με τα δεδομένα
    Harbour                                  σταθμός μόνος

Γι' αυτό ο parser **δεν διαβάζει θέσεις γραμμών**: μαζεύει το παράθυρο γύρω από τον κωδικό και
βγάζει ημέρα/μήνα/έτος/σταθμό από **οπουδήποτε** μέσα σε αυτό. Και οι 83 γραμμές πρέπει να
συμπληρωθούν — αλλιώς το script αποτυγχάνει.

ΕΛΛΕΙΠΟΥΣΕΣ ΤΙΜΕΣ. Ο πίνακας γράφει `N/A` (23 Αυγούστου, HB: πέντε θρεπτικά). Μένουν **κενές**,
δεν γίνονται μηδέν και δεν παρεμβάλλονται.

ΑΔΕΙΑ. CC BY 4.0 (MDPI). Είναι ο λόγος που ο πίνακας **επιτρέπεται** να αναδιανεμηθεί ως dataset
με αναφορά — σε αντίθεση με τις εκθέσεις ΕΥΑΘ, που δεν έχουν άδεια επαναχρησιμοποίησης και
παραμένουν παραπομπή (DA-1).

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/import/import_diversity2019_table2.py
"""
from __future__ import annotations

import csv
import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PDF = ROOT / "data" / "external" / "papers" / "diversity-11-00136.pdf"
OUT = ROOT / "data" / "curated" / "diversity2019_table2.csv"

SOURCE_URL = "https://mdpi-res.com/d_attachment/diversity/diversity-11-00136/article_deploy/diversity-11-00136.pdf"
DOI = "10.3390/d11080136"
CITATION = (
    "Genitsaris S., Stefanidou N., Sommer U., Moustaka-Gouni M. (2019) "
    "Phytoplankton Blooms, Red Tides and Mucilaginous Aggregates in the Urban "
    "Thessaloniki Bay, Eastern Mediterranean Sea. Diversity 11(8):136."
)
LICENCE = "CC BY 4.0"
# Το PDF ζει στο gitignored `data/external/`, άρα ένα καθαρό clone ξανακατεβάζει ό,τι σερβίρει
# η MDPI **τώρα**. Χωρίς καρφωμένο hash, μια επανέκδοση θα εμφανιζόταν ως τέσσερα ανεξήγητα
# σφάλματα πλήθους· με αυτό, αποτυγχάνει με το όνομά της.
PDF_SHA256 = "e36d11708ebb43c121d26f3d0e5a6003f721477406dd4d6fb33bff610a4d03ab"
EXPECTED_ROWS = 83   # ο πίνακας του paper· αλλαγή εδώ σημαίνει ότι άλλαξε η πηγή
# Η ΜΙΑ γνωστή διαφωνία κωδικού↔τυπωμένης: σειρά 56, κωδικός `18OctWT`, τυπωμένο «25 October».
# Σταθερά και όχι σιωπηλή μέτρηση: αν εμφανιστεί δεύτερη, κάτι άλλαξε στην ανάγνωση ή στην πηγή
# και **πρέπει** να το δούμε — μια διαφωνία που περνά απαρατήρητη είναι σφάλμα ημερών σε στόχο
# ακριβείας ημέρας. Αν μηδενιστεί, τότε η ημερομηνία μάλλον χτίζεται (λάθος) από τον κωδικό.
EXPECTED_CODE_MISMATCHES = 1
# 47 διακριτές ημερομηνίες δειγματοληψίας. Δεύτερη, ανεξάρτητη άμυνα στην ίδια απειλή: αν η
# ημερομηνία χτιστεί από τον κωδικό, οι 25/10 και 18/10 καταρρέουν σε μία και ο αριθμός πέφτει
# σε 46. Ένας φύλακας που ελέγχει μόνο το πλήθος ΓΡΑΜΜΩΝ δεν θα το δει ποτέ.
EXPECTED_DATES = 47

MONTHS = {m: i for i, m in enumerate(
    "January February March April May June July August September October "
    "November December".split(), 1)}
MON3 = {m[:3]: i for m, i in MONTHS.items()}

# Σταθμοί: τυπωμένο όνομα → (κωδικός, lat, lon). Οι συντεταγμένες είναι από το §2.1 του paper
# (DMS), μετατρεπμένες σε δεκαδικές.
SITES = {
    "W. Tower":    ("WT", 40.6261, 22.9475),
    "Aretsou":     ("AR", 40.5747, 22.9439),
    "Music Hall":  ("MH", 40.5992, 22.9481),
    "Harbour":     ("HB", 40.6319, 22.9358),
}

# Οι εννέα αριθμητικές στήλες, με τη σειρά του πίνακα.
COLS = [
    ("temp_c",    "°C"),
    ("salinity",  ""),          # ο πίνακας δεν δίνει μονάδα· practical salinity
    ("sio4",      "µmol/L"),
    ("po4",       "µmol/L"),
    ("no2",       "µmol/L"),
    ("no3_no2",   "µmol/L"),    # ΑΘΡΟΙΣΜΑ — δεν είναι no3
    ("nh4",       "µmol/L"),
    ("pop",       "µmol/L"),    # Particulate Organic Phosphorus
    ("chl_a",     "µg/L"),
]

NUM = r"(?:-?\d+(?:\.\d+)?|N/A)"
RE_VALS = re.compile(rf"(\d{{2}}[A-Z][a-z]{{2}}(?:WT|AR|MH|HB))\s+((?:{NUM}\s+){{8}}{NUM})\s*$")
RE_SEQ_DAY = re.compile(r"\b(\d{1,2})\.\s+(\d{1,2})\b")
RE_MONTH = re.compile(r"\b(" + "|".join(MONTHS) + r")\b")
RE_YEAR = re.compile(r"\b(20\d{2})\b")


def layout_text(pdf: Path) -> list[str]:
    if not pdf.exists():
        sys.exit(f"✗ λείπει το PDF: {pdf}\n  κατέβασέ το: curl -sL -o {pdf} {SOURCE_URL}")
    got = hashlib.sha256(pdf.read_bytes()).hexdigest()
    if got != PDF_SHA256:
        sys.exit(f"✗ το PDF δεν είναι αυτό που διαβάστηκε: sha256 {got[:16]}… "
                 f"αντί για {PDF_SHA256[:16]}… — η MDPI επανέκδωσε ή το αρχείο άλλαξε")
    r = subprocess.run(["pdftotext", "-layout", str(pdf), "-"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"✗ pdftotext απέτυχε: {r.stderr.strip()}")
    return r.stdout.splitlines()


def context(lines: list[str], i: int, pre: str) -> tuple[str, str]:
    """Το κείμενο ΠΡΙΝ και ΜΕΤΑ τη γραμμή τιμών, χωρίς να περάσει σε γειτονική γραμμή πίνακα.

    Και στις δύο διατάξεις ο **σταθμός** τυπώνεται ΜΕΤΑ τη γραμμή τιμών και ο **αύξων+ημέρα**
    ΠΡΙΝ. Αν ψάξουμε σταθμό στο «πριν», πιάνουμε τον σταθμό της **προηγούμενης** γραμμής — που
    σε ημέρες με τέσσερις σταθμούς μετατοπίζει ολόκληρη τη στήλη κατά μία θέση.
    """
    before = [lines[j] for j in (i - 2, i - 1) if j >= 0 and not RE_VALS.search(lines[j])]
    after = [lines[j] for j in (i + 1, i + 2)
             if j < len(lines) and not RE_VALS.search(lines[j])]
    return " ".join(before + [pre]), " ".join([pre] + after)


def parse(lines: list[str]) -> tuple[list[dict], list[str]]:
    rows: list[dict] = []
    problems: list[str] = []
    for i, ln in enumerate(lines):
        m = RE_VALS.search(ln)
        if not m:
            continue
        code, vals = m.group(1), m.group(2).split()
        pre = ln[:m.start()]
        before, after = context(lines, i, pre)

        # ο αύξων+ημέρα είναι ΠΑΝΤΑ πριν· κρατάμε το **τελευταίο** ταίριασμα, δηλαδή το πιο
        # κοντινό στη γραμμή τιμών, ώστε το i-2 μιας προηγούμενης γραμμής να μη νικά
        sdl = RE_SEQ_DAY.findall(before)
        sd = sdl[-1] if sdl else None
        mml = RE_MONTH.findall(before)
        mm_ = mml[-1] if mml else None
        yy = RE_YEAR.search(after) or RE_YEAR.search(before)
        # ο σταθμός τυπώνεται ΜΟΝΟ μετά τη γραμμή τιμών — βλ. docstring της context()
        site_printed = next((s for s in SITES if s in after), None)

        missing = [n for n, v in (("αύξων+ημέρα", sd), ("μήνας", mm_),
                                  ("έτος", yy), ("σταθμός", site_printed)) if not v]
        if missing:
            problems.append(f"{code}: λείπει από την τυπωμένη στήλη → {', '.join(missing)}")
            continue

        seq, d = int(sd[0]), int(sd[1])
        printed_date = f"{int(yy.group(1)):04d}-{MONTHS[mm_]:02d}-{d:02d}"
        site_code, lat, lon = SITES[site_printed]

        # ── ο ΚΩΔΙΚΟΣ, αποκωδικοποιημένος ΧΩΡΙΣΤΑ, μόνο για σύγκριση ─────────────────
        cd, cm, cs = int(code[:2]), MON3[code[2:5]], code[5:]
        code_date = f"{int(yy.group(1)):04d}-{cm:02d}-{cd:02d}"
        mismatch = (code_date != printed_date) or (cs != site_code)

        rows.append(dict(
            seq=seq, sample_code=code,
            date=printed_date,                 # ← Η ΜΟΝΗ πηγή ημερομηνίας
            date_provenance="printed_table_column",
            code_derived_date=code_date,
            code_date_mismatch="yes" if mismatch else "",
            site=site_code, site_printed=site_printed, latitude=lat, longitude=lon,
            **{name: ("" if v == "N/A" else v) for (name, _u), v in zip(COLS, vals)},
        ))
    return rows, problems


def qc_flags(rows: list[dict]) -> None:
    """Δύο ελαττώματα ΤΗΣ ΔΗΜΟΣΙΕΥΣΗΣ, σημειωμένα — όχι διορθωμένα.

    Το `23AugHB` τυπώνει **ταυτόσημη** θερμοκρασία, αλατότητα ΚΑΙ χλωροφύλλη με το `23AugWT` της
    ίδιας ημέρας, ενώ τα πέντε θρεπτικά του είναι `N/A`. Το μοτίβο είναι copy-forward, το ίδιο
    που βρέθηκε στην έκθεση ΕΥΑΘ 2021 και στα προφίλ ΕΚΒΥ. Σημαίνεται ώστε να μπορεί να
    φιλτραριστεί· **δεν σβήνεται**, γιατί δεν έχουμε απόδειξη — έχουμε υποψία.

    ΓΙΑΤΙ ΔΕΝ ΑΡΚΕΙ Η ΣΥΜΠΤΩΣΗ T+S. Στις 20/09 και 13/12 οι WT και HB έχουν επίσης ίδια
    θερμοκρασία και αλατότητα — αλλά **όλα** τα θρεπτικά και η χλωροφύλλη τους διαφέρουν. Δύο
    σταθμοί ~1 km μακριά, την ίδια μέρα, με ανάλυση 0,1 °C και 0,1 psu, **συμπίπτουν φυσιολογικά**.
    Γι' αυτό απαιτείται ταύτιση **και σε τρίτη μετρημένη στήλη**: αλλιώς ο φύλακας θα σήμαινε
    σύμπτωση ως ελάττωμα, που είναι χειρότερο από το να μη σημαίνει τίποτα.
    """
    by_date: dict[str, list[dict]] = {}
    for r in rows:
        by_date.setdefault(r["date"], []).append(r)
    for same in by_date.values():
        for a in same:
            for b in same:
                if a is b or a["site"] >= b["site"]:
                    continue
                if (a["temp_c"], a["salinity"]) != (b["temp_c"], b["salinity"]):
                    continue
                extra = [c for c, _ in COLS[2:]
                         if a[c] and b[c] and a[c] == b[c]]
                if extra:
                    for x, y in ((a, b), (b, a)):
                        x["qc_note"] = (f"temp+salinity+{'+'.join(extra)} ταυτόσημα με "
                                        f"{y['sample_code']} την ίδια ημέρα — πιθανό "
                                        "copy-forward της πηγής")
    for r in rows:
        r.setdefault("qc_note", "")
        if not r["sio4"] and not r["po4"]:
            r["qc_note"] = (r["qc_note"] + " · " if r["qc_note"] else "") + "θρεπτικά N/A στην πηγή"


def main() -> int:
    rows, problems = parse(layout_text(PDF))
    qc_flags(rows)
    if not rows:
        sys.exit("✗ καμία γραμμή — ο πίνακας δεν αναγνωρίστηκε")

    # ΦΡΑΓΜΟΣ ΠΡΟΕΛΕΥΣΗΣ: καμία ημερομηνία δεν επιτρέπεται να προέρχεται από τον κωδικό.
    bad = [r for r in rows if r["date_provenance"] != "printed_table_column"]
    if bad:
        sys.exit(f"✗ {len(bad)} γραμμές με ημερομηνία εκτός τυπωμένης στήλης — άρνηση εγγραφής")
    if problems:
        for p in problems:
            print(f"  ✗ {p}", file=sys.stderr)
        sys.exit("✗ γραμμές χωρίς πλήρη τυπωμένη προέλευση — άρνηση εγγραφής (δεν πέφτουμε "
                 "ΠΟΤΕ πίσω στον κωδικό δείγματος)")
    if len(rows) != EXPECTED_ROWS:
        sys.exit(f"✗ {len(rows)} γραμμές αντί για {EXPECTED_ROWS} — ο πίνακας άλλαξε ή "
                 "η ανάγνωση είναι μερική")
    mm = [r for r in rows if r["code_date_mismatch"]]
    if len(mm) != EXPECTED_CODE_MISMATCHES:
        sys.exit(f"✗ {len(mm)} διαφωνίες κωδικού↔τυπωμένης αντί για "
                 f"{EXPECTED_CODE_MISMATCHES} — η ανάγνωση ή η πηγή άλλαξε")
    nd = len({r["date"] for r in rows})
    if nd != EXPECTED_DATES:
        sys.exit(f"✗ {nd} διακριτές ημερομηνίες αντί για {EXPECTED_DATES} — δείγμα ημερομηνιών "
                 "κατέρρευσε (συνήθης αιτία: η ημερομηνία χτίστηκε από τον κωδικό δείγματος)")
    seqs = sorted(r["seq"] for r in rows)
    if seqs != list(range(1, EXPECTED_ROWS + 1)):
        miss = sorted(set(range(1, EXPECTED_ROWS + 1)) - set(seqs))
        dup = sorted({x for x in seqs if seqs.count(x) > 1})
        sys.exit(f"✗ αύξοντες αριθμοί ασυνεχείς — λείπουν {miss}, διπλοί {dup}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    fields = (["seq", "sample_code", "date", "date_provenance", "code_derived_date",
               "code_date_mismatch", "site", "site_printed", "latitude", "longitude"]
              + [c for c, _ in COLS]
              + ["qc_note", "unit_note", "source_doi", "licence", "citation"])
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for r in sorted(rows, key=lambda x: (x["date"], x["site"])):
            r = dict(r)
            r["unit_note"] = "θρεπτικά+POP µmol/L · chl_a µg/L · temp °C · salinity practical"
            r["source_doi"], r["licence"], r["citation"] = DOI, LICENCE, CITATION
            w.writerow(r)

    dates = sorted({r["date"] for r in rows})
    print(f"✓ {len(rows)} γραμμές → {OUT.relative_to(ROOT)}")
    print(f"  {len(dates)} διακριτές ημερομηνίες, {dates[0]} → {dates[-1]}")
    for s in sorted({r['site'] for r in rows}):
        print(f"    {s}: {sum(1 for r in rows if r['site'] == s)}")
    print(f"  ημερομηνία από ΤΥΠΩΜΕΝΗ στήλη: {len(rows)}/{len(rows)}")
    if mm:
        print(f"  ⚠ {len(mm)} διαφωνία κωδικού↔τυπωμένης — καταγράφηκαν, ΔΕΝ διορθώθηκαν:")
        for r in mm:
            print(f"      σειρά {r['seq']}: κωδικός {r['sample_code']} → {r['code_derived_date']}"
                  f" · τυπωμένο → {r['date']} {r['site']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
