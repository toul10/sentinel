"""
a4_thresholds.py — ποια είναι η μαρτυρία των δεδομένων πίσω από τις ΥΠΟΘΕΤΙΚΕΣ σταθερές των
docs/21-indices-spec.md και docs/22-anomaly-and-alerts.md (z thresholds, RESID_WINDOW_H/MIN_N,
MIN_SIGMA, rate gates, persistence, expected ranges), με stand-in stream το ημερήσιο Copernicus
στα κελιά inner_nearest / buoy_nearest και έλεγχο μεταφοράς με τα ΟΛΘ στο λιμάνι.

Ερωτήσεις (βλ. FINDINGS_a4.md):
  1. Κατανομή residual (τιμή − μηνιαία κλιματολογία· και αρμονικό baseline όπως docs/21 §0.9)
     για thetao/so/chl/o2/ph: std, MAD, skew, kurtosis, ουρές |z|>2/3/3.5/5 με z από global std
     και από 30-ήμερο rolling MAD (≈ RESID_WINDOW_H=720 h)· false-alarm ημέρες/έτος και
     ομαδοποίηση σε επεισόδια ≥3 ημερών.
  2. ACF lag 1–30 και ισοδύναμο ανεξάρτητο n σε παράθυρο 30 ημερών (RESID_MIN_N=200).
  3. Ημερήσιες μεταβολές so/thetao vs τα gates ανά 15' (docs/20 QC-2, docs/21 MIN_RATE_SIGMA,
     docs/22 rate z 4,0) υπό τρεις παραδοχές κλιμάκωσης 15' → 1 d.
  4. Persistence skill («αύριο = σήμερα» vs κλιματολογία, leave-one-year-out) σε 1…30 ημέρες.
  5. ΟΛΘ vs Copernicus στο λιμάνι: bias/RMSE temp_c, DO (mg/L → mmol/m³), pH.

ΠΡΟΣΟΧΗ: ημερήσιο ΜΟΝΤΕΛΟ (reanalysis), όχι αισθητήρας 15'. Η διασπορά στα 15' θα είναι
μεγαλύτερη — ό,τι βγαίνει εδώ είναι κάτω φράγμα. Το CAVEAT του common.py ισχύει σε κάθε εύρημα.

Τρέξιμο (από τη ρίζα του repo):
  tools/copernicus/.venv/bin/python tools/analysis/a4_thresholds.py
Γράφει ΜΟΝΟ: data/derived/patterns/a4_*.csv, docs/assets/patterns/a4_*.png (ξαναγράφονται κάθε φορά).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from scipy import stats  # noqa: E402
from statsmodels.tsa.stattools import acf as sm_acf  # noqa: E402
from sklearn.linear_model import HuberRegressor  # noqa: E402

PREFIX = "a4"
VARS = ["thetao", "so", "chl", "o2", "ph"]
GREEK = {"thetao": "Θερμοκρασία thetao (°C)", "so": "Αλατότητα so (PSU)", "chl": "Χλωροφύλλη chl (mg/m³)",
         "o2": "Οξυγόνο o2 (mmol/m³)", "ph": "pH", "chl_log": "ln(chl)"}
CELLN = ["inner_nearest", "buoy_nearest"]
CELL_GR = {"inner_nearest": "inner_nearest r04c07 (19,5 km από Ν. Παραλία)",
           "buoy_nearest": "buoy_nearest r00c03 (σημαδούρα, ΕΚΤΙΜΗΣΗ)"}
COL = {"inner_nearest": "#2a78d6", "buoy_nearest": "#eb6834", "third": "#1baf7a", "grid": "#d5d4d0",
       "thr": "#52514e"}
# Σταθερές των docs που ελέγχονται (τιμές όπως γράφονται εκεί — δεν αλλάζουν εδώ).
Z_THRESHOLDS = [2.0, 3.0, 3.5, 5.0]              # 2/3 γενικά, 3,5 = watch enter, 5,0 = alert single
MIN_SIGMA = {"thetao": 0.15, "so": 0.20, "ph": 0.03}          # docs/21 §0.9 (temp / sal_sp / ph)
MIN_RATE_SIGMA_15 = {"thetao": 0.05, "so": 0.15, "ph": 0.02}  # docs/21 §3.3 ανά 15'
QC2_15 = {"thetao": (1.0, 2.5), "so": (1.5, 6.0), "ph": (0.3, 0.8)}  # docs/20 §3.3 QC-2 (Q1, Q2) ανά 15'
ROLL_D = 30       # ≈ RESID_WINDOW_H = 720 h
RATE_HIST_D = 14  # docs/21 §3.3 rate_z: ιστορικό 14 ημερών
STEPS_PER_DAY = 96
HORIZONS = [1, 2, 3, 5, 7, 10, 14, 21, 30]
MG_L_TO_MMOL_M3 = 1000.0 / 31.998   # O2: 1 mg/L = 31.25 mmol/m³

OUT = C.OUT_DIR
FIG = C.FIG_DIR
plt.rcParams.update({"font.size": 9, "axes.grid": True, "grid.color": COL["grid"], "grid.linewidth": 0.6,
                     "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 150,
                     "axes.titlesize": 9.5, "legend.fontsize": 8, "legend.frameon": False})


# --------------------------------------------------------------------------- helpers
def series(var: str, cell: str) -> pd.Series:
    """Πλήρης ημερήσια σειρά (2769 ημέρες) της μεταβλητής σε ονομαστικό κελί."""
    df = C.at(C.load(var), cell)
    s = df.set_index("time")[var].sort_index()
    idx = pd.date_range(s.index.min(), s.index.max(), freq="D")
    s = s.reindex(idx)
    assert s.notna().all(), f"κενά στη σειρά {var}/{cell}"
    s.index.name = "time"
    return s


def month_clim(s: pd.Series, years=C.FULL_YEARS, loyo: bool = False) -> pd.Series:
    """Μηνιαίος μέσος 2019–2025 ανά ημέρα της σειράς. loyo=True: για κάθε πλήρες έτος ο μέσος
    υπολογίζεται από τα ΑΛΛΑ έτη (out-of-sample)· το 2026 παίρνει όλα τα 2019–2025."""
    d = s[(s.index.year >= years[0]) & (s.index.year <= years[1])]
    tab = d.groupby([d.index.year, d.index.month]).mean().unstack(0)  # month × year
    out = pd.Series(index=s.index, dtype=float)
    for y in s.index.year.unique():
        cols = [c for c in tab.columns if (c != y or not loyo)]
        m = tab[cols].mean(axis=1)
        sel = s.index.year == y
        out[sel] = m.reindex(s.index.month[sel]).to_numpy()
    return out


# Οι τέσσερις πρωτογενείς πράξεις ζουν πλέον στο `resid_core.py`, ώστε να τις χρησιμοποιεί και
# το `tools/model/harness.py` (J5) ΧΩΡΙΣ να τρέχει ολόκληρο αυτό το script. Ίδιος κώδικας,
# ίδια αποτελέσματα — το a4 παράγει byte-identical CSV (ελεγμένο 2026-09-09).
from resid_core import harmonic_fit, harmonic_loyo, mad_sigma, rolling_sigma  # noqa: E402,F401


def runs(mask: np.ndarray) -> list[tuple[int, int]]:
    """Συνεχόμενα True → λίστα (start, end) inclusive."""
    out, start = [], None
    for i, v in enumerate(mask):
        if v and start is None:
            start = i
        if not v and start is not None:
            out.append((start, i - 1)); start = None
    if start is not None:
        out.append((start, len(mask) - 1))
    return out


def flag_stats(z: pd.Series, thr: float) -> dict:
    ok = z.notna()
    zz = z[ok]
    years = ok.sum() / 365.25
    m = (zz.abs() > thr).to_numpy()
    rr = runs(m)
    n_flag = int(m.sum())
    in_long = sum(e - s + 1 for s, e in rr if e - s + 1 >= 3)
    return dict(threshold=thr, n_days=int(ok.sum()), years=round(years, 2), flagged_days=n_flag,
                frac_flagged=n_flag / max(ok.sum(), 1), days_per_year=n_flag / years,
                episodes=len(rr), episodes_per_year=len(rr) / years,
                frac_flagged_in_episodes_ge3d=(in_long / n_flag) if n_flag else np.nan,
                isolated_days=sum(1 for s, e in rr if e == s),
                mean_run_d=(np.mean([e - s + 1 for s, e in rr]) if rr else np.nan),
                max_run_d=(max(e - s + 1 for s, e in rr) if rr else 0),
                gaussian_frac=2 * stats.norm.sf(thr), gaussian_days_per_year=2 * stats.norm.sf(thr) * 365.25)


def md_table(df: pd.DataFrame, floatfmt: str = "{:.3g}") -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            if isinstance(v, (float, np.floating)):
                cells.append("" if not np.isfinite(v) else floatfmt.format(v))
            else:
                cells.append(str(v))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def save_csv(df: pd.DataFrame, name: str):
    p = OUT / f"{PREFIX}_{name}.csv"
    df.to_csv(p, index=False)
    print(f"[csv] {p.relative_to(C.ROOT)}  ({len(df)} γραμμές)")


def save_fig(fig, name: str):
    p = FIG / f"{PREFIX}_{name}.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    print(f"[png] {p.relative_to(C.ROOT)}")


# --------------------------------------------------------------------------- data
print(C.CAVEAT, "\n")
S = {(v, c): series(v, c) for v in VARS for c in CELLN}
S[("chl_log", "inner_nearest")] = np.log(S[("chl", "inner_nearest")])
S[("chl_log", "buoy_nearest")] = np.log(S[("chl", "buoy_nearest")])
ALLV = VARS + ["chl_log"]

# residual variants: month = τιμή − μηνιαίος μέσος (όπως climatology.json)· harm = τιμή − αρμονικό
# baseline (docs/21 §0.9)· harm_lvl = harm − rolling 30-ήμερος median (το «rolling 30d level» του T2,
# docs/21 §0.9) — ό,τι απομένει αφού το baseline παρακολουθεί τον αργό όρο.
R = {}   # (var, cell, kind) -> residual Series
for (v, c), s in S.items():
    R[(v, c, "month")] = s - month_clim(s)
    R[(v, c, "harm")] = s - harmonic_fit(s)
    R[(v, c, "harm_lvl")] = R[(v, c, "harm")] - R[(v, c, "harm")].shift(1).rolling(ROLL_D, min_periods=ROLL_D).median()
KINDS = ("month", "harm", "harm_lvl")

# ============================================================== 1. residual distribution
print("\n=== 1. Κατανομή residual (τιμή − baseline) ===")
rows, frows, eprows = [], [], []
Z = {}
for v in ALLV:
    for c in CELLN:
        for kind in KINDS:
            r = R[(v, c, kind)]
            sig_roll = rolling_sigma(r, ROLL_D)
            z_glob = r / r.std()
            z_roll = r / sig_roll
            Z[(v, c, kind, "global")] = z_glob
            Z[(v, c, kind, "roll30")] = z_roll
            floor = MIN_SIGMA.get(v)
            if floor is not None:
                z_floor = r / sig_roll.clip(lower=floor)
                Z[(v, c, kind, "roll30_floor")] = z_floor
            rv = r.dropna().to_numpy()
            rows.append(dict(
                var=v, cell=c, baseline=kind, n=len(rv), mean=rv.mean(), std=rv.std(ddof=1),
                mad_sigma=mad_sigma(rv), skew=stats.skew(rv), excess_kurtosis=stats.kurtosis(rv),
                p01=np.percentile(rv, 1), p99=np.percentile(rv, 99), min=rv.min(), max=rv.max(),
                roll30_sigma_median=float(np.nanmedian(sig_roll)), roll30_sigma_p10=float(np.nanpercentile(sig_roll, 10)),
                roll30_sigma_p90=float(np.nanpercentile(sig_roll, 90)),
                min_sigma_floor=floor if floor is not None else np.nan,
                frac_days_floor_binds=(float((sig_roll.dropna() < floor).mean()) if floor is not None else np.nan),
                tail_gt2_global=float((z_glob.abs() > 2).mean()), tail_gt3_global=float((z_glob.abs() > 3).mean()),
                tail_gt2_roll30=float((z_roll.dropna().abs() > 2).mean()), tail_gt3_roll30=float((z_roll.dropna().abs() > 3).mean()),
                tail_gt3p5_roll30=float((z_roll.dropna().abs() > 3.5).mean()), tail_gt5_roll30=float((z_roll.dropna().abs() > 5).mean()),
                unit=C.UNITS.get(v, "")))
            for method in ("global", "roll30") + (("roll30_floor",) if floor is not None else ()):
                z = Z[(v, c, kind, method)]
                for thr in Z_THRESHOLDS:
                    frows.append(dict(var=v, cell=c, baseline=kind, z_method=method, **flag_stats(z, thr)))
            # top episodes (roll30, |z|>3.5 = watch enter) — μόνο για το month baseline
            if kind == "month":
                z = z_roll
                m = (z.abs() > 3.5).fillna(False).to_numpy()
                for s_i, e_i in runs(m):
                    seg = z.iloc[s_i:e_i + 1]
                    pk = seg.abs().idxmax()
                    eprows.append(dict(var=v, cell=c, start=z.index[s_i].date(), end=z.index[e_i].date(),
                                       length_d=e_i - s_i + 1, peak_z=float(z[pk]), peak_date=pk.date(),
                                       peak_resid=float(r[pk]), peak_value=float(S[(v, c)][pk]),
                                       sigma_at_peak=float(sig_roll[pk])))
stats_df = pd.DataFrame(rows)
flags_df = pd.DataFrame(frows)
ep_df = pd.DataFrame(eprows)
ep_df["abs_peak_z"] = ep_df.peak_z.abs()
ep_df = ep_df.sort_values(["var", "cell", "abs_peak_z"], ascending=[True, True, False])
save_csv(stats_df, "residual_stats")
save_csv(flags_df, "flag_rates")
save_csv(ep_df.drop(columns="abs_peak_z"), "episodes")

show = stats_df[stats_df.baseline == "month"][["var", "cell", "std", "mad_sigma", "skew", "excess_kurtosis",
                                                "roll30_sigma_median", "min_sigma_floor", "frac_days_floor_binds",
                                                "tail_gt2_global", "tail_gt3_global", "tail_gt2_roll30",
                                                "tail_gt3_roll30", "tail_gt3p5_roll30", "tail_gt5_roll30"]]
print(md_table(show))
print("\n-- std / roll30 σ ανά baseline (inner_nearest):")
print(md_table(stats_df[stats_df.cell == "inner_nearest"].pivot(index="var", columns="baseline",
                                                                  values=["std", "roll30_sigma_median"]).reset_index()
               .pipe(lambda d: d.set_axis(["var"] + [f"{a}_{b}" for a, b in d.columns[1:]], axis=1))))
fcols = ["var", "z_method", "threshold", "days_per_year", "episodes_per_year", "frac_flagged_in_episodes_ge3d",
         "isolated_days", "max_run_d", "gaussian_days_per_year"]
for kind in KINDS:
    for c in CELLN:
        print(f"\n-- flag rates ({kind} baseline, {c}):")
        print(md_table(flags_df[(flags_df.baseline == kind) & (flags_df.cell == c)][fcols]))
print("\n-- top-3 episodes ανά var (inner_nearest, roll30, |z|>3.5):")
print(md_table(ep_df[ep_df.cell == "inner_nearest"].groupby("var").head(3).drop(columns="abs_peak_z")))

# figure: residual histograms with thresholds (roll30 z, month baseline)
fig, axes = plt.subplots(2, 3, figsize=(11, 6.2))
for ax, v in zip(axes.ravel(), VARS + ["chl_log"]):
    bins = np.linspace(-8, 8, 97)
    for c in CELLN:
        z = Z[(v, c, "month", "roll30")].dropna().clip(-8, 8)
        ax.hist(z, bins=bins, histtype="step", linewidth=1.4, color=COL[c], density=True, label=CELL_GR[c])
    xx = np.linspace(-8, 8, 400)
    ax.plot(xx, stats.norm.pdf(xx), color=COL["thr"], linewidth=0.9, linestyle=":", label="N(0,1)")
    for thr, ls in zip([2, 3, 3.5, 5], ["-", "-", "--", "--"]):
        for sgn in (-1, 1):
            ax.axvline(sgn * thr, color=COL["thr"], linewidth=0.7, linestyle=ls, alpha=0.6)
    ax.text(3.6, 0.6, "3,5 watch", fontsize=7, color=COL["thr"])
    ax.text(5.1, 0.25, "5 alert", fontsize=7, color=COL["thr"])
    ax.set_yscale("log"); ax.set_ylim(1e-4, 1.5)
    ax.set_title(GREEK[v]); ax.set_xlabel("z = residual / (1,4826·MAD 30 ημερών)  [κόψιμο στα ±8]")
    if v == "thetao":
        ax.legend(loc="upper left")
fig.suptitle("Residual (τιμή − μηνιαία κλιματολογία 2019–2025), z με rolling 30-ήμερο MAD — ημερήσιο ΜΟΝΤΕΛΟ Copernicus, όχι αισθητήρας",
             fontsize=9.5)
fig.tight_layout()
save_fig(fig, "resid_hist")

# ============================================================== 2. autocorrelation
print("\n=== 2. ACF και ισοδύναμο ανεξάρτητο n ===")
arows, acf_curves = [], {}
for v in ALLV:
    for c in CELLN:
        for kind in KINDS:
            r = R[(v, c, kind)].dropna().to_numpy()
            rho = sm_acf(r, nlags=30, fft=True)
            acf_curves[(v, c, kind)] = rho
            pos = rho[1:]
            K = int(np.argmax(pos <= 0)) if (pos <= 0).any() else 30   # έως τον πρώτο μη-θετικό lag
            tau = 1 + 2 * pos[:K].sum()                                  # integral time scale (ημέρες)
            efold = int(np.argmax(rho < np.exp(-1))) if (rho < np.exp(-1)).any() else 31
            arows.append(dict(var=v, cell=c, baseline=kind, rho1=rho[1], rho3=rho[3], rho7=rho[7], rho14=rho[14],
                              rho30=rho[30], first_nonpos_lag=K if K < 30 else np.nan, efold_lag_d=efold,
                              tau_days=tau, n_eff_30d=30 / tau, n_eff_per_720h_if_hourly=720 / (24 * tau),
                              n_eff_14d=14 / tau, **{f"acf_{k}": rho[k] for k in range(1, 31)}))
acf_df = pd.DataFrame(arows)
save_csv(acf_df, "acf")
acols = ["var", "cell", "rho1", "rho3", "rho7", "rho14", "rho30", "efold_lag_d", "tau_days", "n_eff_30d", "n_eff_14d"]
for kind in KINDS:
    print(f"\n-- {kind} baseline:")
    print(md_table(acf_df[acf_df.baseline == kind][acols]))

fig, axes = plt.subplots(2, 3, figsize=(11, 5.8))
lags = np.arange(0, 31)
for ax, v in zip(axes.ravel(), ALLV):
    for c in CELLN:
        ax.plot(lags, acf_curves[(v, c, "harm")], color=COL[c], linewidth=1.8, label=f"{CELL_GR[c]} (αρμονικό baseline, docs/21 §0.9)")
    ax.plot(lags, acf_curves[(v, "inner_nearest", "harm_lvl")], color=COL["inner_nearest"], linewidth=1.2,
            linestyle="--", label="inner_nearest (αρμονικό + rolling 30d level, T2)")
    ax.plot(lags, acf_curves[(v, "inner_nearest", "month")], color=COL["inner_nearest"], linewidth=1.0,
            linestyle=":", label="inner_nearest (μηνιαία κλιματολογία)")
    ax.axhline(np.exp(-1), color=COL["thr"], linewidth=0.7, linestyle=":")
    ax.text(30, np.exp(-1) + 0.02, "1/e", fontsize=7, ha="right", color=COL["thr"])
    ax.axhline(0, color=COL["thr"], linewidth=0.6)
    ax.set_ylim(-0.4, 1.02); ax.set_xlim(0, 30)
    ax.set_title(GREEK[v]); ax.set_xlabel("lag (ημέρες)"); ax.set_ylabel("ACF residual")
h_, l_ = axes[0, 0].get_legend_handles_labels()
fig.legend(h_, l_, loc="lower center", ncol=2, fontsize=8)
fig.suptitle("Αυτοσυσχέτιση του ημερήσιου residual, lag 0–30 — ημερήσιο ΜΟΝΤΕΛΟ Copernicus (τα 15' θα είναι ακόμη πιο συσχετισμένα)",
             fontsize=9.5)
fig.tight_layout(rect=(0, 0.07, 1, 1))
save_fig(fig, "acf")

# ============================================================== 3. rate of change
print("\n=== 3. Ημερήσιες μεταβολές vs gates ανά 15' ===")
# friver: είναι κλιματολογία; (ίδια τιμή κάθε έτος στην ίδια ημερομηνία)
# `friver`: ΕΠΟΧΙΚΟ ΠΛΑΙΣΙΟ ΜΟΝΤΕΛΟΥ — ΟΧΙ παρατηρούμενη παροχή. Ανακατασκευάζεται από τη δική του
# κλιματολογία ημέρας-του-έτους με R² = 0,99990· τα «γεγονότα» είναι 15–17 Απριλίου κάθε
# έτους. Ως δυναμικός predictor ισοδυναμεί με dummy μήνα (`24` §2.92).
fr = C.load("friver")
fr = fr[fr.cell_id == "r04c05"].set_index("time").friver
frt = fr.groupby([fr.index.month, fr.index.day]).agg(["std", "count", "mean"])
frt = frt[frt["count"] >= 3]
frac_identical = float((frt["std"].fillna(0) < 1e-7).mean())
max_cv = float((frt["std"] / frt["mean"]).max())
n_dates_differ = int((frt["std"].fillna(0) >= 1e-7).sum())
print(f"friver r04c05: {frac_identical:.1%} των ημερολογιακών ημερομηνιών έχουν ΤΑΥΤΟΣΗΜΗ τιμή σε όλα τα έτη "
      f"(std<1e-7)· {n_dates_differ} ημερομηνίες διαφέρουν, max CV μεταξύ ετών {max_cv:.3f}· "
      f"→ το river forcing του μοντέλου είναι ουσιαστικά ΚΛΙΜΑΤΟΛΟΓΙΚΟ (ίδιος ετήσιος κύκλος), όχι πραγματικές παροχές· "
      f"μέγιστο {fr.max():.4f} kg/m²/s στις {fr.idxmax().date()}")

SCALINGS = {"step (όλη η ημερήσια Δ σε ένα 15')": 1.0,
            "sqrt (κανόνας docs/20 QC-2 για Δt)": np.sqrt(STEPS_PER_DAY),
            "linear (ομοιόμορφη ράμπα 96 βημάτων)": float(STEPS_PER_DAY)}
STEP_KEY = list(SCALINGS)[0]
GATE4 = "4×MIN_RATE_SIGMA (docs/21+22 rate z=4 στο floor)"
rrows, grows, evrows = [], [], []
RATEZ = {}
for v in VARS:
    for c in CELLN:
        s = S[(v, c)]
        d = s.diff()
        dv = d.dropna().to_numpy()
        rrows.append(dict(var=v, cell=c, unit=C.UNITS.get(v, ""), n=len(dv), std=dv.std(ddof=1), mad_sigma=mad_sigma(dv),
                          p50_abs=np.percentile(np.abs(dv), 50), p95_abs=np.percentile(np.abs(dv), 95),
                          p99_abs=np.percentile(np.abs(dv), 99), p999_abs=np.percentile(np.abs(dv), 99.9),
                          max_abs=np.abs(dv).max(), max_pos=dv.max(), date_max_pos=d.idxmax().date(),
                          max_neg=dv.min(), date_max_neg=d.idxmin().date()))
        # rate z ανά docs/21 §3.3 (ιστορικό 14 ημερών χωρίς το τρέχον, MAD, floor)
        hist_med = d.shift(1).rolling(RATE_HIST_D, min_periods=RATE_HIST_D).median()
        hist_sig = d.shift(1).rolling(RATE_HIST_D, min_periods=RATE_HIST_D).apply(mad_sigma, raw=True)
        floors = {"no_floor": 0.0}
        if v in MIN_RATE_SIGMA_15:
            floors["floor_step"] = MIN_RATE_SIGMA_15[v]
            floors["floor_sqrt"] = MIN_RATE_SIGMA_15[v] * np.sqrt(STEPS_PER_DAY)
        for fname, fl in floors.items():
            rz = (d - hist_med) / hist_sig.clip(lower=fl)
            RATEZ[(v, c, fname)] = rz
            ok = rz.notna(); yrs = ok.sum() / 365.25
            for thr in (3.0, 4.0):
                n = int((rz.abs() >= thr).sum())
                grows.append(dict(var=v, cell=c, gate="rate_z docs/22 §5.1", floor=fname, threshold=thr,
                                  scaling="ημερήσιο analog (ιστορικό 14 d)", days_per_year=n / yrs, n_days=n,
                                  frac_days=n / ok.sum()))
        # απόλυτα gates κλιμακωμένα
        if v in QC2_15:
            for gname, g15 in (("QC-2 Q1 (docs/20)", QC2_15[v][0]), ("QC-2 Q2 (docs/20)", QC2_15[v][1]),
                               (GATE4, 4 * MIN_RATE_SIGMA_15[v])):
                for sname, k in SCALINGS.items():
                    gd = g15 * k
                    n = int((np.abs(dv) > gd).sum())
                    grows.append(dict(var=v, cell=c, gate=gname, floor="", threshold=gd, scaling=sname,
                                      days_per_year=n / (len(dv) / 365.25), n_days=n, frac_days=n / len(dv),
                                      gate_15min=g15, max_abs_daily=np.abs(dv).max(),
                                      fires_on_max_event=bool(np.abs(dv).max() > gd)))
        # κορυφαία γεγονότα: 5 μεγαλύτερες πτώσεις so / 5 μεγαλύτερες άνοδοι thetao (Μάι–Σεπ)
        if v == "so":
            top = d.nsmallest(5)
        elif v == "thetao":
            dd = d[(d.index.month >= 5) & (d.index.month <= 9)]
            top = dd.nlargest(5)
        else:
            top = pd.concat([d.nsmallest(2), d.nlargest(2)])
        for t, val in top.items():
            evrows.append(dict(var=v, cell=c, date=t.date(), delta_1d=val, value=float(s[t]),
                               level_z_roll30=float(Z[(v, c, "month", "roll30")].get(t, np.nan)),
                               rate_z_no_floor=float(RATEZ[(v, c, "no_floor")].get(t, np.nan)),
                               rate_z_floor_sqrt=(float(RATEZ[(v, c, "floor_sqrt")].get(t, np.nan))
                                                  if (v, c, "floor_sqrt") in RATEZ else np.nan),
                               delta_per_15min_if_linear=val / STEPS_PER_DAY,
                               delta_per_15min_if_sqrt=val / np.sqrt(STEPS_PER_DAY)))
rate_df = pd.DataFrame(rrows); gates_df = pd.DataFrame(grows); ev_df = pd.DataFrame(evrows)
save_csv(rate_df, "rate_stats"); save_csv(gates_df, "rate_gates"); save_csv(ev_df, "rate_events")
print(md_table(rate_df[["var", "cell", "std", "mad_sigma", "p95_abs", "p99_abs", "p999_abs", "max_abs",
                        "max_pos", "date_max_pos", "max_neg", "date_max_neg"]]))
print("\n-- απόλυτα gates (inner_nearest, thetao/so):")
print(md_table(gates_df[(gates_df.cell == "inner_nearest") & gates_df["var"].isin(["thetao", "so"]) & (gates_df.floor == "")][
    ["var", "gate", "scaling", "threshold", "days_per_year", "fires_on_max_event", "max_abs_daily"]]))
print("\n-- rate_z analog (|rate_z|≥4):")
print(md_table(gates_df[(gates_df.gate.str.startswith("rate_z")) & (gates_df.threshold == 4.0)][
    ["var", "cell", "floor", "days_per_year", "n_days"]]))
print("\n-- κορυφαία γεγονότα (inner_nearest):")
print(md_table(ev_df[ev_df.cell == "inner_nearest"]))

fig, axes = plt.subplots(1, 2, figsize=(11, 3.9))
for ax, v in zip(axes, ["thetao", "so"]):
    for c in CELLN:
        dv = S[(v, c)].diff().dropna()
        ax.hist(dv, bins=80, histtype="step", linewidth=1.4, color=COL[c], label=CELL_GR[c], density=True)
    g1 = QC2_15[v][0]
    g4 = 4 * MIN_RATE_SIGMA_15[v]
    ax.axvline(g1, color=COL["thr"], linewidth=0.9, linestyle="-", label=f"QC-2 Q1 {g1}/15' ως step (=Δ/d)")
    ax.axvline(-g1, color=COL["thr"], linewidth=0.9, linestyle="-")
    ax.axvline(g4, color=COL["thr"], linewidth=0.9, linestyle="--", label=f"4×MIN_RATE_SIGMA {g4:.2g}/15' ως step")
    ax.axvline(-g4, color=COL["thr"], linewidth=0.9, linestyle="--")
    ax.text(0.02, 0.97, f"με sqrt-κλιμάκωση (docs/20): Q1 → {g1 * np.sqrt(96):.1f}/d, 4×floor → {g4 * np.sqrt(96):.2g}/d\n"
                        f"με linear: Q1 → {g1 * 96:.0f}/d — εκτός κλίμακας", transform=ax.transAxes, fontsize=7,
            va="top", ha="left", color=COL["thr"])
    ax.set_yscale("log"); ax.set_title(f"Ημερήσια μεταβολή Δ — {GREEK[v]}")
    ax.set_xlabel(f"Δ ανά ημέρα ({C.UNITS[v]})"); ax.legend(loc="lower left", fontsize=7)
fig.suptitle("Κατανομή ημερήσιων μεταβολών vs το gate QC-2 (docs/20) κλιμακωμένο 15' → 1 ημέρα — ημερήσιο ΜΟΝΤΕΛΟ", fontsize=9.5)
fig.tight_layout()
save_fig(fig, "rate")

# ============================================================== 4. persistence skill
print("\n=== 4. Persistence forecast skill (MAE, leave-one-year-out κλιματολογία) ===")
prows = []
HL = {}
for v in VARS:
    for c in CELLN:
        s = S[(v, c)]
        clim = harmonic_loyo(s)             # αρμονική κλιματολογία out-of-sample (docs/21 §0.9 μορφή)
        HL[(v, c)] = clim
        clim_m = month_clim(s, loyo=True)   # μηνιαία (όπως climatology.json), out-of-sample
        anom = s - clim
        rho1 = float(anom.autocorr(1))
        for h in HORIZONS:
            tgt = s.shift(-h); cl_t = clim.shift(-h); clm_t = clim_m.shift(-h)
            pers = s
            anom_pers = cl_t + anom
            damped = cl_t + (rho1 ** h) * anom
            ok = tgt.notna() & cl_t.notna()
            mae = lambda p: float((tgt - p)[ok].abs().mean())  # noqa: E731
            mae_c, mae_cm, mae_p, mae_a, mae_d = mae(cl_t), mae(clm_t), mae(pers), mae(anom_pers), mae(damped)
            prows.append(dict(var=v, cell=c, unit=C.UNITS.get(v, ""), horizon_d=h, n=int(ok.sum()),
                              mae_climatology=mae_c, mae_month_climatology=mae_cm, mae_persistence=mae_p,
                              mae_anomaly_persistence=mae_a, mae_damped_anomaly=mae_d, rho1=rho1,
                              skill_persistence=1 - mae_p / mae_c, skill_anomaly_persistence=1 - mae_a / mae_c,
                              skill_damped=1 - mae_d / mae_c))
pers_df = pd.DataFrame(prows)
save_csv(pers_df, "persistence")
print(md_table(pers_df[pers_df.horizon_d.isin([1, 3, 7, 14, 30])][
    ["var", "cell", "horizon_d", "mae_climatology", "mae_month_climatology", "mae_persistence", "mae_anomaly_persistence",
     "mae_damped_anomaly", "rho1", "skill_persistence", "skill_anomaly_persistence", "skill_damped"]]))

fig, axes = plt.subplots(2, 3, figsize=(11, 6))
for ax, v in zip(axes.ravel(), VARS):
    for c, ls in zip(CELLN, ["-", "--"]):
        p = pers_df[(pers_df["var"] == v) & (pers_df.cell == c)]
        ax.plot(p.horizon_d, p.mae_persistence, color=COL[c], linewidth=1.8, linestyle=ls, marker="o", markersize=3,
                label=f"{CELL_GR[c]}: αύριο = σήμερα")
        ax.plot(p.horizon_d, p.mae_damped_anomaly, color=COL["third"], linewidth=1.6, linestyle=ls, marker="s",
                markersize=3, label=f"{CELL_GR[c]}: κλιματολογία + ρ₁ʰ·ανωμαλία σήμερα (damped)")
        ax.plot(p.horizon_d, p.mae_climatology, color=COL["thr"], linewidth=1.0, linestyle=ls,
                label=f"{CELL_GR[c]}: αρμονική κλιματολογία (LOYO)")
    ax.set_title(GREEK[v]); ax.set_xlabel("ορίζοντας h (ημέρες)"); ax.set_ylabel(f"MAE ({C.UNITS[v]})")
    ax.set_xscale("log"); ax.set_xticks(HORIZONS); ax.set_xticklabels([str(h) for h in HORIZONS])
axes.ravel()[-1].axis("off")
h_, l_ = axes[0, 0].get_legend_handles_labels()
axes.ravel()[-1].legend(h_, l_, loc="center", fontsize=7.5)
fig.suptitle("Persistence skill: MAE πρόβλεψης ανά ορίζοντα — ημερήσιο ΜΟΝΤΕΛΟ Copernicus 2019–2026", fontsize=9.5)
fig.tight_layout()
save_fig(fig, "persistence")

# ============================================================== 5. OLTH vs model in the port
print("\n=== 5. ΟΛΘ (λιμάνι, 4 σταθμοί) vs Copernicus inner_nearest ===")
orows = []
PAIRS = [("temp_c", "thetao", 1.0, "°C"), ("do_mg_l", "o2", MG_L_TO_MMOL_M3, "mmol/m³"), ("ph", "ph", 1.0, "pH")]
for op, mv, k, unit in PAIRS:
    o = C.olth(op, by_campaign=True)
    s = S[(mv, "inner_nearest")]
    harm_all = harmonic_fit(s)             # αρμονική κλιματολογία 2019–2025 (in-sample), για ΟΛΕΣ τις δειγματοληψίες
    for _, r in o.iterrows():
        t = pd.Timestamp(r.time)
        obs = r.value * k
        model = float(s.get(t, np.nan))
        # κλιματολογία της ημέρας: αρμονικό baseline στην ίδια ημέρα-του-έτους (ο μηνιαίος μέσος είναι πιο χονδρικός)
        doy_match = harm_all[(harm_all.index.month == t.month) & (harm_all.index.day == t.day)]
        clim_v = float(doy_match.mean())   # η αρμονική είναι σχεδόν ταυτόσημη ανά έτος· ο μέσος απορροφά τη μετατόπιση δίσεκτου
        clim_m = float(s[(s.index.month == t.month) & (s.index.year <= C.FULL_YEARS[1])].mean())
        orows.append(dict(olth_param=op, model_var=mv, unit=unit, date=t.date(), month=t.month, n_stations=int(r.n),
                          olth_mean=obs, olth_min=r["min"] * k, olth_max=r["max"] * k,
                          station_spread=(r["max"] - r["min"]) * k,
                          model_same_day=model, model_month_clim=clim_v, model_month_mean=clim_m,
                          diff_obs_minus_model=obs - model if np.isfinite(model) else np.nan,
                          diff_obs_minus_clim=obs - clim_v))
olth_df = pd.DataFrame(orows)
save_csv(olth_df, "olth_vs_model")
brows = []
for op, mv, k, unit in PAIRS:
    d = olth_df[olth_df.olth_param == op]
    dm = d.dropna(subset=["diff_obs_minus_model"])
    for label, col, dd in (("same-day model (2019+)", "diff_obs_minus_model", dm),
                           ("harmonic climatology (all campaigns)", "diff_obs_minus_clim", d)):
        x = dd[col].to_numpy()
        if len(x) == 0:
            continue
        brows.append(dict(olth_param=op, model_var=mv, unit=unit, comparison=label, n=len(x), bias=x.mean(),
                          mae=np.abs(x).mean(), rmse=np.sqrt((x ** 2).mean()), sd_diff=x.std(ddof=1) if len(x) > 1 else np.nan,
                          min_diff=x.min(), max_diff=x.max(), mean_station_spread=dd.station_spread.mean(),
                          season="all"))
        for season, months in (("Απρ–Ιούλ", [4, 5, 6, 7]), ("Οκτ–Δεκ", [10, 11, 12])):
            xs = dd[dd.month.isin(months)][col].to_numpy()
            if len(xs):
                brows.append(dict(olth_param=op, model_var=mv, unit=unit, comparison=label, n=len(xs), bias=xs.mean(),
                                  mae=np.abs(xs).mean(), rmse=np.sqrt((xs ** 2).mean()),
                                  sd_diff=xs.std(ddof=1) if len(xs) > 1 else np.nan, min_diff=xs.min(), max_diff=xs.max(),
                                  mean_station_spread=dd[dd.month.isin(months)].station_spread.mean(), season=season))
bias_df = pd.DataFrame(brows)
save_csv(bias_df, "olth_bias")
print(md_table(olth_df[["olth_param", "date", "olth_mean", "station_spread", "model_same_day", "model_month_clim",
                        "diff_obs_minus_model", "diff_obs_minus_clim"]]))
print()
print(md_table(bias_df[["olth_param", "comparison", "season", "n", "bias", "mae", "rmse", "sd_diff", "min_diff", "max_diff",
                        "mean_station_spread"]]))

fig, axes = plt.subplots(2, 3, figsize=(11.5, 6.4))
for j, (op, mv, k, unit) in enumerate(PAIRS):
    d = olth_df[olth_df.olth_param == op]
    ax = axes[0, j]
    dm = d.dropna(subset=["model_same_day"])
    ax.errorbar(dm.model_same_day, dm.olth_mean, yerr=[dm.olth_mean - dm.olth_min, dm.olth_max - dm.olth_mean],
                fmt="o", color=COL["inner_nearest"], markersize=5, elinewidth=0.8, capsize=2, label="ίδια ημέρα (2019+)")
    ax.scatter(d.model_month_clim, d.olth_mean, marker="s", s=18, facecolors="none", edgecolors=COL["buoy_nearest"],
               linewidths=1.0, label="αρμονική κλιματολογία μοντέλου (όλες)")
    lo = min(d.olth_min.min(), d.model_month_clim.min(), dm.model_same_day.min()) * 0.97
    hi = max(d.olth_max.max(), d.model_month_clim.max(), dm.model_same_day.max()) * 1.03
    ax.plot([lo, hi], [lo, hi], color=COL["thr"], linewidth=0.8, linestyle="--")
    ax.set_xlim(lo, hi); ax.set_ylim(lo, hi)
    ax.set_xlabel(f"Copernicus inner_nearest ({unit})"); ax.set_ylabel(f"ΟΛΘ μέσος 4 σταθμών ({unit})")
    ax.set_title(f"{op} vs {mv}")
    if j == 0:
        ax.legend(loc="upper left")
    ax = axes[1, j]
    dd = d.sort_values("month")
    x = np.arange(len(dd))
    ax.bar(x, dd.diff_obs_minus_clim, color=COL["buoy_nearest"], width=0.8, alpha=0.55, label="ΟΛΘ − κλιματολογία μοντέλου")
    m2 = dd.diff_obs_minus_model.notna()
    ax.bar(x[m2], dd.diff_obs_minus_model[m2], color=COL["inner_nearest"], width=0.45, label="ΟΛΘ − μοντέλο ίδιας ημέρας")
    ax.axhline(0, color=COL["thr"], linewidth=0.7)
    ax.set_xticks(x); ax.set_xticklabels([f"{t.year}-{t.month:02d}" for t in pd.to_datetime(dd.date)], fontsize=6,
                                         rotation=90)
    ax.set_ylabel(f"διαφορά ({unit})"); ax.set_title(f"{op}: διαφορά ανά δειγματοληψία (κατά μήνα)")
    if j == 0:
        ax.legend(loc="lower left", fontsize=7)
fig.suptitle("ΟΛΘ λιμάνι (4 σταθμοί, μυχός) vs Copernicus κοντινότερο υγρό κελί r04c07 (19,5 km ΝΔ) — σφάλμα μεταφοράς μυχός ↔ μοντέλο",
             fontsize=9.5)
fig.tight_layout()
save_fig(fig, "olth_vs_model")

# ============================================================== 0. constants table (data says)
print("\n=== 0. Πίνακας σταθερών: τι λένε τα δεδομένα ===")


def g(df, **kw):
    m = np.ones(len(df), dtype=bool)
    for k_, v_ in kw.items():
        m &= (df[k_] == v_).to_numpy()
    return df[m]


# ============================================================== 6. product-boundary check (τελευταίο 12μηνο)
# Τα datasets *_my_* επεκτείνονται μηνιαία «in interim mode, reaching one month before present» (copernicusmarine
# describe, 2026-09-05: phy-temp/bgc version 202511 έως 2026-07-31, phy-wflux version 202411 έως 2025-07-31).
# Το τελευταίο τμήμα της σειράς ΔΕΝ είναι απαραίτητα το ίδιο προϊόν με το 2019–2025· το όριο δεν εκτίθεται στον
# κατάλογο. Έλεγχος: ανά κύκλο Αυγ→Ιουλ, residual από 31-ημ. κεντραρισμένο μέσο → ACF lag 1/3/7 και |Δ| ημέρας.
print("\n=== 6. Έλεγχος ορίου προϊόντος: κύκλοι Αυγ→Ιουλ (τελευταίος = 2025-08 → 2026-07) ===")
pb_rows = []
for v in VARS:
    for c in CELLN:
        s_ = S[(v, c)]
        resid_ = s_ - s_.rolling(31, center=True, min_periods=16).mean()
        d1_ = s_.diff().abs()
        for y0 in range(2019, 2026):
            lo, hi = pd.Timestamp(f"{y0}-08-01"), pd.Timestamp(f"{y0 + 1}-07-31")
            r_ = resid_[lo:hi].dropna(); dd_ = d1_[lo:hi].dropna()
            if len(r_) < 300:
                continue
            a_ = sm_acf(r_.to_numpy(), nlags=7, fft=True)
            pb_rows.append(dict(var=v, cell=c, cycle=f"{y0}-08→{y0 + 1}-07", n=len(r_), acf_lag1=a_[1], acf_lag3=a_[3], acf_lag7=a_[7],
                                abs_diff_median=dd_.median(), abs_diff_p95=dd_.quantile(0.95), resid_mad_sigma=mad_sigma(r_.to_numpy()),
                                last_cycle=(y0 == 2025)))
pb_df = pd.DataFrame(pb_rows)
save_csv(pb_df, "product_boundary")
for v in VARS:
    for c in CELLN:
        t_ = pb_df[(pb_df["var"] == v) & (pb_df.cell == c)]
        prev_, last_ = t_[~t_.last_cycle], t_[t_.last_cycle]
        print(f"{v:6s} {c:13s} ACF7 κύκλοι 2019/20…2024/25: {prev_.acf_lag7.min():.2f}–{prev_.acf_lag7.max():.2f} (median {prev_.acf_lag7.median():.2f}) | 2025/26: {last_.acf_lag7.iloc[0]:.2f} · "
              f"ACF3 {prev_.acf_lag3.median():.2f} | {last_.acf_lag3.iloc[0]:.2f} · "
              f"P95|Δ| {prev_.abs_diff_p95.min():.3f}–{prev_.abs_diff_p95.max():.3f} | {last_.abs_diff_p95.iloc[0]:.3f} · "
              f"median|Δ| {prev_.abs_diff_median.median():.3f} | {last_.abs_diff_median.iloc[0]:.3f}")
_so_all = C.load("so")
SO_ALL_MIN = _so_all.loc[_so_all.so.idxmin()]
SO_OUTER_MIN = float(C.at(_so_all, "outer").so.min())
print(f"so ελάχιστο σε ΟΛΑ τα 37 κελιά: {SO_ALL_MIN.so:.2f} PSU @ {SO_ALL_MIN.cell_id} {pd.Timestamp(SO_ALL_MIN.time).date()} · "
      f"outer min {SO_OUTER_MIN:.2f} · inner min {S[('so', 'inner_nearest')].min():.2f} · σημαδούρα min {S[('so', 'buoy_nearest')].min():.2f}")

# Προεπιλογές: z-flags και floor-binding πάνω στο residual T2 (αρμονικό + rolling 30d level = ό,τι
# τρέχει στο pilot, docs/21 §0.9)· ACF πάνω στο αρμονικό residual (T3+). Οι άλλες παραλλαγές στα CSV.
def fr_(v, c, method, thr, col="days_per_year", kind="harm_lvl"):
    return float(g(flags_df, var=v, cell=c, z_method=method, threshold=thr, baseline=kind)[col].iloc[0])


def st_(v, c, col, kind="harm_lvl"):
    return float(g(stats_df, var=v, cell=c, baseline=kind)[col].iloc[0])


def ac_(v, c, col, kind="harm"):
    return float(g(acf_df, var=v, cell=c, baseline=kind)[col].iloc[0])


def pe_(v, c, h, col):
    return float(g(pers_df, var=v, cell=c, horizon_d=h)[col].iloc[0])


def bi_(op, comp, season, col):
    return float(g(bias_df, olth_param=op, comparison=comp, season=season)[col].iloc[0])


i, b = "inner_nearest", "buoy_nearest"
crow = []
crow.append(("watch enter |z| ≥ 3,5 (level, ωριαίο)", "docs/22 §5.1:813, §6.2:960, §10:1378· docs/21 §3.3:1339",
             "3,5", f"ημερήσιο μοντέλο, residual T2 (αρμονικό + rolling 30d level), z=resid/(1,4826·MAD 30 d): thetao {fr_('thetao', i, 'roll30', 3.5):.1f} ημ./έτος "
             f"({fr_('thetao', i, 'roll30', 3.5, 'episodes_per_year'):.1f} επεισόδια/έτος), so {fr_('so', i, 'roll30', 3.5):.1f}, "
             f"chl {fr_('chl', i, 'roll30', 3.5):.1f}, o2 {fr_('o2', i, 'roll30', 3.5):.1f}, ph {fr_('ph', i, 'roll30', 3.5):.1f} ημ./έτος· "
             f"Gaussian θα έδινε {fr_('thetao', i, 'roll30', 3.5, 'gaussian_days_per_year'):.2f}. "
             f"Ουρές πολύ βαρύτερες από N(0,1): kurtosis thetao {st_('thetao', i, 'excess_kurtosis'):.1f}, so {st_('so', i, 'excess_kurtosis'):.1f}, "
             f"chl {st_('chl', i, 'excess_kurtosis'):.1f}",
             "κρατήστε το 3,5 ως ΕΛΑΧΙΣΤΟ· να ρυθμιστεί από quantile (π.χ. P99,5 του |z| του node), όχι από Gaussian· "
             "στα 15' οι ουρές θα είναι βαρύτερες"))
crow.append(("watch exit |z| < 2,5", "docs/22 §5.1:814, §6.2:960", "2,5",
             f"|z|>2 (roll30): thetao {fr_('thetao', i, 'roll30', 2.0):.0f} ημ./έτος σε {fr_('thetao', i, 'roll30', 2.0, 'episodes_per_year'):.0f} επεισόδια, "
             f"so {fr_('so', i, 'roll30', 2.0):.0f}, o2 {fr_('o2', i, 'roll30', 2.0):.0f}· "
             f"μέση διάρκεια επεισοδίου |z|>2 thetao {fr_('thetao', i, 'roll30', 2.0, 'mean_run_d'):.1f} d, max {fr_('thetao', i, 'roll30', 2.0, 'max_run_d'):.0f} d",
             "κρατήστε· η υστέρηση 3,5→2,5 είναι λογική δεδομένου ότι το residual παραμένει >2 για ημέρες"))
crow.append(("alert single |z_adj| ≥ 5,0 / exit 3,0", "docs/22 §5.2:838, §6.2:963, §10:1384", "5,0 / 3,0",
             f"|z|>5 (roll30): thetao {fr_('thetao', i, 'roll30', 5.0):.2f} ημ./έτος, so {fr_('so', i, 'roll30', 5.0):.2f}, chl {fr_('chl', i, 'roll30', 5.0):.2f}, "
             f"o2 {fr_('o2', i, 'roll30', 5.0):.2f}, ph {fr_('ph', i, 'roll30', 5.0):.2f}· με global std: thetao {fr_('thetao', i, 'global', 5.0):.2f}, so {fr_('so', i, 'global', 5.0):.2f}",
             "κρατήστε· στο μοντέλο |z|≥5 είναι σπάνιο αλλά όχι μηδενικό (ουρές)· δεν κρίνεται η επίδραση του weather-adjust από reanalysis"))
crow.append(("alert multi |z_adj| ≥ 3,0 σε ≥2 παραμέτρους / exit 2,0", "docs/22 §5.2:838, §6.2:962, §10:1381", "3,0 / 2,0",
             f"|z|>3 (roll30): thetao {fr_('thetao', i, 'roll30', 3.0):.1f}, so {fr_('so', i, 'roll30', 3.0):.1f}, chl {fr_('chl', i, 'roll30', 3.0):.1f}, "
             f"o2 {fr_('o2', i, 'roll30', 3.0):.1f}, ph {fr_('ph', i, 'roll30', 3.0):.1f} ημ./έτος (Gaussian {fr_('thetao', i, 'roll30', 3.0, 'gaussian_days_per_year'):.1f})· "
             f"ποσοστό flagged ημερών σε επεισόδια ≥3 d: thetao {fr_('thetao', i, 'roll30', 3.0, 'frac_flagged_in_episodes_ge3d'):.0%}, so {fr_('so', i, 'roll30', 3.0, 'frac_flagged_in_episodes_ge3d'):.0%}",
             "κρατήστε το 3,0 για multi· η συν-εμφάνιση σε ≥2 παραμέτρους δεν ελέγχεται εδώ (χρειάζεται 4 κανάλια node)"))
crow.append(("RESID_WINDOW_H = 720 h (30 d rolling MAD)", "docs/21 §0.9:586, §6:1786· docs/22 §4.2.1:673, §10:1408", "720 h",
             f"rolling 30-d MAD σ (median) thetao {st_('thetao', i, 'roll30_sigma_median'):.2f} °C [P10–P90 {st_('thetao', i, 'roll30_sigma_p10'):.2f}–{st_('thetao', i, 'roll30_sigma_p90'):.2f}] "
             f"vs global std {st_('thetao', i, 'std'):.2f}· so {st_('so', i, 'roll30_sigma_median'):.3f} [{st_('so', i, 'roll30_sigma_p10'):.3f}–{st_('so', i, 'roll30_sigma_p90'):.3f}] vs {st_('so', i, 'std'):.3f}· "
             f"το σ αλλάζει ×{st_('thetao', i, 'roll30_sigma_p90') / st_('thetao', i, 'roll30_sigma_p10'):.1f} (thetao) / ×{st_('so', i, 'roll30_sigma_p90') / st_('so', i, 'roll30_sigma_p10'):.1f} (so) μέσα στο έτος· "
             f"max run |z|>3,5 roll30: thetao {fr_('thetao', i, 'roll30', 3.5, 'max_run_d'):.0f} d vs global {fr_('thetao', i, 'global', 3.5, 'max_run_d'):.0f} d· "
             f"χωρίς rolling level (μόνο αρμονικό, T3+): so |z|>3,5 {fr_('so', i, 'roll30', 3.5, kind='harm'):.0f} ημ./έτος με max run {fr_('so', i, 'roll30', 3.5, 'max_run_d', kind='harm'):.0f} d — "
             f"το MAD «ήσυχης» περιόδου κάνει μια εποχική ανωμαλία μηνών μόνιμο alert",
             "κρατήστε 30 d για το level· για το σ: ΠΡΩΤΑ εξαίρεση των ήδη flagged ημερών από το ιστορικό MAD (ή robust σ με winsorised residuals)· "
             "μεγαλύτερο παράθυρο (60–90 d) ΜΟΝΟ αν είναι εποχικά ενήμερο — αλλιώς υστερεί 1–1,5 μήνα πίσω από τον εποχικό κύκλο της διασποράς (×5–6 μέσα στο έτος)"))
crow.append(("RESID_MIN_N = 200 residuals (ανεξάρτητα;)", "docs/21 §0.9:586, §6:1786", "200",
             f"integral time scale τ: thetao {ac_('thetao', i, 'tau_days'):.1f} d, so {ac_('so', i, 'tau_days'):.1f} d, chl {ac_('chl', i, 'tau_days'):.1f} d, "
             f"o2 {ac_('o2', i, 'tau_days'):.1f} d, ph {ac_('ph', i, 'tau_days'):.1f} d → ισοδύναμο ανεξάρτητο n σε 30 d: thetao {ac_('thetao', i, 'n_eff_30d'):.1f}, so {ac_('so', i, 'n_eff_30d'):.1f}, "
             f"o2 {ac_('o2', i, 'n_eff_30d'):.1f}, ph {ac_('ph', i, 'n_eff_30d'):.1f}· lag-1 ACF thetao {ac_('thetao', i, 'rho1'):.2f}, so {ac_('so', i, 'rho1'):.2f}· "
             f"με rolling level (T2) το residual αποσυσχετίζεται γρηγορότερα: τ thetao {ac_('thetao', i, 'tau_days', 'harm_lvl'):.1f} d, so {ac_('so', i, 'tau_days', 'harm_lvl'):.1f} d → n_eff/30 d {ac_('thetao', i, 'n_eff_30d', 'harm_lvl'):.1f} / {ac_('so', i, 'n_eff_30d', 'harm_lvl'):.1f}",
             "το ημερολογιακό gate υπάρχει ήδη (docs/21 §0.9 tiers: T2 από την ημέρα 14)· το RESID_MIN_N είναι coverage guard, όχι το gate — κρατήστε το. "
             "Το εύρημα: ακόμη και στο T2 ένα 30-ήμερο MAD ≈ 2–3 ανεξάρτητα δείγματα → καταγραφή ως γνωστό όριο στο §0.9 και είσοδος στο quantile-tuning (docs/22 §10)"))
crow.append(("MIN_SIGMA temp 0,15 °C / sal_sp 0,2 PSU / ph 0,03", "docs/21 §0.9:601-611, §6:1754-1755· docs/22 §4.2.1:673,683", "0,15 / 0,2 / 0,03",
             f"ποσοστό ημερών που το rolling MAD σ του ΜΟΝΤΕΛΟΥ < floor: thetao {st_('thetao', i, 'frac_days_floor_binds'):.0%} (σ median {st_('thetao', i, 'roll30_sigma_median'):.2f} °C), "
             f"so {st_('so', i, 'frac_days_floor_binds'):.0%} (σ median {st_('so', i, 'roll30_sigma_median'):.3f} PSU), ph {st_('ph', i, 'frac_days_floor_binds'):.0%} (σ median {st_('ph', i, 'roll30_sigma_median'):.4f})· "
             f"στη σημαδούρα so {st_('so', b, 'frac_days_floor_binds'):.0%}",
             "temp: το floor δεν δεσμεύει (φυσική διασπορά > 0,15) → κρατήστε. sal: το floor 0,2 δεσμεύει συχνά — το μοντέλο λέει η φυσική "
             "ημερήσια διασπορά αλατότητας είναι ~0,1–0,2 PSU, άρα το floor θα κρύβει ήπια γεγονότα· ph: ο θόρυβος οργάνου (0,03) είναι μεγαλύτερος "
             "από τη φυσική διασπορά του μοντέλου → το z_ph θα είναι μονίμως floored (σωστά — μετρά όργανο, όχι νερό). Κρατήστε, επαληθεύστε στον M4"))
crow.append(("MIN_RATE_SIGMA temp 0,05 °C / sal 0,15 PSU ανά 15'· rate z enter 4,0 / exit 3,0",
             "docs/21 §3.3:1186-1191, §6:1756· docs/22 §5.1:813, §6.2:961, §10:1380",
             "0,05 / 0,15 ανά 15'· 4,0 / 3,0",
             f"ημερήσιες μεταβολές μοντέλου: |Δthetao| P99 {float(g(rate_df, var='thetao', cell=i).p99_abs.iloc[0]):.2f} °C/d, max {float(g(rate_df, var='thetao', cell=i).max_abs.iloc[0]):.2f}· "
             f"|Δso| P99 {float(g(rate_df, var='so', cell=i).p99_abs.iloc[0]):.2f} PSU/d, max {float(g(rate_df, var='so', cell=i).max_abs.iloc[0]):.2f}. "
             f"Το 4×floor = 0,2 °C / 0,6 PSU ανά 15' με sqrt-κλιμάκωση = {0.2 * np.sqrt(96):.2f} °C / {0.6 * np.sqrt(96):.2f} PSU ανά ημέρα — ΚΑΝΕΝΑ γεγονός του μοντέλου δεν το φτάνει· "
             f"με step-κλιμάκωση (όλη η Δ σε 15') το 0,6 PSU/d ξεπερνιέται {float(g(gates_df, var='so', cell=i, gate=GATE4, scaling=STEP_KEY).days_per_year.iloc[0]):.2f} ημ./έτος, "
             f"το 0,2 °C/d {float(g(gates_df, var='thetao', cell=i, gate=GATE4, scaling=STEP_KEY).days_per_year.iloc[0]):.0f} ημ./έτος (βλ. a4_rate_gates.csv)· "
             f"rate_z analog χωρίς floor |rz|≥4: thetao {float(g(gates_df, var='thetao', cell=i, floor='no_floor', threshold=4.0).days_per_year.iloc[0]):.1f} ημ./έτος, so {float(g(gates_df, var='so', cell=i, floor='no_floor', threshold=4.0).days_per_year.iloc[0]):.1f}",
             "δεν κρίνεται από ημερήσιο reanalysis — ο rate detector στοχεύει sub-hourly βήματα που το μοντέλο δεν έχει. "
             "Το floor 0,15 PSU/15' είναι 1–2 τάξεις μεγέθους πάνω από κάθε φυσικό ρυθμό του μοντέλου (max ~0,6 PSU/d) → θα πιάνει μόνο τεχνητά/σημειακά βήματα (σωστή πρόθεση)· βαθμονόμηση M4"))
crow.append(("QC-2 spike temp Δ>1,0/2,5 °C, sal Δ>1,5/6 PSU, ph Δ>0,3/0,8 ανά 15' (+ sqrt(Δt) κλιμάκωση)", "docs/20 §3.3:680-697",
             "1,0/2,5 · 1,5/6 · 0,3/0,8",
             f"max ημερήσια |Δ| μοντέλου: thetao {float(g(rate_df, var='thetao', cell=i).max_abs.iloc[0]):.2f} °C, so {float(g(rate_df, var='so', cell=i).max_abs.iloc[0]):.2f} PSU, "
             f"ph {float(g(rate_df, var='ph', cell=i).max_abs.iloc[0]):.3f}· με τον sqrt κανόνα το Q1 gate ανά ημέρα = {1.0 * np.sqrt(96):.1f} °C / {1.5 * np.sqrt(96):.1f} PSU → ποτέ· "
             f"ακόμη και ως step (Δ μιας ημέρας σε ένα 15') το Q1 temp φτάνει {float(g(gates_df, var='thetao', cell=i, gate='QC-2 Q1 (docs/20)', scaling=STEP_KEY).days_per_year.iloc[0]):.1f} ημ./έτος, "
             f"το Q1 sal {float(g(gates_df, var='so', cell=i, gate='QC-2 Q1 (docs/20)', scaling=STEP_KEY).days_per_year.iloc[0]):.1f}",
             "συμβατά με το μοντέλο (χαλαρά, όπως δηλώνει το doc)· επιβεβαιώστε στον M4 με 15' δεδομένα — ειδικά το pH Δ>0,3 που είναι 10× τη φυσική ημερήσια διασπορά"))
crow.append(("persistence: watch 1 h, alert ≥2 συνεχόμενα ωριαία ή 6/8, exit 6 h", "docs/22 §6.1:930-937, §5.2:838· docs/21 §3.3:1323-1329",
             "1 / 2 (6/8) / 6 ωριαία",
             f"στο μοντέλο τα flagged (|z|>3,5) είναι κυρίως πολυήμερα: ποσοστό σε επεισόδια ≥3 d thetao {fr_('thetao', i, 'roll30', 3.5, 'frac_flagged_in_episodes_ge3d'):.0%}, "
             f"so {fr_('so', i, 'roll30', 3.5, 'frac_flagged_in_episodes_ge3d'):.0%}, o2 {fr_('o2', i, 'roll30', 3.5, 'frac_flagged_in_episodes_ge3d'):.0%}· μεμονωμένες ημέρες: thetao {fr_('thetao', i, 'roll30', 3.5, 'isolated_days'):.0f}, so {fr_('so', i, 'roll30', 3.5, 'isolated_days'):.0f} σε 7,5 έτη· "
             f"lag-1 ACF residual thetao {ac_('thetao', i, 'rho1'):.2f}, so {ac_('so', i, 'rho1'):.2f}",
             "παρατήρηση, όχι σύσταση τιμής: 2 συνεχόμενα ωριαία ≠ 2 ανεξάρτητες επιβεβαιώσεις (ρ_1h ≫ ρ_1d≈0,95)· οι ΦΥΣΙΚΕΣ ανωμαλίες του μοντέλου κρατούν ημέρες, "
             "αλλά ο στόχος του alert (ρύπανση/discharge, sub-daily) δεν υπάρχει στο reanalysis — το κόστος ενός μεγαλύτερου παραθύρου για σύντομα γεγονότα δεν κρίνεται εδώ· κρατήστε το §6.1"))
crow.append(("expected range temp 9–30 °C (QC-1)", "docs/20 §3.3:648· docs/20 §9:2138", "9–30",
             f"μοντέλο 2019–2026 inner_nearest: min {S[('thetao', i)].min():.1f}, max {S[('thetao', i)].max():.1f} °C· σημαδούρα min {S[('thetao', b)].min():.1f}, max {S[('thetao', b)].max():.1f}· "
             f"ΟΛΘ λιμάνι 2014–2024: min {C.olth('temp_c').value.min():.1f}, max {C.olth('temp_c').value.max():.1f} °C",
             f"κρατήστε 9–30 για open water· ο μυχός (ΟΛΘ 9,7–27,6 σε {C.olth('temp_c').time.nunique()} δειγματοληψίες ημέρας) και ρηχό νερό μαρίνας μπορεί να ξεπεράσει τα 30 το καλοκαίρι → P99 ανά μήνα στον M4"))
crow.append(("expected range salinity 28–39 (open) / 15–39 (εκβολές)", "docs/20 §3.3:650, §1.5:247-248· docs/22 §1.1:204", "28–39 / 15–39",
             f"μοντέλο inner_nearest so: min {S[('so', i)].min():.2f}, P1 {S[('so', i)].quantile(0.01):.2f}, max {S[('so', i)].max():.2f} PSU· "
             f"r04c05 (κελί ποταμών) min {C.at(C.load('so'), 'clim_cell').pipe(lambda d: d[d.cell_id == 'r04c05'].so.min()):.2f}· σημαδούρα min {S[('so', b)].min():.2f}· "
             f"min σε ΟΛΑ τα 37 κελιά {SO_ALL_MIN.so:.2f} PSU ({SO_ALL_MIN.cell_id}, {pd.Timestamp(SO_ALL_MIN.time).date()})· outer min {SO_OUTER_MIN:.2f}",
             "το μοντέλο δεν πέφτει ποτέ κάτω από ~35 στην επιφάνεια 1 m (ούτε στο κελί των ποταμών) — αλλά το river forcing του είναι ΚΛΙΜΑΤΟΛΟΓΙΚΟ και το plume του μυχού δεν αναλύεται· "
             "το κάτω όριο 28/15 δεν κρίνεται από reanalysis· κρατήστε"))
crow.append(("expected range pH 7,7–8,4 (QC-1)· pH ποτέ μόνο του alert", "docs/20 §3.3:649· docs/22 §1.1:224,231· docs/21 §0.5:255-262", "7,7–8,4",
             f"μοντέλο ph (total scale) inner_nearest: min {S[('ph', i)].min():.2f}, max {S[('ph', i)].max():.2f}, ημερήσιο residual σ {st_('ph', i, 'mad_sigma'):.3f}· "
             f"ΟΛΘ ph (NBS, εργαστήριο) 2014–2024: min {C.olth('ph').value.min():.2f}, median {C.olth('ph').value.median():.2f}, max {C.olth('ph').value.max():.2f} (n={len(C.olth('ph'))})",
             "το άνω όριο 8,4 κόβει τις τιμές ΟΛΘ 2024-07-08 (8,9–9,0 — ύποπτες κατά a3 §10: pH 9,0 + DO 62 % ασύμβατα, νέα μέθοδος 2023)· max ΟΛΘ χωρίς αυτές 8,41· "
             "κρατήστε ως Q1 (suspect) μόνο, όχι fail· η κλίμακα (NBS vs total) διαφέρει ~0,1 — μη συγκρίνετε απόλυτα"))
crow.append(("Water Health ζώνες 85/70/50/30· s_temp/s_ph/s_sal scale 2,0 (1,5 θερμό)", "docs/21 §1.6:825-831, §1.4:737-746,775· §6:1762-1764", "85/70/50/30· 2,0/1,5",
             f"με s = 100·exp(−½(z/2)²): z=1 → 88, z=1,5 → 75, z=2 → 61, z=2,5 → 46, z=3 → 32· ποσοστό ημερών μοντέλου με |z_thetao|>1 (T2 residual, roll30): {float((Z[('thetao', i, 'harm_lvl', 'roll30')].abs() > 1).mean()):.0%}, |z_so|>1: {float((Z[('so', i, 'harm_lvl', 'roll30')].abs() > 1).mean()):.0%}",
             "οι ζώνες είναι απεικόνιση του z, όχι ανεξάρτητη σταθερά· με rolling MAD σ το |z|>1 συμβαίνει ~1/4–1/3 των ημερών → ζώνη B/C συχνή. Δεν κρίνεται ως «σωστό/λάθος» από reanalysis — sensitivity M5 όπως γράφει το doc"))
crow.append(("Bloom Risk επίπεδα 25/50/75· f_temp 18→26 °C· z_t>1,5 booster", "docs/21 §2.5:1094-1099, §2.4:973-977, §6:1766-1767", "25/50/75· 18/26· 1,5",
             f"chl μοντέλο inner_nearest: μηνιαίος μέσος max {S[('chl', i)].groupby(S[('chl', i)].index.month).mean().max():.2f} mg/m³ τον μήνα "
             f"{int(S[('chl', i)].groupby(S[('chl', i)].index.month).mean().idxmax())}, min {S[('chl', i)].groupby(S[('chl', i)].index.month).mean().min():.2f} τον μήνα {int(S[('chl', i)].groupby(S[('chl', i)].index.month).mean().idxmin())}· "
             f"συσχέτιση Spearman chl–thetao (ημερήσιο, αυτοσυσχετισμένο): {stats.spearmanr(S[('chl', i)], S[('thetao', i)]).statistic:.2f}",
             "δεν μπορεί να ελεγχθεί από το reanalysis: τα blooms του μοντέλου (Φεβ–Μάι, ≤19 °C, a3 εύρημα 5) είναι εκτός του εύρους του gate ΚΑΙ εκτός της περιοχής-στόχου (μυχός = mask)· "
             "το reanalysis δεν κάνει για validation/climatology του θερινού δείκτη — δεν αντικρούει το gate"))
crow.append(("Pollution Anomaly ζώνες 30/55/80· n_hot 2,5· raw/4", "docs/21 §3.5:1405-1408, §3.3:1305-1312, §6:1773-1775", "30/55/80· 2,5· 4",
             f"score = 100(1−exp(−raw/4)): raw=z=2,5 → 46, 3,5 → 58, 5 → 71· ημέρες/έτος με |z|>2,5 (roll30) thetao {fr_('thetao', i, 'roll30', 2.0):.0f}–{fr_('thetao', i, 'roll30', 3.0):.0f} (2–3), so {fr_('so', i, 'roll30', 2.0):.0f}–{fr_('so', i, 'roll30', 3.0):.0f}",
             "απεικόνιση του z· κρατήστε· η συν-εμφάνιση (n_hot) δεν ελέγχεται με 1 κελί μοντέλου"))
crow.append(("Seeding από δορυφόρο/Copernicus: hold-out RMSE < 1,0 °C", "docs/22 §0.2:76-78· docs/21 §4.4:1580", "RMSE < 1,0 °C",
             f"ΟΛΘ λιμάνι vs μοντέλο ίδιας ημέρας (n={int(bi_('temp_c', 'same-day model (2019+)', 'all', 'n'))}): bias {bi_('temp_c', 'same-day model (2019+)', 'all', 'bias'):+.2f} °C, RMSE {bi_('temp_c', 'same-day model (2019+)', 'all', 'rmse'):.2f} °C· "
             f"vs αρμονική κλιματολογία μοντέλου (n={int(bi_('temp_c', 'harmonic climatology (all campaigns)', 'all', 'n'))}): bias {bi_('temp_c', 'harmonic climatology (all campaigns)', 'all', 'bias'):+.2f}, RMSE {bi_('temp_c', 'harmonic climatology (all campaigns)', 'all', 'rmse'):.2f} °C· "
             f"Απρ–Ιούλ bias {bi_('temp_c', 'same-day model (2019+)', 'Απρ–Ιούλ', 'bias'):+.2f}, Οκτ–Δεκ {bi_('temp_c', 'same-day model (2019+)', 'Οκτ–Δεκ', 'bias'):+.2f}· "
             f"persistence 1 d MAE thetao {pe_('thetao', i, 1, 'mae_persistence'):.2f} °C, 7 d {pe_('thetao', i, 7, 'mae_persistence'):.2f}, κλιματολογία {pe_('thetao', i, 7, 'mae_climatology'):.2f}",
             f"το RMSE {bi_('temp_c', 'same-day model (2019+)', 'all', 'rmse'):.2f} °C είναι ΩΜΟ κελί vs λιμάνι (n=11) — όχι node vs seeded baseline· το docs/21 §4.4 ήδη μαθαίνει offset+gain και απαγορεύει το απόλυτο νούμερο· "
             "μετά από offset+gain μένει εποχικό residual ±0,5–1 °C (αντίθετο πρόσημο Απρ–Ιούλ / Οκτ–Δεκ) → το hold-out RMSE<1,0 είναι εφικτό αλλά όχι εξασφαλισμένο· suggestive, n=11"))
const_df = pd.DataFrame(crow, columns=["constant", "doc_line", "assumed", "data_says", "recommendation"])
save_csv(const_df, "constants")
print(md_table(const_df))

print("\nΈληξε. Όλα τα νούμερα από αυτό το script· βλ. tools/analysis/FINDINGS_a4.md για ερμηνεία.")
print(C.CAVEAT)
