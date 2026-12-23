#!/usr/bin/env python3
"""
forecast.py — F2: μαθαίνει κάτι ένα μοντέλο για το SST ΤΟΥ ΜΥΧΟΥ, ή αρκεί η εμμονή;

ΓΙΑΤΙ ΥΠΑΡΧΕΙ. Το `learn_sst.py` (F1/M2) απάντησε το ίδιο ερώτημα πάνω σε σειρά **ΜΟΝΤΕΛΟΥ**
(reanalysis r04c07, 19,5 km μακριά από τον μυχό) — μεθοδολογικό τεστ, όχι πρόγνωση τόπου. Εδώ ο
στόχος είναι **ΠΑΡΑΤΗΡΗΣΗ**: η δορυφορική τιμή L3S (skin, ~10 µm) στο pixel r37c52
(40,6125 N / 22,9375 E), **409 m** από τη Νέα Παραλία — το κοντινότερο πράγμα σε μέτρηση που
υπάρχει για τον μυχό. Ό,τι βγει εδώ αφορά ΤΟΠΟ, όχι μέθοδο.

ΤΙ ΠΡΟΒΛΕΠΕΤΑΙ ΚΑΙ ΠΩΣ ΒΑΘΜΟΛΟΓΕΙΤΑΙ (το πιο σημαντικό μέρος του αρχείου):
  • **Αλήθεια = L3S skin** στο r37c52. Βαθμολόγηση **ΜΟΝΟ στις ημέρες που υπάρχει πραγματική
    παρατήρηση ραδιομέτρου** (27,1 % των ημερών 2008–2026, 48,2 % στο 2022+ — S1). Ποτέ σε
    ημέρα που η «τιμή» είναι παρεμβολή του L4.
  • Ορίζοντες +1, +3, +7, +14 ημέρες (ίδιοι με το F1).
  • **Η πληροφορία της ημέρας έκδοσης t είναι ΙΔΙΑ για όλους**: L3S ≤ t (με κενά), L4 ≤ t
    (συνεχές, ΠΑΡΕΜΒΟΛΗ), MEDSEA ≤ t. Αν τα baselines έβλεπαν μόνο μπαγιάτικο L3S και το
    μοντέλο φρέσκο L4 κάθε μέρα, θα «κέρδιζε» από πρόσβαση σε δεδομένα, όχι από μάθηση.
    Γι' αυτό τα baselines είναι σε **τρεις βαθμίδες** και το skill μετριέται πάντα ως προς το
    ΚΑΛΥΤΕΡΟ όλων:
        βαθμίδα 1 (μόνο L3S) : clim · persistence · anomaly-persistence · damped
        βαθμίδα 2 (+ L4)     : L4 ωμό · clim_L3S(t+h) + ανωμαλία L4(t) · ίδιο με απόσβεση
        βαθμίδα 3            : ridge · HistGradientBoosting · AR(p) · HGB εκπαιδευμένο στο L4
    Το κενό 1→2 λέει «πόσο αξίζουν τα δεδομένα», το 2→3 «πόσο αξίζει το μοντέλο».

ΤΙΜΙΟΤΗΤΑ ΤΗΣ ΑΞΙΟΛΟΓΗΣΗΣ — τα πέντε που συνήθως σπάνε σε σειρά ΜΕ ΚΕΝΑ:
  1. **Walk-forward ανά έτος** (2013→2026), εκπαίδευση μόνο σε ό,τι προηγείται. Ποτέ k-fold.
  2. **Purge gap = 2·τ** με το τ υπολογισμένο εδώ — και με **time-aware ACF**. Το
     `integral_time_scale` του `learn_sst.py` κάνει `dropna()` πριν την ACF: σε συνεχή σειρά
     σωστό, σε σειρά 27 % κάλυψης το «lag k» γίνεται k ΠΑΡΑΤΗΡΗΣΕΙΣ ≈ 3,7k ημέρες, το τ βγαίνει
     πολύ μικρό και το gap πολύ κοντό. Εδώ κάθε lag μετριέται σε ΗΜΕΡΕΣ, σε ζεύγη (t, t+k) όπου
     υπάρχουν και τα δύο. Ως gap παίρνεται το **μεγαλύτερο** από τ(L3S) και τ(L4).
  3. **Ίδιο σύνολο ζευγών (t → t+h) για κάθε μοντέλο.** Χτίζεται μία φορά ανά fold· κανένα
     μοντέλο δεν βαθμολογείται σε ημέρες που άλλο δεν έχει.
  4. **Alignment assert**: η anomaly-persistence περνά και από τον δρόμο των μοντέλων· αν δεν
     δώσει το ίδιο MAE, το script σταματά (στο F1 αυτό έπιασε ψεύτικο +52 %).
  5. **Ζευγαρωτή σύγκριση ανά έτος** (sign test + bootstrap CI) ΚΑΙ **ισοβαρής ανά μήνα**: η
     κάλυψη L3S είναι 10,7 % τον Ιανουάριο και 51,1 % τον Αύγουστο (S1), άρα ο σκέτος
     σταθμισμένος μέσος είναι καλοκαιρινός αριθμός· γράφεται και έτσι και ισοβαρώς.

ΤΙ ΔΕΝ ΕΙΝΑΙ ΑΥΤΟ — καβεάτ που ΠΡΕΠΕΙ να ταξιδεύουν με κάθε αριθμό:
  • Το L4 και το MEDSEA **δεν είναι διαθέσιμα επιχειρησιακά την ημέρα t** (ανάλυση/reanalysis
    με καθυστέρηση). Οι επιδόσεις εδώ είναι **άνω όριο** για ό,τι θα έκανε ένα NRT σύστημα.
  • Το MEDSEA είναι, κατά το S2, **μερικώς εξαρτημένο** από το ίδιο δορυφορικό SST — δεν είναι
    ανεξάρτητος covariate.
  • Το παράθυρο OI του L4 δεν φαίνεται στο CSV, άρα το L4(t) μπορεί να «έχει δει» παρατηρήσεις
    του t+1. Δεν το ισχυριζόμαστε, το **μετράμε**: όλο το walk-forward ξανατρέχει με τα L4
    features καθυστερημένα κατά 1 ημέρα (`f2_leak_sensitivity.csv`).
  • Το L3S skin ΔΕΝ είναι το 1 m ούτε in-situ. Δεν υπάρχει καμία in-situ σειρά στον μυχό.

ΤΡΕΞΙΜΟ:  tools/copernicus/.venv/bin/python tools/model/forecast.py
ΕΞΟΔΟΙ:   data/derived/patterns/f2_forecast_skill.csv     — μία γραμμή ανά (ορίζοντα, μοντέλο) + gate
          data/derived/patterns/f2_forecast_by_year.csv   — τα ωμά ανά έτος (η βάση του sign test)
          data/derived/patterns/f2_feature_importance.csv — permutation importance
          data/derived/patterns/f2_walkforward_diag.csv   — τ, purge gap, n_train, n_eff ανά fold
          data/derived/patterns/f2_leak_sensitivity.csv   — ίδιο πείραμα με L4 lag = 1 ημέρα
          data/derived/patterns/f2_ablation.csv          — ridge χωρίς MEDSEA / χωρίς L4
          docs/assets/patterns/f2_skill.png, f2_importance.png
Idempotent: δύο τρεξίματα δίνουν ίδια αρχεία (καμία τυχαιότητα εκτός C.rng).
"""
from __future__ import annotations

