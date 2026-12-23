#!/usr/bin/env python
"""
a3_bloom.py — priors για το Bloom Risk (docs/21 §2) και μοτίβα οξυγόνου/pH από το Copernicus MEDSEA
reanalysis, με έλεγχο απέναντι στα δεδομένα ΟΛΘ όπου υπάρχουν.

Ερωτήσεις (workflow «patterns», ρόλος bloom):
 1. Κλιματολογία υπέρβασης chl ανά μήνα και ομάδα κελιών — κατώφλια P75/P90/P95 όλης της σειράς
    και σταθερά 1/2/5 mg/m³ → εμπειρικό prior «εποχή bloom» και CHL_P75_SEASONAL (docs/21 §2.4 β, §2.6).
 2. Κατάλογος blooms ανά έτος (chl > P90 του κελιού για ≥ 5 συνεχόμενες ημέρες): έναρξη/κορυφή/διάρκεια,
    συνέπεια χρονισμού μεταξύ ετών.
 3. Composite των 15 ημερών πριν την έναρξη: z-ανωμαλίες thetao/so/mlotst/no3/po4/nh4/pr/friver/… vs
    μη-bloom περίοδοι (effect sizes, όχι p-values) → ποια είναι έντιμα υποψήφια FEATURES.
 4. Οξυγόνο: εποχικός κύκλος, θερινά ελάχιστα ανά έτος/κελί, mmol/m³ → mg/L (×0,032), κορεσμός,
    σύγκριση με ΟΛΘ DO ανά μήνα (bias), hypoxia-proxy (< 4 mg/L ≈ 125 mmol/m³) πουθενά;
 5. pH: εποχικός κύκλος, σύζευξη με chl (ημερήσια συσχέτιση ανωμαλιών ανά κελί), pH ≥ 8,5 πουθενά/ποτέ;
    σύγκριση με ΟΛΘ pH (max 9,00 τον 07/2024) → στοιχεία για το DA-4.

Τρέξιμο (από τη ρίζα του repo, idempotent — ξαναγράφει μόνο τα a3_*):
    tools/copernicus/.venv/bin/python tools/analysis/a3_bloom.py
Έξοδοι: data/derived/patterns/a3_*.csv · docs/assets/patterns/a3_*.png

Μέθοδος: όλα μέσω common.load (parquet cache). Οι ημερήσιες τιμές reanalysis είναι ισχυρά
αυτοσυσχετισμένες — εδώ δίνονται effect sizes (Cohen d, AUC), εποχικές συγκρίσεις και έλεγχοι
συνέπειας ανά έτος (block), ΟΧΙ p-values.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "analysis"))
import common as C  # noqa: E402

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

PREFIX = "a3"
OUT, FIG = C.OUT_DIR, C.FIG_DIR
Y0, Y1 = C.FULL_YEARS  # 2019–2025 πλήρη έτη
MONTHS_EL = ["Ιαν", "Φεβ", "Μαρ", "Απρ", "Μάι", "Ιουν", "Ιουλ", "Αυγ", "Σεπ", "Οκτ", "Νοε", "Δεκ"]
MMOL_TO_MGL = 0.032  # 1 mmol O2/m³ = 32 mg/m³ = 0,032 mg/L
HYPOXIA_MGL = 4.0    # συνηθισμένο όριο «υποξίας» σε παράκτιες μελέτες (≈ 125 mmol/m³)
# `friver`: ΕΠΟΧΙΚΟ ΠΛΑΙΣΙΟ ΜΟΝΤΕΛΟΥ — ΟΧΙ παρατηρούμενη παροχή. Ανακατασκευάζεται από τη δική του
# κλιματολογία ημέρας-του-έτους με R² = 0,99990· τα «γεγονότα» είναι 15–17 Απριλίου κάθε
# έτους. Ως δυναμικός predictor ισοδυναμεί με dummy μήνα (`24` §2.92).
RIVER_CELL = "r04c05"  # το μόνο κελί με friver > 0 (PROFILE §2)


def out_csv(df: pd.DataFrame, name: str) -> Path:
    p = OUT / f"{PREFIX}_{name}.csv"
    df.to_csv(p, index=False)
    print(f"  → {p.relative_to(ROOT)}  ({len(df)} γραμμές)")
    return p


def savefig(fig, name: str) -> Path:
    p = FIG / f"{PREFIX}_{name}.png"
    fig.savefig(p, dpi=130, bbox_inches="tight")
    plt.close(fig)
    print(f"  → {p.relative_to(ROOT)}")
    return p


def hdr(t: str):
    print("\n" + "=" * 100 + f"\n{t}\n" + "=" * 100)


# ----------------------------------------------------------------------------- ομάδες κελιών
def groups() -> dict[str, list[str]]:
    """Ομάδες κελιών για τις κλιματολογίες. clim_row = τα 4 κελιά του climatology.json· all = 37 υγρά."""
    return {
        "inner_nearest": [C.CELLS["inner_nearest"]["cell_id"]],
        "buoy_nearest": [C.CELLS["buoy_nearest"]["cell_id"]],
        "clim_row": list(C.CELLS["clim_cell"]["cell_ids"]),
        "outer": [C.CELLS["outer"]["cell_id"]],
        "all": list(C.cells().cell_id),
    }


def series(df: pd.DataFrame, var: str, cell_id: str) -> pd.Series:
    """Ημερήσια σειρά ενός κελιού, index=time, ελεγμένη για συνέχεια (χωρίς κενά)."""
    s = df[df.cell_id == cell_id].set_index("time")[var].sort_index()
    assert (s.index.to_series().diff().dropna() == pd.Timedelta("1D")).all(), f"κενά στη σειρά {var}/{cell_id}"
    return s


# ============================================================================= Q1 — chl exceedance
def q1_exceedance(chl: pd.DataFrame, G: dict[str, list[str]]):
    hdr("Q1 — Κλιματολογία υπέρβασης chl ανά μήνα (πλήρη έτη 2019–2025)")
    full = chl[chl.time.dt.year.between(Y0, Y1)].copy()
    full["month"] = full.time.dt.month
    full["year"] = full.time.dt.year
    pct = full.chl.quantile([0.75, 0.90, 0.95])
    thr = {"P75": float(pct[0.75]), "P90": float(pct[0.90]), "P95": float(pct[0.95]),
           "1.0": 1.0, "2.0": 2.0, "5.0": 5.0}
    print("Κατώφλια (όλα τα 37 κελιά × 2019–2025, mg/m³):",
          {k: round(v, 3) for k, v in thr.items()})
    rows = []
    for g, ids in G.items():
        d = full[full.cell_id.isin(ids)]
        for tn, tv in thr.items():
            ex = d.assign(ex=d.chl > tv)
            m = ex.groupby("month").agg(p_exceed=("ex", "mean"), n_cell_days=("ex", "size"))
            yrs = ex[ex.ex].groupby("month").year.nunique().reindex(range(1, 13), fill_value=0)
            for month, r in m.iterrows():
                rows.append(dict(group=g, n_cells=len(ids), threshold=tn, threshold_mg_m3=round(tv, 4),
                                 month=int(month), p_exceed=round(float(r.p_exceed), 4),
                                 n_cell_days=int(r.n_cell_days), years_with_exceed=int(yrs[month]),
                                 n_years=int(ex.year.nunique())))
    tab = pd.DataFrame(rows)
    out_csv(tab, "chl_exceedance_by_month")

    # Μηνιαία εκατοστημόρια ανά ομάδα → CHL_P75_SEASONAL (docs/21 §2.6) και τα αδέλφια του.
    q = (full.groupby([full.cell_id.map({c: g for g, ids in G.items() if g != "all" for c in ids}).rename("group"),
                       "month"]).chl.quantile([0.5, 0.75, 0.9, 0.95]).unstack().reset_index())
    q.columns = ["group", "month", "p50", "p75", "p90", "p95"]
    qa = full.groupby("month").chl.quantile([0.5, 0.75, 0.9, 0.95]).unstack().reset_index()
    qa.columns = ["month", "p50", "p75", "p90", "p95"]
    qa.insert(0, "group", "all")
    q = pd.concat([q, qa], ignore_index=True).round(4)
    out_csv(q, "chl_monthly_percentiles")

    # Εκτύπωση: πιθανότητα ανά μήνα για inner/buoy/all, κατώφλια P90 και 1 mg/m³
    for tn in ("P75", "P90", "1.0", "2.0"):
        piv = tab[tab.threshold == tn].pivot(index="group", columns="month", values="p_exceed")
        piv = piv.loc[["inner_nearest", "clim_row", "buoy_nearest", "outer", "all"]]
        print(f"\nP(chl > {tn} = {thr[tn]:.3f} mg/m³) ανά μήνα:")
        print((piv * 100).round(0).astype(int).to_string())
    print("\nΜηνιαίο P75 (= CHL_P75_SEASONAL prior) ανά ομάδα:")
    print(q.pivot(index="group", columns="month", values="p75").round(2).to_string())

    # Σχήμα: μπάρες ανά μήνα, ένα panel ανά ομάδα, μία σειρά ανά κατώφλι
    show = ["inner_nearest", "clim_row", "buoy_nearest", "outer"]
    fig, axes = plt.subplots(2, 2, figsize=(12, 7), sharey=True)
    cols = {"P75": "#9ecae1", "P90": "#4292c6", "P95": "#08306b", "1.0": "#fdae6b", "2.0": "#d94801"}
    for ax, g in zip(axes.ravel(), show):
        sub = tab[(tab.group == g) & tab.threshold.isin(cols)]
        w = 0.16
        for k, (tn, c) in enumerate(cols.items()):
            s = sub[sub.threshold == tn].set_index("month").p_exceed.reindex(range(1, 13))
            ax.bar(np.arange(12) + (k - 2) * w, s.values * 100, width=w, color=c,
                   label=f"{tn} ({thr[tn]:.2f})" if tn.startswith("P") else f"{tn} mg/m³")
        ax.set_xticks(range(12), MONTHS_EL)
        ax.set_title({"inner_nearest": "inner_nearest r04c07 (19,5 km από Ν. Παραλία)",
                      "clim_row": "clim_row — 4 κελιά 40,479 N (baseline του app)",
                      "buoy_nearest": "buoy_nearest r00c03 (θέση σημαδούρας = ΕΚΤΙΜΗΣΗ)",
                      "outer": "outer r00c08 (νότιο όριο bbox)"}[g], fontsize=10)
        ax.set_ylim(0, 100)
        ax.grid(axis="y", alpha=0.3)
    axes[0, 0].set_ylabel("P(chl > κατώφλι) %")
    axes[1, 0].set_ylabel("P(chl > κατώφλι) %")
    axes[1, 1].legend(fontsize=8, ncol=2, title="κατώφλι (mg/m³)", title_fontsize=8, loc="upper right")
    fig.suptitle("Πιθανότητα υπέρβασης chl ανά μήνα — Copernicus MEDSEA reanalysis 2019–2025 (ΜΟΝΤΕΛΟ, όχι μέτρηση)",
                 fontsize=11)
    fig.tight_layout()
    savefig(fig, "chl_exceedance_month")
    return thr, tab, q


# ============================================================================= Q2 — bloom catalogue
def runs_above(mask: np.ndarray, min_len: int) -> list[tuple[int, int]]:
    """Διαστήματα [i, j] (inclusive) συνεχόμενων True με μήκος ≥ min_len."""
    ev, i, n = [], 0, len(mask)
    while i < n:
        if mask[i]:
            j = i
            while j < n and mask[j]:
                j += 1
            if j - i >= min_len:
                ev.append((i, j - 1))
            i = j
        else:
            i += 1
    return ev


def bloom_events(s: pd.Series, thr: float, min_len: int = 5) -> pd.DataFrame:
    ev = runs_above((s > thr).values, min_len)
    rows = []
    for k, (i, j) in enumerate(ev, 1):
        seg = s.iloc[i:j + 1]
        pk = seg.idxmax()
        rows.append(dict(event=k, start=seg.index[0], peak=pk, end=seg.index[-1],
                         duration_d=int(j - i + 1), start_doy=int(seg.index[0].dayofyear),
                         peak_doy=int(pk.dayofyear), peak_chl=round(float(seg.max()), 3),
                         mean_chl=round(float(seg.mean()), 3), year=int(seg.index[0].year)))
    return pd.DataFrame(rows)


def q2_catalogue(chl: pd.DataFrame, thetao: pd.DataFrame):
    hdr("Q2 — Κατάλογος blooms (chl > P90 του κελιού 2019–2025, ≥ 5 συνεχόμενες ημέρες)")
    cat, summ, sens = [], [], []
    for name in ("inner_nearest", "buoy_nearest", "outer"):
        cid = C.CELLS[name]["cell_id"]
        s = series(chl, "chl", cid)
        t_s = series(thetao, "thetao", cid)
        thr = float(s[s.index.year.isin(range(Y0, Y1 + 1))].quantile(0.90))
        ev = bloom_events(s, thr, 5)
        ev.insert(0, "cell", name)
        ev.insert(1, "cell_id", cid)
        ev.insert(2, "thr_p90", round(thr, 3))
        ev["partial_year"] = ev.year == 2026
        ev["thetao_at_start"] = t_s.reindex(ev.start).round(2).values  # θερμοκρασία μοντέλου την ημέρα έναρξης
        cat.append(ev)
        # ευαισθησία (α): ένωση γεγονότων που χωρίζονται από ≤ 2 ημέρες κάτω από το κατώφλι
        m = (s > thr).values.copy()
        gaps = runs_above(~m, 1)
        m2 = m.copy()
        for i, j in gaps:
            if j - i + 1 <= 2 and i > 0 and j < len(m) - 1:
                m2[i:j + 1] = True
        n_merged = len(runs_above(m2, 5))
        # ευαισθησία (β): 5ήμερος κινητός μέσος > P90 του ίδιου του κινητού μέσου, ≥ 5 ημέρες
        s5 = s.rolling(5, center=True, min_periods=3).mean()
        thr5 = float(s5[s5.index.year.isin(range(Y0, Y1 + 1))].quantile(0.90))
        ev5 = bloom_events(s5, thr5, 5)
        # ευαισθησία (γ): 7ήμερος κινητός μέσος — η chl του reanalysis έχει εβδομαδιαίο κύκλο αφομοίωσης
        # (a4 εύρημα 6: ACF lag 3 −0,11, lag 7 +0,64)· το 5ήμερο παράθυρο «βλέπει» ακόμη το sawtooth, το 7ήμερο το αθροίζει.
        s7 = s.rolling(7, center=True, min_periods=4).mean()
        thr7 = float(s7[s7.index.year.isin(range(Y0, Y1 + 1))].quantile(0.90))
        ev7 = bloom_events(s7, thr7, 5)
        fo7 = ev7[ev7.year <= Y1].groupby("year").start_doy.min()
        # κάλυψη: πόσες από τις ημέρες > P90 πέφτουν μέσα σε καταλογογραφημένο γεγονός
        full_mask = s.index.year.isin(range(Y0, Y1 + 1))
        n_exceed = int((s[full_mask] > thr).sum())
        n_in_ev = int(ev[ev.year <= Y1].duration_d.sum())
        fo5 = ev5[ev5.year <= Y1].groupby("year").start_doy.min()
        sens.append(dict(cell=name, cell_id=cid, thr_p90=round(thr, 3), exceed_days_2019_2025=n_exceed,
                         days_in_strict_events=n_in_ev, coverage=round(n_in_ev / n_exceed, 3),
                         n_events_strict=int((ev.year <= Y1).sum()), n_events_gapmerge_all=n_merged,
                         thr_p90_smooth5=round(thr5, 3), n_events_smooth5=int((ev5.year <= Y1).sum()),
                         smooth5_days_in_events=int(ev5[ev5.year <= Y1].duration_d.sum()),
                         smooth5_first_onset_doy_median=float(fo5.median()) if len(fo5) else np.nan,
                         smooth5_first_onset_doy_min=float(fo5.min()) if len(fo5) else np.nan,
                         smooth5_first_onset_doy_max=float(fo5.max()) if len(fo5) else np.nan,
                         smooth5_years_with_event=int(fo5.size),
                         thr_p90_smooth7=round(thr7, 3), n_events_smooth7=int((ev7.year <= Y1).sum()),
                         smooth7_days_in_events=int(ev7[ev7.year <= Y1].duration_d.sum()),
                         smooth7_first_onset_doy_median=float(fo7.median()) if len(fo7) else np.nan,
                         smooth7_first_onset_doy_min=float(fo7.min()) if len(fo7) else np.nan,
                         smooth7_first_onset_doy_max=float(fo7.max()) if len(fo7) else np.nan,
                         smooth7_years_with_event=int(fo7.size)))
        by_year = (ev.groupby("year").agg(n_events=("event", "size"), bloom_days=("duration_d", "sum"),
                                          first_onset_doy=("start_doy", "min"),
                                          main_peak_doy=("peak_doy", lambda x: int(x.iloc[ev.loc[x.index, "peak_chl"].values.argmax()])),
                                          max_peak_chl=("peak_chl", "max"))
                   .reindex(range(Y0, 2027), fill_value=0).reset_index())
        by_year["first_onset_doy"] = by_year.first_onset_doy.replace(0, np.nan)
        by_year["main_peak_doy"] = by_year.main_peak_doy.replace(0, np.nan)
        by_year.insert(0, "cell", name)
        summ.append(by_year)
        full_ev = ev[ev.year <= Y1]
        fo = by_year[by_year.year <= Y1].first_onset_doy
        print(f"\n{name} ({cid}): P90 = {thr:.3f} mg/m³ · γεγονότα 2019–2025: {len(full_ev)} "
              f"(+{int((ev.year == 2026).sum())} στο 2026 έως 31/7) · με ένωση κενών ≤2 ημ.: {n_merged} συνολικά")
        print(f"  πρώτη έναρξη έτους (DOY): {fo.dropna().astype(int).tolist()}  →  median {fo.median():.0f}, "
              f"IQR {fo.quantile(.25):.0f}–{fo.quantile(.75):.0f}, εύρος {fo.min():.0f}–{fo.max():.0f}")
        print(f"  μήνες έναρξης (πλήθος γεγονότων): "
              f"{full_ev.start.dt.month.value_counts().sort_index().to_dict()}")
        print(f"  διάρκεια: median {full_ev.duration_d.median():.0f} ημ., max {full_ev.duration_d.max()} ημ.· "
              f"bloom-ημέρες/έτος: {by_year[by_year.year <= Y1].bloom_days.tolist()}")
        print(f"  κάλυψη: {n_in_ev} από {n_exceed} ημέρες > P90 (2019–2025) πέφτουν σε γεγονότα ≥5 ημ. "
              f"({100 * n_in_ev / n_exceed:.0f} %)· smooth5 ορισμός: {int((ev5.year <= Y1).sum())} γεγονότα, "
              f"πρώτη έναρξη DOY {fo5.astype(int).tolist()}· smooth7 ορισμός: {int((ev7.year <= Y1).sum())} γεγονότα, "
              f"{int(ev7[ev7.year <= Y1].duration_d.sum())} ημέρες, πρώτη έναρξη DOY {fo7.astype(int).tolist()}")
        print(f"  thetao μοντέλου την ημέρα έναρξης (°C): {ev.thetao_at_start.tolist()} → median {ev.thetao_at_start.median():.1f}, "
              f"max {ev.thetao_at_start.max():.1f}")
        print(ev[["event", "start", "peak", "end", "duration_d", "peak_chl", "mean_chl", "thetao_at_start"]].to_string(index=False))
    cat = pd.concat(cat, ignore_index=True)
    summ = pd.concat(summ, ignore_index=True)
    sens = pd.DataFrame(sens)
    out_csv(cat, "bloom_catalogue")
    out_csv(summ, "bloom_by_year")
    out_csv(sens, "bloom_sensitivity")
    print("\nΕυαισθησία ορισμού bloom:")
    print(sens.to_string(index=False))

    # Σχήμα: timeline — γραμμή ανά έτος, μπάρα ανά γεγονός (DOY), κορυφή = τρίγωνο
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.2), sharey=True)
    for ax, name in zip(axes, ("inner_nearest", "buoy_nearest")):
        ev = cat[cat.cell == name]
        thr = ev.thr_p90.iloc[0] if len(ev) else np.nan
        for _, r in ev.iterrows():
            ax.barh(r.year, r.duration_d, left=r.start_doy, height=0.6,
                    color="#2ca25f" if r.peak_chl < 2 else "#d95f0e", alpha=0.85)
            ax.plot(r.peak_doy, r.year, marker="v", color="k", ms=5)
        for m0 in np.cumsum([0, 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30]):
            ax.axvline(m0 + 1, color="#ccc", lw=0.5, zorder=0)
        ax.set_xticks(np.cumsum([0, 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30]) + 15, MONTHS_EL)
        ax.set_yticks(range(Y0, 2027))
        ax.set_xlim(0, 367)
        ax.set_title(f"{name} {C.CELLS[name]['cell_id']} — P90 = {thr:.2f} mg/m³"
                     + (" (θέση σημαδούρας = ΕΚΤΙΜΗΣΗ)" if name == "buoy_nearest" else ""), fontsize=10)
        ax.invert_yaxis()
        ax.grid(axis="x", alpha=0)
    axes[0].set_ylabel("έτος (2026 έως 31/7)")
    axes[0].text(0.01, 0.01, "πράσινο: peak < 2 mg/m³ · πορτοκαλί: peak ≥ 2 mg/m³ · ▼ = ημέρα κορυφής",
                 transform=axes[0].transAxes, fontsize=8, va="bottom")
    fig.suptitle("Κατάλογος blooms στο reanalysis (chl > P90 κελιού για ≥ 5 ημέρες) — ΜΟΝΤΕΛΟ, όχι μέτρηση", fontsize=11)
    fig.tight_layout()
    savefig(fig, "bloom_timeline")
    return cat, summ


# ============================================================================= Q3 — pre-bloom composite
def zscore_series(df: pd.DataFrame, var: str, cell_id: str) -> pd.Series:
    """z = (τιμή − μηνιαίος μέσος κελιού)/std, κλιματολογία πλήρων ετών (C.anomaly)."""
    a = C.anomaly(df[df.cell_id == cell_id], var)
    return a.set_index("time")[f"{var}_z"].sort_index()


def cohens_d(a: np.ndarray, b: np.ndarray) -> float:
    a, b = a[~np.isnan(a)], b[~np.isnan(b)]
    if len(a) < 2 or len(b) < 2:
        return np.nan
    sp = np.sqrt(((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / (len(a) + len(b) - 2))
    return float((a.mean() - b.mean()) / sp) if sp > 0 else np.nan


def auc(a: np.ndarray, b: np.ndarray) -> float:
    """P(τυχαίο pre-bloom παράθυρο > τυχαίο παράθυρο αναφοράς) — Mann–Whitney U / (n·m), ΧΩΡΙΣ p-value."""
    from scipy.stats import mannwhitneyu
    a, b = a[~np.isnan(a)], b[~np.isnan(b)]
    if len(a) < 2 or len(b) < 2:
        return np.nan
    u = mannwhitneyu(a, b, alternative="two-sided").statistic
    return float(u / (len(a) * len(b)))


def q3_composite(cat: pd.DataFrame, data: dict[str, pd.DataFrame]):
    hdr("Q3 — Composite 15 ημερών πριν την έναρξη bloom (z-ανωμαλίες) vs μη-bloom, ίδιοι μήνες")
    print("ΣΗΜΕΙΩΣΗ: chl, no3, po4, nh4, o2, ph είναι ΚΑΤΑΣΤΑΣΕΙΣ ΤΟΥ ΙΔΙΟΥ βιογεωχημικού μοντέλου (BFM) — "
          "η εσωτερική τους συνέπεια είναι κατασκευαστική, όχι εμπειρική. thetao/so/mlotst (NEMO physics) και "
          "pr (ατμοσφαιρικό forcing) είναι εξωτερικά ως προς τη βιολογία. Το friver είναι μηνιαία κλιματολογία "
          "(ίδιο κάθε έτος) — μηδενική διαετήσια πληροφορία.")
    VARS = ["thetao", "so", "mlotst", "pr", "friver", "no3", "po4", "nh4", "chl", "ph", "o2"]
    rows = []
    for name in ("inner_nearest", "buoy_nearest"):
        cid = C.CELLS[name]["cell_id"]
        ev = cat[cat.cell == name]
        onsets_all = pd.DatetimeIndex(ev.start)                    # και τα onsets του μερικού 2026
        onsets_full = pd.DatetimeIndex(ev[ev.year <= Y1].start)    # 2019–2025: ίδιο δείγμα ετών με τις ημέρες αναφοράς
        # ημέρες μέσα σε γεγονός ή στο 15ήμερο πριν από έναρξη → εκτός αναφοράς
        chl_s = series(data["chl"], "chl", cid)
        idx = chl_s.index
        in_event = pd.Series(False, index=idx)
        pre_win = pd.Series(False, index=idx)
        for _, r in ev.iterrows():
            in_event.loc[r.start:r.end] = True
            pre_win.loc[r.start - pd.Timedelta("15D"):r.start - pd.Timedelta("1D")] = True
        onset_months = set(onsets_all.month)
        ref_days = idx[(~in_event) & (~pre_win) & idx.month.isin(onset_months) & idx.year.isin(range(Y0, Y1 + 1))]
        for var in VARS:
            src = RIVER_CELL if var == "friver" else cid
            z = zscore_series(data[var], var, src)
            z = z.reindex(idx)
            pre15 = z.shift(1).rolling(15, min_periods=10).mean()
            pre5 = z.shift(1).rolling(5, min_periods=4).mean()
            # sample «2019-2025» = το κύριο (onsets και ημέρες αναφοράς από τα ίδια πλήρη έτη)· «incl_2026» = με τα
            # onsets του μερικού 2026 (verifier: ασυμμετρία δείγματος — δίνονται και τα δύο).
            for sample, onsets in (("2019-2025", onsets_full), ("incl_2026", onsets_all)):
              a15, b15 = pre15.reindex(onsets).values, pre15.reindex(ref_days).values
              a5, b5 = pre5.reindex(onsets).values, pre5.reindex(ref_days).values
              # έλεγχος ανά έτος (block): πρόσημο της διαφοράς μέσα σε κάθε έτος με γεγονός
              yrs, agree = [], 0
              for y in sorted(set(onsets.year)):
                ay = pre15.reindex(onsets[onsets.year == y]).values
                by = pre15.reindex(ref_days[ref_days.year == y]).values
                if np.isfinite(ay).sum() and np.isfinite(by).sum():
                    yrs.append(np.sign(np.nanmean(ay) - np.nanmean(by)))
              d15 = cohens_d(a15, b15)
              if yrs and np.isfinite(d15):
                agree = int(sum(1 for s_ in yrs if s_ == np.sign(d15)))
              auc15, auc5 = auc(a15, b15), auc(a5, b5)
              # Cliff's δ = 2·AUC − 1: effect size χωρίς υπόθεση κανονικότητας — για zero-inflated/skewed (pr, friver)
              # το Cohen d υπερεκτιμά· προτιμήστε δ/AUC εκεί.
              rows.append(dict(cell=name, cell_id=cid, sample=sample, var=var, source_cell=src,
                             n_events=int(np.isfinite(a15).sum()), n_ref_days=int(np.isfinite(b15).sum()),
                             mean_z_pre15=round(float(np.nanmean(a15)), 3), mean_z_ref15=round(float(np.nanmean(b15)), 3),
                             cohen_d_15d=round(d15, 3), auc_15d=round(auc15, 3), cliffs_delta_15d=round(2 * auc15 - 1, 3),
                             cohen_d_5d=round(cohens_d(a5, b5), 3), auc_5d=round(auc5, 3), cliffs_delta_5d=round(2 * auc5 - 1, 3),
                             years_agree=agree, years_with_events=len(yrs),
                             coupling=("BFM state (ίδιο μοντέλο με chl)" if var in ("no3", "po4", "nh4", "chl", "ph", "o2")
                                       else "κλιματολογία (0 διαετήσια πληροφορία)" if var == "friver"
                                       else "physics/forcing (εξωτερικό ως προς BFM)")))
    tab = pd.DataFrame(rows)
    out_csv(tab, "prebloom_composite")
    for name in ("inner_nearest", "buoy_nearest"):
        t = tab[(tab.cell == name) & (tab["sample"] == "2019-2025")]
        print(f"\n{name} [δείγμα 2019–2025]: n_events={t.n_events.iloc[0]}, n_ref_days={t.n_ref_days.iloc[0]}")
        print(t[["var", "mean_z_pre15", "mean_z_ref15", "cohen_d_15d", "auc_15d", "cliffs_delta_15d", "cohen_d_5d", "auc_5d",
                 "cliffs_delta_5d", "years_agree", "years_with_events", "coupling"]].to_string(index=False))
        t2 = tab[(tab.cell == name) & (tab["sample"] == "incl_2026")].set_index("var")
        print(f"  [incl_2026: n_events={int(t2.n_events.iloc[0])}] " + " · ".join(
            f"{v} d={t2.loc[v, 'cohen_d_15d']:+.2f}/AUC {t2.loc[v, 'auc_15d']:.2f}" for v in ("thetao", "so", "mlotst", "pr")))

    fig, ax = plt.subplots(figsize=(9, 5))
    order = VARS
    for k, (name, mk, c) in enumerate((("inner_nearest", "o", "#1f77b4"), ("buoy_nearest", "s", "#d62728"))):
        t = tab[(tab.cell == name) & (tab["sample"] == "2019-2025")].set_index("var").reindex(order)
        ax.scatter(t.cohen_d_15d, np.arange(len(order)) + (k - 0.5) * 0.25, marker=mk, color=c, s=55, label=name)
    ax.axvline(0, color="k", lw=0.8)
    for x in (-0.5, 0.5):
        ax.axvline(x, color="#999", lw=0.6, ls="--")
    ax.set_yticks(range(len(order)), [f"{v}" + (" (BFM)" if v in ("no3", "po4", "nh4", "chl", "ph", "o2") else
                                                " (clim.)" if v == "friver" else "") for v in order])
    ax.invert_yaxis()
    ax.set_xlabel("Cohen d — μέση z-ανωμαλία 15 ημερών πριν την έναρξη vs μη-bloom (ίδιοι μήνες)")
    ax.set_title("Pre-bloom composite 2019–2025 (reanalysis, ΜΟΝΤΕΛΟ) — θετικό = υψηλότερο πριν από bloom", fontsize=10)
    ax.legend(fontsize=9)
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    savefig(fig, "prebloom_composite")
    return tab


# ============================================================================= Q4 — oxygen
def o2_saturation_mmol_m3(T: np.ndarray, S: np.ndarray) -> np.ndarray:
    """Garcia & Gordon (1992), συντελεστές Benson–Krause, μmol/kg → mmol/m³ με ρ ≈ 1,026 kg/L
    (σφάλμα πυκνότητας < 0,3 %). Επιφάνεια, 1 atm."""
    Ts = np.log((298.15 - T) / (273.15 + T))
    A = [5.80871, 3.20291, 4.17887, 5.10006, -9.86643e-2, 3.80369]
    B = [-7.01577e-3, -7.70028e-3, -1.13864e-2, -9.51519e-3]
    C0 = -2.75915e-7
    lnc = sum(a * Ts ** i for i, a in enumerate(A)) + S * sum(b * Ts ** i for i, b in enumerate(B)) + C0 * S ** 2
    return np.exp(lnc) * 1.026


def q4_oxygen(o2: pd.DataFrame, thetao: pd.DataFrame, so: pd.DataFrame, cat: pd.DataFrame, G: dict):
    hdr("Q4 — Οξυγόνο: εποχικός κύκλος, θερινά ελάχιστα, κορεσμός, σύγκριση με ΟΛΘ DO, hypoxia-proxy")
    d = o2.merge(thetao[["time", "cell_id", "thetao"]], on=["time", "cell_id"]).merge(
        so[["time", "cell_id", "so"]], on=["time", "cell_id"])
    d["o2_mgl"] = d.o2 * MMOL_TO_MGL
    d["o2_sat_pct"] = 100 * d.o2 / o2_saturation_mmol_m3(d.thetao.values, d.so.values)
    d["month"], d["year"] = d.time.dt.month, d.time.dt.year
    full = d[d.year.between(Y0, Y1)]

    # (α) εποχικός κύκλος ανά ομάδα
    rows = []
    for g, ids in G.items():
        s = full[full.cell_id.isin(ids)].groupby("month").agg(
            o2_mean=("o2", "mean"), o2_min=("o2", "min"), o2_max=("o2", "max"),
            sat_mean=("o2_sat_pct", "mean"), sat_min=("o2_sat_pct", "min"), sat_max=("o2_sat_pct", "max"))
        s["o2_mgl_mean"], s["o2_mgl_min"], s["o2_mgl_max"] = s.o2_mean * MMOL_TO_MGL, s.o2_min * MMOL_TO_MGL, s.o2_max * MMOL_TO_MGL
        s.insert(0, "group", g)
        rows.append(s.reset_index())
    seas = pd.concat(rows, ignore_index=True).round(3)
    out_csv(seas, "o2_seasonal")
    print("\nΜηνιαίος μέσος o2 (mg/L) και κορεσμός (%) — inner_nearest:")
    print(seas[seas.group == "inner_nearest"][["month", "o2_mgl_mean", "o2_mgl_min", "o2_mgl_max", "sat_mean", "sat_min", "sat_max"]]
          .round(2).to_string(index=False))

    # (β) θερινά ελάχιστα (Ιουν–Σεπ) ανά έτος και κελί + hypoxia proxy
    summer = d[d.month.between(6, 9)]
    smin = summer.groupby(["cell_id", "year"]).agg(o2_min=("o2", "min"), date_min=("time", lambda x: x.iloc[summer.loc[x.index, "o2"].values.argmin()]),
                                                   sat_min=("o2_sat_pct", "min")).reset_index()
    smin["o2_min_mgl"] = (smin.o2_min * MMOL_TO_MGL).round(3)
    smin = smin.merge(C.cells()[["cell_id", "lat", "lon"]], on="cell_id")
    smin[["o2_min", "sat_min"]] = smin[["o2_min", "sat_min"]].round(3)
    out_csv(smin, "o2_summer_minima")
    gulf = smin.groupby("year").agg(o2_min=("o2_min", "min"), o2_min_mgl=("o2_min_mgl", "min"),
                                    cell=("cell_id", lambda x: x.iloc[smin.loc[x.index, "o2_min"].values.argmin()]),
                                    date=("date_min", lambda x: x.iloc[smin.loc[x.index, "o2_min"].values.argmin()]))
    print("\nΘερινό (Ιουν–Σεπ) ελάχιστο o2 ανά έτος, όλα τα κελιά:")
    print(gulf.to_string())
    for name in ("inner_nearest", "buoy_nearest", "outer"):
        cid = C.CELLS[name]["cell_id"]
        print(f"  {name}: θερινά ελάχιστα mg/L ανά έτος "
              f"{smin[smin.cell_id == cid].set_index('year').o2_min_mgl.round(2).to_dict()}")
    n_hyp = int((d.o2 < HYPOXIA_MGL / MMOL_TO_MGL).sum())
    print(f"\nHypoxia-proxy: κελιό-ημέρες με o2 < {HYPOXIA_MGL} mg/L (= {HYPOXIA_MGL / MMOL_TO_MGL:.0f} mmol/m³): {n_hyp} από {len(d)}")
    print(f"  ελάχιστο o2 όλης της σειράς: {d.o2.min():.1f} mmol/m³ = {d.o2.min() * MMOL_TO_MGL:.2f} mg/L "
          f"({d.loc[d.o2.idxmin(), 'cell_id']} {d.loc[d.o2.idxmin(), 'time'].date()})· "
          f"ελάχιστος κορεσμός {d.o2_sat_pct.min():.1f} % · μέγιστος {d.o2_sat_pct.max():.1f} %")
    print(f"  κελιό-ημέρες με κορεσμό < 90 %: {int((d.o2_sat_pct < 90).sum())} · < 95 %: {int((d.o2_sat_pct < 95).sum())} "
          f"· > 110 %: {int((d.o2_sat_pct > 110).sum())}")

    # (γ) κορεσμός κατά τα blooms vs εκτός (inner_nearest)
    cid = C.CELLS["inner_nearest"]["cell_id"]
    di = d[d.cell_id == cid].set_index("time")
    inb = pd.Series(False, index=di.index)
    for _, r in cat[cat.cell == "inner_nearest"].iterrows():
        inb.loc[r.start:r.end] = True
    print(f"  inner_nearest κορεσμός: μέσος σε bloom-ημέρες {di.o2_sat_pct[inb].mean():.1f} % (n={int(inb.sum())}) "
          f"vs εκτός {di.o2_sat_pct[~inb].mean():.1f} %")

    # (δ) ΟΛΘ DO — ανά μήνα και ίδια ημερομηνία
    ol = C.olth("do_mg_l")
    olp = C.olth("do_pct")
    ol["month"] = ol.time.dt.month
    olp["month"] = olp.time.dt.month
    model_m = full[full.cell_id == cid].groupby("month").agg(model_mgl=("o2_mgl", "mean"), model_sat=("o2_sat_pct", "mean"))
    om = ol.groupby("month").agg(olth_mgl=("value", "mean"), olth_n=("value", "size"), olth_min=("value", "min"), olth_max=("value", "max"))
    op = olp.groupby("month").agg(olth_sat=("value", "mean"))
    cmp_m = model_m.join(om, how="left").join(op, how="left")
    cmp_m["bias_olth_minus_model_mgl"] = cmp_m.olth_mgl - cmp_m.model_mgl
    cmp_m["bias_sat_pct"] = cmp_m.olth_sat - cmp_m.model_sat
    cmp_m = cmp_m.reset_index().round(2)
    out_csv(cmp_m, "o2_olth_by_month")
    print("\nΟΛΘ DO (λιμάνι, 2014–2024, όλοι οι σταθμοί) vs μοντέλο inner_nearest (2019–2025) ανά μήνα:")
    print(cmp_m.dropna(subset=["olth_mgl"]).to_string(index=False))
    # ίδια ημερομηνία (2019+)
    same = []
    for t, grp in ol[ol.time >= "2019-01-01"].groupby("time"):
        mi = d[(d.cell_id == cid) & (d.time == t)]
        mr = d[d.cell_id.isin(G["clim_row"]) & (d.time == t)]
        if len(mi):
            same.append(dict(date=t.date(), olth_mean_mgl=round(grp.value.mean(), 2), olth_min=grp.value.min(), olth_max=grp.value.max(),
                             olth_sat_mean=round(olp[olp.time == t].value.mean(), 1),
                             model_inner_mgl=round(float(mi.o2_mgl.iloc[0]), 2), model_inner_sat=round(float(mi.o2_sat_pct.iloc[0]), 1),
                             model_climrow_mgl=round(float(mr.o2_mgl.mean()), 2),
                             diff_mgl=round(grp.value.mean() - float(mi.o2_mgl.iloc[0]), 2)))
    same = pd.DataFrame(same)
    out_csv(same, "o2_olth_same_day")
    print("\nΟΛΘ DO vs μοντέλο την ίδια ημερομηνία (2019+):")
    print(same.to_string(index=False))
    pre23, post23 = same[same.date < pd.Timestamp("2023-01-01").date()], same[same.date >= pd.Timestamp("2023-01-01").date()]
    print(f"  μέση διαφορά ΟΛΘ − μοντέλο: 2019–2022 {pre23.diff_mgl.mean():+.2f} mg/L (n={len(pre23)}) · "
          f"2023–2024 {post23.diff_mgl.mean():+.2f} mg/L (n={len(post23)})")

    # Σχήμα: εποχικός κύκλος mg/L με ΟΛΘ overlay + κορεσμός
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    ax = axes[0]
    si = seas[seas.group == "inner_nearest"].set_index("month")
    sb = seas[seas.group == "buoy_nearest"].set_index("month")
    ax.fill_between(si.index, si.o2_mgl_min, si.o2_mgl_max, color="#9ecae1", alpha=0.6, label="μοντέλο inner_nearest min–max")
    ax.plot(si.index, si.o2_mgl_mean, color="#08519c", lw=2, label="μοντέλο inner_nearest μέσος")
    ax.plot(sb.index, sb.o2_mgl_mean, color="#08519c", lw=1, ls="--", label="μοντέλο buoy_nearest μέσος")
    old = ol[ol.time < "2023-01-01"]
    new = ol[ol.time >= "2023-01-01"]
    ax.scatter(old.month + np.random.default_rng(0).uniform(-0.15, 0.15, len(old)), old.value, color="#e6550d", s=22,
               label="ΟΛΘ DO 2014–2022 (λιμάνι, 4 σταθμοί)", zorder=3)
    ax.scatter(new.month + np.random.default_rng(1).uniform(-0.15, 0.15, len(new)), new.value, color="#a50f15", marker="x", s=40,
               label="ΟΛΘ DO 2023–2024", zorder=3)
    ax.axhline(HYPOXIA_MGL, color="k", ls=":", lw=1)
    ax.text(12.4, HYPOXIA_MGL + 0.1, "υποξία 4 mg/L", fontsize=8, ha="right")
    ax.set_xticks(range(1, 13), MONTHS_EL)
    ax.set_ylabel("διαλυμένο O₂ (mg/L)")
    ax.set_title("Εποχικός κύκλος O₂ — μοντέλο (επιφάνεια 1 m) vs ΟΛΘ (λιμάνι, mask στο μοντέλο)", fontsize=10)
    ax.legend(fontsize=7.5, loc="lower left")
    ax.grid(alpha=0.3)
    ax = axes[1]
    ax.fill_between(si.index, si.sat_min, si.sat_max, color="#c7e9c0", alpha=0.7, label="μοντέλο inner_nearest min–max")
    ax.plot(si.index, si.sat_mean, color="#006d2c", lw=2, label="μοντέλο inner_nearest μέσος")
    oo = olp[olp.time < "2023-01-01"]
    on = olp[olp.time >= "2023-01-01"]
    ax.scatter(oo.month + np.random.default_rng(0).uniform(-0.15, 0.15, len(oo)), oo.value, color="#e6550d", s=22, label="ΟΛΘ κορεσμός 2014–2022", zorder=3)
    ax.scatter(on.month + np.random.default_rng(1).uniform(-0.15, 0.15, len(on)), on.value, color="#a50f15", marker="x", s=40, label="ΟΛΘ κορεσμός 2023–2024", zorder=3)
    ax.axhline(100, color="k", ls=":", lw=1)
    ax.set_xticks(range(1, 13), MONTHS_EL)
    ax.set_ylabel("κορεσμός O₂ (%)")
    ax.set_title("Κορεσμός O₂ — μοντέλο (Garcia & Gordon 1992 από thetao/so) vs ΟΛΘ do_pct", fontsize=10)
    ax.legend(fontsize=7.5, loc="lower left")
    ax.grid(alpha=0.3)
    fig.suptitle("Οξυγόνο: Copernicus MEDSEA reanalysis (ΜΟΝΤΕΛΟ) 2019–2025 και μετρήσεις ΟΛΘ 2014–2024", fontsize=11)
    fig.tight_layout()
    savefig(fig, "o2_seasonal_olth")
    return seas, smin, cmp_m, same


# ============================================================================= Q5 — pH
def q5_ph(ph: pd.DataFrame, chl: pd.DataFrame, thetao: pd.DataFrame, G: dict):
    hdr("Q5 — pH: εποχικός κύκλος, σύζευξη με chl, pH ≥ 8,5 πουθενά;, σύγκριση με ΟΛΘ (DA-4)")
    d = ph.copy()
    d["month"], d["year"] = d.time.dt.month, d.time.dt.year
    full = d[d.year.between(Y0, Y1)]
    rows = []
    for g, ids in G.items():
        s = full[full.cell_id.isin(ids)].groupby("month").agg(ph_mean=("ph", "mean"), ph_min=("ph", "min"), ph_max=("ph", "max"), ph_std=("ph", "std"))
        s.insert(0, "group", g)
        rows.append(s.reset_index())
    seas = pd.concat(rows, ignore_index=True).round(4)
    out_csv(seas, "ph_seasonal")
    print("\nΜηνιαίο pH (μοντέλο, total scale) — inner_nearest:")
    print(seas[seas.group == "inner_nearest"][["month", "ph_mean", "ph_min", "ph_max"]].round(3).to_string(index=False))
    print(f"\nΜέγιστο pH όλης της σειράς (37 κελιά, 2019-01 → 2026-07): {d.ph.max():.3f} "
          f"({d.loc[d.ph.idxmax(), 'cell_id']}, {d.loc[d.ph.idxmax(), 'time'].date()})· ελάχιστο {d.ph.min():.3f}")
    for t in (8.3, 8.4, 8.5):
        print(f"  κελιό-ημέρες με pH ≥ {t}: {int((d.ph >= t).sum())}")
    print("  μήνας με το μέγιστο μέσο pH ανά ομάδα:",
          seas.loc[seas.groupby("group").ph_mean.idxmax()][["group", "month", "ph_mean"]].to_dict("records"))
    jul = d[(d.month == 7)]
    print(f"  Ιούλιος, όλα τα κελιά/έτη: mean {jul.ph.mean():.3f}, max {jul.ph.max():.3f}· "
          f"inner_nearest Ιούλιος max {jul[jul.cell_id == C.CELLS['inner_nearest']['cell_id']].ph.max():.3f}")

    # σύζευξη pH–chl: ημερήσιες ανωμαλίες ανά κελί (Pearson, Spearman, partial | thetao, ανά έτος)
    pa = C.anomaly(ph, "ph")[["time", "cell_id", "ph_anom", "ph_z"]]
    ca = C.anomaly(chl, "chl")[["time", "cell_id", "chl_anom", "chl_z"]]
    ta = C.anomaly(thetao, "thetao")[["time", "cell_id", "thetao_anom"]]
    m = pa.merge(ca, on=["time", "cell_id"]).merge(ta, on=["time", "cell_id"])
    m["year"] = m.time.dt.year
    rows = []
    for cid, g in m.groupby("cell_id"):
        r = g.ph_anom.corr(g.chl_anom)
        rho = g.ph_anom.corr(g.chl_anom, method="spearman")
        # partial correlation |thetao_anom
        rxz, ryz = g.ph_anom.corr(g.thetao_anom), g.chl_anom.corr(g.thetao_anom)
        rp = (r - rxz * ryz) / np.sqrt((1 - rxz ** 2) * (1 - ryz ** 2))
        ry = g.groupby("year").apply(lambda x: x.ph_anom.corr(x.chl_anom), include_groups=False)
        # ευαισθησία pH σε chl: κλίση (pH ανά mg/m³) — OLS σε ανωμαλίες
        slope = np.polyfit(g.chl_anom, g.ph_anom, 1)[0]
        rows.append(dict(cell_id=cid, n_days=len(g), r_pearson=round(r, 3), rho_spearman=round(rho, 3),
                         r_partial_given_thetao=round(rp, 3), r_ph_thetao=round(rxz, 3),
                         r_by_year_min=round(ry.min(), 3), r_by_year_median=round(ry.median(), 3), r_by_year_max=round(ry.max(), 3),
                         years_positive=int((ry > 0).sum()), n_years=int(ry.size),
                         slope_ph_per_mg_m3=round(slope, 4)))
    corr = pd.DataFrame(rows).merge(C.cells()[["cell_id", "lat", "lon"]], on="cell_id")
    out_csv(corr, "ph_chl_correlation")
    print("\nΣυσχέτιση ημερήσιων ανωμαλιών pH–chl ανά κελί (αυτοσυσχετισμένες σειρές — effect size, όχι p-value):")
    print(f"  Pearson r: median {corr.r_pearson.median():.2f}, εύρος {corr.r_pearson.min():.2f}–{corr.r_pearson.max():.2f} · "
          f"partial | thetao: median {corr.r_partial_given_thetao.median():.2f} · "
          f"κελιά με r > 0 σε όλα τα έτη: {int((corr.years_positive == corr.n_years).sum())}/{len(corr)}")
    print(f"  κλίση pH ανά mg/m³ chl: median {corr.slope_ph_per_mg_m3.median():.3f}, max {corr.slope_ph_per_mg_m3.max():.3f}")
    for name in ("inner_nearest", "buoy_nearest", "outer"):
        cid = C.CELLS[name]["cell_id"]
        print(f"  {name}: " + corr[corr.cell_id == cid].drop(columns=["lat", "lon"]).iloc[0].to_dict().__repr__())

    # ΟΛΘ pH vs μοντέλο ανά μήνα και ίδια ημερομηνία
    ol = C.olth("ph")
    ol["month"] = ol.time.dt.month
    cid = C.CELLS["inner_nearest"]["cell_id"]
    mm = full[full.cell_id == cid].groupby("month").agg(model_ph=("ph", "mean"), model_ph_max=("ph", "max"))
    om = ol.groupby("month").agg(olth_ph=("value", "mean"), olth_n=("value", "size"), olth_max=("value", "max"))
    cmp_m = mm.join(om, how="left")
    cmp_m["bias_olth_minus_model"] = cmp_m.olth_ph - cmp_m.model_ph
    cmp_m = cmp_m.reset_index().round(3)
    out_csv(cmp_m, "ph_olth_by_month")
    print("\nΟΛΘ pH (NBS, λιμάνι, 2014–2024) vs μοντέλο inner_nearest (total scale, 2019–2025) ανά μήνα:")
    print(cmp_m.dropna(subset=["olth_ph"]).to_string(index=False))
    ol_excl = ol[ol.time < "2024-07-01"]
    print(f"  μέσο bias ΟΛΘ − μοντέλο (ίδιοι μήνες, χωρίς 2024-07): "
          f"{(cmp_m.set_index('month').loc[ol_excl.groupby('month').value.mean().index].model_ph.rsub(ol_excl.groupby('month').value.mean())).mean():+.3f}")
    print("  Σημείωση κλίμακας: pH_NBS − pH_total ≈ +0,10 έως +0,15 σε θαλασσινό νερό 25 °C — αναμενόμενο θετικό bias ~0,1 μόνο από την κλίμακα.")
    same = []
    for t, grp in ol[ol.time >= "2019-01-01"].groupby("time"):
        mi = d[(d.cell_id == cid) & (d.time == t)]
        if len(mi):
            same.append(dict(date=t.date(), olth_mean=round(grp.value.mean(), 3), olth_min=grp.value.min(), olth_max=grp.value.max(),
                             model_inner=round(float(mi.ph.iloc[0]), 3),
                             model_gulf_max_that_day=round(float(d[d.time == t].ph.max()), 3),
                             diff=round(grp.value.mean() - float(mi.ph.iloc[0]), 3)))
    same = pd.DataFrame(same)
    out_csv(same, "ph_olth_same_day")
    print("\nΟΛΘ pH vs μοντέλο την ίδια ημερομηνία (2019+):")
    print(same.to_string(index=False))

    # Εσωτερική συνέπεια ΟΛΘ ανά δειγματοληψία (DA-4): pH + DO + κορεσμός + TSS + μέθοδοι.
    # Φωτοσύνθεση που ανεβάζει το pH ανεβάζει ΚΑΙ το O2 (υπερκορεσμός)· pH 9 με DO 60 % δεν συμβαδίζουν.
    obs = C.observations()
    obs = obs[(obs.source == "olth") & obs.parameter.isin(["ph", "do_mg_l", "do_pct", "tss_mg_l"])
              & obs.censor.isna() & (obs.qc != "suspect") & obs.value.notna()]
    piv = obs.pivot_table(index="time", columns="parameter", values="value", aggfunc="mean")
    meth = obs.pivot_table(index="time", columns="parameter", values="method", aggfunc="first")[["ph", "do_mg_l"]]
    meth.columns = ["ph_method", "do_method"]
    cons = piv.join(meth).reset_index().rename(columns={"time": "campaign"})
    cons["date"] = cons.campaign.dt.date
    cons = cons.drop(columns="campaign")[["date", "ph", "do_mg_l", "do_pct", "tss_mg_l", "ph_method", "do_method"]].round(2)
    out_csv(cons, "olth_campaign_consistency")
    print("\nΟΛΘ ανά δειγματοληψία — μέσος 4 σταθμών (pH, DO, κορεσμός, TSS) και μέθοδοι:")
    print(cons.to_string(index=False))
    hi = cons[cons.ph > 8.5]
    print(f"  δειγματοληψίες με pH > 8,5: {len(hi)} → DO {hi.do_mg_l.tolist()} mg/L, κορεσμός {hi.do_pct.tolist()} % "
          f"(μοντέλο inner_nearest Ιούλιο: pH {mm.loc[7, 'model_ph']:.2f}, κορεσμός ~120 %)")

    # Σχήμα: scatter pH_anom vs chl_anom, χρωματισμένο ανά μήνα, inner & buoy
    fig, axes = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
    for ax, name in zip(axes, ("inner_nearest", "buoy_nearest")):
        cid = C.CELLS[name]["cell_id"]
        g = m[m.cell_id == cid]
        sc = ax.scatter(g.chl_anom, g.ph_anom, c=g.time.dt.month, cmap="twilight", s=6, alpha=0.6, vmin=1, vmax=12)
        r = corr[corr.cell_id == cid].iloc[0]
        ax.text(0.02, 0.97, f"r = {r.r_pearson:.2f} · ρ = {r.rho_spearman:.2f} · r|θ = {r.r_partial_given_thetao:.2f}\n"
                            f"ανά έτος: {r.r_by_year_min:.2f} … {r.r_by_year_max:.2f} · κλίση {r.slope_ph_per_mg_m3:.3f} pH/(mg/m³)",
                transform=ax.transAxes, va="top", fontsize=8.5, bbox=dict(fc="w", ec="#ccc"))
        ax.axhline(0, color="#999", lw=0.6)
        ax.axvline(0, color="#999", lw=0.6)
        ax.set_xlabel("ανωμαλία chl (mg/m³, από μηνιαίο μέσο κελιού)")
        ax.set_title(f"{name} {cid}" + (" (θέση σημαδούρας = ΕΚΤΙΜΗΣΗ)" if name == "buoy_nearest" else ""), fontsize=10)
        ax.grid(alpha=0.3)
    axes[0].set_ylabel("ανωμαλία pH (μονάδες pH)")
    cb = fig.colorbar(sc, ax=axes, ticks=range(1, 13), fraction=0.03, pad=0.02)
    cb.ax.set_yticklabels(MONTHS_EL, fontsize=8)
    fig.suptitle(f"pH vs chl — ημερήσιες ανωμαλίες 2019–2026 (reanalysis, ΜΟΝΤΕΛΟ)· μέγιστο pH μοντέλου {d.ph.max():.2f}, ΟΛΘ max 9,00 (07/2024)",
                 fontsize=10.5)
    savefig(fig, "ph_chl_scatter")
    return seas, corr, cmp_m, same


# ============================================================================= main
def main():
    print(C.CAVEAT)
    G = groups()
    print("\nΟμάδες κελιών:", {k: (v if len(v) < 6 else f"{len(v)} κελιά") for k, v in G.items()})
    chl = C.load("chl")
    data = {v: C.load(v) for v in ["thetao", "so", "mlotst", "pr", "friver", "no3", "po4", "nh4", "ph", "o2"]}
    data["chl"] = chl
    thr, exc, pcts = q1_exceedance(chl, G)
    cat, summ = q2_catalogue(chl, data["thetao"])
    comp = q3_composite(cat, data)
    q4_oxygen(data["o2"], data["thetao"], data["so"], cat, G)
    q5_ph(data["ph"], chl, data["thetao"], G)
    hdr("Τέλος — έξοδοι")
    for p in sorted(OUT.glob(f"{PREFIX}_*.csv")) + sorted(FIG.glob(f"{PREFIX}_*.png")):
        print(" ", p.relative_to(ROOT))
    print("\n" + C.CAVEAT)


if __name__ == "__main__":
    main()
