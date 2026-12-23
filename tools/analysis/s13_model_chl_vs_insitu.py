#!/usr/bin/env python3
"""
Η χλωροφύλλη του μοντέλου έναντι μετρημένης — και το φράγμα που κρατά το ερώτημα ανοιχτό.
(`BACKLOG` §Η2d, `24` §2.28)

ΤΟ TASK ΖΗΤΟΥΣΕ «ίδιο σχήμα με το Η2a: bias ανά μήνα, `skill_vs_raw`, gate». **ΔΥΟ ΕΜΠΟΔΙΑ, ΚΑΙ
ΤΑ ΔΥΟ ΜΕΤΡΗΜΕΝΑ ΠΡΙΝ ΓΡΑΦΤΕΙ ΚΩΔΙΚΑΣ:**

1. **ΧΡΟΝΟΣ — 8 ΕΚΣΤΡΑΤΕΙΕΣ.** Η `chl` του MEDSEA ξεκινά **2019-01-01**· η χλωροφύλλη ΕΚΒΥ
   σταματά **2019-07**. Η τομή είναι **επτά μήνες**, 39 ζεύγη σε **8 εκστρατείες**. Ένα
   `bias ανά μήνα` πάνω σε 8 σημεία δίνει έναν αριθμό ανά μήνα από **μία** εκστρατεία, και ένα
   gate «≥10/12 μήνες» δεν έχει 12 μήνες να μετρήσει. **N_eff = 8.**

2. **ΧΩΡΟΣ — ΚΑΙ ΕΙΝΑΙ ΧΕΙΡΟΤΕΡΟ ΑΠ' Ο,ΤΙ ΣΤΟ Η2a.** Ισχύει το ίδιο: το κοντινότερο **υγρό**
   κελί είναι το `r04c07`, σε **14–21 km** από κάθε σταθμό (`24` §2.25). Αλλά η χλωροφύλλη
   **δεν** συμπεριφέρεται σαν τη θερμοκρασία: το `24` §2.27 μέτρησε βαθμίδα **2,6× σε 7,3 km**
   δύση→ανατολή. Σε ένα πεδίο που διπλασιάζεται μέσα σε 7 km, μια σύγκριση σε **20 km** δεν
   είναι θορυβώδης — είναι **άλλο μέγεθος**.

ΑΡΑ ΤΟ Η2d ΜΕΝΕΙ `[~]`, ΚΑΙ ΑΥΤΟ ΤΟ SCRIPT ΚΑΝΕΙ ΤΟ ΜΟΝΟ ΠΟΥ ΣΤΕΚΕΙ: καταγράφει **πόσο και
προς ποια κατεύθυνση** διαφέρουν οι δύο σειρές στους επτά μήνες που συνυπάρχουν, με το N_eff
δίπλα σε κάθε αριθμό. Δεν υπολογίζεται `skill_vs_raw`, δεν ενεργοποιείται κανένα gate.

ΤΟ ΕΥΡΗΜΑ ΠΟΥ ΑΞΙΖΕΙ ΠΑΡΑ ΤΟ ΜΙΚΡΟ ΔΕΙΓΜΑ: τον **Ιούνιο και Ιούλιο** το όργανο **ανεβαίνει** και
το μοντέλο **καταρρέει** — αντίθετη κατεύθυνση, όχι απλώς άλλο μέγεθος. Αυτό δεν είναι λεπτομέρεια:
το `FINDINGS_a3.md` εύρημα 1 («η εποχή bloom του μοντέλου είναι Φεβ–Μάι· Ιουλ–Σεπ η υπέρβαση είναι
**0 %** παντού») είναι ο prior πάνω στον οποίο στηρίζεται η εποχική εικόνα του έργου — και βγήκε
από **αυτή ακριβώς** τη σειρά.

ΜΟΝΑΔΕΣ: **1 mg/m³ = 1 µg/L**. Οι δύο σειρές είναι απευθείας συγκρίσιμες σε μέγεθος· η μετατροπή
είναι ταυτότητα και γράφεται ρητά ώστε να μη «διορθωθεί» κάποτε με συντελεστή.

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/analysis/s13_model_chl_vs_insitu.py
Έξοδος: data/derived/patterns/s13_*.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

OUT = C.ROOT / "data" / "derived" / "patterns"
SRC = C.ROOT / "data" / "curated" / "ekby_measurements.csv"
CELL = "r04c07"


def spearman(a: pd.Series, b: pd.Series) -> float:
    if len(a) < 3 or a.nunique() < 2 or b.nunique() < 2:
        return float("nan")
    return float(a.rank().corr(b.rank()))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    d = pd.read_csv(SRC)
    chl = d[(d.dataset == "chlorophyll") & (d.parameter == "chl_a_ug_l")
            & (d.dup_of.isna() | (d.dup_of == ""))
            & (d.depth_class.isin(["surface", "unknown"]))].copy()
    chl["date"] = pd.to_datetime(chl.date)

    m = C.at(C.load("chl"), "inner_nearest").groupby("time")["chl"].mean()
    # ΜΗΝΙΑΙΟΣ ΜΕΣΟΣ, ΟΧΙ ΗΜΕΡΗΣΙΑ ΤΙΜΗ: επτά από τις οκτώ εκστρατείες έχουν ημερομηνία
    # **ετικέτα μήνα** (`70` §12.5). Ίδια επιλογή με το `s10` στο στρώμα «μήνας».
    mm = m.groupby([m.index.year, m.index.month]).mean()

    span = pd.DataFrame([
        dict(key="model_first", value=str(m.index.min().date())),
        dict(key="model_last", value=str(m.index.max().date())),
        dict(key="insitu_first", value=str(chl.date.min().date())),
        dict(key="insitu_last", value=str(chl.date.max().date())),
        dict(key="overlap_months", value=len({(x.year, x.month) for x in chl.date}
                                             & set(mm.index))),
    ])
    span.to_csv(OUT / "s13_overlap.csv", index=False)
    print(f"μοντέλο `chl` {span.value[0]} → {span.value[1]} · "
          f"όργανο {span.value[2]} → {span.value[3]}")
    print(f"ΤΟ ΦΡΑΓΜΑ: η τομή είναι {span.value[4]} μήνες.")

    g = chl[["station", "date", "value"]].rename(columns={"value": "insitu_ug_l"})
    g["model_mg_m3"] = [mm.get((x.year, x.month), np.nan) for x in g.date]   # 1 mg/m³ = 1 µg/L
    g = g.dropna(subset=["model_mg_m3"])
    g["diff"] = g.insitu_ug_l - g.model_mg_m3
    g["ym"] = g.date.dt.strftime("%Y-%m")
    if g.empty:
        sys.exit("καμία επικάλυψη — δες s13_overlap.csv")

    n_eff = int(g.date.nunique())
    print(f"ζεύγη {len(g)} · εκστρατείες (N_eff) {n_eff} · σταθμοί {g.station.nunique()}")

    by = g.groupby("ym").agg(n=("insitu_ug_l", "size"), n_dates=("date", "nunique"),
                             insitu_median=("insitu_ug_l", "median"),
                             insitu_max=("insitu_ug_l", "max"),
                             model=("model_mg_m3", "first")).reset_index()
    by["ratio"] = by.insitu_median / by.model
    by.round(4).to_csv(OUT / "s13_by_month.csv", index=False)

    summary = pd.DataFrame([dict(
        cell=CELL, n=len(g), n_eff=n_eff,
        bias=float(g["diff"].mean()), mae=float(g["diff"].abs().mean()),
        rmse=float(np.sqrt((g["diff"] ** 2).mean())),
        insitu_median=float(g.insitu_ug_l.median()), model_median=float(g.model_mg_m3.median()),
        ratio_of_medians=float(g.insitu_ug_l.median() / g.model_mg_m3.median()),
        sd_insitu=float(g.insitu_ug_l.std()), sd_model=float(g.model_mg_m3.std()),
        sd_ratio=float(g.insitu_ug_l.std() / g.model_mg_m3.std()),
        rho=spearman(g.insitu_ug_l, g.model_mg_m3),
    )]).round(4)
    summary.to_csv(OUT / "s13_summary.csv", index=False)

    num = ["insitu_ug_l", "model_mg_m3", "diff"]
    outg = g.copy()
    for c in num:                      # ΟΧΙ .round() σε όλο το frame: το `date` είναι datetime
        outg[c] = outg[c].round(4)
    outg.to_csv(OUT / "s13_pairs.csv", index=False)

    print("\nΑΝΑ ΜΗΝΑ (μία εκστρατεία ο καθένας — N_eff 1, γι' αυτό ΔΕΝ είναι «bias ανά μήνα»):")
    for r in by.itertuples():
        arrow = "↑↑" if r.ratio >= 3 else ("↑" if r.ratio > 1 else "↓")
        print(f"  {r.ym}  n={r.n}  όργανο διάμ. {r.insitu_median:5.2f} (max {r.insitu_max:5.2f}) · "
              f"μοντέλο {r.model:5.2f}  → {r.ratio:5.2f}× {arrow}")
    s = summary.iloc[0]
    print(f"\nΣΥΝΟΛΙΚΑ (n={s.n}, N_eff={s.n_eff}):")
    print(f"  bias {s.bias:+.2f} µg/L · MAE {s.mae:.2f} · RMSE {s.rmse:.2f}")
    print(f"  διάμεσοι: όργανο {s.insitu_median:.2f} έναντι μοντέλο {s.model_median:.2f} "
          f"→ {s.ratio_of_medians:.2f}×")
    print(f"  σ: όργανο {s.sd_insitu:.2f} έναντι μοντέλο {s.sd_model:.2f} "
          f"→ το μοντέλο κινείται {s.sd_ratio:.1f}× λιγότερο")
    print(f"  Spearman ρ {s.rho:+.3f} — με N_eff {s.n_eff} δεν συμπεραίνεται τίποτε από αυτό μόνο.")
    jj = by[by.ym.str.endswith(("-06", "-07"))]
    if len(jj):
        print("\n  ΤΟ ΕΥΡΗΜΑ ΠΑΡΑ ΤΟ ΔΕΙΓΜΑ — ΑΝΤΙΘΕΤΗ ΚΑΤΕΥΘΥΝΣΗ ΤΟ ΚΑΛΟΚΑΙΡΙ:")
        for r in jj.itertuples():
            print(f"    {r.ym}: όργανο {r.insitu_median:.2f} µg/L, μοντέλο {r.model:.2f} "
                  f"({r.ratio:.1f}×)")
        print("    Το μοντέλο βάζει το ΕΛΑΧΙΣΤΟ του το καλοκαίρι (`FINDINGS_a3` εύρημα 1: "
              "Ιουλ–Σεπ\n    υπέρβαση 0 %). Το όργανο δείχνει το αντίθετο στους ίδιους μήνες.")
    # ── ΜΠΟΡΕΙ Η ΘΕΣΗ ΤΟΥ ΚΕΛΙΟΥ ΝΑ ΕΞΗΓΗΣΕΙ ΤΗ ΔΙΑΦΟΡΑ; ΟΧΙ ΟΛΟΚΛΗΡΗ ────────────
    cells = C.cells()
    cell = cells[cells.cell_id == CELL].iloc[0]
    stn = pd.read_csv(C.ROOT / "data" / "curated" / "ekby_stations.csv")
    pos = pd.DataFrame([
        dict(key="cell_lon", value=round(float(cell.lon), 4)),
        dict(key="cell_lat", value=round(float(cell.lat), 4)),
        dict(key="stations_lon_min", value=round(float(stn.lon.min()), 4)),
        dict(key="stations_lon_max", value=round(float(stn.lon.max()), 4)),
        dict(key="stations_lat_min", value=round(float(stn.lat.min()), 4)),
        dict(key="stations_lat_max", value=round(float(stn.lat.max()), 4)),
    ])
    pos.to_csv(OUT / "s13_cell_position.csv", index=False)
    print("\n  Η ΘΕΣΗ ΤΟΥ ΚΕΛΙΟΥ — ΟΙ ΔΥΟ ΑΞΟΝΕΣ ΔΕΙΧΝΟΥΝ ΑΝΤΙΘΕΤΑ, ΚΑΙ ΛΕΓΟΝΤΑΙ ΚΑΙ ΟΙ ΔΥΟ:")
    print(f"    ΜΗΚΟΣ: το κελί ({cell.lon:.3f}) είναι ΔΥΤΙΚΑ από ΟΛΟΥΣ τους σταθμούς "
          f"({stn.lon.min():.3f}–{stn.lon.max():.3f}).")
    print("           Η βαθμίδα του §2.27 λέει «δυτικότερα = πλουσιότερα» → προβλέπει το κελί")
    print("           **πλουσιότερο**. Μετρήθηκε φτωχότερο. Ο άξονας αυτός ΕΝΙΣΧΥΕΙ τη διαφορά.")
    print(f"    ΠΛΑΤΟΣ: το κελί ({cell.lat:.3f}) είναι ΝΟΤΙΑ όλων ({stn.lat.min():.3f}–"
          f"{stn.lat.max():.3f}), δηλαδή")
    print("           πιο ανοιχτά — και τα ανοιχτά νερά είναι τυπικά φτωχότερα. Ο άξονας αυτός")
    print("           ΕΞΗΓΕΙ μέρος της διαφοράς. **Πόσο, δεν μετριέται** με τα δεδομένα που")
    print("           υπάρχουν: δεν υπάρχουν σταθμοί σε ενδιάμεσο πλάτος για να βαθμονομηθεί.")
    print("    Συμπέρασμα που στέκει: η χωρική εξήγηση είναι **μεικτή** και δεν καλύπτει ένα")
    print("    χάσμα 10–12× τον Ιούνιο–Ιούλιο.")

    print("\n  ΔΕΝ υπολογίστηκε `skill_vs_raw` και ΔΕΝ ενεργοποιήθηκε κανένα gate: το C8 "
          "προϋποθέτει\n  σύγκριση σημείου-προς-σημείο και 12 μήνες. Δεν υπάρχουν ούτε το ένα "
          "ούτε το άλλο.")
    print(f"CSV → {OUT}/s13_*.csv")


if __name__ == "__main__":
    main()
