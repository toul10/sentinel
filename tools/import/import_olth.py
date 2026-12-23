#!/usr/bin/env python3
"""
Εισάγει τις εκθέσεις δοκιμών του ΟΛΘ σε ένα tidy CSV.

Πηγή: Thessaloniki Data Space — «Φυσικοχημικές παράμετροι ποιότητας των υδάτων του
Θερμαϊκού Κόλπου» (CC BY-SA 4.0). Εντολέας: Οργανισμός Λιμένος Θεσσαλονίκης.
Δειγματοληψία **εντός λιμένος** = εσωτερικός Θερμαϊκός, η περιοχή του node.

ΔΥΟ ΕΓΓΡΑΦΑ, ΟΧΙ ΕΝΑ. Κάθε δειγματοληψία υπάρχει δύο φορές: ως `seameasures_YYYY_MM.xlsx`
(μεταγραφή σε Excel) και ως `thermaikos_YYYYMMDD.pdf` (η **έκθεση δοκιμών**, το πρωτότυπο).
Το xlsx είναι η πηγή των τιμών· το PDF είναι η πηγή της **ταυτότητας** (ποιος σταθμός,
πού, πότε, με ποια μέθοδο). Το PDF έχει ήδη διαβαστεί από το `tools/import/parse_olth_pdfs.py`
→ `data/curated/olth_pdf_{report_meta,stations,measurements}.csv`. Αυτός ο importer τα διαβάζει
ως **read-only** και σταματά με exit≠0 αν λείπουν — ποτέ σιωπηλή υποβάθμιση (docs/80 §6.2).

ΓΙΑΤΙ ΕΙΝΑΙ ΔΥΣΚΟΛΟ: η μορφή αλλάζει σχεδόν κάθε χρόνο.
  - sheet names: 'Page N_analysis' | 'page_N_fixed' | 'parsed_page_2_N_fixed'
                 | 'seameasurment_N' | 'seameasurements_N' (8 φύλλα = 4 σταθμοί × 2)
  - ονόματα παραμέτρων αγγλικά (2014) και ελληνικά (μετά), με διαφορετικές διατυπώσεις
  - τιμές: '8.5' | '<10' | '1.5 ± 0.2' | '33.4 ± 10.4%' | 'Not detected' | 'Μή ανιχνεύσιμο'
           | 'Not Detectable' | '8.14 (18.2 °C)' | '8.23 21.0°C' | '8.2 (21.3ºC)'
  - μονάδες: mg/l ↔ mg/L ↔ μg/l ↔ μg/L· οι υδρογονάνθρακες αλλάζουν mg/L → μg/L το 2024

ΤΟ ΚΡΙΣΙΜΟ: **το `station` 1–4 είναι σειρά στην έκθεση, ΟΧΙ ταυτότητα.** Η διάταξη των
τεσσάρων σταθμών αλλάζει πέντε φορές στα 2014–2016 (FINDINGS_pdf §1): ο «σταθμός 1» της
2015-10-29 είναι ο S_KRIP, της 2016-04-14 ο S_5_6. Το `station_key` βγαίνει με **ταύτιση
τιμών** (fingerprint) xlsx↔PDF, όχι με υπόθεση ότι η σειρά των φύλλων = η σειρά των μπλοκ:
είναι δύο διαφορετικά έγγραφα. Χωρίς μοναδική αντιστοίχιση → `station_key` κενό.

Κανόνες που ΔΕΝ παραβιάζονται:
  - τιμή κάτω ορίου ανίχνευσης δεν γίνεται ποτέ αριθμός· μένει censored με το όριο χωριστά
  - η αβεβαιότητα (± x ή ± x%) κρατιέται, δεν πετιέται
  - ό,τι δεν αναγνωρίζεται πάει σε `parameter_raw` και σημαίνεται, δεν σιωπά
  - συντεταγμένη ή ταυτότητα σταθμού **δεν εφευρίσκεται**: ή υπάρχει στην έκθεση, ή είναι κενή

ΟΤΑΝ ΤΑ ΔΥΟ ΕΓΓΡΑΦΑ ΔΙΑΦΩΝΟΥΝ (audit «pipeline» 2026-09-07, ευρήματα P-01…P-04): η ΕΚΘΕΣΗ (PDF)
είναι το πρωτότυπο και το xlsx η μεταγραφή του. Τρεις κανόνες, όλοι ρητοί και μετρήσιμοι στην έξοδο:
  1. Censor: όταν η έκθεση γράφει «<X» και το xlsx γράφει «X» (χάθηκε το «<»), η γραμμή γίνεται
     censored με όριο X, `source_file` = το PDF. Κάθε άλλη διαφωνία τιμής τυπώνεται ως σύγκρουση
     και ΔΕΝ διορθώνεται σιωπηλά. (P-02: 3 τιμές Mn της 2017-11-07.)
  2. Πληρότητα: παράμετρος που η έκθεση δίνει και το xlsx παρέλειψε προστίθεται από την έκθεση,
     `source_doc='pdf'`, μόνο για σταθμό που έχει ταυτιστεί με fingerprint. (P-03: 40 τιμές.)
  3. Σάρωση χωρίς text layer (2017-04-03): οι τιμές που το xlsx μετέγραψε λάθος ΚΑΙ η ταυτότητα των
     σταθμών διαβάστηκαν ΜΕ ΤΟ ΜΑΤΙ πάνω στη σάρωση και ζουν σε δύο αρχεία τεκμηρίων δίπλα σε αυτό
     το script — `olth_xlsx_corrections.csv` (P-01: Zn ×4, Cu, Cd ×2, TPH) και
     `olth_visual_readback.csv` (P-04: 4 σταθμοί, fingerprint τιμών επαληθευμένο). Κάθε γραμμή τους
     φέρει τι τυπώνει η έκθεση, τι έγραψε το xlsx και πού βρίσκεται η απόδειξη· η προέλευση σημαίνεται
     `station_key_source='visual_readback'` και `source_file` = το PDF.

ΗΜΕΡΟΜΗΝΙΕΣ — ΔΥΟ ΣΤΗΛΕΣ, ΔΥΟ ΝΟΗΜΑΤΑ (P-05, 2026-09-08):
  - `sampled_at` = η ημερομηνία δειγματοληψίας ΟΠΩΣ ΤΗΝ ΤΥΠΩΝΕΙ Η ΕΚΘΕΣΗ. Την αποφασίζει ΜΙΑ φορά ο
    parse_olth_pdfs.py (`olth_pdf_report_meta.csv`, στήλη `sampled_at`) και εδώ απλώς αντιγράφεται.
  - `report_date` = η ημερομηνία ΤΟΥ ΟΝΟΜΑΤΟΣ του PDF (`thermaikos_YYYYMMDD.pdf`): ταυτότητα αρχείου
    και κλειδί join, ΟΧΙ πότε έγινε η δειγματοληψία. Στα olth_pdf_*.csv η ίδια τιμή λέγεται `file_date`.
    Το όνομα εδώ μένει `report_date` γιατί το olth_measurements.csv είναι παγωμένο byte-για-byte.
  Διαφέρουν σε 3 από 21 (2016-12-19→2016-12-03, 2018-12-11→2018-11-12, 2021-05-25→2021-05-26).
  Τα μπλοκ PDF (σταθμοί, τιμές, μέθοδοι) κλειδώνουν στο `file_date` = `report_date`, ποτέ στο `sampled_at`.
"""
from __future__ import annotations

