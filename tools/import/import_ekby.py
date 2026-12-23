#!/usr/bin/env python3
"""
ΕΚΒΥ / Δήμος Θεσσαλονίκης — CTD, χλωροφύλλη, θρεπτικά στον Όρμο. **Η πρώτη in-situ σειρά του έργου.**

ΓΙΑΤΙ ΕΙΝΑΙ ΤΟ ΣΗΜΑΝΤΙΚΟΤΕΡΟ DATASET ΠΟΥ ΜΠΗΚΕ ΠΟΤΕ ΕΔΩ (2026-09-10). Μέχρι σήμερα κάθε τιμή του
έργου ήταν είτε **ΜΟΝΤΕΛΟ** (Copernicus 4,2 km, με τον μυχό mask στεριάς στα 19,5 km), είτε
**ΔΟΡΥΦΟΡΟΣ** (επιφάνεια, skin), είτε **ΟΛΘ** (21 δειγματοληψίες σε 10 έτη, μέσα στη λιμενολεκάνη,
χωρίς προφίλ βάθους). Αυτά εδώ είναι **όργανο στο νερό, μηνιαία, με προφίλ**:

  • **CTD 2016–2019**, μηνιαίες καμπάνιες: βάθος, θερμοκρασία, αλατότητα, αγωγιμότητα, Secchi,
    **pH**, **DO % και DO mg/L** — σε **προφίλ βάθους**, όχι μία τιμή επιφάνειας.
  • **Χλωροφύλλη 2014–2019**: Chl-a σε µg/L **και** RFU, σε **επιφάνεια (Ε) ΚΑΙ πυθμένα (Π)**,
    παράκτια (LP*) και πελαγικά (SP*) σημεία.
  • **Θρεπτικά 2016–2019**: PO₄, SiO₄ κ.ά. ανά σταθμό, μηνιαία.

ΤΙ ΞΕΚΛΕΙΔΩΝΕΙ, ΡΗΤΑ:
  1. **Bloom Risk ground truth** — το `21` §2.4 όριζε το `f_temp` gate χωρίς καμία μετρημένη
     χλωροφύλλη· το `71` βρήκε ότι μηδενίζει τον δείκτη σε 65/65 εαρινές ανθίσεις **του μοντέλου**.
     Τώρα υπάρχουν πραγματικές τιμές να το κρίνουν.
  2. **pH in situ** — η σημαδούρα της ΠΚΜ **δεν** έχει pH (`70` §4.5). Αυτό έχει.
  3. **DO πυθμένα** — το E-10 έκλεισε με «το μοντέλο δεν βλέπει τον μυχό». Αυτά τα όργανα είναι
     **μέσα** στον μυχό. Η υποξία παύει να είναι ερώτημα χωρίς δεδομένα.

ΤΡΕΙΣ ΠΑΓΙΔΕΣ ΤΟΥ ΑΡΧΕΙΟΥ:
  1. **Το `Station` γράφεται ΜΟΝΟ στην πρώτη γραμμή κάθε προφίλ** στα CTD· οι επόμενες είναι κενές.
     Χωρίς forward-fill, 90 % των μετρήσεων μένουν ανώνυμες.
  2. **Τα θρεπτικά είναι WIDE** — οι μήνες είναι στήλες. Γίνονται tidy εδώ, μία φορά.
  3. Οι συντεταγμένες ζουν στο φύλλο `INFO` σε **DMS με ελληνικά Β/Α**, σε μη γειτονικές στήλες
     (7 και 9). Δεν είναι πίνακας — είναι σχόλιο με δομή.

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/import/import_ekby.py [--check]
Έξοδος: data/curated/ekby_measurements.csv · data/curated/ekby_stations.csv
"""
from __future__ import annotations

import argparse
import csv
import math
import re
import sys
from collections import Counter
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "ekby"
OUT = ROOT / "data" / "curated" / "ekby_measurements.csv"
OUT_ST = ROOT / "data" / "curated" / "ekby_stations.csv"

# Το σχήμα γράφεται ΡΗΤΑ, δεν μαντεύεται από την πρώτη γραμμή: οι τρεις parsers έχουν
# διαφορετικά διαθέσιμα πεδία, και ένα `fieldnames=list(rows[0])` σπάει μόλις αλλάξει η σειρά.
FIELDS = ["dataset", "station", "station_raw", "location", "date", "date_precision",
          "depth_m", "depth_class", "parameter", "value", "unit", "source_file", "sheet",
          "dup_of", "qc_flag"]

# Ανοχή του ελέγχου συνέπειας DO (§ ΕΛΕΓΧΟΣ ΣΥΝΕΠΕΙΑΣ DO στη main).
# 0,25 από 2026-09-11: με τη σωστή αναφορά (S = 0, βλ. §ΕΛΕΓΧΟΣ) δεν χρειάζεται ±75 %.
# Το 0,75 δεν ήταν συντηρητική επιλογή — ήταν κενή πύλη: δεχόταν 0,25–1,74 mg/L εκεί που η
# πηγή υπονοεί 0,994, δηλαδή και «σχεδόν ανοξία» και «καθόλου υποξία».
DO_CONSISTENCY_TOL = 0.25
# Η αναφορά της ΠΗΓΗΣ για το `do_pct`, μετρημένη σε 2.576 κελιά (`24` §2.35): γλυκό νερό.
DO_PCT_REFERENCE_SALINITY = 0.0

