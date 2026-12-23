#!/usr/bin/env python3
"""
E-03 — τι κρύβει ο μέσος των τεσσάρων κελιών του `climatology.json`.

ΤΟ ΕΡΩΤΗΜΑ ΟΠΩΣ ΓΡΑΦΤΗΚΕ. Το `docs/24` §8 E-03 ρωτούσε για την **αλατότητα**: το `r04c05` είναι
το μόνο κελί της γραμμής με `friver > 0` και είναι ~0,4 PSU γλυκύτερο· να εξαιρεθεί ή όχι; Και
πρόσθετε ότι «η θερμοκρασία επηρεάζεται ελάχιστα» και ότι «δεν δείχνουμε αλατότητα ούτως ή άλλως
(N9), άρα είναι χαμηλής προτεραιότητας».

ΤΙ ΒΡΗΚΕ ΤΟ ΕΡΓΑΛΕΙΟ (2026-09-09). **Το δεύτερο σκέλος δεν ισχύει.** Η αλατότητα κουνιέται
ελάχιστα (+0,056 PSU στον ετήσιο μέσο), αλλά η **θερμοκρασία** — που **εμφανίζεται** — κουνιέται
**+0,34 °C τον Ιούνιο** και **+0,27 °C τον Μάιο**, γιατί το κελί του ποταμού είναι αισθητά
ψυχρότερο στην άνοιξη. Άρα το E-03 δεν είναι θέμα αλατότητας· είναι θέμα **του ίδιου του μέσου**.

ΔΕΝ ΑΛΛΑΖΕΙ ΤΙΠΟΤΑ ΕΔΩ. Το `climatology.json` μένει ως έχει· αυτό το script **μετράει** την
ευαισθησία ώστε η απόφαση (κρατάμε 4 κελιά ή 3;) να παρθεί με νούμερα. Είναι απόφαση owner —
αλλάζει τιμές που βγαίνουν σε οθόνη (`docs/24` §2.12).

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/analysis/s7_clim_cells.py
Έξοδος: data/derived/patterns/s7_clim_cell_sensitivity.csv
"""
from __future__ import annotations

import glob
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

OUT = C.ROOT / "data" / "derived" / "patterns"
# `friver`: ΕΠΟΧΙΚΟ ΠΛΑΙΣΙΟ ΜΟΝΤΕΛΟΥ — ΟΧΙ παρατηρούμενη παροχή. Ανακατασκευάζεται από τη δική του
# κλιματολογία ημέρας-του-έτους με R² = 0,99990· τα «γεγονότα» είναι 15–17 Απριλίου κάθε
# έτους. Ως δυναμικός predictor ισοδυναμεί με dummy μήνα (`24` §2.92).
RIVER_CELL = "r04c05"  # το μόνο κελί της γραμμής με friver > 0 (a2_river.py)


def row_of(kind: str, vars_: list[str]) -> pd.DataFrame:
    fs = glob.glob(str(C.EXT / f"climatology-{kind}" / "*.csv"))
    if len(fs) != 1:
        sys.exit(f"climatology-{kind}: περίμενα ένα CSV, βρήκα {len(fs)}")
    d = pd.read_csv(fs[0], parse_dates=["time"]).dropna(subset=[f"{vars_[0]}_avg"])
    d["month"] = d.time.dt.month
    lat = d.latitude.max()          # ίδια γραμμή με το build_climatology.py
    r = d[d.latitude == lat].copy()
    r["cell_id"] = C.cell_id_of(r.latitude, r.longitude)
    return r


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for kind, vars_ in [("phy", ["thetao", "so", "mlotst"]), ("bgc", ["chl", "no3", "o2"])]:
        r = row_of(kind, vars_)
        for var in vars_:
            p = r.pivot_table(index="month", columns="cell_id", values=f"{var}_avg")
            if RIVER_CELL not in p.columns:
                sys.exit(f"{var}: το {RIVER_CELL} λείπει από τη γραμμή ({list(p.columns)})")
            with_all = p.mean(axis=1)
            without = p.drop(columns=[RIVER_CELL]).mean(axis=1)
            for m in range(1, 13):
                rows.append(dict(
                    var=var, month=m,
                    mean_4cells=round(float(with_all[m]), 4),
                    mean_3cells_no_river=round(float(without[m]), 4),
                    diff=round(float(without[m] - with_all[m]), 4),
                    river_cell=round(float(p.loc[m, RIVER_CELL]), 4),
                    cell_spread=round(float(p.loc[m].max() - p.loc[m].min()), 4),
                ))
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "s7_clim_cell_sensitivity.csv", index=False)

    print(f"κελιά γραμμής: {sorted(row_of('phy', ['thetao']).cell_id.unique())}  "
          f"(κελί ποταμού: {RIVER_CELL})\n")
    for var in df["var"].unique():
        g = df[df["var"] == var]
        i = g["diff"].abs().idxmax()
        print(f"{var:7s} ετήσιος μέσος: 4 κελιά {g.mean_4cells.mean():9.4f} · "
              f"χωρίς ποταμό {g.mean_3cells_no_river.mean():9.4f} · "
              f"διαφορά {g.mean_3cells_no_river.mean() - g.mean_4cells.mean():+8.4f}  |  "
              f"μέγιστη μηνιαία {g.loc[i, 'diff']:+.4f} (μήνας {int(g.loc[i, 'month'])})")
    print("\nΤο εύρος των 4 κελιών (max−min) ανά μήνα, θερμοκρασία:")
    t = df[df["var"] == "thetao"]
    print("  " + " ".join(f"{int(r.month)}:{r.cell_spread:.2f}" for r in t.itertuples()))
    print(f"\nCSV → {OUT}/s7_clim_cell_sensitivity.csv")


if __name__ == "__main__":
    main()
