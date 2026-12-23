#!/usr/bin/env python3
"""
E-05 — ο ΚΑΘΑΡΟΣ έλεγχος του βήματος προϊόντος στον MHW.

ΤΟ ΠΡΟΒΛΗΜΑ. Η σειρά των 39 ετών είναι **ένωση δύο downloads**: history 1987–2018 και pilot
2019–2026 (`a7_longterm.py` Q0). Στη ραφή υπάρχει μετρημένο **βήμα +0,07 °C**. Το κατώφλι MHW
όμως χτίζεται στη **WMO 30ετία 1991–2020** — που **περνάει πάνω από τη ραφή**: 28 έτη από το ένα
προϊόν, **2 από το άλλο**. Άρα το κατώφλι με το οποίο κρίνονται όλα τα έτη είναι μολυσμένο.

Η μέχρι σήμερα απόδοση (`docs/24` §2.4) ήταν **έμμεση**: μετακίνησε το κατώφλι κατά +0,07 °C και
είδε 218 → 209 ημέρες, «±9 ημέρες». Αυτό υποθέτει ότι το βήμα περνά **ολόκληρο** στο κατώφλι.
Δεν περνά: μόνο 2 από τα 30 έτη της βάσης είναι από το νέο προϊόν.

Ο ΚΑΘΑΡΟΣ ΕΛΕΓΧΟΣ (E-05), τρεις βάσεις, **ίδια σειρά αξιολόγησης** ώστε να αλλάζει ΜΟΝΟ η βάση:

  A  `wmo_1991_2020`      1991–2020 — 28 έτη history + **2 pilot**   ← η σημερινή, μολυσμένη
  B  `clean_1989_2018`    1989–2018 — **30 έτη, μόνο history**       ← ίδιο μήκος, καθαρή
  C  `trunc_1991_2018`    1991–2018 — 28 έτη, μόνο history           ← ίδιο παράθυρο με την A
                                                                       μείον τα 2 μολυσμένα έτη

Αξιολόγηση **μόνο 1987–2018** (history only) και στις τρεις: ό,τι διαφορά βγει είναι **του
κατωφλιού**, όχι της σειράς. Η B−A χωρίζει «άλλο προϊόν» από «άλλο παράθυρο»· η C−A απομονώνει
τα δύο μολυσμένα έτη με σταθερό παράθυρο.

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/analysis/s6_mhw_clean.py
Έξοδος: data/derived/patterns/s6_*.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a7_longterm as A  # noqa: E402  — ΞΑΝΑΧΡΗΣΙΜΟΠΟΙΕΙ hobday_clim/mhw_events, δεν τα αντιγράφει
import common as C  # noqa: E402

OUT = C.ROOT / "data" / "derived" / "patterns"
EVAL0, EVAL1 = 1987, 2018  # μόνο history — καμία ημέρα από το pilot download
BASELINES = {
    "wmo_1991_2020": (1991, 2020),
    "clean_1989_2018": (1989, 2018),
    "trunc_1991_2018": (1991, 2018),
    # D: ΙΔΙΟ παράθυρο με την A, αλλά με τα 2019-2020 **διορθωμένα** κατά −step (το μετρημένο
    # βήμα του κελιού, `a7_join_check.csv`). Η A−D είναι το **καθαρό** μερίδιο του βήματος
    # προϊόντος· ό,τι μένει στην A−C είναι πραγματική θερμότητα των δύο ετών.
    "stepfix_1991_2020": (1991, 2020),
}
STEP_CSV = C.ROOT / "data" / "derived" / "patterns" / "a7_join_check.csv"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    thetao = A.load_long("thetao")
    jc = pd.read_csv(STEP_CSV)
    step_of = dict(zip(jc[jc["var"] == "thetao"].cell_id, jc[jc["var"] == "thetao"].step_2019))
    cells = list(C.cells().cell_id)
    print(f"κελιά {len(cells)} · αξιολόγηση {EVAL0}–{EVAL1} (μόνο history)")

    thr_rows, day_rows = [], []
    for cid in cells:
        s = A.cell_series(thetao, "thetao", cid)
        s_eval = s[(s.index.year >= EVAL0) & (s.index.year <= EVAL1)]
        per: dict[str, np.ndarray] = {}
        for name, (b0, b1) in BASELINES.items():
            src = s
            if name == "stepfix_1991_2020":
                src = s.copy()
                m = src.index.year.isin((2019, 2020))
                src[m] = src[m] - step_of[cid]
            clim, thr, _ = A.hobday_clim(src, list(range(b0, b1 + 1)))
            per[name] = thr
            ev = A.mhw_events(s_eval, clim, thr)
            d = A._days_by_year(s_eval, ev, clim)
            d = d[d.year.between(EVAL0, EVAL1)]
            for r in d.itertuples():
                day_rows.append(dict(cell_id=cid, baseline=name, year=int(r.year),
                                     mhw_days=int(r.mhw_days),
                                     complete_year=bool(r.complete_year)))
        thr_rows.append(dict(
            cell_id=cid,
            thr_mean_wmo=float(per["wmo_1991_2020"].mean()),
            thr_mean_clean=float(per["clean_1989_2018"].mean()),
            thr_mean_trunc=float(per["trunc_1991_2018"].mean()),
            d_clean_minus_wmo=float((per["clean_1989_2018"] - per["wmo_1991_2020"]).mean()),
            d_trunc_minus_wmo=float((per["trunc_1991_2018"] - per["wmo_1991_2020"]).mean()),
            d_clean_minus_trunc=float((per["clean_1989_2018"] - per["trunc_1991_2018"]).mean()),
            step_2019_C=float(step_of[cid]),
            thr_mean_stepfix=float(per["stepfix_1991_2020"].mean()),
            d_stepfix_minus_wmo=float((per["stepfix_1991_2020"] - per["wmo_1991_2020"]).mean()),
        ))

    thr = pd.DataFrame(thr_rows).round(4)
    thr.to_csv(OUT / "s6_threshold_shift.csv", index=False)
    days = pd.DataFrame(day_rows)
    days.to_csv(OUT / "s6_mhw_days_by_baseline.csv", index=False)

    # ── ημέρες ανά έτος, οι τρεις βάσεις δίπλα-δίπλα (μέσος όρος κελιών) ──────
    w = (days[days.complete_year]
         .pivot_table(index="year", columns="baseline", values="mhw_days", aggfunc="mean")
         .round(2))
    w["clean_minus_wmo"] = (w["clean_1989_2018"] - w["wmo_1991_2020"]).round(2)
    w["trunc_minus_wmo"] = (w["trunc_1991_2018"] - w["wmo_1991_2020"]).round(2)
    w["stepfix_minus_wmo"] = (w["stepfix_1991_2020"] - w["wmo_1991_2020"]).round(2)
    w.reset_index().to_csv(OUT / "s6_days_by_year.csv", index=False)

    # ── ΕΥΡΗΜΑΤΑ ──────────────────────────────────────────────────────────────
    print("\nΜΕΤΑΤΟΠΙΣΗ ΚΑΤΩΦΛΙΟΥ (°C, μέσος 366 doy, 37 κελιά):")
    print(f"  clean(1989-2018) − wmo(1991-2020): {thr.d_clean_minus_wmo.mean():+.4f} "
          f"[{thr.d_clean_minus_wmo.min():+.4f}, {thr.d_clean_minus_wmo.max():+.4f}]")
    print(f"  trunc(1991-2018) − wmo(1991-2020): {thr.d_trunc_minus_wmo.mean():+.4f} "
          f"[{thr.d_trunc_minus_wmo.min():+.4f}, {thr.d_trunc_minus_wmo.max():+.4f}]")
    print(f"  clean − trunc (μόνο το παράθυρο):  {thr.d_clean_minus_trunc.mean():+.4f}")
    print(f"  stepfix − wmo (ΜΟΝΟ το βήμα):      {thr.d_stepfix_minus_wmo.mean():+.4f} "
          f"[{thr.d_stepfix_minus_wmo.min():+.4f}, {thr.d_stepfix_minus_wmo.max():+.4f}]  "
          f"(βήμα κελιού: {thr.step_2019_C.mean():+.4f} °C)")

    dd = w["clean_minus_wmo"]
    dt = w["trunc_minus_wmo"]
    print(f"\nΗΜΕΡΕΣ MHW/ΕΤΟΣ, {EVAL0}–{EVAL1} (μέσος 37 κελιών, {len(w)} έτη):")
    print(f"  wmo   μέσος {w['wmo_1991_2020'].mean():.1f}")
    print(f"  clean μέσος {w['clean_1989_2018'].mean():.1f}  → διαφορά "
          f"{dd.mean():+.2f} ημ./έτος [{dd.min():+.1f}, {dd.max():+.1f}]")
    print(f"  trunc μέσος {w['trunc_1991_2018'].mean():.1f}  → διαφορά "
          f"{dt.mean():+.2f} ημ./έτος [{dt.min():+.1f}, {dt.max():+.1f}]")
    ds = w["stepfix_minus_wmo"]
    print(f"  stepfix μέσος {w['stepfix_1991_2020'].mean():.1f}  → διαφορά "
          f"{ds.mean():+.2f} ημ./έτος [{ds.min():+.1f}, {ds.max():+.1f}]  ← ΜΟΝΟ το βήμα")
    worst = dd.abs().idxmax()
    print(f"  χειρότερο έτος: {worst} ({dd[worst]:+.1f} ημέρες)")
    print(f"\nCSV → {OUT}/s6_*.csv")


if __name__ == "__main__":
    main()
