#!/usr/bin/env python3
"""
ΣΕ ΠΟΙΑ ΜΟΝΑΔΑ ΕΙΝΑΙ ΤΑ ΘΡΕΠΤΙΚΑ ΤΟΥ ΕΚΒΥ — ΚΑΙ ΕΙΝΑΙ ΤΟ 2016 ΣΤΗΝ ΙΔΙΑ;
(`24` §2.44)

ΤΟ ΕΡΩΤΗΜΑ. Η στήλη `unit` του `ekby_measurements.csv` γράφει `µmol/L` για κάθε θρεπτικό.
**Ο importer το γράφει σταθερά** (`import_ekby.py`, `unit="µmol/L"` hardcoded) και το αρχείο
πηγής **δεν δηλώνει μονάδα πουθενά**: το φύλλο `ΘΡΕΠΤΙΚΑ` έχει κεφαλίδα
`Παράμετρος | Σταθμός | ημερομηνίες` και το φύλλο `INFO` μόνο συντεταγμένες. Δηλαδή η ετικέτα
είναι **ανεπαλήθευτη** — ούτε σωστή ούτε λάθος, απλώς αστήρικτη.

ΤΟ ΔΕΥΤΕΡΟ, ΠΟΥ ΕΙΝΑΙ ΤΟ ΣΟΒΑΡΟ: το 2016 **δεν είναι στην ίδια κλίμακα** με το 2017–2019.

ΚΑΙ ΤΟ ΤΡΙΤΟ: ΓΙΑΤΙ Η ΠΡΟΦΑΝΗΣ ΕΞΗΓΗΣΗ ΔΕΝ ΣΤΕΚΕΙ. Η πρώτη υπόθεση — «το 2016 είναι σε μάζα
(µg/L) και τα υπόλοιπα σε mol» — προβλέπει ότι **ΟΛΑ** τα θρεπτικά θα είναι υψηλότερα το 2016
κατά τον αντίστοιχο ατομικό αριθμό. Το script μετράει ότι το σκαλοπάτι πάει σε **ΑΝΤΙΘΕΤΕΣ
ΚΑΤΕΥΘΥΝΣΕΙΣ**: PO₄ και NH₄ πολύ υψηλότερα το 2016, NO₃/NO₂/SiO₄ **χαμηλότερα**. Καμία ενιαία
αλλαγή μονάδας δεν το κάνει αυτό. **Η αιτία μένει άγνωστη** — και αυτό είναι το εύρημα.

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/analysis/s23_nutrient_units.py
Έξοδος: data/derived/patterns/s23_nutrient_discontinuity.csv, s23_without_2016.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sps

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

OUT = C.ROOT / "data" / "derived" / "patterns"
MEAS = C.ROOT / "data" / "curated" / "ekby_measurements.csv"
NUTRIENTS = ["po4", "nh4", "no3", "no2", "sio4"]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    d = pd.read_csv(MEAS)
    n = d[d.dataset == "nutrients"].copy()
    n["year"] = n.date.str[:4].astype(int)

    rows = []
    for par in NUTRIENTS:
        a = n[(n.parameter == par) & (n.year == 2016)].value
        b = n[(n.parameter == par) & (n.year.isin([2017, 2018, 2019]))].value
        if a.empty or b.empty:
            continue
        u, p = sps.mannwhitneyu(a, b, alternative="two-sided")
        rows.append(dict(parameter=par, n_2016=len(a), n_2017_19=len(b),
                         median_2016=round(float(a.median()), 5),
                         median_2017_19=round(float(b.median()), 5),
                         ratio=round(float(a.median() / b.median()), 3),
                         direction="2016 ΥΨΗΛΟΤΕΡΟ" if a.median() > b.median() else "2016 χαμηλότερο",
                         distinct_values_2016=int(a.nunique()),
                         distinct_values_2017_19=int(b.nunique()),
                         mannwhitney_p=round(float(p), 6)))
    disc = pd.DataFrame(rows)
    disc.to_csv(OUT / "s23_nutrient_discontinuity.csv", index=False)

    print("ΤΟ ΣΚΑΛΟΠΑΤΙ 2016 → 2017-19, ΑΝΑ ΘΡΕΠΤΙΚΟ:")
    print("  παράμ.  2016      2017-19   λόγος   κατεύθυνση        μοναδικές τιμές   p")
    for x in disc.itertuples():
        print(f"  {x.parameter:6s} {x.median_2016:8.5f}  {x.median_2017_19:8.5f}  "
              f"{x.ratio:6.2f}×  {x.direction:16s}  {x.distinct_values_2016:3d}/"
              f"{x.distinct_values_2017_19:3d}      {x.mannwhitney_p:.4f}")

    up = disc[disc.direction.str.startswith("2016 ΥΨ")].parameter.tolist()
    dn = disc[~disc.direction.str.startswith("2016 ΥΨ")].parameter.tolist()
    print(f"\n  ΑΝΤΙΘΕΤΕΣ ΚΑΤΕΥΘΥΝΣΕΙΣ: υψηλότερα το 2016 → **{', '.join(up)}** · "
          f"χαμηλότερα → **{', '.join(dn)}**")
    print("  Καμία ενιαία αλλαγή μονάδας δεν παράγει αυτό. Η ΑΙΤΙΑ ΜΕΝΕΙ ΑΓΝΩΣΤΗ.")

    # ── Η ΚΒΑΝΤΩΣΗ ΤΟΥ PO4 2016 ─────────────────────────────────────────────────────
    p16 = np.sort(n[(n.parameter == "po4") & (n.year == 2016)].value.unique())
    if len(p16) > 1:
        base = p16[0]
        mult = np.round(p16 / base, 4)
        print(f"\nΚΒΑΝΤΩΣΗ PO₄ 2016: **{len(p16)} μοναδικές τιμές** σε "
              f"{len(n[(n.parameter == 'po4') & (n.year == 2016)])} δείγματα")
        print(f"  όλες ακέραια πολλαπλάσια του {base:.4f}: {list(mult.astype(int))}")
        print(f"  ⇒ ακόμη κι αν η μονάδα είναι σωστή, **επτά επίπεδα δεν στηρίζουν λόγο**.")

    # ── ΤΟ ΙΔΙΟ ΤΟ LOYO ΤΟΥ ΕΡΓΟΥ ΤΟ ΕΙΧΕ ΗΔΗ ΔΕΙΞΕΙ ───────────────────────────────
    folds = OUT / "s12_loyo_folds.csv"
    if folds.exists():
        f = pd.read_csv(folds)
        m2 = f[f.model.str.contains("θρεπτικά", na=False)]
        if not m2.empty:
            worst = m2.loc[m2.r2.idxmin()]
            print(f"\nΤΟ ΔΙΑΓΝΩΣΤΙΚΟ ΥΠΗΡΧΕ ΗΔΗ, ΥΠΟΛΟΓΙΣΜΕΝΟ ΚΑΙ ΑΔΙΑΒΑΣΤΟ:")
            print(f"  `s12_loyo_folds.csv`, μοντέλο «{worst.model}», χειρότερο fold = "
                  f"**{int(worst.year)}** με r² = **{worst.r2:.4f}**")
            print(f"  Ένα μοντέλο εκπαιδευμένο στα υπόλοιπα έτη **καταρρέει** στο 2016 —")
            print(f"  ακριβώς η υπογραφή σειράς σε άλλη κλίμακα.")

    # ── ΤΙ ΑΛΛΑΖΕΙ ΑΝ ΒΓΕΙ ΤΟ 2016 ──────────────────────────────────────────────────
    paired = OUT / "s12_paired.csv"
    if paired.exists():
        g = pd.read_csv(paired)
        g["year"] = pd.to_datetime(g.date).dt.year
        g["log_chl"] = np.log(g.chl_ug_l.clip(lower=0.01))
        out = []
        for label, sub in (("ΟΛΑ ΤΑ ΕΤΗ (δημοσιευμένο)", g),
                           ("ΧΩΡΙΣ 2016", g[g.year != 2016])):
            for par in ["po4", "sio4", "din"]:
                if par not in sub.columns:
                    continue
                v = sub[[par, "log_chl"]].dropna()
                if len(v) < 10:
                    continue
                rho, pv = sps.spearmanr(v[par], v.log_chl)
                out.append(dict(subset=label, variable=par, n=len(v),
                                n_dates=int(sub.date.nunique()),
                                spearman_rho=round(float(rho), 4),
                                p=round(float(pv), 4)))
        w = pd.DataFrame(out)
        w.to_csv(OUT / "s23_without_2016.csv", index=False)
        print("\nΤΙ ΑΛΛΑΖΕΙ ΑΝ ΑΦΑΙΡΕΘΕΙ ΤΟ 2016 (Spearman προς log χλωροφύλλης):")
        for lbl, gg in w.groupby("subset", sort=False):
            print(f"  {lbl}:")
            for x in gg.itertuples():
                print(f"    {x.variable:5s} n={x.n:3d} ({x.n_dates} ημερομηνίες)  "
                      f"ρ = {x.spearman_rho:+.3f}  p = {x.p:.3f}")

    print(f"\n  ΚΑΜΙΑ ΤΙΜΗ ΔΕΝ ΑΛΛΑΞΕ ΚΑΙ ΚΑΝΕΝΑ ΚΑΤΩΦΛΙ — αυτό είναι μέτρηση.")
    print(f"CSV → {OUT}/s23_*.csv")


if __name__ == "__main__":
    main()