import collections
import csv
import re
import sys
import unicodedata
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[2]
# Διαβάζει ΜΟΝΟ από το raw zone (docs/80 §2, §6) — όχι από ~/Downloads — ώστε ένα fresh clone να
# ξαναφτιάχνει το curated/ με μία εντολή. Τα 21 xlsx + 21 pdf είναι στο data/raw/MANIFEST.csv.
RAW = ROOT / "data" / "raw" / "olth"
CUR = ROOT / "data" / "curated"
OUT = CUR / "olth_measurements.csv"

# Η πλευρά PDF — παράγεται από το tools/import/parse_olth_pdfs.py, διαβάζεται read-only.
PDF_META = CUR / "olth_pdf_report_meta.csv"
PDF_STATIONS = CUR / "olth_pdf_stations.csv"
PDF_MEAS = CUR / "olth_pdf_measurements.csv"

# Τα δύο αρχεία τεκμηρίων της ανθρώπινης ανάγνωσης (βλ. docstring, κανόνας 3). Ζουν δίπλα στο script,
# όχι στο data/: είναι κρίση ανθρώπου πάνω στη σάρωση, όχι έξοδος κώδικα.
HERE = Path(__file__).resolve().parent
XLSX_CORRECTIONS = HERE / "olth_xlsx_corrections.csv"
VISUAL_READBACK = HERE / "olth_visual_readback.csv"

FIELDS = [
    "sampled_at", "year", "month", "station",
    "parameter", "unit", "value", "censor", "detection_limit",
    "uncertainty", "uncertainty_pct", "flag",
    "parameter_raw", "method", "location", "sampling_date_reported", "source_file",
    # --- προστέθηκαν με τα D1–D6 (FINDINGS_pdf §7, patches P-A…P-E) ---
    "report_date",                  # η ημερομηνία ΤΟΥ ΟΝΟΜΑΤΟΣ του PDF (= `file_date` στα
                                    # olth_pdf_*.csv) — ταυτότητα αρχείου/κλειδί join, ΟΧΙ sampled_at
    "sampled_at_source",            # report_meta | pdf_filename
    "station_key",                  # S_1_2 | S_5_6 | S_KRIP | S_BREAK | '' (ποτέ εικασία)
    "station_label_canonical",
    "station_key_source",           # value_fingerprint | pdf_block_index |
                                    # report_gives_no_location | unmatched
    "lat", "lon", "coord_status",
    "measured_at_temp_c", "measured_at_temp_c_source",   # θερμοκρασία μέτρησης pH (DA-4)
    "method_source",                # pdf | xlsx | ''
    "source_doc",                   # xlsx | pdf (η 29/10/2015 σώθηκε μόνο στο PDF)
]

# ---------------------------------------------------------------- παράμετροι
# (canonical, μονάδα-στόχος, λίστα υποστρings που αναγνωρίζουν την παράμετρο)
PARAMS: list[tuple[str, str, tuple[str, ...]]] = [
    ("temp_c",     "°C",   ("temperature", "θερμοκρασ")),
    ("ph",         "pH",   ("ph",)),
    ("do_pct",     "%",    ("dissolved oxygen (%)", "ποσοστο κορεσμου")),
    ("do_mg_l",    "mg/L", ("dissolved oxygen", "διαλυμενο οξυγονο")),
    ("tss_mg_l",   "mg/L", ("suspended solids", "αιωρουμενα στερεα")),
    ("tph_ug_l",   "µg/L", ("petroleum hydrocarbons", "πετρελαικοι υδρογονανθρακ", "υδρογονανθρακ")),
    ("as_ug_l",    "µg/L", ("arsenic", "αρσενικο")),
    ("ba_ug_l",    "µg/L", ("barium", "βαριο")),
    ("cd_ug_l",    "µg/L", ("cadmium", "καδμιο")),
    ("co_ug_l",    "µg/L", ("cobalt", "κοβαλτιο")),
    ("cr_ug_l",    "µg/L", ("chromium", "χρωμιο")),
    ("cu_ug_l",    "µg/L", ("copper", "χαλκος")),
    ("mn_ug_l",    "µg/L", ("manganese", "μαγγανιο")),
    ("ni_ug_l",    "µg/L", ("nickel", "νικελιο")),
    ("pb_ug_l",    "µg/L", ("lead", "μολυβδος")),
    ("zn_ug_l",    "µg/L", ("zinc", "ψευδαργυρος")),
]

