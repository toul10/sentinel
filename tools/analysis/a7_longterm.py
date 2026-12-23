"""
a7_longterm.py — Η 39ετής σειρά: τάση θέρμανσης, MHW με κανονική 30ετή βάση, δική μας
κλιματολογία 1991–2020, και πόσο εξαιρετική είναι η πρόσφατη περίοδος.

Δεδομένα: Copernicus MEDSEA reanalysis, ίδιο dataset_id με το 2019+ download
(`cmems_mod_med_phy-temp_my_4.2km_P1D-m`, `cmems_mod_med_phy-sal_my_4.2km_P1D-m`),
ενωμένο ιστορικό **1987-01-01 → 2026-07-31**, ημερήσιο, 37 υγρά κελιά 1/24°, βάθος 1,018 m.

Ερωτήσεις που απαντά (βλ. tools/analysis/FINDINGS_a7.md):
  Q0  Είναι η ένωση 1987–2018 (history download) + 2019–2026 (pilot download) ΣΥΝΕΧΗΣ;
      step dummy στο 2019 πάνω σε ετήσιους μέσους, ίδιο land mask, χωρίς κενά/διπλά.
      ΓΚΕΪΤ: αν το βήμα δεν είναι αμελητέο, κάθε τάση παρακάτω φέρει καβεάτ. → a7_join_check.csv
  Q1  Τάση θέρμανσης/αλάτισης 1987–2025 (39 πλήρη έτη) ανά κελί και ανά εποχή:
      OLS σε ετήσιους μέσους με CI διορθωμένο για lag-1 αυτοσυσχέτιση (n_eff, Weatherhead
      et al. 1998) + Theil–Sen (scipy, Kendall CI, ΧΩΡΙΣ AR διόρθωση). → a7_annual_means.csv,
      a7_trends_cells.csv, a7_trends_seasonal.csv
  Q2  Marine heatwaves κατά Hobday et al. 2016 με ΚΑΝΟΝΙΚΗ 30ετή βάση 1991–2020 (WMO normal),
      παράθυρο 11 ημ., p90, ≥5 ημ., ένωση κενών ≤2, κατηγορίες Hobday 2018. Σύγκριση με τα
      7ετή in-sample νούμερα του docs/71 §2· τάση ημερών MHW/έτος· έλεγχος κυκλικότητας με
      detrended σειρά. → a7_mhw_events.csv, a7_mhw_days_by_year.csv, a7_mhw_baseline_sensitivity.csv
  Q3  Δική μας κλιματολογία 1991–2020 (WMO normal) ανά κελί × ημέρα-έτους, και αποσύνθεση
      του +0,88 °C του docs/71 §1.3 σε (α) bias προϊόντος και (β) πραγματική θέρμανση, με
      δική μας κλιματολογία 1993–2020 period-matched στο προϊόν. → a7_climatology_1991_2020.csv,
      a7_clim_decomposition.csv
  Q4  Πού κατατάσσεται το 2024 (και τα γειτονικά έτη) στα 39: ετήσιος μέσος, καλοκαίρι (JJA),
      ημέρες MHW. → a7_year_ranks.csv

Σχήματα (docs/assets/patterns/): a7_annual_series.png, a7_trend_by_season.png,
a7_mhw_days_by_year.png, a7_climatology_1991_2020.png, a7_year_ranks.png

Τρέξιμο (από τη ρίζα του repo, idempotent — ξαναγράφει μόνο τα a7_* αρχεία):
  tools/copernicus/.venv/bin/python tools/analysis/a7_longterm.py

Cache: data/derived/cache/a7_{thetao,so}_long.parquet (gitignored, ~10 MB, ξαναφτιάχνεται μόνο του).
Το common.py ΔΕΝ πειράχτηκε — ο loader της μακράς σειράς είναι εδώ (load_long).

ΠΡΟΣΟΧΗ: το Copernicus είναι ΜΟΝΤΕΛΟ (reanalysis), όχι μέτρηση — βλ. common.CAVEAT.
Καμία γραμμή αυτού του αρχείου δεν είναι μέτρηση του Θερμαϊκού· είναι μοτίβα μοντέλου.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from scipy import stats  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common as C  # noqa: E402

PREFIX = "a7"
NAMED = ["inner_nearest", "buoy_nearest", "clim_cell", "outer"]

# --- περίοδοι (κάθε νούμερο στο FINDINGS φέρει ποια από αυτές χρησιμοποιεί) -------------
FULL0, FULL1 = 1987, 2025          # πλήρη έτη της ενωμένης σειράς (39). Το 2026 σταματά 31/7.
WMO0, WMO1 = 1991, 2020            # WMO standard normal — η βάση Hobday εδώ
ALT0, ALT1 = 1987, 2016            # εναλλακτική 30ετία (ευαισθησία)
PROD0, PROD1 = 1993, 2020          # περίοδος του Copernicus climatology προϊόντος
SEAM_YEAR = 2019                   # πρώτο έτος του pilot download
INTERIM_SUSPECT_FROM = 2025        # M8: ο κύκλος 2025-08→2026-07 είναι πιθανό interim/NRT τμήμα

HIST_DIR = {"thetao": "temperature-history", "so": "salinity-history"}

GREEK_VAR = {"thetao": "Θερμοκρασία thetao (°C)", "so": "Αλατότητα so (PSU)"}
MONTHS_GR = ["Ιαν", "Φεβ", "Μαρ", "Απρ", "Μαϊ", "Ιουν", "Ιουλ", "Αυγ", "Σεπ", "Οκτ", "Νοε", "Δεκ"]
SEASONS = {"DJF": (12, 1, 2), "MAM": (3, 4, 5), "JJA": (6, 7, 8), "SON": (9, 10, 11)}
SEASON_GR = {"DJF": "Χειμώνας (Δεκ–Φεβ)", "MAM": "Άνοιξη (Μαρ–Μάι)",
             "JJA": "Καλοκαίρι (Ιουν–Αυγ)", "SON": "Φθινόπωρο (Σεπ–Νοε)"}

# Παλέτα: ΙΔΙΑ με το a1_seasonal.py (συνέπεια deck), όχι νέα.
COLOR = {"inner_nearest": "#2a78d6", "buoy_nearest": "#eb6834", "clim_cell": "#1baf7a", "outer": "#eda100"}
MARKER = {"inner_nearest": "o", "buoy_nearest": "s", "clim_cell": "^", "outer": "D"}
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e6e5e1"
MHW_CAT_COLOR = {1: "#f4b6b5", 2: "#e66767", 3: "#c62828", 4: "#7a0f0f"}
MHW_CAT_NAME = {1: "I Moderate", 2: "II Strong", 3: "III Severe", 4: "IV Extreme"}

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK,
    "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
    "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False, "figure.dpi": 130,
    "axes.axisbelow": True,
})


def out(name: str) -> Path:
    return C.OUT_DIR / f"{PREFIX}_{name}.csv"


def fig(name: str) -> Path:
    return C.FIG_DIR / f"{PREFIX}_{name}.png"


def label(name: str) -> str:
    c = C.CELLS[name]
    if name == "clim_cell":
        return f"clim_cell (μέσος 4 κελιών, 40,479 N)"
    est = " ΕΚΤΙΜΗΣΗ" if c.get("estimate") else ""
    return f"{name} {c['cell_id']} ({c['lat']:.3f} N {c['lon']:.3f} E){est}"


# ============================================================================ loader (ΔΕΝ αγγίζει common.py)
def load_long(var: str) -> pd.DataFrame:
    """Ενωμένη ημερήσια σειρά 1987-01-01 → 2026-07-31, tidy [time, lat, lon, cell_id, var].

    Το history CSV κατέβηκε με maximum_depth=5 → περιέχει ΔΥΟ επίπεδα βάθους (1,0182366 και
    3,1657474 m)· κρατάμε ΜΟΝΟ το 1,0182366 ώστε να ταιριάζει με το 2019+ download (C.DEPTH_M).
    Το 2019+ έρχεται από το common.load() (ίδιο tidy schema, ίδιο cell_id).
    """
    pq = C.CACHE / f"{PREFIX}_{var}_long.parquet"
    if pq.exists():
        return pd.read_parquet(pq)
    d = C.EXT / HIST_DIR[var]
    csvs = sorted(d.glob("*.csv"))
    if len(csvs) != 1:
        raise FileNotFoundError(f"{d}: περίμενα ένα CSV, βρήκα {len(csvs)}")
    h = pd.read_csv(csvs[0], parse_dates=["time"])
    depths = np.sort(h["depth"].dropna().unique())
    keep = depths[np.argmin(np.abs(depths - C.DEPTH_M))]
    if abs(keep - C.DEPTH_M) > 1e-4:
        raise ValueError(f"{var}: το επίπεδο {C.DEPTH_M} δεν υπάρχει στο history ({depths})")
    h = h[np.isclose(h["depth"], keep)].drop(columns="depth")
    h = h.rename(columns={"latitude": "lat", "longitude": "lon"}).dropna(subset=[var])
    h["cell_id"] = C.cell_id_of(h["lat"], h["lon"])
    h = h[["time", "lat", "lon", "cell_id", var]]
    r = C.load(var)                      # 2019-01-01 → 2026-07-31, ήδη dropna
    if h.time.max() >= r.time.min():
        raise ValueError(f"{var}: επικάλυψη ιστορικού/pilot ({h.time.max()} ≥ {r.time.min()})")
    df = pd.concat([h, r], ignore_index=True).sort_values(["cell_id", "time"]).reset_index(drop=True)
    pq.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(pq, index=False)
    return df


def series(df: pd.DataFrame, var: str, name: str) -> pd.Series:
    """Ημερήσια σειρά για ονομαστικό κελί (clim_cell = μέσος των 4 κελιών, όπως στο a1)."""
    s = C.at(df, name).groupby("time")[var].mean().sort_index()
    s.index = pd.DatetimeIndex(s.index)
    return s


def cell_series(df: pd.DataFrame, var: str, cid: str) -> pd.Series:
    s = df.loc[df.cell_id == cid].set_index("time")[var].sort_index()
    s.index = pd.DatetimeIndex(s.index)
    return s


# ============================================================================ Q0 seam check
def season_year(idx: pd.DatetimeIndex) -> np.ndarray:
    """Έτος εποχής: ο Δεκέμβριος ανήκει στο DJF του ΕΠΟΜΕΝΟΥ έτους (αλλιώς Ιαν+Δεκ ίδιου έτους
    μπαίνουν στο ίδιο «DJF», που δεν είναι εποχή)."""
    return (idx.year + (idx.month == 12).astype(int)).to_numpy()


def annual_table(df: pd.DataFrame, var: str) -> pd.DataFrame:
    """Ετήσιοι/εποχικοί μέσοι ανά κελί, με σημαία πληρότητας. Το 2026 (έως 31/7) και το
    DJF του πρώτου/τελευταίου έτους σημειώνονται ως ΜΗ πλήρη και δεν μπαίνουν σε τάσεις."""
    d = df.copy()
    d["year"] = d.time.dt.year
    d["month"] = d.time.dt.month
    d["syear"] = season_year(pd.DatetimeIndex(d.time))
    rows = []
    g = d.groupby(["cell_id", "year"])[var].agg(mean="mean", n="count").reset_index()
    g["season"] = "ANN"
    g["complete"] = g.n >= 360
    rows.append(g.rename(columns={"year": "period_year"}))
    for s, months in SEASONS.items():
        yr = "syear" if s == "DJF" else "year"
        sub = d[d.month.isin(months)]
        gg = sub.groupby(["cell_id", yr])[var].agg(mean="mean", n="count").reset_index()
        gg["season"] = s
        gg["complete"] = gg.n >= 88          # DJF 90/91, MAM 92, JJA 92, SON 91
        rows.append(gg.rename(columns={yr: "period_year"}))
    t = pd.concat(rows, ignore_index=True)
    return t.merge(C.cells()[["cell_id", "lat", "lon"]], on="cell_id", how="left")


def q0_join(long: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Είναι συνεχής η ένωση; (α) ίδιο σύνολο υγρών κελιών, (β) καθημερινό πλέγμα χωρίς κενά/
    διπλά, (γ) step dummy στο 2019 πάνω σε ετήσιους μέσους: mean ~ a + b·year + c·1[year≥2019].
    Το c είναι η ασυνέχεια ΚΑΘΑΡΑ από την τάση. (δ) τάση 1987–2018 μόνη vs πλήρης."""
    rows = []
    for var, df in long.items():
        hist_ids = set(df.loc[df.time.dt.year < SEAM_YEAR, "cell_id"].unique())
        pilot_ids = set(df.loc[df.time.dt.year >= SEAM_YEAR, "cell_id"].unique())
        common_ids = sorted(hist_ids & pilot_ids)
        # πλέγμα χρόνου ανά κελί
        gaps, dups = 0, 0
        for cid in common_ids:
            t = df.loc[df.cell_id == cid, "time"]
            dt = t.diff().dropna()
            gaps += int((dt > pd.Timedelta("1D")).sum())
            dups += int((dt == pd.Timedelta("0D")).sum())
        ann = annual_table(df, var)
        ann = ann[(ann.season == "ANN") & ann.complete & ann.period_year.between(FULL0, FULL1)]
        for cid in common_ids:
            a = ann[ann.cell_id == cid].sort_values("period_year")
            y, v = a.period_year.to_numpy(float), a["mean"].to_numpy()
            X = np.column_stack([np.ones_like(y), y - y.mean(), (y >= SEAM_YEAR).astype(float)])
            beta, *_ = np.linalg.lstsq(X, v, rcond=None)
            resid = v - X @ beta
            dof = len(y) - X.shape[1]
            s2 = resid @ resid / dof
            cov = s2 * np.linalg.inv(X.T @ X)
            se_step = float(np.sqrt(cov[2, 2]))
            pre = a[a.period_year < SEAM_YEAR]
            sl_pre = stats.linregress(pre.period_year, pre["mean"]).slope * 10
            sl_all = stats.linregress(y, v).slope * 10
            rows.append(dict(var=var, cell_id=cid,
                             n_wet_hist=len(hist_ids), n_wet_pilot=len(pilot_ids),
                             wet_sets_equal=bool(hist_ids == pilot_ids), time_gaps=gaps, time_dups=dups,
                             step_2019=float(beta[2]), step_se=se_step, step_t=float(beta[2] / se_step),
                             trend_dec_1987_2018=float(sl_pre), trend_dec_1987_2025=float(sl_all),
                             trend_diff=float(sl_all - sl_pre)))
    t = pd.DataFrame(rows)
    t.to_csv(out("join_check"), index=False, float_format="%.4f")
    return t