import sys
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "analysis"))
import common as C  # noqa: E402
import sat  # noqa: E402  — ο loader του S1· join πάντα σε (grid, pixel_id)
import a7_longterm as A7  # noqa: E402  — η ενωμένη σειρά ΜΟΝΤΕΛΟΥ 1987→2026

warnings.filterwarnings("ignore", category=RuntimeWarning)
warnings.filterwarnings("ignore", category=UserWarning)

OUT = C.OUT_DIR
FIG = C.FIG_DIR

POINT = "mychos"                 # 40,616 N / 22,936 E — Νέα Παραλία
MODEL_CELL = "inner_nearest"     # r04c07, το κοντινότερο υγρό κελί του MEDSEA (19,5 km)
HORIZONS = (1, 3, 7, 14)
FIRST_TEST_YEAR = 2013           # τα πρώτα 5 έτη μένουν πάντα αρχικό train
CLIM_WINDOW = 7                  # ±7 ημέρες γύρω από το doy (πιο φαρδύ από το F1: 27 % κάλυψη)
DECAY_D = 7.0                    # σταθερά απόσβεσης για το feature της «ηλικίας» παρατήρησης
MIN_TRAIN_ROWS = 250
MIN_EVAL_PAIRS = 20
N_BOOT = 2000

# Κατώφλι υλικότητας — ίδιο με το F1/M2. Το έργο δηλώνει MIN_SIGMA_TEMP = 0,15 °C
# (config/indices.yaml), «πάνω από το ±0,1 °C του PT-1000». Βελτίωση MAE μικρότερη από την
# ακρίβεια του αισθητήρα δεν αλλάζει καμία απόφαση, όσο «σημαντική» κι αν είναι.
SENSOR_ACCURACY_C = 0.10

BASELINES_T1 = ["clim", "pers_l3s", "anom_pers_l3s", "damped_l3s"]
BASELINES_T2 = ["pers_l4_raw", "anom_pers_l4", "damped_l4"]
BASELINES = BASELINES_T1 + BASELINES_T2
LEARNED = ["ridge", "hgb", "ar_l4", "hgb_l4tgt"]
# ΔΕΝ είναι πρόβλεψη και ΔΕΝ μπαίνει στο gate: η ανάλυση L4 της ΙΔΙΑΣ ΗΜΕΡΑΣ με τον στόχο.
# Χρησιμοποιεί το μέλλον (για h ≥ 1) — υπάρχει μόνο ως ΔΑΠΕΔΟ: όσο καλά «προβλέπει» κανείς την
# παρατήρηση L3S ξέροντας ήδη την ανάλυση της ίδιας ημέρας. Ό,τι απομένει από κάτω δεν είναι
# προβλεψιμότητα, είναι θόρυβος ραδιομέτρου + διαφορά skin/ανάλυσης (S2 §3).
REFERENCES = ["nowcast_l4"]

FEATURES = [
    # ---- L4 (συνεχές, ΠΑΡΕΜΒΟΛΗ) — η κατάσταση της θάλασσας όπως τη βλέπει η ανάλυση
    "l4_anom", "l4_anom_lag1", "l4_anom_lag2", "l4_anom_lag3", "l4_anom_lag7",
    "l4_anom_lag14", "l4_anom_lag30", "l4_mean7", "l4_mean30", "l4_d1", "l4_d7", "l4_sd30",
    # ---- L3S (ΠΑΡΑΤΗΡΗΣΗ, με κενά) — τι είδε τελευταία φορά το ραδιόμετρο και πόσο παλιό είναι
    "l3s_anom_last", "l3s_age", "l3s_anom_decay", "l3s_n14", "l3s_anom_mean14",
    "l4_minus_l3s_last",
    # ---- ΜΟΝΤΕΛΟ (MEDSEA r04c07) — δυναμική που ο δορυφόρος δεν βλέπει (βλ. καβεάτ)
    "model_anom", "model_d7",
    # ---- εποχή
    "sin1", "cos1", "sin2", "cos2", "clim_slope",
]
L4_FEATURES = [f for f in FEATURES if f.startswith("l4_") and f != "l4_minus_l3s_last"]