# Το υποψήφιο σημείο του σταθμού (`24` §2.17) — για την απόσταση κάθε σταθμού από εμάς.
SITE_LAT, SITE_LON = 40.616, 22.936

# CTD: χαρτογράφηση **ΑΠΟ ΤΗΝ ΕΠΙΚΕΦΑΛΙΔΑ**, ποτέ από τη θέση.
#
# ΠΑΓΙΔΑ 4, η χειρότερη του dataset: η διάταξη **αλλάζει από φύλλο σε φύλλο**. Άλλα φύλλα έχουν
# 9 στήλες (…Secchi, pH, DO%, DO mg/L), άλλα μόνο 5 (ως C0S/m), και **τρία** (OKT17, JUN19,
# JUL19) έχουν Secchi και DO **χωρίς pH** — οπότε το `DO (%)` κάθεται ακριβώς εκεί που αλλού
# κάθεται το pH. Με σταθερές θέσεις, το pH έβγαινε **3,09 – 131,00**: ποσοστά κορεσμού
# βαφτισμένα pH. Ο αδύνατος αριθμός το πρόδωσε· η χαρτογράφηση από την επικεφαλίδα το λύνει.
CTD_HEADER = {
    "DepSM": ("depth_m", "m"),
    "m": ("depth_m", "m"),                    # 4ο σχήμα: η στήλη βάθους λέγεται σκέτο «m»
    "Tv290C": ("temp_c", "°C"),
    "Sal00": ("salinity_psu", "PSU"),
    "Sal (psu)": ("salinity_psu", "PSU"),     # 3ο σχήμα
    "C0S/m": ("cond_s_m", "S/m"),
    "Secchi (m)": ("secchi_m", "m"),
    "pH": ("ph", "pH"),
    "PH": ("ph", "pH"),
    "DO (%)": ("do_pct", "%"),
    "DO (mg/L)": ("do_mg_l", "mg/L"),
    "TDS (ppt)": ("tds_ppt", "ppt"),          # νέο από 2021
}
DEPTH_CLASS = {"Ε": "surface", "Π": "bottom"}   # Επιφάνεια / Πυθμένας

# ΤΕΚΜΗΡΙΩΜΕΝΗ μετονομασία, όχι εικασία: από 2017-01-31 το αρχείο γράφει `L2` αντί για `LP2`
# κ.ο.κ., με **ίδιο όνομα θέσης** στη στήλη ΘΕΣΗ (ΛΙΜΑΝΙ, ΜΑΚ ΠΑΛΛΑΣ, ΜΕΓΑΡΟ, ΚΕΛΛΑΡΙΟΣ).
# Το `station_raw` κρατά ό,τι έγραφε το αρχείο.
STATION_ALIAS = {"L2": "LP2", "L3": "LP3", "L4": "LP4", "L5": "LP5"}
# ΤΑ ΦΥΛΛΑ ΕΙΝΑΙ GREEKLISH, ΟΧΙ ΑΓΓΛΙΚΑ. Ο πρώτος πίνακας είχε μόνο τις αγγλικές συντομογραφίες
# και **οκτώ φύλλα του 2016–2019 έπεφταν στο fallback `mo = 1`**: OKT16, NOE16, FEV17, OKT17,
# IOUL18, OKT18, NOE18, FEV19. Ο Νοέμβριος γραφόταν Ιανουάριος — σιωπηλά, γιατί το fallback δεν
# παραπονιόταν. Κάθε εποχική ανάλυση πάνω σε αυτά τα δεδομένα ήταν λάθος στα σημεία αυτά.
# Το κλειδί ταιριάζει με `startswith`: όπου δύο κλειδιά έχουν κοινό πρόθεμα, δίνουν ΙΔΙΑ τιμή
# (MAR/MART/MARCH → 3), αλλιώς η σειρά του dict θα καθόριζε το αποτέλεσμα.
MONTHS = {"IAN": 1, "JAN": 1, "FEB": 2, "FEV": 2, "MAR": 3, "MART": 3, "MARCH": 3,
          "APR": 4, "APRIL": 4, "MAY": 5, "MAI": 5, "JUN": 6, "JUNE": 6, "IOUN": 6,
          "JUL": 7, "JULY": 7, "IOUL": 7, "AUG": 8, "AVG": 8, "SEP": 9, "SEPT": 9,
          "OCT": 10, "OKT": 10, "NOV": 11, "NOE": 11, "DEC": 12, "DEK": 12}

