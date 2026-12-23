#!/usr/bin/env python3
"""
Εισάγει τις μηνιαίες εκθέσεις PM10 / PM2.5 του λιμανιού Θεσσαλονίκης σε ένα tidy CSV.

Πηγή: Thessaloniki Data Space — «Μετρήσεις PM10 & PM2.5 στην ατμόσφαιρα» (CC BY-SA 4.0).

ΠΡΟΣΟΧΗ ΣΤΗΝ ΠΡΟΕΛΕΥΣΗ: το docs/70 §1 χρεώνει τη σειρά στον «Δήμο Θεσσαλονίκης». Τα ίδια τα
PDF λένε άλλο: **ΟΛΘ ΑΕ, «Λιμάνι Θεσσαλονίκης Πύλη 10Α»** — ο ίδιος φορέας με τις εργαστηριακές
μετρήσεις νερού, στην προκυμαία. Δεν είναι σειρά «της πόλης» αλλά **του λιμανιού**.

ΓΙΑΤΙ ΔΙΑΒΑΖΕΙ ΚΑΙ ΤΑ PDF ΚΑΙ ΤΑ XLSX:
  Τα 10 PDF είναι **γνήσιο υπερσύνολο** των 9 xlsx: +547 ημέρες (Φεβ 2014 πραγματικός,
  Οκτ 2017, Μαρ–Δεκ 2023, Ιαν–Ιουν 2024). Σε 2.708 κοινές ημέρες συμφωνούν **100,00 %** —
  αυτό είναι που δικαιολογεί την εμπιστοσύνη στις PDF-only ημέρες. Τα xlsx κρατιούνται γιατί
  φέρουν τις σημαίες `Valid` που τα PDF του 2020+ ΔΕΝ έχουν.

ΤΡΙΑ ΕΛΑΤΤΩΜΑΤΑ ΤΗΣ ΠΗΓΗΣ ΠΟΥ ΒΡΕΘΗΚΑΝ ΚΑΙ ΔΕΝ ΣΙΩΠΟΥΝ (docs/80 §6.2):
  1. `data_pm_2014.xlsx : PM-2014-02` δεν είναι Φεβρουάριος. Είναι ο **Δεκέμβριος 2014 επί 10**
     (χαμένη υποδιαστολή), 31/31 ημέρες ταιριάζουν ακριβώς — τιμές έως 1985 µg/m³. Το φύλλο
     **απορρίπτεται**· ο πραγματικός Φεβρουάριος υπάρχει μόνο στο PDF.
  2. Ο **Μάιος 2014 είναι πανομοιότυπος με τον Μάρτιο 2014** και στα δύο αρχεία (31/31 ημέρες).
     Σφάλμα ανάντη· δεν ξέρουμε ποιος μήνας είναι ο αυθεντικός. Και οι δύο μένουν με
     `flag=duplicate_month_pair`, `qc=suspect`, και **εξαιρούνται από κάθε άθροισμα**.
  3. `SERVICE` = όργανο εκτός λειτουργίας. Δεν είναι μηδέν — τιμή κενή, `flag=service`.

ΑΛΛΑΓΗ ΜΕΘΟΔΟΥ — ΤΟ ΣΗΜΑΝΤΙΚΟΤΕΡΟ ΓΙΑ ΚΑΘΕ ΤΑΣΗ:
  2014–2019  βαρυμετρική αναφοράς ΕΝ 12341 (PM10) / ΕΝ 14907 (PM2.5)
  2020–2023-09  οπτικός αναλυτής GRIMM 180+
  2023-10→     GRIMM EDM 280
  **Καμία δήλωση ισοδυναμίας** (EN 16450 / συντελεστής διόρθωσης) δεν υπάρχει σε κανένα από τα
  11 PDF — ελέγχθηκε. Άρα οι τρεις εποχές ΔΕΝ θεωρούνται συγκρίσιμες· κάθε σύγκριση ετών
  σπάει στα όρια μεθόδου.

ΜΟΝΑΔΕΣ: canonical µg/m³. Τα φύλλα Μαρ–Ιουλ 2014 λένε `μgr/Nm3` (κανονικοποιημένο κυβικό) αντί
`μgr/m3`. **Δεν μετατρέπεται** — δεν έχουμε T/P (docs/80 §6.3)· η διαφορά μένει στο `unit_raw`.

ΕΞΑΡΤΗΣΗ: `pdftotext` (poppler) στο PATH. Η έκδοση τυπώνεται· η byte-για-byte idempotency του
§6.1 ισχύει ανά μηχανή με σταθερή έκδοση poppler.

ΔΕΝ ΓΡΑΦΕΙ στο `build_observations.py` (άλλος ιδιοκτήτης). Το σχήμα που θα χρειαζόταν ένα
`from_air_pm()` είναι: source='air_pm_olth', observation_class='air', region='port',
station_id='olth-pm-gate10a', lat/lon **κενά** (δεν δίνονται πουθενά στην πηγή),
parameter ∈ {pm10_ug_m3, pm25_ug_m3}, time_precision='day'. Αν μια ΑΤΜΟΣΦΑΙΡΙΚΗ μέτρηση
ανήκει σε έναν ΘΑΛΑΣΣΙΟ πίνακα observations είναι απόφαση του ιδιοκτήτη εκείνου του αρχείου.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import re
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "air-pm"
OUT = ROOT / "data" / "curated" / "air_pm_measurements.csv"

STATION_ID = "olth-pm-gate10a"
STATION_LABEL = "Λιμάνι Θεσσαλονίκης, Πύλη 10Α (ΟΛΘ ΑΕ)"
LICENCE = "CC BY-SA 4.0"
RETRIEVED_AT = "2026-09-04"          # από data/raw/MANIFEST.csv
UNIT = "µg/m³"

# Φύλλο xlsx που αποδείχθηκε κατεστραμμένο (Δεκέμβριος ×10) — δεν μπαίνει ποτέ στο curated.
REJECT_SHEETS = {("data_pm_2014.xlsx", "PM-2014-02")}

# Οι δύο μήνες του 2014 με πανομοιότυπες τιμές — κανείς δεν ξέρει ποιος είναι ο αυθεντικός.
DUP_MONTHS = {(2014, 3), (2014, 5)}

DATE_ROW = re.compile(r"^(\d{1,2})[-/](\d{1,2})[-/](\d{2,4})$")
ANALYSER = re.compile(r"Αναλυτής\s*:\s*(\S.*?)\s*$")
# «Διάρκεια: 23 ημέρες, (8 ημέρες service)» — η δηλωμένη διάρκεια μετρά ΜΟΝΟ τις ημέρες που
# μέτρησε το όργανο· το μπλοκ όμως τυπώνει και τις ημέρες service. Ο έλεγχος αθροίζει τα δύο.
DURATION = re.compile(r"Διάρκεια\s*:?\s*(\d+)\s*(?:ημέρες|ημέρα|days)")
DURATION_SVC = re.compile(r"\((\d+)\s*(?:ημέρες|ημέρα)\s*service\)", re.I)
DURATION_A = re.compile(r"^\s*(\d+)\s+days\s*$")
MISSING = {"-", "--", "—", "–"}
SERVICE = {"service"}
# Οι στήλες «οριακή τιμή» είναι ρυθμιστικές σταθερές, όχι μετρήσεις: PM10 50 µg/m³ πάντα·
# PM2.5 25 έως το 2022 και 20 από το 2023 (νέος στόχος). Αναγνωρίζονται ώστε να ΜΗΝ
# διαβαστούν ως τιμή — αν εμφανιστεί άλλο νούμερο εκεί, η γραμμή πάει σε unparsed.
LIMIT_PM10 = {"50"}
LIMIT_PM25 = {"25", "20"}

PARAMS = (("pm10_ug_m3", "PM10"), ("pm25_ug_m3", "PM2.5"))


# ---------------------------------------------------------------- βοηθητικά

def to_date(d: int, m: int, y: int) -> dt.date | None:
    if y < 100:
        y += 2000
    try:
        return dt.date(y, m, d)
    except ValueError:
        return None


def num(s: str) -> float | None:
    try:
        return float(s.replace(",", "."))
    except ValueError:
        return None


def fmt(v) -> str:
    """Σταθερή αναπαράσταση — η idempotency του §6.1 είναι byte-για-byte."""
    if v is None or v == "":
        return ""
    return f"{round(float(v), 3):g}"


# ---------------------------------------------------------------- PDF

def pdf_text(path: Path) -> str:
    r = subprocess.run(["pdftotext", "-layout", str(path), "-"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"pdftotext απέτυχε στο {path.name}: {r.stderr.strip()}")
    return r.stdout


def parse_pdf(path: Path, text: str) -> tuple[dict, list, list]:
    """→ {date: {'pm10':(v,flag), 'pm25':(v,flag), 'method':str}}, unparsed, block_warnings."""
    rows: dict[dt.date, dict] = {}
    unparsed: list[str] = []
    warn: list[str] = []
    analyser = ""
    standards = "ΕΝ 12341 (PM10) / ΕΝ 14907 (PM2.5)" if (
        "12341" in text and "14907" in text) else ""
    declared: int | None = None
    seen_in_block = 0

    declared_svc = 0

    def close_block():
        nonlocal declared, seen_in_block, declared_svc
        if declared is not None and seen_in_block and seen_in_block != declared + declared_svc:
            warn.append(f"{path.name}: μπλοκ δηλώνει {declared}+{declared_svc} ημέρες, "
                        f"διαβάστηκαν {seen_in_block}")
        declared, seen_in_block, declared_svc = None, 0, 0

    for line in text.splitlines():
        t = line.split()
        if not t:
            continue
        m = ANALYSER.search(line)
        if m:
            analyser = m.group(1)
        m = DURATION.search(line) or DURATION_A.match(line)
        if m:
            close_block()
            declared = int(m.group(1))
            s = DURATION_SVC.search(line)
            declared_svc = int(s.group(1)) if s else 0
            continue
        m = DATE_ROW.match(t[0])
        if not m:
            continue
        date = to_date(*(int(x) for x in m.groups()))
        if date is None:
            unparsed.append(f"{path.name}: άκυρη ημερομηνία :: {line.strip()}")
            continue
        rest = t[1:]
        flags = [i for i, x in enumerate(rest) if x.lower() in ("yes", "no")]
        if len(flags) == 2:                       # 2014–2019: τιμή [όριο] yes/no ×2
            a, b = rest[:flags[0]], rest[flags[0] + 1:flags[1]]
            f10, f25 = rest[flags[0]].lower(), rest[flags[1]].lower()
        elif len(flags) == 1:                     # 2016-11/12: λείπει η δεύτερη σημαία
            a, b = rest[:flags[0]], rest[flags[0] + 1:]
            f10, f25 = rest[flags[0]].lower(), ""
        elif not flags and len(rest) in (2, 4):   # 2020–2024: χωρίς σημαίες
            a, b = (rest[:1], rest[1:2]) if len(rest) == 2 else (rest[:2], rest[2:])
            f10 = f25 = ""
        else:
            unparsed.append(f"{path.name}: άγνωστη διάταξη :: {line.strip()}")
            continue

        def cell(toks, limits):
            if len(toks) == 2:
                if toks[1] not in limits:
                    return None, "limit"        # δεν είναι η στήλη ορίου → μη αναγνωρίσιμο
                toks = toks[:1]
            if len(toks) != 1:
                return None, "shape"
            s = toks[0]
            if s in MISSING:
                return ("", ""), ""
            if s.lower() in SERVICE:
                return ("", "service"), ""
            v = num(s)
            if v is None:
                return None, "num"
            return (v, ""), ""

        c10, e1 = cell(a, LIMIT_PM10)
        c25, e2 = cell(b, LIMIT_PM25)
        if e1 or e2:
            unparsed.append(f"{path.name}: μη αναγνωρίσιμη τιμή ({e1 or e2}) :: {line.strip()}")
            continue
        if date in rows:
            unparsed.append(f"{path.name}: διπλή ημερομηνία {date} :: {line.strip()}")
            continue
        rows[date] = {"pm10": c10, "pm25": c25, "f10": f10, "f25": f25,
                      "method": analyser or standards}
        seen_in_block += 1
    close_block()
    return rows, unparsed, warn


# ---------------------------------------------------------------- XLSX

def parse_xlsx(path: Path) -> tuple[dict, list, Counter]:
    """→ {date: {...}}, notes, μετρητής μονάδων που δηλώθηκαν στην κεφαλίδα."""
    wb = openpyxl.load_workbook(path, data_only=True)
    out: dict[dt.date, dict] = {}
    notes: list[str] = []
    units = Counter()
    for sn in wb.sheetnames:
        if (path.name, sn) in REJECT_SHEETS:
            notes.append(f"{path.name}:{sn} ΑΠΟΡΡΙΦΘΗΚΕ (= Δεκέμβριος ×10, χαμένη υποδιαστολή)")
            continue
        ws = wb[sn]
        head = [str(c) if c is not None else "" for c in
                next(ws.iter_rows(max_row=1, values_only=True))]
        u10 = re.search(r"\(([^)]*)\)", head[1]).group(1) if len(head) > 1 and "(" in head[1] else ""
        u25 = re.search(r"\(([^)]*)\)", head[3]).group(1) if len(head) > 3 and "(" in head[3] else ""
        for r in ws.iter_rows(min_row=2, values_only=True):
            if r[0] is None:
                continue
            c = r[0]
            if isinstance(c, dt.datetime):
                date = c.date()
            elif isinstance(c, dt.date):
                date = c
            else:
                m = DATE_ROW.match(str(c).strip())
                if not m:
                    notes.append(f"{path.name}:{sn} άγνωστη ημερομηνία :: {c!r}")
                    continue
                date = to_date(*(int(x) for x in m.groups()))
                if date is None:
                    notes.append(f"{path.name}:{sn} άκυρη ημερομηνία :: {c!r}")
                    continue

            def cell(x):
                s = "" if x is None else str(x).strip()
                if s in MISSING or s == "":
                    return ("", "")
                if s.lower() in SERVICE:
                    return ("", "service")
                v = num(s)
                if v is None:
                    notes.append(f"{path.name}:{sn} μη αναγνωρίσιμη τιμή :: {s!r}")
                    return (None, "")
                return (v, "")

            dur = str(r[5]).strip() if len(r) > 5 and r[5] is not None else ""
            if dur and dur.lower() not in ("24 hours", "24ωρη"):
                notes.append(f"{path.name}:{sn} απροσδόκητη διάρκεια :: {dur!r}")
            units[u10] += 1
            units[u25] += 1
            if date in out:
                notes.append(f"{path.name}:{sn} διπλή ημερομηνία {date}")
                continue
            out[date] = {
                "pm10": cell(r[1]), "pm25": cell(r[3]),
                "f10": str(r[2]).strip().lower() if len(r) > 2 and r[2] else "",
                "f25": str(r[4]).strip().lower() if len(r) > 4 and r[4] else "",
                "u10": u10, "u25": u25, "sheet": sn,
            }
    return out, notes, units


# ---------------------------------------------------------------- qc

def qc_of(param: str, value, valid: str, flag: str, other) -> tuple[str, str]:
    """→ (qc, flag). Δεν αλλάζει ποτέ την τιμή — μόνο τον χαρακτηρισμό της (docs/80 §6.3)."""
    if value == "" or value is None:
        return "unknown", flag or "missing"
    v = float(value)
    if v < 0:
        return "suspect", flag or "negative"
    if param == "pm25_ug_m3" and other not in ("", None) and v > float(other) + 1e-9:
        # Το PM2.5 είναι υποσύνολο του PM10 — δεν γίνεται να το ξεπερνά.
        return "suspect", flag or "pm25_gt_pm10"
    if valid == "no":
        return "suspect", flag
    return "ok", flag


# ---------------------------------------------------------------- main

def main() -> int:
    if not shutil.which("pdftotext"):
        print("Λείπει το pdftotext (poppler). brew install poppler", file=sys.stderr)
        return 2
    ver = subprocess.run(["pdftotext", "-v"], capture_output=True, text=True)
    ver = (ver.stdout + ver.stderr).splitlines()[0].strip()

    pdfs = sorted(RAW.glob("*.pdf"))
    xlsxs = sorted(RAW.glob("*.xlsx"))
    if not pdfs and not xlsxs:
        print(f"Δεν βρέθηκαν αρχεία στο {RAW}", file=sys.stderr)
        return 1

    # --- αφαίρεση διπλότυπων λήψεων με sha256, όχι με το όνομα αρχείου
    by_hash: dict[str, Path] = {}
    deduped: list[str] = []
    for p in sorted(pdfs, key=lambda q: (len(q.name), q.name)):   # κρατά το κανονικό όνομα
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        if h in by_hash:
            deduped.append(f"{p.name} == {by_hash[h].name}")
        else:
            by_hash[h] = p
    pdfs = sorted(by_hash.values())

    unparsed: list[str] = []
    warns: list[str] = []
    pdf_rows: dict[dt.date, dict] = {}
    pdf_src: dict[dt.date, str] = {}
    for p in pdfs:
        rows, u, w = parse_pdf(p, pdf_text(p))
        unparsed += u
        warns += w
        for d, v in rows.items():
            if d in pdf_rows:
                unparsed.append(f"{p.name}: ημερομηνία {d} υπάρχει ήδη από {pdf_src[d]}")
                continue
            pdf_rows[d] = v
            pdf_src[d] = p.name

    xl_rows: dict[dt.date, dict] = {}
    xl_src: dict[dt.date, str] = {}
    unit_counts = Counter()
    for p in xlsxs:
        rows, notes, units = parse_xlsx(p)
        unparsed += notes
        unit_counts += units
        for d, v in rows.items():
            if d in xl_rows:
                unparsed.append(f"{p.name}: ημερομηνία {d} υπάρχει ήδη από {xl_src[d]}")
                continue
            xl_rows[d] = v
            xl_src[d] = p.name

    # --- διασταύρωση: η μόνη απόδειξη ότι οι PDF-only ημέρες είναι αξιόπιστες
    cmp_n = agree = 0
    disagree: list[str] = []
    for d in sorted(set(pdf_rows) & set(xl_rows)):
        a, b = pdf_rows[d], xl_rows[d]
        ok = True
        for k in ("pm10", "pm25"):
            x, y = a[k][0], b[k][0]
            if (x == "") != (y == ""):
                ok = False
            elif x != "" and abs(float(x) - float(y)) > 0.051:
                ok = False
        cmp_n += 1
        if ok:
            agree += 1
        else:
            disagree.append(f"{d}: pdf={a['pm10'][0]}/{a['pm25'][0]} xlsx={b['pm10'][0]}/{b['pm25'][0]}")

    # --- συγχώνευση: PDF η κύρια πηγή τιμών, xlsx οι σημαίες Valid όπου λείπουν
    out_rows: list[dict] = []
    for d in sorted(set(pdf_rows) | set(xl_rows)):
        p, x = pdf_rows.get(d), xl_rows.get(d)
        origin = "pdf+xlsx" if p and x else ("pdf" if p else "xlsx")
        src_pdf = pdf_src.get(d, "")
        src_xlsx = xl_src.get(d, "")
        sheet = x["sheet"] if x else ""
        method = p["method"] if p else ""
        vals = {}
        for key, pref in (("pm10", "10"), ("pm25", "25")):
            v, fl = (p[key] if p else x[key])
            valid = (p[f"f{pref}"] if p and p[f"f{pref}"] else (x[f"f{pref}"] if x else ""))
            uraw = (x[f"u{pref}"] if x else "")
            vals[key] = (v, fl, valid, uraw)
        for (canon, raw), key in zip(PARAMS, ("pm10", "pm25")):
            v, fl, valid, uraw = vals[key]
            if (d.year, d.month) in DUP_MONTHS:
                fl = "duplicate_month_pair"
            other = vals["pm10"][0] if key == "pm25" else ""
            qc, fl = qc_of(canon, v, valid, fl, other)
            if fl == "duplicate_month_pair":
                qc = "suspect"
            out_rows.append({
                "date": d.isoformat(), "year": d.year, "month": d.month,
                "station_id": STATION_ID, "station_label": STATION_LABEL,
                "parameter": canon, "parameter_raw": raw,
                "value": fmt(v), "unit": UNIT, "unit_raw": uraw,
                "averaging": "24h", "valid_reported": valid,
                "qc": qc, "flag": fl, "method": method,
                "origin": origin, "source_pdf": src_pdf,
                "source_xlsx": src_xlsx, "source_sheet": sheet,
                "licence": LICENCE, "retrieved_at": RETRIEVED_AT,
            })

    # ταξινόμηση ρητά — η σειρά των μπλοκ στα PDF δεν είναι χρονολογική
    out_rows.sort(key=lambda r: (r["date"], r["parameter"]))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)

    # ---------------------------------------------------------------- αναφορά
    days = sorted({r["date"] for r in out_rows})
    print(f"{len(out_rows)} γραμμές · {len(days)} ημέρες · {len(pdfs)} pdf + {len(xlsxs)} xlsx")
    print(f"εύρος: {days[0]} → {days[-1]}   ({ver})")
    print(f"σταθμός: {STATION_ID} — {STATION_LABEL}  ·  χωρίς συντεταγμένες στην πηγή")
    print(f"διασταύρωση pdf↔xlsx: {agree}/{cmp_n} ημέρες συμφωνούν "
          f"({100 * agree / cmp_n:.2f} %)" if cmp_n else "χωρίς κοινές ημέρες")
    for s in disagree[:20]:
        print("   ✗", s)
    o = Counter(r["origin"] for r in out_rows)
    print("προέλευση τιμών:", dict(o))
    print("μονάδες όπως δηλώθηκαν στα xlsx:", dict(unit_counts))

    print("\nκάλυψη ανά έτος (ημέρες με τιμή / ημέρες έτους) — pm10 · pm25 · μέθοδος:")
    by_year = defaultdict(lambda: defaultdict(int))
    methods = defaultdict(set)
    for r in out_rows:
        y = r["year"]
        by_year[y]["days"] += 0
        if r["value"] != "":
            by_year[y][r["parameter"]] += 1
        if r["flag"] == "service":
            by_year[y]["service"] += 1
        if r["valid_reported"] == "no":
            by_year[y]["invalid"] += 1
        if r["method"]:
            methods[y].add(r["method"])
    for y in sorted(by_year):
        nd = 366 if (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)) else 365
        if y == 2024:
            nd = 182  # τα PDF σταματούν 30/06/2024
        b = by_year[y]
        print(f"  {y}: pm10 {b['pm10_ug_m3']:3d}/{nd}  pm25 {b['pm25_ug_m3']:3d}/{nd}"
              f"  service {b['service']:3d}  Valid=no {b['invalid']:3d}"
              f"  · {' + '.join(sorted(methods[y])) or '—'}")
    missing_years = [y for y in range(2014, 2025) if y not in by_year]
    print("έτη που ΛΕΙΠΟΥΝ εντελώς από την πηγή:", missing_years or "—")

    fl = Counter(r["flag"] for r in out_rows if r["flag"])
    print("σημαίες:", dict(fl))
    print("qc:", dict(Counter(r["qc"] for r in out_rows)))
    if deduped:
        print("⚠ διπλότυπες λήψεις (ίδιο sha256, διαβάστηκε μία φορά):", ", ".join(deduped))
    if warns:
        print("⚠ ασυμφωνία δηλωμένων/διαβασμένων ημερών ανά μπλοκ:")
        for s in warns:
            print("   ", s)
    if unparsed:
        print(f"⚠ {len(unparsed)} γραμμές/φύλλα δεν αναγνωρίστηκαν:")
        for s in unparsed[:40]:
            print("   ", s)
    print("→", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