# ═══════════════════════════════════════════════════════════════════ δεδομένα
def head_series() -> pd.DataFrame:
    """Οι τρεις σειρές του μυχού σε κοινό πλήρη ημερήσιο άξονα: L3S skin, L4, ΜΟΝΤΕΛΟ.

    Το L3S και το L4 μοιράζονται πλέγμα (g1km) — ελέγχεται ρητά ότι είναι το ΙΔΙΟ pixel, γιατί
    το «υγρό» ορίζεται αλλιώς στα δύο προϊόντα (S1) και μια σιωπηλή διαφορά pixel θα έκανε τη
    σύγκριση ανούσια.
    """
    p3, p4 = sat.point(POINT, "l3s"), sat.point(POINT, "l4")
    if p3["pixel_id"] != p4["pixel_id"] or p3["grid"] != p4["grid"]:
        raise ValueError(f"διαφορετικό pixel μυχού: l3s={p3['pixel_id']} l4={p4['pixel_id']}")
    l3 = sat.series(POINT, "l3s").set_index("time")
    l4 = sat.series(POINT, "l4").set_index("time")
    d = pd.DataFrame(index=l4.index)
    d["l3s"] = l3["sst_c"]              # ΠΑΡΑΤΗΡΗΣΗ (skin) — η αλήθεια
    d["l3s_adj"] = l3["sst_adj_c"]      # bulk-like διόρθωση (χειμερινή, S2 §3.2) — μόνο έλεγχος
    d["l4"] = l4["sst_c"]               # ΑΝΑΛΥΣΗ (παρεμβολή)

    long = A7.load_long("thetao")
    cid = C.CELLS[MODEL_CELL]["cell_id"]
    m = (long[long.cell_id == cid].set_index("time")["thetao"].sort_index().asfreq("D"))
    d["model"] = m.reindex(d.index)     # τελειώνει 2026-07-31 → NaN στον Αύγ 2026 (φιλτράρεται)

    if d["l4"].isna().mean() > 0.001:
        raise ValueError(f"το L4 δεν είναι συνεχές ({100 * d['l4'].isna().mean():.2f} % κενά)")
    meta = dict(pixel_id=p3["pixel_id"], lat=p3["lat"], lon=p3["lon"], dist_m=p3["dist_m"],
                n_l3s=int(d["l3s"].notna().sum()), n_days=len(d))
    return d, meta


def as_doy(index: pd.DatetimeIndex) -> np.ndarray:
    """29 Φεβ → 59, ώστε η κλιματολογία να έχει σταθερό μήκος και να μην ολισθαίνει."""
    return np.where((index.month == 2) & (index.day == 29), 59, index.dayofyear)


def doy_climatology(s: pd.Series, window: int = CLIM_WINDOW) -> pd.Series:
    """Κλιματολογία ανά day-of-year, ΜΟΝΟ από το κομμάτι `s` που δίνεται (πάντα το train).

    Αν έμπαινε ολόκληρη η σειρά, η κλιματολογία θα περιείχε το μέλλον — η κλασική διαρροή σε
    εποχικά δεδομένα. Το παράθυρο είναι ±7 (όχι ±5 του F1) επειδή το L3S έχει 27 % κάλυψη:
    με ±5 κάποιες ημέρες του χειμώνα έχουν <5 τιμές σε 5 έτη.
    """
    v = s.dropna()
    doy = as_doy(v.index)
    by = pd.Series(v.to_numpy(), index=doy).groupby(level=0).mean()
    cnt = pd.Series(1.0, index=doy).groupby(level=0).sum()
    full = pd.Series(index=np.arange(1, 367), dtype=float)
    for d in full.index:
        idx = [((d - 1 + off) % 366) + 1 for off in range(-window, window + 1)]
        w = cnt.reindex(idx).fillna(0.0)
        vals = (by.reindex(idx) * w).sum()
        full[d] = vals / w.sum() if w.sum() > 0 else np.nan
    return full.interpolate().bfill().ffill()


# ═══════════════════════════════════════════════════════════════════ τ, ρ (time-aware)
def acf_time_aware(resid: pd.Series, max_lag: int = 90) -> np.ndarray:
    """ACF σε ΗΜΕΡΕΣ πάνω σε σειρά με κενά: ζεύγη (t, t+k) όπου υπάρχουν και τα δύο.

    Το `dropna()` πριν την ACF (όπως στο `learn_sst.py`, σωστό εκεί γιατί η σειρά είναι συνεχής)
    θα μετρούσε εδώ lag σε ΠΑΡΑΤΗΡΗΣΕΙΣ, όχι ημέρες, και θα υποτιμούσε το τ ~3,7×.
    """
    x = resid.reindex(pd.date_range(resid.index.min(), resid.index.max(), freq="D")).to_numpy()
    ok = np.isfinite(x)
    mu = np.nanmean(x)
    xc = np.where(ok, x - mu, np.nan)
    var = np.nanmean(xc[ok] ** 2)
    out = np.full(max_lag + 1, np.nan)
    out[0] = 1.0
    for k in range(1, max_lag + 1):
        a, b = xc[:-k], xc[k:]
        m = np.isfinite(a) & np.isfinite(b)
        if m.sum() >= 30:
            out[k] = float(np.mean(a[m] * b[m]) / var)
    return out


def integral_time_scale(resid: pd.Series, max_lag: int = 90) -> float:
    """τ = 1 + 2·Σ ρ(k) μέχρι το πρώτο μη θετικό ρ (Emery & Thomson), σε ΗΜΕΡΕΣ."""
    r = acf_time_aware(resid, max_lag)
    tot = 0.0
    for k in range(1, max_lag + 1):
        if not np.isfinite(r[k]) or r[k] <= 0:
            break
        tot += r[k]
    return 1.0 + 2.0 * tot


def rho1_time_aware(resid: pd.Series) -> float:
    r = acf_time_aware(resid, 1)[1]
    return float(np.clip(r, 0.0, 0.999)) if np.isfinite(r) else 0.9


