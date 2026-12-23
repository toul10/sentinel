#!/usr/bin/env python3
"""
E-10 — ΥΠΟΞΙΑ ΠΥΘΜΕΝΑ στο μοντέλο: υπάρχει, πότε, και πόσο μακριά μας.

ΓΙΑΤΙ ΥΠΑΡΧΕΙ (2026-09-09). Το `docs/24` §8 E-10 το έλεγε ωμά: «η υποξία πυθμένα — το φαινόμενο
που θα ρωτήσει πρώτο ένας ειδικός για τον Θερμαϊκό — δεν καλύπτεται: κατεβάσαμε μόνο το επίπεδο
1,018 m». Το `fetch_bottom.py` κατέβασε πλέον **και τα 17 επίπεδα 0–60 m** για το ίδιο bbox και
την ίδια περίοδο (2019-01-01…2026-07-31).

ΤΙ ΕΙΝΑΙ «ΠΥΘΜΕΝΑΣ» ΕΔΩ: **ανά κελί**, το βαθύτερο επίπεδο του μοντέλου που έχει τιμή. Ο κόλπος
είναι ρηχός και η βαθυμετρία κόβει διαφορετικά σε κάθε κελί (37 κελιά στην επιφάνεια, 1 στα
51,4 m) — σταθερό «βάθος πυθμένα» δεν υπάρχει και δεν επινοείται.

ΤΙ ΔΕΝ ΕΙΝΑΙ: μέτρηση. Είναι **ΜΟΝΤΕΛΟ** 4,2 km (`80` A2). Ο μυχός είναι mask στεριάς· τα υγρά
κελιά αρχίζουν ~19,5 km ΝΔ. Ό,τι λέγεται εδώ είναι υπόθεση για τον κόλπο, όχι εύρημα για το
σημείο του σταθμού — και **δεν** βγαίνει σε σελίδα χωρίς γραμμή στο `docs/24` §2.

ΚΑΤΩΦΛΙΑ (βιβλιογραφικά, `ASSUMED` ως προς την εφαρμογή τους εδώ):
  υποξία **< 2 mg/L** (= 62,5 mmol/m³) — ο κλασικός ορισμός (Diaz & Rosenberg)
  «χαμηλό» **< 2,8 mg/L** (= 87,5 mmol/m³) — το συχνό όριο διαχείρισης
  Μετατροπή: 1 mmol/m³ O₂ = 32 mg/m³ = **0,032 mg/L**.

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/analysis/s5_bottom_o2.py
Έξοδος: data/derived/patterns/s5_*.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

SRC = C.ROOT / "data" / "external" / "copernicus" / "bottom-o2" / "o2_profile.csv"
OUT = C.ROOT / "data" / "derived" / "patterns"
MMOL_TO_MGL = 0.032
HYPOXIA_MGL = 2.0
LOW_MGL = 2.8
SURFACE_DEPTH = 1.0182366


def reduce_profile() -> pd.DataFrame:
    """326 MB CSV → μία γραμμή ανά κελί-ημέρα. Διαβάζεται σε κομμάτια: το πλήρες αρχείο είναι
    ~9,4 εκατ. γραμμές και δεν χρειάζεται ποτέ ολόκληρο στη μνήμη."""
    cache = C.CACHE / "bottom_o2_reduced.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    if not SRC.exists():
        sys.exit(f"Λείπει {SRC} — τρέξε πρώτα tools/copernicus/fetch_bottom.py --var o2")
    parts = []
    for ch in pd.read_csv(SRC, parse_dates=["time"], chunksize=2_000_000):
        ch = ch.dropna(subset=["o2"])
        if ch.empty:
            continue
        ch = ch.rename(columns={"latitude": "lat", "longitude": "lon"})
        parts.append(ch)
    df = pd.concat(parts, ignore_index=True)
    df["cell_id"] = C.cell_id_of(df["lat"], df["lon"])
    df["o2_mgl"] = df["o2"] * MMOL_TO_MGL

    # πυθμένας = βαθύτερο επίπεδο ΜΕ τιμή, ανά κελί-ημέρα
    idx = df.groupby(["cell_id", "time"])["depth"].idxmax()
    bot = df.loc[idx, ["cell_id", "time", "depth", "o2_mgl"]].rename(
        columns={"depth": "bottom_depth_m", "o2_mgl": "bottom_o2_mgl"})
    sur = (df[np.isclose(df["depth"], SURFACE_DEPTH)]
           [["cell_id", "time", "o2_mgl"]].rename(columns={"o2_mgl": "surface_o2_mgl"}))
    n_lev = df.groupby(["cell_id", "time"], as_index=False).depth.size().rename(
        columns={"size": "n_levels"})
    out = bot.merge(sur, on=["cell_id", "time"], how="left").merge(
        n_lev, on=["cell_id", "time"], how="left")
    out["surface_minus_bottom_mgl"] = out.surface_o2_mgl - out.bottom_o2_mgl
    out = out.sort_values(["cell_id", "time"]).reset_index(drop=True)
    C.CACHE.mkdir(parents=True, exist_ok=True)
    out.to_parquet(cache, index=False)
    return out


def main() -> None:
    d = reduce_profile()
    OUT.mkdir(parents=True, exist_ok=True)
    print(f"κελιά {d.cell_id.nunique()} · ημέρες {d.time.nunique()} · γραμμές {len(d):,}")
    print(f"περίοδος {d.time.min().date()} → {d.time.max().date()}")

    # ── 1. ανά κελί: πόσο βαθιά φτάνει και τι οξυγόνο έχει εκεί ────────────────
    per = (d.groupby("cell_id", as_index=False)
           .agg(lat=("cell_id", "size"),  # placeholder, αντικαθίσταται παρακάτω
                bottom_depth_m=("bottom_depth_m", "median"),
                bottom_depth_max_m=("bottom_depth_m", "max"),
                n_days=("time", "nunique"),
                bottom_o2_mean=("bottom_o2_mgl", "mean"),
                bottom_o2_min=("bottom_o2_mgl", "min"),
                bottom_o2_p05=("bottom_o2_mgl", lambda s: s.quantile(0.05)),
                surface_o2_mean=("surface_o2_mgl", "mean"),
                strat_mean=("surface_minus_bottom_mgl", "mean"),
                strat_max=("surface_minus_bottom_mgl", "max")))
    cells = C.cells()[["cell_id", "lat", "lon"]]
    per = per.drop(columns="lat").merge(cells, on="cell_id", how="left")
    per["days_hypoxic"] = d[d.bottom_o2_mgl < HYPOXIA_MGL].groupby("cell_id").size().reindex(
        per.cell_id).fillna(0).astype(int).values
    per["days_low"] = d[d.bottom_o2_mgl < LOW_MGL].groupby("cell_id").size().reindex(
        per.cell_id).fillna(0).astype(int).values
    per = per[["cell_id", "lat", "lon", "n_days", "bottom_depth_m", "bottom_depth_max_m",
               "bottom_o2_mean", "bottom_o2_p05", "bottom_o2_min", "surface_o2_mean",
               "strat_mean", "strat_max", "days_hypoxic", "days_low"]].round(4)
    per.to_csv(OUT / "s5_bottom_by_cell.csv", index=False)

    # ── 2. εποχικός κύκλος: επιφάνεια vs πυθμένας ─────────────────────────────
    d["month"] = d.time.dt.month
    seas = (d.groupby("month", as_index=False)
            .agg(bottom_o2_mean=("bottom_o2_mgl", "mean"),
                 bottom_o2_p05=("bottom_o2_mgl", lambda s: s.quantile(0.05)),
                 bottom_o2_min=("bottom_o2_mgl", "min"),
                 surface_o2_mean=("surface_o2_mgl", "mean"),
                 strat_mean=("surface_minus_bottom_mgl", "mean"),
                 n=("bottom_o2_mgl", "size")).round(4))
    seas.to_csv(OUT / "s5_bottom_seasonal.csv", index=False)

    # ── 3. ανά έτος: ελάχιστα και ημέρες κάτω από κατώφλι ─────────────────────
    d["year"] = d.time.dt.year
    yr = (d.groupby("year", as_index=False)
          .agg(bottom_o2_min=("bottom_o2_mgl", "min"),
               bottom_o2_mean=("bottom_o2_mgl", "mean"),
               cell_days=("bottom_o2_mgl", "size"),
               cell_days_hypoxic=("bottom_o2_mgl", lambda s: int((s < HYPOXIA_MGL).sum())),
               cell_days_low=("bottom_o2_mgl", lambda s: int((s < LOW_MGL).sum())),
               strat_max=("surface_minus_bottom_mgl", "max")))
    yr["complete_year"] = yr.year.map(
        lambda y: bool(d[d.year == y].time.nunique() >= 360))
    # `70` §7.2: reanalysis έως 2025-07-31, interim μετά — το γράφουμε ΔΙΠΛΑ στο νούμερο.
    yr["product"] = yr.year.map(
        lambda y: "reanalysis" if y <= 2024 else ("mixed_re_interim" if y == 2025 else "interim"))
    yr.round(4).to_csv(OUT / "s5_bottom_by_year.csv", index=False)

    # ── 4. το βαθύτερο κελί, ημερήσια σειρά — εκεί εμφανίζεται πρώτα, αν εμφανιστεί ──
    deepest = per.sort_values("bottom_depth_m", ascending=False).iloc[0]
    num = ["bottom_depth_m", "bottom_o2_mgl", "surface_o2_mgl", "surface_minus_bottom_mgl"]
    ser = d[d.cell_id == deepest.cell_id][["time"] + num].copy()
    ser[num] = ser[num].round(4)   # ΟΧΙ .round() σε όλο το frame: το `time` είναι datetime
    ser.to_csv(OUT / "s5_bottom_deepest_series.csv", index=False)

    # ── ΕΥΡΗΜΑΤΑ ───────────────────────────────────────────────────────────────
    lo = d.bottom_o2_mgl.min()
    print(f"\nΕΛΑΧΙΣΤΟ O₂ πυθμένα σε ΟΛΟ το bbox και ΟΛΗ την περίοδο: {lo:.2f} mg/L")
    print(f"  κατώφλι υποξίας {HYPOXIA_MGL} mg/L → κελιά-ημέρες κάτω: "
          f"{int((d.bottom_o2_mgl < HYPOXIA_MGL).sum())} / {len(d):,}")
    print(f"  κατώφλι «χαμηλό» {LOW_MGL} mg/L → κελιά-ημέρες κάτω: "
          f"{int((d.bottom_o2_mgl < LOW_MGL).sum())} / {len(d):,}")
    print(f"\nβαθύτερο κελί: {deepest.cell_id} ({deepest.lat:.3f}/{deepest.lon:.3f}), "
          f"πυθμένας {deepest.bottom_depth_m:.1f} m, "
          f"O₂ πυθμένα μέσος {deepest.bottom_o2_mean:.2f}, ελάχιστο {deepest.bottom_o2_min:.2f} mg/L")
    worst = per.sort_values("bottom_o2_min").iloc[0]
    print(f"κελί με το χαμηλότερο O₂ πυθμένα: {worst.cell_id} "
          f"({worst.lat:.3f}/{worst.lon:.3f}), βάθος {worst.bottom_depth_m:.1f} m, "
          f"ελάχιστο {worst.bottom_o2_min:.2f} mg/L")
    m = seas.loc[seas.bottom_o2_mean.idxmin()]
    print(f"χειρότερος μήνας: {int(m.month)} — μέσο O₂ πυθμένα {m.bottom_o2_mean:.2f} mg/L, "
          f"P05 {m.bottom_o2_p05:.2f}, στρωμάτωση (επιφ.−πυθμ.) {m.strat_mean:+.2f} mg/L")
    print(f"\nΠΡΟΣΟΧΗ: ΜΟΝΤΕΛΟ 4,2 km. Ο μυχός είναι mask στεριάς· τα κελιά αυτά απέχουν ≥19,5 km.")
    print(f"CSV → {OUT}/s5_*.csv")


if __name__ == "__main__":
    main()
