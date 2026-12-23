#!/usr/bin/env python3
"""
Δίνουν τα θρεπτικά προγνωστική αξία για τη χλωροφύλλη, πάνω από τη θερμοκρασία;
(`BACKLOG` §Η2c, `24` §2.27)

ΤΟ ΕΡΩΤΗΜΑ ΕΙΝΑΙ ΚΑΘΑΡΟ, ΚΑΙ ΓΙ' ΑΥΤΟ ΑΞΙΖΕΙ. Το `21` §2.4 δίνει στη θερμοκρασία βάρος 0,30
**και** το gate — είναι ο κυρίαρχος όρος του Bloom Risk. Το `s11` (§2.26) μέτρησε ότι ο δείκτης
δεν ταξινομεί, και ότι ο μόνος παράγοντας με σημάδι ήταν το θρεπτικό proxy (βροχή με lag).
Εδώ τα θρεπτικά είναι **μετρημένα**, όχι proxy: PO₄ / SiO₄ / NO₃ / NO₂ / NH₄ σε µmol/L.

ΑΝ τα μετρημένα θρεπτικά προβλέπουν χλωροφύλλη καλύτερα από τη θερμοκρασία, αυτό λέει κάτι για
το **πού πρέπει να πάει το βάρος** — αλλά **δεν το μετακινεί εδώ**: είναι απόφαση ιδιοκτήτη
(J10), όπως και το `f_temp`. Και δεν αλλάζει τον σχεδιασμό του node: θρεπτικά **δεν** μετρά και
δεν πρόκειται να μετρήσει. Η αξία του ερωτήματος είναι διαγνωστική.

Ο ΠΛΗΘΥΣΜΟΣ, ΚΑΙ ΓΙΑΤΙ ΕΔΩ Η ΜΗΝΙΑΙΑ ΑΚΡΙΒΕΙΑ ΔΕΝ ΕΙΝΑΙ ΕΜΠΟΔΙΟ. Στο `s11` η ετικέτα μήνα
απέκλειε 196 μετρήσεις, γιατί ο δείκτης έχει παράθυρα **3 ημερών, 72 ωρών και −10→−3 ημερών**:
μια μέτρηση αγνώστου ημέρας θα τα τροφοδοτούσε με μετεωρολογία λάθος εβδομάδων. Εδώ **δεν
υπάρχει κανένα παράθυρο**: θρεπτικά, χλωροφύλλη και θερμοκρασία προέρχονται από την **ίδια
εκστρατεία**, και το ζευγάρωμα είναι (σταθμός, εκστρατεία). Η ημερομηνία λειτουργεί ως
**ταυτότητα εκστρατείας**, όχι ως χρονική άγκυρα. Άρα: **159 ζεύγη σε 32 εκστρατείες**,
5 πελαγικοί σταθμοί (SP1–SP5), 2016–2019. **N_eff = 32**, όχι 159.

ΜΕΘΟΔΟΣ, ΚΑΙ ΓΙΑΤΙ LOYO ΚΑΙ ΟΧΙ k-fold. Πέντε σταθμοί της ίδιας εκστρατείας μοιράζονται καιρό,
εποχή και υδρολογία: ένα τυχαίο k-fold θα έβαζε αδέρφια στο train και στο test και θα έδινε
skill που δεν υπάρχει. **Leave-one-year-out**: ολόκληρο έτος έξω (2016, 2017, 2018, 2019).
Τέσσερα folds — λίγα, και λέγονται ως λίγα.

  Στόχος:      log(χλωροφύλλη) — η κατανομή είναι δεξιά ασύμμετρη (0,17 → 8,48 µg/L).
  Μοντέλα (σωρευτικά, ώστε να φαίνεται τι προσθέτει το καθένα):
    Μ0 «εποχή»       — μόνο sin/cos της ημέρας του έτους. Ο πήχης: «είναι άνοιξη».
    Μ1 «+θερμοκρασία» — Μ0 + CTD επιφανειακή θερμοκρασία της ίδιας εκστρατείας.
    Μ2 «+θρεπτικά»    — Μ1 + PO₄, SiO₄, DIN (=NO₃+NO₂+NH₄), λόγος DIN:PO₄.
    Μ3 «θρεπτικά μόνα» — χωρίς εποχή, χωρίς θερμοκρασία. Δείχνει αν στέκουν μόνα τους.
  Ridge (α=1,0) σε τυποποιημένα χαρακτηριστικά: με 159 γραμμές και N_eff 32, ένα σκέτο OLS σε
  7 χαρακτηριστικά υπερπροσαρμόζεται· η ποινή είναι εκεί για να μην αναφερθεί skill που δεν
  υπάρχει, όχι για να βελτιώσει το σκορ.
  Μετρική: **Spearman ρ εκτός δείγματος** (ταξινόμηση — το ίδιο ερώτημα με το `s11`) και
  R² εκτός δείγματος, ανά fold ΚΑΙ συγκεντρωτικά στις out-of-fold προβλέψεις.

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/analysis/s12_nutrients_covariate.py
Έξοδος: data/derived/patterns/s12_*.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

OUT = C.ROOT / "data" / "derived" / "patterns"
SRC = C.ROOT / "data" / "curated" / "ekby_measurements.csv"
NUTRIENTS = ["po4", "sio4", "no3", "no2", "nh4"]
ALPHA = 1.0

MODELS = {
    "Μ0 εποχή": ["sin_doy", "cos_doy"],
    "Μ1 +θερμοκρασία": ["sin_doy", "cos_doy", "temp_c"],
    "Μ2 +θρεπτικά": ["sin_doy", "cos_doy", "temp_c", "po4", "sio4", "din", "din_po4"],
    "Μ3 θρεπτικά μόνα": ["po4", "sio4", "din", "din_po4"],
}


def wide(d: pd.DataFrame, dataset: str, params: list[str] | None = None) -> pd.DataFrame:
    """Μία γραμμή ανά (σταθμός, εκστρατεία). Τα `dup_of` φεύγουν παντού (§2.22)."""
    x = d[(d.dataset == dataset) & (d.dup_of.isna() | (d.dup_of == ""))]
    if params:
        x = x[x.parameter.isin(params)]
    return x.pivot_table(index=["station", "date"], columns="parameter",
                         values="value", aggfunc="mean")


def spearman(a, b) -> float:
    a, b = pd.Series(np.asarray(a)), pd.Series(np.asarray(b))
    if len(a) < 3 or a.nunique() < 2 or b.nunique() < 2:
        return float("nan")
    return float(a.rank().corr(b.rank()))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    d = pd.read_csv(SRC)

    nut = wide(d, "nutrients", NUTRIENTS)
    chl = d[(d.dataset == "chlorophyll") & (d.parameter == "chl_a_ug_l")
            & (d.dup_of.isna() | (d.dup_of == ""))
            & (d.depth_class.isin(["surface", "unknown"]))]
    chl = chl.groupby(["station", "date"]).value.mean().rename("chl_ug_l")
    # Θερμοκρασία: η ΡΗΧΟΤΕΡΗ μέτρηση του προφίλ CTD της ίδιας εκστρατείας — ό,τι «βλέπει» η
    # χλωροφύλλη επιφανείας. Το `idxmin` στο βάθος, όχι μέσος όρος στήλης.
    ctd = d[(d.dataset == "ctd") & (d.parameter == "temp_c")
            & (d.dup_of.isna() | (d.dup_of == "")) & d.depth_m.notna()].copy()
    ctd = ctd.loc[ctd.groupby(["station", "date"]).depth_m.idxmin()]
    temp = ctd.set_index(["station", "date"]).value.rename("temp_c")

    g = nut.join(chl, how="inner").join(temp, how="inner").reset_index()
    g = g.dropna(subset=["chl_ug_l", "temp_c"] + NUTRIENTS)
    g["date"] = pd.to_datetime(g.date)
    g["year"] = g.date.dt.year
    doy = g.date.dt.dayofyear
    g["sin_doy"] = np.sin(2 * np.pi * doy / 365.25)
    g["cos_doy"] = np.cos(2 * np.pi * doy / 365.25)
    g["din"] = g.no3 + g.no2 + g.nh4
    # ΠΡΟΣΟΧΗ ΣΤΗ ΔΙΑΙΡΕΣΗ: το PO₄ φτάνει πολύ κοντά στο 0 σε αυτή τη σειρά. Χωρίς κατώφλι, ο
    # λόγος εκτινάσσεται και γίνεται ο μόνος όρος που «βλέπει» το ridge.
    g["din_po4"] = g.din / g.po4.clip(lower=0.01)
    g["log_chl"] = np.log(g.chl_ug_l.clip(lower=0.01))

    print(f"ζεύγη: {len(g)} · εκστρατείες (N_eff): {g.date.nunique()} · "
          f"σταθμοί: {g.station.nunique()} · έτη: {sorted(g.year.unique())}")
    print(f"χλωροφύλλη {g.chl_ug_l.min():.2f}–{g.chl_ug_l.max():.2f} µg/L "
          f"(διάμεσος {g.chl_ug_l.median():.2f}) · θερμοκρασία "
          f"{g.temp_c.min():.1f}–{g.temp_c.max():.1f} °C")
    print("θρεπτικά (µmol/L, διάμεσος / max): " + " · ".join(
        f"{p.upper()} {g[p].median():.2f}/{g[p].max():.2f}" for p in NUTRIENTS))

    # ── ΑΠΛΕΣ ΣΥΣΧΕΤΙΣΕΙΣ, ΠΡΙΝ ΑΠΟ ΚΑΘΕ ΜΟΝΤΕΛΟ ──────────────────────────────────
    rows = []
    g["month"] = g.date.dt.month
    for p in NUTRIENTS + ["din", "din_po4", "temp_c"]:
        des_x = g[p] - g.groupby("month")[p].transform("median")
        des_y = g.log_chl - g.groupby("month").log_chl.transform("median")
        rows.append(dict(predictor=p, n=len(g), n_eff=int(g.date.nunique()),
                         rho_raw=spearman(g[p], g.log_chl),
                         rho_deseason=spearman(des_x, des_y)))
    corr = pd.DataFrame(rows).round(4)
    corr.to_csv(OUT / "s12_rank_correlation.csv", index=False)

    # ── LOYO ──────────────────────────────────────────────────────────────────────
    years = sorted(g.year.unique())
    fold_rows, summary = [], []
    for name, feats in MODELS.items():
        oof = pd.Series(index=g.index, dtype=float)
        for y in years:
            tr, te = g[g.year != y], g[g.year == y]
            if len(te) < 3 or len(tr) < 10:
                continue
            sc = StandardScaler().fit(tr[feats])
            m = Ridge(alpha=ALPHA).fit(sc.transform(tr[feats]), tr.log_chl)
            pred = m.predict(sc.transform(te[feats]))
            oof.loc[te.index] = pred
            fold_rows.append(dict(model=name, year=int(y), n_test=len(te),
                                  n_dates=int(te.date.nunique()),
                                  rho=spearman(pred, te.log_chl),
                                  r2=1 - ((te.log_chl - pred) ** 2).sum()
                                  / ((te.log_chl - tr.log_chl.mean()) ** 2).sum()))
        ok = oof.notna()
        summary.append(dict(model=name, n_features=len(feats), n=int(ok.sum()),
                            n_eff=int(g.loc[ok, "date"].nunique()),
                            rho_oof=spearman(oof[ok], g.log_chl[ok]),
                            r2_oof=1 - ((g.log_chl[ok] - oof[ok]) ** 2).sum()
                            / ((g.log_chl[ok] - g.log_chl[ok].mean()) ** 2).sum()))
    folds = pd.DataFrame(fold_rows).round(4)
    folds.to_csv(OUT / "s12_loyo_folds.csv", index=False)
    res = pd.DataFrame(summary).round(4)
    res.to_csv(OUT / "s12_loyo_summary.csv", index=False)

    num = ["chl_ug_l", "log_chl", "temp_c", "din", "din_po4"] + NUTRIENTS
    outg = g.copy()
    for c in num:                      # ΟΧΙ .round() σε όλο το frame: το `date` είναι datetime
        outg[c] = outg[c].round(4)
    outg.to_csv(OUT / "s12_paired.csv", index=False)

    # ── Η ΒΑΘΜΙΔΑ ΔΥΣΗ→ΑΝΑΤΟΛΗ (βρέθηκε ψάχνοντας σύγχυση, όχι ψάχνοντας βαθμίδα) ────
    # ΓΙΑΤΙ ΜΠΗΚΕ ΕΔΩ: οι πελαγικοί σταθμοί (SP) έχουν **διπλάσια** διάμεση χλωροφύλλη από τους
    # παράκτιους (LP) — 20 στους 21 κοινούς μήνες. Το πρώτο ύποπτο ήταν **artefact φύλλου**: τα
    # δύο σύνολα έρχονται από διαφορετικά φύλλα του ίδιου αρχείου, άρα ίσως διαφορετική παρτίδα
    # εργαστηρίου. Ο έλεγχος που το ξεχωρίζει: ένα artefact φύλλου θα έδινε **σκαλοπάτι** στο
    # όριο SP/LP· μια πραγματική βαθμίδα θα το **διασχίζει ομαλά**. Διασχίζει.
    allc = d[(d.dataset == "chlorophyll") & (d.parameter == "chl_a_ug_l")
             & (d.dup_of.isna() | (d.dup_of == ""))
             & (d.depth_class.isin(["surface", "unknown"]))]
    stn = pd.read_csv(C.ROOT / "data" / "curated" / "ekby_stations.csv")
    grad = (allc.groupby("station").value.agg(n="size", chl_median="median")
            .join(stn.set_index("station")[["lon", "lat", "station_group", "km_from_site"]])
            .dropna(subset=["lon"]).sort_values("lon").reset_index())
    grad["sheet_group"] = grad.station.str[:2].replace({"AR": "LP"})
    grad.round(4).to_csv(OUT / "s12_west_east_gradient.csv", index=False)

    print("\nΒΑΘΜΙΔΑ ΔΥΣΗ→ΑΝΑΤΟΛΗ στη χλωροφύλλη (ο Αξιός/Λουδίας εκβάλλουν ΔΥΤΙΚΑ):")
    for r in grad.itertuples():
        print(f"  {r.station:6s} lon {r.lon:.3f}  διάμεσος {r.chl_median:5.2f} µg/L  "
              f"(n={r.n:>2}, {r.sheet_group} φύλλο, {r.km_from_site:.1f} km από το σημείο)")
    print(f"  λόγος δυτικότερου/ανατολικότερου: "
          f"{grad.chl_median.iloc[0] / grad.chl_median.iloc[-1]:.1f}× σε "
          f"{C.dist_km(grad.lat.iloc[0], grad.lon.iloc[0], grad.lat.iloc[-1], grad.lon.iloc[-1]):.1f} km"
          f" · ρ(lon, διάμεσος) = {spearman(grad.lon, grad.chl_median):+.2f}")

    print(f"\nΣΥΣΧΕΤΙΣΕΙΣ με log(χλωροφύλλη), n={len(g)} N_eff={g.date.nunique()}:")
    for r in corr.itertuples():
        print(f"  {r.predictor:9s} ρ ακατέργαστο {r.rho_raw:+.3f} · "
              f"αποεποχικοποιημένο {r.rho_deseason:+.3f}")
    print(f"\nLEAVE-ONE-YEAR-OUT ({len(years)} folds: {years}) — ΕΚΤΟΣ ΔΕΙΓΜΑΤΟΣ:")
    for r in res.itertuples():
        print(f"  {r.model:18s} ({r.n_features} χαρ.)  ρ {r.rho_oof:+.3f}  R² {r.r2_oof:+.3f}"
              f"   n={r.n} N_eff={r.n_eff}")
    print("\n  ανά έτος (ρ):")
    for name in MODELS:
        f = folds[folds.model == name]
        print(f"    {name:18s} " + " · ".join(
            f"{int(r.year)}:{r.rho:+.2f}(n={r.n_test})" for r in f.itertuples()))
    print("\n  R² < 0 σημαίνει ΧΕΙΡΟΤΕΡΑ ΑΠΟ ΤΟΝ ΜΕΣΟ ΟΡΟ ΤΟΥ TRAIN — δεν στρογγυλοποιείται σε 0.")
    print("  ΚΑΝΕΝΑ ΒΑΡΟΣ ΤΟΥ `21` §2.4 ΔΕΝ ΑΛΛΑΞΕ. ΤΙΠΟΤΑ ΔΕΝ ΒΓΗΚΕ ΑΠΟ ΤΟ shadow.")
    print(f"CSV → {OUT}/s12_*.csv")


if __name__ == "__main__":
    main()