# ============================================================================ Q1 τάσεις
def trend_ols_ar1(years: np.ndarray, vals: np.ndarray) -> dict:
    """OLS σε ΕΤΗΣΙΟΥΣ (ή εποχικούς) μέσους, με CI διορθωμένο για lag-1 αυτοσυσχέτιση:
    n_eff = n(1−r₁)/(1+r₁) πάνω στα residuals, se × sqrt((1+r₁)/(1−r₁)), t με n_eff−2 df
    (Weatherhead et al. 1998· Santer et al. 2008). Οι ετήσιοι μέσοι είναι σε μεγάλο βαθμό
    ανεξάρτητοι — το r₁ εδώ μετράει πόσο ΔΕΝ είναι. Επιστρέφει τάση ανά ΔΕΚΑΕΤΙΑ."""
    n = len(years)
    lr = stats.linregress(years, vals)
    resid = vals - (lr.intercept + lr.slope * years)
    r1 = float(np.corrcoef(resid[:-1], resid[1:])[0, 1]) if n > 3 else 0.0
    r1c = float(np.clip(r1, 0.0, 0.95))                       # αρνητικό r₁ → καμία διεύρυνση (συντηρητικό)
    n_eff = n * (1 - r1c) / (1 + r1c)
    infl = np.sqrt((1 + r1c) / (1 - r1c))
    se = lr.stderr * infl
    dof = max(n_eff - 2, 1.0)
    tcrit = float(stats.t.ppf(0.975, dof))
    p = float(2 * stats.t.sf(abs(lr.slope / se), dof)) if se > 0 else np.nan
    return dict(n=n, slope_dec=lr.slope * 10, se_dec=se * 10, ci_lo_dec=(lr.slope - tcrit * se) * 10,
                ci_hi_dec=(lr.slope + tcrit * se) * 10, r1_resid=r1, n_eff=n_eff, p_ar1=p,
                r2=lr.rvalue ** 2)


def trend_theilsen(years: np.ndarray, vals: np.ndarray) -> dict:
    """Theil–Sen (ανθεκτικό στα ακραία) + Mann–Kendall τ. ΠΡΟΣΟΧΗ: το CI του theilslopes
    είναι Kendall-based και ΔΕΝ διορθώνεται για αυτοσυσχέτιση — δεν είναι ισοδύναμο με το OLS+AR1."""
    sl, ic, lo, hi = stats.theilslopes(vals, years, 0.95)
    tau, p = stats.kendalltau(years, vals)
    return dict(ts_slope_dec=sl * 10, ts_ci_lo_dec=lo * 10, ts_ci_hi_dec=hi * 10,
                kendall_tau=float(tau), kendall_p=float(p))