# ═══════════════════════════════════════════════════════════════════ features
def build_frame(d: pd.DataFrame, clim: dict[str, pd.Series], l4_lag: int) -> pd.DataFrame:
    """Όλα τα features της ημέρας έκδοσης t. Καμία στήλη δεν κοιτάζει μπροστά από το t.

    `l4_lag` > 0 = τα L4 features μετατοπίζονται επιπλέον πίσω (έλεγχος διαρροής του παραθύρου
    OI: αν το L4(t) έχει αφομοιώσει παρατηρήσεις του t+1, με lag=1 αυτό εξαφανίζεται).
    """
    idx = d.index
    doy = as_doy(idx)
    f = pd.DataFrame(index=idx)

    a4 = pd.Series(d["l4"].to_numpy() - clim["l4"].reindex(doy).to_numpy(), index=idx)
    if l4_lag:
        a4 = a4.shift(l4_lag)
    f["l4_anom"] = a4
    for lag in (1, 2, 3, 7, 14, 30):
        f[f"l4_anom_lag{lag}"] = a4.shift(lag)
    f["l4_mean7"] = a4.rolling(7).mean()
    f["l4_mean30"] = a4.rolling(30).mean()
    f["l4_d1"] = a4 - a4.shift(1)
    f["l4_d7"] = a4 - a4.shift(7)
    f["l4_sd30"] = a4.rolling(30).std()

    a3 = pd.Series(d["l3s"].to_numpy() - clim["l3s"].reindex(doy).to_numpy(), index=idx)
    # «Τελευταία παρατήρηση ως το t» — ffill κοιτάζει μόνο πίσω, εξ ορισμού.
    f["l3s_anom_last"] = a3.ffill()
    obs_day = pd.Series(np.where(a3.notna(), np.arange(len(idx)), np.nan), index=idx).ffill()
    f["l3s_age"] = np.arange(len(idx)) - obs_day
    f["l3s_anom_decay"] = f["l3s_anom_last"] * np.exp(-f["l3s_age"] / DECAY_D)
    f["l3s_n14"] = a3.notna().rolling(14).sum()
    f["l3s_anom_mean14"] = a3.rolling(14, min_periods=1).mean().ffill()
    # Η κατάσταση skin-vs-ανάλυση την τελευταία ημέρα με παρατήρηση (S2 §3.2: εποχική).
    f["l4_minus_l3s_last"] = (d["l4"] - d["l3s"]).ffill()

    am = pd.Series(d["model"].to_numpy() - clim["model"].reindex(doy).to_numpy(), index=idx)
    f["model_anom"] = am
    f["model_d7"] = am - am.shift(7)

    for k in (1, 2):
        f[f"sin{k}"] = np.sin(2 * np.pi * k * doy / 365.25)
        f[f"cos{k}"] = np.cos(2 * np.pi * k * doy / 365.25)
    f["clim_slope"] = (clim["l3s"].reindex(doy).to_numpy()
                       - clim["l3s"].reindex(((doy - 8) % 366) + 1).to_numpy())

    # ---- βοηθητικές στήλες (ΔΕΝ είναι features· υπογράμμιση = δεν μπαίνουν σε κανένα fit)
    f["_anom_l3s_now"] = a3
    f["_anom_l4_now"] = a4
    f["_l3s_val_last"] = d["l3s"].ffill()                      # τελευταία ΑΠΟΛΥΤΗ τιμή L3S ως το t
    f["_l4_val"] = d["l4"].shift(l4_lag) if l4_lag else d["l4"]  # L4 του t (με το ίδιο lag)
    return f[FEATURES + ["_anom_l3s_now", "_anom_l4_now", "_l3s_val_last", "_l4_val"]]


# ═══════════════════════════════════════════════════════════════════ AR(p) στις ανωμαλίες
def fit_ar(series: pd.Series, pmax: int = 10) -> np.ndarray:
    """AR(p) OLS στην ανωμαλία L4 (συνεχής), p με AIC. Επιστρέφει τους συντελεστές.

    Στη σειρά L3S δεν γίνεται: με 27 % κάλυψη ο πίνακας των lag 1..p είναι σχεδόν άδειος.
    Το ότι το AR τρέχει στο L4 (ΠΑΡΕΜΒΟΛΗ) και βαθμολογείται στο L3S (ΠΑΡΑΤΗΡΗΣΗ) γράφεται.
    """
    y = series.dropna().to_numpy()
    best, best_aic = None, np.inf
    n = len(y)
    for p in range(1, pmax + 1):
        X = np.column_stack([y[p - k - 1:n - k - 1] for k in range(p)])
        t = y[p:]
        coef, *_ = np.linalg.lstsq(X, t, rcond=None)
        s2 = float(np.mean((t - X @ coef) ** 2))
        aic = len(t) * np.log(s2) + 2 * p
        if aic < best_aic:
            best, best_aic = coef, aic
    return best


def ar_forecast(coef: np.ndarray, hist: np.ndarray, h: int) -> np.ndarray:
    """h βήματα μπροστά, επαναληπτικά. `hist` = (n, p) με hist[:,0] = t, hist[:,1] = t-1, ..."""
    st = hist.copy()
    nxt = st[:, 0]
    for _ in range(h):
        nxt = st @ coef
        st = np.column_stack([nxt, st[:, :-1]])
    return nxt