# P-A: η πηγή γράφει «Not detected» (2014), «Μή/Μη ανιχνεύσιμο» (2015–2022) ΚΑΙ
# «Not Detectable» (2015-05). Το τελευταίο έλειπε — 4 τιμές TSS χάνονταν σιωπηλά.
NOT_DETECTED = (
    "not detected", "not detectable", "nd",
    "μη ανιχνευσιμο", "μη ανιχνευσιμη", "μη ανιχνευσιμα",
)


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", strip_accents(str(s)).lower()).strip()


def canonical(param_raw: str, unit_raw: str) -> tuple[str | None, str | None]:
    p, u = norm(param_raw), norm(unit_raw)
    # «Ποσοστό κορεσμού διαλυμένου οξυγόνου» — γενική πτώση, πρέπει να ελεγχθεί ΠΡΩΤΑ
    if "ποσοστο κορεσμου" in p or "saturation" in p:
        return "do_pct", "%"
    # το «Διαλυμένο Οξυγόνο» εμφανίζεται δύο φορές, ξεχωρίζει ΜΟΝΟ από τη μονάδα
    if "διαλυμεν" in p and "οξυγον" in p or "dissolved oxygen" in p:
        if "%" in u or "%" in p:
            return "do_pct", "%"
        return "do_mg_l", "mg/L"
    for key, target, needles in PARAMS:
        if key in ("do_pct", "do_mg_l"):
            continue
        if any(n in p for n in needles):
            return key, target
    return None, None


# P-B: το pH τυπώνεται μαζί με τη θερμοκρασία στην οποία μετρήθηκε — σε τρεις διαφορετικές
# μορφές μέσα σε τρία αρχεία: «8.14 (18.2 °C)», «8.23 21.0°C», «8.2 (21.3ºC)». Πρόσεξε ότι
# το τελευταίο έχει U+00BA (º, masculine ordinal) και όχι U+00B0 (°). Η θερμοκρασία ΔΕΝ
# πετιέται: είναι τεκμήριο για το DA-4 (το δείγμα εξισορροπείται σε θερμοκρασία εργαστηρίου).
TEMP_QUAL = r"(?:\(\s*)?(?P<qt>\d{1,2}(?:[.,]\d{1,2})?)\s*[°ºo0]?\s*C\s*\)?"
VAL = re.compile(
    r"^\s*(?P<cens>[<>])?\s*(?P<num>-?\d+(?:[.,]\d+)?)"
    r"(?:\s*[±+]/?-?\s*(?P<unc>\d+(?:[.,]\d+)?)\s*(?P<pct>%)?)?"
    r"(?:\s*" + TEMP_QUAL + r")?"
    r"\s*$"
)
# Η ίδια θερμοκρασία, όπως τη δίνει το PDF στη στήλη `qualifier`: «(20,2 C) 0» | «21,0 0C»
# | «(17.5°C)» | «21,4 ºC». Το «0» πριν/μετά το C είναι το ° που χάθηκε στην εξαγωγή κειμένου.
PDF_QUAL = re.compile(r"(\d{1,2}(?:[.,]\d{1,2})?)\s*[°ºo0]?\s*C")


def _f(x: str) -> float:
    return float(x.replace(",", "."))


def parse_value(raw) -> dict:
    """→ value | censor+detection_limit | not_detected, μαζί με uncertainty."""
    out = {"value": None, "censor": "", "detection_limit": None,
           "uncertainty": None, "uncertainty_pct": None, "flag": "",
           "measured_at_temp_c": None}
    if raw is None:
        out["flag"] = "empty"
        return out
    if isinstance(raw, (int, float)):
        out["value"] = float(raw)
        return out
    s = str(raw).strip()
    if norm(s) in NOT_DETECTED:
        out["censor"] = "<"
        out["flag"] = "not_detected"   # όριο άγνωστο — ΔΕΝ το εφευρίσκουμε
        return out
    m = VAL.match(s.replace("−", "-"))
    if not m:
        out["flag"] = "unparsed"
        return out
    num = _f(m.group("num"))
    if m.group("unc"):
        unc = _f(m.group("unc"))
        if m.group("pct"):
            out["uncertainty_pct"] = unc
        else:
            out["uncertainty"] = unc
    if m.group("qt"):
        out["measured_at_temp_c"] = _f(m.group("qt"))
    if m.group("cens"):
        out["censor"] = m.group("cens")
        out["detection_limit"] = num
    else:
        out["value"] = num
    return out


def convert(key: str, target: str, unit_raw: str, d: dict) -> str:
    """mg/L → µg/L όπου χρειάζεται. Επιστρέφει τη μονάδα που ίσχυσε."""
    u = norm(unit_raw)
    if target == "µg/L" and u.startswith("mg/"):
        for f in ("value", "detection_limit", "uncertainty"):
            if d[f] is not None:
                d[f] = d[f] * 1000.0
        return "µg/L (από mg/L ×1000)"
    return target


UNIT_IN_NAME = re.compile(r"\(([^)]*)\)\s*$")


def split_unit(param_raw: str) -> tuple[str, str]:
    """'Temperature (°C)' → ('Temperature', '°C'). Η κάθετη διάταξη βάζει τη μονάδα στο όνομα."""
    m = UNIT_IN_NAME.search(param_raw.strip())
    if not m:
        return param_raw, ""
    inner = m.group(1).strip()
    if re.search(r"°|/|%|g\b|units|μοναδ", inner, re.I):
        return param_raw[: m.start()].strip(), inner
    return param_raw, ""


def station_of(sheet: str) -> int | None:
    """Τελευταίος αριθμός του ονόματος φύλλου. 8 φύλλα ⇒ ζεύγη ανά σταθμό."""
    m = re.findall(r"(\d+)", sheet)
    return int(m[-1]) if m else None


