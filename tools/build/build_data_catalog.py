#!/usr/bin/env python3
"""
Παράγει τον ΚΑΤΑΛΟΓΟ και τις ΣΕΙΡΕΣ του Data Explorer.

ΠΟΥ ΤΡΕΧΕΙ: **τοπικά**, όχι σε CI. Ο κατάλογος και οι σειρές είναι committed artifacts — το CI
τα βρίσκει έτοιμα σε git και δεν τα ξαναχτίζει. Γι' αυτό επιτρέπεται μία πηγή εκτός git: οι
**ημερήσιες συναθροίσεις** του ERA5 από το `data/external/openmeteo/` (§2.88): **παράγωγο**, με
σύνδεσμο παρόχου και άδεια στην ίδια εγγραφή. Τα υπόλοιπα `data/external/` (7,4 GB Copernicus, EMODnet,
SeaDataNet) **δεν** μπαίνουν: ό,τι άλλο δείχνεται προέρχεται από `data/curated/` και
`data/derived/`, δηλαδή από δεδομένα που **έχουν περάσει από importer και έχουν MANIFEST**.
ΚΑΙ ΑΝ ΛΕΙΠΕΙ Η ΠΗΓΗ ΤΟΥ ERA5, ΤΟ SCRIPT ΣΤΑΜΑΤΑ — δεν βγάζει σιωπηλά μικρότερο κατάλογο.

ΚΑΝΟΝΑΣ ΠΟΥ ΔΕΝ ΚΑΜΠΤΕΤΑΙ: **οι αραιές παρατηρήσεις πρέπει να ΦΑΙΝΟΝΤΑΙ αραιές.** Κάθε σειρά
κουβαλά `render`:
  • `points` — παρατηρήσεις με κενά. ΠΟΤΕ συνεχής γραμμή: 164 μετρήσεις σε 10 έτη ενωμένες με
    γραμμή λένε οπτικά «παρακολουθούμε συνεχώς», που είναι ψέμα.
  • `line`   — συνεχής σειρά (ημερήσιος αέρας, μηνιαίο μοντέλο).
Η οπτική γραμματική αντιγράφει τη διαδικασία που παρήγαγε τα δεδομένα.

ΚΑΙ ΚΑΘΕ ΣΕΙΡΑ ΔΗΛΩΝΕΙ ΚΑΤΗΓΟΡΙΑ ΠΗΓΗΣ — in_situ / satellite / model / meteorology / official /
derived. Καμία δεν εμφανίζεται χωρίς. Καμία δεν συγχωνεύεται με άλλη.

ΑΔΕΙΕΣ: κάθε σειρά γράφει την άδεια και τον σύνδεσμο του παρόχου της (`licence`, `provider`). Οι share-alike πηγές
(ΟΛΘ CC BY-SA, ΕΚΒΥ ODbL) κρατούν τη δική τους άδεια και στο παράγωγο (`80` §5).
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "app" / "public" / "data"

VAR = {
    "temp_c": ("Θερμοκρασία νερού", "°C"),
    "do_mg_l": ("Διαλυμένο οξυγόνο", "mg/L"),
    "do_pct": ("Κορεσμός οξυγόνου", "%"),
    # «pH» σκέτο ενώ thetao/so παίρνουν «(μοντέλο)»: ήταν το ΜΟΝΟ σημείο όπου η ταξινόμηση
    # πηγής θόλωνε μέσα στο ίδιο το μενού. Το in-situ pH κρατά το σκέτο όνομα (βλ. παρακάτω).
    "ph": ("pH", ""),
    "salinity_psu": ("Αλατότητα", "PSU"),
    "cond_s_m": ("Αγωγιμότητα", "S/m"),
    "chl_a_ug_l": ("Χλωροφύλλη-a", "µg/L"),
    "secchi_m": ("Διαφάνεια (Secchi)", "m"),
    "tss_mg_l": ("Αιωρούμενα στερεά", "mg/L"),
    "pm10_ug_m3": ("PM10", "µg/m³"),
    "pm25_ug_m3": ("PM2.5", "µg/m³"),
    # ΘΡΕΠΤΙΚΑ ΕΚΒΥ — 837 τιμές που ΥΠΗΡΧΑΝ στο curated και ΔΕΝ ΕΦΤΑΝΑΝ ΠΟΤΕ στην οθόνη,
    # επειδή απλώς έλειπαν από αυτό το λεξικό. Είναι ακριβώς οι μεταβλητές που η βιβλιογραφία
    # συνδέει με το φυτοπλαγκτόν — και το `24` συνέδεσε το αμμώνιο με τη χλωροφύλλη (r=0,883).
    # ⚠ ΜΟΝΑΔΑ µmol/L, ΟΧΙ mg/L. Εδώ ήταν γραμμένο «mg/L» και το /data το τύπωνε, ενώ το curated
    # λέει µmol/L. Επαληθευμένο στο ΑΡΧΕΙΟ ΠΗΓΗΣ, όχι στον importer: `ekby_nutrients_2016_2019.xlsx`,
    # φύλλο `ΘΡΕΠΤΙΚΑ`, γραμμή 1: «Τιμές Μέτρησης Παραμέτρων σε μM» (μM = µmol/L). Λάθος μονάδα
    # σε θρεπτικά είναι σφάλμα ×14–×95 ανάλογα με την ουσία (N 14,007 · P 30,974 g/mol).
    "no3": ("Νιτρικά", "µmol/L"),
    "no2": ("Νιτρώδη", "µmol/L"),
    "nh4": ("Αμμώνιο", "µmol/L"),
    "po4": ("Φωσφορικά", "µmol/L"),
    "sio4": ("Πυριτικά", "µmol/L"),
    "thetao": ("Θερμοκρασία επιφάνειας (μοντέλο)", "°C"),
    "so": ("Αλατότητα (μοντέλο)", "PSU"),
}

ERA5_LABEL = {
    "air_temp_c": ("Θερμοκρασία αέρα (ERA5)", "°C"),
    "wind_ms": ("Ταχύτητα ανέμου (ERA5)", "m/s"),
    "precip_mm": ("Βροχόπτωση (ERA5)", "mm/ημέρα"),
}

QC_MAP = {"": "unknown", "ok": "valid", "suspect": "suspect", "invalid": "invalid"}

# ── ΕΥΡΗ ΕΥΛΟΓΟΦΑΝΕΙΑΣ ─────────────────────────────────────────────────────────────────────
# ΓΙΑΤΙ ΥΠΑΡΧΟΥΝ: το ΕΚΒΥ SP5 / 01-06-2016 δίνει pH **5,90** στην επιφάνεια και **3,09** στα
# βαθύτερα, με αλατότητα 35,7–37,4 PSU και κορεσμό O₂ 118 %. Σε στήλη αυτής της αλατότητας το
# ρυθμιστικό σύστημα ανθρακικών ΔΕΝ επιτρέπει pH 3,09 — είναι **αστοχία ηλεκτροδίου**. Το
# 5,90 τέντωνε τον άξονα του /data σε 5,5–9,5 και συμπίεζε το πραγματικό 7,9–8,6 στο πάνω τρίτο.
#
# ΤΑ ΟΡΙΑ ΕΙΝΑΙ ΦΥΣΙΚΑ, ΟΧΙ ΣΤΑΤΙΣΤΙΚΑ. Δεν κόβουν ακραίες αλλά αληθινές τιμές· κόβουν τιμές
# που η θαλασσινή στήλη δεν μπορεί να έχει. Και ΔΕΝ ΣΒΗΝΟΥΝ ΤΙΠΟΤΑ: γράφουν qc="suspect",
# όπως ακριβώς κάνει το `80` §4 («το qc σημαίνει, δεν σβήνει»). Η τιμή μένει στο JSON και
# εμφανίζεται μόνο με το checkbox των σημασμένων τιμών.
PLAUSIBLE = {
    "ph": (6.5, 9.2),            # θαλασσινό νερό· εκβολικό φτάνει 7,0 — τα 6,5 είναι γενναιόδωρα
    "temp_c": (-2.0, 35.0),
    "salinity_psu": (0.0, 42.0),
    "do_mg_l": (0.0, 20.0),
    "do_pct": (0.0, 200.0),
    "cond_s_m": (0.0, 7.0),
    "secchi_m": (0.0, 40.0),
}


# ── ΑΠΑΓΟΡΕΥΣΕΙΣ ΚΑΙ ΣΗΜΑΝΣΕΙΣ ΕΚΒΥ ΑΠΟ ΤΟ `24`, ΟΧΙ ΑΠΟ ΤΟΝ BUILDER ──────────────────────────
# (α) ΔΕΝ ΜΠΑΙΝΟΥΝ ΚΑΘΟΛΟΥ: δύο μεταβλητές που το /data δημοσίευε ως έγκυρες ενώ το `24` τις
#     απαγορεύει κατηγορηματικά σε οθόνη. Δοκιμάστηκε πρώτα η «ήπια» λύση — όλα τα σημεία
#     qc="suspect" — και απορρίφθηκε: το διάγραμμα κρύβει ό,τι δεν είναι valid, άρα 10 γραμμές
#     διαθεσιμότητας θα έγραφαν «ΜΕΤΡΗΣΗ pH SP1 · 38» πάνω από ΑΔΕΙΟ διάγραμμα, χωρίς λόγο. Μια
#     σειρά που δεν επιτρέπεται να σχεδιαστεί δεν επιτρέπεται ούτε να μετρηθεί ως διαθέσιμη.
EKBY_EXCLUDE = {
    "ph": "docs/24 §2.22(β) «Καμία τιμή pH» — το 2016 δίνει 50 % εκτός 7,0–9,0 (docs/70 §12.3)",
    "do_pct": "docs/24 §2.35(α) — ο κορεσμός της πηγής είναι σε αναφορά γλυκού νερού· "
              "δεν ξαναμπαίνει πριν από επανυπολογισμό με δική του γραμμή στο §2",
}
# (β) ΜΠΑΙΝΟΥΝ ΣΗΜΑΣΜΕΝΑ: μερική σήμανση, ώστε η σειρά να σχεδιάζεται (2017–2019) και τα
#     σημασμένα να φαίνονται με το checkbox. Δεν σβήνονται (`80` §4)· η σειρά κουβαλά `qc_note`.
#     (έτη ή None = όλα, λόγος)
EKBY_SUSPECT: dict[str, tuple[set[str] | None, str]] = {
    **{p: ({"2016"}, "Θρεπτικά ΕΚΒΥ: οι τιμές του 2016 σημασμένες — δεν είναι στην ίδια κλίμακα με "
                     "το 2017–2019, αιτία άγνωστη (docs/24 §2.44).")
       for p in ("no3", "no2", "nh4", "po4", "sio4")},
}

# Τι σημαίνει «ένα δείγμα ανά ημερομηνία» σε κάθε αρχείο ΕΚΒΥ — δεν είναι το ίδιο παντού.
EKBY_DEPTH_NOTE = {
    "ctd": "ρηχότερο δείγμα του προφίλ ανά ημερομηνία",
    "chlorophyll": "δείγμα επιφάνειας (βάθος μη δηλωμένο)",
    "nutrients": "βάθος δειγματοληψίας μη δηλωμένο στην πηγή",
}


def qc_plausible(par: str, v: float, qc: str) -> str:
    lo, hi = PLAUSIBLE.get(par, (float("-inf"), float("inf")))
    return "suspect" if not (lo <= v <= hi) else qc


def num(x: str):
    x = (x or "").strip().replace(",", ".")
    if not x:
        return None
    try:
        return float(x)
    except ValueError:
        return None


def add(series, key, meta, pts):
    if len(pts) < 3:
        return
    pts.sort(key=lambda p: p["t"])
    series[key] = dict(meta, n=len(pts), start=pts[0]["t"], end=pts[-1]["t"], points=pts)


def main() -> int:
    series: dict[str, dict] = {}

    # ── 1. ΟΛΘ — in situ, αραιό (εργαστηριακές δειγματοληψίες) ────────────────────────
    # ⚠ ΔΙΠΛΗ ΜΕΤΡΗΣΗ (διορθώθηκε 2026-09-13). Η είσοδος ήταν το `olth_pdf_measurements.csv`, που
    # κρατά ΔΙΠΛΑ-ΔΙΠΛΑ τις γραμμές xlsx (1.344) και PDF (1.280) των ΙΔΙΩΝ δειγμάτων — και τις 1.280
    # κοινές (ημερομηνία, σταθμός, παράμετρος) τις μετρούσε δύο φορές: 762 σημεία αντί για 391,
    # 58 «μη ανιχνεύσιμα» αντί για 29. Οι xlsx γραμμές δεν έχουν ετικέτα σταθμού, άρα τα διπλά
    # κατέληγαν όλα στον ψευδο-σταθμό «μη αναγραφόμενος» (96 σημεία σε 21 ημερομηνίες).
    # ΤΩΡΑ: το `olth_measurements.csv` — το ΑΠΟΔΙΠΛΑΣΙΑΣΜΕΝΟ προϊόν του `import_olth.py` (κλειδί
    # ημερομηνία × σταθμός × παράμετρος· xlsx κατά προτίμηση, PDF μόνο όπου το xlsx λείπει ή
    # διορθώθηκε, `source_doc`), με σταθμό ταυτισμένο μέσω fingerprint τιμών (`station_key`).
    # Ο builder ΔΕΝ ξαναφτιάχνει δική του λογική αποδιπλασιασμού: διαβάζει αυτήν του importer.
    rows = list(csv.DictReader((ROOT / "data" / "curated" / "olth_measurements.csv").open(encoding="utf-8")))
    g = defaultdict(list)
    # ⚠ ΤΟ «ΜΗ ΑΝΙΧΝΕΥΣΙΜΟ» ΔΕΝ ΕΦΤΑΝΕ ΠΟΤΕ ΣΤΟ qc. Ο κλάδος `below_detection` υπήρχε αλλά ήταν
    # **νεκρός κώδικας**: κάθε censored γραμμή έχει ΚΕΝΟ `value` (το `value_raw` λέει «Μή
    # ανιχνεύσιμο»), άρα κοβόταν ως None στη γραμμή από πάνω — πριν καν εξεταστεί το `censor`.
    # Στα **Αιωρούμενα στερεά** (μετά τον αποδιπλασιασμό) 29 από 84 δείγματα δεν φτάνουν στην
    # οθόνη, και 20 από αυτά δεν έχουν καν δηλωμένο όριο ανίχνευσης — δηλαδή ΔΕΝ γίνεται να
    # σχεδιαστούν ούτε ως «κάτω από X». ΔΕΝ τα εφευρίσκουμε. Τα **μετράμε** (`censored`, και
    # `censored_no_limit` για όσα δεν έχουν όριο) και το πλήθος πάει στον πίνακα διαθεσιμότητας.
    # Αλλιώς η σειρά έχει συστηματική μεροληψία προς τα πάνω: δείχνει μόνο τις ημέρες που η
    # ουσία ΗΤΑΝ ανιχνεύσιμη.
    censored: dict[tuple[str, str], int] = defaultdict(int)
    censored_no_limit: dict[tuple[str, str], int] = defaultdict(int)
    for r in rows:
        v = num(r["value"])
        # ΤΟ «—» ΔΕΝ ΕΙΝΑΙ ΤΟΠΟΘΕΣΙΑ. Κενό `station_label_canonical` σημαίνει ότι ο σταθμός ΔΕΝ
        # ταυτίστηκε (192 γραμμές, 3 εκθέσεις 2023–2024). Αυτό λέγεται με λόγια, όχι με σύμβολο.
        par, st = r["parameter"], r["station_label_canonical"] or "σταθμός μη αναγραφόμενος στο έγγραφο"
        if par not in VAR:
            continue
        if v is None:
            if (r.get("censor") or "").strip() in ("<", "lt"):
                censored[(par, st)] += 1
                if num(r.get("detection_limit")) is None:
                    censored_no_limit[(par, st)] += 1
            continue
        g[(par, st)].append(dict(t=r["sampled_at"][:10], v=v, qc=qc_plausible(par, v, "valid")))
    for (par, st), pts in g.items():
        add(series, f"olth|{par}|{st}", dict(
            censored=censored.get((par, st), 0),
            censored_no_limit=censored_no_limit.get((par, st), 0),
            variable=par, label=VAR[par][0], unit=VAR[par][1], location=st,
            dataset="ΟΛΘ Α.Ε. — φυσικοχημικά", source="in_situ", render="points",
            resolution="δειγματοληψίες, μη τακτικές",
            provider="https://www.thpa.gr/", licence="CC BY-SA 4.0",
        ), pts)

    # ── 2. ΕΚΒΥ — in situ ────────────────────────────────────────────────────────────
    # ⚠ ΤΑ ΕΚΒΥ ΕΙΝΑΙ ΚΑΤΑΚΟΡΥΦΑ ΠΡΟΦΙΛ, ΟΧΙ ΧΡΟΝΟΣΕΙΡΕΣ.
    # Μια δειγματοληψία δίνει **7–20 τιμές σε 7–20 βάθη την ίδια ημέρα** (π.χ. LEYKOS PYRGOS
    # temp_c: 7 τιμές, 1 ημερομηνία, βάθη 0,5–3,5 m). Αν μπουν όλες σε χρονοσειρά, η σειρά
    # φαίνεται **σχεδόν ημερήσια** ενώ είναι μία επίσκεψη — ακριβώς το ψέμα «παρακολουθούμε
    # συνεχώς» που ο κανόνας των αραιών σειρών υπάρχει για να εμποδίσει.
    # Πιάστηκε από τον δικό μας φύλακα `semantics.test.ts`, όχι με το μάτι.
    #
    # ΛΥΣΗ: μία τιμή ανά ημερομηνία — η **ρηχότερη**, δηλαδή η επιφανειακή, που είναι και η
    # μόνη συγκρίσιμη με δορυφόρο και με τον μελλοντικό μας αισθητήρα στο 1 m.
    #
    # ΚΑΙ ΤΡΙΑ ΣΦΑΛΜΑΤΑ ΣΤΟΝ ΙΔΙΟ ΒΡΟΧΟ (διορθώθηκαν 2026-09-13, έλεγχος δημόσιων ισχυρισμών):
    #  (1) `dup_of`: οι αντιγραμμένες από μήνα σε μήνα χειρόγραφες τιμές (`70` §12.4) έφταναν στην
    #      οθόνη. Το `24` §2.22 είναι κατηγορηματικό: «Καμία τιμή με dup_of δεν φτάνει σε οθόνη».
    #      Κόβονται ΠΡΙΝ την επιλογή ρηχότερου, ώστε να μην «κερδίζει» το αντίγραφο.
    #  (2) `qc_flag` του importer αγνοούνταν ⇒ τώρα γίνεται qc="suspect" (σημαίνει, δεν σβήνει).
    #  (3) Βάθος 0,0 m ΕΦΕΥΡΙΣΜΕΝΟ: χλωροφύλλη και θρεπτικά δεν έχουν `depth_m`, και το `or 0.0`
    #      έδινε σε όλα «0 m» — άρα δείγμα ΠΥΘΜΕΝΑ χλωροφύλλης μπορούσε να επιλεγεί ως «ρηχότερο»
    #      (7 ημερομηνίες). Τώρα: χωρίς `depth_m` κρατιέται μόνο `depth_class` επιφάνειας (ή κενό,
    #      για τα θρεπτικά), και το `depth` ΔΕΝ γράφεται — άγνωστο βάθος δεν είναι 0.
    # ΚΑΙ Η ΑΚΡΙΒΕΙΑ ΗΜΕΡΟΜΗΝΙΑΣ: `date_precision="month"` περνά στο σημείο, γιατί το «01» των
    # μηνιαίων αρχείων είναι ετικέτα μήνα, όχι ημέρα δειγματοληψίας.
    rows = list(csv.DictReader((ROOT / "data" / "curated" / "ekby_measurements.csv").open(encoding="utf-8")))
    prof = defaultdict(list)
    ds_of: dict[str, str] = {}
    for r in rows:
        v = num(r["value"])
        par = r["parameter"]
        if v is None or par not in VAR or par in EKBY_EXCLUDE or not r.get("date") or r.get("dup_of"):
            continue
        dep = num(r.get("depth_m"))
        if dep is None and (r.get("depth_class") or "") not in ("surface", ""):
            continue
        ds_of[par] = r["dataset"]
        prof[(par, r["station"], r["date"][:10])].append(dict(
            depth=dep, v=v, flag=(r.get("qc_flag") or "").strip(),
            month=(r.get("date_precision") == "month")))
    g = defaultdict(list)
    for (par, st, day), vals in prof.items():
        vals.sort(key=lambda x: (x["depth"] is None, x["depth"] or 0.0))
        top = vals[0]
        qc = "suspect" if top["flag"] else "valid"
        why = EKBY_SUSPECT.get(par)
        if why and (why[0] is None or day[:4] in why[0]):
            qc = "suspect"
        pt = dict(t=day, v=top["v"], qc=qc_plausible(par, top["v"], qc))
        if top["depth"] is not None:
            pt.update(depth=round(top["depth"], 2), n_depths=len(vals))
        if top["month"]:
            pt["date_precision"] = "month"
        g[(par, st)].append(pt)
    for (par, st), pts in g.items():
        meta = dict(
            variable=par, label=VAR[par][0], unit=VAR[par][1], location=st,
            dataset="ΕΚΒΥ — παρακολούθηση", source="in_situ", render="points",
            resolution="δειγματοληψίες, μη τακτικές · " + EKBY_DEPTH_NOTE[ds_of[par]],
            provider="https://www.ekby.gr/", licence="ODbL",
        )
        if par in EKBY_SUSPECT:
            meta["qc_note"] = EKBY_SUSPECT[par][1]
        add(series, f"ekby|{par}|{st}", meta, pts)

    # ── 3. Αέρας ΟΛΘ — ημερήσιο, συνεχές ⇒ γραμμή ───────────────────────────────────
    rows = list(csv.DictReader((ROOT / "data" / "curated" / "air_pm_measurements.csv").open(encoding="utf-8")))
    g = defaultdict(list)
    for r in rows:
        v = num(r["value"])
        if v is None or r["parameter"] not in VAR:
            continue
        g[(r["parameter"], r["station_label"])].append(dict(
            t=r["date"][:10], v=v, qc=QC_MAP.get((r.get("qc") or "").strip(), "valid")))
    for (par, st), pts in g.items():
        add(series, f"airpm|{par}|{st}", dict(
            variable=par, label=VAR[par][0], unit=VAR[par][1], location=st,
            # ΜΕΤΡΗΣΗ, ΟΧΙ ΜΕΤΕΩΡΟΛΟΓΙΑ. Είναι όργανο in situ του ΟΛΘ στην Πύλη 10Α, 3.143 ημερήσιες
            # τιμές — και το /explore το ονομάζει ήδη «η πυκνότερη σειρά μέτρησης του έργου».
            # Το `source` λέει ΠΩΣ παρήχθη η τιμή, το `render` ΠΟΣΟ πυκνή είναι: ανεξάρτητα πεδία.
            dataset="ΟΛΘ Α.Ε. — σωματίδια", source="in_situ", render="line",
            resolution="ημερήσιο",
            provider="https://www.thpa.gr/", licence="CC BY-SA 4.0",
        ), pts)

    # ── 3β. ERA5 στον μυχό — Η ΠΥΚΝΟΤΕΡΗ ΣΕΙΡΑ ΠΟΥ ΕΧΕΙ ΤΟ ΕΡΓΟ, ΚΑΙ ΗΤΑΝ ΕΚΤΟΣ ΚΑΤΑΛΟΓΟΥ
    # 93.576 ωριαίες γραμμές, 2016-01-01 → 2026-09-03, **ΜΗΔΕΝ κενά** σε έξι μεταβλητές.
    # Δεν είναι μέτρηση: είναι **αναανάλυση** σε πλέγμα, και φέρει `source="meteorology"`.
    # ΗΜΕΡΗΣΙΑ ΣΥΝΑΘΡΟΙΣΗ, ΟΧΙ ΩΡΙΑΙΑ: 93.576 σημεία σε ένα διάγραμμα δεν διαβάζονται, και το
    # αρχείο σειράς θα ήταν μεγαλύτερο από όλο τον υπόλοιπο κατάλογο. Η ωριαία ανάλυση μένει
    # στο `data/external/` για ανάλυση — η οθόνη δείχνει ημερήσιο.
    era5 = ROOT / "data" / "external" / "openmeteo" / "mychos_hourly.csv"
    # ΤΟ ΜΟΝΟ INPUT ΕΚΤΟΣ GIT — ΚΑΙ ΓΙ' ΑΥΤΟ ΔΕΝ ΕΠΙΤΡΕΠΕΤΑΙ ΝΑ ΛΕΙΠΕΙ ΣΙΩΠΗΛΑ.
    # Ένα `if exists()` χωρίς φραγή θα παρήγαγε κατάλογο 122 σειρών αντί για 125, με λιγότερες
    # παρατηρήσεις, και οι αριθμοί της οθόνης θα μίκραιναν χωρίς να το πει κανείς. Ο κατάλογος
    # και οι σειρές είναι **committed artifacts**: παράγονται τοπικά, όπου το `data/external/`
    # υπάρχει, και ταξιδεύουν σε git. Το CI δεν τα ξαναφτιάχνει.
    if not era5.exists() and "--allow-missing-era5" not in sys.argv:
        raise SystemExit(
            f"ΣΦΑΛΜΑ: λείπει {era5.relative_to(ROOT)} — ο κατάλογος θα έβγαινε ΜΙΚΡΟΤΕΡΟΣ\n"
            "        χωρίς να φανεί πουθενά. Τρέξε το από μηχάνημα που έχει το data/external/,\n"
            "        ή ρητά με --allow-missing-era5 αν όντως θέλεις κατάλογο χωρίς ERA5.")
    if era5.exists():
        daily: dict[tuple[str, str], list[float]] = defaultdict(list)
        for r in csv.DictReader(era5.open(encoding="utf-8")):
            day = r["time"][:10]
            for col, par in (("temperature_2m", "air_temp_c"), ("wind_speed_10m", "wind_ms"),
                             ("precipitation", "precip_mm")):
                v = num(r.get(col))
                if v is not None:
                    daily[(par, day)].append(v)
        g = defaultdict(list)
        for (par, day), vals in daily.items():
            # Βροχή: ΑΘΡΟΙΣΜΑ. Θερμοκρασία/άνεμος: ΜΕΣΟΣ. Ένας κοινός τελεστής θα ήταν λάθος
            # και για τα δύο — 24 μέσοι όροι βροχής δεν είναι η βροχή της ημέρας.
            v = sum(vals) if par == "precip_mm" else sum(vals) / len(vals)
            g[par].append(dict(t=day, v=round(v, 2), qc="valid", n_hours=len(vals)))
        for par, pts in g.items():
            add(series, f"era5|{par}|mychos", dict(
                variable=par, label=ERA5_LABEL[par][0], unit=ERA5_LABEL[par][1],
                location="Μυχός Θερμαϊκού — πλέγμα ERA5",
                dataset="ERA5 μέσω Open-Meteo archive", source="meteorology", render="line",
                resolution="ημερήσιο, από ωριαία (μέσος· άθροισμα για βροχή)",
                provider="https://open-meteo.com/",
                licence="CC BY 4.0 — αναφορά με σύνδεσμο",
            ), pts)

    # ── 4. Μοντέλο Copernicus — μηνιαίο, από τα derived patterns ────────────────────
    rows = list(csv.DictReader((ROOT / "data" / "derived" / "patterns" / "a1_monthly_anomalies.csv").open(encoding="utf-8")))
    g = defaultdict(list)
    ga = defaultdict(list)
    for r in rows:
        if r["cell_id"] != "r04c07" or r["var"] not in VAR or int(r["n_days"]) < 28:
            continue
        t = f'{r["year"]}-{int(r["month"]):02d}-15'
        g[r["var"]].append(dict(t=t, v=round(float(r["mean"]), 3), qc="valid"))
        ga[r["var"]].append(dict(t=t, v=round(float(r["anom"]), 3), qc="valid"))
    for par, pts in g.items():
        base = dict(
            variable=par, label=VAR[par][0], unit=VAR[par][1],
            location="Κελί μοντέλου r04c07 — 19,5 km από το σημείο",
            dataset="Copernicus MEDSEA reanalysis", source="model", render="line",
            resolution="μηνιαίος μέσος",
            provider="https://data.marine.copernicus.eu/", licence="Copernicus Marine — απαιτεί αναφορά",
        )
        add(series, f"model|{par}|r04c07", base, pts)
        add(series, f"model|{par}_anom|r04c07",
            dict(base, variable=f"{par}_anom", label=f"{VAR[par][0]} — ανωμαλία",
                 anomaly=True, baseline="κλιματολογία 2019–2025 (7 έτη)"), ga[par])

    # ΜΙΑ ΣΕΙΡΑ ΑΝΑ ΑΡΧΕΙΟ. Ένα ενιαίο `series.json` ήταν **1,4 MB** — θα το κατέβαζε κάθε
    # επισκέπτης για να δει μία γραμμή. Ο explorer φορτώνει τον κατάλογο (μικρό) και ΜΟΝΟ τις
    # σειρές που επιλέγονται. Το όνομα αρχείου είναι hash του κλειδιού: τα κλειδιά έχουν
    # ελληνικά και `|`, που δεν είναι ασφαλή σε URL.
    import hashlib
    sdir = OUT / "series"
    if sdir.exists():
        for old_f in sdir.glob("*.json"):
            old_f.unlink()
    sdir.mkdir(parents=True, exist_ok=True)
    for k, v in series.items():
        h = hashlib.sha1(k.encode("utf-8")).hexdigest()[:12]
        v["id"] = h
        (sdir / f"{h}.json").write_text(json.dumps(v, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    OUT.mkdir(parents=True, exist_ok=True)

    catalog = [dict(key=k, **{x: y for x, y in v.items() if x != "points"}) for k, v in series.items()]
    catalog.sort(key=lambda c: (c["source"], c["label"], c["location"]))
    (OUT / "catalog.json").write_text(json.dumps(dict(
        meta=dict(
            generator="tools/build/build_data_catalog.py",
            note="Παράγεται τοπικά και ταξιδεύει σε git: το CI δεν ξαναχτίζει τον κατάλογο.",
            sparse_rule="render=points σημαίνει ΑΡΑΙΕΣ ΠΑΡΑΤΗΡΗΣΕΙΣ — ποτέ συνεχής γραμμή.",
        ), datasets=catalog), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    tot = sum(f.stat().st_size for f in (OUT / "series").glob("*.json"))
    print(f"✓ app/public/data/series/ — {len(series)} αρχεία, {tot:,} bytes σύνολο, "
          f"μέσο {tot // max(len(series), 1):,} B")
    print(f"✓ app/public/data/catalog.json — {len(catalog)} εγγραφές")
    by = defaultdict(int)
    for c in catalog:
        by[c["source"]] += 1
    print("  ανά κατηγορία πηγής:", dict(by))
    print("  μεταβλητές:", len({c["variable"] for c in catalog}), "· τοποθεσίες:", len({c["location"] for c in catalog}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