# ═══════════════════════════════════════════════════════════════════ walk-forward
def walk_forward(d: pd.DataFrame, l4_lag: int = 0, collect_importance: bool = True,
                 feats: list[str] | None = None, models: tuple[str, ...] = tuple(LEARNED)):
    """`feats` = ποια features μπαίνουν στο FIT. Το σύνολο αξιολόγησης παραμένει ΠΑΝΤΑ
    αυτό των πλήρων FEATURES, ώστε full/ablation να συγκρίνονται στις ίδιες ημέρες."""
    from sklearn.ensemble import HistGradientBoostingRegressor
    from sklearn.linear_model import Ridge
    from sklearn.preprocessing import StandardScaler

    years = [y for y in sorted(d.index.year.unique()) if y >= FIRST_TEST_YEAR]
    rows, imps, diag = [], [], []

    for year in years:
        # ---- κλιματολογίες από ό,τι προηγείται (προσωρινά, για να βγει το τ)
        tr0 = d[d.index < pd.Timestamp(year=year, month=1, day=1)]
        clim0 = {c: doy_climatology(tr0[c]) for c in ("l3s", "l4", "model")}
        res3 = tr0["l3s"] - clim0["l3s"].reindex(as_doy(tr0.index)).to_numpy()
        res4 = tr0["l4"] - clim0["l4"].reindex(as_doy(tr0.index)).to_numpy()
        tau3, tau4 = integral_time_scale(res3), integral_time_scale(res4)
        tau = max(tau3, tau4)
        gap = int(np.ceil(2 * tau))
        train_cut = pd.Timestamp(year=year, month=1, day=1) - pd.Timedelta(days=gap)

        # ---- ξανά, χωρίς το purged κομμάτι — αυτές είναι οι κλιματολογίες που χρησιμοποιούνται
        tr = d[d.index < train_cut]
        clim = {c: doy_climatology(tr[c]) for c in ("l3s", "l4", "model")}
        res3 = tr["l3s"] - clim["l3s"].reindex(as_doy(tr.index)).to_numpy()
        res4 = tr["l4"] - clim["l4"].reindex(as_doy(tr.index)).to_numpy()
        rho3, rho4 = rho1_time_aware(res3), rho1_time_aware(res4)

        f = build_frame(d, clim, l4_lag)
        ar_coef = fit_ar((tr["l4"] - clim["l4"].reindex(as_doy(tr.index)).to_numpy()).dropna())
        p_ar = len(ar_coef)

        for h in HORIZONS:
            # ---- ΕΝΑ σύνολο ζευγών (origin → target) για ΟΛΑ τα μοντέλα
            tgt = d.index[(d.index.year == year) & d["l3s"].notna()]
            org = tgt - pd.Timedelta(days=h)
            keep = org.isin(f.index)
            tgt, org = tgt[keep], org[keep]
            X = f.reindex(org)
            ok = np.array(X[FEATURES].notna().all(axis=1).to_numpy(), copy=True)
            # το AR χρειάζεται p συνεχόμενες ανωμαλίες L4 πίσω από το origin
            hist_cols = [f["_anom_l4_now"].shift(k).reindex(org).to_numpy() for k in range(p_ar)]
            hist = np.column_stack(hist_cols)
            ok &= np.isfinite(hist).all(axis=1)
            tgt, org, X, hist = tgt[ok], org[ok], X[ok], hist[ok]
            if len(tgt) < MIN_EVAL_PAIRS:
                continue

            y_true = d["l3s"].reindex(tgt).to_numpy()
            clim_t = clim["l3s"].reindex(as_doy(tgt)).to_numpy()      # κλιματολογία του στόχου
            age = X["l3s_age"].to_numpy()
            pred = {
                # ---- βαθμίδα 1: μόνο L3S
                "clim": clim_t,
                # ωμή εμμονή: η τελευταία ΑΠΟΛΥΤΗ τιμή που είδε το ραδιόμετρο ως το t
                "pers_l3s": X["_l3s_val_last"].to_numpy(),
                "anom_pers_l3s": clim_t + X["l3s_anom_last"].to_numpy(),
                # η απόσβεση τρέχει για h + ηλικία παρατήρησης, όχι μόνο για h
                "damped_l3s": clim_t + rho3 ** (h + age) * X["l3s_anom_last"].to_numpy(),
                # ---- βαθμίδα 2: + L4 (η πραγματική μπάρα)
                "pers_l4_raw": X["_l4_val"].to_numpy(),
                "anom_pers_l4": clim_t + X["l4_anom"].to_numpy(),
                "damped_l4": clim_t + rho4 ** h * X["l4_anom"].to_numpy(),
                # ---- ΑΝΑΦΟΡΑ (όχι πρόβλεψη): η ανάλυση L4 της ίδιας ημέρας με τον στόχο
                "nowcast_l4": clim_t + (d["l4"].reindex(tgt).to_numpy()
                                        - clim["l4"].reindex(as_doy(tgt)).to_numpy()),
            }

            # ---- training set: origins με πλήρη features και στόχο ΜΕΣΑ στο train (πριν το gap)
            last_train_origin = train_cut - pd.Timedelta(days=h)
            ftr = f[f.index < last_train_origin]
            y3 = f["_anom_l3s_now"].shift(-h).reindex(ftr.index)      # ανωμαλία L3S στο t+h
            y4 = f["_anom_l4_now"].shift(-h).reindex(ftr.index)       # ανωμαλία L4 στο t+h
            m3 = ftr[FEATURES].notna().all(axis=1) & y3.notna()
            m4 = ftr[FEATURES].notna().all(axis=1) & y4.notna()
            if int(m3.sum()) < MIN_TRAIN_ROWS:
                continue

            use = list(feats) if feats is not None else FEATURES
            Xtr3, ytr3 = ftr.loc[m3, use].to_numpy(), y3[m3].to_numpy()
            Xtr4, ytr4 = ftr.loc[m4, use].to_numpy(), y4[m4].to_numpy()
            Xte = X[use].to_numpy()

            # ---- ΑΥΤΟΕΛΕΓΧΟΣ ΕΥΘΥΓΡΑΜΜΙΣΗΣ: η anomaly-persistence από τον δρόμο των μοντέλων
            check = clim_t + X["l3s_anom_last"].to_numpy()
            mae_check = float(np.mean(np.abs(check - y_true)))
            mae_base = float(np.mean(np.abs(pred["anom_pers_l3s"] - y_true)))
            if abs(mae_check - mae_base) > 1e-9:
                raise AssertionError(f"ευθυγράμμιση σπασμένη (h={h}, {year}): "
                                     f"{mae_check:.6f} vs {mae_base:.6f}")

            def hgb():
                return HistGradientBoostingRegressor(
                    max_depth=3, max_iter=250, learning_rate=0.05, l2_regularization=1.0,
                    min_samples_leaf=30, early_stopping=False,
                    random_state=int(C.BASE_SEED % 2**31))

            g3 = None
            if "ridge" in models:
                sc = StandardScaler().fit(Xtr3)
                rg = Ridge(alpha=1.0).fit(sc.transform(Xtr3), ytr3)
                pred["ridge"] = clim_t + rg.predict(sc.transform(Xte))
            if "hgb" in models:
                g3 = hgb().fit(Xtr3, ytr3)
                pred["hgb"] = clim_t + g3.predict(Xte)
            if "hgb_l4tgt" in models:
                pred["hgb_l4tgt"] = clim_t + hgb().fit(Xtr4, ytr4).predict(Xte)
            if "ar_l4" in models:
                pred["ar_l4"] = clim_t + ar_forecast(ar_coef, hist, h)

            months = tgt.month.to_numpy()
            for name, pr in pred.items():
                e = pr - y_true
                mm = [float(np.mean(np.abs(e[months == mo]))) for mo in range(1, 13)
                      if (months == mo).sum() > 0]
                rows.append(dict(
                    horizon_d=h, year=year, model=name,
                    kind=("baseline" if name in BASELINES
                          else "reference" if name in REFERENCES else "learned"),
                    tier=(1 if name in BASELINES_T1 else 2 if name in BASELINES_T2
                          else 0 if name in REFERENCES else 3),
                    n=len(e), n_months=len(mm),
                    mae=float(np.mean(np.abs(e))), mae_month_equal=float(np.mean(mm)),
                    rmse=float(np.sqrt(np.mean(e ** 2))), bias=float(np.mean(e)),
                    mean_age_d=float(np.mean(age))))

            if collect_importance and g3 is not None and year == years[-2]:
                imps.append(perm_importance(g3, X[use], y_true - clim_t, h))

            diag.append(dict(horizon_d=h, year=year, tau_l3s_d=round(tau3, 2),
                             tau_l4_d=round(tau4, 2), purge_gap_d=gap, rho1_l3s=round(rho3, 4),
                             rho1_l4=round(rho4, 4), ar_p=p_ar,
                             n_train_l3s=int(m3.sum()), n_train_l4=int(m4.sum()),
                             n_eval=len(tgt), n_eff_eval=round(len(tgt) / tau, 1),
                             mean_age_d=round(float(np.mean(age)), 2)))

    return (pd.DataFrame(rows),
            pd.concat(imps, ignore_index=True) if imps else pd.DataFrame(),
            pd.DataFrame(diag))


