#!/usr/bin/env python3
"""
learn_sst.py — μπορεί ένα μοντέλο που ΜΑΘΑΙΝΕΙ να νικήσει το damped-anomaly persistence;

ΓΙΑΤΙ ΥΠΑΡΧΕΙ. Η ερώτηση ήταν αν αξίζει ένα μοντέλο που μαθαίνει μόνο του. Το docs/23 §8.4 βάζει τον κανόνα
(M-01): **κάθε fitted στοιχείο μένει `shadow` μέχρι να νικήσει naive baseline** — και το ίδιο doc
εξηγεί αριθμητικά γιατί το βαθύ ML εδώ είναι λάθος εργαλείο (ACF 0,96 στο ημερήσιο ⇒ δεκάδες
ανεξάρτητα σημεία, όχι χιλιάδες). Το `a4_persistence.csv` έχει ήδη μετρήσει τα baselines. Αυτό
που ΔΕΝ είχε γίνει ποτέ είναι το επόμενο βήμα: να δοκιμαστεί ένα μοντέλο που μαθαίνει, με τίμια
walk-forward αξιολόγηση, και να γραφτεί το αποτέλεσμα **όποιο κι αν είναι**.

ΤΙ ΠΡΟΒΛΕΠΕΙ. Ημερήσιο SST στο `inner_nearest` (r04c07) του MEDSEA reanalysis, 1987-01-01 →
2026-07-31 (≈14.400 ημέρες). Ορίζοντες +1, +3, +7, +14 ημέρες.

**ΠΡΟΣΟΧΗ ΣΤΟ ΤΙ ΕΙΝΑΙ ΑΥΤΟ.** Ο στόχος είναι σειρά **ΜΟΝΤΕΛΟΥ** (reanalysis), όχι μέτρηση. Άρα
το ερώτημα που απαντά είναι **μεθοδολογικό**: «μαθαίνεται κάτι πάνω από την εμμονή σε αυτό το
είδος σειράς;» — ΟΧΙ «προβλέπουμε τη θάλασσα». Η ίδια μηχανή τρέχει μετά πάνω στη δορυφορική
σειρά του μυχού (1 km, 2008→), όπου ο στόχος είναι παρατήρηση· εκεί το αποτέλεσμα αφορά τόπο.

ΓΙΑΤΙ ΤΟ ΜΑΚΡΥ ΑΡΧΕΙΟ. Το `a4_persistence.csv` δούλεψε στο παράθυρο 2019+ (n≈2.768). Εδώ
χρησιμοποιούνται και τα 39 έτη: ένα μοντέλο με εποχικά features χρειάζεται πολλούς κύκλους, και
το walk-forward θέλει αρκετά «έξω από το δείγμα» έτη για να σημαίνει κάτι το skill.

ΤΙΜΙΟΤΗΤΑ ΤΗΣ ΑΞΙΟΛΟΓΗΣΗΣ — τα τρία που συνήθως παραλείπονται:
  1. **Walk-forward**, ποτέ τυχαίο split: εκπαίδευση μόνο σε ό,τι προηγείται· αξιολόγηση σε κάθε
     έτος 1997→2026 χωριστά. Τυχαίο k-fold σε αυτοσυσχετισμένη σειρά δίνει ψεύτικο skill.
  2. **Purge gap** ανάμεσα σε train και test: `2·τ` ημέρες, με το `τ` (integral time scale του
     residual) υπολογισμένο ΕΔΩ από την ACF — όχι μαντεμένο (docs/23 §4.5).
  3. **Σύγκριση με το ΚΑΛΥΤΕΡΟ baseline**, όχι με το χειρότερο. Το skill γράφεται και ως προς την
     εμμονή (η συνήθης σύμβαση) και ως προς το καλύτερο baseline (ο πραγματικός πήχης).

ΤΡΕΞΙΜΟ:  tools/copernicus/.venv/bin/python tools/model/learn_sst.py
ΕΞΟΔΟΙ:   data/derived/patterns/m2_baselines.csv     — τα baselines ανά ορίζοντα και έτος
          data/derived/patterns/m2_learned_skill.csv — τα μοντέλα, ίδια μετρική, ίδιες ημέρες
          data/derived/patterns/m2_feature_importance.csv
          docs/assets/patterns/m2_skill.png
Χρειάζεται το data/external (Copernicus). Idempotent: δύο τρεξίματα δίνουν ίδια αρχεία.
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
import a7_longterm as A7  # noqa: E402  — για το load_long() (ενωμένη σειρά 1987→2026)

warnings.filterwarnings("ignore", category=RuntimeWarning)

OUT = C.OUT_DIR
FIG = C.FIG_DIR
CELL = "inner_nearest"
HORIZONS = (1, 3, 7, 14)
FIRST_TEST_YEAR = 1997          # τα 10 πρώτα έτη μένουν πάντα ως αρχικό train
CLIM_WINDOW = 5                 # ±5 ημέρες γύρω από το day-of-year


# ─────────────────────────────────────────────────────────────── δεδομένα
def target_series() -> pd.Series:
    """Ημερήσιο thetao στο κελί inner_nearest, 1987→2026, με πλήρες ημερήσιο index."""
    long = A7.load_long("thetao")
    cid = C.CELLS[CELL]["cell_id"]
    s = (long[long.cell_id == cid]
         .set_index("time")["thetao"]
         .sort_index()
         .asfreq("D"))
    if s.isna().mean() > 0.01:
        raise ValueError(f"πολλά κενά στη σειρά ({100 * s.isna().mean():.1f} %) — δες το download")
    return s.interpolate(limit=3)


def doy_climatology(s: pd.Series, window: int = CLIM_WINDOW) -> pd.Series:
    """Κλιματολογία ανά day-of-year με παράθυρο ±window ημερών, ΜΟΝΟ από το `s` που δίνεται.

    Καλείται πάντα με το train κομμάτι — αν έμπαινε ολόκληρη η σειρά, η κλιματολογία θα περιείχε
    το μέλλον και κάθε skill θα ήταν φουσκωμένο (η κλασική διαρροή σε εποχικά δεδομένα).
    """
    doy = s.index.dayofyear.where(~((s.index.month == 2) & (s.index.day == 29)), 59)
    by = pd.Series(s.to_numpy(), index=doy).groupby(level=0).mean()
    full = pd.Series(index=np.arange(1, 367), dtype=float)
    for d in full.index:
        idx = [((d - 1 + off) % 366) + 1 for off in range(-window, window + 1)]
        vals = by.reindex(idx).dropna()
        full[d] = vals.mean() if len(vals) else np.nan
    return full.interpolate().bfill().ffill()


def as_doy(index: pd.DatetimeIndex) -> np.ndarray:
    return np.where((index.month == 2) & (index.day == 29), 59, index.dayofyear)


# ─────────────────────────────────────────────────────────────── τ και purge gap
def integral_time_scale(resid: pd.Series, max_lag: int = 120) -> float:
    """τ = 1 + 2·Σ ρ(k) μέχρι το πρώτο μη θετικό ρ (Emery & Thomson). Σε ημέρες.

    Χρησιμοποιείται ΚΑΙ ως purge gap (2·τ) ΚΑΙ ως n_eff = n/τ στα διαγνωστικά: δύο ημέρες που
    απέχουν λιγότερο από τ δεν είναι δύο ανεξάρτητα δείγματα.
    """
    x = resid.dropna().to_numpy()
    x = x - x.mean()
    n = len(x)
    denom = float((x * x).sum())
    tot = 0.0
    for k in range(1, max_lag + 1):
        r = float((x[:-k] * x[k:]).sum()) / denom
        if r <= 0:
            break
        tot += r
    return 1.0 + 2.0 * tot


# ─────────────────────────────────────────────────────────────── baselines
def baseline_predictions(train: pd.Series, test_index: pd.DatetimeIndex, s_full: pd.Series,
                         h: int, clim: pd.Series, rho: float) -> dict[str, np.ndarray]:
    """Οι τέσσερις naive προβλέψεις για τον ορίζοντα h, στις ημερομηνίες `test_index`.

    Όλες βλέπουν ΜΟΝΟ την τιμή της ημέρας t = target_date − h και ό,τι είχε ήδη συμβεί.
    """
    origin = test_index - pd.Timedelta(days=h)
    last = s_full.reindex(origin).to_numpy()                   # η τιμή στην ημέρα έκδοσης
    clim_t = clim.reindex(as_doy(test_index)).to_numpy()       # κλιματολογία του στόχου
    clim_o = clim.reindex(as_doy(origin)).to_numpy()           # κλιματολογία της ημέρας έκδοσης
    anom = last - clim_o
    return {
        "climatology": clim_t,
        "persistence": last,
        "anomaly_persistence": clim_t + anom,
        "damped_anomaly": clim_t + (rho ** h) * anom,
    }


# ─────────────────────────────────────────────────────────────── features
def build_features(s: pd.Series, clim: pd.Series, h: int) -> pd.DataFrame:
    """Χαρακτηριστικά με ΦΥΣΙΚΗ σημασία, όλα γνωστά την ημέρα έκδοσης (as-of).

    Καμία τιμή του μέλλοντος: το `y` είναι η τιμή στο t+h, ό,τι άλλο δείχνει στο t και πίσω.
    Οι αρμονικές δίνουν στο μοντέλο την εποχή χωρίς να χρειάζεται να τη «μάθει» από 39 σημεία.
    """
    doy = as_doy(s.index)
    a = s.to_numpy() - clim.reindex(doy).to_numpy()            # ανωμαλία σήμερα
    df = pd.DataFrame(index=s.index)
    df["anom"] = a
    for lag in (1, 2, 3, 7, 14, 30):
        df[f"anom_lag{lag}"] = pd.Series(a, index=s.index).shift(lag)
    df["anom_mean7"] = pd.Series(a, index=s.index).rolling(7).mean()
    df["anom_mean30"] = pd.Series(a, index=s.index).rolling(30).mean()
    df["d_anom_1"] = df["anom"] - df["anom_lag1"]
    df["d_anom_7"] = df["anom"] - df["anom_lag7"]
    df["sd_anom30"] = pd.Series(a, index=s.index).rolling(30).std()
    for k in (1, 2):
        df[f"sin{k}"] = np.sin(2 * np.pi * k * doy / 365.25)
        df[f"cos{k}"] = np.cos(2 * np.pi * k * doy / 365.25)
    df["clim_slope"] = clim.reindex(doy).to_numpy() - clim.reindex(((doy - 8) % 366) + 1).to_numpy()
    df["y"] = pd.Series(a, index=s.index).shift(-h)            # ΑΝΩΜΑΛΙΑ στο t+h
    return df


# ─────────────────────────────────────────────────────────────── αξιολόγηση
def walk_forward(s: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    from sklearn.ensemble import HistGradientBoostingRegressor
    from sklearn.linear_model import Ridge
    from sklearn.preprocessing import StandardScaler

    years = sorted({int(y) for y in s.index.year.unique() if y >= FIRST_TEST_YEAR})
    rows, imps, diag = [], [], []

    for h in HORIZONS:
        for year in years:
            test_idx = s.index[(s.index.year == year)]
            test_idx = test_idx[test_idx + pd.Timedelta(days=0) <= s.index.max()]
            if len(test_idx) < 300:
                continue
            # ---- train = ό,τι τελειώνει πριν από (αρχή έτους − purge gap)
            train_end_provisional = pd.Timestamp(year=year, month=1, day=1)
            tr0 = s[s.index < train_end_provisional]
            clim = doy_climatology(tr0)
            resid_tr = tr0 - clim.reindex(as_doy(tr0.index)).to_numpy()
            tau = integral_time_scale(resid_tr)
            gap = int(np.ceil(2 * tau))
            train_cut = train_end_provisional - pd.Timedelta(days=gap)
            train = s[s.index < train_cut]
            clim = doy_climatology(train)                      # ξανά, χωρίς το purged κομμάτι
            resid_tr = train - clim.reindex(as_doy(train.index)).to_numpy()
            rho = float(pd.Series(resid_tr).autocorr(1))

            base = baseline_predictions(train, test_idx, s, h, clim, rho)
            y_true = s.reindex(test_idx).to_numpy()
            ok = np.isfinite(y_true)
            for name, pred in base.items():
                m = ok & np.isfinite(pred)
                rows.append(dict(horizon_d=h, year=year, model=name, kind="baseline",
                                 n=int(m.sum()), mae=float(np.mean(np.abs(pred[m] - y_true[m]))),
                                 rmse=float(np.sqrt(np.mean((pred[m] - y_true[m]) ** 2))),
                                 bias=float(np.mean(pred[m] - y_true[m]))))

            # ---- τα μοντέλα που μαθαίνουν: στόχος = ΑΝΩΜΑΛΙΑ στο t+h
            feats_all = build_features(s, clim, h)
            cols = [c for c in feats_all.columns if c != "y"]
            # ΚΡΙΣΙΜΟ: ο στόχος του training είναι η τιμή στο t+h. Αν κρατούσαμε ημέρες με
            # t + h ≥ train_cut, το μοντέλο θα έβλεπε τιμές ΜΕΣΑ στο purge gap (και για h=14 με
            # μικρό τ, μέσα στην ίδια τη χρονιά αξιολόγησης). Κόβουμε h ημέρες ακόμη.
            tr = feats_all.loc[train.index[train.index < train_cut - pd.Timedelta(days=h)]].dropna()
            # ΕΥΘΥΓΡΑΜΜΙΣΗ — εδώ κρύβεται το εύκολο λάθος. Τα baselines προβλέπουν την ημέρα
            # `test_idx` χρησιμοποιώντας δεδομένα της ημέρας `test_idx − h`. Τα μοντέλα πρέπει να
            # κριθούν ΣΤΙΣ ΙΔΙΕΣ ημέρες-στόχους, αλλιώς η σύγκριση δεν σημαίνει τίποτα: features
            # στο t και βαθμολογία στο t (αντί για t+h) βαθμολογεί το μοντέλο σε ό,τι ΗΔΗ βλέπει.
            # (Έγινε ακριβώς αυτό στο πρώτο πέρασμα και έδωσε ψεύτικο skill +52 %.)
            origin_idx = test_idx - pd.Timedelta(days=h)
            te = feats_all.drop(columns="y").reindex(origin_idx).dropna()
            if len(tr) < 500 or len(te) < 200:
                continue
            target_dates = te.index + pd.Timedelta(days=h)     # ημέρες-στόχοι, ίδιες με τα baselines
            clim_te = clim.reindex(as_doy(target_dates)).to_numpy()
            y_te = s.reindex(target_dates).to_numpy()
            # ΑΥΤΟΕΛΕΓΧΟΣ ΕΥΘΥΓΡΑΜΜΙΣΗΣ: περνάμε από τον ΙΔΙΟ δρόμο ένα «μοντέλο» που απλώς
            # επαναλαμβάνει την ανωμαλία της ημέρας έκδοσης. Πρέπει να βγάλει ΑΚΡΙΒΩΣ το MAE του
            # baseline `anomaly_persistence`. Αν δεν το βγάλει, η ευθυγράμμιση έχει σπάσει και
            # κάθε skill παρακάτω είναι ψεύτικο — σταματάμε αντί να δημοσιεύσουμε νούμερο.
            check_pred = clim_te + te["anom"].to_numpy()
            mc = np.isfinite(y_te) & np.isfinite(check_pred)
            mae_check = float(np.mean(np.abs(check_pred[mc] - y_te[mc])))
            mae_base = float(np.mean(np.abs(base["anomaly_persistence"][ok] - y_true[ok])))
            if abs(mae_check - mae_base) > 0.02:
                raise AssertionError(
                    f"ευθυγράμμιση σπασμένη (h={h}, {year}): ο δρόμος των μοντέλων δίνει MAE "
                    f"{mae_check:.4f} για anomaly-persistence, το baseline {mae_base:.4f}")

            fits = {
                "ridge": Ridge(alpha=1.0),
                "hgb": HistGradientBoostingRegressor(max_depth=4, max_iter=300,
                                                     learning_rate=0.06, l2_regularization=1.0,
                                                     random_state=int(C.BASE_SEED % 2**31)),
            }
            for name, est in fits.items():
                X, y = tr[cols].to_numpy(), tr["y"].to_numpy()
                if name == "ridge":
                    sc = StandardScaler().fit(X)
                    est.fit(sc.transform(X), y)
                    pa = est.predict(sc.transform(te[cols].to_numpy()))
                else:
                    est.fit(X, y)
                    pa = est.predict(te[cols].to_numpy())
                pred = clim_te + pa                            # ανωμαλία → απόλυτη τιμή
                m = np.isfinite(y_te) & np.isfinite(pred)
                rows.append(dict(horizon_d=h, year=year, model=name, kind="learned",
                                 n=int(m.sum()), mae=float(np.mean(np.abs(pred[m] - y_te[m]))),
                                 rmse=float(np.sqrt(np.mean((pred[m] - y_te[m]) ** 2))),
                                 bias=float(np.mean(pred[m] - y_te[m]))))
                if name == "hgb" and year == years[-2]:
                    imps.append(permutation_importance(est, te[cols], y_te - clim_te, cols, h))
            rows.append(dict(horizon_d=h, year=year, model="alignment_check", kind="check",
                             n=int(mc.sum()), mae=mae_check, rmse=np.nan, bias=np.nan))
            diag.append(dict(horizon_d=h, year=year, tau_days=round(tau, 2), purge_gap_d=gap,
                             rho1_resid=round(rho, 4), n_train=len(train),
                             n_eff_train=round(len(train) / tau, 1)))
    return pd.DataFrame(rows), pd.concat(imps, ignore_index=True) if imps else pd.DataFrame(), pd.DataFrame(diag)


def permutation_importance(est, X: pd.DataFrame, y: np.ndarray, cols: list[str], h: int) -> pd.DataFrame:
    """Πόσο χειροτερεύει το MAE όταν ανακατέψουμε ΜΙΑ στήλη. Ντετερμινιστικό (C.rng ανά στήλη)."""
    base = float(np.mean(np.abs(est.predict(X.to_numpy()) - y)))
    out = []
    for c in cols:
        Xp = X.copy()
        Xp[c] = C.rng("perm_importance", h, c).permutation(Xp[c].to_numpy())
        out.append(dict(horizon_d=h, feature=c,
                        mae_increase=float(np.mean(np.abs(est.predict(Xp.to_numpy()) - y))) - base))
    return pd.DataFrame(out).sort_values("mae_increase", ascending=False)


# ─────────────────────────────────────────────────────────────── σύνοψη
# Κατώφλι υλικότητας: το ίδιο το έργο δηλώνει MIN_SIGMA_TEMP = 0,15 °C (config/indices.yaml),
# «πάνω από το ±0,1 °C του PT-1000». Μια βελτίωση MAE μικρότερη από την ακρίβεια του αισθητήρα δεν
# μπορεί να αλλάξει καμία απόφαση — όσο «στατιστικά σημαντική» κι αν είναι. Το gate το απαιτεί ρητά.
SENSOR_ACCURACY_C = 0.10


def summarise(res: pd.DataFrame) -> pd.DataFrame:
    """Ένα skill ανά (ορίζοντα, μοντέλο): σταθμισμένο MAE σε όλα τα έτη, και δύο skill scores.

    Το gate ΔΕΝ κρίνεται από τον μέσο όρο: ένα +0,7 % στον μέσο μπορεί να είναι θόρυβος ενός έτους.
    Κρίνεται από **ζευγαρωτή σύγκριση ανά έτος** (sign test + bootstrap CI της διάμεσης βελτίωσης)
    ΚΑΙ από το αν η βελτίωση ξεπερνά την ακρίβεια του αισθητήρα.
    """
    g = (res.groupby(["horizon_d", "model", "kind"])
            .apply(lambda d: pd.Series({
                "n": int(d.n.sum()),
                "years": int(d.year.nunique()),
                "mae": float(np.average(d.mae, weights=d.n)),
                "rmse": float(np.average(d.rmse, weights=d.n)),
                "bias": float(np.average(d.bias, weights=d.n)),
                "mae_worst_year": float(d.mae.max()),
            }), include_groups=False)
            .reset_index())
    for h, gh in g.groupby("horizon_d"):
        pers = float(gh.loc[gh.model == "persistence", "mae"].iloc[0])
        best_base = float(gh.loc[gh.kind == "baseline", "mae"].min())
        best_name = gh.loc[gh.kind == "baseline", "mae"].idxmin()
        g.loc[g.horizon_d == h, "skill_vs_persistence"] = 1 - g.loc[g.horizon_d == h, "mae"] / pers
        g.loc[g.horizon_d == h, "skill_vs_best_baseline"] = 1 - g.loc[g.horizon_d == h, "mae"] / best_base
        g.loc[g.horizon_d == h, "best_baseline"] = g.loc[best_name, "model"]
    # ---- ζευγαρωτή σύγκριση ανά έτος (ο πραγματικός έλεγχος)
    from scipy import stats
    per_year = res.pivot_table(index=["horizon_d", "year"], columns="model", values="mae")
    for i, row in g.iterrows():
        if row.kind != "learned":
            continue
        gy = per_year.loc[row.horizon_d]
        d = (gy[row.best_baseline] - gy[row.model]) / gy[row.best_baseline] * 100
        d = d.dropna()
        boot = np.array([np.median(C.rng("gate_ci", row.horizon_d, row.model, k).choice(d.to_numpy(), len(d)))
                         for k in range(2000)])
        g.loc[i, "years_won"] = int((d > 0).sum())
        g.loc[i, "years_tested"] = int(len(d))
        g.loc[i, "median_gain_pct"] = float(np.median(d))
        g.loc[i, "gain_ci_lo_pct"] = float(np.percentile(boot, 2.5))
        g.loc[i, "gain_ci_hi_pct"] = float(np.percentile(boot, 97.5))
        g.loc[i, "sign_test_p"] = float(stats.binomtest(int((d > 0).sum()), len(d), 0.5).pvalue)
        g.loc[i, "mae_gain_c"] = float(gy[row.best_baseline].mean() - gy[row.model].mean())

    # M-01 + υλικότητα. Τρεις καταστάσεις, όχι δύο: «δεν νικά», «νικά αλλά δεν μετράει», «νικά».
    def gate(r):
        if r.kind != "learned":
            return "baseline"
        if not (r.gain_ci_lo_pct > 0 and r.sign_test_p < 0.05):
            return "shadow_not_significant"
        if abs(r.mae_gain_c) < SENSOR_ACCURACY_C:
            return "shadow_immaterial"
        return "candidate_active"

    g["gate_status"] = g.apply(gate, axis=1)
    return g.round(4)


def figure(summary: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.6))
    piv = summary.pivot_table(index="horizon_d", columns="model", values="mae")
    order = ["climatology", "persistence", "anomaly_persistence", "damped_anomaly", "ridge", "hgb"]
    for m in [c for c in order if c in piv.columns]:
        axes[0].plot(piv.index, piv[m], marker="o",
                     ls="--" if m in ("ridge", "hgb") else "-", label=m)
    axes[0].set_xlabel("ορίζοντας (ημέρες)"); axes[0].set_ylabel("MAE (°C)")
    axes[0].set_title("Ποιος προβλέπει καλύτερα — walk-forward 1997–2026")
    axes[0].legend(fontsize=8); axes[0].grid(alpha=.3)

    sk = summary[summary.kind == "learned"].pivot_table(index="horizon_d", columns="model",
                                                        values="skill_vs_best_baseline")
    for m in sk.columns:
        axes[1].plot(sk.index, 100 * sk[m], marker="s", label=m)
    axes[1].axhline(0, color="k", lw=1)
    axes[1].set_xlabel("ορίζοντας (ημέρες)")
    axes[1].set_ylabel("skill ως προς το ΚΑΛΥΤΕΡΟ baseline (%)")
    axes[1].set_title("Πάνω από το 0 = μαθαίνει κάτι πραγματικό")
    axes[1].legend(fontsize=8); axes[1].grid(alpha=.3)
    fig.suptitle("ΜΟΝΤΕΛΟ (reanalysis r04c07, 19,5 km από τον μυχό) — μεθοδολογικό τεστ, όχι πρόγνωση θάλασσας",
                 fontsize=9)
    fig.tight_layout()
    fig.savefig(FIG / "m2_skill.png", dpi=130)
    plt.close(fig)


def main() -> int:
    s = target_series()
    print(f"σειρά-στόχος: {s.index.min().date()} → {s.index.max().date()}  n={len(s)}  κελί={CELL}")
    res, imp, diag = walk_forward(s)
    summary = summarise(res)
    res.round(4).to_csv(OUT / "m2_baselines.csv", index=False)
    summary.to_csv(OUT / "m2_learned_skill.csv", index=False)
    if len(imp):
        imp.round(5).to_csv(OUT / "m2_feature_importance.csv", index=False)
    diag.to_csv(OUT / "m2_walkforward_diag.csv", index=False)
    figure(summary)

    print("\nMAE (°C) ανά ορίζοντα — walk-forward, σταθμισμένο σε όλα τα έτη")
    print(summary.pivot_table(index="horizon_d", columns="model", values="mae").round(3).to_string())
    print("\nΖΕΥΓΑΡΩΤΗ σύγκριση ανά έτος — ο πραγματικός έλεγχος:")
    print(f"  {'h':>3} {'μοντέλο':<6} {'έτη που νικά':>12} {'διάμεση':>9} {'95% CI':>16} "
          f"{'p':>8} {'κέρδος MAE':>11}  gate")
    for _, r in summary[summary.kind == "learned"].iterrows():
        print(f"  {r.horizon_d:>3} {r.model:<6} {int(r.years_won):>5}/{int(r.years_tested):<6} "
              f"{r.median_gain_pct:>8.2f} % [{r.gain_ci_lo_pct:+.2f}, {r.gain_ci_hi_pct:+.2f}] "
              f"{r.sign_test_p:>8.4f} {r.mae_gain_c:>10.3f} °C  {r.gate_status}")
    print(f"  (υλικότητα: κέρδος < {SENSOR_ACCURACY_C} °C = ακρίβεια PT-1000 ⇒ shadow_immaterial)")
    print(f"\npurge gap: {diag.purge_gap_d.min()}–{diag.purge_gap_d.max()} ημέρες "
          f"(τ = {diag.tau_days.min():.1f}–{diag.tau_days.max():.1f})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
