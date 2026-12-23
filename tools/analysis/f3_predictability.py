#!/usr/bin/env python3
"""
f3_predictability.py — ΤΙ ΜΠΟΡΕΙ ΠΡΑΓΜΑΤΙΚΑ ΝΑ ΠΡΟΒΛΕΦΘΕΙ ΣΤΟΝ ΜΥΧΟ ΚΑΙ ΤΙ ΕΙΝΑΙ ΦΟΥΣΚΑ.

ΓΙΑΤΙ ΥΠΑΡΧΕΙ. Τα S3/S4 έδειξαν ότι το δορυφορικό πλέγμα 1 km ΒΛΕΠΕΙ τον μυχό (pixel στα 409 m)
ενώ το μοντέλο MEDSEA 4,2 km δεν τον βλέπει καθόλου (mask στεριάς, κοντινότερο υγρό κελί 19,5 km).
Η αμέσως επόμενη ερώτηση — και η επικίνδυνη — είναι: «ωραία, άρα μπορούμε να προβλέψουμε τον
μυχό;». Αυτό το script απαντά με αριθμούς ΠΡΙΝ γραφτεί οποιαδήποτε υπόσχεση, και η απάντηση έχει
τρία μέρη: (α) υπάρχει φυσικός ορίζοντας πέρα από τον οποίο τίποτα δεν νικά την κλιματολογία —
τον υπολογίζουμε· (β) 6.818 ημέρες με ρ₁ ≈ 0,97 ΔΕΝ είναι 6.818 δείγματα — δίνουμε n_eff ανά
εκτιμώμενο μέγεθος, όχι έναν αριθμό· (γ) υπάρχει ρητή λίστα με ό,τι ΔΕΝ προβλέπεται από ό,τι
έχουμε, με τον λόγο για το καθένα. Το (γ) είναι το φρένο του έργου, όχι υποσημείωση.

ΣΗΜΑΝΣΗ (docs/80 αρχή A2, τρεις κατηγορίες πηγής). Ό,τι βγαίνει από τα 1 km / 5 km προϊόντα είναι
**ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ** (και το L4 ειδικά είναι ΑΝΑΛΥΣΗ/παρεμβολή, όχι σκέτη μέτρηση), ό,τι
βγαίνει από το MEDSEA είναι **ΜΟΝΤΕΛΟ**, ό,τι έρχεται από ΟΛΘ/σημαδούρα είναι **ΜΕΤΡΗΣΗ**. Κάθε
γραμμή του CSV κουβαλάει `source_class` — ποτέ σύγκριση χωρίς να λέει τι συγκρίνει.

ΕΡΩΤΗΣΕΙΣ ΠΟΥ ΑΠΑΝΤΑ:
  Q1  ACF και integral time scale τ της ανωμαλίας SST στον μυχό, ανά baseline (μηνιαίο /
      αρμονικό / αρμονικό+rolling level) και ανά προϊόν (L4 πλήρες, L3S ΠΑΙΡΩΣ-ΠΛΗΡΕΣ σε ημέρες
      με ανάκτηση, ΜΟΝΤΕΛΟ r04c07). Το τ ΔΕΝ είναι ένας αριθμός — εξαρτάται από το τι αφαιρέθηκε.
      Όπου το ACF δεν περνά ποτέ κάτω από το μηδέν μέσα στο max lag, το τ γράφεται «αόριστο»
      αντί για αριθμό (το a4_acf.csv με baseline `month` έχει ακριβώς αυτό το πρόβλημα: ρ₃₀ = +0,50
      από υπολειπόμενη εποχικότητα, οπότε το άθροισμα μέτρησε τη ΝΕΑ εποχή ως «μνήμη»).
  Q2  Ορίζοντας προβλεψιμότητας: καμπύλη skill (MAE ΚΑΙ MSE) των persistence / anomaly-persistence /
      damped-anomaly-persistence έναντι LOYO αρμονικής κλιματολογίας, με moving-block bootstrap CI
      (μήκος block ≥ h + 2τ — αλλιώς το CI βγαίνει ψευδώς στενό). Δύο ορίζοντες, όχι ένας:
      (α) SS > 0 με CI που αποκλείει το μηδέν (ανιχνευσιμότητα) και (β) SS ≥ 0,10 — το ΙΔΙΟ το
      gate προαγωγής του έργου (docs/23 §8.2/§5.2). Έλεγχος έναντι της κλειστής μορφής red-noise
      SS_mse = exp(−2h/τ_e).
  Q3  n_eff ανά ΕΚΤΙΜΩΜΕΝΟ ΜΕΓΕΘΟΣ (ημερήσιος μέσος, doy-κλιματολογία, τάση, MHW, ετήσια κατώφλια),
      με άνω φράγμα: το L4 είναι χωρικά υπερ-λειασμένο (S3: διασπορά διαφοράς γειτονικών pixel
      0,031 έναντι 0,166 °C του L3S) και μόνο το 27,1 % των ημερών στον μυχό έχει πραγματική
      ανάκτηση — άρα το n_eff του L4 είναι ΑΝΩ ΦΡΑΓΜΑ ανεξάρτητης ΠΛΗΡΟΦΟΡΙΑΣ.
  Q4  Πόσα ΓΕΓΟΝΟΤΑ υπάρχουν για να μάθει κάτι ένα μοντέλο: MHW onsets, υπερβάσεις 26/28/30 °C,
      ψυχρές εισβολές — declustered, ανά έτος, και ΤΕΣΤ έναντι του προ-δηλωμένου κατωφλιού του
      ίδιου του έργου (docs/23 §5.1: logistic με ≤4 features μόνο αν n_episodes ≥ 30 ΚΑΙ ≥3 ανά
      έτος LOYO). Ποιες κλάσεις περνούν, ποιες όχι.
  Q5  Απογραφή του ΜΗ ΠΡΟΒΛΕΨΙΜΟΥ: για κάθε μέγεθος που κάποιος θα ήθελε να δει σε οθόνη,
      ο λόγος που δεν βγαίνει από τα σημερινά δεδομένα και τι θα το ξεκλείδωνε.

ΕΞΟΔΟΣ: data/derived/patterns/f3_predictability.csv (long, μία γραμμή = ένας αριθμός με προέλευση)
        docs/assets/patterns/f3_predictability.png
IDEMPOTENT: δύο τρεξίματα δίνουν ίδιο md5 — καμία κλήση σε global RNG, μόνο C.rng("f3", ...).

ΤΡΕΞΙΜΟ (από τη ρίζα του repo):
  tools/copernicus/.venv/bin/python tools/analysis/f3_predictability.py

CACHE: διαβάζει ΜΟΝΟ τα έτοιμα data/derived/cache/s4_{l4,l3s}.parquet του S4 — δεν ξαναδιαβάζει
τα 1 GB CSV και δεν γράφει ποτέ στο data/external. Το app/ δεν αγγίζεται.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from sklearn.linear_model import HuberRegressor  # noqa: E402
from statsmodels.tsa.stattools import acf as sm_acf  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common as C  # noqa: E402

PREFIX = "f3"

HEAD_PX = "40.6125_22.9375"           # pixel μυχού (409 m από τη Νέα Παραλία) — s4_mychos_pixels.csv
MODEL_CELL = "r04c07"                 # κοντινότερο υγρό κελί ΜΟΝΤΕΛΟΥ (19,5 km ΝΔ)
MODEL_LAT, MODEL_LON = 40.3125 + 4 / 24, 22.5 + 7 / 24
HALF = 1 / 48
SAT_YEARS = (2008, 2025)              # 18 πλήρη έτη· το 2026 τελειώνει 31/8 — έξω από κλιματολογίες
MAXLAG = 200                          # αρκετά μεγάλο ώστε να φανεί ΑΝ το αρμονικό residual μηδενίζεται ποτέ
HORIZONS = [1, 2, 3, 5, 7, 10, 14, 18, 21, 25, 30, 35, 40, 45, 50, 60]
NBOOT = 1000
GATE_SS = 0.10                        # docs/23 §8.2 / §5.2 — το gate προαγωγής του ίδιου του έργου
MIN_EPISODES = 30                     # docs/23 §5.1 — προ-δηλωμένο κατώφλι για logistic ≤4 features
MIN_PER_YEAR = 3                      # docs/23 §5.1 — ≥3 ανά έτος LOYO

OUT, FIG = C.OUT_DIR, C.FIG_DIR
COL = {"head": "#1b6ca8", "cell": "#c1553b", "model": "#6b6b6b", "thr": "#8a8a8a", "grid": "#dddddd"}
plt.rcParams.update({"font.size": 9, "axes.grid": True, "grid.color": COL["grid"], "grid.linewidth": 0.6,
                     "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 150,
                     "axes.titlesize": 9.5, "legend.fontsize": 8, "legend.frameon": False})

ROWS: list[dict] = []


def add(metric, scope, value, *, baseline="", product="", horizon_d="", ci_lo="", ci_hi="",
        n="", n_eff="", source_class="", note=""):
    """Μία γραμμή = ένας αριθμός + η προέλευσή του. Κενό = δεν ισχύει, όχι μηδέν."""
    ROWS.append(dict(metric=metric, scope=scope, baseline=baseline, product=product,
                     horizon_d=horizon_d, value=value, ci_lo=ci_lo, ci_hi=ci_hi,
                     n=n, n_eff=n_eff, source_class=source_class, note=note))


def r6(x):
    return "" if x is None or (isinstance(x, float) and not np.isfinite(x)) else round(float(x), 6)


# =========================================================================== 0. σειρές
def head_series() -> tuple[pd.Series, pd.Series, pd.Series]:
    """(L4 μυχού πλήρης, L3S μυχού με κενά, L4 μέσος όρος pixel του κελιού r04c07)."""
    l4 = pd.read_parquet(C.CACHE / "s4_l4.parquet")
    l3s = pd.read_parquet(C.CACHE / "s4_l3s.parquet")

    h4 = l4[l4.px == HEAD_PX].set_index("time")["sst"].sort_index()
    idx = pd.date_range(h4.index.min(), h4.index.max(), freq="D")
    h4 = h4.reindex(idx)
    assert h4.notna().all(), "το L4 στον μυχό έχει κενά — δεν πρέπει (είναι ανάλυση χωρίς κενά)"
    h4.index.name = "time"

    h3 = l3s[l3s.px == HEAD_PX].set_index("time")["sst_skin"].sort_index().reindex(idx)
    h3.index.name = "time"

    inbox = (l4.lat.between(MODEL_LAT - HALF - 1e-4, MODEL_LAT + HALF + 1e-4) &
             l4.lon.between(MODEL_LON - HALF - 1e-4, MODEL_LON + HALF + 1e-4))
    c4 = l4[inbox].groupby("time")["sst"].mean().sort_index().reindex(idx)
    c4.index.name = "time"
    return h4, h3, c4


def model_series() -> pd.Series:
    """thetao ΜΟΝΤΕΛΟΥ στο r04c07 (1 m, 4,2 km) — το σημείο σύγκρισης του §5.5."""
    t = C.load("thetao")
    s = t[t.cell_id == MODEL_CELL].set_index("time")["thetao"].sort_index()
    idx = pd.date_range(s.index.min(), s.index.max(), freq="D")
    s = s.reindex(idx)
    assert s.notna().all()
    s.index.name = "time"
    return s


# =========================================================================== 1. baselines
def month_clim(s: pd.Series, years, loyo: bool) -> pd.Series:
    d = s[(s.index.year >= years[0]) & (s.index.year <= years[1])].dropna()
    tab = d.groupby([d.index.year, d.index.month]).mean().unstack(0)
    out = pd.Series(index=s.index, dtype=float)
    for y in s.index.year.unique():
        cols = [c for c in tab.columns if (c != y or not loyo)]
        m = tab[cols].mean(axis=1)
        sel = s.index.year == y
        out[sel] = m.reindex(s.index.month[sel]).to_numpy()
    return out


def harmonic_fit(s: pd.Series, years, k: int = 2, exclude_year: int | None = None) -> pd.Series:
    """docs/21 §0.9: Huber ε=1,35, fit_intercept=False, 2 ετήσιες αρμονικές (ημερήσια δεδομένα)."""
    doy = s.index.dayofyear.to_numpy()
    X = np.column_stack([np.ones_like(doy, dtype=float)] +
                        [f(2 * np.pi * j * doy / 365.25) for j in range(1, k + 1) for f in (np.sin, np.cos)])
    fit = (s.index.year >= years[0]) & (s.index.year <= years[1]) & s.notna().to_numpy()
    if exclude_year is not None:
        fit &= s.index.year != exclude_year
    m = HuberRegressor(epsilon=1.35, fit_intercept=False, max_iter=1000).fit(X[fit], s.to_numpy()[fit])
    return pd.Series(m.predict(X), index=s.index)


def harmonic_loyo(s: pd.Series, years) -> pd.Series:
    out = pd.Series(index=s.index, dtype=float)
    for y in s.index.year.unique():
        ex = int(y) if years[0] <= y <= years[1] else None
        pred = harmonic_fit(s, years, exclude_year=ex)
        sel = s.index.year == y
        out[sel] = pred[sel]
    return out


def residuals(s: pd.Series, years) -> dict[str, pd.Series]:
    """Τρία baselines, όπως το a4 — γιατί το τ ΕΞΑΡΤΑΤΑΙ από το τι αφαιρέθηκε."""
    harm = harmonic_fit(s, years)
    return {
        "month": s - month_clim(s, years, loyo=False),
        "harm": s - harm,
        # rolling 30-d level = ο όρος που ΠΡΟΣΘΕΤΕΙ το C2 σε όλα τα tiers T2–T4 (docs/23 §4.1)
        "harm_lvl": (s - harm) - (s - harm).rolling(30, min_periods=20, center=True).mean(),
    }


# =========================================================================== 2. ACF / τ
def acf_full(r: pd.Series, maxlag: int) -> np.ndarray:
    return sm_acf(r.dropna().to_numpy(), nlags=maxlag, fft=True)


def acf_pairwise(r: pd.Series, maxlag: int) -> np.ndarray:
    """ACF σε σειρά ΜΕ ΚΕΝΑ: για κάθε lag, συσχέτιση στα ζεύγη όπου υπάρχουν και οι δύο τιμές.
    Απαραίτητο για το L3S — το να «γεμίσουμε» τα κενά θα εισήγαγε ακριβώς τη μνήμη που μετράμε."""
    x = r.to_numpy(dtype=float)
    out = np.full(maxlag + 1, np.nan)
    out[0] = 1.0
    for k in range(1, maxlag + 1):
        a, b = x[:-k], x[k:]
        ok = np.isfinite(a) & np.isfinite(b)
        out[k] = np.corrcoef(a[ok], b[ok])[0, 1] if ok.sum() >= 30 else np.nan
    return out


def tau_efold(rho: np.ndarray) -> tuple[float, float, float]:
    """(integral time scale τ, e-folding τ_e, πρώτος μη-θετικός lag).

    τ = 1 + 2·Σρ_k ΜΕ ΑΠΟΚΟΠΗ στον πρώτο μη-θετικό lag. Αν δεν υπάρχει μέσα στο maxlag, το τ
    είναι ΑΟΡΙΣΤΟ (nan) — δεν αθροίζουμε ως το τέλος, γιατί τότε μετράμε την υπολειπόμενη
    εποχικότητα ως μνήμη (ακριβώς ο λόγος που το a4_acf `month` δίνει τ = 17,0 d ενώ η αποκοπή
    στο ελάχιστο του ACF θα έδινε ~11,3).
    τ_e = γραμμική παρεμβολή του lag όπου ρ = 1/e (όχι το πρώτο ακέραιο lag κάτω από 1/e).
    """
    pos = rho[1:]
    finite = np.isfinite(pos)
    nonpos = np.where(finite & (pos <= 0))[0]
    if nonpos.size == 0:
        tau = np.nan
        first_nonpos = np.nan
    else:
        K = int(nonpos[0])
        tau = 1 + 2 * float(np.nansum(pos[:K]))
        first_nonpos = K + 1
    e = np.exp(-1.0)
    below = np.where(finite & (pos < e))[0]
    if below.size == 0:
        tau_e = np.nan
    else:
        k = int(below[0]) + 1                       # πρώτος lag κάτω από 1/e
        r0, r1 = rho[k - 1], rho[k]
        tau_e = (k - 1) + (r0 - e) / (r0 - r1) if np.isfinite(r0) and r0 > r1 else float(k)
    return tau, tau_e, first_nonpos


# =========================================================================== 3. skill
def block_bootstrap_ss(e_pred: np.ndarray, e_ref: np.ndarray, block: int, key: tuple) -> tuple[float, float]:
    """95 % CI του MSE skill score SS = 1 − MSE_pred/MSE_ref με moving-block bootstrap.

    Το block ΠΡΕΠΕΙ να είναι ≥ h + 2τ: τα σφάλματα σε ορίζοντα h είναι αυτοσυσχετισμένα και από τη
    μνήμη της σειράς ΚΑΙ από την επικάλυψη των παραθύρων πρόβλεψης· μικρότερο block δίνει ψευδώς
    στενό CI. Τα δύο σφάλματα δειγματοληπτούνται ΜΑΖΙ (ίδια blocks) — είναι ζευγαρωτά.
    """
    g = C.rng("f3", "bootstrap_ss", *key)
    n = e_pred.size
    if n < 3 * block:
        return np.nan, np.nan
    nb = int(np.ceil(n / block))
    starts_max = n - block
    p2, r2 = e_pred ** 2, e_ref ** 2
    out = np.empty(NBOOT)
    for b in range(NBOOT):
        st = g.integers(0, starts_max + 1, size=nb)
        idx = (st[:, None] + np.arange(block)[None, :]).ravel()[:n]
        out[b] = 1.0 - p2[idx].mean() / r2[idx].mean()
    return float(np.quantile(out, 0.025)), float(np.quantile(out, 0.975))


def skill_curve(s: pd.Series, years, tau_e: float, label: str, source_class: str, product: str) -> pd.DataFrame:
    """Καμπύλη skill έναντι LOYO αρμονικής κλιματολογίας — η ΙΔΙΑ αναφορά με το a4/§5.5."""
    clim = harmonic_loyo(s, years)
    anom = s - clim
    rho1 = float(anom.dropna().autocorr(1))
    rho_all = acf_full(anom, MAXLAG)
    # Το μήκος block δένεται στο τ_e (e-folding), που ορίζεται ΠΑΝΤΑ — το integral τ του αρμονικού
    # residual είναι αόριστο (το ACF δεν περνά κάτω από 0 μέσα στο MAXLAG) και δεν κάνει για εδώ.
    block_tau = tau_e if np.isfinite(tau_e) else 30.0
    rows = []
    for h in HORIZONS:
        tgt, cl_t = s.shift(-h), clim.shift(-h)
        preds = {
            "persistence": s,
            "anomaly_persistence": cl_t + anom,
            "damped_rho1": cl_t + (rho1 ** h) * anom,
            "damped_rho_h": cl_t + (rho_all[h] if h <= MAXLAG else 0.0) * anom,
        }
        ok = tgt.notna() & cl_t.notna() & anom.notna()
        e_ref = (tgt - cl_t)[ok].to_numpy()
        block = int(np.ceil(h + 2 * block_tau))
        for name, p in preds.items():
            e = (tgt - p)[ok].to_numpy()
            ss_mae = 1 - np.abs(e).mean() / np.abs(e_ref).mean()
            ss_mse = 1 - (e ** 2).mean() / (e_ref ** 2).mean()
            lo, hi = block_bootstrap_ss(e, e_ref, block, (label, name, h))
            rows.append(dict(series=label, product=product, source_class=source_class, predictor=name,
                             horizon_d=h, n=int(ok.sum()), block_d=block,
                             mae=float(np.abs(e).mean()), mae_ref=float(np.abs(e_ref).mean()),
                             rmse=float(np.sqrt((e ** 2).mean())), rmse_ref=float(np.sqrt((e_ref ** 2).mean())),
                             ss_mae=float(ss_mae), ss_mse=float(ss_mse), ss_mse_lo=lo, ss_mse_hi=hi,
                             ar1_theory=float(np.exp(-2 * h / tau_e)) if np.isfinite(tau_e) else np.nan))
    return pd.DataFrame(rows)


def horizons_from(curve: pd.DataFrame, predictor: str) -> dict:
    """Δύο ορίζοντες, ρητά διαφορετικοί: (α) τελευταίος h όπου το CI αποκλείει το μηδέν,
    (β) τελευταίος h όπου SS ≥ 0,10 (το gate του έργου). Και οι δύο ως ΣΥΝΕΧΟΜΕΝΟΙ από h=1:
    ένα μεμονωμένο h που ξαναπερνά το κατώφλι πιο πέρα δεν είναι ορίζοντας, είναι θόρυβος."""
    d = curve[curve.predictor == predictor].sort_values("horizon_d")
    hz_all = list(d.horizon_d)

    def last_run(mask):
        """Επιστρέφει (τελευταίος h που περνά, πρώτος h που ΔΕΝ περνά) — η αληθινή διέλευση είναι
        ΑΝΑΜΕΣΑ τους. Το πλέγμα ορίζοντα είναι αραιό· ένας μόνο αριθμός θα ήταν ψευδής ακρίβεια."""
        h, nxt = None, None
        for i, (hzv, m) in enumerate(zip(hz_all, mask)):
            if not m:
                nxt = int(hzv)
                break
            h = int(hzv)
        return h, nxt
    out = {}
    for k, mask in (("h_ci_pos", (d.ss_mse_lo > 0).to_numpy()),
                    ("h_ss10", (d.ss_mse >= GATE_SS).to_numpy()),
                    ("h_ss10_ci", (d.ss_mse_lo >= GATE_SS).to_numpy())):
        out[k], out[k + "_next"] = last_run(mask)
    return out


# =========================================================================== 4. γεγονότα
def episodes(mask: pd.Series, min_gap: int = 7) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """Declustering: συνεχόμενες ημέρες = ένα επεισόδιο· δύο επεισόδια με κενό < min_gap ενώνονται
    (docs/23 §5.1 pre-registration: ≥7 ημέρες διαχωρισμό)."""
    m = mask.fillna(False).to_numpy().astype(bool)
    t = mask.index
    runs, start = [], None
    for i, v in enumerate(m):
        if v and start is None:
            start = i
        elif not v and start is not None:
            runs.append((start, i - 1)); start = None
    if start is not None:
        runs.append((start, len(m) - 1))
    merged = []
    for a, b in runs:
        if merged and (a - merged[-1][1] - 1) < min_gap:
            merged[-1] = (merged[-1][0], b)
        else:
            merged.append((a, b))
    return [(t[a], t[b]) for a, b in merged]


def event_gate(name: str, ev: list[tuple[pd.Timestamp, pd.Timestamp]], years, note: str):
    """Εφαρμόζει το ΙΔΙΟ το κατώφλι του docs/23 §5.1 σε κάθε υποψήφια κλάση label."""
    yrs = [t0.year for t0, _ in ev if years[0] <= t0.year <= years[1]]
    n = len(yrs)
    per_year = pd.Series(yrs).value_counts().reindex(range(years[0], years[1] + 1), fill_value=0)
    n_years_ok = int((per_year >= MIN_PER_YEAR).sum())
    passes = bool(n >= MIN_EPISODES and n_years_ok == len(per_year))
    add("event_count", name, n, n=n, source_class="ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ",
        note=f"{years[0]}–{years[1]}, declustered ≥7 d· {note}")
    add("events_per_year_median", name, r6(per_year.median()), source_class="ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ")
    add("events_years_with_ge3", name, n_years_ok, n=len(per_year), source_class="ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ",
        note=f"έτη με ≥{MIN_PER_YEAR} γεγονότα από {len(per_year)}")
    add("label_gate_pass", name, int(passes), source_class="ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ",
        note=f"docs/23 §5.1: n≥{MIN_EPISODES} ΚΑΙ ≥{MIN_PER_YEAR}/έτος σε ΚΑΘΕ έτος LOYO → "
             f"{'ΠΕΡΝΑ' if passes else 'ΔΕΝ ΠΕΡΝΑ'}")
    print(f"  {name:24s} n={n:4d} · διάμεσος/έτος={per_year.median():4.1f} · "
          f"έτη με ≥{MIN_PER_YEAR}: {n_years_ok}/{len(per_year)} · gate §5.1: "
          f"{'ΠΕΡΝΑ' if passes else 'ΔΕΝ ΠΕΡΝΑ'}")
    return n, n_years_ok, passes


# =========================================================================== ΤΡΕΞΙΜΟ
print("=== f3: όριο προβλεψιμότητας στον μυχό ===")
h4, h3, c4 = head_series()
mod = model_series()
print(f"L4 μυχός: {len(h4)} ημέρες {h4.index.min().date()}→{h4.index.max().date()} · "
      f"L3S έγκυρες: {int(h3.notna().sum())} ({h3.notna().mean() * 100:.1f} %) · "
      f"ΜΟΝΤΕΛΟ r04c07: {len(mod)} ημέρες")

SERIES = {
    "head_l4":   (h4,  SAT_YEARS,      "L4 UHR 1 km (ΑΝΑΛΥΣΗ)", "ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ"),
    "head_l3s":  (h3,  SAT_YEARS,      "L3S 1 km (ωμή ανάκτηση, κενά)", "ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ"),
    "cell_l4":   (c4,  SAT_YEARS,      "L4 UHR 1 km @ r04c07", "ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ"),
    "model_r04c07": (mod, C.FULL_YEARS, "MEDSEA thetao 4,2 km 1 m", "ΜΟΝΤΕΛΟ"),
}

add("series_days", "head", len(h4), product="L4 UHR 1 km", n=len(h4), source_class="ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ",
    note=f"{h4.index.min().date()}→{h4.index.max().date()} χωρίς κενά (ανάλυση)")
add("l3s_valid_frac", "head", r6(h3.notna().mean()), product="L3S 1 km", n=int(h3.notna().sum()),
    source_class="ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ",
    note="ποσοστό ημερών με πραγματική ανάκτηση ραδιομέτρου· οι υπόλοιπες στο L4 είναι παρεμβολή")

# ---------------------------------------------------------------- Q1: ACF / τ
print("\n=== Q1. ACF και integral time scale τ ===")
ACF, TAU = {}, {}
for lab, (s, yrs, prod, cls) in SERIES.items():
    for kind, r in residuals(s, yrs).items():
        rho = acf_pairwise(r, MAXLAG) if lab == "head_l3s" else acf_full(r, MAXLAG)
        tau, tau_e, fnp = tau_efold(rho)
        ACF[(lab, kind)] = rho
        TAU[(lab, kind)] = (tau, tau_e)
        nval = int(r.notna().sum())
        add("acf_lag1", lab, r6(rho[1]), baseline=kind, product=prod, n=nval, source_class=cls)
        add("acf_lag7", lab, r6(rho[7]), baseline=kind, product=prod, n=nval, source_class=cls)
        add("acf_lag30", lab, r6(rho[30]), baseline=kind, product=prod, n=nval, source_class=cls)
        add("first_nonpositive_lag_d", lab, r6(fnp), baseline=kind, product=prod, n=nval, source_class=cls,
            note="" if np.isfinite(fnp) else f"το ACF δεν περνά κάτω από 0 μέσα σε {MAXLAG} d")
        add("tau_integral_d", lab, r6(tau), baseline=kind, product=prod, n=nval, source_class=cls,
            note="1+2·Σρ με αποκοπή στον πρώτο μη-θετικό lag" if np.isfinite(tau)
                 else "ΑΟΡΙΣΤΟ — υπολειπόμενη εποχικότητα, το άθροισμα θα μετρούσε τη νέα εποχή ως μνήμη")
        add("tau_efolding_d", lab, r6(tau_e), baseline=kind, product=prod, n=nval, source_class=cls,
            note="lag όπου ρ = 1/e, γραμμική παρεμβολή")
        print(f"  {lab:14s} {kind:9s} ρ₁={rho[1]:.3f} ρ₇={rho[7]:.3f} ρ₃₀={rho[30]:+.3f} "
              f"first_nonpos={fnp if np.isfinite(fnp) else '—':>5} τ={tau:6.2f} τ_e={tau_e:6.2f}")

# ---------------------------------------------------------------- Q3: n_eff
print("\n=== Q3. n_eff ανά εκτιμώμενο μέγεθος ===")
n_days = len(h4)
def n_eff_row(lab, kind, n_valid, prod, cls):
    """ΤΡΕΙΣ εκτιμήτριες, γιατί καμία δεν είναι «η» σωστή και η διαφορά τους είναι η ειλικρίνεια:
    N/τ (integral time scale — η κανονική, όπου ορίζεται), N/(2τ_e) (πάντα ορισμένη, AR(1)-ισοδύναμη)
    και N·(1−ρ₁)/(1+ρ₁) (η κλασική AR(1), αισιόδοξη όταν το ACF έχει μακριά ουρά)."""
    tau, tau_e = TAU[(lab, kind)]
    rho1 = ACF[(lab, kind)][1]
    ne_tau = n_valid / tau if np.isfinite(tau) else np.nan
    ne_efold = n_valid / (2 * tau_e) if np.isfinite(tau_e) else np.nan
    ne_ar1 = n_valid * (1 - rho1) / (1 + rho1)
    for nm, v, why in (("n_eff_daily_mean_tau", ne_tau, "N/τ (integral time scale, με αποκοπή στον πρώτο μη-θετικό lag)"),
                       ("n_eff_daily_mean_efold", ne_efold, "N/(2τ_e) — ορίζεται πάντα, ισοδύναμη AR(1)"),
                       ("n_eff_daily_mean_ar1", ne_ar1, "N·(1−ρ₁)/(1+ρ₁) — κλασική AR(1), αισιόδοξη σε μακριά ουρά")):
        add(nm, lab, r6(v), baseline=kind, product=prod, n=n_valid, n_eff=r6(v), source_class=cls,
            note=("ΑΟΡΙΣΤΟ: το ACF δεν περνά κάτω από 0 μέσα σε 200 d" if not np.isfinite(v) else why))
    return ne_tau, ne_efold, ne_ar1


for kind in ("month", "harm", "harm_lvl"):
    a, b, c_ = n_eff_row("head_l4", kind, n_days, "L4 UHR 1 km", "ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ")
    print(f"  n_eff (ημερήσιος μέσος, {kind:9s}): N/τ={a if np.isfinite(a) else float('nan'):7.0f} · "
          f"N/2τ_e={b:7.0f} · AR(1)={c_:7.0f}   (από {n_days} ημέρες)")
add("n_eff_note", "head", "", product="L4 UHR 1 km", source_class="ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ",
    note="ΟΛΑ τα n_eff του L4 είναι ΑΝΩ ΦΡΑΓΜΑ ανεξάρτητης ΠΛΗΡΟΦΟΡΙΑΣ: το L4 είναι χωρικά "
         "υπερ-λειασμένο (S3: διασπορά διαφοράς γειτονικών pixel 0,031 vs 0,166 °C του L3S) και το "
         "72,9 % των ημερών στον μυχό δεν έχει καθόλου ανάκτηση — είναι παρεμβολή")

# n_eff για τη doy-κλιματολογία: 18 έτη × (1 ανεξάρτητη τιμή ανά ~τ ημέρες μέσα στο έτος)
tau_harm, tau_e_harm = TAU[("head_l4", "harm")]
n_years = SAT_YEARS[1] - SAT_YEARS[0] + 1
add("n_eff_doy_climatology", "head", r6(n_years), product="L4 UHR 1 km", n=n_years, n_eff=r6(n_years),
    source_class="ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ",
    note="μία τιμή ανά doy ανά έτος· γειτονικές doy δεν είναι ανεξάρτητες, άρα 18 και όχι 18×365")
add("n_eff_trend_18y", "head", r6(n_years), product="L4 UHR 1 km", n=n_years, n_eff=r6(n_years),
    source_class="ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ",
    note="S4: +0,45 °C/δεκαετία CI [0,19, 0,71]· το ημι-εύρος ±0,26 είναι συγκρίσιμο με το σήμα — "
         "18 ετήσιοι μέσοι, όχι 6.818 ημέρες")

# πραγματικές ανεξάρτητες ΠΑΡΑΤΗΡΗΣΕΙΣ (L3S), όχι ημέρες ανάλυσης
n_l3s = int(h3.notna().sum())
a, b, c_ = n_eff_row("head_l3s", "harm", n_l3s, "L3S 1 km (ωμή ανάκτηση)", "ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ")
add("n_eff_l3s_caveat", "head", "", baseline="harm", product="L3S 1 km", n=n_l3s,
    source_class="ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ",
    note="ανεξάρτητες ΠΑΡΑΤΗΡΗΣΕΙΣ (όχι ημέρες ανάλυσης)· υπό αίθριο καιρό ΜΟΝΟ — S3: οι ημέρες με "
         "L3S δεν είναι τυχαίο δείγμα (Ιαν: χωρική διαφορά −0,09 σε όλες τις ημέρες vs −0,66 στις L3S)")
print(f"  n_eff (πραγματικές ανακτήσεις L3S, harm): N/2τ_e={b:.0f} · AR(1)={c_:.0f} "
      f"από {n_l3s} ανακτήσεις / {n_days} ημέρες")

# ---------------------------------------------------------------- Q2: ορίζοντας
print("\n=== Q2. Καμπύλη skill και ορίζοντας ===")
curves = []
for lab in ("head_l4", "cell_l4", "model_r04c07"):
    s, yrs, prod, cls = SERIES[lab]
    _, tau_e = TAU[(lab, "harm")]
    cv = skill_curve(s, yrs, tau_e, lab, cls, prod)
    curves.append(cv)
    for _, r in cv.iterrows():
        add("ss_mse", lab, r6(r.ss_mse), baseline=r.predictor, product=prod, horizon_d=int(r.horizon_d),
            ci_lo=r6(r.ss_mse_lo), ci_hi=r6(r.ss_mse_hi), n=int(r.n), source_class=cls,
            note=f"αναφορά: LOYO αρμονική κλιματολογία· moving-block bootstrap block={int(r.block_d)} d")
        add("ss_mae", lab, r6(r.ss_mae), baseline=r.predictor, product=prod, horizon_d=int(r.horizon_d),
            n=int(r.n), source_class=cls, note="MAE-based (συγκρίσιμο με a4_persistence.csv / docs/23 §5.5)")
        add("mae", lab, r6(r.mae), baseline=r.predictor, product=prod, horizon_d=int(r.horizon_d),
            n=int(r.n), source_class=cls, note=f"MAE κλιματολογίας στον ίδιο ορίζοντα: {r.mae_ref:.3f}")
        if r.predictor == "damped_rho1":
            add("ar1_theory_ss_mse", lab, r6(r.ar1_theory), product=prod, horizon_d=int(r.horizon_d),
                source_class=cls, note=f"exp(−2h/τ_e) με τ_e={tau_e:.2f} d (red noise, κλειστή μορφή)")
    NOTE = {"h_ci_pos": "τελευταίος συνεχόμενος h με CI95 του SS_mse πάνω από 0",
            "h_ss10": f"τελευταίος συνεχόμενος h με SS_mse ≥ {GATE_SS} (gate docs/23 §8.2)",
            "h_ss10_ci": f"τελευταίος συνεχόμενος h με CI_lo ≥ {GATE_SS} — το αυστηρό"}
    for pred in ("persistence", "damped_rho1"):
        hz = horizons_from(cv, pred)
        for k in ("h_ci_pos", "h_ss10", "h_ss10_ci"):
            v, nxt = hz[k], hz[k + "_next"]
            extra = (f"· η αληθινή διέλευση είναι στο διάστημα ({v}, {nxt}] — το πλέγμα ορίζοντα είναι "
                     f"αραιό, ο αριθμός ΔΕΝ είναι ακριβής στην ημέρα" if v is not None and nxt is not None
                     else "· δεν βρέθηκε διέλευση μέσα στους ορίζοντες που δοκιμάστηκαν")
            wide = ("· ΠΡΟΣΟΧΗ: στο 4,2 km το CI είναι φαρδύ επειδή n = 2.769 ημέρες με block "
                    f"h+2τ_e ≈ {int(np.ceil(2 * tau_e))}+h d αφήνει λίγες δεκάδες blocks — γι' αυτό το "
                    "h_ci_pos μπορεί να βγει ΜΙΚΡΟΤΕΡΟ από το h_ss10 χωρίς αυτό να είναι σφάλμα"
                    if lab == "model_r04c07" and k == "h_ci_pos" else "")
            add(f"horizon_{k}", lab, "" if v is None else v, baseline=pred, product=prod,
                ci_hi="" if nxt is None else nxt, source_class=cls, note=NOTE[k] + " " + extra + wide)
        print(f"  {lab:14s} {pred:12s} h(CI>0)={hz['h_ci_pos']} · h(SS≥0,10)={hz['h_ss10']} "
              f"(<{hz['h_ss10_next']}) · h(CI_lo≥0,10)={hz['h_ss10_ci']}")
    # κλειστή μορφή: SS ≥ 0,10 ⇔ h ≤ 1,151·τ_e
    add("horizon_theory_ss10_d", lab, r6(1.151292546 * tau_e) if np.isfinite(tau_e) else "",
        product=prod, source_class=cls,
        note=f"κλειστή μορφή red-noise: SS_mse=exp(−2h/τ_e) ≥ 0,10 ⇔ h ≤ 1,151·τ_e (τ_e={tau_e:.2f} d)")
    add("horizon_theory_dss002_d", lab, r6(1.956011503 * tau_e) if np.isfinite(tau_e) else "",
        product=prod, source_class=cls,
        note="ίδια μορφή: ΔSS ≥ 0,02 (κατώφλι challenger, docs/23 §8.4) ⇔ h ≤ 1,956·τ_e")
curve = pd.concat(curves, ignore_index=True)

# ---------------------------------------------------------------- Q4: γεγονότα
print("\n=== Q4. Πόσα γεγονότα υπάρχουν για να μάθει κάτι ένα μοντέλο ===")
ev_file = pd.read_csv(OUT / "s4_mychos_mhw_events.csv", parse_dates=["start", "end"])
mhw = ev_file[(ev_file.site == "head") & (ev_file.method == "uhr_bridged") & (ev_file.donor == "rep_2km")]
mhw_ev = [(r.start, r.end) for _, r in mhw.iterrows()]
event_gate("mhw_onsets_head", mhw_ev, SAT_YEARS,
           "Hobday, βάση REP 1991–2020 γεφυρωμένη (donor rep_2km), pixel μυχού")
n_2024 = sum(1 for t0, _ in mhw_ev if t0.year == 2024)
add("mhw_share_of_days_2024", "mhw_onsets_head", r6(
    mhw[(mhw.start.dt.year == 2024)].duration_days.sum() /
    mhw[mhw.start.dt.year.between(*SAT_YEARS)].duration_days.sum()),
    source_class="ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ",
    note=f"ποσοστό όλων των ημερών MHW 2008–2025 που ανήκουν στο 2024 ({n_2024} γεγονότα)")

h4_18 = h4[h4.index.year.isin(range(SAT_YEARS[0], SAT_YEARS[1] + 1))]
for thr in (26, 28, 30):
    event_gate(f"exceed_{thr}C_head", episodes(h4_18 >= thr), SAT_YEARS,
               f"ημέρες L4 ≥{thr} °C, declustered· το L4 είναι ΜΙΑ ημερήσια τιμή ανάλυσης, όχι απογευματινή κορυφή")
anom_h = (h4 - harmonic_fit(h4, SAT_YEARS))
YR18 = range(SAT_YEARS[0], SAT_YEARS[1] + 1)   # 2008…2025 — ΤΑ ΙΔΙΑ έτη με τα h4_18/event_gate
p05 = float(anom_h[anom_h.index.year.isin(YR18)].quantile(0.05))
event_gate("cold_intrusions_head", episodes(anom_h.loc[h4_18.index] < p05), SAT_YEARS,
           f"ανωμαλία < P05 = {p05:.2f} °C (αρμονικό baseline)")
add("cold_intrusion_p05_C", "cold_intrusions_head", r6(p05), baseline="harm", product="L4 UHR 1 km",
    n=int(len(h4_18)), source_class="ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ",
    note="κατώφλι ορισμού ψυχρής εισβολής, από τα ΙΔΙΑ 18 έτη που μετρώνται τα επεισόδια")

# ---------------------------------------------------------------- Q2b: αξίζει κάτι πιο σύνθετο;
# Το damped_rho_h είναι damped persistence με ΤΕΛΕΙΑ βαθμονόμηση απόσβεσης ανά ορίζοντα (ρ_h από το
# ίδιο το ACF, in-sample — δηλαδή ΑΙΣΙΟΔΟΞΟ όριο). Αν ούτε αυτό δεν νικά το χοντρικό ρ₁ʰ κατά το
# ΔSS ≥ 0,02 που απαιτεί το ίδιο το docs/23 §8.4 από κάθε challenger, τότε κανένα πιο σύνθετο
# μοντέλο δεν έχει περιθώριο να το νικήσει σε αυτούς τους ορίζοντες.
for lab in ("head_l4", "cell_l4", "model_r04c07"):
    d = curve[curve.series == lab]
    a = d[d.predictor == "damped_rho1"].set_index("horizon_d").ss_mse
    b = d[d.predictor == "damped_rho_h"].set_index("horizon_d").ss_mse
    dss = (b - a)
    inrange = dss[dss.index <= 30]
    add("delta_ss_optimal_damping_max30d", lab, r6(inrange.max()), baseline="damped_rho_h − damped_rho1",
        product=SERIES[lab][2], source_class=SERIES[lab][3],
        note="μέγιστο ΔSS_mse σε ορίζοντες ≤30 d από ΤΕΛΕΙΑ (in-sample) απόσβεση ανά ορίζοντα αντί "
             f"για ρ₁ʰ· το gate challenger του docs/23 §8.4 είναι ΔSS ≥ 0,02 → "
             f"{'ΤΟ ΠΕΡΝΑ' if inrange.max() >= 0.02 else 'ΔΕΝ ΤΟ ΠΕΡΝΑ — δεν υπάρχει περιθώριο για πιο σύνθετο μοντέλο'}")

add("model_skill_at_zero_lead", "head", 0.476, product="MEDSEA thetao vs L3S μυχού", n=832,
    source_class="ΜΟΝΤΕΛΟ vs ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ",
    note="S3 (s3_skill.csv, common_days): η ΣΗΜΕΡΙΝΗ τιμή του μοντέλου στο r04c07 εξηγεί την ανωμαλία "
         "του μυχού με RMSE 0,676 έναντι 1,290 μηδενικής δεξιότητας — skill 0,476 σε ΜΗΔΕΝΙΚΟ lead. "
         "Ό,τι ορίζοντας κι αν βρεθεί, ξεκινά από εδώ: το μοντέλο δεν ξέρει σήμερα τι κάνει ο μυχός")

# ---------------------------------------------------------------- Q6: πού έχει αξία η πρόβλεψη
ROLE = [
    ("ΑΞΙΑ", "cold-start μ(t) του C2 στο ΣΩΣΤΟ σημείο",
     "Το C2 σήμερα ξεκινά με T1 την ημέρα 3 και T2 την ημέρα 14 (docs/23 §2/§4.1) — δηλαδή οι δύο "
     "πρώτες εβδομάδες του κόμβου δεν έχουν baseline. Το seeding (§4.4, σήμερα ASSUMED) θα το έπαιρνε "
     "από proxy 19,5 km. Ο δορυφόρος 1 km δίνει doy-κλιματολογία ΣΤΑ 409 m: 18 έτη, εύρος 16,18 °C, "
     "μέγιστο 04/08, ελάχιστο 18/02 (S4). Αυτό είναι το μόνο πράγμα που ΜΟΝΟ ο δορυφόρος μπορεί να κάνει.",
     "ΦΡΕΝΟ: το seed κουβαλάει τον όρο ΜΕΘΟΔΟΥ των 0,72 °C (S3) — skin vs 1 m + σφάλμα προϊόντος. "
     "Μπαίνει ως ΑΡΧΙΚΗ ΤΙΜΗ που ξαναγίνεται fit μόλις υπάρχουν δεδομένα κόμβου, ΠΟΤΕ ως το baseline "
     "εναντίον του οποίου πυροδοτεί alert."),
    ("ΑΞΙΑ", "«αναμενόμενη τιμή» ως baseline για να ΞΕΧΩΡΙΣΕΙ η ανωμαλία",
     "Η κλιματολογία στον μυχό δίνει MAE 0,82 °C. Ένας damped-persistence 1 ημέρας δίνει 0,30 °C. "
     "Άρα μια απόκλιση 1 °C από την «αναμενόμενη τιμή» είναι θόρυβος ως προς την κλιματολογία αλλά "
     "3σ ως προς το τι ξέρουμε χθες — αυτή η διάκριση είναι όλο το νόημα του C3.",
     "ΦΡΕΝΟ: το σ που θα προκύψει από ΜΙΑ ημερήσια τιμή ανάλυσης ΔΕΝ είναι το σ ενός 15λεπτου αισθητήρα. "
     "Το seeded σ του C3 είναι λάθος κλίμακα εξ ορισμού — υποψήφιο, όχι τιμή."),
    ("ΑΞΙΑ", "όριο για το τι επιτρέπεται να υποσχεθεί το έργο",
     "Ο ορίζοντας SS ≥ 0,10 στον μυχό είναι 18 ημέρες (CI: 10). Κάθε στοιχείο C13/BR που ζητά "
     "μεγαλύτερο ορίζοντα ξέρει από πριν ότι δεν έχει τι να νικήσει.",
     "ΦΡΕΝΟ: ο αριθμός είναι για ΘΕΡΜΟΚΡΑΣΙΑ ΕΠΙΦΑΝΕΙΑΣ. Δεν μεταφέρεται σε turbidity, chl ή DO."),
    ("ΔΙΑΚΟΣΜΗΣΗ", "δημόσια πρόγνωση / «θα έχει X °C»",
     "Απαγορευμένο ήδη: docs/21:1716 «η λέξη προβλέπουμε απαγορεύεται». Επιπλέον δεν έχει αποδέκτη — "
     "κανείς δεν σχεδιάζει τίποτα με το SST του μυχού σε 3 ημέρες.",
     "—"),
    ("ΔΙΑΚΟΣΜΗΣΗ", "πρόγνωση 1 ημέρας",
     "Η damped persistence δίνει ήδη 0,30 °C MAE στον μυχό χωρίς κανένα μοντέλο. Δεν υπάρχει τίποτα "
     "να νικηθεί και κανένα αίτημα να καλυφθεί.", "—"),
    ("ΔΙΑΚΟΣΜΗΣΗ", "πρόγνωση θαλάσσιου καύσωνα / bloom",
     "Καμία κλάση γεγονότων δεν περνά το προ-δηλωμένο κατώφλι εκπαίδευσης του ίδιου του έργου "
     "(docs/23 §5.1: ≥30 declustered ΚΑΙ ≥3 σε κάθε έτος LOYO) — βλ. γραμμές label_gate_pass.", "—"),
    ("ΔΙΑΚΟΣΜΗΣΗ", "οτιδήποτε πέρα από τον ορίζοντα SS ≥ 0,10",
     "Πέρα από ~18 ημέρες (μυχός) η κλιματολογία είναι εξίσου καλή με ό,τι κι αν χτιστεί. Ένα μοντέλο "
     "εκεί δεν είναι λάθος — είναι απλώς η κλιματολογία με περισσότερο κώδικα.", "—"),
]
for kind, what, why, brake in ROLE:
    add("role_of_prediction", what, kind, source_class="—", note=f"{why} | {brake}")

# ---------------------------------------------------------------- Q5: το μη προβλέψιμο
NOT_PREDICTABLE = [
    ("θολότητα στον μυχό", "ΔΕΝ ΥΠΑΡΧΕΙ ΚΑΝ ΜΕΤΑΒΛΗΤΗ: το MEDSEA reanalysis δεν έχει turbidity. "
     "Κανένα από τα τρία δορυφορικά προϊόντα SST δεν τη μετράει. Δεν υπάρχει σειρά να μάθει μοντέλο.",
     "αισθητήρας κόμβου/σημαδούρας (docs/23 §5.2, C13 variant α — nowcast 6/12/24 h από ΔΙΚΑ ΤΟΥ features)"),
    ("χλωροφύλλη / bloom στον μυχό", "ΔΙΠΛΟ ΦΡΑΓΜΑ. (α) Ο μυχός είναι mask στεριάς στο 4,2 km — δεν "
     "υπάρχει chl μοντέλου στον μυχό, μόνο 19,5 km μακριά. (β) Η ημερήσια chl του MEDSEA έχει "
     "εβδομαδιαίο τεχνούργημα αφομοίωσης (ACF lag3 −0,11, lag7 +0,64 — docs/24 S7) — απαγορευμένη ως "
     "feature, label ή κατώφλι σε ημερήσιο βήμα (docs/23 §5.5 data hazard).",
     "fluorescence σημαδούρας ΠΚΜ (≥30 declustered episodes, docs/23 §5.1) ή OLCI match-up (P1.11)"),
    ("μικροβιολογία / κολοβακτηρίδια", "ΚΑΜΙΑ ΠΗΓΗ. Δεν υπάρχει σειρά μικροβιολογίας πουθενά στο repo, "
     "ούτε proxy που να έχει επικυρωθεί εδώ. Και ακόμη κι αν υπήρχε, ο κανόνας 2 του docs/24 απαγορεύει "
     "κάθε δήλωση για κολύμβηση/υγεία — άρα το συμπέρασμα θα ήταν αδημοσίευτο ούτως ή άλλως.",
     "τίποτα από τα σημερινά δεδομένα· θα χρειαζόταν εργαστηριακή σειρά τρίτου με γνωστό πρωτόκολλο"),
    ("ρύπανση / βαρέα μέταλλα", "n = 21 δειγματοληψίες σε 10 έτη, με όριο ανίχνευσης που αλλάζει "
     "10–200× μεταξύ δειγματοληψιών (docs/24 S2/S3) και station_id που δεν είναι ταυτότητα σημείου (S5). "
     "Η σειρά δεν συγκρίνεται ούτε με τον εαυτό της μεταξύ ετών — πολύ λιγότερο εκπαιδεύει μοντέλο.",
     "σταθερό DL και σταθερή ταυτότητα σταθμού· δεν εξαρτάται από εμάς"),
    ("υποξία βυθού", "Ο σχεδιασμός μετράει ΕΠΙΦΑΝΕΙΑ (sonde επιφανείας, δορυφόρος skin). Η υποξία "
     "συμβαίνει στον πυθμένα. Το DO του ΟΛΘ δεν συμφωνεί με το μοντέλο ούτε σε πρόσημο ανά εποχή και "
     "άλλαξε μέθοδο το 2023 (FINDINGS_a3 §8) — δεν χρησιμεύει ούτε ως label (docs/23 §5.3).",
     "αισθητήρας βυθού — εκτός σημερινού BOM"),
    ("ημερήσιος κύκλος / απογευματινή κορυφή στον μυχό", "Το L4 είναι ΜΙΑ ημερήσια τιμή ανάλυσης. Όλα τα "
     "πλήθη ημερών ≥26/28/30 °C του S4 είναι ΚΑΤΩ ΟΡΙΟ. Τίποτα ωριαίο δεν βγαίνει από αυτά τα δεδομένα.",
     "ο κόμβος (15΄ ή ωριαίο) — ο ημερήσιος κύκλος T κορυφώνει ~15:00 τοπική (docs/23 P1.1)"),
    # `friver`: ΕΠΟΧΙΚΟ ΠΛΑΙΣΙΟ ΜΟΝΤΕΛΟΥ — ΟΧΙ παρατηρούμενη παροχή. Ανακατασκευάζεται από τη δική του
    # κλιματολογία ημέρας-του-έτους με R² = 0,99990· τα «γεγονότα» είναι 15–17 Απριλίου κάθε
    # έτους. Ως δυναμικός predictor ισοδυναμεί με dummy μήνα (`24` §2.92).
    ("επεισόδιο ποταμού / πλημμύρα", "Το friver του reanalysis είναι ΗΜΕΡΟΛΟΓΙΟ, όχι μέτρηση (docs/24 S8): "
     "σχεδόν ίδιος ετήσιος κύκλος κάθε χρόνο, χωρίς πλημμύρες, ξηρασίες ή φράγματα. Δεν μπορεί να πει "
     "τίποτα για συγκεκριμένο επεισόδιο, άρα ούτε να το προβλέψει.",
     "μετρητές παροχής ανάντη (docs/22 ανοιχτό #7 / M-13) ή βροχή Open-Meteo ως proxy με ρητή επιφύλαξη"),
    ("θαλάσσιος καύσωνας ως ΠΡΟΓΝΩΣΗ", "Η επιλογή της 30ετούς βάσης κυριαρχεί στην αβεβαιότητα (S4: "
     "47,6 ημέρες/έτος με γεφυρωμένη βάση vs 23,5 με in-sample — διαφορά ~24 ημέρες). Τα MHW onsets που "
     "μετρήθηκαν εδώ δεν φτάνουν το προ-δηλωμένο κατώφλι εκπαίδευσης του §5.1, και το 2024 κυριαρχεί.",
     "τίποτα τοπικό· η πρόγνωση MHW είναι δουλειά επιχειρησιακού κέντρου, όχι αυτού του έργου"),
    ("τάση θέρμανσης στον μυχό από τα 18 έτη του 1 km", "Τα δύο προϊόντα διαφωνούν στο αν είναι καν "
     "ανιχνεύσιμη (UHR +0,45 [0,19, 0,71] vs REP +0,32 [−0,01, 0,64] στο ίδιο παράθυρο — S4). Το n_eff "
     "είναι 18 ετήσιοι μέσοι, όχι 6.818 ημέρες.",
     "η 44ετία του REP δίνει +0,37 [0,28, 0,47] — αυτός είναι ο αριθμός που λέγεται, στη ΓΕΙΤΟΝΙΑ του μυχού"),
]
for what, why, unlock in NOT_PREDICTABLE:
    add("not_predictable", what, "", source_class="—", note=f"ΛΟΓΟΣ: {why} | ΤΙ ΤΟ ΞΕΚΛΕΙΔΩΝΕΙ: {unlock}")

# ---------------------------------------------------------------- έξοδος
df = pd.DataFrame(ROWS)
df = df[["metric", "scope", "baseline", "product", "horizon_d", "value", "ci_lo", "ci_hi",
         "n", "n_eff", "source_class", "note"]]
path = OUT / f"{PREFIX}_predictability.csv"
df.to_csv(path, index=False, lineterminator="\n")
print(f"\n→ {path} ({len(df)} γραμμές)")

# ---------------------------------------------------------------- σχήμα
fig, axes = plt.subplots(1, 2, figsize=(11, 4.0))
ax = axes[0]
lags = np.arange(MAXLAG + 1)
for lab, col, ls in (("head_l4", COL["head"], "-"), ("cell_l4", COL["cell"], "-"),
                     ("model_r04c07", COL["model"], "--")):
    ax.plot(lags, ACF[(lab, "harm")], color=col, linewidth=1.7, linestyle=ls, label={
        "head_l4": "μυχός — L4 1 km (ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ)",
        "cell_l4": "r04c07 — L4 1 km (ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ)",
        "model_r04c07": "r04c07 — thetao MEDSEA (ΜΟΝΤΕΛΟ)"}[lab])
ax.plot(lags, ACF[("head_l3s", "harm")], color=COL["head"], linewidth=1.0, linestyle=":",
        label="μυχός — L3S ωμή ανάκτηση (pairwise, κενά)")
ax.axhline(np.exp(-1), color=COL["thr"], linewidth=0.8, linestyle="--")
ax.text(MAXLAG * 0.62, np.exp(-1) + 0.02, "1/e", fontsize=7, color=COL["thr"])
ax.axhline(0, color=COL["thr"], linewidth=0.8)
ax.set_xlabel("lag (ημέρες)"); ax.set_ylabel("ACF ανωμαλίας (αρμονικό baseline)")
ax.set_title("Μνήμη της ανωμαλίας SST — πόσο κρατάει η σημερινή πληροφορία")
ax.legend(loc="upper right")

ax = axes[1]
for lab, col, ls in (("head_l4", COL["head"], "-"), ("model_r04c07", COL["model"], "--")):
    d = curve[(curve.series == lab) & (curve.predictor == "damped_rho1")].sort_values("horizon_d")
    ax.plot(d.horizon_d, d.ss_mse, color=col, linewidth=1.8, linestyle=ls, marker="o", markersize=3,
            label={"head_l4": "μυχός L4: κλιματολογία + ρ₁ʰ·ανωμαλία",
                   "model_r04c07": "ΜΟΝΤΕΛΟ r04c07: ίδιο"}[lab])
    ax.fill_between(d.horizon_d, d.ss_mse_lo, d.ss_mse_hi, color=col, alpha=0.15, linewidth=0)
    ax.plot(d.horizon_d, d.ar1_theory, color=col, linewidth=0.9, linestyle=":",
            label="exp(−2h/τ_e) (red noise)" if lab == "head_l4" else None)
d = curve[(curve.series == "head_l4") & (curve.predictor == "persistence")].sort_values("horizon_d")
ax.plot(d.horizon_d, d.ss_mse, color=COL["cell"], linewidth=1.2, marker="s", markersize=2.5,
        label="μυχός L4: σκέτο persistence")
ax.axhline(GATE_SS, color=COL["thr"], linewidth=0.9, linestyle="--")
ax.text(41, GATE_SS + 0.03, "gate SS = 0,10 (docs/23 §8.2)", fontsize=7, color=COL["thr"])
ax.axhline(0, color=COL["thr"], linewidth=0.8)
ax.set_ylim(-0.6, 1.0); ax.set_xlabel("ορίζοντας h (ημέρες)")
ax.set_ylabel("MSE skill έναντι LOYO αρμονικής κλιματολογίας")
ax.set_title("Πέρα από ποιον ορίζοντα δεν νικιέται η κλιματολογία")
ax.legend(loc="upper right")
fig.suptitle("Όριο προβλεψιμότητας στον μυχό — ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ (L4 = ανάλυση/παρεμβολή, skin, όχι 1 m) "
             "vs ΜΟΝΤΕΛΟ", fontsize=9.5)
fig.tight_layout()
fig.savefig(FIG / f"{PREFIX}_predictability.png", bbox_inches="tight")
plt.close(fig)
print(f"→ {FIG / (PREFIX + '_predictability.png')}")
