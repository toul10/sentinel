#!/usr/bin/env python3
"""
Ευστάθεια στήλης νερού στα προφίλ CTD ΕΚΒΥ — ένας έλεγχος που κανείς δεν είχε κάνει.
(`BACKLOG` §Θ7, `24` §2.23 επιφύλαξη, `70` §12.6)

ΠΩΣ ΒΡΕΘΗΚΕ. Επαληθεύοντας ισχυρισμό subagent για σφάλμα στήλης στο DO, τυπώθηκε **ολόκληρο**
το προφίλ SP4 της 20/7/2021 — αυτό από το οποίο βγαίνει το δημοσιευμένο **1,04 mg/L**. Ο
πυθμένας του ήταν ταυτόχρονα **θερμότερος και γλυκύτερος** από τα μεσαία βάθη:

    10,97 m   T 24,25 °C   S 39,97   σ₀ 27,33
    15,00 m   T 27,81 °C   S 35,11   σ₀ 22,54     ← 4,79 kg/m³ ΕΛΑΦΡΥΤΕΡΟ

Νερό 4,8 kg/m³ ελαφρύτερο **κάτω** από βαρύτερο δεν στέκει: η στήλη θα ανατρεπόταν σε λεπτά.
Δεν είναι ωκεανογραφία — είναι **αριθμητικό αδύνατο**, άρα πρόβλημα μέτρησης.

ΤΙ ΕΛΕΓΧΕΙ. Το σ₀ (potential density anomaly, TEOS-10 μέσω `gsw`) κάθε προφίλ με ≥4 σημεία και
βάθος ≥8 m, και καταγράφει τη **χειρότερη αρνητική βαθμίδα** ανάμεσα σε διαδοχικά σημεία.

ΤΙ ΔΕΝ ΣΗΜΑΙΝΕΙ ΓΙΑ ΤΗΝ ΥΠΟΞΙΑ. **Το 1,04 mg/L δεν καταρρίπτεται.** Το `do_mg_l` και το `do_pct`
μετρώνται από το **ίδιο** όργανο και είναι μεταξύ τους συνεπή: στους 27,8 °C και 35,1 PSU ο
κορεσμός είναι ≈6,4 mg/L, άρα 1,04 mg/L ≈ **16,2 %** έναντι **15,4 %** που γράφει το αρχείο. Και
η συνέπεια **δεν σπάει** αν η αλατότητα είναι λάθος: με S = 39 ο κορεσμός γίνεται 6,2 και το
ποσοστό 16,8 %. Το συμπέρασμα «υπάρχει υποξία» είναι **ανθεκτικό** στο σφάλμα αλατότητας.
Αυτό που γίνεται αβέβαιο είναι **σε τι νερό** μετρήθηκε: πιθανότερη εξήγηση είναι το όργανο μέσα
στο **νεφελώδες στρώμα πυθμένα** ή αγωγιμόμετρο φραγμένο με ίζημα (διαβάζει **χαμηλή** αλατότητα).
Και τα δύο συμβαίνουν **ακριβώς εκεί** όπου το οξυγόνο είναι όντως χαμηλότερο — δηλαδή η μέτρηση
είναι μάλλον αληθινή αλλά **στη διεπιφάνεια ιζήματος-νερού**, όχι στην ελεύθερη στήλη.

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/analysis/s14_profile_stability.py
Έξοδος: data/derived/patterns/s14_*.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import gsw
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

OUT = C.ROOT / "data" / "derived" / "patterns"
SRC = C.ROOT / "data" / "curated" / "ekby_measurements.csv"
LON, LAT = 22.90, 40.63          # κέντρο των σταθμών· το σ₀ είναι αναίσθητο σε αυτό
MIN_POINTS, MIN_DEPTH = 4, 8.0
THRESHOLDS = (0.05, 0.20, 0.50, 1.00, 2.00)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    d = pd.read_csv(SRC)
    ctd = d[(d.dataset == "ctd") & (d.dup_of.isna() | (d.dup_of == ""))
            & (d.parameter != "depth_m")]
    piv = ctd.pivot_table(index=["station", "date", "depth_m"], columns="parameter",
                          values="value")
    piv.columns.name = None
    piv = piv.reset_index().dropna(subset=["temp_c", "salinity_psu"])

    rows = []
    for (st, dt), g in piv.groupby(["station", "date"]):
        g = g.sort_values("depth_m")
        if len(g) < MIN_POINTS or g.depth_m.max() < MIN_DEPTH:
            continue
        SA = gsw.SA_from_SP(g.salinity_psu.values, g.depth_m.values, LON, LAT)
        CT = gsw.CT_from_t(SA, g.temp_c.values, g.depth_m.values)
        dz = np.diff(gsw.sigma0(SA, CT))
        rows.append(dict(station=st, date=dt, n_points=len(g),
                         max_depth_m=float(g.depth_m.max()),
                         worst_step=float(dz.min()),
                         total_inversion=float(-dz[dz < 0].sum()) if (dz < 0).any() else 0.0))
    r = pd.DataFrame(rows).sort_values("worst_step")
    r.round(4).to_csv(OUT / "s14_profile_stability.csv", index=False)

    summ = [dict(threshold_kg_m3=t, n_profiles=int((r.worst_step < -t).sum()),
                 pct=round(100.0 * (r.worst_step < -t).sum() / len(r), 1))
            for t in THRESHOLDS]
    pd.DataFrame(summ).to_csv(OUT / "s14_inversion_summary.csv", index=False)

    print(f"προφίλ ελεγμένα (≥{MIN_POINTS} σημεία, ≥{MIN_DEPTH:.0f} m): {len(r)}")
    for s in summ:
        print(f"  αντιστροφή > {s['threshold_kg_m3']:4.2f} kg/m³ : "
              f"{s['n_profiles']:3}/{len(r)} = {s['pct']:4.1f} %")
    print(f"\nδιάμεσος χειρότερης βαθμίδας: {r.worst_step.median():.3f} kg/m³")
    print("\nΤΑ ΕΞΙ ΧΕΙΡΟΤΕΡΑ:")
    for x in r.head(6).itertuples():
        print(f"  {x.station:5s} {x.date}  χειρότερο βήμα {x.worst_step:+6.2f} · "
              f"σύνολο {x.total_inversion:5.2f} kg/m³ · βάθος {x.max_depth_m:5.2f} m")

    hyp = r[(r.station == "SP4") & (r.date == "2021-07-20")]
    if len(hyp):
        rank = int((r.worst_step <= hyp.worst_step.iloc[0]).sum())
        print(f"\nΤΟ ΠΡΟΦΙΛ ΤΗΣ ΔΗΜΟΣΙΕΥΜΕΝΗΣ ΥΠΟΞΙΑΣ (SP4, 20/7/2021) ΕΙΝΑΙ ΤΟ "
              f"**{rank}ο ΧΕΙΡΟΤΕΡΟ** από {len(r)}.")
        print("  Το 1,04 mg/L ΔΕΝ καταρρίπτεται (do_mg_l και do_pct είναι συνεπή, και η συνέπεια")
        print("  αντέχει ακόμη κι αν η αλατότητα είναι λάθος). Αβέβαιο γίνεται το ΠΟΥ: πιθανότατα")
        print("  στη διεπιφάνεια ιζήματος-νερού, όχι στην ελεύθερη στήλη. Δες docstring.")
    by_year = r[r.worst_step < -0.5].groupby(r.date.str[:4]).size()
    print(f"\nαντιστροφές > 0,5 ανά έτος: {by_year.to_dict()} — **συστηματικό, όχι μεμονωμένο**")
    print(f"\nCSV → {OUT}/s14_*.csv")


if __name__ == "__main__":
    main()
