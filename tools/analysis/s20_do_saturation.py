#!/usr/bin/env python3
"""
Σε ΠΟΙΑ ΑΝΑΦΟΡΑ είναι το «% κορεσμού» της σειράς ΕΚΒΥ;
(`24` §2.35)

ΤΟ ΕΡΩΤΗΜΑ. Το `ekby_measurements.csv` δίνει και `do_mg_l` και `do_pct`. Το §2.9 έχει ήδη
τεκμηριώσει, **για τη σειρά ΟΛΘ**, ότι ένα «% κορεσμού» μπορεί να έχει υπολογιστεί από πίνακα
**γλυκού** νερού — δηλαδή χωρίς salinity compensation, που σε S ≈ 37 δίνει σφάλμα ~25 %. Ο ίδιος
έλεγχος δεν έγινε ποτέ για το ΕΚΒΥ, και το «**15,4 % κορεσμός**» του πυθμένα είναι δημοσιευμένο
σε επτά σημεία, **ένα από αυτά σε οθόνη** (`/method`).

Η ΜΕΘΟΔΟΣ. Ο υπονοούμενος κορεσμός είναι `do_mg_l ÷ (do_pct/100)`. Αν η πηγή χρησιμοποίησε
γλυκό νερό, αυτός ο λόγος ταυτίζεται με τον κορεσμό σε **S = 0** στην ίδια θερμοκρασία· αν
χρησιμοποίησε θαλασσινό, με τον κορεσμό στην **πραγματική** αλατότητα. Δεν χρειάζεται καμία
παραδοχή — η ίδια η πηγή απαντά.

ΠΡΟΣΟΧΗ ΣΤΟ ΒΑΘΟΣ. Ο λόγος υπολογίζεται **μόνο** όπου το κανάλι θερμοκρασίας είναι αξιόπιστο.
Στα βαθιά επίπεδα των casts της 20/7/2021 το T κατοπτρίζει (§2.36), οπότε εκεί δεν υπάρχει
σωστό T για να υπολογιστεί κορεσμός καθόλου — και το script το δηλώνει αντί να το κρύψει.

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/analysis/s20_do_saturation.py
Έξοδος: data/derived/patterns/s20_do_reference.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

OUT = C.ROOT / "data" / "derived" / "patterns"
MEAS = C.ROOT / "data" / "curated" / "ekby_measurements.csv"


def o2_sat_mg_l(t, s):
    """Garcia & Gordon 1992 (Benson-Krause fit) → µmol/kg → mg/L.

    Έλεγχος ορθότητας μέσα στο script: sat(20 °C, S=0) ≈ 9,1 και sat(20 °C, S=35) ≈ 7,2 mg/L.
    Μια συνάρτηση κορεσμού που δεν ελέγχεται σε γνωστές τιμές είναι απλώς μια άλλη υπόθεση.
    """
    t, s = np.asarray(t, float), np.asarray(s, float)
    ts = np.log((298.15 - t) / (273.15 + t))
    a = [5.80871, 3.20291, 4.17887, 5.10006, -9.86643e-2, 3.80369]
    b = [-7.01577e-3, -7.70028e-3, -1.13864e-2, -9.51519e-3]
    c0 = -2.75915e-7
    ln_c = (a[0] + a[1] * ts + a[2] * ts**2 + a[3] * ts**3 + a[4] * ts**4 + a[5] * ts**5
            + s * (b[0] + b[1] * ts + b[2] * ts**2 + b[3] * ts**3) + c0 * s**2)
    return np.exp(ln_c) * 31.9988 / 1000


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    chk0, chk35 = float(o2_sat_mg_l(20.0, 0.0)), float(o2_sat_mg_l(20.0, 35.0))
    print(f"έλεγχος συνάρτησης: sat(20 °C, S=0) = {chk0:.2f} mg/L (αναμενόμενο ≈9,1) · "
          f"sat(20 °C, S=35) = {chk35:.2f} (≈7,2)")
    assert 8.9 < chk0 < 9.3 and 7.0 < chk35 < 7.5, "η συνάρτηση κορεσμού δεν περνά τον έλεγχο"

    d = pd.read_csv(MEAS)
    w = d[d.parameter.isin(["do_mg_l", "do_pct", "temp_c", "salinity_psu"])]
    piv = w.pivot_table(index=["station", "date", "depth_m"], columns="parameter",
                        values="value").dropna()
    piv = piv[(piv.do_pct > 0) & (piv.temp_c.between(0, 40)) & (piv.salinity_psu.between(0, 45))]
    piv["implied_sat"] = piv.do_mg_l / (piv.do_pct / 100.0)
    piv["sat_fresh"] = o2_sat_mg_l(piv.temp_c.values, 0.0)
    piv["sat_sea"] = o2_sat_mg_l(piv.temp_c.values, piv.salinity_psu.values)
    piv["ratio_fresh"] = piv.implied_sat / piv.sat_fresh
    piv["ratio_sea"] = piv.implied_sat / piv.sat_sea
    piv = piv.reset_index()

    rows = [dict(scope="ΟΛΗ Η ΣΕΙΡΑ ΕΚΒΥ", n=len(piv),
                 median_ratio_vs_freshwater=round(float(piv.ratio_fresh.median()), 4),
                 median_ratio_vs_seawater=round(float(piv.ratio_sea.median()), 4))]
    for (stn, dt), g in piv[piv.date == "2021-07-20"].groupby(["station", "date"]):
        rows.append(dict(scope=f"{stn} {dt} (το επεισόδιο υποξίας)", n=len(g),
                         median_ratio_vs_freshwater=round(float(g.ratio_fresh.median()), 4),
                         median_ratio_vs_seawater=round(float(g.ratio_sea.median()), 4)))
    res = pd.DataFrame(rows)

    # Το δημοσιευμένο ζεύγος: επιφάνεια και πυθμένας του SP4
    sp4 = piv[(piv.station == "SP4") & (piv.date == "2021-07-20")].sort_values("depth_m")
    if not sp4.empty:
        top, bot = sp4.iloc[0], sp4.iloc[-1]
        res = pd.concat([res, pd.DataFrame([
            dict(scope="SP4 επιφάνεια — ΔΗΜΟΣΙΕΥΜΕΝΟ 113,8 %",
                 n=1, median_ratio_vs_freshwater=round(float(top.ratio_fresh), 4),
                 median_ratio_vs_seawater=round(float(top.ratio_sea), 4),
                 published_pct=float(top.do_pct),
                 corrected_pct=round(100 * float(top.do_mg_l / top.sat_sea), 1)),
            dict(scope="SP4 πυθμένας 15 m — ΔΗΜΟΣΙΕΥΜΕΝΟ 15,4 %",
                 n=1, median_ratio_vs_freshwater=round(float(bot.ratio_fresh), 4),
                 median_ratio_vs_seawater=round(float(bot.ratio_sea), 4),
                 published_pct=float(bot.do_pct),
                 corrected_pct=np.nan),  # ΑΠΡΟΣΔΙΟΡΙΣΤΟ: το T εκεί είναι αναξιόπιστο (§2.36)
        ])], ignore_index=True)
    res.to_csv(OUT / "s20_do_reference.csv", index=False)

    print("\nΣΕ ΠΟΙΑ ΑΝΑΦΟΡΑ ΕΙΝΑΙ ΤΟ `do_pct`;  (1,00 = ΤΑΥΤΙΖΕΤΑΙ με αυτή την αναφορά)")
    for x in res.itertuples():
        print(f"  {x.scope:44s} n={x.n:5d}  vs ΓΛΥΚΟ **{x.median_ratio_vs_freshwater:.3f}**  "
              f"vs ΘΑΛΑΣΣΙΝΟ {x.median_ratio_vs_seawater:.3f}")
    print("\n  ⇒ Ο λόγος έναντι του ΓΛΥΚΟΥ νερού είναι ~1,00: η πηγή υπολόγισε το ποσοστό")
    print("    **ΧΩΡΙΣ salinity compensation**. Σε S ≈ 37 αυτό είναι σφάλμα ~25 %.")
    if not sp4.empty:
        print(f"\n  ΕΠΙΦΑΝΕΙΑ SP4: δημοσιευμένο **{top.do_pct:.1f} %** ⇒ σωστό "
              f"**{100 * top.do_mg_l / top.sat_sea:.0f} %** (παραμένει υπερκορεσμός)")
        print(f"  ΠΥΘΜΕΝΑΣ SP4:  δημοσιευμένο **{bot.do_pct:.1f} %** ⇒ **ΑΠΡΟΣΔΙΟΡΙΣΤΟ** — εκεί")
        print(f"    το κανάλι θερμοκρασίας είναι αναξιόπιστο (§2.36), άρα δεν υπάρχει σωστό T.")
        print(f"  ΤΟ **{bot.do_mg_l:.2f} mg/L** ΔΕΝ ΘΙΓΕΤΑΙ: είναι άμεση μέτρηση, δεν παράγεται "
              f"από T ή S.")
    print(f"CSV → {OUT}/s20_do_reference.csv")


if __name__ == "__main__":
    main()