# ---------------------------------------------------------------- πλευρά PDF
class PdfSide:
    """Ό,τι ξέρουν οι εκθέσεις: ημερομηνία, σταθμοί, συντεταγμένες, μέθοδοι, τιμές."""

    def __init__(self) -> None:
        # Όλα τα κλειδιά είναι το `file_date` των olth_pdf_*.csv (= `report_date` εδώ).
        self.report_date_of: dict[tuple[int, int], str] = {}   # (year, month) ονόματος → file_date
        self.sampled_at: dict[str, str] = {}                   # file_date → η ημερομηνία της έκθεσης
        self.sampled_at_source: dict[str, str] = {}            # file_date → report_meta | pdf_filename
        self.stations: dict[tuple[str, int], dict] = {}        # (file_date, block) → σταθμός
        self.meas: dict[tuple[str, int], list[dict]] = collections.defaultdict(list)
        self.by_param: dict[tuple[str, int, str], dict] = {}

    @staticmethod
    def load() -> "PdfSide | None":
        missing = [p.name for p in (PDF_META, PDF_STATIONS, PDF_MEAS) if not p.exists()]
        if missing:
            print("ΣΦΑΛΜΑ: λείπουν τα curated CSV των εκθέσεων:", ", ".join(missing),
                  file=sys.stderr)
            print("Τρέξε πρώτα: tools/import/parse_olth_pdfs.py", file=sys.stderr)
            return None
        p = PdfSide()
        for r in csv.DictReader(PDF_META.open(encoding="utf-8")):
            fd = r["file_date"]
            y, m = int(fd[:4]), int(fd[5:7])
            p.report_date_of[(y, m)] = fd
            # Το `sampled_at` του report_meta είναι η τυπωμένη ημερομηνία, ή το όνομα αρχείου
            # ως εφεδρεία όταν η έκθεση δεν τυπώνει καμία (`sampling_date` κενό).
            p.sampled_at[fd] = r["sampled_at"]
            p.sampled_at_source[fd] = "report_meta" if (r.get("sampling_date") or "").strip() \
                else "pdf_filename"
        for r in csv.DictReader(PDF_STATIONS.open(encoding="utf-8")):
            p.stations[(r["file_date"], int(r["block_index"]))] = r
        for r in csv.DictReader(PDF_MEAS.open(encoding="utf-8")):
            if r["source_doc"] != "pdf":
                continue          # το αρχείο κρατά και την πλευρά xlsx για σύγκριση
            k = (r["file_date"], int(r["station"]))
            p.meas[k].append(r)
            p.by_param[(r["file_date"], int(r["station"]), r["parameter"])] = r
        return p


# ---------------------------------------------------------------- ανθρώπινη ανάγνωση
def load_corrections() -> dict[tuple[str, int, str], dict]:
    """(report_date, station, parameter) → η γραμμή του olth_xlsx_corrections.csv. Το αρχείο
    ΠΡΕΠΕΙ να υπάρχει: ένα clone χωρίς αυτό θα ξανάβαζε τις λάθος τιμές σιωπηλά."""
    if not XLSX_CORRECTIONS.exists():
        raise SystemExit(f"ΣΦΑΛΜΑ: λείπει το {XLSX_CORRECTIONS} — οι διορθώσεις P-01 δεν εφαρμόζονται")
    out = {}
    for r in csv.DictReader(XLSX_CORRECTIONS.open(encoding="utf-8")):
        # `report_date` εδώ = ημερομηνία ΟΝΟΜΑΤΟΣ του PDF (ίδιο νόημα με το `report_date` της εξόδου)
        key = (r["report_date"], int(r["station"]), r["parameter"])
        if key in out:
            raise SystemExit(f"ΣΦΑΛΜΑ: διπλή διόρθωση για {key} στο {XLSX_CORRECTIONS.name}")
        out[key] = r
    return out


def load_visual() -> dict[str, dict[int, dict]]:
    """report_date → {xlsx_station → πεδία ταυτότητας/θέσης} από το olth_visual_readback.csv."""
    if not VISUAL_READBACK.exists():
        raise SystemExit(f"ΣΦΑΛΜΑ: λείπει το {VISUAL_READBACK} — η ταύτιση της σάρωσης δεν εφαρμόζεται")
    out: dict[str, dict[int, dict]] = collections.defaultdict(dict)
    for r in csv.DictReader(VISUAL_READBACK.open(encoding="utf-8")):
        out[r["report_date"]][int(r["xlsx_station"])] = r     # report_date = όνομα PDF, όπως πάνω
    return dict(out)


# P-C: η ημερομηνία δειγματοληψίας βγαίνει από την ΕΚΘΕΣΗ, όχι από το όνομα του αρχείου.
def resolve_date(pdf: PdfSide, year: int, month: int) -> tuple[str, str, str]:
    """→ (sampled_at, report_date, sampled_at_source). Κενό report_date αν δεν βρεθεί έκθεση.
    Το (year, month) είναι του ονόματος xlsx και ταιριάζει με το ΟΝΟΜΑ του PDF (`file_date`),
    όχι με την τυπωμένη ημερομηνία: η 2018-12-11 (όνομα) γράφει 12/11/2018 μέσα."""
    rd = pdf.report_date_of.get((year, month))
    if rd is None:   # ±1 μήνας: το 2015 η έκθεση είναι 29/10 και το αρχείο λέει 11
        for dm in (-1, 1):
            rd = pdf.report_date_of.get((year, month + dm))
            if rd:
                break
    if rd is None:
        return f"{year}-{month:02d}", "", "xlsx_filename"
    # Η απόφαση για την ημερομηνία πάρθηκε στο parse_olth_pdfs.py· εδώ μόνο αντιγράφεται.
    # sampled_at_source='pdf_filename' μόνο αν η έκθεση δεν τυπώνει καμία ημερομηνία.
    return pdf.sampled_at[rd], rd, pdf.sampled_at_source[rd]