def perm_importance(est, X: pd.DataFrame, y: np.ndarray, h: int) -> pd.DataFrame:
    """Πόσο χειροτερεύει το MAE όταν ανακατέψουμε ΜΙΑ στήλη. Ντετερμινιστικό (C.rng ανά στήλη)."""
    base = float(np.mean(np.abs(est.predict(X.to_numpy()) - y)))
    out = []
    for c in X.columns:
        Xp = X.copy()
        Xp[c] = C.rng("f2_perm", h, c).permutation(Xp[c].to_numpy())
        out.append(dict(horizon_d=h, feature=c,
                        mae_increase=float(np.mean(np.abs(est.predict(Xp.to_numpy()) - y))) - base))
    return pd.DataFrame(out).sort_values("mae_increase", ascending=False)


# ═══════════════════════════════════════════════════════════════════ σύνοψη + gate
def summarise(res: pd.DataFrame) -> pd.DataFrame:
    """Μία γραμμή ανά (ορίζοντα, μοντέλο). Το gate ΔΕΝ κρίνεται από τον μέσο όρο.

    Κρίνεται από ζευγαρωτή σύγκριση ανά έτος (sign test + bootstrap CI της διάμεσης βελτίωσης)
    ΚΑΙ από το αν η βελτίωση ξεπερνά την ακρίβεια του αισθητήρα (SENSOR_ACCURACY_C).
    Ο πήχης είναι το ΚΑΛΥΤΕΡΟ baseline και των δύο βαθμίδων — όχι το χειρότερο.
    """
    from scipy import stats
    g = (res.groupby(["horizon_d", "model", "kind", "tier"])
            .apply(lambda x: pd.Series({
                "n": int(x.n.sum()), "years": int(x.year.nunique()),
                "mae": float(np.average(x.mae, weights=x.n)),
                "mae_month_equal": float(x.mae_month_equal.mean()),
                "rmse": float(np.average(x.rmse, weights=x.n)),
                "bias": float(np.average(x.bias, weights=x.n)),
                "mae_worst_year": float(x.mae.max()),
            }), include_groups=False).reset_index())

    for h, gh in g.groupby("horizon_d"):
        bb = gh[gh.kind == "baseline"]
        best_name = bb.loc[bb.mae.idxmin(), "model"]
        best_mae = float(bb.mae.min())
        pers = float(gh.loc[gh.model == "anom_pers_l3s", "mae"].iloc[0])
        sel = g.horizon_d == h
        g.loc[sel, "skill_vs_anom_pers_l3s"] = 1 - g.loc[sel, "mae"] / pers
        g.loc[sel, "skill_vs_best_baseline"] = 1 - g.loc[sel, "mae"] / best_mae
        g.loc[sel, "best_baseline"] = best_name
        for t, lbl in ((1, "t1"), (2, "t2")):
            bt = gh[(gh.kind == "baseline") & (gh.tier == t)]
            g.loc[sel, f"best_baseline_{lbl}_mae"] = float(bt.mae.min())

    piv = res.pivot_table(index=["horizon_d", "year"], columns="model", values="mae")
    piv_me = res.pivot_table(index=["horizon_d", "year"], columns="model", values="mae_month_equal")
    for i, r in g.iterrows():
        if r.kind != "learned":
            continue
        gy, gm = piv.loc[r.horizon_d], piv_me.loc[r.horizon_d]
        dd = ((gy[r.best_baseline] - gy[r.model]) / gy[r.best_baseline] * 100).dropna()
        dm = ((gm[r.best_baseline] - gm[r.model]) / gm[r.best_baseline] * 100).dropna()
        boot = np.array([np.median(C.rng("f2_gate", r.horizon_d, r.model, k)
                                   .choice(dd.to_numpy(), len(dd))) for k in range(N_BOOT)])
        pre = dd[dd.index < 2022]
        post = dd[dd.index >= 2022]
        g.loc[i, "years_won"] = int((dd > 0).sum())
        g.loc[i, "years_tested"] = int(len(dd))
        g.loc[i, "median_gain_pct"] = float(np.median(dd))
        g.loc[i, "gain_ci_lo_pct"] = float(np.percentile(boot, 2.5))
        g.loc[i, "gain_ci_hi_pct"] = float(np.percentile(boot, 97.5))
        g.loc[i, "sign_test_p"] = float(stats.binomtest(int((dd > 0).sum()), len(dd), 0.5).pvalue)
        g.loc[i, "median_gain_pct_month_equal"] = float(np.median(dm))
        g.loc[i, "median_gain_pre2022"] = float(np.median(pre)) if len(pre) else np.nan
        g.loc[i, "median_gain_post2022"] = float(np.median(post)) if len(post) else np.nan
        g.loc[i, "mae_gain_c"] = float(gy[r.best_baseline].mean() - gy[r.model].mean())

    def gate(r):
        """Τρεις καταστάσεις, όχι δύο: «δεν νικά», «νικά αλλά δεν μετράει», «νικά».

        Και το `candidate_active` ΔΕΝ είναι active: το docs/23 §8.4 (M-01) απαιτεί ενέργεια
        ανθρώπου στο /admin για κάθε προαγωγή shadow → active.
        """
        if r.kind != "learned":
            return r.kind
        if not (r.gain_ci_lo_pct > 0 and r.sign_test_p < 0.05):
            return "shadow_not_significant"
        if abs(r.mae_gain_c) < SENSOR_ACCURACY_C:
            return "shadow_immaterial"
        return "candidate_active"

    g["gate_status"] = g.apply(gate, axis=1)
    return g.round(4)


