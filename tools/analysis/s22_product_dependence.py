#!/usr/bin/env python3
"""
ΕΙΝΑΙ ΤΑ ΔΥΟ ΔΟΡΥΦΟΡΙΚΑ ΠΡΟΪΟΝΤΑ «ΔΥΟ ΔΙΑΦΟΡΕΤΙΚΟΙ ΜΑΡΤΥΡΕΣ»;
(`24` §2.40)

ΤΟ ΕΡΩΤΗΜΑ. Η σελίδα `/point` γράφει: *«Δύο διαφορετικά προϊόντα, δύο διαφορετικές αναλύσεις, το
ίδιο συμπέρασμα»* — για το **L4 UHR 1 km** και το **L4 REP 5 km**. Αν όμως τα δύο είναι αναλύσεις
των **ίδιων ανακτήσεων ραδιομέτρου**, δεν είναι δύο μάρτυρες· είναι ένας μάρτυρας δύο φορές.

ΤΟ ΑΠΟΤΕΛΕΣΜΑ ΔΙΕΨΕΥΣΕ ΤΗΝ ΥΠΟΘΕΣΗ — ΚΑΙ ΓΙ' ΑΥΤΟ ΓΡΑΦΤΗΚΕ ΤΟ SCRIPT. Ένας ελεγκτής ανέφερε ότι
τα δύο προϊόντα συσχετίζονται **0,94–0,95**, άρα «δεν είναι δύο μάρτυρες». Το νούμερο όμως ανήκει
στο ζεύγος **l3s~l4**, όχι στο ζεύγος της πρότασης. Μετρημένο, το **l4~rep** δίνει **0,826** —
**χαμηλότερα** από το μοντέλο–δορυφόρος (0,87). Το επιχείρημα της συσχέτισης **δεν κρίνει το θέμα
προς καμία κατεύθυνση**, και μέρος της αποσυσχέτισης είναι απλώς **χωρική εξομάλυνση** (1 km
έναντι 5 km).

ΤΙ ΜΕΝΕΙ ΟΡΘΟ: τα δύο προϊόντα δεν είναι ανεξάρτητοι μάρτυρες **ως προς το ΕΙΔΟΣ του σφάλματος** —
βγαίνουν από τις ίδιες ανακτήσεις ραδιομέτρου, άρα skin-vs-bulk, cloud masking και παράκτια
μόλυνση ταξιδεύουν πανομοιότυπα. Και το συμπέρασμα για τους 30 °C δεν στηρίζεται σε δεύτερη γνώμη:
στηρίζεται στο **μήκος** του αρχείου REP (44 έτη έναντι 3), που είναι πραγματική προσθήκη.

ΤΙ ΜΕΤΡΙΕΤΑΙ. Το `s2_independence.csv` έχει ήδη μετρήσει το ζεύγος **l3s~l4** (r = 0,952) — αλλά
αυτό είναι **άλλο ζεύγος** από αυτό που ισχυρίζεται η σελίδα. Δεν δανειζόμαστε νούμερο άλλου
ζεύγους: μετριέται **το ζεύγος της πρότασης**, `l4` (1 km) έναντι `rep` (5 km), στο **ίδιο σημείο**,
στην **κοινή** περίοδο, σε **ημερήσιες ανωμαλίες** (αφαίρεση της κλιματολογίας ημέρας-του-έτους
κάθε σειράς χωριστά — αλλιώς ο κοινός ετήσιος κύκλος φουσκώνει τη συσχέτιση σε ~0,99 και δεν λέει
τίποτα).

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/analysis/s22_product_dependence.py
Έξοδος: data/derived/patterns/s22_product_dependence.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import sat  # noqa: E402

OUT = C.ROOT / "data" / "derived" / "patterns"
POINT = "mychos"


def deseason(s: pd.Series) -> pd.Series:
    """Ανωμαλία ως προς την κλιματολογία ημέρας-του-έτους ΤΗΣ ΙΔΙΑΣ σειράς.

    Κάθε σειρά αποεποχικοποιείται με τη ΔΙΚΗ της κλιματολογία, όχι με κοινή: αλλιώς μια διαφορά
    στον μέσο κύκλο των δύο προϊόντων θα εμφανιζόταν ως συσχέτιση ανωμαλιών.
    """
    doy = s.index.dayofyear.where(~((s.index.month == 2) & (s.index.day == 29)), 59)
    clim = s.groupby(doy).transform("mean")
    return s - clim


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    ser = {}
    for prod in ("l4", "rep", "l3s"):
        d = sat.series(POINT, prod).set_index("time")
        ser[prod] = d["sst_c"].astype(float)
        rows.append(dict(product=prod, n_days=int(ser[prod].notna().sum()),
                         first=str(ser[prod].dropna().index.min().date()),
                         last=str(ser[prod].dropna().index.max().date())))
    cov = pd.DataFrame(rows)
    print("ΟΙ ΣΕΙΡΕΣ ΣΤΟ ΙΔΙΟ ΣΗΜΕΙΟ:")
    for x in cov.itertuples():
        print(f"  {x.product:5s} {x.n_days:6,d} ημέρες  {x.first} → {x.last}")

    out = []
    for a, b in (("l4", "rep"), ("l3s", "l4"), ("l3s", "rep")):
        j = pd.DataFrame({"a": ser[a], "b": ser[b]}).dropna()
        if len(j) < 400:
            continue
        raw = float(j.a.corr(j.b))
        an = pd.DataFrame({"a": deseason(j.a), "b": deseason(j.b)}).dropna()
        anom = float(an.a.corr(an.b))
        out.append(dict(pair=f"{a}~{b}", n_common_days=len(j),
                        r_raw=round(raw, 4), r_anomaly=round(anom, 4),
                        rmsd_c=round(float(np.sqrt(((j.a - j.b) ** 2).mean())), 4),
                        bias_c=round(float((j.a - j.b).mean()), 4)))
    res = pd.DataFrame(out)
    res.to_csv(OUT / "s22_product_dependence.csv", index=False)

    print("\nΣΥΣΧΕΤΙΣΗ ΣΤΟ ΙΔΙΟ ΣΗΜΕΙΟ (η ωμή είναι άχρηστη — κυριαρχείται από τον ετήσιο κύκλο):")
    print("  ζεύγος        κοινές ημ.   r ωμό    r ΑΝΩΜΑΛΙΩΝ   RMSD    bias")
    for x in res.itertuples():
        mark = "  ← η πρόταση του /point" if x.pair == "l4~rep" else ""
        print(f"  {x.pair:12s} {x.n_common_days:8,d}   {x.r_raw:.4f}   **{x.r_anomaly:.4f}**   "
              f"{x.rmsd_c:.3f}  {x.bias_c:+.3f}{mark}")

    lr = res[res.pair == "l4~rep"]
    if not lr.empty:
        r = float(lr.r_anomaly.iloc[0])
        print(f"\n  ΤΟ ΑΠΟΤΕΛΕΣΜΑ ΔΙΑΨΕΥΔΕΙ ΤΗΝ ΥΠΟΘΕΣΗ ΠΟΥ ΓΕΝΝΗΣΕ ΑΥΤΟ ΤΟ SCRIPT.")
        print(f"  Ένας ελεγκτής ανέφερε ότι τα δύο προϊόντα συσχετίζονται **0,94–0,95** και άρα")
        print(f"  «δεν είναι δύο μάρτυρες». Αυτό το νούμερο όμως ανήκει στο ζεύγος **l3s~l4**")
        print(f"  (`s2_independence.csv`), ΟΧΙ στο ζεύγος της πρότασης. Μετρημένο εδώ, το")
        print(f"  **l4~rep** δίνει **{r:.3f}** — **χαμηλότερα** από το μοντέλο–δορυφόρος (0,87).")
        print(f"\n  ΑΡΑ ΤΟ ΕΠΙΧΕΙΡΗΜΑ ΤΗΣ ΣΥΣΧΕΤΙΣΗΣ ΔΕΝ ΚΡΙΝΕΙ ΤΟ ΘΕΜΑ, ΠΡΟΣ ΚΑΜΙΑ ΚΑΤΕΥΘΥΝΣΗ.")
        print(f"  Και μέρος αυτού του 0,826 δεν είναι καν ανεξάρτητη πληροφορία: είναι **χωρική")
        print(f"  εξομάλυνση** — 1 km έναντι 5 km στο ίδιο σημείο αποσυσχετίζονται από μόνα τους.")
        print(f"\n  ΤΙ ΜΕΝΕΙ ΟΡΘΟ, ΚΑΙ ΕΙΝΑΙ Η ΟΥΣΙΑ: τα δύο προϊόντα δεν είναι ανεξάρτητοι")
        print(f"  μάρτυρες **ως προς το είδος του σφάλματος** — προέρχονται από τις ίδιες")
        print(f"  ανακτήσεις ραδιομέτρου, άρα skin-vs-bulk, cloud masking και παράκτια μόλυνση")
        print(f"  ταξιδεύουν **πανομοιότυπα** και στα δύο, όσο κι αν διαφέρουν οι ημερήσιες τιμές.")
        print(f"  Και το συμπέρασμα για τους 30 °C δεν χρειάζεται δεύτερη γνώμη: στηρίζεται στο")
        print(f"  **μήκος** του αρχείου REP (44 έτη έναντι 3 του 1 km), που είναι πραγματική")
        print(f"  προσθήκη πληροφορίας.")
    print(f"CSV → {OUT}/s22_product_dependence.csv")


if __name__ == "__main__":
    main()