# ΟΙ ΠΛΗΡΕΙΣ ΕΛΛΗΝΙΚΟΙ ΜΗΝΕΣ, ΓΙΑΤΙ ΣΕ ΕΝΑ ΑΡΧΕΙΟ Ο ΜΗΝΑΣ ΕΙΝΑΙ **ΜΕΣΑ** ΣΤΟ ΦΥΛΛΟ.
# Το `ekby_ctd_2021_01_05.xlsx` έχει ΕΝΑ φύλλο («ΙΑΝ- ΜΑΪΟΣ 2021») με πέντε μήνες, και ο μήνας
# γράφεται ως γραμμή-επικεφαλίδα στη στήλη του σταθμού: «ΙΑΝΟΥΑΡΙΟΣ», «ΦΕΒΡΟΥΑΡΙΟΣ»… Ο parser
# τη διάβαζε ως **όνομα σταθμού** και οι 1.475 τιμές πήγαιναν όλες στην 1η Ιανουαρίου.
GREEK_MONTHS = {"ΙΑΝΟΥΑΡΙΟΣ": 1, "ΦΕΒΡΟΥΑΡΙΟΣ": 2, "ΜΑΡΤΙΟΣ": 3, "ΑΠΡΙΛΙΟΣ": 4,
                "ΜΑΪΟΣ": 5, "ΜΑΙΟΣ": 5, "ΙΟΥΝΙΟΣ": 6, "ΙΟΥΛΙΟΣ": 7, "ΑΥΓΟΥΣΤΟΣ": 8,
                "ΣΕΠΤΕΜΒΡΙΟΣ": 9, "ΟΚΤΩΒΡΙΟΣ": 10, "ΝΟΕΜΒΡΙΟΣ": 11, "ΔΕΚΕΜΒΡΙΟΣ": 12}


def o2_saturation_mg_l(t_c: float, sal_psu: float) -> float:
    """Κορεσμός διαλυμένου οξυγόνου σε mg/L, 1 atm.

    Benson & Krause (1984) όπως δίνεται από García & Gordon (1992) — ο τυπικός ωκεανογραφικός
    τύπος. Επιστρέφει mL/L επί 1,42903 (πυκνότητα O2 σε STP) για μετατροπή σε mg/L.
    Χρησιμοποιείται ΜΟΝΟ για έλεγχο συνέπειας· καμία τιμή δεν παράγεται από αυτόν.
    """
    ts = math.log((298.15 - t_c) / (273.15 + t_c))
    ln_c = (2.00907 + 3.22014 * ts + 4.05010 * ts ** 2 + 4.94457 * ts ** 3
            - 0.256847 * ts ** 4 + 3.88767 * ts ** 5
            - sal_psu * (0.00624523 + 0.00737614 * ts + 0.010341 * ts ** 2
                         + 0.00817083 * ts ** 3)
            - 4.88682e-7 * sal_psu ** 2)
    return math.exp(ln_c) * 1.42903


def dms(s) -> float | None:
    """« 40°35'13.35"Β » → 40.5870. Τα ημισφαίρια είναι ελληνικά: Β=Βόρειο, Α=Ανατολικό."""
    m = re.search(r"(\d+)°\s*(\d+)'\s*([\d.]+)", str(s))
    return round(float(m.group(1)) + float(m.group(2)) / 60 + float(m.group(3)) / 3600, 6) if m else None


def km(lat1, lon1, lat2, lon2) -> float:
    p = math.pi / 180
    a = (math.sin((lat2 - lat1) * p / 2) ** 2
         + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2)
    return round(2 * 6371 * math.asin(math.sqrt(a)), 3)


def read_stations(path: Path) -> dict:
    """Το φύλλο INFO: ΠΕΛΑΓΙΚΑ/ΠΑΡΑΚΤΙΑ, κωδικός, πλάτος (στήλη 7), μήκος (στήλη 9)."""
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    if "INFO" not in wb.sheetnames:
        return {}
    out, group = {}, ""
    for row in wb["INFO"].iter_rows(values_only=True):
        r = list(row) + [None] * 12
        if isinstance(r[5], str) and r[5].strip() in ("ΠΕΛΑΓΙΚΑ", "ΠΑΡΑΚΤΙΑ"):
            group = r[5].strip()
        code = str(r[6]).strip() if r[6] else None
        lat, lon = dms(r[7]), dms(r[9])
        if code and lat and lon:
            out[code] = dict(station=code, station_group=group, lat=lat, lon=lon,
                             km_from_site=km(lat, lon, SITE_LAT, SITE_LON))
    wb.close()
    return out