# ═══════════════════════════════════════════════════════════════════ σχήματα
def figures(summary: pd.DataFrame, imp: pd.DataFrame, meta: dict) -> None:
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.8))
    piv = summary.pivot_table(index="horizon_d", columns="model", values="mae")
    style = {**{m: dict(ls="-", c=c) for m, c in
                zip(BASELINES_T1, ["#999999", "#4d4d4d", "#000000", "#1a1a1a"])},
             **{m: dict(ls="-.", c=c) for m, c in
                zip(BASELINES_T2, ["#4393c3", "#2166ac", "#053061"])},
             **{m: dict(ls="--", c=c) for m, c in
                zip(LEARNED, ["#b2182b", "#d6604d", "#f4a582", "#67001f"])},
             **{m: dict(ls=":", c="#1b7837") for m in REFERENCES}}
    for m in [c for c in BASELINES + LEARNED + REFERENCES if c in piv.columns]:
        ax[0].plot(piv.index, piv[m], marker="o", ms=4, label=m, **style[m])
    ax[0].set_xlabel("ορίζοντας (ημέρες)"); ax[0].set_ylabel("MAE (°C)")
    ax[0].set_title("MAE στη ΔΟΡΥΦΟΡΙΚΗ ΠΑΡΑΤΗΡΗΣΗ (L3S skin) του μυχού")
    ax[0].legend(fontsize=7, ncol=2); ax[0].grid(alpha=.3)

    lr = summary[summary.kind == "learned"]
    for m in LEARNED:
        s = lr[lr.model == m]
        if not len(s):
            continue
        ax[1].errorbar(s.horizon_d, s.median_gain_pct,
                       yerr=[s.median_gain_pct - s.gain_ci_lo_pct,
                             s.gain_ci_hi_pct - s.median_gain_pct],
                       marker="s", ms=5, capsize=3, label=m, **style[m])
    ax[1].axhline(0, color="k", lw=1)
    ax[1].set_xlabel("ορίζοντας (ημέρες)")
    ax[1].set_ylabel("διάμεση ετήσια βελτίωση MAE (%)\nως προς το ΚΑΛΥΤΕΡΟ baseline")
    ax[1].set_title("Πάνω από το 0 (με το CI) = μαθαίνει κάτι πραγματικό")
    ax[1].legend(fontsize=7); ax[1].grid(alpha=.3)
    fig.suptitle(f"F2 — μυχός, pixel {meta['pixel_id']} ({meta['dist_m']:.0f} m από τη Νέα Παραλία)· "
                 f"αλήθεια = L3S skin, {meta['n_l3s']} ημέρες με παρατήρηση· "
                 "L4/MEDSEA δεν είναι διαθέσιμα επιχειρησιακά στο t", fontsize=8.5)
    fig.tight_layout()
    fig.savefig(FIG / "f2_skill.png", dpi=130)
    plt.close(fig)

    if len(imp):
        fig, axes = plt.subplots(1, len(HORIZONS), figsize=(15, 5), sharex=True)
        for a, h in zip(np.atleast_1d(axes), HORIZONS):
            s = imp[imp.horizon_d == h].sort_values("mae_increase").tail(12)
            a.barh(s.feature, s.mae_increase, color="#2166ac")
            a.set_title(f"h = +{h} ημ.", fontsize=9)
            a.tick_params(labelsize=7); a.grid(alpha=.3, axis="x")
        axes[0].set_ylabel("feature")
        fig.suptitle("Permutation importance (HGB, fold προτελευταίου έτους) — αύξηση MAE (°C)",
                     fontsize=9)
        fig.tight_layout()
        fig.savefig(FIG / "f2_importance.png", dpi=130)
        plt.close(fig)