# ---------------------------------------------------------------- D1: re-key σταθμών
FINGERPRINT = ("temp_c", "ph", "tss_mg_l", "do_mg_l", "do_pct")
MIN_AGREE = 3


def fingerprints(rows: list[dict]) -> dict[int, dict[str, float]]:
    """{station → {param: αριθμητική τιμή}} μόνο για τις παραμέτρους του fingerprint."""
    out: dict[int, dict[str, float]] = collections.defaultdict(dict)
    for r in rows:
        p = r["parameter"] if isinstance(r["parameter"], str) else ""
        if p not in FINGERPRINT:
            continue
        v = r["value"]
        if v in (None, ""):
            continue          # censored / not-detected: δεν ξεχωρίζει σταθμούς
        out[int(r["station"])][p] = round(float(v), 4)
    return dict(out)


def match_blocks(xfp: dict[int, dict], pfp: dict[int, dict]) -> tuple[dict[int, int], dict[int, str]]:
    """
    Ταυτίζει φύλλα xlsx με μπλοκ PDF **από τις τιμές**, όχι από τη σειρά — είναι δύο
    διαφορετικά έγγραφα. Κρατά ΜΟΝΟ αμφίδρομα μοναδικές αντιστοιχίσεις: αν δύο σταθμοί
    έχουν το ίδιο fingerprint, χάνονται μόνο αυτοί οι δύο, όχι όλη η δειγματοληψία.
    """
    cand: dict[int, list[int]] = {}
    for s, fs in xfp.items():
        hits = []
        for b, fb in pfp.items():
            common = [p for p in FINGERPRINT if p in fs and p in fb]
            if len(common) < MIN_AGREE:
                continue
            if all(abs(fs[p] - fb[p]) < 1e-9 for p in common):
                hits.append(b)
        cand[s] = hits
    claimed = collections.Counter(h[0] for h in cand.values() if len(h) == 1)
    matched, why = {}, {}
    for s, hits in cand.items():
        if len(hits) == 1 and claimed[hits[0]] == 1:
            matched[s] = hits[0]
        elif not hits:
            why[s] = "καμία συμβατή στήλη PDF"
        elif len(hits) > 1:
            why[s] = f"ισοπαλία με {len(hits)} μπλοκ PDF"
        else:
            why[s] = "δύο φύλλα διεκδικούν το ίδιο μπλοκ PDF"
    return matched, why


def station_fields(pdf: PdfSide, report_date: str, block: int | None,
                   visual: dict | None = None) -> dict:
    """Τα πεδία ταυτότητας/θέσης. Χωρίς μπλοκ ή χωρίς περιγραφή θέσης → κενά, ποτέ εικασία.
    `visual` = γραμμή του olth_visual_readback.csv: ανθρώπινη ανάγνωση της σάρωσης, με δηλωμένη
    προέλευση — ΔΕΝ είναι εικασία, είναι ταύτιση fingerprint που έγινε με το μάτι."""
    blank = {"station_key": "", "station_label_canonical": "", "lat": "", "lon": "",
             "coord_status": "", "station_key_source": "unmatched"}
    if visual is not None:
        return {"station_key": visual["station_key"],
                "station_label_canonical": visual["station_label_canonical"],
                "lat": visual["lat"], "lon": visual["lon"], "coord_status": visual["coord_status"],
                "station_key_source": "visual_readback"}
    if block is None:
        return blank
    st = pdf.stations.get((report_date, block))
    if st is None:
        return blank
    if not st["station_key"]:
        # 2023–2024: η έκθεση γράφει μόνο «Σημείο Δειγματοληψίας: N», καμία θέση
        return {**blank, "station_key_source": "report_gives_no_location"}
    return {"station_key": st["station_key"],
            "station_label_canonical": st["location_canonical"],
            "lat": st["lat"], "lon": st["lon"], "coord_status": st["coord_status"],
            "station_key_source": "value_fingerprint"}


def num(v, nd: int = 4) -> str:
    return "" if v is None or v == "" else str(round(float(v), nd))


def pdf_row(p: dict, sampled_at: str, station: int, report_date: str, fields: dict) -> dict:
    """Μια γραμμή εξόδου ΑΠΟ ΤΗΝ ΕΚΘΕΣΗ (source_doc='pdf'): η 29/10/2015 (D6) και οι παράμετροι
    που το xlsx παρέλειψε (P-03) περνούν από την ίδια συνάρτηση — μία μορφή, όχι δύο."""
    temp = ""
    if p.get("qualifier"):
        q = PDF_QUAL.search(p["qualifier"])
        temp = num(_f(q.group(1)), 2) if q else ""
    return {
        "sampled_at": sampled_at, "year": int(sampled_at[:4]),
        "month": int(sampled_at[5:7]), "station": station,
        "parameter": p["parameter"], "unit": p["unit"],
        "value": p["value"], "censor": p["censor"],
        "detection_limit": p["detection_limit"],
        "uncertainty": p["uncertainty"], "uncertainty_pct": p["uncertainty_pct"],
        "flag": p["flag"],
        "parameter_raw": p["parameter_raw"], "method": p["method"],
        "location": "",     # η ονομασία θέσης μένει στο station_label_canonical
        "sampling_date_reported": p["sampling_date_reported"],
        "source_file": p["source_file"],
        "report_date": report_date, "sampled_at_source": "report_meta",
        "measured_at_temp_c": temp,
        "measured_at_temp_c_source": "pdf_report" if temp else "",
        "method_source": "pdf" if p["method"] else "",
        "source_doc": "pdf",
        **fields,
    }