def precision_of(d) -> str:
    """ΜΙΑ ΗΜΕΡΟΜΗΝΙΑ ΠΟΥ ΠΕΦΤΕΙ ΣΤΗΝ 1η ΤΟΥ ΜΗΝΑ ΕΙΝΑΙ ΕΤΙΚΕΤΑ ΜΗΝΑ, ΟΧΙ ΗΜΕΡΑ (2026-09-10).

    Το φύλλο `SP_Chl-a` γράφει **κελί ημερομηνίας** σε κάθε γραμμή — και **και οι 170** είναι
    1η του μήνα. Δεν είναι bug του parser: η ίδια η πηγή έχει ανάλυση **μήνα** εκεί, και το κελί
    είναι η μηνιαία ετικέτα. Ο parser όμως έγραφε `date_precision="day"` επειδή βρήκε κελί
    ημερομηνίας, και έτσι 201 από τις 393 μετρήσεις χλωροφύλλης έδειχναν ακρίβεια που δεν έχουν.

    ΓΙΑΤΙ ΑΞΙΖΕΙ ΝΑ ΧΑΘΕΙ ΜΙΑ ΑΛΗΘΙΝΗ 1η: ο κίνδυνος είναι **ασύμμετρος**. Αν μια πραγματική
    εκστρατεία της 1ης χαρακτηριστεί «μήνας», χάνουμε μια ανάλυση αγκυρωμένη στην ημέρα για μία
    ημερομηνία. Αν μια ετικέτα μήνα περάσει ως «ημέρα», τροφοδοτεί παράθυρα 3–10 ημερών με
    μετεωρολογία **λάθος εβδομάδων** και το αποτέλεσμα μοιάζει με βαθμονόμηση ενώ είναι θόρυβος.
    Ελέγχθηκε: σε CTD και θρεπτικά **καμία** ημερομηνία ακρίβειας ημέρας δεν πέφτει στην 1η,
    οπότε ο κανόνας αγγίζει μόνο τη χλωροφύλλη — εκεί ακριβώς που χρειάζεται.
    """
    return "month" if d.day == 1 else "day"


def parse_ctd(path: Path, rows: list, skipped: list, no_month: set) -> None:
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    year = int(re.search(r"(\d{4})", path.name).group(1))
    fname_mo = re.search(r"_(\d{4})_(\d{2})", path.name)
    for sh in wb.sheetnames:
        if sh == "INFO":
            continue
        # 2016–2019: ο μήνας είναι στο ΟΝΟΜΑ ΤΟΥ ΦΥΛΛΟΥ (IAN16). 2021+: στο όνομα του ΑΡΧΕΙΟΥ.
        mo = next((v for k, v in MONTHS.items() if sh.upper().startswith(k)), None)
        if mo is None and fname_mo:
            mo = int(fname_mo.group(2))
        # ΚΑΜΙΑ ΣΙΩΠΗΛΗ ΑΝΑΔΡΟΜΗ ΣΤΟΝ ΙΑΝΟΥΑΡΙΟ. Το `mo` μπορεί να μείνει None: τότε ο μήνας
        # ΠΡΕΠΕΙ να βρεθεί μέσα στο φύλλο (GREEK_MONTHS) ή από ημερομηνία-κελί. Αν δεν βρεθεί
        # τίποτε από τα τρία, η γραμμή **δεν γράφεται** και το φύλλο αναφέρεται στο τέλος.
        # ΤΕΣΣΕΡΑ ΣΧΗΜΑΤΑ, ΕΝΑΣ PARSER. Η επικεφαλίδα δεν είναι στην ίδια γραμμή παντού:
        # γραμμή 1 (2016–2019), γραμμή 3 (2021–2023, με «SEA POINTS»/«LITTORAL POINTS»), γραμμή 26
        # (Ιαν–Μάι 2021, μονό φύλλο). Αντί για ειδικές περιπτώσεις, **ψάχνουμε** τη γραμμή με τα
        # περισσότερα αναγνωρίσιμα ονόματα στηλών. Ό,τι δεν αναγνωρίζεται, αγνοείται σιωπηλά —
        # αλλά αν δεν βρεθεί στήλη βάθους, το φύλλο παραλείπεται ολόκληρο, με μήνυμα.
        head_row, cols, hdr_i = None, [], -1
        for i, r in enumerate(wb[sh].iter_rows(max_row=40, values_only=True)):
            got = [(j, *CTD_HEADER[str(c).strip()])
                   for j, c in enumerate(r) if c is not None and str(c).strip() in CTD_HEADER]
            if len(got) > len(cols):
                cols, head_row, hdr_i = got, r, i
        depth_j = next((j for j, p_, _ in cols if p_ == "depth_m"), None)
        if depth_j is None or len(cols) < 3:
            skipped.append(f"{path.name}:{sh}")
            continue
        # Η ημερομηνία, όταν υπάρχει, κάθεται ΠΑΝΩ από την επικεφαλίδα — και **διαφέρει ανά
        # φύλλο**: στο ίδιο αρχείο του 2021 τα SP μετρήθηκαν 10/6 και τα LP 17/6.
        sheet_date = None
        for r in wb[sh].iter_rows(max_row=max(1, hdr_i), values_only=True):
            for c in r:
                if hasattr(c, "year") and 2000 < c.year < 2100:
                    sheet_date = c.date().isoformat()
                    break
            if sheet_date:
                break
        station, location, sheet_mo = None, "", None
        for row in wb[sh].iter_rows(min_row=hdr_i + 2, values_only=True):
            if not row or all(c is None for c in row):
                continue
            # ΠΑΓΙΔΑ 1α: το Station γράφεται μόνο στην πρώτη γραμμή του προφίλ.
            # ΠΑΓΙΔΑ 1β: στη ΔΕΥΤΕΡΗ γραμμή κάποιων προφίλ μπαίνει το **όνομα θέσης σε
            # παρενθέσεις** — «LP2» και από κάτω «(LIMANI)». Και οι δύο γραμμές έχουν κανονικές
            # μετρήσεις. Διαβάζοντάς το ως σταθμό, το LP2 έχανε τα 9/10 των τιμών του σε έναν
            # φανταστικό σταθμό «(LIMANI)» — 17 «σταθμοί» αντί για 10.
            cell = row[0].strip() if isinstance(row[0], str) else ""
            # ΠΑΓΙΔΑ 1γ: ολόκληρος ελληνικός μήνας στη θέση του σταθμού = **αλλαγή μήνα**,
            # όχι νέος σταθμός. Ο σταθμός μηδενίζεται: το επόμενο μπλοκ ξαναδηλώνει τον δικό του.
            if cell.upper() in GREEK_MONTHS:
                sheet_mo, station, location = GREEK_MONTHS[cell.upper()], None, ""
                continue
            if cell.startswith("("):
                location = cell.strip("()").strip()
            elif cell:
                station, location = cell, ""
            if station is None:
                continue
            # Η ΙΕΡΑΡΧΙΑ ΤΗΣ ΗΜΕΡΟΜΗΝΙΑΣ: κελί-ημερομηνία πάνω από την επικεφαλίδα (ακρίβεια
            # ημέρας) → μήνας μέσα στο φύλλο → μήνας από όνομα φύλλου/αρχείου. Τίποτα άλλο.
            use_mo = sheet_mo if sheet_mo is not None else mo
            if sheet_date:
                the_date, the_prec = sheet_date, "day"
            elif use_mo is not None:
                the_date, the_prec = f"{year}-{use_mo:02d}-01", "month"
            else:
                no_month.add(f"{path.name}:{sh}")
                continue
            depth = row[depth_j] if len(row) > depth_j else None
            for idx, param, unit in cols:
                v = row[idx] if len(row) > idx else None
                if isinstance(v, (int, float)):
                    rows.append(dict(dataset="ctd",
                                     station=STATION_ALIAS.get(station, station),
                                     station_raw=station, location=location,
                                     date=the_date, date_precision=the_prec,
                                     depth_m=depth if isinstance(depth, (int, float)) else "",
                                     depth_class="profile", parameter=param, value=float(v),
                                     unit=unit, source_file=path.name, sheet=sh))
    wb.close()