def q1_trends(long: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    ann_all, trend_rows, seas_rows = [], [], []
    named_id = {C.CELLS[n]["cell_id"]: n for n in NAMED if n != "clim_cell"}
    for var, df in long.items():
        t = annual_table(df, var)
        t.insert(0, "var", var)
        t["cell"] = t.cell_id.map(named_id).fillna("")
        ann_all.append(t)
        for season in ["ANN"] + list(SEASONS):
            sub = t[(t.season == season) & t.complete & t.period_year.between(FULL0, FULL1)]
            for cid, g in sub.groupby("cell_id"):
                g = g.sort_values("period_year")
                y, v = g.period_year.to_numpy(float), g["mean"].to_numpy()
                row = dict(var=var, cell=named_id.get(cid, ""), cell_id=cid, season=season,
                           year_first=int(y[0]), year_last=int(y[-1]),
                           mean_all=float(v.mean()), **trend_ols_ar1(y, v), **trend_theilsen(y, v))
                (trend_rows if season == "ANN" else seas_rows).append(row)
            # και για τα ονομαστικά «σύνθετα» κελιά (clim_cell = μέσος 4 κελιών)
            ids = C.CELLS["clim_cell"]["cell_ids"]
            gg = (sub[sub.cell_id.isin(ids)].groupby("period_year")["mean"].mean().reset_index()
                  .sort_values("period_year"))
            if len(gg) > 5:
                y, v = gg.period_year.to_numpy(float), gg["mean"].to_numpy()
                row = dict(var=var, cell="clim_cell", cell_id="r04c04-07", season=season,
                           year_first=int(y[0]), year_last=int(y[-1]),
                           mean_all=float(v.mean()), **trend_ols_ar1(y, v), **trend_theilsen(y, v))
                (trend_rows if season == "ANN" else seas_rows).append(row)
    ann = pd.concat(ann_all, ignore_index=True)
    tr = pd.DataFrame(trend_rows)
    se = pd.DataFrame(seas_rows)
    ann.to_csv(out("annual_means"), index=False, float_format="%.4f")
    tr.to_csv(out("trends_cells"), index=False, float_format="%.4f")
    se.to_csv(out("trends_seasonal"), index=False, float_format="%.4f")
    return ann, tr, se


def fig_annual_series(ann: pd.DataFrame, tr: pd.DataFrame) -> None:
    f, axes = plt.subplots(2, 1, figsize=(11.5, 7.2), constrained_layout=True)
    for ax, var in zip(axes, ["thetao", "so"]):
        for n in NAMED:
            a = ann[(ann["var"] == var) & (ann.season == "ANN") & ann.complete
                    & ann.period_year.between(FULL0, FULL1)]
            ids = C.CELLS[n].get("cell_ids", [C.CELLS[n]["cell_id"]])
            g = a[a.cell_id.isin(ids)].groupby("period_year")["mean"].mean()
            ax.plot(g.index, g.values, color=COLOR[n], lw=1.1, marker=MARKER[n], ms=3.2,
                    label=label(n), alpha=0.95)
            r = tr[(tr["var"] == var) & (tr.season == "ANN") & (tr.cell == n)]
            if len(r):
                r = r.iloc[0]
                x = np.array([FULL0, FULL1], float)
                yy = g.mean() + (x - g.index.to_numpy().mean()) * r.slope_dec / 10
                ax.plot(x, yy, color=COLOR[n], lw=2.2, ls="--", alpha=0.55)
        ax.set_ylabel(GREEK_VAR[var])
        ax.set_xlim(FULL0 - 0.6, FULL1 + 0.6)
        u = "°C" if var == "thetao" else "PSU"
        rr = tr[(tr["var"] == var) & (tr.season == "ANN") & (tr.cell != "")]
        txt = " · ".join(f"{n}: {rr[rr.cell == n].slope_dec.iloc[0]:+.3f}" for n in NAMED if (rr.cell == n).any())
        ax.set_title(f"{GREEK_VAR[var]} — ετήσιοι μέσοι {FULL0}–{FULL1}\nγραμμική τάση ({u}/δεκαετία): {txt}",
                     loc="left", fontsize=9, color=INK)
    axes[0].legend(ncol=2, fontsize=8, loc="upper left")
    f.suptitle("39 έτη Copernicus MEDSEA reanalysis (ΜΟΝΤΕΛΟ 4,2 km, βάθος 1,018 m) — ΟΧΙ μέτρηση. "
               "Ένωση download 1987–2018 + 2019–2026, ίδιο dataset_id.",
               fontsize=9, color=INK2, y=1.04, x=0.01, ha="left")
    f.savefig(fig("annual_series"), bbox_inches="tight")
    plt.close(f)


def fig_trend_by_season(tr: pd.DataFrame, se: pd.DataFrame) -> None:
    both = pd.concat([tr, se], ignore_index=True)
    order = ["ANN", "DJF", "MAM", "JJA", "SON"]
    f, axes = plt.subplots(1, 2, figsize=(11.5, 4.3), constrained_layout=True)
    for ax, var in zip(axes, ["thetao", "so"]):
        w = 0.19
        for k, n in enumerate(NAMED):
            d = both[(both["var"] == var) & (both.cell == n)].set_index("season").reindex(order)
            x = np.arange(len(order)) + (k - 1.5) * w
            err = np.vstack([d.slope_dec - d.ci_lo_dec, d.ci_hi_dec - d.slope_dec])
            ax.bar(x, d.slope_dec, w, color=COLOR[n], label=label(n) if var == "thetao" else None,
                   edgecolor="white", linewidth=0.5)
            ax.errorbar(x, d.slope_dec, yerr=err, fmt="none", ecolor=INK2, elinewidth=0.9, capsize=2)
        ax.axhline(0, color=INK2, lw=0.8)
        ax.set_xticks(np.arange(len(order)))
        ax.set_xticklabels(["Έτος"] + [SEASON_GR[s].split(" ")[0] for s in order[1:]])
        u = "°C" if var == "thetao" else "PSU"
        ax.set_ylabel(f"τάση {u} / δεκαετία")
        ax.set_title(f"{GREEK_VAR[var]} — τάση ανά εποχή, {FULL0}–{FULL1}", loc="left", fontsize=9.5)
        lo, hi = ax.get_ylim()
        ax.set_ylim(lo, hi + 0.42 * (hi - lo))     # χώρος για το legend πάνω από τις μπάρες
    axes[0].legend(ncol=2, fontsize=7, loc="upper left")
    f.suptitle("OLS σε ετήσιους/εποχικούς μέσους· 95 % CI διορθωμένο για lag-1 αυτοσυσχέτιση (n_eff, Weatherhead 1998). "
               "Copernicus MEDSEA reanalysis = ΜΟΝΤΕΛΟ, όχι μέτρηση.",
               fontsize=8.5, color=INK2, y=1.06, x=0.01, ha="left")
    f.savefig(fig("trend_by_season"), bbox_inches="tight")
    plt.close(f)


def river_cell_check(long: dict[str, pd.DataFrame], tr: pd.DataFrame) -> pd.DataFrame:
    """Το r04c05 είναι το ΜΟΝΟ κελί με friver > 0 (README): εκεί το μοντέλο ρίχνει όλη την
    απορροή Αξιού/Λουδία/Αλιάκμονα. Αν το friver του μοντέλου είναι επαναλαμβανόμενη κλιματολογία
    (μηδενική διετήσια διακύμανση), τότε η τάση αλατότητας κοντά στο δέλτα ΔΕΝ είναι εύρημα.
    # `friver`: ΕΠΟΧΙΚΟ ΠΛΑΙΣΙΟ ΜΟΝΤΕΛΟΥ — ΟΧΙ παρατηρούμενη παροχή. Ανακατασκευάζεται από τη δική του
    # κλιματολογία ημέρας-του-έτους με R² = 0,99990· τα «γεγονότα» είναι 15–17 Απριλίου κάθε
    # έτους. Ως δυναμικός predictor ισοδυναμεί με dummy μήνα (`24` §2.92).
    ΠΡΟΣΟΧΗ: το friver υπάρχει μόνο στο 2019+ download — ο έλεγχος αφορά μόνο αυτή την περίοδο."""
    rows = []
    fr = C.load("friver")
    fr = fr[fr.cell_id == "r04c05"].copy()
    fr["year"], fr["doy"] = fr.time.dt.year, fr.time.dt.dayofyear
    yr = fr[fr.year.between(2019, 2025)].groupby("year")["friver"].mean()
    # Ίδιο ημερολόγιο κάθε χρόνο; συσχέτιση κάθε έτους με τον μέσο του day-of-year κύκλου.
    piv = fr[fr.year.between(2019, 2025)].pivot_table(index="doy", columns="year", values="friver")
    piv = piv.loc[piv.index <= 365].dropna()
    ref = piv.mean(axis=1)
    cors = {int(y): float(np.corrcoef(piv[y], ref)[0, 1]) for y in piv.columns}
    ident = float(np.nanmax([np.abs(piv[a] - piv[b]).max() for a in piv.columns for b in piv.columns if a < b]))
    mean_fr = float(ref.mean())
    rel = ident / mean_fr
    rows.append(dict(check="friver_r04c05_2019_2025", mean_friver=mean_fr,
                     year_mean_cv=float(yr.std() / yr.mean()),
                     doy_corr_min=min(cors.values()), doy_corr_mean=float(np.mean(list(cors.values()))),
                     max_abs_diff_between_years=ident, max_rel_diff_between_years=rel,
                     verdict=("σχεδόν επαναλαμβανόμενο εποχικό ημερολόγιο (corr>0,999) με μεταβλητό πλάτος"
                              if min(cors.values()) > 0.99 else "έχει πραγματική διετήσια διακύμανση")))
    for cid in ["r04c05"] + [C.CELLS[n]["cell_id"] for n in NAMED if n != "clim_cell"]:
        r = tr[(tr["var"] == "so") & (tr.cell_id == cid)]
        if len(r):
            r = r.iloc[0]
            rows.append(dict(check=f"so_trend_{cid}", slope_dec=float(r.slope_dec),
                             ci_lo_dec=float(r.ci_lo_dec), ci_hi_dec=float(r.ci_hi_dec),
                             ts_slope_dec=float(r.ts_slope_dec), kendall_p=float(r.kendall_p)))
    t = pd.DataFrame(rows)
    t.to_csv(out("river_cell_check"), index=False, float_format="%.6g")
    return t


# ============================================================================ Q2 MHW (Hobday 2016, βάση 30 ετών)
# Οι τρεις συναρτήσεις doy366/hobday_clim/mhw_events είναι ΑΥΤΟΥΣΙΑ αντίγραφα από το
# a1_seasonal.py — επίτηδες. Αν αλλάξει έστω μία γραμμή, η σύγκριση «30ετής βάση vs 7ετής
# in-sample του docs/71 §2» παύει να είναι σύγκριση βάσης και γίνεται σύγκριση αλγορίθμων.
def doy366(idx: pd.DatetimeIndex) -> np.ndarray:
    """Ημέρα έτους σε ημερολόγιο 366 ημερών: 1 Μαρτίου = 61 πάντα (η 29/2 = 60 μόνο σε δίσεκτα)."""
    return (idx.dayofyear + ((~idx.is_leap_year) & (idx.month > 2)).astype(int)).to_numpy()


def hobday_clim(s: pd.Series, clim_years: list[int], window: int = 5, pctile: float = 90, smooth: int = 31):
    """Ημερήσια κλιματολογία και κατώφλι (εκατοστημόριο) κατά Hobday et al. 2016."""
    base = s[s.index.year.isin(clim_years)]
    d = doy366(base.index)
    v = base.to_numpy()
    by = {k: v[d == k] for k in range(1, 367)}
    clim, thr, n = np.zeros(366), np.zeros(366), np.zeros(366, int)
    for k in range(1, 367):
        pool = np.concatenate([by[((k - 1 + off) % 366) + 1] for off in range(-window, window + 1)])
        clim[k - 1], thr[k - 1], n[k - 1] = pool.mean(), np.percentile(pool, pctile), len(pool)
    half = smooth // 2

    def circ(x):
        pad = np.concatenate([x[-half:], x, x[:half]])
        return np.convolve(pad, np.ones(smooth) / smooth, mode="valid")
    return circ(clim), circ(thr), n


def mhw_events(s: pd.Series, clim: np.ndarray, thr: np.ndarray, min_dur: int = 5, max_gap: int = 2) -> pd.DataFrame:
    """Γεγονότα: ≥min_dur συνεχόμενες ημέρες > thr· κενά ≤max_gap ενώνονται (joinAcrossGaps).
    Κατηγορία Hobday et al. 2018 = floor(max_int / (thr−clim) στην κορυφή)."""
    d = doy366(s.index)
    c, t = clim[d - 1], thr[d - 1]
    x = s.to_numpy()
    above = x > t
    runs = []
    i, n = 0, len(x)
    while i < n:
        if above[i]:
            j = i
            while j + 1 < n and above[j + 1]:
                j += 1
            if j - i + 1 >= min_dur:
                runs.append([i, j])
            i = j + 1
        else:
            i += 1
    merged = []
    for r in runs:
        if merged and r[0] - merged[-1][1] - 1 <= max_gap:
            merged[-1][1] = r[1]
        else:
            merged.append(r)
    rows = []
    for a, b in merged:
        anom = x[a:b + 1] - c[a:b + 1]
        k = int(np.argmax(anom))
        width = t[a + k] - c[a + k]
        cat = int(min(4, max(1, np.floor(anom[k] / width)))) if width > 0 else 1
        rows.append(dict(start=s.index[a].date(), end=s.index[b].date(), duration_days=b - a + 1,
                         peak_date=s.index[a + k].date(), max_intensity=anom[k], mean_intensity=anom.mean(),
                         cum_intensity=anom.sum(), max_over_threshold=float((x[a:b + 1] - t[a:b + 1]).max()),
                         thr_minus_clim_at_peak=width, category=cat, category_name=MHW_CAT_NAME[cat],
                         peak_thetao=x[a + k]))
    return pd.DataFrame(rows)


def _days_by_year(s: pd.Series, ev: pd.DataFrame, clim: np.ndarray) -> pd.DataFrame:
    d = doy366(s.index)
    anom = s.to_numpy() - clim[d - 1]
    in_ev = np.zeros(len(s), bool)
    for _, e in ev.iterrows():
        in_ev[(s.index.date >= e.start) & (s.index.date <= e.end)] = True
    rows = []
    for y in range(int(s.index.year.min()), int(s.index.year.max()) + 1):
        m = np.asarray(s.index.year == y)
        rows.append(dict(year=y, mhw_days=int(in_ev[m].sum()), n_days=int(m.sum()),
                         complete_year=bool(m.sum() >= 360),
                         n_events=int((ev.start.map(lambda x: x.year) == y).sum()) if len(ev) else 0,
                         mean_anom=float(anom[m].mean()), max_anom=float(anom[m].max()),
                         cum_intensity=float(anom[m & in_ev].sum())))
    return pd.DataFrame(rows)


def _detrend_daily(s: pd.Series) -> pd.Series:
    """Αφαιρεί τη γραμμική τάση (OLS σε ημερήσιες τιμές vs χρόνος) — για τον έλεγχο κυκλικότητας
    του Q2: με σταθερή βάση, οι ημέρες MHW ΠΡΕΠΕΙ να αυξάνονται όσο ανεβαίνει ο μέσος."""
    x = (s.index - s.index[0]).days.to_numpy(float)
    lr = stats.linregress(x, s.to_numpy())
    return pd.Series(s.to_numpy() - lr.slope * (x - x.mean()), index=s.index)


def q2_mhw(thetao: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    wmo = list(range(WMO0, WMO1 + 1))
    alt = list(range(ALT0, ALT1 + 1))
    named_id = {C.CELLS[n]["cell_id"]: n for n in NAMED if n != "clim_cell"}
    ev_rows, day_rows, sens_rows, curves = [], [], [], {}
    for cid in list(C.cells().cell_id):
        s = cell_series(thetao, "thetao", cid)
        assert s.index.is_monotonic_increasing and (s.index.to_series().diff().dropna() == pd.Timedelta("1D")).all()
        clim, thr, npd = hobday_clim(s, wmo)
        ev = mhw_events(s, clim, thr)
        ev.insert(0, "cell", named_id.get(cid, ""))
        ev.insert(1, "cell_id", cid)
        ev.insert(2, "baseline", f"{WMO0}-{WMO1}")
        ev_rows.append(ev)
        d = _days_by_year(s, ev, clim)
        d.insert(0, "cell", named_id.get(cid, ""))
        d.insert(1, "cell_id", cid)
        d.insert(2, "baseline", f"{WMO0}-{WMO1}")
        day_rows.append(d)
        if cid in named_id:
            curves[named_id[cid]] = dict(s=s, clim=clim, thr=thr, ev=ev, npd=npd, days=d)
        # ---- ευαισθησίες: (α) άλλη 30ετία, (β) detrended σειρά (κυκλικότητα)
        c2, t2, _ = hobday_clim(s, alt)
        d2 = _days_by_year(s, mhw_events(s, c2, t2), c2)
        sd = _detrend_daily(s)
        c3, t3, _ = hobday_clim(sd, wmo)
        d3 = _days_by_year(sd, mhw_events(sd, c3, t3), c3)
        for y in range(FULL0, 2027):
            r1 = d[d.year == y].iloc[0]
            sens_rows.append(dict(cell=named_id.get(cid, ""), cell_id=cid, year=y,
                                  complete_year=bool(r1.complete_year),
                                  days_wmo=int(r1.mhw_days),
                                  days_alt=int(d2[d2.year == y].mhw_days.iloc[0]),
                                  days_detrended=int(d3[d3.year == y].mhw_days.iloc[0]),
                                  thr_shift_alt_minus_wmo=float((t2 - thr).mean())))
    events = pd.concat(ev_rows, ignore_index=True)
    days = pd.concat(day_rows, ignore_index=True)
    sens = pd.DataFrame(sens_rows)
    events.to_csv(out("mhw_events"), index=False, float_format="%.3f")
    days.to_csv(out("mhw_days_by_year"), index=False, float_format="%.3f")
    sens.to_csv(out("mhw_baseline_sensitivity"), index=False, float_format="%.3f")

    # ---- τάση ημερών MHW/έτος (Theil–Sen + Kendall· count δεδομένα, όχι OLS)
    trows = []
    for scope, sub in [("cell", days)]:
        for cid, g in sub[sub.complete_year & sub.year.between(FULL0, FULL1)].groupby("cell_id"):
            g = g.sort_values("year")
            y, v = g.year.to_numpy(float), g.mhw_days.to_numpy(float)
            sd = sens[(sens.cell_id == cid) & sens.complete_year & sens.year.between(FULL0, FULL1)].sort_values("year")
            trows.append(dict(cell=named_id.get(cid, ""), cell_id=cid, n_years=len(y),
                              mean_days=float(v.mean()), **trend_theilsen(y, v),
                              **{f"detr_{k}": val for k, val in
                                 trend_theilsen(sd.year.to_numpy(float), sd.days_detrended.to_numpy(float)).items()}))
    trend_days = pd.DataFrame(trows)
    trend_days.to_csv(out("mhw_days_trend"), index=False, float_format="%.4f")

    # ---- χαρακτηριστικά γεγονότων ανά ~δεκαετία (διάρκεια, ένταση, κατηγορία)
    PERIODS = [(1987, 1996), (1997, 2006), (2007, 2016), (2017, 2025)]
    srows = []
    for cid, g in events.groupby("cell_id"):
        g = g.copy()
        g["syear"] = g.start.map(lambda x: x.year)
        dd = days[(days.cell_id == cid) & days.complete_year]
        for p0, p1 in PERIODS:
            e = g[g.syear.between(p0, p1)]
            d = dd[dd.year.between(p0, p1)]
            ny = len(d)
            srows.append(dict(cell=named_id.get(cid, ""), cell_id=cid, period=f"{p0}-{p1}", n_years=ny,
                              n_events=len(e), events_per_year=len(e) / ny if ny else np.nan,
                              days_per_year=float(d.mhw_days.mean()) if ny else np.nan,
                              mean_duration=float(e.duration_days.mean()) if len(e) else 0.0,
                              max_duration=int(e.duration_days.max()) if len(e) else 0,
                              mean_max_intensity=float(e.max_intensity.mean()) if len(e) else np.nan,
                              max_intensity=float(e.max_intensity.max()) if len(e) else np.nan,
                              cat_I=int((e.category == 1).sum()), cat_II=int((e.category == 2).sum()),
                              cat_III=int((e.category == 3).sum()), cat_IV=int((e.category == 4).sum()),
                              cum_intensity_per_year=float(d.cum_intensity.mean()) if ny else np.nan))
    summary = pd.DataFrame(srows)
    summary.to_csv(out("mhw_summary_by_period"), index=False, float_format="%.3f")

    # ---- ΜΗΧΑΝΙΣΜΟΣ της υποεκτίμησης: πόσο ψηλότερα είναι το κατώφλι/η κλιματολογία όταν η βάση
    # είναι τα ίδια τα 7 θερμά έτη 2019–2025 αντί για τη 30ετία 1991–2020;
    shrows = []
    for n in ["inner_nearest", "buoy_nearest", "outer"]:
        cid = C.CELLS[n]["cell_id"]
        s = cell_series(thetao, "thetao", cid)
        c30, t30, _ = hobday_clim(s, wmo)
        c7, t7, _ = hobday_clim(s, list(range(2019, 2026)))
        idx = pd.date_range("2020-01-01", "2020-12-31", freq="D")
        dd = doy366(idx)
        for m in range(1, 13):
            k = idx.month == m
            shrows.append(dict(cell=n, cell_id=cid, month=m, month_gr=MONTHS_GR[m - 1],
                               clim_1991_2020=float(c30[dd - 1][k].mean()),
                               clim_2019_2025=float(c7[dd - 1][k].mean()),
                               thr_1991_2020=float(t30[dd - 1][k].mean()),
                               thr_2019_2025=float(t7[dd - 1][k].mean()),
                               thr_shift_7yr_minus_30yr=float((t7[dd - 1][k] - t30[dd - 1][k]).mean()),
                               width_1991_2020=float((t30[dd - 1][k] - c30[dd - 1][k]).mean()),
                               width_2019_2025=float((t7[dd - 1][k] - c7[dd - 1][k]).mean())))
    thr_shift = pd.DataFrame(shrows)
    thr_shift.to_csv(out("mhw_threshold_shift"), index=False, float_format="%.3f")

    # ---- άμεση σύγκριση με τα 7ετή in-sample νούμερα του docs/71 §2 (a1_mhw_days_by_year.csv)
    a1p = C.OUT_DIR / "a1_mhw_days_by_year.csv"
    if a1p.exists():
        a1 = pd.read_csv(a1p)
        cmp = (days[days.year.between(2019, 2026)][["cell", "cell_id", "year", "mhw_days", "n_events"]]
               .rename(columns={"mhw_days": "days_30yr_1991_2020", "n_events": "events_30yr"})
               .merge(a1[["cell_id", "year", "mhw_days", "n_events"]]
                      .rename(columns={"mhw_days": "days_7yr_insample", "n_events": "events_7yr"}),
                      on=["cell_id", "year"], how="left"))
        cmp["extra_days"] = cmp.days_30yr_1991_2020 - cmp.days_7yr_insample
        cmp["ratio"] = cmp.days_30yr_1991_2020 / cmp.days_7yr_insample.replace(0, np.nan)
        cmp.to_csv(out("mhw_vs_7yr_baseline"), index=False, float_format="%.3f")
    else:
        cmp = pd.DataFrame()
    return days, sens, trend_days, events, curves, cmp, summary, thr_shift


def fig_mhw_days(days: pd.DataFrame, sens: pd.DataFrame) -> None:
    f, axes = plt.subplots(2, 1, figsize=(12.5, 7), constrained_layout=True, sharex=True)
    grid = days[days.cell.isin(["inner_nearest", "buoy_nearest", "outer"])]
    ax = axes[0]
    piv = grid.pivot_table(index="year", columns="cell", values="mhw_days")
    yrs = piv.index.to_numpy()
    w = 0.27
    for k, n in enumerate(["inner_nearest", "buoy_nearest", "outer"]):
        ax.bar(yrs + (k - 1) * w, piv[n], w, color=COLOR[n], label=label(n), edgecolor="white", linewidth=0.3)
    ax.set_ylabel("ημέρες MHW / έτος")
    ax.legend(ncol=3, fontsize=8, loc="upper left")
    ax.set_title(f"Ημέρες θαλάσσιου καύσωνα ανά έτος — Hobday et al. 2016, βάση {WMO0}–{WMO1} (WMO normal, 30 έτη), "
                 f"p90, παράθυρο 11 ημ., ≥5 ημ.", loc="left", fontsize=9.5)
    ax.axvspan(2018.5, 2026.5, color="#f5c518", alpha=0.10, zorder=0)
    ax.text(2019.0, ax.get_ylim()[1] * 0.94, "περίοδος docs/71 (7ετής in-sample βάση)", fontsize=7.5, color=INK2)
    ax = axes[1]
    m = sens[sens.cell == "inner_nearest"].set_index("year")
    ax.plot(m.index, m.days_wmo, color=COLOR["inner_nearest"], lw=1.4, marker="o", ms=3,
            label=f"βάση {WMO0}–{WMO1} (κύρια)")
    ax.plot(m.index, m.days_alt, color=INK2, lw=1.1, ls="--", marker="s", ms=2.6,
            label=f"βάση {ALT0}–{ALT1} (ευαισθησία)")
    ax.plot(m.index, m.days_detrended, color="#8a4fbd", lw=1.1, ls=":", marker="^", ms=2.6,
            label="σειρά ΧΩΡΙΣ γραμμική τάση (έλεγχος κυκλικότητας)")
    ax.set_ylabel("ημέρες MHW / έτος")
    ax.set_xlabel("έτος (το 2026 φτάνει ως 31/7 — μερικό)")
    ax.legend(ncol=3, fontsize=8, loc="upper left")
    ax.set_title(f"inner_nearest {C.CELLS['inner_nearest']['cell_id']} — ευαισθησία στη βάση και στην τάση",
                 loc="left", fontsize=9.5)
    f.suptitle("Copernicus MEDSEA reanalysis = ΜΟΝΤΕΛΟ 4,2 km στο 1,018 m, ΟΧΙ μέτρηση του Θερμαϊκού.",
               fontsize=9, color=INK2, y=1.03, x=0.01, ha="left")
    f.savefig(fig("mhw_days_by_year"), bbox_inches="tight")
    plt.close(f)


# ============================================================================ Q3 δική μας κλιματολογία 1991–2020
def q3_climatology(long: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Κλιματολογία WMO 1991–2020 ανά κελί × ημέρα-έτους (mean, sd, p10, p90 με παράθυρο 11 ημ.),
    και αποσύνθεση του +0,88 °C του docs/71 §1.3."""
    rows = []
    for var, df in long.items():
        for cid in list(C.cells().cell_id):
            s = cell_series(df, var, cid)
            clim, thr, npd = hobday_clim(s, list(range(WMO0, WMO1 + 1)))
            _, p10, _ = hobday_clim(s, list(range(WMO0, WMO1 + 1)), pctile=10)
            base = s[s.index.year.isin(range(WMO0, WMO1 + 1))]
            d = doy366(base.index)
            sd = np.array([base.to_numpy()[d == k].std(ddof=1) for k in range(1, 367)])
            # ΠΡΟΣΟΧΗ: clim_mean/p90/p10 έχουν παράθυρο 11 ημ. + smoothing 31 ημ.· το sd_interannual
            # είναι std των 30 τιμών ΤΗΣ ΑΚΡΙΒΟΥΣ doy, χωρίς παράθυρο και χωρίς smoothing — πιο θορυβώδες.
            rows.append(pd.DataFrame(dict(var=var, cell_id=cid, doy=np.arange(1, 367),
                                          clim_mean=clim, p90=thr, p10=p10, sd_interannual=sd, n_pool=npd)))
    clim_df = pd.concat(rows, ignore_index=True)
    named_id = {C.CELLS[n]["cell_id"]: n for n in NAMED if n != "clim_cell"}
    clim_df["cell"] = clim_df.cell_id.map(named_id).fillna("")
    clim_df.to_csv(out("climatology_1991_2020"), index=False, float_format="%.4f")

    # ---- αποσύνθεση: προϊόν(1993–2020) vs δική μας(1993–2020) vs δική μας(2019–2025)
    dec = []
    for var, pvar in [("thetao", "thetao_avg"), ("so", "so_avg")]:
        df = long[var]
        prod = C.load(pvar)
        ids = C.CELLS["clim_cell"]["cell_ids"]
        pm = (prod[prod.cell_id.isin(ids)].assign(month=lambda x: x.time.dt.month)
              .groupby("month")[pvar].mean())
        sub = df[df.cell_id.isin(ids)].copy()
        sub["month"] = sub.time.dt.month
        mine_prod = sub[sub.time.dt.year.between(PROD0, PROD1)].groupby("month")[var].mean()
        mine_wmo = sub[sub.time.dt.year.between(WMO0, WMO1)].groupby("month")[var].mean()
        mine_now = sub[sub.time.dt.year.between(2019, 2025)].groupby("month")[var].mean()
        cj = C.climatology_json()["vars"][var]["avg"]
        for m in range(1, 13):
            dec.append(dict(var=var, month=m, month_gr=MONTHS_GR[m - 1],
                            product_1993_2020=float(pm[m]), climatology_json=float(cj[m - 1]),
                            ours_1993_2020=float(mine_prod[m]), ours_1991_2020=float(mine_wmo[m]),
                            ours_2019_2025=float(mine_now[m]),
                            total_now_minus_product=float(mine_now[m] - pm[m]),
                            # Προσοχή στον προσανατολισμό: το σύνολο είναι ΑΘΡΟΙΣΜΑ αυτών των δύο.
                            # product_offset = δική μας(ίδια περίοδος) − προϊόν  (θετικό = το προϊόν ψυχρότερο)
                            product_offset_ours_minus_product=float(mine_prod[m] - pm[m]),
                            warming_1993_2020_to_2019_2025=float(mine_now[m] - mine_prod[m]),
                            json_minus_ours_1991_2020=float(cj[m - 1] - mine_wmo[m]),
                            # B4 — ΤΑΥΤΟΠΟΙΗΣΗ: το climatology.json ΕΙΝΑΙ η κλιματολογία
                            # 1993–2020 του ΠΡΟΪΟΝΤΟΣ (*_avg), όχι WMO normal 1991–2020.
                            # Η εγγύτητά του στο δικό μας 1991–2020 είναι σύμπτωση.
                            json_minus_product_1993_2020=float(cj[m - 1] - pm[m])))
    decomp = pd.DataFrame(dec)
    decomp.to_csv(out("clim_decomposition"), index=False, float_format="%.4f")
    return clim_df, decomp


def fig_climatology(clim_df: pd.DataFrame, decomp: pd.DataFrame, long: dict[str, pd.DataFrame]) -> None:
    f, axes = plt.subplots(1, 2, figsize=(12.5, 4.4), constrained_layout=True)
    ax = axes[0]
    ids = C.CELLS["clim_cell"]["cell_ids"]
    c = clim_df[(clim_df["var"] == "thetao") & clim_df.cell_id.isin(ids)].groupby("doy").mean(numeric_only=True)
    ax.fill_between(c.index, c.p10, c.p90, color="#2a78d6", alpha=0.16,
                    label=f"p10–p90 ημερήσιο, {WMO0}–{WMO1}")
    ax.plot(c.index, c.clim_mean, color="#2a78d6", lw=1.8, label=f"δική μας κλιματολογία {WMO0}–{WMO1} (WMO normal)")
    df = long["thetao"]
    sub = df[df.cell_id.isin(ids) & df.time.dt.year.between(2019, 2025)]
    s = sub.groupby("time")["thetao"].mean()
    s.index = pd.DatetimeIndex(s.index)
    cn, _, _ = hobday_clim(s, list(range(2019, 2026)))
    ax.plot(np.arange(1, 367), cn, color="#e34948", lw=1.5, ls="--", label="2019–2025 (η περίοδος του docs/71)")
    mid = np.array([16, 46, 75, 106, 136, 167, 197, 228, 259, 289, 320, 350])
    ax.plot(mid, decomp[decomp["var"] == "thetao"].climatology_json, color=INK2, lw=0, marker="D", ms=5,
            label="climatology.json (προϊόν 1993–2020, το baseline του app)")
    ax.set_xticks(mid)
    ax.set_xticklabels(MONTHS_GR, fontsize=8)
    ax.set_ylabel("θερμοκρασία (°C)")
    ax.set_title("Κλιματολογία γραμμής 40,479 N (4 κελιά) — τι είναι «κανονικό»", loc="left", fontsize=9.5)
    ax.legend(fontsize=7.5, loc="upper left")
    ax = axes[1]
    d = decomp[decomp["var"] == "thetao"]
    x = np.arange(12)
    ax.bar(x - 0.2, d.product_offset_ours_minus_product, 0.4, color="#8a4fbd",
           label="offset προϊόντος: δική μας − προϊόν (ίδια περίοδος 1993–2020)")
    ax.bar(x + 0.2, d.warming_1993_2020_to_2019_2025, 0.4, color="#e34948",
           label="θέρμανση 1993–2020 → 2019–2025")
    ax.plot(x, d.total_now_minus_product, color=INK, lw=1.4, marker="o", ms=3.5,
            label="σύνολο = άθροισμα των δύο = το «+0,88 °C» του docs/71 §1.3")
    ax.axhline(0, color=INK2, lw=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels(MONTHS_GR, fontsize=8)
    ax.set_ylabel("°C")
    ax.set_title("Αποσύνθεση του +0,88 °C (οι δύο μπάρες αθροίζουν στη γραμμή)", loc="left", fontsize=9.5)
    ax.legend(fontsize=7.5, loc="upper left")
    f.suptitle("Copernicus MEDSEA reanalysis = ΜΟΝΤΕΛΟ, όχι μέτρηση. Ο μυχός (40,616 N) είναι mask στεριάς — "
               "αυτή είναι κλιματολογία 19,5 km ΝΔ.", fontsize=8.5, color=INK2, y=1.06, x=0.01, ha="left")
    f.savefig(fig("climatology_1991_2020"), bbox_inches="tight")
    plt.close(f)


# ============================================================================ Q4 κατάταξη ετών
def q4_ranks(ann: pd.DataFrame, days: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for n in NAMED:
        ids = C.CELLS[n].get("cell_ids", [C.CELLS[n]["cell_id"]])
        for var in ["thetao", "so"]:
            for season in ["ANN", "JJA"]:
                a = ann[(ann["var"] == var) & (ann.season == season) & ann.complete
                        & ann.period_year.between(FULL0, FULL1) & ann.cell_id.isin(ids)]
                g = a.groupby("period_year")["mean"].mean().sort_index()
                r = g.rank(ascending=False, method="min")
                for y in g.index:
                    rows.append(dict(cell=n, metric=f"{var}_{season}", year=int(y), value=float(g[y]),
                                     rank_desc=int(r[y]), n_years=len(g),
                                     anom_vs_period=float(g[y] - g.mean())))
        if n != "clim_cell":
            dd = days[(days.cell == n) & days.complete_year & days.year.between(FULL0, FULL1)]
            g = dd.set_index("year").mhw_days.sort_index()
            r = g.rank(ascending=False, method="min")
            for y in g.index:
                rows.append(dict(cell=n, metric="mhw_days", year=int(y), value=float(g[y]),
                                 rank_desc=int(r[y]), n_years=len(g),
                                 anom_vs_period=float(g[y] - g.mean())))
    t = pd.DataFrame(rows)
    # M8 — τα datasets *_my_* επεκτείνονται μηνιαία σε interim mode και το όριο του
    # consolidated τμήματος ΔΕΝ εκτίθεται στον κατάλογο (FINDINGS_a2, a4 §product_boundary).
    # Ο κύκλος 2025-08 → 2026-07 είναι ο ύποπτος· άρα το 2025 δεν είναι ομοιογενές με τα
    # υπόλοιπα 38 έτη και δεν μπαίνει σε κατάταξη χωρίς σήμανση.
    t["possible_interim"] = t.year >= INTERIM_SUSPECT_FROM
    t.to_csv(out("year_ranks"), index=False, float_format="%.4f")
    return t


def fig_year_ranks(ranks: pd.DataFrame) -> None:
    f, axes = plt.subplots(1, 3, figsize=(12.8, 4.2), constrained_layout=True)
    specs = [("thetao_ANN", "Ετήσιος μέσος (°C)"), ("thetao_JJA", "Καλοκαίρι JJA (°C)"),
             ("mhw_days", "Ημέρες MHW / έτος")]
    for ax, (metric, title) in zip(axes, specs):
        d = ranks[(ranks.cell == "inner_nearest") & (ranks.metric == metric)].sort_values("value", ascending=False)
        cols = ["#e34948" if y == 2024 else ("#eb6834" if y >= 2019 else "#9aa3ad") for y in d.year]
        ax.bar(np.arange(len(d)), d.value, color=cols, edgecolor="white", linewidth=0.3)
        ax.set_xticks(np.arange(len(d)))
        ax.set_xticklabels(d.year.astype(str), rotation=90, fontsize=6)
        ax.set_ylabel(title)
        top = d.iloc[0]
        r24 = d[d.year == 2024]
        sub = f" · 2024: #{int(r24.rank_desc.iloc[0])}/{int(r24.n_years.iloc[0])}" if len(r24) else ""
        ax.set_title(f"{title} — #1 {int(top.year)} ({top.value:.2f}){sub}", loc="left", fontsize=9)
        if metric != "mhw_days":
            ax.set_ylim(d.value.min() - 0.3, d.value.max() + 0.2)
    axes[0].legend(handles=[Patch(color="#e34948", label="2024"), Patch(color="#eb6834", label="2019–2025"),
                            Patch(color="#9aa3ad", label="1987–2018")], fontsize=7.5, loc="upper right")
    f.suptitle(f"inner_nearest {C.CELLS['inner_nearest']['cell_id']} (40,479 N 22,792 E) — κατάταξη {FULL0}–{FULL1} "
               f"(39 έτη). MHW: βάση {WMO0}–{WMO1}. Copernicus MEDSEA reanalysis = ΜΟΝΤΕΛΟ, όχι μέτρηση.",
               fontsize=8.5, color=INK2, y=1.05, x=0.01, ha="left")
    f.savefig(fig("year_ranks"), bbox_inches="tight")
    plt.close(f)


# ============================================================================ Q5 έλεγχοι του verifier
PLACEBO_SEAMS = [1993, 1997, 2001, 2005, 2009, 2013, SEAM_YEAR]


def _step_dummy(y: np.ndarray, v: np.ndarray, seam: int) -> tuple[float, float, float]:
    """mean ~ a + b·year + c·1[year≥seam]. Επιστρέφει (c, se_c, t_c)."""
    X = np.column_stack([np.ones_like(y), y - y.mean(), (y >= seam).astype(float)])
    beta, *_ = np.linalg.lstsq(X, v, rcond=None)
    resid = v - X @ beta
    dof = len(y) - X.shape[1]
    s2 = resid @ resid / dof
    se = float(np.sqrt(s2 * np.linalg.inv(X.T @ X)[2, 2]))
    return float(beta[2]), se, float(beta[2] / se) if se > 0 else np.nan


def q5_placebo_seams(long: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """M2/m2 — Το «0/37 κελιά με |t|>2 στο 2019» ΔΕΝ είναι τεκμήριο αν το τεστ δεν απορρίπτει
    ποτέ. Ίδιο step dummy σε 6 ΨΕΥΤΙΚΑ seams (χρονιές χωρίς καμία ένωση) + το πραγματικό.
    Αν τα ψεύτικα δίνουν την ίδια εικόνα, το τεστ δεν έχει ισχύ και το GATE πρέπει να
    στηριχθεί αλλού (τάση 1987–2018 μόνη vs πλήρης)."""
    rows = []
    for var, df in long.items():
        ann = annual_table(df, var)
        ann = ann[(ann.season == "ANN") & ann.complete & ann.period_year.between(FULL0, FULL1)]
        for seam in PLACEBO_SEAMS:
            steps, ts, ses = [], [], []
            for cid, a in ann.groupby("cell_id"):
                a = a.sort_values("period_year")
                c, se, t = _step_dummy(a.period_year.to_numpy(float), a["mean"].to_numpy(), seam)
                steps.append(c); ses.append(se); ts.append(t)
            steps, ts, ses = np.array(steps), np.array(ts), np.array(ses)
            rows.append(dict(var=var, seam_year=seam, is_real_seam=bool(seam == SEAM_YEAR),
                             n_cells=len(steps), step_median=float(np.median(steps)),
                             step_min=float(steps.min()), step_max=float(steps.max()),
                             se_median=float(np.median(ses)),
                             abs_t_median=float(np.median(np.abs(ts))),
                             n_cells_abs_t_gt2=int((np.abs(ts) > 2).sum()),
                             detection_floor_2se=float(2 * np.median(ses))))
    t = pd.DataFrame(rows)
    t.to_csv(out("placebo_seams"), index=False, float_format="%.4f")
    return t


def _detrend_cells(mat: pd.DataFrame) -> pd.DataFrame:
    """Αφαιρεί από ΚΑΘΕ στήλη (κελί) τη δική της γραμμική τάση: OLS στο έτος του index, και
    επιστρέφει τα residuals. Χωρίς αυτό, η κοινή τάση όλων των κελιών μπαίνει μέσα στο r."""
    x = mat.index.to_numpy(float)
    xc = x - x.mean()
    denom = float((xc ** 2).sum())
    y = mat.to_numpy(float)
    b = (xc[:, None] * (y - y.mean(axis=0))).sum(axis=0) / denom
    return pd.DataFrame(y - y.mean(axis=0) - xc[:, None] * b, index=mat.index, columns=mat.columns)


def q5_field_dependence(ann: pd.DataFrame, days: pd.DataFrame) -> pd.DataFrame:
    """M1 — «37/37 κελιά» δεν είναι 37 ανεξάρτητες επιβεβαιώσεις. Μετράει πόσο συσχετισμένα
    είναι τα 37 κελιά: mean/min pairwise r των ετήσιων μέσων και των ετήσιων ημερών MHW, και
    ένα ενεργό πλήθος ανεξάρτητων σημείων N_eff = (Σλ)²/Σλ² (Bretherton et al. 1999).

    ΔΥΟ ΕΚΔΟΧΕΣ, και οι δύο στο CSV (SCI-09, audit «scientist» 2026-09-07). Στις ωμές ετήσιες
    σειρές το r περιέχει και την κοινή τάση: κάθε δύο κελιά ανεβαίνουν μαζί επειδή ανεβαίνει
    η θάλασσα, όχι μόνο επειδή είναι το ίδιο πεδίο. Οι στήλες `*_detrended` επαναλαμβάνουν τον
    ίδιο υπολογισμό στα residuals μετά από αφαίρεση της τάσης ΚΑΘΕ κελιού χωριστά — ο αυστηρός
    έλεγχος του «ένα πεδίο, όχι 37 δείγματα». Το συμπέρασμα δεν αλλάζει: N_eff μένει ≈ 1."""
    rows = []

    def _stats(mat: pd.DataFrame, what: str, var: str) -> dict:
        def _core(m: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
            cm = m.corr()
            iu = np.triu_indices_from(cm.to_numpy(), k=1)
            lam = np.linalg.eigvalsh(np.corrcoef(m.to_numpy().T))
            return cm.to_numpy()[iu], lam[lam > 0]

        r, lam = _core(mat)
        rd, lamd = _core(_detrend_cells(mat))
        return dict(var=var, quantity=what, n_cells=mat.shape[1], n_years=mat.shape[0],
                    r_mean=float(r.mean()), r_median=float(np.median(r)), r_min=float(r.min()),
                    r_max=float(r.max()), n_eff_bretherton=float(lam.sum() ** 2 / (lam ** 2).sum()),
                    var_explained_pc1=float(lam.max() / lam.sum()),
                    r_mean_detrended=float(rd.mean()), r_min_detrended=float(rd.min()),
                    n_eff_bretherton_detrended=float(lamd.sum() ** 2 / (lamd ** 2).sum()),
                    var_explained_pc1_detrended=float(lamd.max() / lamd.sum()))

    for var in ["thetao", "so"]:
        a = ann[(ann["var"] == var) & (ann.season == "ANN") & ann.complete
                & ann.period_year.between(FULL0, FULL1) & (ann.cell_id.str.len() == 6)]
        rows.append(_stats(a.pivot(index="period_year", columns="cell_id", values="mean"),
                           "ετήσιος μέσος", var))
    d = days[days.complete_year & days.year.between(FULL0, FULL1)]
    rows.append(_stats(d.pivot(index="year", columns="cell_id", values="mhw_days"),
                       "ημέρες MHW/έτος", "thetao"))
    t = pd.DataFrame(rows)
    t.to_csv(out("field_dependence"), index=False, float_format="%.4f")
    return t


def q5_trend_split(ann: pd.DataFrame) -> pd.DataFrame:
    """m4/M4 — «η τάση σας είναι θάλασσα ή είναι το δίκτυο παρατήρησης που πύκνωσε;»
    Το observing system που αφομοιώνει το reanalysis αλλάζει δραματικά γύρω στο 2000–2005
    (Argo, πυκνότητα δορυφορικού SST). Αν η τάση είναι artefact πύκνωσης, τα δύο μισά της
    περιόδου θα διαφέρουν. Δύο τομές, γιατί η θέση της τομής είναι επιλογή."""
    rows = []
    for var in ["thetao", "so"]:
        a = ann[(ann["var"] == var) & (ann.season == "ANN") & ann.complete
                & ann.period_year.between(FULL0, FULL1) & (ann.cell_id.str.len() == 6)]
        for cut in (2005, 2002):
            for cid, g in a.groupby("cell_id"):
                g = g.sort_values("period_year")
                for half, sub in [("early", g[g.period_year < cut]), ("late", g[g.period_year >= cut])]:
                    y, v = sub.period_year.to_numpy(float), sub["mean"].to_numpy()
                    rows.append(dict(var=var, cut_year=cut, half=half, cell_id=cid,
                                     year_first=int(y[0]), year_last=int(y[-1]),
                                     **trend_ols_ar1(y, v)))
    t = pd.DataFrame(rows)
    t.to_csv(out("trend_split"), index=False, float_format="%.4f")
    return t


def q5_mhw_presentation(events: pd.DataFrame, days: pd.DataFrame,
                        thetao: pd.DataFrame, sens: pd.DataFrame,
                        join: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """B3 + M3 — τρία πράγματα που ο μετρητής MHW χρειάζεται πριν βγει σε κοινό:

    (α) `mhw_cold_season`: πόσα «κύματα καύσωνα» ξεκινούν Νοε–Μάρ και σε τι νερό κορυφώνονται.
        Ο ορισμός Hobday είναι σχετικός — τα μετράει σωστά, αλλά η λέξη «καύσωνας» για νερό
        14 °C είναι παραπλανητική στα ελληνικά.
    (β) `mhw_distinct_episodes`: πόσα ΔΙΑΚΡΙΤΑ (start,end) ζεύγη υπάρχουν πίσω από το πλήθος
        «γεγονότων» — 37 γειτονικά κελιά ενός πεδίου 40×30 km βλέπουν το ίδιο επεισόδιο.
    (γ) `mhw_step_attribution`: το βήμα προϊόντος +0,07 °C (Q0) κάθεται ΜΕΣΑ στη βάση
        1991–2020 (28/30 έτη ιστορικό προϊόν) ενώ το 2024 αξιολογείται εξ ολοκλήρου στο
        pilot. Πόσες από τις ημέρες του 2024 είναι το βήμα και όχι η θάλασσα;"""
    ev = events.copy()
    ev["start_month"] = pd.to_datetime(ev.start).dt.month
    ev["start_year"] = pd.to_datetime(ev.start).dt.year
    ev["cold_start"] = ev.start_month.isin([11, 12, 1, 2, 3])

    crows = []
    for scope, sub in [("όλα τα κελιά, 1987–2025", ev[ev.start_year.between(FULL0, FULL1)]),
                       ("cat III/IV", ev[ev.start_year.between(FULL0, FULL1) & (ev.category >= 3)]),
                       ("cat III/IV 2024", ev[(ev.start_year == 2024) & (ev.category >= 3)]),
                       ("inner_nearest", ev[(ev.cell == "inner_nearest") & ev.start_year.between(FULL0, FULL1)])]:
        cold = sub[sub.cold_start]
        crows.append(dict(scope=scope, n_events=len(sub), n_cold_start=len(cold),
                          pct_cold_start=100 * len(cold) / len(sub) if len(sub) else np.nan,
                          median_peak_thetao_cold=float(cold.peak_thetao.median()) if len(cold) else np.nan,
                          median_peak_thetao_warm=float(sub[~sub.cold_start].peak_thetao.median()) if len(sub[~sub.cold_start]) else np.nan,
                          n_peak_below_20C=int((sub.peak_thetao < 20).sum()),
                          n_peak_below_26C=int((sub.peak_thetao < 26).sum())))
    cold_df = pd.DataFrame(crows)
    cold_df.to_csv(out("mhw_cold_season"), index=False, float_format="%.3f")

    # (β) διακριτά επεισόδια: ίδιο (start,end) ζεύγος σε πολλά κελιά = ένα φυσικό επεισόδιο
    drows = []
    for (yr, cat_grp), g in [((y, "cat III/IV"), ev[(ev.start_year == y) & (ev.category >= 3)])
                             for y in sorted(ev.start_year.unique())] + \
                            [((y, "όλες οι κατηγορίες"), ev[ev.start_year == y])
                             for y in sorted(ev.start_year.unique())]:
        if not len(g):
            continue
        drows.append(dict(year=int(yr), category_group=cat_grp, n_event_rows=len(g),
                          n_cells=int(g.cell_id.nunique()),
                          n_distinct_start_end=int(g.groupby(["start", "end"]).ngroups),
                          n_distinct_start=int(g.start.nunique()),
                          rows_per_distinct=len(g) / g.groupby(["start", "end"]).ngroups))
    dist_df = pd.DataFrame(drows).sort_values(["category_group", "year"])
    dist_df.to_csv(out("mhw_distinct_episodes"), index=False, float_format="%.2f")

    # (γ) απόδοση στο βήμα προϊόντος
    wmo = list(range(WMO0, WMO1 + 1))
    hist_share = sum(1 for y in wmo if y < SEAM_YEAR) / len(wmo)
    arows = []
    for n in ["inner_nearest", "buoy_nearest", "outer"]:
        cid = C.CELLS[n]["cell_id"]
        step = float(join[(join["var"] == "thetao") & (join.cell_id == cid)].step_2019.iloc[0])
        s = cell_series(thetao, "thetao", cid)
        clim, thr, _ = hobday_clim(s, wmo)
        base = _days_by_year(s, mhw_events(s, clim, thr), clim)
        # η βάση είναι κατά hist_share χτισμένη στο ψυχρότερο προϊόν → ανέβασέ την
        corr = step * hist_share
        base2 = _days_by_year(s, mhw_events(s, clim + corr, thr + corr), clim + corr)
        # ευαισθησία ημερών ανά 0,1 °C από τη 2η 30ετία (ALT)
        sc = sens[(sens.cell == n) & (sens.year == 2024)].iloc[0]
        d_per_01 = abs(sc.days_alt - sc.days_wmo) / abs(sc.thr_shift_alt_minus_wmo / 0.1) \
            if sc.thr_shift_alt_minus_wmo else np.nan
        for y in (2024, 2025):
            b1 = int(base[base.year == y].mhw_days.iloc[0])
            b2 = int(base2[base2.year == y].mhw_days.iloc[0])
            arows.append(dict(cell=n, cell_id=cid, year=y, step_2019_C=step,
                              baseline_hist_fraction=hist_share, threshold_correction_C=corr,
                              days_raw=b1, days_step_corrected=b2, days_attributable_to_step=b1 - b2,
                              days_per_0p1C_from_alt_baseline=float(d_per_01)))
    attr = pd.DataFrame(arows)
    attr.to_csv(out("mhw_step_attribution"), index=False, float_format="%.3f")

    # (δ) B3(3) — ο ΔΗΜΟΣΙΑ ΥΠΕΡΑΣΠΙΣΙΜΟΣ μετρητής: περιορισμός στη θερμή περίοδο ή απόλυτο
    # κατώφλι. Το «226 ημέρες καύσωνα» περιλαμβάνει νερό 14 °C· το «ημέρες πάνω από 26 °C»
    # δεν χρειάζεται καμία εξήγηση περί βάσης αναφοράς και δεν λέει «καύσωνα» για τον χειμώνα.
    ABS_C = 26.0
    wrows = []
    for n in ["inner_nearest", "buoy_nearest", "outer"]:
        cid = C.CELLS[n]["cell_id"]
        s = cell_series(thetao, "thetao", cid)
        clim, thr, _ = hobday_clim(s, wmo)
        e = mhw_events(s, clim, thr)
        dall = _days_by_year(s, e, clim)
        ewarm = e[pd.to_datetime(e.peak_date).dt.month.isin([6, 7, 8, 9, 10])]
        dwarm = _days_by_year(s, ewarm, clim) if len(ewarm) else dall.assign(mhw_days=0)
        d = doy366(s.index)
        for y in range(FULL0, FULL1 + 1):
            m = np.asarray(s.index.year == y)
            wrows.append(dict(cell=n, cell_id=cid, year=y,
                              mhw_days_all=int(dall[dall.year == y].mhw_days.iloc[0]),
                              mhw_days_warm_peak=int(dwarm[dwarm.year == y].mhw_days.iloc[0]),
                              days_above_26C=int((s.to_numpy()[m] >= ABS_C).sum()),
                              days_above_26C_and_mhw=int(((s.to_numpy()[m] >= ABS_C)
                                                          & (s.to_numpy()[m] > thr[d[m] - 1])).sum()),
                              max_thetao=float(s.to_numpy()[m].max())))
    warm = pd.DataFrame(wrows)
    warm.to_csv(out("mhw_warm_season"), index=False, float_format="%.3f")
    return cold_df, dist_df, attr, warm


# ============================================================================ main
def main() -> None:
    print(C.CAVEAT, "\n")
    long = {v: load_long(v) for v in ("thetao", "so")}
    for v, d in long.items():
        print(f"{v}: {len(d):,} γραμμές, {d.cell_id.nunique()} κελιά, "
              f"{d.time.min().date()} → {d.time.max().date()}")

    print("\n== Q0 έλεγχος ένωσης 1987–2018 (history) + 2019–2026 (pilot) ==")
    j = q0_join(long)
    for v, g in j.groupby("var"):
        u = "°C" if v == "thetao" else "PSU"
        print(f"{v}: υγρά κελιά ιστορικό={g.n_wet_hist.iloc[0]} pilot={g.n_wet_pilot.iloc[0]} "
              f"ίδιο σύνολο={g.wet_sets_equal.iloc[0]} κενά={g.time_gaps.iloc[0]} διπλά={g.time_dups.iloc[0]}")
        print(f"   step dummy 2019: median {g.step_2019.median():+.3f} {u}  εύρος [{g.step_2019.min():+.3f}, "
              f"{g.step_2019.max():+.3f}]  |t| median {g.step_t.abs().median():.2f}  "
              f"κελιά με |t|>2: {(g.step_t.abs() > 2).sum()}/{len(g)}")
        print(f"   τάση/δεκ. 1987–2018 μόνο: median {g.trend_dec_1987_2018.median():+.3f} vs "
              f"πλήρης 1987–2025 {g.trend_dec_1987_2025.median():+.3f} (διαφορά {g.trend_diff.median():+.3f})")
    for n in NAMED:
        cid = C.CELLS[n]["cell_id"]
        r = j[(j["var"] == "thetao") & (j.cell_id == cid)]
        if len(r):
            r = r.iloc[0]
            print(f"   thetao {n:14s} {cid}: step {r.step_2019:+.3f} ± {r.step_se:.3f} °C (t={r.step_t:+.2f})")

    print("\n-- ΙΣΧΥΣ ΤΟΥ ΤΕΣΤ: το ίδιο step dummy σε 6 ΨΕΥΤΙΚΑ seams (χρονιές χωρίς ένωση) --")
    pl = q5_placebo_seams(long)
    for var, g in pl.groupby("var"):
        u = "°C" if var == "thetao" else "PSU"
        print(f"   {var} ({u}): " + " · ".join(
            f"{'**' if r.is_real_seam else ''}{int(r.seam_year)}: {r.step_median:+.3f} "
            f"(|t| med {r.abs_t_median:.2f}, |t|>2: {int(r.n_cells_abs_t_gt2)}/{int(r.n_cells)})"
            for _, r in g.iterrows()))
        print(f"      detection floor (2×se median): ±{g.detection_floor_2se.median():.3f} {u} "
              f"— το τεστ ΔΕΝ μπορεί να δει βήμα μικρότερο από αυτό")

    print("\n== Q1 τάσεις 1987–2025 (39 πλήρη έτη), OLS σε ετήσιους μέσους + AR(1) CI ==")
    ann, tr, se = q1_trends(long)
    for v in ["thetao", "so"]:
        u = "°C" if v == "thetao" else "PSU"
        print(f"-- {v} ({u}/δεκαετία) --")
        for n in NAMED:
            r = tr[(tr["var"] == v) & (tr.cell == n)]
            if len(r):
                r = r.iloc[0]
                print(f"   {n:14s} {r.cell_id:9s} OLS {r.slope_dec:+.3f} ± {r.ci_hi_dec - r.slope_dec:.3f} "
                      f"(95% CI {r.ci_lo_dec:+.3f}…{r.ci_hi_dec:+.3f}, r1={r.r1_resid:+.2f}, n_eff={r.n_eff:.1f}, "
                      f"p={r.p_ar1:.1e})  ·  Theil–Sen {r.ts_slope_dec:+.3f} "
                      f"[{r.ts_ci_lo_dec:+.3f}…{r.ts_ci_hi_dec:+.3f}] τ={r.kendall_tau:+.2f} p={r.kendall_p:.1e}")
        g = tr[(tr["var"] == v) & (tr.cell_id.str.len() == 6)]
        print(f"   37 κελιά: median {g.slope_dec.median():+.3f}, εύρος [{g.slope_dec.min():+.3f}, "
              f"{g.slope_dec.max():+.3f}], κελιά με CI που ΔΕΝ περιέχει το 0: "
              f"{int(((g.ci_lo_dec > 0) | (g.ci_hi_dec < 0)).sum())}/{len(g)}")
        print("   ανά εποχή (inner_nearest):",
              " · ".join(f"{s} {se[(se['var'] == v) & (se.cell == 'inner_nearest') & (se.season == s)].slope_dec.iloc[0]:+.3f}"
                         for s in SEASONS))
        print("   ανά εποχή (37 κελιά, median):",
              " · ".join(f"{s} {se[(se['var'] == v) & (se.season == s) & (se.cell_id.str.len() == 6)].slope_dec.median():+.3f}"
                         for s in SEASONS))
    print("\n-- ΤΑΣΗ ΣΤΑ ΔΥΟ ΜΙΣΑ: είναι θάλασσα ή πύκνωση του observing system; --")
    sp = q5_trend_split(ann)
    for var in ["thetao", "so"]:
        u = "°C" if var == "thetao" else "PSU"
        for cut in (2005, 2002):
            g = sp[(sp["var"] == var) & (sp.cut_year == cut)]
            e = g[g.half == "early"]; l = g[g.half == "late"]
            ce = e[e.cell_id == C.CELLS["inner_nearest"]["cell_id"]].iloc[0]
            cl = l[l.cell_id == C.CELLS["inner_nearest"]["cell_id"]].iloc[0]
            print(f"   {var} τομή {cut}: inner_nearest {int(ce.year_first)}–{int(ce.year_last)} "
                  f"{ce.slope_dec:+.3f} ± {ce.se_dec:.3f} (p={ce.p_ar1:.4f}) vs "
                  f"{int(cl.year_first)}–{int(cl.year_last)} {cl.slope_dec:+.3f} ± {cl.se_dec:.3f} "
                  f"(p={cl.p_ar1:.4f}) {u}/δεκ · 37 κελιά median {e.slope_dec.median():+.3f} vs "
                  f"{l.slope_dec.median():+.3f}")

    fig_annual_series(ann, tr)
    fig_trend_by_season(tr, se)
    rv = river_cell_check(long, tr)
    print("   έλεγχος κελιού ποταμού r04c05 (μόνο εκεί friver>0, μόνο 2019–2025 υπάρχει friver):")
    print("   ", rv.iloc[0].to_dict())
    print("   ", rv[rv.check.str.startswith("so_trend")][["check", "slope_dec", "ci_lo_dec", "ci_hi_dec",
                                                          "ts_slope_dec", "kendall_p"]].to_string(index=False))

    print(f"\n== Q2 MHW Hobday 2016, βάση {WMO0}–{WMO1} (WMO normal, 30 έτη) ==")
    days, sens, trend_days, events, curves, cmp, summary, thr_shift = q2_mhw(long["thetao"])
    print(f"γεγονότα σε 37 κελιά: {len(events)}  ·  κατηγορίες: "
          f"{dict(events.category_name.value_counts())}")
    print(f"μέση διάρκεια {events.duration_days.mean():.1f} ημ. (max {events.duration_days.max()}), "
          f"μέγιστη ένταση {events.max_intensity.max():.2f} °C")
    for n in ["inner_nearest", "buoy_nearest", "outer"]:
        e = events[events.cell == n]
        e39 = e[e.start.map(lambda x: x.year).between(FULL0, FULL1)]
        d = days[(days.cell == n) & days.complete_year & days.year.between(FULL0, FULL1)]
        print(f"   {n:14s}: {len(e39)} γεγονότα 1987–2025 ({len(e39) / 39:.2f}/έτος), "
              f"{d.mhw_days.mean():.1f} ημέρες/έτος κατά μέσο όρο, μέση διάρκεια {e39.duration_days.mean():.1f} ημ. "
              f"(max {int(e39.duration_days.max())}), μέγιστη ένταση {e39.max_intensity.max():.2f} °C, "
              f"cat: {dict(e39.category.value_counts().sort_index())}")
    print("\nχαρακτηριστικά ανά περίοδο (inner_nearest· γεγονότα/έτος, ημέρες/έτος, μέση/max διάρκεια, max ένταση, cat):")
    print(summary[summary.cell == "inner_nearest"][["period", "n_years", "events_per_year", "days_per_year",
                                                    "mean_duration", "max_duration", "mean_max_intensity",
                                                    "max_intensity", "cat_I", "cat_II", "cat_III", "cat_IV"]]
          .to_string(index=False))
    print("\nχαρακτηριστικά ανά περίοδο (median 37 κελιών):")
    print(summary.groupby("period")[["events_per_year", "days_per_year", "mean_duration", "max_duration",
                                     "mean_max_intensity", "max_intensity"]].median().round(2).to_string())
    print("\nΜΗΧΑΝΙΣΜΟΣ: πόσο ψηλότερο είναι το κατώφλι p90 με βάση τα ίδια τα 7 θερμά έτη (2019–2025) "
          "αντί για τη 30ετία 1991–2020 (°C, μέσος 12 μηνών):")
    print("   ", " · ".join(f"{n} {thr_shift[thr_shift.cell == n].thr_shift_7yr_minus_30yr.mean():+.2f}"
                            for n in ["inner_nearest", "buoy_nearest", "outer"]))
    print("\nημέρες MHW/έτος, ονομαστικά κελιά (βάση 30 ετών):")
    print(days[days.cell != ""].pivot(index="year", columns="cell", values="mhw_days").to_string())
    print("\nτάση ημερών MHW/έτος (Theil–Sen, ημέρες/δεκαετία, 1987–2025):")
    for n in ["inner_nearest", "buoy_nearest", "outer"]:
        r = trend_days[trend_days.cell == n].iloc[0]
        print(f"   {n:14s} {r.ts_slope_dec:+.2f} [{r.ts_ci_lo_dec:+.2f}…{r.ts_ci_hi_dec:+.2f}] "
              f"τ={r.kendall_tau:+.2f} p={r.kendall_p:.1e}  ·  ΜΕΤΑ από detrend: "
              f"{r.detr_ts_slope_dec:+.2f} [{r.detr_ts_ci_lo_dec:+.2f}…{r.detr_ts_ci_hi_dec:+.2f}] "
              f"τ={r.detr_kendall_tau:+.2f} p={r.detr_kendall_p:.1e}")
    g = trend_days[trend_days.cell_id.str.len() == 6]
    print(f"   37 κελιά: median {g.ts_slope_dec.median():+.2f} ημ./δεκ., "
          f"κελιά με Kendall p<0,05: {int((g.kendall_p < 0.05).sum())}/{len(g)}  ·  "
          f"detrended median {g.detr_ts_slope_dec.median():+.2f}, p<0,05: {int((g.detr_kendall_p < 0.05).sum())}/{len(g)}")
    if len(cmp):
        print("\nσύγκριση με τη 7ετή in-sample βάση του docs/71 §2 (ίδιος αλγόριθμος, άλλη βάση):")
        print(cmp[cmp.cell != ""].pivot_table(index="year", columns="cell",
                                              values=["days_7yr_insample", "days_30yr_1991_2020"]).to_string())
        c24 = cmp[(cmp.year == 2024) & (cmp.cell != "")]
        print("   2024:", " · ".join(f"{r.cell} {int(r.days_7yr_insample)}→{int(r.days_30yr_1991_2020)} "
                                     f"(+{int(r.extra_days)})" for _, r in c24.iterrows()))
        c = cmp[cmp.year.between(2019, 2025)]
        print(f"   2019–2025 σύνολο 37 κελιών: 7ετής βάση {int(c.days_7yr_insample.sum()):,} ημέρες, "
              f"30ετής βάση {int(c.days_30yr_1991_2020.sum()):,} — υποεκτίμηση "
              f"{100 * (1 - c.days_7yr_insample.sum() / c.days_30yr_1991_2020.sum()):.0f} %")
    fig_mhw_days(days, sens)

    print("\n-- ΠΟΣΑ ΑΝΕΞΑΡΤΗΤΑ ΔΕΙΓΜΑΤΑ ΕΙΝΑΙ ΤΑ 37 ΚΕΛΙΑ; (το «37/37» δεν είναι 37 επιβεβαιώσεις) --")
    fd = q5_field_dependence(ann, days)
    for _, r in fd.iterrows():
        print(f"   {r['var']:6s} {r.quantity:16s}: pairwise r mean {r.r_mean:.3f} "
              f"(median {r.r_median:.3f}, min {r.r_min:.3f}) · PC1 εξηγεί "
              f"{100 * r.var_explained_pc1:.1f} % · N_eff (Bretherton) = {r.n_eff_bretherton:.2f} "
              f"από {int(r.n_cells)} κελιά · detrended: r {r.r_mean_detrended:.3f}, "
              f"N_eff {r.n_eff_bretherton_detrended:.2f}")

    print("\n-- ΤΙ ΧΡΕΙΑΖΕΤΑΙ Ο ΜΕΤΡΗΤΗΣ MHW ΠΡΙΝ ΒΓΕΙ ΣΕ ΚΟΙΝΟ --")
    cold_df, dist_df, attr, warm = q5_mhw_presentation(events, days, long["thetao"], sens, j)
    print("   (α) «καύσωνες» που ξεκινούν Νοε–Μάρ:")
    for _, r in cold_df.iterrows():
        print(f"       {r.scope:24s} {int(r.n_cold_start):5d}/{int(r.n_events):<5d} "
              f"({r.pct_cold_start:.0f} %) · median peak thetao ψυχρών {r.median_peak_thetao_cold:.1f} °C · "
              f"γεγονότα με peak < 26 °C: {int(r.n_peak_below_26C)}/{int(r.n_events)}")
    print("   (β) διακριτά φυσικά επεισόδια πίσω από το πλήθος «γεγονότων» (2022–2025, cat III/IV):")
    for _, r in dist_df[(dist_df.category_group == "cat III/IV") & dist_df.year.between(2022, 2025)].iterrows():
        print(f"       {int(r.year)}: {int(r.n_event_rows)} γραμμές γεγονότων σε {int(r.n_cells)} κελιά = "
              f"{int(r.n_distinct_start_end)} διακριτά (start,end) ζεύγη")
    print("   (γ) πόσες ημέρες MHW του 2024/2025 είναι το βήμα προϊόντος +0,07 °C και όχι η θάλασσα:")
    for _, r in attr.iterrows():
        print(f"       {r.cell:14s} {int(r.year)}: {int(r.days_raw)} → {int(r.days_step_corrected)} "
              f"ημέρες αν ανέβει το κατώφλι κατά {r.threshold_correction_C:+.3f} °C "
              f"(= {int(r.days_attributable_to_step)} ημέρες στο βήμα· ευαισθησία "
              f"{r.days_per_0p1C_from_alt_baseline:.1f} ημ. ανά 0,1 °C)")
    print("   (δ) ο δημόσια υπερασπίσιμος μετρητής: θερμή περίοδος ή απόλυτο κατώφλι 26 °C")
    wn = warm[warm.cell == "inner_nearest"]
    for y in (1987, 1994, 2012, 2019, 2023, 2024, 2025):
        r = wn[wn.year == y].iloc[0]
        print(f"       inner_nearest {y}: MHW όλες {int(r.mhw_days_all):3d} ημ. · MHW με κορυφή "
              f"Ιουν–Οκτ {int(r.mhw_days_warm_peak):3d} · ημέρες ≥26 °C {int(r.days_above_26C):3d} "
              f"· ≥26 °C ΚΑΙ πάνω από κατώφλι {int(r.days_above_26C_and_mhw):3d} "
              f"· max {r.max_thetao:.2f} °C")
    e30 = wn[wn.year.between(1987, 2016)].days_above_26C.mean()
    l7 = wn[wn.year.between(2019, 2025)].days_above_26C.mean()
    print(f"       ημέρες ≥26 °C/έτος: 1987–2016 {e30:.1f} → 2019–2025 {l7:.1f} "
          f"(×{l7 / e30:.1f}) — κανένα «κατώφλι βάσης» δεν χρειάζεται εξήγηση εδώ")

    print(f"\n== Q3 δική μας κλιματολογία {WMO0}–{WMO1} και αποσύνθεση του +0,88 °C ==")
    clim_df, decomp = q3_climatology(long)
    for v in ["thetao", "so"]:
        d = decomp[decomp["var"] == v]
        u = "°C" if v == "thetao" else "PSU"
        print(f"-- {v} ({u}), γραμμή 4 κελιών 40,479 N (= το climatology.json) --")
        print(f"   σύνολο 2019–2025 − προϊόν(1993–2020): {d.total_now_minus_product.mean():+.3f} "
              f"(docs/71 §1.3: +0,88 για thetao)")
        print(f"     = offset προϊόντος (δική μας 1993–2020 − προϊόν): "
              f"{d.product_offset_ours_minus_product.mean():+.3f}")
        print(f"     + θέρμανση (δική μας 2019–2025 − δική μας 1993–2020): "
              f"{d.warming_1993_2020_to_2019_2025.mean():+.3f}")
        print(f"     έλεγχος αθροίσματος: "
              f"{d.product_offset_ours_minus_product.mean() + d.warming_1993_2020_to_2019_2025.mean():+.3f}"
              f"  (πρέπει να ισούται με το σύνολο)")
        print(f"   climatology.json − δική μας WMO {WMO0}–{WMO1}: {d.json_minus_ours_1991_2020.mean():+.3f} "
              f"(εύρος {d.json_minus_ours_1991_2020.min():+.3f}…{d.json_minus_ours_1991_2020.max():+.3f})")
        print(f"   ΤΑΥΤΟΠΟΙΗΣΗ climatology.json − προϊόν {PROD0}–{PROD1}: "
              f"{d.json_minus_product_1993_2020.mean():+.4f} (max |διαφορά| "
              f"{d.json_minus_product_1993_2020.abs().max():.4f}) — μηδέν σε κάθε μήνα σημαίνει ότι "
              f"το json ΕΙΝΑΙ η κλιματολογία {PROD0}–{PROD1} του προϊόντος, ΟΧΙ WMO normal")
    print("\nανά μήνα (thetao): μήνας | προϊόν | δική μας 1993–2020 | δική μας 1991–2020 | 2019–2025 | offset | θέρμανση")
    for _, r in decomp[decomp["var"] == "thetao"].iterrows():
        print(f"   {r.month_gr:4s} {r.product_1993_2020:6.2f} {r.ours_1993_2020:6.2f} {r.ours_1991_2020:6.2f} "
              f"{r.ours_2019_2025:6.2f} {r.product_offset_ours_minus_product:+6.2f} "
              f"{r.warming_1993_2020_to_2019_2025:+6.2f}")
    fig_climatology(clim_df, decomp, long)

    print("\n== Q4 πού κατατάσσεται το 2024 στα 39 έτη ==")
    ranks = q4_ranks(ann, days)
    for n in NAMED:
        for metric in ["thetao_ANN", "thetao_JJA", "so_ANN", "mhw_days"]:
            d = ranks[(ranks.cell == n) & (ranks.metric == metric)]
            if not len(d):
                continue
            r24 = d[d.year == 2024]
            top = d.sort_values("rank_desc").head(5)
            if len(r24):
                r24 = r24.iloc[0]
                print(f"   {n:14s} {metric:11s} 2024 = #{r24.rank_desc}/{r24.n_years} "
                      f"({r24.value:.2f}, {r24.anom_vs_period:+.2f} vs μέσο 39ετίας) · top-5: "
                      + ", ".join(f"{int(x.year)}{'†' if x.possible_interim else ''}"
                                  for _, x in top.iterrows()))
    print(f"   † = έτος με πιθανό interim/NRT τμήμα (≥{INTERIM_SUSPECT_FROM}· ο κύκλος 2025-08→2026-07 "
          f"δεν έχει επιβεβαιωμένο όριο consolidated στον κατάλογο) — μη ομοιογενές με τα υπόλοιπα έτη")
    fig_year_ranks(ranks)

    print("\nΑρχεία:", ", ".join(sorted(p.name for p in C.OUT_DIR.glob(f"{PREFIX}_*.csv"))))
    print("Σχήματα:", ", ".join(sorted(p.name for p in C.FIG_DIR.glob(f"{PREFIX}_*.png"))))


if __name__ == "__main__":
    main()