def main() -> int:
    pdf = PdfSide.load()
    if pdf is None:
        return 1
    corrections = load_corrections()
    visual = load_visual()
    corrections_used: set = set()
    censor_from_pdf: list[str] = []
    value_conflicts: list[str] = []
    added_from_pdf: collections.Counter = collections.Counter()

    files = sorted(RAW.glob("seameasures_????_??.xlsx"))
    if not files:
        print(f"Δεν βρέθηκαν seameasures_*.xlsx στο {RAW}", file=sys.stderr)
        return 1

    rows: list[dict] = []
    unmatched_dates: list[str] = []
    unknown_params: set[str] = set()
    unparsed: list[str] = []
    empty_files: list[tuple[str, str]] = []
    method_fixed: collections.Counter = collections.Counter()
    method_filled = 0
    match_report: list[str] = []
    seen_report_dates: set[str] = set()
    META = {"location": "location", "τοποθεσια": "location",
            "sampling date": "sampling_date", "ημερομηνια δειγματοληψιας": "sampling_date",
            "certificate number": "certificate", "analysis date": "analysis_date"}

    for f in files:
        year, month = (int(x) for x in f.stem.split("_")[1:3])
        sampled_at, report_date, date_source = resolve_date(pdf, year, month)
        if not report_date:
            unmatched_dates.append(f.name)
        seen_report_dates.add(report_date)

        wb = openpyxl.load_workbook(f, data_only=True)
        if all(wb[sn].max_row <= 1 and wb[sn].max_column <= 1 for sn in wb.sheetnames):
            empty_files.append((f.name, report_date))
            continue
        n_sheets = len(wb.sheetnames)
        batch: list[dict] = []
        for sheet in wb.sheetnames:
            idx = station_of(sheet)
            if idx is None:
                continue
            station = (idx + 1) // 2 if n_sheets >= 8 else idx
            ws = wb[sheet]
            sheet_meta: dict[str, str] = {}
            # πρώτο πέρασμα: μαζεύουμε metadata (τα αγγλικά αρχεία του 2014 τα έχουν εδώ)
            for r in ws.iter_rows(min_row=2, values_only=True):
                c0 = r[0] if r and len(r) > 0 else None
                if c0 is None:
                    continue
                k = META.get(norm(c0))
                if k:
                    for i in ((1, 2, 3) if ws.max_column <= 2 else (2, 1, 3)):
                        v = r[i] if len(r) > i else None
                        if v not in (None, ""):
                            sheet_meta[k] = str(v).strip()
                            break
            for r in ws.iter_rows(min_row=2, values_only=True):
                cell = lambda i: r[i] if r is not None and len(r) > i else None
                if cell(0) is None:
                    continue
                vertical = ws.max_column <= 2
                if vertical:
                    praw, method, vraw = cell(0), None, cell(1)
                    praw, uraw = split_unit(str(praw))
                else:
                    praw, method, vraw, uraw = (cell(0), cell(1), cell(2), cell(3))
                if norm(praw) in ("parameter", "παραμετρος"):
                    continue
                if norm(praw) in META:
                    continue
                key, target = canonical(str(praw), str(uraw or ""))
                if key is None:
                    unknown_params.add(str(praw).strip()[:60])
                    continue
                d = parse_value(vraw)
                if d["flag"] in ("empty", "unparsed") and d["value"] is None and not d["censor"]:
                    if d["flag"] == "unparsed":
                        unparsed.append(f"{f.name} · {key} · {vraw!r}")
                    continue
                unit_used = convert(key, target, str(uraw or ""), d)
                batch.append({
                    "sampled_at": sampled_at, "year": int(sampled_at[:4]),
                    "month": int(sampled_at[5:7]), "station": station,
                    "parameter": key, "unit": unit_used,
                    "value": "" if d["value"] is None else round(d["value"], 4),
                    "censor": d["censor"],
                    "detection_limit": num(d["detection_limit"]),
                    "uncertainty": "" if d["uncertainty"] is None else d["uncertainty"],
                    "uncertainty_pct": "" if d["uncertainty_pct"] is None else d["uncertainty_pct"],
                    "flag": d["flag"],
                    "parameter_raw": str(praw).strip(),
                    "method": str(method).strip() if method else "",
                    "location": sheet_meta.get("location", ""),
                    "sampling_date_reported": sheet_meta.get("sampling_date", ""),
                    "source_file": f.name,
                    "report_date": report_date,
                    "sampled_at_source": date_source,
                    "measured_at_temp_c": num(d["measured_at_temp_c"], 2),
                    "measured_at_temp_c_source": "xlsx_value" if d["measured_at_temp_c"] is not None else "",
                    "method_source": "xlsx" if method else "",
                    "source_doc": "xlsx",
                })

        # --- D1: ποιο φύλλο είναι ποιος σταθμός; απάντηση από τις ΤΙΜΕΣ, όχι από τη σειρά
        xfp = fingerprints(batch)
        pfp = fingerprints([{"station": b, "parameter": r["parameter"], "value": r["value"]}
                            for (rd, b), rl in pdf.meas.items() if rd == report_date for r in rl])
        vis = visual.get(report_date, {})
        if pfp:
            matched, why = match_blocks(xfp, pfp)
            perm = ("καμία αντιστοίχιση" if not matched else
                    "φύλλο=μπλοκ" if all(s == b for s, b in matched.items()) else
                    "ΜΕΤΑΘΕΣΗ " + " ".join(f"{s}→{b}" for s, b in sorted(matched.items())))
        elif vis:
            # Σάρωση χωρίς text layer: το fingerprint έγινε ΜΕ ΤΟ ΜΑΤΙ (olth_visual_readback.csv).
            matched = {s: int(v["pdf_block"]) for s, v in vis.items()}
            why = {s: "χωρίς οπτική ανάγνωση" for s in xfp if s not in matched}
            perm = "ΟΠΤΙΚΗ ΑΝΑΓΝΩΣΗ " + " ".join(f"{s}→{b}" for s, b in sorted(matched.items()))
        else:
            matched, why, perm = {}, {s: "καμία έκθεση PDF" for s in xfp}, "καμία αντιστοίχιση"
        match_report.append(f"  {sampled_at}  {f.name:26} ταυτίστηκαν {len(matched)}/{len(xfp)}"
                            f"  [{perm}]"
                            + ("" if not why else "  ⚠ " + "; ".join(
                                f"σταθμός {s}: {r}" for s, r in sorted(why.items()))))

        for row in batch:
            block = matched.get(row["station"])
            row.update(station_fields(pdf, report_date, block, vis.get(row["station"])))
            # --- P-01: διόρθωση μεταγραφής, επαληθευμένη με το μάτι πάνω στην έκθεση
            ck = (report_date, row["station"], row["parameter"])
            c = corrections.get(ck)
            if c is not None:
                corrections_used.add(ck)
                row["value"] = "" if c["value"] == "" else round(float(c["value"]), 4)
                row["censor"] = c["censor"]
                row["detection_limit"] = num(c["detection_limit"]) if c["detection_limit"] else ""
                row["uncertainty_pct"] = float(c["uncertainty_pct"]) if c["uncertainty_pct"] else ""
                row["flag"] = "xlsx_transcription_corrected_from_pdf"
                row["source_file"] = f"thermaikos_{report_date.replace('-', '')}.pdf"
                row["source_doc"] = "pdf_visual"
            # --- D5 (P-D): η μέθοδος ανήκει στην έκθεση. Το xlsx του 2014-06 έγραψε τη μέθοδο
            # του οξυγόνου στη θερμοκρασία, και τα xlsx του 2014-11/2015-05 δεν έγραψαν καμία.
            p = pdf.by_param.get((report_date, block, row["parameter"])) if block else None
            if p and p["method"]:
                if not row["method"]:
                    method_filled += 1
                elif p["method"] != row["method"]:
                    method_fixed[(row["sampled_at"], row["parameter"],
                                  row["method"], p["method"])] += 1
                row["method"] = p["method"]
                row["method_source"] = "pdf"
            # --- D3: η θερμοκρασία μέτρησης του pH που το xlsx δεν μετέγραψε (2019–2021)
            if p and not row["measured_at_temp_c"] and p.get("qualifier"):
                q = PDF_QUAL.search(p["qualifier"])
                if q:
                    row["measured_at_temp_c"] = num(_f(q.group(1)), 2)
                    row["measured_at_temp_c_source"] = "pdf_report"
            # --- P-02: η έκθεση γράφει «<X», το xlsx «X» — χάθηκε το «<» στη μεταγραφή. Το PDF
            # κερδίζει ΜΟΝΟ σε αυτή την ακριβή μορφή· κάθε άλλη διαφωνία τυπώνεται, δεν διορθώνεται.
            if p and c is None:
                pv, pc, pdl = p["value"], p["censor"], p["detection_limit"]
                xv, xc = row["value"], row["censor"]
                if pc == "<" and not xc and xv != "" and pdl != "" and abs(float(xv) - float(pdl)) < 1e-9:
                    row.update(value="", censor="<", detection_limit=num(float(pdl)),
                               flag="censor_from_pdf", source_doc="pdf",
                               source_file=p["source_file"])
                    censor_from_pdf.append(f"{sampled_at} σταθμός {row['station']} {row['parameter']}: "
                                           f"xlsx «{xv}» → έκθεση «<{float(pdl):g}»")
                elif (pc != xc) or (pv != "" and xv != "" and abs(float(pv) - float(xv)) > 1e-9):
                    value_conflicts.append(f"{sampled_at} σταθμός {row['station']} {row['parameter']}: "
                                           f"xlsx {xc}{xv} ≠ έκθεση {pc}{pv}")
        # --- P-03: παράμετροι που η έκθεση δίνει και το xlsx παρέλειψε — ΜΟΝΟ για σταθμό που
        # ταυτίστηκε (η ταυτότητα του μπλοκ πρέπει να είναι γνωστή για να μπει η τιμή στη σειρά του).
        for s, block in sorted(matched.items()):
            have = {r["parameter"] for r in batch if r["station"] == s}
            fields = station_fields(pdf, report_date, block, vis.get(s))
            for p in pdf.meas.get((report_date, block), []):
                if p["parameter"] in have:
                    continue
                batch.append(pdf_row(p, sampled_at, s, report_date, fields))
                added_from_pdf[(sampled_at, p["parameter"])] += 1
        rows.extend(batch)

    # --- D6 (P-E): δειγματοληψία που υπάρχει ΜΟΝΟ στην έκθεση. Το seameasures_2015_11.xlsx
    # είναι κενό στην πηγή· η 29/10/2015 σώθηκε στο thermaikos_20151029.pdf. Δεν αντιγράφονται
    # γραμμές με το χέρι: περνούν από εδώ, σημασμένες source_doc='pdf'.
    recovered: list[str] = []
    for name, report_date in empty_files:
        if not report_date or not any(rd == report_date for rd, _ in pdf.meas):
            continue
        sampled_at = pdf.sampled_at.get(report_date) or report_date
        n0 = len(rows)
        src_pdf = next(p["source_file"] for rd, b in pdf.meas if rd == report_date
                       for p in pdf.meas[(rd, b)])
        for block in sorted(b for rd, b in pdf.meas if rd == report_date):
            fields = station_fields(pdf, report_date, block)
            if fields["station_key"]:
                fields["station_key_source"] = "pdf_block_index"
            for p in pdf.meas[(report_date, block)]:
                rows.append(pdf_row(p, sampled_at, block, report_date, fields))
        recovered.append(f"{name} (κενό) → {sampled_at} από {src_pdf}: "
                         f"{len(rows) - n0} γραμμές")

    unused = set(corrections) - corrections_used
    if unused:
        # Διόρθωση που δεν βρήκε γραμμή = το xlsx άλλαξε ή η διόρθωση είναι λάθος. Και στις δύο
        # περιπτώσεις πρέπει να το δει άνθρωπος — δεν περνά σιωπηλά.
        print("ΣΦΑΛΜΑ: διορθώσεις που δεν εφαρμόστηκαν σε καμία γραμμή:", sorted(unused), file=sys.stderr)
        return 1

    # Σταθερή σειρά ⇒ idempotent ανεξάρτητα από τη σειρά ανάγνωσης· η σειρά των παραμέτρων
    # μέσα σε κάθε σταθμό μένει η σειρά της έκθεσης (η ταξινόμηση είναι stable).
    rows.sort(key=lambda r: (r["sampled_at"], r["station"]))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)

    camps = sorted({r["sampled_at"] for r in rows})
    keyed = sum(1 for r in rows if r["station_key"])
    coords = sum(1 for r in rows if r["lat"])
    print(f"{len(rows)} γραμμές · {len(files)} αρχεία · {len(camps)} δειγματοληψίες")
    print(f"εύρος: {camps[0]} → {camps[-1]}")
    print(f"παράμετροι: {len({r['parameter'] for r in rows})}")
    print(f"με station_key: {keyed}/{len(rows)} · με συντεταγμένες: {coords}/{len(rows)}")
    print(f"με measured_at_temp_c: {sum(1 for r in rows if r['measured_at_temp_c'])}")
    print("\nD1 — ταύτιση φύλλων xlsx ↔ μπλοκ έκθεσης (από τις τιμές):")
    for line in match_report:
        print(line)
    ks = collections.Counter(r["station_key_source"] for r in rows)
    print("  station_key_source:", ", ".join(f"{k}={v}" for k, v in sorted(ks.items())))
    print("  σταθμοί:", ", ".join(
        f"{k}={v}" for k, v in sorted(collections.Counter(
            r["station_key"] for r in rows if r["station_key"]).items())))
    if recovered:
        print("\nD6 — δειγματοληψίες που ανακτήθηκαν από την έκθεση (κενό xlsx):")
        for line in recovered:
            print("  ", line)
    print(f"\nP-01 — διορθώσεις μεταγραφής xlsx→έκθεση (olth_xlsx_corrections.csv): "
          f"{len(corrections_used)} γραμμές, ανά δειγματοληψία "
          + ", ".join(f"{d}={n}" for d, n in sorted(collections.Counter(k[0] for k in corrections_used).items())))
    print(f"P-02 — «<» που το xlsx έχασε και η έκθεση κρατά: {len(censor_from_pdf)}")
    for line in censor_from_pdf:
        print("   ", line)
    print(f"P-03 — παράμετροι που η έκθεση δίνει και το xlsx παρέλειψε: {sum(added_from_pdf.values())} γραμμές")
    for (d, par), n in sorted(added_from_pdf.items()):
        print(f"    {d} {par}: {n}")
    if value_conflicts:
        print(f"⚠ ΣΥΓΚΡΟΥΣΕΙΣ xlsx ≠ έκθεση που ΔΕΝ διορθώθηκαν ({len(value_conflicts)}) — χρειάζονται άνθρωπο:")
        for line in value_conflicts:
            print("   ", line)
    else:
        print("✓ καμία άλλη διαφωνία τιμής xlsx ≠ έκθεση: 0")
    n_vis = sum(1 for r in rows if r["station_key_source"] == "visual_readback")
    if n_vis:
        print(f"P-04 — station_key από οπτική ανάγνωση της σάρωσης (olth_visual_readback.csv): {n_vis} γραμμές")
    if method_fixed:
        print("\nD5 — μέθοδοι που η έκθεση δίνει ΔΙΑΦΟΡΕΤΙΚΕΣ από το xlsx:")
        for (d, p, old, new), n in sorted(method_fixed.items()):
            print(f"   {n}x {d} {p}: xlsx «{old}» → έκθεση «{new}»")
    if method_filled:
        print(f"   + {method_filled} γραμμές χωρίς μέθοδο στο xlsx πήραν τη μέθοδο της έκθεσης")
    n_pdf_meth = sum(1 for r in rows if r["method_source"] == "pdf")
    print(f"   method_source=pdf σε {n_pdf_meth} γραμμές· από αυτές διαφέρουν από το xlsx "
          f"μόνο οι {sum(method_fixed.values()) + method_filled} παραπάνω — οι υπόλοιπες συμφωνούν")
    dates_changed = sorted({(r["report_date"], r["sampled_at"]) for r in rows
                            if r["report_date"] and r["report_date"] != r["sampled_at"]})
    if dates_changed:
        print("\nD4 — ημερομηνία από την έκθεση, όχι από το όνομα αρχείου:")
        for rd, sa in dates_changed:
            print(f"   {rd} (όνομα αρχείου) → {sa} (έκθεση)")
    if empty_files:
        print("\n⚠ κενά αρχεία στην πηγή (δεν περιέχουν δεδομένα):",
              ", ".join(n for n, _ in empty_files))
    if unmatched_dates:
        print("⚠ χωρίς έκθεση PDF (ημερομηνία μόνο μήνας):", ", ".join(unmatched_dates))
    if unparsed:
        print(f"⚠ τιμές που ΔΕΝ αναγνωρίστηκαν ({len(unparsed)}):")
        for u in unparsed:
            print("   ", u)
    else:
        print("\n✓ καμία τιμή δεν έμεινε αδιάβαστη (flag=unparsed): 0")
    if unknown_params:
        print("⚠ άγνωστες παράμετροι (αγνοήθηκαν):")
        for p in sorted(unknown_params):
            print("   ", p)
    else:
        print("✓ καμία άγνωστη παράμετρος: 0")
    print("→", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