def parse_chl(path: Path, rows: list) -> None:
    """ΠΑΓΙΔΑ: τα δύο φύλλα έχουν **εντελώς διαφορετική διάταξη**.

      `LP_Chl-a` είναι **long**: ΕΤΟΣ | ΗΜΕΡΟΜΗΝΙΑ | ΟΝΟΜΑ | ΘΕΣΗ | ΒΑΘΟΣ(Ε/Π) | µg/L | RFU
      `SP_Chl-a` είναι **wide**: οι σταθμοί SP1…SP5 είναι **επικεφαλίδες στηλών**, μία τιμή/μήνα.

    Διαβάζοντας και τα δύο ως long, οι ΤΙΜΕΣ του SP περνούσαν για ονόματα σταθμών (43 «σταθμοί»,
    οι 33 αριθμοί). Εδώ διαβάζονται χωριστά."""
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)

    # ── LP: long, με ΘΕΣΗ και βάθος δειγματοληψίας ────────────────────────────────────
    if "LP_Chl-a" in wb.sheetnames:
        for row in wb["LP_Chl-a"].iter_rows(min_row=2, values_only=True):
            if not row or len(row) < 7 or not hasattr(row[1], "year"):
                continue
            code = str(row[2]).strip() if row[2] else None
            if not code:
                continue
            loc = str(row[3]).strip() if row[3] else ""
            dclass = DEPTH_CLASS.get(str(row[4]).strip() if row[4] else "", "unknown")
            for idx, param, unit in ((5, "chl_a_ug_l", "µg/L"), (6, "chl_a_rfu", "RFU")):
                v = row[idx] if len(row) > idx else None
                if isinstance(v, (int, float)):
                    rows.append(dict(dataset="chlorophyll", station=STATION_ALIAS.get(code, code),
                                     station_raw=code, location=loc,
                                     date=row[1].date().isoformat(),
                                     date_precision=precision_of(row[1]),
                                     depth_m="", depth_class=dclass, parameter=param,
                                     value=float(v), unit=unit, source_file=path.name))

    # ── SP: wide, οι σταθμοί είναι επικεφαλίδες ───────────────────────────────────────
    if "SP_Chl-a" in wb.sheetnames:
        head = None
        for row in wb["SP_Chl-a"].iter_rows(values_only=True):
            if head is None:
                if row and any(isinstance(c, str) and c.strip().startswith("SP") for c in row):
                    head = {j: str(c).strip() for j, c in enumerate(row)
                            if isinstance(c, str) and c.strip().startswith("SP")}
                continue
            if not row or not hasattr(row[1], "year"):
                continue
            for j, st in head.items():
                v = row[j] if j < len(row) else None
                if isinstance(v, (int, float)):
                    rows.append(dict(dataset="chlorophyll", station=st, station_raw=st,
                                     location="", date=row[1].date().isoformat(),
                                     date_precision=precision_of(row[1]),
                                     depth_m="", depth_class="surface",
                                     parameter="chl_a_ug_l", value=float(v), unit="µg/L",
                                     source_file=path.name, sheet="SP_Chl-a"))
    wb.close()