# ═══════════════════════════════════════════════════════════════════ main
def main() -> int:
    d, meta = head_series()
    print(f"μυχός: pixel {meta['pixel_id']} ({meta['lat']:.4f} N, {meta['lon']:.4f} E), "
          f"{meta['dist_m']:.0f} m από τη Νέα Παραλία")
    print(f"άξονας {d.index.min().date()} → {d.index.max().date()} ({meta['n_days']} ημέρες)· "
          f"L3S παρατηρήσεις {meta['n_l3s']} ({100 * meta['n_l3s'] / meta['n_days']:.1f} %)· "
          f"L4 συνεχές· ΜΟΝΤΕΛΟ ως {d['model'].last_valid_index().date()}")

    res, imp, diag = walk_forward(d, l4_lag=0)
    summary = summarise(res)
    res.round(4).to_csv(OUT / "f2_forecast_by_year.csv", index=False)
    summary.to_csv(OUT / "f2_forecast_skill.csv", index=False)
    diag.to_csv(OUT / "f2_walkforward_diag.csv", index=False)
    if len(imp):
        imp.round(5).to_csv(OUT / "f2_feature_importance.csv", index=False)
    figures(summary, imp, meta)

    print("\nMAE (°C) ανά ορίζοντα — walk-forward 2013–2026, στις ημέρες με L3S")
    print(summary.pivot_table(index="horizon_d", columns="model",
                              values="mae").round(3)[BASELINES + LEARNED + REFERENCES].to_string())
    print("\nΤρεις βαθμίδες — πού είναι το κέρδος (MAE, °C)· και το δάπεδο (όχι πρόβλεψη):")
    for h, gh in summary.groupby("horizon_d"):
        t1 = float(gh.best_baseline_t1_mae.iloc[0]); t2 = float(gh.best_baseline_t2_mae.iloc[0])
        t3 = float(gh[gh.kind == "learned"].mae.min())
        t0 = float(gh[gh.kind == "reference"].mae.min())
        print(f"  h={h:>2}  μόνο L3S {t1:.3f}  → +L4 {t2:.3f} ({100*(t1-t2)/t1:+.1f} %) "
              f"→ καλύτερο learned {t3:.3f} ({100*(t2-t3)/t2:+.1f} %)   "
              f"[δάπεδο, L4 ίδιας ημέρας: {t0:.3f} — {100*(t3-t0)/(t3):.0f} % του λάθους "
              f"είναι πρόβλεψη, το υπόλοιπο θόρυβος/skin]")

    print("\nΖΕΥΓΑΡΩΤΗ σύγκριση ανά έτος ως προς το ΚΑΛΥΤΕΡΟ baseline — ο πραγματικός έλεγχος:")
    print(f"  {'h':>3} {'μοντέλο':<10} {'νίκες':>8} {'διάμεση':>9} {'95% CI':>18} "
          f"{'ισοβ.μήνα':>10} {'p':>8} {'ΔMAE':>9}  gate")
    for _, r in summary[summary.kind == "learned"].iterrows():
        print(f"  {r.horizon_d:>3} {r.model:<10} {int(r.years_won):>3}/{int(r.years_tested):<4} "
              f"{r.median_gain_pct:>8.2f} % [{r.gain_ci_lo_pct:+.2f},{r.gain_ci_hi_pct:+.2f}] "
              f"{r.median_gain_pct_month_equal:>9.2f} % {r.sign_test_p:>8.4f} "
              f"{r.mae_gain_c:>8.3f} °C  {r.gate_status}  (vs {r.best_baseline})")
    print(f"  (υλικότητα: κέρδος < {SENSOR_ACCURACY_C} °C = ακρίβεια PT-1000 ⇒ shadow_immaterial· "
          "candidate_active ≠ active — θέλει άνθρωπο, docs/23 §8.4 M-01)")

    print(f"\npurge gap {diag.purge_gap_d.min()}–{diag.purge_gap_d.max()} ημ. "
          f"(τ_L3S {diag.tau_l3s_d.min():.1f}–{diag.tau_l3s_d.max():.1f}, "
          f"τ_L4 {diag.tau_l4_d.min():.1f}–{diag.tau_l4_d.max():.1f})· "
          f"n_train(L3S) {diag.n_train_l3s.min()}–{diag.n_train_l3s.max()}· "
          f"n_eval/έτος {diag.n_eval.min()}–{diag.n_eval.max()}")

    # ---- έλεγχος διαρροής L4: το ίδιο πείραμα με τα L4 features καθυστερημένα 1 ημέρα
    print("\nέλεγχος διαρροής (L4 features με lag 1 ημέρα)…")
    res1, _, _ = walk_forward(d, l4_lag=1, collect_importance=False)
    sum1 = summarise(res1)
    a = summary[["horizon_d", "model", "kind", "mae", "median_gain_pct", "gain_ci_lo_pct",
                 "sign_test_p", "mae_gain_c", "gate_status"]].copy()
    b = sum1[["horizon_d", "model", "mae", "median_gain_pct", "gain_ci_lo_pct",
              "sign_test_p", "mae_gain_c", "gate_status"]].copy()
    cmp = a.merge(b, on=["horizon_d", "model"], suffixes=("_lag0", "_lag1"))
    cmp["gate_flipped"] = cmp.gate_status_lag0 != cmp.gate_status_lag1
    cmp.round(4).to_csv(OUT / "f2_leak_sensitivity.csv", index=False)
    fl = cmp[(cmp.kind == "learned") & cmp.gate_flipped]
    print(f"  gates που αλλάζουν με lag 1: {len(fl)} / {int((cmp.kind == 'learned').sum())}"
          + ("" if not len(fl) else "  → " + ", ".join(
              f"h={int(r.horizon_d)} {r.model}: {r.gate_status_lag0}→{r.gate_status_lag1}"
              for _, r in fl.iterrows())))

    # ---- ABLATION: από ΠΟΙΑ πηγή έρχεται το κέρδος του ridge (του μόνου που πλησιάζει το gate);
    # Το permutation importance έδειξε το `model_anom` (MEDSEA, 19,5 km) πρώτο στο h=1/h=3 — και
    # αυτό είναι ακριβώς το feature που ΔΕΝ είναι επιχειρησιακά διαθέσιμο και είναι, κατά το S2,
    # μερικώς εξαρτημένο από τον ίδιο δορυφόρο. Άρα μετράμε τι μένει χωρίς αυτό.
    # Το ΣΥΝΟΛΟ ΑΞΙΟΛΟΓΗΣΗΣ μένει το ίδιο (πλήρη FEATURES) — αλλιώς οι σειρές δεν συγκρίνονται.
    print("\nablation του ridge — από πού έρχεται το κέρδος…")
    abl = {
        "full": FEATURES,
        "no_model": [f for f in FEATURES if not f.startswith("model_")],
        "no_l4": [f for f in FEATURES if not f.startswith("l4_")],
        "l3s_season_only": [f for f in FEATURES if f.startswith("l3s_")
                            or f in ("sin1", "cos1", "sin2", "cos2", "clim_slope")],
    }
    ab = []
    for nm, fs in abl.items():
        r_, _, _ = walk_forward(d, feats=fs, models=("ridge",), collect_importance=False)
        s_ = summarise(r_)
        row = s_[s_.model == "ridge"].copy()
        row.insert(0, "feature_set", nm)
        row["n_features"] = len(fs)
        ab.append(row)
    ab = pd.concat(ab, ignore_index=True)
    ab.round(4).to_csv(OUT / "f2_ablation.csv", index=False)
    print(f"  {'σύνολο features':<18} " + "  ".join(f"h={h:<2} MAE  κέρδος%" for h in HORIZONS))
    for nm in abl:
        r_ = ab[ab.feature_set == nm].set_index("horizon_d")
        print(f"  {nm:<18} " + "  ".join(
            f"{r_.loc[h, 'mae']:.3f}  {r_.loc[h, 'median_gain_pct']:+6.2f}" for h in HORIZONS))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