def parse_nutrients(path: Path, rows: list) -> None:
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb["ΘΡΕΠΤΙΚΑ"]
    header = None
    for row in ws.iter_rows(values_only=True):
        if row and str(row[0]).strip() == "Παράμετρος":
            header = row               # ΠΑΓΙΔΑ 2: οι μήνες είναι ΣΤΗΛΕΣ
            continue
        if header is None or not row or row[0] is None or row[1] is None:
            continue
        param, st = str(row[0]).strip(), str(row[1]).strip()
        for j in range(2, len(header)):
            d = header[j]
            v = row[j] if j < len(row) else None
            if hasattr(d, "year") and isinstance(v, (int, float)):
                rows.append(dict(dataset="nutrients", station=st, station_raw=st, location="",
                                 date=d.date().isoformat(), date_precision="month",
                                 depth_m="", depth_class="", parameter=param.lower(),
                                 value=float(v), unit="µmol/L", source_file=path.name))
    wb.close()


def main(check: bool) -> int:
    files = sorted(RAW.glob("ekby_*.xlsx"))
    if not files:
        print(f"Δεν βρέθηκαν αρχεία στο {RAW}", file=sys.stderr)
        return 2
    rows, stations, skipped, no_month = [], {}, [], set()
    for f in files:
        stations.update(read_stations(f))
        n0 = len(rows)
        if "ctd" in f.name:
            parse_ctd(f, rows, skipped, no_month)
        elif "chlorophyll" in f.name:
            parse_chl(f, rows)
        elif "nutrients" in f.name:
            parse_nutrients(f, rows)
        print(f"  {f.name:34s} {len(rows) - n0:>7,} γραμμές")

    if skipped:
        print(f"  ΠΑΡΑΛΕΙΦΘΗΚΑΝ {len(skipped)} φύλλα χωρίς αναγνωρίσιμη επικεφαλίδα: "
              f"{skipped[:4]}{'…' if len(skipped) > 4 else ''}")
    if no_month:
        # ΘΟΡΥΒΩΔΩΣ, ΟΧΙ ΣΙΩΠΗΛΑ: πριν, αυτές οι γραμμές γίνονταν «1η Ιανουαρίου».
        print(f"  ΧΩΡΙΣ ΜΗΝΑ, ΔΕΝ ΓΡΑΦΤΗΚΑΝ: {sorted(no_month)}")
    # ── ΑΝΙΧΝΕΥΣΗ ΑΝΤΙΓΡΑΜΜΕΝΩΝ ΜΠΛΟΚ (2026-09-10) ───────────────────────────────────
    # ΤΙ ΒΡΕΘΗΚΕ: τα αρχεία 2021-08 και 2023-09 έχουν **αντιγραμμένες** τις στήλες pH / DO /
    # Secchi / TDS από τον προηγούμενο μήνα — ίδια τιμή στο τελευταίο δεκαδικό — ενώ βάθος,
    # θερμοκρασία, αγωγιμότητα και αλατότητα είναι πραγματικά νέες μετρήσεις.
    #
    # Το μοτίβο βγάζει νόημα: οι στήλες του CTD cast γράφονται από το όργανο, οι υπόλοιπες με το
    # χέρι — και κάποιος αντέγραψε το μπλοκ του προηγούμενου μήνα. Ποσοστά διπλών προφίλ:
    # **pH 37 %, Secchi 37 %, DO 5 %** έναντι **0,2 %** σε θερμοκρασία/αλατότητα.
    #
    # ΔΕΝ ΤΑ ΣΒΗΝΟΥΜΕ — τα σημαίνουμε. Το `dup_of` δείχνει την **πρώτη** ημερομηνία με το ίδιο
    # ακριβώς προφίλ· η ανάλυση κρατά μόνο την πρώτη εμφάνιση. Χωρίς αυτό, μια μέτρηση υποξίας
    # μετριέται δύο φορές και το δείγμα φαίνεται μεγαλύτερο απ' ό,τι είναι.
    sigs: dict[tuple, str] = {}
    for r in rows:
        r["dup_of"] = ""
    by = {}
    for r in rows:
        if r["dataset"] != "ctd":
            continue
        by.setdefault((r["station"], r["date"], r["parameter"]), []).append(r)
    for (st, date, par), group in sorted(by.items(), key=lambda kv: kv[0][1]):
        sig = (st, par, tuple(round(float(x["value"]), 4) for x in group))
        first = sigs.get(sig)
        if first is None:
            sigs[sig] = date
        elif first != date:
            for x in group:
                x["dup_of"] = first
    # ΔΕΥΤΕΡΟΣ ΑΝΙΧΝΕΥΤΗΣ, ΣΕ ΕΠΙΠΕΔΟ ΗΜΕΡΟΜΗΝΙΑΣ, ΓΙΑ ΟΣΑ ΔΕΝ ΕΙΝΑΙ CTD (2026-09-10).
    # Ο πρώτος αγνοούσε χλωροφύλλη και θρεπτικά, και άφησε να περάσει το μπλοκ
    # **Νοεμβρίου 2018 ≡ Οκτωβρίου 2018** στη χλωροφύλλη (5 σταθμοί, ίδιο τελευταίο δεκαδικό).
    # ΓΙΑΤΙ ΑΛΛΟ ΚΡΙΤΗΡΙΟ: εδώ κάθε (σταθμός, ημερομηνία, παράμετρος) έχει **μία** τιμή, και μία
    # τιμή δεν είναι υπογραφή — δύο σταθμοί μπορούν κάλλιστα να δώσουν την ίδια χλωροφύλλη.
    # Υπογραφή είναι **ολόκληρη η ημερομηνία**: το ίδιο σύνολο (σταθμός → τιμή), σε ≥3 σταθμούς.
    MIN_STATIONS = 3
    for ds in sorted({r["dataset"] for r in rows if r["dataset"] != "ctd"}):
        for par in sorted({r["parameter"] for r in rows if r["dataset"] == ds}):
            blocks: dict[str, list] = {}
            for r in rows:
                if r["dataset"] == ds and r["parameter"] == par:
                    blocks.setdefault(r["date"], []).append(r)
            seen: dict[tuple, str] = {}
            for date in sorted(blocks):
                grp = blocks[date]
                sig = tuple(sorted((x["station"], round(float(x["value"]), 6)) for x in grp))
                if len(sig) < MIN_STATIONS:
                    continue
                if sig not in seen:
                    seen[sig] = date
                elif seen[sig] != date:
                    for x in grp:
                        x["dup_of"] = seen[sig]

    n_dup = sum(1 for r in rows if r["dup_of"])
    if n_dup:
        pars = Counter(r["parameter"] for r in rows if r["dup_of"])
        print(f"  ΑΝΤΙΓΡΑΜΜΕΝΑ ΜΠΛΟΚ: {n_dup:,} γραμμές σημάνθηκαν `dup_of` — {dict(pars)}")

    # ΕΛΕΓΧΟΣ ΣΥΝΕΠΕΙΑΣ DO (2026-09-10, `docs/24` §2.35).
    #
    # ΓΙΑΤΙ: το αρχείο δίνει το οξυγόνο **δύο φορές** — `do_mg_l` και `do_pct`. Είναι η ίδια
    # μέτρηση εκφρασμένη αλλιώς, άρα το ένα ελέγχει το άλλο μέσω της διαλυτότητας (Benson-Krause /
    # García-Gordon) στη μετρημένη θερμοκρασία και αλατότητα. Όποια τιμή `do_mg_l` δεν επιβεβαιώνεται
    # από το δικό της `do_pct` **δεν είναι μέτρηση**.
    #
    # ΤΙ ΠΙΑΝΕΙ (5 τιμές): 993,00 mg/L (απώλεια υποδιαστολής) · 13,07 ενώ το `do_pct` λέει 13,1
    # (αντιγραφή στήλης) · 18,88 στη θέση ~9,8 · 5,53 στη θέση ~2,5 · και — το επικίνδυνο —
    # **1,13 mg/L στις 2023-10-25 ενώ το `do_pct` λέει 81,5 %**. Αυτό ήταν η δεύτερη χαμηλότερη
    # τιμή ολόκληρου του dataset και θα καταγραφόταν ως **επεισόδιο υποξίας που δεν συνέβη**.
    #
    # ΤΟ «+24 %» ΔΙΑΓΝΩΣΤΗΚΕ 2026-09-11 (`24` §2.35) — ΚΑΙ ΑΛΛΑΖΕΙ ΤΟΝ ΕΛΕΓΧΟ.
    #
    # Εδώ έγραφε: «το `do_mg_l` είναι κατά median +24 % πάνω από ό,τι προβλέπει ο τύπος … στενή,
    # μονόπλευρη κατανομή = **διαφορετικός αλγόριθμος κορεσμού στην πηγή**, όχι αλλοίωση. Γι' αυτό
    # η ανοχή είναι 75 %». Η παρατήρηση ήταν σωστή· η διάγνωση αόριστη — και η συνέπειά της
    # **ακύρωνε τον έλεγχο**.
    #
    # Ο λόγος είναι συγκεκριμένος και μετρήθηκε σε **2.576 κελιά**: ο υπονοούμενος κορεσμός
    # `do_mg_l ÷ (do_pct/100)` είναι **0,995×** ο κορεσμός **γλυκού** νερού και **1,27×** ο
    # κορεσμός θαλασσινού. Η πηγή υπολόγισε το ποσοστό **ΧΩΡΙΣ salinity compensation**.
    #
    # Άρα ο σωστός έλεγχος συγκρίνει με **S = 0** — τη σύμβαση της ίδιας της πηγής — και τότε η
    # ανοχή δεν χρειάζεται να είναι 75 %. Με 75 % ο έλεγχος δεχόταν, στο σημείο των 15 m όπου το
    # `do_pct` υπονοεί 0,994 mg/L, **οτιδήποτε από 0,25 έως 1,74 mg/L**: και το 1,70 (πάνω από το
    # όριο σοβαρής υποξίας) και το 0,25 (σχεδόν ανοξία). **Δεν μπορούσε να επικυρώσει αριθμό.**
    #
    # ΚΑΙ ΜΙΑ ΕΠΙΦΥΛΑΞΗ ΠΟΥ ΔΕΝ ΠΡΕΠΕΙ ΝΑ ΧΑΘΕΙ: τα δύο πεδία **δεν είναι ανεξάρτητα**. Ένα
    # optode μετρά μία ποσότητα και παράγει και τα δύο από αυτήν. Ο έλεγχος πιάνει **σφάλματα
    # μεταγραφής** (χαμένη υποδιαστολή, αντιγραμμένη στήλη) — **δεν** επικυρώνει τη μέτρηση.
    # **Καμία τιμή δεν διορθώνεται** — σημαίνονται, όπως και τα `dup_of`.
    for r in rows:
        r.setdefault("qc_flag", "")
    cells: dict[tuple, dict] = {}
    for r in rows:
        if r["dataset"] == "ctd" and r["value"] != "":
            cells.setdefault((r["station"], r["date"], r["depth_m"]), {})[r["parameter"]] = r
    n_bad = 0
    for key, cell in cells.items():
        if not all(p in cell for p in ("do_mg_l", "do_pct", "temp_c", "salinity_psu")):
            continue
        try:
            mg = float(cell["do_mg_l"]["value"]); pct = float(cell["do_pct"]["value"])
            t = float(cell["temp_c"]["value"]); s = float(cell["salinity_psu"]["value"])
        except ValueError:
            continue
        if not (0 < t < 40 and 0 <= s < 45) or pct <= 0:
            continue
        expected = o2_saturation_mg_l(t, DO_PCT_REFERENCE_SALINITY) * pct / 100.0
        if expected > 0 and abs(mg - expected) / expected > DO_CONSISTENCY_TOL:
            cell["do_mg_l"]["qc_flag"] = "do_mg_l_inconsistent_with_do_pct"
            n_bad += 1
            print(f"  ⚠ DO ΑΣΥΜΒΑΤΟ: {key[1]} {key[0]} {key[2]}m — "
                  f"do_mg_l={mg:g} ενώ do_pct={pct:g}% ⇒ αναμ. {expected:.2f} mg/L")
    print(f"  ΕΛΕΓΧΟΣ ΣΥΝΕΠΕΙΑΣ DO: {len(cells):,} κελιά ελέγχθηκαν · "
          f"{n_bad} σημάνθηκαν `do_mg_l_inconsistent_with_do_pct`")

    rows.sort(key=lambda r: (r["dataset"], r["station"], r["date"], r["parameter"],
                             r["depth_m"] if r["depth_m"] != "" else 0))
    by = Counter(r["dataset"] for r in rows)
    print(f"\nσύνολο {len(rows):,} γραμμές · {dict(by)}")
    for ds in sorted(by):
        sub = [r for r in rows if r["dataset"] == ds]
        d = sorted({r["date"] for r in sub})
        print(f"  {ds:12s} {d[0]} → {d[-1]} · σταθμοί {len(set(r['station'] for r in sub))} · "
              f"παράμετροι {sorted(set(r['parameter'] for r in sub))}")
    print(f"\nσταθμοί με συντεταγμένες: {len(stations)}")
    for s in sorted(stations.values(), key=lambda x: x["km_from_site"]):
        print(f"  {s['station']:6s} {s['station_group']:9s} {s['lat']:.5f}/{s['lon']:.5f}  "
              f"{s['km_from_site']:5.2f} km από το σημείο")

    if check:
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows({k: r.get(k, "") for k in FIELDS} for r in rows)
    with OUT_ST.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(next(iter(stations.values()))))
        w.writeheader()
        w.writerows(sorted(stations.values(), key=lambda x: x["station"]))
    print(f"→ {OUT}\n→ {OUT_ST}")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    sys.exit(main(ap.parse_args().check))
