"""
a5_olth_deep.py — η ΜΟΝΗ πραγματική σειρά μετρήσεων που έχουμε, δουλεμένη σωστά.

Ερώτηση: τι αντέχει να πει το αρχείο ΟΛΘ (τα πλήθη —γραμμές, δειγματοληψίες, σταθμοί, εύρος—
μετριούνται από το CSV στο τρέξιμο και ΔΕΝ γράφονται εδώ· 2026-09-07: 1.344 τιμές σε 21 δειγματοληψίες) και τι ΔΕΝ αντέχει να πει — με νούμερο για το «δεν αντέχει».

Πέντε σκέλη:
  1. Τάσεις 2014–2024 ανά παράμετρο. Η δειγματοληψία είναι ~2/έτος και εποχική, οπότε
     seasonal Mann-Kendall (Hirsch & Slack 1984) με δύο εποχές (θερμή Απρ–Ιούλ,
     ψυχρή Οκτ–Δεκ· τα n ανά εποχή στο a5_trends.csv) + seasonal Sen slope + CI. Μαζί: ΕΛΑΧΙΣΤΗ ΑΝΙΧΝΕΥΣΙΜΗ ΤΑΣΗ (MDT)
     με Monte Carlo — «καμία τάση» χωρίς MDT δεν είναι αποτέλεσμα.
  2. Διαφορές σταθμών: Friedman (blocked ανά δειγματοληψία) + Kendall's W + Kruskal.
     ΠΡΙΝ: έλεγχος ταυτότητας σταθμού — υπάρχουν labels μόνο σε 2 εκθέσεις και συγκρούονται.
  3. Censored μέταλλα: ROS (Helsel & Cohn 1988) + Kaplan-Meier αντί για substitution.
     Και το κριτήριο που μετράει πραγματικά: πού κάθεται το DL σε σχέση με τα detects.
  4. Φυσική των δύο QC ευρημάτων: Garcia & Gordon (1992) [Benson & Krause] για το DO,
     ανθρακικό σύστημα (Lueker 2000 / Dickson 1990) για το pH 9,0 του 2024-07-08.
  5. Αλλαγές μεθόδου: μετακινούνται οι τιμές όταν αλλάζει η στήλη `method`;

ΤΙ ΕΙΝΑΙ ΜΕΤΡΗΣΗ: όλα τα παραπάνω βγαίνουν από `data/curated/observations.csv` — ΜΕΤΡΗΣΕΙΣ.
ΤΙ ΕΙΝΑΙ ΜΟΝΤΕΛΟ: μόνο (α) η αλατότητα που μπαίνει στον υπολογισμό κορεσμού DO και (β) ο
έλεγχος εποχικότητας με τη θερμοκρασία Copernicus. Και τα δύο σημαδεύονται `ΜΟΝΤ` στις εξόδους
και δίνονται ΚΑΙ ως εύρος ευαισθησίας, ώστε το συμπέρασμα να μην εξαρτάται από το μοντέλο.

Έξοδοι: data/derived/patterns/a5_*.csv, docs/assets/patterns/a5_*.png
Τρέξιμο:  $VENV tools/analysis/a5_olth_deep.py    (από τη ρίζα του repo)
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
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

warnings.filterwarnings("ignore", category=RuntimeWarning)
# Καμία μοιρασμένη γεννήτρια εδώ: κάθε Monte Carlo παίρνει δικό της RNG από το ΟΝΟΜΑ του
# υπολογισμού (C.rng, common.py). Πριν (έως 2026-09-07) υπήρχε ένα κοινό RNG(20260907) και η
# σειρά των κλήσεων μετακινούσε το 3ο σημαντικό ψηφίο κάθε MDT/p_perm — audit «fixer».
PRE23: dict[str, tuple[float, float]] = {}  # παράμετρος → (Sen 2014–2022, p) για τα σχήματα
OUT, FIG = C.OUT_DIR, C.FIG_DIR
HIST = C.EXT / "temperature-history"
HIST_S = C.EXT / "salinity-history"

# Εποχές: η δειγματοληψία είναι δύο φορές τον χρόνο, θερμή και ψυχρή. Μήνας-του-έτους ΔΕΝ
# χρησιμοποιείται ως εποχή (Ιούλιος n=1, Οκτώβριος n=1 — δεν ορίζεται μέσος).
SEASON = {4: "warm", 5: "warm", 6: "warm", 7: "warm", 10: "cold", 11: "cold", 12: "cold"}

PARAMS = ["temp_c", "ph", "do_mg_l", "do_pct", "tss_mg_l", "tph_ug_l",
          "as_ug_l", "ba_ug_l", "cd_ug_l", "co_ug_l", "cr_ug_l",
          "cu_ug_l", "mn_ug_l", "ni_ug_l", "pb_ug_l", "zn_ug_l"]
METALS = ["as_ug_l", "ba_ug_l", "cd_ug_l", "co_ug_l", "cr_ug_l",
          "cu_ug_l", "mn_ug_l", "ni_ug_l", "pb_ug_l", "zn_ug_l"]
GR = {"temp_c": "Θερμοκρασία (°C)", "ph": "pH", "do_mg_l": "Διαλυμένο οξυγόνο (mg/L)",
      "do_pct": "Κορεσμός O₂ (%, όπως αναφέρθηκε)", "do_sat_s38": "Κορεσμός O₂ (%, S=38)",
      "tss_mg_l": "Αιωρούμενα στερεά (mg/L)", "tph_ug_l": "Υδρογονάνθρακες (µg/L)",
      "ba_ug_l": "Βάριο (µg/L)", "zn_ug_l": "Ψευδάργυρος (µg/L)", "mn_ug_l": "Μαγγάνιο (µg/L)"}


# ═════════════════════════════════════════════════════════ 0. φόρτωση (ΟΛΕΣ οι γραμμές)
def olth_all() -> pd.DataFrame:
    """Όλες οι γραμμές ΟΛΘ — ΜΕ τα censored και ΜΕ τα qc='suspect'. Το C.olth() τα πετάει,
    αλλά τα σκέλη 3/4/5 τα χρειάζονται ακριβώς αυτά."""
    o = C.observations()
    o = o[o.source == "olth"].copy()
    o["month"] = o.time.dt.month
    o["year"] = o.time.dt.year
    o["season"] = o.month.map(SEASON)
    o["t_dec"] = (o.time - pd.Timestamp("2014-01-01")).dt.days / 3652.5  # δεκαετίες
    o["censored"] = o.censor.eq("<")
    if o.season.isna().any():
        raise RuntimeError(f"μήνας εκτός εποχών: {sorted(o.loc[o.season.isna(), 'month'].unique())}")
    return o


# ═════════════════════════════════════════════════════════ 1. φυσική: κορεσμός O₂
def o2sat_mgL(T, S):
    """Διαλυτότητα O₂ σε ισορροπία με τον αέρα (1 atm, 100 % υγρασία), mg/L.
    Garcia & Gordon (1992), προσαρμογή στα δεδομένα Benson & Krause (1984), συντελεστές mL/L."""
    T = np.asarray(T, float); S = np.asarray(S, float)
    Ts = np.log((298.15 - T) / (273.15 + T))
    A = [2.00907, 3.22014, 4.05010, 4.94457, -2.56847e-1, 3.88767]
    B = [-6.24523e-3, -7.37614e-3, -1.03410e-2, -8.17083e-3]
    C0 = -4.88682e-7
    lnC = (A[0] + A[1] * Ts + A[2] * Ts**2 + A[3] * Ts**3 + A[4] * Ts**4 + A[5] * Ts**5
           + S * (B[0] + B[1] * Ts + B[2] * Ts**2 + B[3] * Ts**3) + C0 * S**2)
    return np.exp(lnC) * 1.42903  # mL/L → mg/L (πυκνότητα O₂ στα STP)


# ═════════════════════════════════════════════════════════ 1b. φυσική: ανθρακικό σύστημα
def _carb_K(T_c, S):
    """K1,K2 Lueker et al. (2000) total scale· KB Dickson (1990)· Kw Millero (1995)."""
    T = T_c + 273.15; lnT = np.log(T); sqS = np.sqrt(S)
    pK1 = 3633.86 / T - 61.2172 + 9.6777 * lnT - 0.011555 * S + 0.0001152 * S**2
    pK2 = 471.78 / T + 25.9290 - 3.16967 * lnT - 0.01781 * S + 0.0001122 * S**2
    lnKB = ((-8966.90 - 2890.53 * sqS - 77.942 * S + 1.728 * S**1.5 - 0.0996 * S**2) / T
            + 148.0248 + 137.1942 * sqS + 1.62142 * S
            + (-24.4344 - 25.085 * sqS - 0.2474 * S) * lnT + 0.053105 * sqS * T)
    lnKw = (148.9652 - 13847.26 / T - 23.6521 * lnT
            + (-5.977 + 118.67 / T + 1.0495 * lnT) * sqS - 0.01615 * S)
    return 10.0**(-pK1), 10.0**(-pK2), np.exp(lnKB), np.exp(lnKw)


def dic_from_ta_ph(TA_umolkg, pH_total, T_c, S):
    """DIC (µmol/kg) από ολική αλκαλικότητα και pH (total scale)."""
    K1, K2, KB, Kw = _carb_K(T_c, S)
    h = 10.0**(-np.asarray(pH_total, float))
    TB = 0.0004157 * S / 35.0                       # Uppström (1974), mol/kg
    CA = np.asarray(TA_umolkg, float) * 1e-6 - TB / (1.0 + h / KB) - Kw / h + h
    return CA * (h * h + K1 * h + K1 * K2) / (K1 * h + 2.0 * K1 * K2) * 1e6


# ═════════════════════════════════════════════════════════ 2. seasonal Mann-Kendall
def _mk_S_var(x):
    """S και Var(S) του Mann-Kendall με διόρθωση ισοβαθμιών, για μία εποχή."""
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    n = len(x)
    if n < 3:
        return 0.0, 0.0, n
    S = float(np.sum(np.sign(x[None, :] - x[:, None])[np.triu_indices(n, 1)]))
    _, cnt = np.unique(x, return_counts=True)
    tie = float(np.sum(cnt * (cnt - 1) * (2 * cnt + 5)))
    var = (n * (n - 1) * (2 * n + 5) - tie) / 18.0
    return S, var, n


def _pairwise_slopes(t, x):
    t = np.asarray(t, float); x = np.asarray(x, float)
    ok = ~np.isnan(x)
    t, x = t[ok], x[ok]
    i, j = np.triu_indices(len(x), 1)
    dt = t[j] - t[i]
    good = dt != 0
    return (x[j] - x[i])[good] / dt[good]


def seasonal_kendall(df, tcol, vcol, *key, scol="season", n_perm=20000, alpha=0.05):
    """Hirsch & Slack (1984). Επιστρέφει S, Var, z, p (κανονική προσέγγιση ΚΑΙ permutation),
    seasonal Sen slope (median των εντός-εποχής pairwise slopes) και CI κατά Gilbert (1987).

    Το `key` ονομάζει τη σειρά (π.χ. `"campaign_mean", "temp_c"`) και είναι ΥΠΟΧΡΕΩΤΙΚΟ: από
    αυτό βγαίνει ο RNG του permutation test, ώστε το p_perm να μην εξαρτάται από το πότε
    καλείται η συνάρτηση μέσα στο script (C.rng, docs/24 §2.8)."""
    S_tot = var_tot = 0.0
    slopes, per_season, obs = [], [], []
    for s, g in df.groupby(scol):
        g = g.dropna(subset=[vcol]).sort_values(tcol)
        S, var, n = _mk_S_var(g[vcol].values)
        S_tot += S; var_tot += var
        sl = _pairwise_slopes(g[tcol].values, g[vcol].values)
        slopes.append(sl)
        per_season.append((s, n, S, round(float(np.median(sl)), 6) if len(sl) else np.nan))
        obs.append(g[[tcol, vcol]].values)
    slopes = np.concatenate(slopes) if slopes else np.array([])
    n_tot = int(sum(p[1] for p in per_season))
    if var_tot <= 0 or len(slopes) == 0:
        return dict(n=n_tot, S=S_tot, var=var_tot, z=np.nan, p_normal=np.nan, p_perm=np.nan,
                    slope=np.nan, lo=np.nan, hi=np.nan, seasons=per_season)
    z = (S_tot - np.sign(S_tot)) / np.sqrt(var_tot)
    p_norm = 2 * (1 - stats.norm.cdf(abs(z)))
    # permutation: ανακάτεμα των τιμών μέσα σε κάθε εποχή (H0: καμία μονότονη τάση)
    rg = C.rng("seasonal_kendall", n_perm, *key)
    cnt = 0
    for _ in range(n_perm):
        Sp = 0.0
        for arr in obs:
            v = rg.permutation(arr[:, 1])
            Sp += _mk_S_var(v)[0]
        cnt += abs(Sp) >= abs(S_tot)
    p_perm = C.perm_p_from_counts(int(cnt), n_perm)   # (b+1)/(B+1) — βλ. common.perm_p
    slope = float(np.median(slopes))
    Np = len(slopes)
    Ca = stats.norm.ppf(1 - alpha / 2) * np.sqrt(var_tot)
    ss = np.sort(slopes)
    m1 = int(np.floor((Np - Ca) / 2)); m2 = int(np.ceil((Np + Ca) / 2))
    lo = float(ss[max(m1, 0)]) if 0 <= m1 < Np else np.nan
    hi = float(ss[min(m2, Np - 1)]) if 0 <= m2 - 1 < Np else np.nan
    return dict(n=n_tot, S=S_tot, var=var_tot, z=z, p_normal=p_norm, p_perm=p_perm,
                slope=slope, lo=lo, hi=hi, seasons=per_season)


def _sk_S_fast(vals_by_season):
    S = 0.0
    for v in vals_by_season:
        S += _mk_S_var(v)[0]
    return S


def min_detectable_trend(df, tcol, vcol, *key, scol="season", power=0.80, nsim=1500, alpha=0.05):
    """Ελάχιστη ανιχνεύσιμη τάση: Monte Carlo πάνω στις ΠΡΑΓΜΑΤΙΚΕΣ ημερομηνίες δειγματοληψίας
    και στον ΠΡΑΓΜΑΤΙΚΟ θόρυβο (residuals από τον εποχικό διάμεσο, resampled). Bisection στο b
    ώστε power = 80 % με seasonal Mann-Kendall σε α = 0,05 (και σωστό πρόσημο).

    Το `key` ονομάζει τη σειρά και είναι ΥΠΟΧΡΕΩΤΙΚΟ — βλ. seasonal_kendall(). Ο ΙΔΙΟΣ RNG
    χρησιμοποιείται σε όλα τα βήματα του bisection: αλλιώς κάθε βήμα θα έβλεπε άλλον θόρυβο
    και η αναζήτηση δεν θα συνέκλινε στο ίδιο b."""
    parts, resid = [], []
    for s, g in df.groupby(scol):
        g = g.dropna(subset=[vcol]).sort_values(tcol)
        if len(g) < 3:
            continue
        v = g[vcol].values.astype(float)
        t = g[tcol].values.astype(float)
        med = np.median(v)
        # αφαίρεση και της υπάρχουσας τάσης, ώστε ο θόρυβος να μην την περιέχει
        b0 = np.median(_pairwise_slopes(t, v)) if len(v) > 1 else 0.0
        r = v - med - b0 * (t - t.mean())
        parts.append(t); resid.append(r)
    if not parts:
        return np.nan
    crit = stats.norm.ppf(1 - alpha / 2)
    var_tot = sum(_mk_S_var(np.arange(len(t)))[1] for t in parts)  # χωρίς ισοβαθμίες
    thr = crit * np.sqrt(var_tot)
    allres = np.concatenate(resid)

    rg = C.rng("min_detectable_trend", nsim, *key)

    def pwr(b):
        hits = 0
        for _ in range(nsim):
            vals = [b * (t - t.mean()) + rg.choice(allres, size=len(t), replace=True) for t in parts]
            S = _sk_S_fast(vals)
            hits += (abs(S) - 1 > thr) and (np.sign(S) == np.sign(b))
        return hits / nsim

    lo, hi = 0.0, max(1e-9, 4 * np.std(allres) / max(1e-9, (parts[0].max() - parts[0].min())))
    for _ in range(14):
        if pwr(hi) >= power:
            break
        hi *= 2
    else:
        return np.nan
    for _ in range(16):
        mid = 0.5 * (lo + hi)
        if pwr(mid) >= power:
            hi = mid
        else:
            lo = mid
    return hi


MDT_REPS = 9  # περιττό πλήθος: η διάμεσος είναι πραγματική εκτέλεση, όχι μέσος δύο


def min_detectable_trend_mc(df, tcol, vcol, *key, reps=MDT_REPS, **kw):
    """MDT ως **διάμεσος `reps` ανεξάρτητων Monte Carlo**, μαζί με το εύρος τους.

    Γιατί: μία εκτέλεση με nsim = 1.500 έχει θόρυβο ~±1,5 % — αρκετό για να μετακινήσει το ΠΡΩΤΟ
    δεκαδικό του νούμερου που τυπώνεται (7,29 / 7,35 / 7,40 σε τρεις διαφορετικές γεννήτριες).
    Ένας αριθμός που αλλάζει επειδή αλλάξαμε ονόματα RNG δεν είναι μετρήσιμο μέγεθος. Η διάμεσος
    εννέα εκτελέσεων είναι σταθερή στο πρώτο δεκαδικό, και το εύρος (`mdt_mc_lo/hi`) λέει ρητά
    πόση ακρίβεια έχει η μέθοδος — αντί να την υπονοεί η στρογγυλοποίηση (docs/24 §2.8).

    Επιστρέφει (διάμεσος, min, max) — NaN και τα τρία αν καμία εκτέλεση δεν συγκλίνει."""
    vals = [min_detectable_trend(df, tcol, vcol, *key, f"rep{i}", **kw) for i in range(reps)]
    vals = [v for v in vals if np.isfinite(v)]
    if not vals:
        return np.nan, np.nan, np.nan
    return float(np.median(vals)), float(min(vals)), float(max(vals))


# ═════════════════════════════════════════════════════════ 3. censored: ROS & Kaplan-Meier
def ros_fit(vals, cens, dls):
    """Robust ROS, Helsel & Cohn (1988) για πολλαπλά όρια ανίχνευσης.
    vals: detected τιμές (NaN όπου censored)· cens: bool· dls: όριο ανίχνευσης (μόνο censored).
    Επιστρέφει (πλήρες array τιμών με τα censored συμπληρωμένα, slope, intercept, r2)."""
    vals = np.asarray(vals, float); cens = np.asarray(cens, bool); dls = np.asarray(dls, float)
    # 58 λογοκριμένες γραμμές του αρχείου λένε «<» ΧΩΡΙΣ όριο ανίχνευσης — δεν φέρουν καμία
    # πληροφορία («κάτω από άγνωστο») και δεν μπορούν να μπουν ούτε σε ROS ούτε σε KM.
    keep = (~cens) | np.isfinite(dls)
    vals, cens, dls = vals[keep], cens[keep], dls[keep]
    det = vals[~cens]
    det = det[np.isfinite(det)]
    limits = np.unique(dls[cens])
    if len(det) < 3 or len(limits) == 0:
        return None
    d = np.concatenate([[0.0], np.sort(limits)])           # d[0]=0 < d[1] < ... < d[k]
    k = len(d) - 1
    # Διαστήματα j = 0..k, το j-οστό είναι [d[j], d[j+1]) με d[k+1] = ∞.
    PE = np.zeros(k + 2)                                   # PE[k+1] = 0, PE[0] = 1
    A = np.zeros(k + 1, int); B = np.zeros(k + 1, int); Cn = np.zeros(k + 1, int)
    for j in range(0, k + 1):
        hi = d[j + 1] if j < k else np.inf
        A[j] = int(np.sum((det >= d[j]) & (det < hi)))
        B[j] = int(np.sum(det < d[j]) + np.sum(cens & (dls <= d[j])))
        Cn[j] = int(np.sum(cens & (dls == d[j]))) if j >= 1 else 0
    for j in range(k, 0, -1):
        denom = A[j] + B[j]
        PE[j] = PE[j + 1] + (A[j] / denom) * (1 - PE[j + 1]) if denom else PE[j + 1]
    PE[0] = 1.0                                            # όλα ξεπερνούν το 0
    pp_det, idx_det = [], []
    order = np.argsort(vals, kind="stable")
    for j in range(0, k + 1):
        hi = d[j + 1] if j < k else np.inf
        sel = [i for i in order if (not cens[i]) and d[j] <= vals[i] < hi]
        for r, i in enumerate(sel, start=1):
            pp_det.append((1 - PE[j]) + (PE[j] - PE[j + 1]) * r / (A[j] + 1))
            idx_det.append(i)
    pp_cen, idx_cen = [], []
    for j in range(1, k + 1):
        sel = [i for i in range(len(vals)) if cens[i] and dls[i] == d[j]]
        for r, i in enumerate(sel, start=1):
            pp_cen.append((1 - PE[j]) * r / (Cn[j] + 1))
            idx_cen.append(i)
    pp_det = np.clip(np.array(pp_det), 1e-6, 1 - 1e-6)
    pp_cen = np.clip(np.array(pp_cen), 1e-6, 1 - 1e-6)
    if len(pp_det) < 3:
        return None
    y = np.log(vals[idx_det]); x = stats.norm.ppf(pp_det)
    sl, ic, r, _, _ = stats.linregress(x, y)
    out = np.array(vals, float)
    if len(pp_cen):
        out[idx_cen] = np.exp(ic + sl * stats.norm.ppf(pp_cen))
    return out, sl, ic, r**2


def km_left_stats(vals, cens, dls):
    """Kaplan-Meier αριστερά-λογοκριμένων. Επιστρέφει dict με median/mean και το αν ορίζονται."""
    vals = np.asarray(vals, float); cens = np.asarray(cens, bool); dls = np.asarray(dls, float)
    keep = (~cens) | np.isfinite(dls)        # «<» χωρίς όριο = μηδέν πληροφορία, εκτός
    vals, cens, dls = vals[keep], cens[keep], dls[keep]
    obs = np.where(cens, dls, vals)
    fin = np.isfinite(obs)                   # φραγή: NaN στο obs έκανε τον βρόχο ατέρμονα
    vals, cens, dls, obs = vals[fin], cens[fin], dls[fin], obs[fin]
    if len(obs) == 0 or not np.any(~cens):
        return dict(median=np.nan, mean=np.nan, defined=False, n_used=int(len(obs)),
                    reason="καμία χρησιμοποιήσιμη τιμή")
    M = float(np.nanmax(obs)) + 1.0
    y = M - obs
    event = (~cens).astype(int)
    o = np.lexsort((-event, y))
    y, event = y[o], event[o]
    n = len(y); at_risk = n; surv = 1.0
    ts, ss = [], []
    i = 0
    while i < n:
        t = y[i]
        same = y == t
        d = int(np.sum(same & (event == 1)))
        c = int(np.sum(same))
        if d > 0 and at_risk > 0:
            surv *= (1 - d / at_risk)
            ts.append(t); ss.append(surv)
        at_risk -= c
        i += c
    if not ts:
        return dict(median=np.nan, mean=np.nan, defined=False, n_used=int(len(obs)),
                    reason="καμία ανιχνευμένη τιμή")
    ts = np.array(ts); ss = np.array(ss)
    # στην αρχική κλίμακα: x = M - t (φθίνον t ⇒ αύξον x)· S(t)=P(Y>t)=P(X < M-t)
    xs = M - ts                                    # φθίνουσα σειρά
    Fx = ss                                        # P(X < xs)
    order = np.argsort(xs)
    xs, Fx = xs[order], Fx[order]
    # median: το μικρότερο x με F(x) >= 0.5
    ok = np.where(Fx >= 0.5)[0]
    if len(ok) == 0:
        return dict(median=np.nan, mean=np.nan, defined=False, n_used=int(len(obs)),
                    reason="η KM δεν φτάνει F=0,5 — ο διάμεσος βρίσκεται μέσα στη λογοκριμένη ζώνη")
    med = float(xs[ok[0]])
    lowest_det = float(np.nanmin(vals[~cens])) if np.any(~cens) else np.nan
    mean = float(np.sum(np.diff(np.concatenate([[0.0], Fx])) * xs))  # κατά προσέγγιση
    return dict(median=med, mean=mean, defined=True, reason="", n_used=int(len(obs)),
                lowest_detect=lowest_det)


def uncensored_span(o: pd.DataFrame, p: str, min_campaigns: int = 6):
    """Το μεγαλύτερο συνεχόμενο διάστημα δειγματοληψιών ΧΩΡΙΣ καμία λογοκριμένη τιμή.
    Εκεί —και μόνο εκεί— μια τάση μιας λογοκριμένης παραμέτρου είναι τάση του νερού και όχι
    τάση του οργάνου, γιατί όλες οι τιμές είναι πραγματικοί αριθμοί."""
    g = o[o.parameter == p]
    per = g.groupby("time").censored.sum()
    best, cur = [], []
    for t, nc in per.items():
        if nc == 0:
            cur.append(t)
        else:
            best, cur = (cur if len(cur) > len(best) else best), []
    best = cur if len(cur) > len(best) else best
    if len(best) < min_campaigns:
        return None, best
    d = (g[g.time.isin(best)].groupby("time", as_index=False)
          .agg(value=("value", "mean"), n_st=("value", "size")))
    d["season"] = d.time.dt.month.map(SEASON)
    d["t_dec"] = (d.time - pd.Timestamp("2014-01-01")).dt.days / 3652.5
    return d, best


def recensored_count(o: pd.DataFrame, p: str) -> tuple[pd.DataFrame, float]:
    """Στατιστικό ανθεκτικό στη μετακίνηση του ορίου ανίχνευσης (Helsel 2005 §9):
    ξανα-λογοκρίνουμε ΟΛΗ τη σειρά στο ΜΕΓΑΛΥΤΕΡΟ όριο που εμφανίστηκε ποτέ, και μετράμε
    σε πόσους από τους 4 σταθμούς η τιμή το ξεπέρασε. Έτσι μια «πτώση» δεν μπορεί να είναι
    αλλαγή οργάνου. Επιστρέφει (πίνακας ανά δειγματοληψία, το κοινό όριο)."""
    g = o[o.parameter == p]
    dl = g.detection_limit.astype(float)
    common = float(np.nanmax(dl)) if np.isfinite(dl).any() else np.nan
    if not np.isfinite(common):
        return pd.DataFrame(), np.nan
    ok = (~g.censored) & g.value.notna() & (g.value >= common)
    r = (g.assign(above=ok.astype(int))
          .groupby("time", as_index=False)
          .agg(value=("above", "sum"), n_st=("above", "size")))
    r["season"] = r.time.dt.month.map(SEASON)
    r["t_dec"] = (r.time - pd.Timestamp("2014-01-01")).dt.days / 3652.5
    return r, common


def censor_diagnostics(o: pd.DataFrame) -> pd.DataFrame:
    """Ανά παράμετρο: πόσο λογοκριμένη είναι, ΠΟΥ κάθεται το όριο ανίχνευσης σε σχέση με ό,τι
    όντως μετρήθηκε, και αν είναι πράγματι εκτιμήσιμη. Ο εμπειρικός κανόνας «< 80 % censored»
    ΔΕΝ αρκεί: το αρσενικό τον περνάει (75 %) και όμως κάθε «<» του κάθεται 20–100× πάνω από
    τη μεγαλύτερη τιμή που έχει μετρηθεί ποτέ — δηλαδή δεν περιορίζει τίποτα."""
    rows = []
    for p in METALS + ["tph_ug_l", "tss_mg_l"]:
        g = o[o.parameter == p]
        det = g.loc[~g.censored, "value"].dropna().values
        cens = g.censored.values
        dls = g.detection_limit.values.astype(float)
        n, nc = len(g), int(cens.sum())
        pct = 100 * nc / n
        n_nodl = int(np.sum(cens & ~np.isfinite(dls)))
        dl_c = dls[cens & np.isfinite(dls)]
        above = float(np.mean(dl_c > det.max())) * 100 if len(det) and len(dl_c) else np.nan
        above_med = float(np.mean(dl_c > np.median(det))) * 100 if len(det) and len(dl_c) else np.nan
        rows.append(dict(
            parameter=p, n=n, n_detect=n - nc, censored_pct=round(pct, 1),
            detect_min=np.nanmin(det) if len(det) else np.nan,
            detect_median=float(np.median(det)) if len(det) else np.nan,
            detect_max=np.nanmax(det) if len(det) else np.nan,
            dl_min=np.nanmin(dl_c) if len(dl_c) else np.nan,
            dl_max=np.nanmax(dl_c) if len(dl_c) else np.nan,
            dl_ratio=round(float(np.nanmax(dl_c) / np.nanmin(dl_c)), 1) if len(dl_c) else np.nan,
            pct_DL_above_max_detect=round(above, 1),
            pct_DL_above_median_detect=round(above_med, 1),
            n_distinct_DL=int(len(np.unique(dl_c))) if len(dl_c) else 0,
            n_censored_without_DL=n_nodl, n_methods=int(g.method.nunique()),
            rule80_passes=bool(pct < 80),
            pooled_estimable=bool(pct < 80 and np.isfinite(above) and above < 50),
            # ── M6: ο ΜΗΧΑΝΙΣΜΟΣ της λογοκρισίας. Το DL αλλάζει μαζί με τη μέθοδο, και η
            # μέθοδος αλλάζει μαζί με το έτος. ROS/Kaplan-Meier απαιτούν ρητά censoring
            # ΑΝΕΞΑΡΤΗΤΟ από την τιμή· εδώ δεν είναι — είναι ντετερμινιστική συνάρτηση του
            # έτους. Άρα καμία εκτίμηση δεν επιτρέπει δήλωση για ΜΕΤΑΒΟΛΗ ΣΤΟΝ ΧΡΟΝΟ.
            detects_by_era=" | ".join(
                f"{str(mth)[:26]} {gm.time.min().date()}→{gm.time.max().date()}: "
                f"{int((~gm.censored).sum())}/{len(gm)} detects "
                f"({100 * gm.censored.mean():.0f} % cens)"
                for mth, gm in g.sort_values("time").groupby("method", sort=False)),
            n_eras=int(g.method.nunique()),
            pct_detects_in_top_era=round(
                100 * g[~g.censored].groupby("method").size().max() / max((~g.censored).sum(), 1), 1)
            if (~g.censored).any() else np.nan))
    return pd.DataFrame(rows)


# ═════════════════════════════════════════════════════════ 4. μοντέλο στις ημερομηνίες ΟΛΘ
def model_at_campaigns(dates) -> pd.DataFrame:
    """thetao/so του Copernicus (ΜΟΝΤΕΛΟ) στο inner_nearest (r04c07) για τις 20 ημερομηνίες.
    2019+ από τα κανονικά αρχεία· 2014–2018 από τα *-history (3,97 M γραμμές, 2 depth levels)."""
    cache = OUT / "a5_model_at_campaigns.csv"
    if cache.exists():
        m = pd.read_csv(cache, parse_dates=["time"])
        if set(pd.to_datetime(dates)) <= set(m.time):
            return m
    cid = C.CELLS["inner_nearest"]["cell_id"]
    lat, lon = C.CELLS["inner_nearest"]["lat"], C.CELLS["inner_nearest"]["lon"]
    want = pd.to_datetime(pd.Index(dates))
    rows = []
    for var in ("thetao", "so"):
        d = C.load(var)
        d = d[(d.cell_id == cid) & d.time.isin(want)][["time", var]]
        rows.append(d.set_index("time")[var])
    new = pd.concat(rows, axis=1).reset_index()
    missing = sorted(set(want) - set(new.time))
    if missing:
        hist = []
        for var, folder in (("thetao", HIST), ("so", HIST_S)):
            f = sorted(folder.glob("*.csv"))
            if not f:
                raise FileNotFoundError(f"λείπει το history CSV στο {folder}")
            chunks = []
            for ch in pd.read_csv(f[0], parse_dates=["time"], chunksize=1_000_000):
                ch = ch[np.isclose(ch.latitude, lat, atol=1e-3) & np.isclose(ch.longitude, lon, atol=1e-3)
                        & np.isclose(ch.depth, C.DEPTH_M, atol=1e-4) & ch.time.isin(missing)]
                if len(ch):
                    chunks.append(ch[["time", var]])
            hist.append(pd.concat(chunks).set_index("time")[var])
        new = pd.concat([new.set_index("time"), pd.concat(hist, axis=1)]).sort_index().reset_index()
    new = new.rename(columns={"index": "time"})
    new["cell_id"] = cid
    new["source"] = "copernicus_reanalysis_MODEL"
    new.to_csv(cache, index=False)
    return new


# ═════════════════════════════════════════════════════════════════════════ ΤΡΕΞΙΜΟ
def main() -> None:
    o = olth_all()
    piv = o.pivot_table(index=["time", "station_id"], columns="parameter", values="value").reset_index()
    # Το pivot γίνεται στο `station_id` (ποτέ NaN)· το `station_key` έρχεται με merge και μένει
    # NaN στις 192 γραμμές των εκθέσεων 2023-2024 που δεν δίνουν θέση (E-07).
    piv = piv.merge(o[["time", "station_id", "station_key"]].drop_duplicates(),
                    on=["time", "station_id"], how="left")
    piv["month"] = piv.time.dt.month
    piv["season"] = piv.month.map(SEASON)
    piv["t_dec"] = (piv.time - pd.Timestamp("2014-01-01")).dt.days / 3652.5
    camp = sorted(o.time.unique())
    print(f"ΟΛΘ: {len(o)} γραμμές, {len(camp)} δειγματοληψίες, {o.station_id.nunique()} σταθμοί, "
          f"{camp[0].date()} → {camp[-1].date()}")

    mdl = model_at_campaigns(camp)
    n_camp = len(camp)
    print(f"μοντέλο (ΜΟΝΤ) στις ημερομηνίες ΟΛΘ: {len(mdl)}/{n_camp} ημέρες, κελί {mdl.cell_id.iloc[0]}")

    # ── 0. σχεδιασμός δειγματοληψίας: το πρόβλημα πριν από κάθε τάση ──────────────
    cm = (o.groupby("time").agg(n_rows=("value", "size")).reset_index())
    cm["month"] = cm.time.dt.month
    cm["doy"] = cm.time.dt.dayofyear
    cm["year"] = cm.time.dt.year
    cm["season"] = cm.month.map(SEASON)
    warm = cm[cm.season == "warm"]
    tau_doy, p_doy = stats.kendalltau(warm.year, warm.doy)
    sl_doy = float(np.median(_pairwise_slopes(warm.year.values.astype(float), warm.doy.values.astype(float))))
    # πόσο ζεσταίνεται η θάλασσα ανά ημέρα την άνοιξη — από το ΜΟΝΤΕΛΟ (ΜΟΝΤ), 2019–2025
    th = C.at(C.load("thetao"), "inner_nearest")
    th = th[th.time.dt.month.isin([4, 5, 6, 7])]
    grad = float(np.polyfit(th.time.dt.dayofyear, th.thetao, 1)[0])   # °C/ημέρα
    design = pd.DataFrame([dict(
        metric="warm_season_sampling_drift", tau_year_vs_doy=round(tau_doy, 3), p=round(p_doy, 4),
        sen_slope_days_per_year=round(sl_doy, 2), n_warm=len(warm),
        model_spring_gradient_C_per_day=round(grad, 4),
        artefact_C_per_decade=round(sl_doy * 10 * grad, 2),
        note="ΜΟΝΤ μόνο για το gradient· η μετατόπιση ημερομηνίας είναι ΜΕΤΡΗΣΗ (ημερολόγιο εκθέσεων)")])
    design.to_csv(OUT / "a5_sampling_design.csv", index=False)
    print(f"\n[0] μετατόπιση ημερομηνίας θερμής δειγματοληψίας: {sl_doy:+.2f} ημέρες/έτος "
          f"(τ={tau_doy:+.2f}, p={p_doy:.3f}); gradient άνοιξης {grad:.3f} °C/ημέρα (ΜΟΝΤ) "
          f"⇒ ψευδο-τάση {sl_doy*10*grad:+.2f} °C/δεκαετία")

    # ── 1. ανακατασκευή κορεσμού O₂ (πριν από τις τάσεις — το do_pct είναι λάθος βάση) ──
    mm = mdl.set_index("time")
    piv["model_so"] = piv.time.map(mm["so"])
    piv["model_thetao"] = piv.time.map(mm["thetao"])
    piv["cs_fresh"] = o2sat_mgL(piv.temp_c, 0.0)
    piv["cs_s38"] = o2sat_mgL(piv.temp_c, 38.0)
    piv["cs_model"] = o2sat_mgL(piv.temp_c, piv.model_so)
    piv["cs_implied"] = piv.do_mg_l / (piv.do_pct / 100.0)
    piv["do_sat_fresh"] = 100 * piv.do_mg_l / piv.cs_fresh
    piv["do_sat_s38"] = 100 * piv.do_mg_l / piv.cs_s38
    piv["do_sat_model"] = 100 * piv.do_mg_l / piv.cs_model
    piv["err_fresh"] = 100 * (piv.cs_implied / piv.cs_fresh - 1)
    piv["err_s38"] = 100 * (piv.cs_implied / piv.cs_s38 - 1)

    phys = piv[["time", "station_id", "temp_c", "do_mg_l", "do_pct", "ph", "model_so",
                "cs_fresh", "cs_s38", "cs_model", "cs_implied",
                "do_sat_fresh", "do_sat_s38", "do_sat_model", "err_fresh", "err_s38"]].copy()
    phys["qc_suspect"] = phys.set_index(["time", "station_id"]).index.isin(
        o[o.qc == "suspect"].set_index(["time", "station_id"]).index)
    phys["do_halved_sat_fresh"] = 100 * (phys.do_mg_l / 2) / phys.cs_fresh
    # ── B1: ΤΟ ΔΙΑΓΝΩΣΤΙΚΟ ΔΕΝ ΞΕΧΩΡΙΖΕΙ ΔΥΟ ΥΠΟΘΕΣΕΙΣ. Και οι δύο προβλέπουν το ίδιο
    # cs_implied, γιατί cs_implied = mg/L ÷ (pct/100) είναι ένας λόγος:
    #   H1  το % βγήκε από πίνακα ΓΛΥΚΟΥ νερού· το mg/L είναι πρωτογενές  → σωστό % = do_sat_s38
    #   H2  το % είναι σωστό· το mg/L είναι ~25 % υπερεκτιμημένο          → σωστό % = do_pct (ως έχει)
    # Ο ΜΟΝΟΣ διαχωριστής είναι η καμπυλότητα του λόγου cs_fresh/cs_s38 ως προς T (λίγα %):
    # υπό H1 το err_fresh δεν πρέπει να έχει κλίση ως προς T, υπό H2 πρέπει.
    phys["sat_H1_pct_table_error"] = phys.do_sat_s38
    phys["sat_H2_conc_error"] = phys.do_pct
    phys["do_mg_l_H2_corrected"] = phys.do_mg_l * phys.cs_s38 / phys.cs_fresh
    phys["month"] = phys.time.dt.month
    phys["season_half"] = np.where(phys.month.isin([10, 11, 12, 1, 2, 3]), "cold Οκτ–Μαρ", "warm Απρ–Σεπ")
    phys.assign(time=phys.time.dt.date).round(4).to_csv(OUT / "a5_do_physics.csv", index=False)
    nf = int((phys.err_fresh.abs() < 5).sum()); ns = int((phys.err_s38.abs() < 5).sum())
    print(f"\n[1] implied Cs = do_mg_l/(do_pct/100): {nf}/{phys.cs_implied.notna().sum()} γραμμές εντός ±5 % "
          f"του Benson-Krause σε S=0 (γλυκό νερό)· μόλις {ns} εντός ±5 % σε S=38 "
          f"| median err_fresh {phys.err_fresh.median():+.1f} %, err_s38 {phys.err_s38.median():+.1f} %")

    # ── 1a. B1: οι δύο αναγνώσεις, δίπλα-δίπλα, και ο έλεγχος ισχύος του διαχωριστή ──
    cl = phys[~phys.qc_suspect].copy()
    hyp_rows = []
    for half, g in cl.groupby("season_half"):
        cmH1 = g.groupby("time").sat_H1_pct_table_error.mean()
        cmH2 = g.groupby("time").sat_H2_conc_error.mean()
        hyp_rows.append(dict(
            scope=half, n_campaigns=int(g.time.nunique()), n_rows=len(g),
            temp_min=round(float(g.temp_c.min()), 1), temp_max=round(float(g.temp_c.max()), 1),
            H1_sat_median=round(float(cmH1.median()), 1), H1_sat_min=round(float(cmH1.min()), 1),
            H1_sat_max=round(float(cmH1.max()), 1),
            H1_campaigns_over_120=int((cmH1 > 120).sum()),
            H2_sat_median=round(float(cmH2.median()), 1), H2_sat_min=round(float(cmH2.min()), 1),
            H2_sat_max=round(float(cmH2.max()), 1),
            H2_campaigns_over_120=int((cmH2 > 120).sum())))
    # ισχύς του διαχωριστή: err_fresh ~ T. Υπό H1 κλίση 0· υπό H2 η κλίση είναι η καμπυλότητα
    # του λόγου cs_fresh/cs_s38 στο εύρος θερμοκρασιών των δειγματοληψιών.
    d = cl.dropna(subset=["err_fresh", "temp_c"])
    lr = stats.linregress(d.temp_c, d.err_fresh)
    ratio = (phys.cs_fresh / phys.cs_s38).dropna()
    Trng = (float(d.temp_c.min()), float(d.temp_c.max()))
    exp_slope = float(np.polyfit(d.temp_c, 100 * (d.cs_fresh / d.cs_s38 - 1), 1)[0])
    hyp_rows.append(dict(
        scope="ΔΙΑΧΩΡΙΣΤΗΣ err_fresh ~ T", n_rows=len(d),
        temp_min=round(Trng[0], 1), temp_max=round(Trng[1], 1),
        discriminator_slope_pct_per_C=round(float(lr.slope), 4),
        discriminator_p=round(float(lr.pvalue), 4), discriminator_r2=round(float(lr.rvalue ** 2), 4),
        expected_slope_under_H2_pct_per_C=round(exp_slope, 4),
        scatter_sd_pct=round(float(d.err_fresh.std(ddof=1)), 2),
        cs_ratio_fresh_over_s38_min=round(float(ratio.min()), 4),
        cs_ratio_fresh_over_s38_max=round(float(ratio.max()), 4),
        note="η ολική καμπυλότητα του λόγου στο εύρος T είναι μικρότερη από το scatter — "
             "τα δεδομένα του αρχείου ΔΕΝ ξεχωρίζουν H1 από H2"))
    hyp = pd.DataFrame(hyp_rows)
    hyp.to_csv(OUT / "a5_do_hypotheses.csv", index=False)
    hh = hyp[hyp.scope.str.startswith(("cold", "warm"))]
    print("[1a] ΔΥΟ ΑΝΑΓΝΩΣΕΙΣ του ίδιου αρχείου (καμία δεν αποκλείεται από τα δεδομένα):")
    for _, r in hh.iterrows():
        print(f"     {r.scope:12s} n={int(r.n_campaigns):>2} δειγμ. ({r.temp_min:.1f}–{r.temp_max:.1f} °C)  "
              f"H1 (πίνακας γλυκού): median {r.H1_sat_median:.1f} % [{r.H1_sat_min:.1f}–{r.H1_sat_max:.1f}], "
              f"{int(r.H1_campaigns_over_120)} δειγμ. > 120 %  ·  "
              f"H2 (mg/L φουσκωμένο): median {r.H2_sat_median:.1f} % [{r.H2_sat_min:.1f}–{r.H2_sat_max:.1f}], "
              f"{int(r.H2_campaigns_over_120)} > 120 %")
    dsc = hyp[hyp.scope.str.startswith("ΔΙΑΧ")].iloc[0]
    print(f"     διαχωριστής err_fresh ~ T: κλίση {dsc.discriminator_slope_pct_per_C:+.3f} %/°C "
          f"(p={dsc.discriminator_p:.3f}, r²={dsc.discriminator_r2:.3f}) έναντι αναμενόμενης υπό H2 "
          f"{dsc.expected_slope_under_H2_pct_per_C:+.3f} %/°C, με scatter sd {dsc.scatter_sd_pct:.2f} % "
          f"→ ΤΟ ΤΕΣΤ ΔΕΝ ΕΧΕΙ ΙΣΧΥ")

    # οι 16 ύποπτες τιμές: πόσο αδύνατες, και ο έλεγχος του ÷2
    sus = phys[phys.qc_suspect].copy()
    sus["pct_of_fresh_max"] = phys.loc[phys.qc_suspect, "do_sat_fresh"]
    sus_out = sus[["time", "station_id", "temp_c", "do_mg_l", "do_pct", "cs_fresh", "cs_s38",
                   "do_sat_fresh", "do_sat_s38", "do_halved_sat_fresh"]].copy()
    normal = phys[(~phys.qc_suspect) & phys.do_sat_fresh.notna()]
    band = (normal.do_sat_fresh.min(), normal.do_sat_fresh.max())
    # Ο έλεγχος ÷2 γίνεται στην ΙΔΙΑ αναφορά που το §2 αποδεικνύει σωστή (S=38) και απέναντι στις
    # 15 ΚΑΘΑΡΕΣ ΠΡΟ-2023 δειγματοληψίες — όχι στη ζώνη του γλυκού νερού, ούτε σε ζώνη που περιέχει
    # τις τρεις χαμηλές του 2023–24 (αυτές είναι το ίδιο το υπό εξέταση εύρημα, §2.2/§5).
    pre = phys[(~phys.qc_suspect) & (phys.time < "2023-01-01")]
    band38_st = (float(pre.do_sat_s38.min()), float(pre.do_sat_s38.max()))
    _cm = pre.groupby("time").do_sat_s38.mean()
    band38_cm = (float(_cm.min()), float(_cm.max()))
    sus_out["do_halved_sat_s38"] = sus.do_sat_s38 / 2
    sus_out["inside_normal_band_after_halving"] = sus_out.do_halved_sat_fresh.between(*band)
    sus_out["inside_pre2023_band_s38_after_halving"] = sus_out.do_halved_sat_s38.between(*band38_st)
    # B1 — η διάγνωση «×2» πρέπει να στέκει και υπό τις ΔΥΟ αναγνώσεις, αλλιώς κρέμεται από
    # μια ζώνη αναφοράς που δεν είναι τεκμηριωμένη. Υπό H2 το σωστό ποσοστό είναι το do_pct.
    sus_out["do_halved_sat_H2"] = sus.do_pct / 2
    pre_H2 = phys[(~phys.qc_suspect) & (phys.time < "2023-01-01")].groupby("time").do_pct.mean()
    band_H2 = (float(pre_H2.min()), float(pre_H2.max()))
    sus_out["inside_pre2023_band_H2_after_halving"] = sus_out.do_halved_sat_H2.between(*band_H2)
    sus_out.assign(time=sus_out.time.dt.date).round(3).to_csv(OUT / "a5_do_suspect.csv", index=False)
    print(f"[1b] ύποπτες DO: {sus_out.do_sat_fresh.min():.0f}–{sus_out.do_sat_fresh.max():.0f} % του ΜΕΓΙΣΤΟΥ "
          f"φυσικά δυνατού (S=0, δεν χρειάζεται καμία παραδοχή αλατότητας)")
    print(f"     έλεγχος ÷2 υπό H1 (πίνακας γλυκού· S=38): {sus_out.do_halved_sat_s38.min():.0f}–"
          f"{sus_out.do_halved_sat_s38.max():.0f} % vs ζώνη 15 καθαρών ΠΡΟ-2023 δειγματοληψιών "
          f"{band38_cm[0]:.0f}–{band38_cm[1]:.0f} % (ανά σταθμό {band38_st[0]:.0f}–{band38_st[1]:.0f}) → "
          f"{int(sus_out.inside_pre2023_band_s38_after_halving.sum())}/8 μέσα")
    print(f"     έλεγχος ÷2 υπό H2 (do_pct ως έχει): {sus_out.do_halved_sat_H2.min():.0f}–"
          f"{sus_out.do_halved_sat_H2.max():.0f} % vs ζώνη ΠΡΟ-2023 {band_H2[0]:.0f}–{band_H2[1]:.0f} % → "
          f"{int(sus_out.inside_pre2023_band_H2_after_halving.sum())}/8 μέσα "
          f"— η διάγνωση ×2 ΔΕΝ εξαρτάται από την επιλογή ανάγνωσης")

    # ── 2. τάσεις: seasonal Mann-Kendall + Sen slope + MDT ───────────────────────
    # ΠΡΩΤΑ η λογοκρισία: χωρίς αυτήν δεν ξέρουμε ποιες παράμετροι επιτρέπουν καν τάση.
    cend = censor_diagnostics(o)
    cinfo = cend.set_index("parameter").to_dict("index")
    trend_rows = []
    o_clean = o[o.qc != "suspect"]
    # οι 16 ύποπτες τιμές DO βγαίνουν και από τους ξαναϋπολογισμένους κορεσμούς
    sus_idx = o[o.qc == "suspect"].set_index(["time", "station_id"]).index
    bad = piv.set_index(["time", "station_id"]).index.isin(sus_idx)
    for c_ in ("do_sat_s38", "do_sat_fresh", "do_sat_model", "do_mg_l", "do_pct", "cs_implied"):
        piv.loc[bad, c_] = np.nan
    camp_mean = (o_clean[o_clean.value.notna()]
                 .groupby(["parameter", "time"], as_index=False)
                 .agg(value=("value", "mean"), n_st=("value", "size")))
    camp_mean["season"] = camp_mean.time.dt.month.map(SEASON)
    camp_mean["t_dec"] = (camp_mean.time - pd.Timestamp("2014-01-01")).dt.days / 3652.5

    extra = (piv.groupby("time", as_index=False).agg(value=("do_sat_s38", "mean")))
    extra["parameter"] = "do_sat_s38"; extra["n_st"] = 4
    extra["season"] = extra.time.dt.month.map(SEASON)
    extra["t_dec"] = (extra.time - pd.Timestamp("2014-01-01")).dt.days / 3652.5
    camp_mean = pd.concat([camp_mean, extra[camp_mean.columns]], ignore_index=True)

    for p in PARAMS + ["do_sat_s38"]:
        g = camp_mean[camp_mean.parameter == p]
        ci = cinfo.get(p)
        cens_pct = ci["censored_pct"] if ci else 0.0
        est, why = (True, "")
        if ci is not None and cens_pct > 5:
            # ΠΟΤΕ Mann-Kendall σε «μόνο τα detects»: το δείγμα ορίζεται από το όργανο.
            rc, common = recensored_count(o, p)
            info = 0 if rc.empty else int(((rc.value > 0) & (rc.value < 4)).sum())
            rr = seasonal_kendall(rc, "t_dec", "value", "recensored_count", p, n_perm=10000) if len(rc) >= 6 else None
            trend_rows.append(dict(
                parameter=p, scope="recensored_count", n=len(rc), censored_pct=cens_pct,
                common_DL=common, n_informative_campaigns=info,
                sen_slope_per_decade=round(rr["slope"], 4) if rr else np.nan,
                ci_lo=round(rr["lo"], 4) if rr else np.nan, ci_hi=round(rr["hi"], 4) if rr else np.nan,
                p_perm=round(rr["p_perm"], 4) if rr else np.nan,
                significant_005=bool(rr and rr["p_perm"] < 0.05),
                estimable=bool(info >= 5),
                reason="" if info >= 5 else
                       f"μόνο {info}/{n_camp} δειγματοληψίες είναι πληροφοριακές στο κοινό όριο "
                       f"{common:g} — δεν υπάρχει σειρά να έχει τάση"))
            # και: υπάρχει συνεχόμενο κομμάτι της σειράς ΧΩΡΙΣ καθόλου λογοκρισία;
            us, span = uncensored_span(o, p)
            if us is not None:
                ru = seasonal_kendall(us, "t_dec", "value", "uncensored_span", p, n_perm=10000)
                mu, mu_lo, mu_hi = min_detectable_trend_mc(us, "t_dec", "value", "uncensored_span", p)
                trend_rows.append(dict(
                    parameter=p, scope="uncensored_span", n=ru["n"], censored_pct=0.0,
                    span_first=str(pd.Timestamp(span[0]).date()), span_last=str(pd.Timestamp(span[-1]).date()),
                    sen_slope_per_decade=round(ru["slope"], 4), ci_lo=round(ru["lo"], 4),
                    ci_hi=round(ru["hi"], 4), p_perm=round(ru["p_perm"], 4),
                    significant_005=bool(ru["p_perm"] < 0.05),
                    min_detectable_trend_per_decade=round(mu, 4) if np.isfinite(mu) else np.nan,
                    mdt_mc_lo=round(mu_lo, 4) if np.isfinite(mu_lo) else np.nan,
                    mdt_mc_hi=round(mu_hi, 4) if np.isfinite(mu_hi) else np.nan,
                    mdt_mc_reps=MDT_REPS,
                    estimable=True, reason=""))
            else:
                trend_rows.append(dict(
                    parameter=p, scope="uncensored_span", n=len(span), censored_pct=0.0,
                    estimable=False,
                    reason=f"το μεγαλύτερο συνεχόμενο κομμάτι χωρίς λογοκρισία είναι {len(span)} "
                           f"δειγματοληψίες — κάτω από το ελάχιστο των 6"))
        if ci is not None and not ci["pooled_estimable"]:
            est = False
            why = (f"{cens_pct:.0f} % λογοκριμένο και το όριο ανίχνευσης κάθεται πάνω από τα detects "
                   f"σε {ci['pct_DL_above_max_detect']:.0f} % των «<» — κάθε «τάση» είναι τάση του οργάνου"
                   if ci["pct_DL_above_max_detect"] >= 50 else
                   f"{cens_pct:.0f} % λογοκριμένο (> 80 %) — δεν υπάρχει σειρά να έχει τάση")
        if cens_pct > 5:
            est = False
            why = why or (f"{cens_pct:.0f} % λογοκριμένο: μέσος όρος μόνο των detects = δείγμα που το "
                          f"ορίζει το όργανο. Δες τη γραμμή scope='recensored_count'.")
        if len(g) < 6:
            trend_rows.append(dict(parameter=p, scope="campaign_mean", n=len(g), censored_pct=cens_pct,
                                   estimable=False,
                                   reason=why or f"μόνο {len(g)} δειγματοληψίες με ανιχνευμένη τιμή"))
            continue
        r = seasonal_kendall(g, "t_dec", "value", "campaign_mean", p)
        mdt, mdt_lo, mdt_hi = min_detectable_trend_mc(g, "t_dec", "value", "campaign_mean", p)
        trend_rows.append(dict(
            parameter=p, scope="campaign_mean", n=r["n"],
            n_warm=[s[1] for s in r["seasons"] if s[0] == "warm"][0] if any(s[0] == "warm" for s in r["seasons"]) else 0,
            n_cold=[s[1] for s in r["seasons"] if s[0] == "cold"][0] if any(s[0] == "cold" for s in r["seasons"]) else 0,
            censored_pct=round(cens_pct, 1),
            n_methods=int(o[o.parameter == p].method.nunique()) if (o.parameter == p).any() else 2,
            sen_slope_per_decade=round(r["slope"], 4), ci_lo=round(r["lo"], 4), ci_hi=round(r["hi"], 4),
            S=r["S"], z=round(r["z"], 3), p_normal=round(r["p_normal"], 4), p_perm=round(r["p_perm"], 4),
            significant_005=bool(r["p_perm"] < 0.05),
            min_detectable_trend_per_decade=round(mdt, 4) if np.isfinite(mdt) else np.nan,
            mdt_mc_lo=round(mdt_lo, 4) if np.isfinite(mdt_lo) else np.nan,
            mdt_mc_hi=round(mdt_hi, 4) if np.isfinite(mdt_hi) else np.nan,
            mdt_mc_reps=MDT_REPS,
            estimable=bool(est) and p != "do_pct",
            reason=("το do_pct ΔΕΝ είναι ανεξάρτητη μέτρηση: είναι do_mg_l διά πίνακα κορεσμού — "
                    "και ο πίνακας που χρησιμοποίησε το εργαστήριο είναι ΓΛΥΚΟΥ νερού (§1). "
                    "Χρησιμοποίησε το do_sat_s38.") if p == "do_pct" else why))
        # ανά σταθμό — μόνο για μη λογοκριμένες παραμέτρους.
        #
        # ΔΥΟ ΤΑΥΤΟΤΗΤΕΣ, ΟΧΙ ΜΙΑ (E-07, 2026-09-09). Το `station_id` (olth-1…4) είναι **σειρά
        # στην έκθεση** και η διάταξη αλλάζει 5 φορές στα 2014-2016 (`70` §4.1) — μια χρονοσειρά
        # κατά `station_id` μπορεί να αλλάζει φυσικό σημείο στη μέση. Το `station_key`
        # (S_1_2 / S_5_6 / S_KRIP / S_BREAK) είναι η ταυτότητα του **σημείου** (D1, `8731f1c`).
        # Τρέχουμε και τα δύο, με ρητό πρόθεμα στο scope, ώστε να φαίνεται η διαφορά αντί να
        # αντικατασταθεί σιωπηλά η μία με την άλλη. Το `key:*` έχει 1.152/1.344 γραμμές: οι
        # εκθέσεις 2023-2024 δεν δίνουν θέση και μένουν εκτός (ποτέ με εικασία).
        scopes: list[tuple[str, str, pd.Series, pd.Series]] = []
        if cens_pct <= 5:
            for st in sorted(o.station_id.unique()):
                scopes.append((st, "report_order", o_clean.station_id == st, piv.station_id == st))
            for sk in sorted(o.station_key.dropna().unique()):
                scopes.append((f"key:{sk}", "station_key", o_clean.station_key == sk, piv.station_key == sk))
            # ΤΡΙΤΟ scope, αλλιώς η σύγκριση είναι άκυρη: το `key:*` έχει ΚΑΙ άλλη ταυτότητα ΚΑΙ
            # λιγότερες δειγματοληψίες (οι εκθέσεις 2023-2024 δεν δίνουν θέση — και είναι οι πιο
            # πρόσφατες, δηλαδή αυτές που βαραίνουν περισσότερο σε μια τάση). Το `pos_matched:*`
            # είναι το ΙΔΙΟ report-order scope περιορισμένο στις ίδιες δειγματοληψίες με το key,
            # ώστε η διαφορά key ↔ pos_matched να είναι **μόνο** η ταυτότητα.
            for st in sorted(o.station_id.unique()):
                scopes.append((f"pos_matched:{st}", "report_order_matched",
                               (o_clean.station_id == st) & o_clean.station_key.notna(),
                               (piv.station_id == st) & piv.station_key.notna()))
        for scope_name, scope_kind, mask_clean, mask_piv in scopes:
            gs = (o_clean[(o_clean.parameter == p) & mask_clean & o_clean.value.notna()]
                  .rename(columns={"value": "v"})[["time", "v"]])
            if p == "do_sat_s38":
                gs = piv[mask_piv][["time", "do_sat_s38"]].rename(columns={"do_sat_s38": "v"}).dropna()
            gs = gs.assign(season=lambda d: d.time.dt.month.map(SEASON),
                           t_dec=lambda d: (d.time - pd.Timestamp("2014-01-01")).dt.days / 3652.5)
            if len(gs) < 6:
                continue
            rs = seasonal_kendall(gs, "t_dec", "v", "per_station", p, scope_name, n_perm=5000)
            trend_rows.append(dict(parameter=p, scope=scope_name, scope_kind=scope_kind,
                                   n=rs["n"], censored_pct=round(cens_pct, 1),
                                   sen_slope_per_decade=round(rs["slope"], 4),
                                   ci_lo=round(rs["lo"], 4), ci_hi=round(rs["hi"], 4), S=rs["S"],
                                   z=round(rs["z"], 3), p_normal=round(rs["p_normal"], 4),
                                   p_perm=round(rs["p_perm"], 4),
                                   significant_005=bool(rs["p_perm"] < 0.05), estimable=bool(est)))
    tr = pd.DataFrame(trend_rows)
    # ── M5: διόρθωση για πολλαπλές συγκρίσεις (Benjamini-Hochberg FDR, q=0,05) ────
    # Η οικογένεια είναι τα ΕΚΤΙΜΗΣΙΜΑ campaign_mean tests — αυτά που το FINDINGS παρουσιάζει
    # ως πίνακα τάσεων. Χωρίς διόρθωση, το αναμενόμενο πλήθος false positives σε ~16 tests
    # στο α=0,05 είναι 0,8: δηλαδή ακριβώς ένα, και θα το βαφτίζαμε εύρημα.
    tr["p_BH"] = np.nan
    tr["survives_BH_q05"] = False
    fam = tr[(tr.scope == "campaign_mean") & tr.estimable.fillna(False) & tr.p_perm.notna()]
    if len(fam):
        idx = fam.sort_values("p_perm").index
        m = len(idx)
        praw = tr.loc[idx, "p_perm"].to_numpy()
        adj = np.minimum.accumulate((praw * m / np.arange(1, m + 1))[::-1])[::-1]
        tr.loc[idx, "p_BH"] = np.round(np.clip(adj, 0, 1), 4)
        tr.loc[idx, "survives_BH_q05"] = adj < 0.05
        tr.loc[idx, "BH_family"] = f"campaign_mean estimable (m={m})"
    tr.to_csv(OUT / "a5_trends.csv", index=False)
    cmn = tr[tr.scope == "campaign_mean"]

    # ── 2a. ΕΥΑΙΣΘΗΣΙΑ ΤΟΥ MDT ΣΤΗΝ ΑΠΟΕΠΟΧΙΚΟΠΟΙΗΣΗ (audit «scientist» 2026-09-07, SCI-01) ──
    # Το MDT των δύο εποχικών blocks μετρά ως «θόρυβο» και την κλίση της κλιματολογίας ΜΕΣΑ στο
    # block: η θερμή εποχή Απρ–Ιούλ έχει ~12 °C εσωτερικό εύρος, οπότε μια δειγματοληψία τον Απρίλιο
    # και μια τον Ιούλιο διαφέρουν «από την εποχή», όχι από τον θόρυβο. Εναλλακτική: αφαίρεση της
    # ημερήσιας εποχικής καμπύλης του ΜΟΝΤΕΛΟΥ (doy-κλιματολογία 2019–2025, παράθυρο ±5 ημ.) και
    # το ΙΔΙΟ Monte Carlo/seasonal MK πάνω στα residuals. Δίνονται και οι δύο, γιατί το MDT είναι
    # ιδιότητα του ημερολογίου + του τεστ, όχι της θάλασσας — και ο λόγος προς την τάση του μοντέλου
    # γράφεται ως εύρος («10–15×»), όχι ως ένας αριθμός.
    th_all = C.at(C.load("thetao"), "inner_nearest").copy()
    th_all = th_all[th_all.time.dt.year.between(*C.FULL_YEARS)]
    th_all["doy"] = th_all.time.dt.dayofyear.clip(upper=365)
    doy_mean = th_all.groupby("doy").thetao.mean().reindex(range(1, 366)).interpolate()
    ext = pd.concat([doy_mean.iloc[-5:], doy_mean, doy_mean.iloc[:5]])          # κυκλικό παράθυρο
    doy_clim = pd.Series(ext.rolling(11, center=True).mean().iloc[5:-5].values, index=range(1, 366))
    gt = camp_mean[camp_mean.parameter == "temp_c"].copy()
    gt["doy"] = gt.time.dt.dayofyear.clip(upper=365)
    gt["clim"] = gt.doy.map(doy_clim)
    gt["resid"] = gt.value - gt.clim
    mdt_doy, doy_lo, doy_hi = min_detectable_trend_mc(gt, "t_dec", "resid", "doy_climatology_resid", "temp_c")
    _blk = cmn.loc[cmn.parameter == "temp_c"].iloc[0]
    mdt_blk = float(_blk["min_detectable_trend_per_decade"])
    blk_lo, blk_hi = float(_blk["mdt_mc_lo"]), float(_blk["mdt_mc_hi"])
    # ο «θόρυβος» που βλέπει το κάθε τεστ
    rs_blk = []
    for _, gg in gt.groupby("season"):
        v, t = gg.value.values.astype(float), gg.t_dec.values.astype(float)
        b0 = np.median(_pairwise_slopes(t, v)) if len(v) > 1 else 0.0
        rs_blk.append(v - np.median(v) - b0 * (t - t.mean()))
    rs_blk = np.concatenate(rs_blk)
    warm_clim = gt.loc[gt.season == "warm", "clim"]
    model_trend = 0.49   # §2.5 του docs/24 — ΜΟΝΤ, μόνο για τον λόγο «×»
    mdt_sens = pd.DataFrame([
        dict(parameter="temp_c", method="seasonal_blocks_median", n=len(gt),
             min_detectable_trend_per_decade=round(mdt_blk, 3), resid_sd=round(float(np.std(rs_blk, ddof=1)), 3),
             clim_range_inside_warm_block_C=round(float(warm_clim.max() - warm_clim.min()), 2),
             ratio_to_model_trend=round(mdt_blk / model_trend, 1),
             mdt_mc_lo=round(blk_lo, 3), mdt_mc_hi=round(blk_hi, 3), mdt_mc_reps=MDT_REPS,
             note="η μέθοδος του a5_trends.csv: residual = τιμή − διάμεσος εποχής (2 blocks)· η κλίση της "
                  "κλιματολογίας ΜΕΣΑ στο block μετρά ως θόρυβος"),
        dict(parameter="temp_c", method="doy_climatology_model_2019_2025", n=len(gt),
             min_detectable_trend_per_decade=round(float(mdt_doy), 3) if np.isfinite(mdt_doy) else np.nan,
             resid_sd=round(float(gt.resid.std(ddof=1)), 3),
             clim_range_inside_warm_block_C=round(float(warm_clim.max() - warm_clim.min()), 2),
             ratio_to_model_trend=round(float(mdt_doy) / model_trend, 1) if np.isfinite(mdt_doy) else np.nan,
             mdt_mc_lo=round(doy_lo, 3) if np.isfinite(doy_lo) else np.nan,
             mdt_mc_hi=round(doy_hi, 3) if np.isfinite(doy_hi) else np.nan, mdt_mc_reps=MDT_REPS,
             note="ΜΟΝΤ για την αποεποχικοποίηση: residual = τιμή − doy-κλιματολογία Copernicus inner_nearest "
                  "(2019–2025, παράθυρο ±5 ημ.)· ίδιο Monte Carlo, ίδιο seasonal MK, ίδια blocks"),
    ])
    mdt_sens.to_csv(OUT / "a5_mdt_sensitivity.csv", index=False)
    print(f"\n[2a] MDT θερμοκρασίας ανά αποεποχικοποίηση: blocks {mdt_blk:.2f} (resid sd "
          f"{np.std(rs_blk, ddof=1):.2f}, κλιματολογία μέσα στη θερμή εποχή {warm_clim.max() - warm_clim.min():.1f} °C) "
          f"[MC {MDT_REPS} επαναλήψεις: {blk_lo:.2f}–{blk_hi:.2f}]"
          f"· doy-κλιματολογία ΜΟΝΤ {mdt_doy:.2f} (resid sd {gt.resid.std(ddof=1):.2f}) "
          f"[MC {doy_lo:.2f}–{doy_hi:.2f}] "
          f"→ λόγος προς +0,49: {mdt_doy / model_trend:.0f}–{mdt_blk / model_trend:.0f}×")
    print(f"\n[2-FDR] Benjamini-Hochberg στην οικογένεια των {int(len(fam))} εκτιμήσιμων campaign_mean "
          f"tests (q=0,05): επιβιώνουν {int(tr.survives_BH_q05.sum())}")
    for _, r in fam.sort_values("p_perm").iterrows():
        print(f"    {r.parameter:<11} p_perm={r.p_perm:.4f} → p_BH={tr.loc[r.name, 'p_BH']:.4f} "
              f"{'ΕΠΙΒΙΩΝΕΙ' if tr.loc[r.name, 'survives_BH_q05'] else 'δεν επιβιώνει'}")
    cmn0 = cmn.set_index("parameter")["sen_slope_per_decade"].to_dict()
    print("\n[2] seasonal Mann-Kendall (Hirsch-Slack, 2 εποχές) στους μέσους δειγματοληψίας:")
    for _, r in cmn.iterrows():
        if not r.get("estimable", False):
            print(f"    {r.parameter:<10} ΜΗ ΕΚΤΙΜΗΣΙΜΗ — {str(r.get('reason',''))[:120]}")
            continue
        star = "**" if r.significant_005 else "  "
        print(f"    {r.parameter:<10} n={r.n:>2}  Sen {r.sen_slope_per_decade:+8.3f} "
              f"[{r.ci_lo:+.3f}, {r.ci_hi:+.3f}] /δεκ  p_perm={r.p_perm:.4f} {star} "
              f"MDT={r.min_detectable_trend_per_decade:.3f}")
    uss = tr[tr.scope == "uncensored_span"]
    print("     …και στο μεγαλύτερο συνεχόμενο κομμάτι ΧΩΡΙΣ καμία λογοκριμένη τιμή:")
    for _, r in uss.iterrows():
        if not r.estimable:
            print(f"    {r.parameter:<10} ΜΗ ΕΚΤΙΜΗΣΙΜΗ — {r.reason}")
        else:
            print(f"    {r.parameter:<10} {r.span_first}→{r.span_last} n={int(r.n):>2}  Sen "
                  f"{r.sen_slope_per_decade:+.3f} [{r.ci_lo:+.3f}, {r.ci_hi:+.3f}]/δεκ  "
                  f"p_perm={r.p_perm:.4f}  MDT={r.min_detectable_trend_per_decade:.3f}")
    rcs = tr[tr.scope == "recensored_count"]
    print("     μέταλλα/TPH — τάση ΜΟΝΟ με ξανα-λογοκρισία στο κοινό όριο (πλήθος σταθμών > DL):")
    for _, r in rcs.iterrows():
        if not r.estimable:
            print(f"    {r.parameter:<10} ΜΗ ΕΚΤΙΜΗΣΙΜΗ — κοινό όριο {r.common_DL:g}, "
                  f"πληροφοριακές δειγματοληψίες {int(r.n_informative_campaigns)}/{n_camp}")
        else:
            print(f"    {r.parameter:<10} κοινό όριο {r.common_DL:g}: Sen "
                  f"{r.sen_slope_per_decade:+.3f} σταθμοί/δεκ p_perm={r.p_perm:.4f} "
                  f"(πληροφοριακές {int(r.n_informative_campaigns)}/{n_camp})")

    # Είναι τάση ή βήμα; Το ίδιο τεστ μόνο στην εποχή πριν την αλλαγή μεθόδου (2014–2022).
    pre_rows = []
    for p in ("do_mg_l", "do_sat_s38", "temp_c", "ph", "tss_mg_l"):
        g = camp_mean[(camp_mean.parameter == p) & (camp_mean.time < "2023-01-01")]
        if len(g) < 6:
            continue
        rr = seasonal_kendall(g, "t_dec", "value", "pre2023", p, n_perm=10000)
        full = cmn0.get(p)
        pre_rows.append(dict(parameter=p, subset="2014–2022 (πριν την αλλαγή μεθόδου)", n=rr["n"],
                             sen_slope_per_decade=round(rr["slope"], 4), ci_lo=round(rr["lo"], 4),
                             ci_hi=round(rr["hi"], 4), p_perm=round(rr["p_perm"], 4),
                             sen_full_record=round(full, 4) if full is not None else np.nan))
    prd = pd.DataFrame(pre_rows)
    prd.to_csv(OUT / "a5_trend_pre2023.csv", index=False)
    PRE23.update({r.parameter: (r.sen_slope_per_decade, r.p_perm) for _, r in prd.iterrows()})
    print("[2c] η ίδια τάση ΜΟΝΟ στα 2014–2022 (πριν αλλάξει η μέθοδος):")
    for _, r in prd.iterrows():
        print(f"    {r.parameter:<11} n={r.n:>2}  Sen {r.sen_slope_per_decade:+8.3f} "
              f"[{r.ci_lo:+.3f}, {r.ci_hi:+.3f}]  p_perm={r.p_perm:.4f}   "
              f"(όλη η σειρά: {r.sen_full_record:+.3f})")

    # pH με / χωρίς την τελευταία δειγματοληψία (8,90–9,00 δεν είναι qc='suspect' αλλά κυριαρχεί)
    gph = camp_mean[camp_mean.parameter == "ph"]
    r_all = seasonal_kendall(gph, "t_dec", "value", "ph_gate", "all")
    r_wo = seasonal_kendall(gph[gph.time < "2024-01-01"], "t_dec", "value", "ph_gate", "without_2024")
    ph_sens = pd.DataFrame([
        dict(subset=f"όλες οι {r_all['n']} δειγματοληψίες", n=r_all["n"], sen=round(r_all["slope"], 4),
             lo=round(r_all["lo"], 4), hi=round(r_all["hi"], 4), p_perm=round(r_all["p_perm"], 4)),
        dict(subset="χωρίς 2024-07-08 (pH 8,90–9,00)", n=r_wo["n"], sen=round(r_wo["slope"], 4),
             lo=round(r_wo["lo"], 4), hi=round(r_wo["hi"], 4), p_perm=round(r_wo["p_perm"], 4))])
    ph_sens.to_csv(OUT / "a5_ph_trend_sensitivity.csv", index=False)
    print(f"[2b] pH: με 2024 Sen={r_all['slope']:+.3f}/δεκ (p={r_all['p_perm']:.3f})· "
          f"χωρίς 2024 Sen={r_wo['slope']:+.3f}/δεκ (p={r_wo['p_perm']:.3f}) — 6 μέθοδοι στη σειρά")

    # ── 3. διαφορές σταθμών ──────────────────────────────────────────────────────
    ol = o.dropna(subset=["station_label"]).copy()
    # «Thessaloniki - X» και «X» είναι η ίδια θέση· σύγκρουση = διαφορετική ΘΕΣΗ.
    ol["label_norm"] = (ol.station_label.str.replace(r"^\s*Thessaloniki\s*-\s*", "", regex=True)
                        .str.strip().str.lower())
    lab = (ol.groupby(["station_id", "station_label", "label_norm"], as_index=False)
             .agg(campaigns=("time", "nunique"), first=("time", "min")))
    lab["n_campaigns_labelled"] = ol.time.nunique()
    lab["n_campaigns_total"] = o.time.nunique()
    conflict = lab.groupby("station_id").label_norm.nunique()
    lab["identity_conflict"] = lab.station_id.map(conflict > 1)
    lab.to_csv(OUT / "a5_station_labels.csv", index=False)
    print(f"\n[3] ταυτότητα σταθμών: labels σε {int(lab.n_campaigns_labelled.iloc[0])}/{n_camp} εκθέσεις· "
          f"{int(conflict.gt(1).sum())}/4 σταθμοί έχουν ΣΥΓΚΡΟΥΟΜΕΝΗ ονομασία")

    # ── ΤΡΙΑ SCOPES, ΟΠΩΣ ΣΤΑ TRENDS (2026-09-11, `24` §2.65) ──────────────────────────
    #
    # ΤΟ ΕΥΡΗΜΑ: αυτό το Friedman έτρεχε **μόνο** σε `station_id`, που είναι **σειρά στην έκθεση,
    # όχι ταυτότητα** — η σειρά αλλάζει **πέντε φορές** στα 2014–2016. Το ίδιο το repo το είχε ήδη
    # αποδείξει (commit 08ed91a, «E-07: τα per-station tests σε station_key») και είχε διορθώσει
    # **τα trends** (γραμμές 779–791). Το Friedman εδώ **ξέμεινε**.
    #
    # ΜΕΤΡΗΜΕΝΟ, με ΙΔΙΟ n (18 δειγματοληψίες με γνωστή θέση) και ίδιο test:
    #     temp_c :  report_order p=0,0064  →  station_key p=0,2075   (W 0,228 → 0,084)
    #     ph     :  report_order p=0,0035  →  station_key p=0,1001   (W 0,251 → 0,116)
    # **Αλλάζει μόνο η ετικέτα και το σήμα εξαφανίζεται.** Το «επιβιώνει τη διόρθωση πολλαπλών
    # ελέγχων» της δημόσιας σελίδας ίσχυε για τη ΣΕΙΡΑ ΤΗΣ ΕΚΘΕΣΗΣ, όχι για τη ΘΕΣΗ.
    #
    # Το `report_order_matched` είναι απαραίτητο για να μην μπερδευτεί η αιτία: το `station_key`
    # έχει ΚΑΙ άλλη ταυτότητα ΚΑΙ λιγότερες δειγματοληψίες (οι εκθέσεις 2023-24 δεν δίνουν θέση).
    # Με το matched, η διαφορά key ↔ matched είναι **μόνο** η ταυτότητα.
    ST_SCOPES = [("report_order", "station_id", None),
                 ("station_key", "station_key", "has_key"),
                 ("report_order_matched", "station_id", "has_key")]
    st_rows = []
    for p in ["temp_c", "ph", "do_mg_l", "tss_mg_l", "do_sat_s38"]:
      for scope_kind, col, restrict in ST_SCOPES:
        src_piv = piv[piv.station_key.notna()] if restrict else piv
        src_cln = o_clean[o_clean.station_key.notna()] if restrict else o_clean
        if p == "do_sat_s38":
            w = src_piv.pivot_table(index="time", columns=col, values="do_sat_s38")
        else:
            w = (src_cln[(src_cln.parameter == p) & src_cln.value.notna()]
                 .pivot_table(index="time", columns=col, values="value"))
        w = w.dropna()
        if len(w) < 4 or w.shape[1] < 3:
            continue
        fr = stats.friedmanchisquare(*[w[c].values for c in w.columns])
        kW = fr.statistic / (len(w) * (w.shape[1] - 1))           # Kendall's W
        kr = stats.kruskal(*[w[c].values for c in w.columns])
        dev = w.sub(w.mean(axis=1), axis=0)                        # απόκλιση από τον μέσο της ημέρας
        boot = np.array([dev.sample(len(dev), replace=True, random_state=int(s)).mean().values
                         for s in C.rng("station_dev_bootstrap", p).integers(0, 1 << 31, 3000)])
        for k, c in enumerate(w.columns):
            st_rows.append(dict(parameter=p, scope_kind=scope_kind, station=c, n_campaigns=len(w),
                                mean_dev_from_daily_mean=round(float(dev[c].mean()), 4),
                                ci95_lo=round(float(np.percentile(boot[:, k], 2.5)), 4),
                                ci95_hi=round(float(np.percentile(boot[:, k], 97.5)), 4),
                                friedman_chi2=round(float(fr.statistic), 3),
                                friedman_p=round(float(fr.pvalue), 4), kendall_W=round(float(kW), 3),
                                kruskal_H=round(float(kr.statistic), 3), kruskal_p=round(float(kr.pvalue), 4),
                                mean_daily_spread=round(float((w.max(axis=1) - w.min(axis=1)).mean()), 3),
                                max_daily_spread=round(float((w.max(axis=1) - w.min(axis=1)).max()), 3)))
    stdf = pd.DataFrame(st_rows)
    # M5 — δεύτερη οικογένεια: ένα Friedman ανά παράμετρο. Ίδια διόρθωση, ξεχωριστή οικογένεια.
    # Η BH τρέχει **ανά scope**: τα τρία scopes απαντούν σε διαφορετικά ερωτήματα και δεν είναι
    # μία οικογένεια (`24` §2.65).
    fp_parts = []
    for _sk, _g in stdf.groupby("scope_kind"):
        _fp = _g.drop_duplicates("parameter")[["parameter", "scope_kind", "friedman_p"]].sort_values("friedman_p")
        _m = len(_fp)
        _adj = np.minimum.accumulate((_fp.friedman_p.to_numpy() * _m / np.arange(1, _m + 1))[::-1])[::-1]
        fp_parts.append(_fp.assign(friedman_p_BH=np.round(np.clip(_adj, 0, 1), 4),
                                   BH_family=f"Friedman ανά παράμετρο, scope {_sk} (m={_m})"))
    fp = pd.concat(fp_parts, ignore_index=True)
    fp = fp.assign(friedman_survives_BH_q05=fp.friedman_p_BH < 0.05)
    stdf = stdf.merge(fp.drop(columns="friedman_p"), on=["parameter", "scope_kind"], how="left")
    stdf.to_csv(OUT / "a5_stations.csv", index=False)
    print("[3b] Friedman (blocked ανά δειγματοληψία· BH ανά scope· `24` §2.65):")
    for (p, sk), g in stdf.groupby(["parameter", "scope_kind"]):
        r0 = g.iloc[0]
        print(f"    {p:<11} {sk:<21} n={r0.n_campaigns:>2}  χ²={r0.friedman_chi2:6.2f} p={r0.friedman_p:.4f} "
              f"→ p_BH={r0.friedman_p_BH:.4f} {'ΕΠΙΒΙΩΝΕΙ' if r0.friedman_survives_BH_q05 else 'ΟΧΙ'} "
              f"W={r0.kendall_W:.3f} | Kruskal p={r0.kruskal_p:.4f} | spread μέσο "
              f"{r0.mean_daily_spread:.2f} max {r0.max_daily_spread:.2f}")

    # ── 4. censored: ROS + Kaplan-Meier + substitution (τα διαγνωστικά έγιναν πριν) ──
    est_rows = []
    for p in METALS + ["tph_ug_l", "tss_mg_l"]:
        g = o[o.parameter == p]
        ci = cinfo[p]
        det = g.loc[~g.censored, "value"].dropna().values
        cens = g.censored.values
        dls = g.detection_limit.values.astype(float)
        vals = np.where(cens, np.nan, g.value.values.astype(float))
        sub = (~cens) | np.isfinite(dls)         # «<» χωρίς όριο = μηδέν πληροφορία
        vs, cs_, ds = vals[sub], cens[sub], dls[sub]
        row = dict(parameter=p, censored_pct=ci["censored_pct"],
                   n_censored_without_DL=ci["n_censored_without_DL"], n_used=int(sub.sum()))
        row["subst_zero_median"] = float(np.median(np.where(cs_, 0.0, vs)))
        row["subst_half_dl_median"] = float(np.median(np.where(cs_, ds / 2, vs)))
        row["subst_dl_median"] = float(np.median(np.where(cs_, ds, vs)))
        row["detects_only_median"] = float(np.median(det)) if len(det) else np.nan
        r = ros_fit(vals, cens, dls)
        if r is not None:
            filled, sl, ic, r2 = r
            row["ros_median"] = float(np.median(filled))
            row["ros_mean"] = float(np.mean(filled))
            row["ros_r2"] = round(float(r2), 3)
            bs, nn = [], len(vs)
            rg_ros = C.rng("ros_bootstrap", p)
            for _ in range(500):
                idx = rg_ros.integers(0, nn, nn)
                rr = ros_fit(vs[idx], cs_[idx], ds[idx])
                if rr is not None:
                    bs.append(np.median(rr[0]))
            if len(bs) > 100:
                row["ros_median_ci_lo"] = float(np.percentile(bs, 2.5))
                row["ros_median_ci_hi"] = float(np.percentile(bs, 97.5))
        km = km_left_stats(vals, cens, dls)
        row["km_median"] = km["median"]; row["km_defined"] = km["defined"]
        row["km_n_used"] = km.get("n_used", np.nan); row["km_reason"] = km["reason"]
        row["pooled_estimable"] = bool(ci["pooled_estimable"])
        row["detects_by_era"] = ci["detects_by_era"]
        row["pct_detects_in_top_era"] = ci["pct_detects_in_top_era"]
        row["time_statement_allowed"] = False   # M6: ποτέ — ο μηχανισμός λογοκρισίας είναι συνάρτηση του έτους
        rm = row.get("ros_median", np.nan)
        row["subst_halfDL_over_ros"] = round(row["subst_half_dl_median"] / rm, 1) if rm and np.isfinite(rm) and rm > 0 else np.nan
        row["detects_only_over_ros"] = round(row["detects_only_median"] / rm, 1) if rm and np.isfinite(rm) and rm > 0 else np.nan
        sp = [row[k] for k in ("subst_zero_median", "subst_half_dl_median", "subst_dl_median")
              if np.isfinite(row[k]) and row[k] > 0]
        row["substitution_spread_x"] = round(max(sp) / min(sp), 1) if len(sp) > 1 else np.nan
        row["verdict"] = ("pooled εκτιμήσιμο (ΜΟΝΟ ως περιγραφή όλης της περιόδου — όχι επίπεδο "
                          "χρονιάς, όχι τάση)" if row["pooled_estimable"] else
                          "ΜΗ ΕΚΤΙΜΗΣΙΜΟ — το όριο ανίχνευσης κάθεται πάνω από τα detects"
                          if ci["pct_DL_above_max_detect"] >= 50 else
                          "ΜΗ ΕΚΤΙΜΗΣΙΜΟ — λογοκρισία > 80 %")
        est_rows.append(row)
    estd = pd.DataFrame(est_rows)
    cend.to_csv(OUT / "a5_censored_diagnostics.csv", index=False)
    estd.round(4).to_csv(OUT / "a5_censored_estimates.csv", index=False)
    print("\n[4] λογοκρισία — γιατί ο κανόνας «κάτω από 80 %» δεν αρκεί:")
    for _, r in cend.iterrows():
        print(f"    {r.parameter:<9} cens {r.censored_pct:>5.1f} %  DL {r.dl_min:g}–{r.dl_max:g} "
              f"(×{r.dl_ratio:g})  detects {r.detect_min:g}–{r.detect_max:g}  "
              f"DL>maxdetect σε {r.pct_DL_above_max_detect:>5.1f} % των «<»  "
              f"→ {'POOLED ΕΚΤΙΜΗΣΙΜΟ' if r.pooled_estimable else 'ΟΧΙ'}")
    print("     ΜΗΧΑΝΙΣΜΟΣ (M6) — τα detects κάθε παραμέτρου συγκεντρώνονται σε ΜΙΑ εποχή μεθόδου:")
    for _, r in cend.iterrows():
        print(f"    {r.parameter:<9} {int(r.n_eras)} εποχές, {r.pct_detects_in_top_era:.0f} % των detects "
              f"σε μία  ·  {r.detects_by_era}")
    print("     εκτιμήσεις διαμέσου (µg/L) — substitution vs ROS vs Kaplan-Meier:")
    for _, r in estd.iterrows():
        print(f"    {r.parameter:<9} 0:{r.subst_zero_median:>8.2f}  DL/2:{r.subst_half_dl_median:>8.2f}  "
              f"DL:{r.subst_dl_median:>8.2f}  ROS:{r.get('ros_median', float('nan')):>8.2f}  "
              f"KM:{r.km_median if np.isfinite(r.km_median) else float('nan'):>8.2f}  "
              f"| DL/2 ÷ ROS = ×{r.subst_halfDL_over_ros}, μόνο-detects ÷ ROS = ×{r.detects_only_over_ros}"
              f"  {r.verdict}")

    # DL ανά μέθοδο/εποχή — δείχνει ότι η λογοκρισία είναι method-driven, όχι concentration-driven
    dlm = (o[o.parameter.isin(METALS + ["tph_ug_l"])]
           .groupby(["parameter", "method"], as_index=False)
           .agg(first=("time", "min"), last=("time", "max"), campaigns=("time", "nunique"),
                n=("value", "size"), n_detect=("value", "count"),
                dl_min=("detection_limit", "min"), dl_max=("detection_limit", "max")))
    dlm["censored_pct"] = (100 * (1 - dlm.n_detect / dlm.n)).round(1)
    dlm.to_csv(OUT / "a5_dl_by_method.csv", index=False)

    # ── 5. αλλαγές μεθόδου: μετακινούνται οι τιμές; ──────────────────────────────
    ms_rows = []
    for p in ["temp_c", "ph", "do_mg_l", "tss_mg_l", "do_sat_s38"]:
        if p == "do_sat_s38":
            g = piv[["time", "station_id", "do_sat_s38"]].rename(columns={"do_sat_s38": "value"}).dropna()
            g = g.merge(o[o.parameter == "do_mg_l"][["time", "station_id", "method", "qc"]],
                        on=["time", "station_id"], how="left")
            g = g[g.qc != "suspect"]
        else:
            g = o_clean[(o_clean.parameter == p) & o_clean.value.notna()][
                ["time", "station_id", "value", "method"]]
        if g.method.nunique() < 2:
            continue
        g = g.assign(season=lambda d: d.time.dt.month.map(SEASON))
        # εποχική ανωμαλία (αφαίρεση του διάμεσου της εποχής) ώστε η σύγκριση μεθόδων να μη
        # συγχέεται με το ότι κάθε μέθοδος έπεσε σε άλλους μήνες
        g["anom"] = g.value - g.groupby("season").value.transform("median")
        groups = [gg.anom.values for _, gg in g.groupby("method") if len(gg) >= 4]
        names = [m for m, gg in g.groupby("method") if len(gg) >= 4]
        if len(groups) < 2:
            continue
        kr = stats.kruskal(*groups)
        eps2 = (kr.statistic - len(groups) + 1) / (sum(len(x) for x in groups) - len(groups))
        for m, arr in zip(names, groups):
            ms_rows.append(dict(parameter=p, method=m, n=len(arr),
                                first=str(g[g.method == m].time.min().date()),
                                last=str(g[g.method == m].time.max().date()),
                                median_value=round(float(np.median(g[g.method == m].value)), 3),
                                median_season_anom=round(float(np.median(arr)), 3),
                                kruskal_H=round(float(kr.statistic), 3),
                                kruskal_p=round(float(kr.pvalue), 5),
                                epsilon2=round(float(eps2), 3)))
    msd = pd.DataFrame(ms_rows)
    # Hodges-Lehmann βήμα για την αλλαγή του 2023 στο DO
    def hl_shift(a, b):
        d = np.subtract.outer(np.asarray(b, float), np.asarray(a, float)).ravel()
        return float(np.median(d)), float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))
    steps = []
    for p, col in (("do_mg_l", "value"), ("do_sat_s38", "do_sat_s38"), ("temp_c", "value"), ("tss_mg_l", "value")):
        if p == "do_sat_s38":
            g = piv[["time", "season", "do_sat_s38"]].rename(columns={"do_sat_s38": "value"}).dropna()
        else:
            g = o_clean[(o_clean.parameter == p) & o_clean.value.notna()][["time", "value"]].assign(
                season=lambda d: d.time.dt.month.map(SEASON))
        g["anom"] = g.value - g.groupby("season").value.transform("median")
        a = g[g.time < "2023-01-01"].anom.values
        b = g[g.time >= "2023-01-01"].anom.values
        if len(a) < 5 or len(b) < 5:
            continue
        d, lo, hi = hl_shift(a, b)
        u = stats.mannwhitneyu(a, b)
        mdt = float(cmn.loc[cmn.parameter == p, "min_detectable_trend_per_decade"].iloc[0]) \
            if (cmn.parameter == p).any() else np.nan
        steps.append(dict(parameter=p, era_a="2014–2022", n_a=len(a), era_b="2023–2024", n_b=len(b),
                          hodges_lehmann_shift=round(d, 3), ci95_lo=round(lo, 3), ci95_hi=round(hi, 3),
                          mannwhitney_p=round(float(u.pvalue), 6),
                          min_detectable_trend_per_decade=round(mdt, 3) if np.isfinite(mdt) else np.nan,
                          step_over_MDT=round(abs(d) / mdt, 1) if np.isfinite(mdt) and mdt > 0 else np.nan))
    stepd = pd.DataFrame(steps)
    msd.to_csv(OUT / "a5_method_effects.csv", index=False)
    stepd.to_csv(OUT / "a5_method_step_2023.csv", index=False)
    print("\n[5] αλλαγή μεθόδου 2023 (Hodges-Lehmann σε εποχική ανωμαλία):")
    for _, r in stepd.iterrows():
        print(f"    {r.parameter:<11} βήμα {r.hodges_lehmann_shift:+7.2f} "
              f"[{r.ci95_lo:+.2f}, {r.ci95_hi:+.2f}]  p={r.mannwhitney_p:.5f}  "
              f"= {r.step_over_MDT}× την ελάχιστη ανιχνεύσιμη τάση")

    # ── 6. το pH 9,0 του 2024-07-08: τι θα χρειαζόταν φυσικά ────────────────────
    d24 = piv[piv.time == "2024-07-08"]
    T24 = float(d24.temp_c.mean()); ph24 = float(d24.ph.mean())
    do24 = float(d24.do_mg_l.mean()); S24 = float(d24.model_so.mean())
    ph_rows = []
    for S in (33.0, 36.0, S24, 39.0):
        for TA in (2400, 2600, 2800):
            for scale, off in (("NBS→total (−0,13)", -0.13), ("ως αναφέρθηκε (total)", 0.0)):
                ph_t = ph24 + off
                base = 8.10                                  # τυπικό pH ανοιχτής θάλασσας, total
                d0 = float(dic_from_ta_ph(TA, base, T24, S))
                d1 = float(dic_from_ta_ph(TA, ph_t, T24, S))
                dO2 = (d0 - d1) * 1e-6 * 1.026 * 32 * 1000   # µmol/kg → mg/L
                cs = float(o2sat_mgL(T24, S))
                ph_rows.append(dict(
                    date="2024-07-08", T_c=round(T24, 2), S_PSU=round(S, 2), TA_umol_kg=TA,
                    ph_reported=round(ph24, 3), ph_scale=scale, ph_total_used=round(ph_t, 3),
                    dic_at_ph810=round(d0, 1), dic_at_reported_ph=round(d1, 1),
                    delta_dic_umol_kg=round(d0 - d1, 1),
                    implied_O2_production_mg_l=round(dO2, 2),
                    o2_sat_conc_mg_l=round(cs, 2),
                    predicted_do_if_no_gas_exchange=round(cs + dO2, 2),
                    predicted_sat_pct=round(100 * (cs + dO2) / cs, 0),
                    measured_do_mg_l=round(do24, 2),
                    measured_sat_pct=round(100 * do24 / cs, 1),
                    contradiction_mg_l=round((cs + dO2) - do24, 2),
                    # ── B2: το επιχείρημα που ΔΕΝ χρειάζεται τη στοιχειομετρία O₂ ──────────
                    # Το O₂ και το ανθρακικό ΔΕΝ εξισορροπούν στην ίδια κλίμακα χρόνου (Revelle
                    # buffer ≈ 10× αργότερο), άρα «το O₂ και το pH πάνε μαζί» είναι ΛΑΘΟΣ φυσική
                    # και δεν στηρίζει τίποτα. Αυτό που στέκει μόνο του: το απαιτούμενο drawdown
                    # ως ΠΟΣΟΣΤΟ του DIC — ανεξάρτητο από κάθε όρο ανταλλαγής αερίων.
                    dic_drawdown_pct_of_dic=round(100 * (d0 - d1) / d0, 1)))
    phc = pd.DataFrame(ph_rows)
    phc.to_csv(OUT / "a5_ph2024_carbonate.csv", index=False)

    # ── 6b. B2: η ΥΠΟΓΡΑΦΗ ΒΑΘΜΟΝΟΜΗΣΗΣ — same-day spread του pH στους 4 σταθμούς.
    # Δεν χρειάζεται καθόλου φυσική: αν 4 σταθμοί μιας λιμενολεκάνης δίνουν την ίδια τιμή
    # στα δύο δεκαδικά, το όργανο/η αναφορά μιλάει, όχι το νερό.
    phw = (o_clean[(o_clean.parameter == "ph") & o_clean.value.notna()]
           .pivot_table(index="time", columns="station_id", values="value"))
    phsp = pd.DataFrame(dict(
        time=phw.index.date, n_stations=phw.notna().sum(axis=1).values,
        ph_min=phw.min(axis=1).values, ph_max=phw.max(axis=1).values,
        spread=(phw.max(axis=1) - phw.min(axis=1)).values,
        ph_mean=phw.mean(axis=1).values))
    phsp["method"] = phsp.time.map(
        o_clean[o_clean.parameter == "ph"].groupby(o_clean.time.dt.date).method.first().to_dict())
    phsp = phsp.round(4)
    phsp.to_csv(OUT / "a5_ph_spread_by_campaign.csv", index=False)
    typ = phsp[~phsp.time.astype(str).isin(["2024-07-08", "2023-06-06"])].spread
    print(f"\n[6b] pH same-day spread στους 4 σταθμούς: τυπικό {typ.min():.2f}–{typ.max():.2f} "
          f"(median {typ.median():.2f}, n={len(typ)} δειγμ.)  ·  "
          f"2023-06-06 = {float(phsp.loc[phsp.time.astype(str) == '2023-06-06', 'spread'].iloc[0]):.2f}  ·  "
          f"2024-07-08 = {float(phsp.loc[phsp.time.astype(str) == '2024-07-08', 'spread'].iloc[0]):.2f} "
          f"(τιμές {float(phsp.loc[phsp.time.astype(str) == '2024-07-08', 'ph_min'].iloc[0]):.2f}–"
          f"{float(phsp.loc[phsp.time.astype(str) == '2024-07-08', 'ph_max'].iloc[0]):.2f})")
    sub = phc[(phc.S_PSU.round(2) == round(S24, 2)) & (phc.TA_umol_kg == 2600)]
    print(f"\n[6] pH 2024-07-08 = {ph24:.2f} στους {T24:.1f} °C (S={S24:.2f} ΜΟΝΤ):")
    for _, r in sub.iterrows():
        print(f"    {r.ph_scale}: ΔDIC {r.delta_dic_umol_kg:.0f} µmol/kg από {r.dic_at_ph810:.0f} "
              f"= drawdown {r.dic_drawdown_pct_of_dic:.0f} % του DIC "
              f"(ΑΥΤΟ είναι το επιχείρημα — δεν εξαρτάται από ανταλλαγή αερίων)· "
              f"σε ΚΛΕΙΣΤΟ σύστημα θα παρήγαγε {r.implied_O2_production_mg_l:.1f} mg/L O₂ "
              f"(κορεσμός {r.predicted_sat_pct:.0f} %)· μετρήθηκαν {r.measured_do_mg_l:.2f} mg/L "
              f"= {r.measured_sat_pct:.0f} %")
    print("     ΕΠΙΦΥΛΑΞΗ (B2): το O₂ εξισορροπεί με την ατμόσφαιρα σε ημέρες, το DIC/pH σε μήνες "
          "(Revelle buffer) — ΔΕΝ «πάνε μαζί». Η στοιχειομετρία ισχύει μόνο για ΚΛΕΙΣΤΟ σύστημα. "
          "Αγνοείται επίσης η αλκαλικότητα από πρόσληψη NO₃ (~+1 mol TA/mol) και ο photosynthetic "
          "quotient λαμβάνεται 1:1 (πραγματικός ~1,1–1,4).")

    # ── 7. figures ──────────────────────────────────────────────────────────────
    figures(camp_mean, tr, piv, phys, sus_out, stdf, cend, estd, o, phc, stepd, design,
            S24, T24, do24, ph24, band)

    print("\n" + C.CAVEAT)
    print("\nΤο σκέλος ΟΛΘ είναι ΜΕΤΡΗΣΗ. Μοντέλο μπαίνει μόνο ως (α) αλατότητα στον κορεσμό O₂ και "
          "(β) εποχικό gradient — και τα δύο δίνονται και ως εύρος ευαισθησίας.")
    print(f"\nCSV → {OUT}/a5_*.csv   PNG → {FIG}/a5_*.png")


# ═════════════════════════════════════════════════════════════════════════ figures
def _cens_campaigns(o, p):
    """Ανά δειγματοληψία: το όριο ανίχνευσης όταν ΚΑΝΕΝΑΣ σταθμός δεν έδωσε τιμή."""
    g = o[o.parameter == p]
    r = g.groupby("time").agg(ndet=("value", "count"), dl=("detection_limit", "max"))
    return r[(r.ndet == 0)].reset_index()


def figures(camp_mean, tr, piv, phys, sus, stdf, cend, estd, o, phc, stepd, design,
            S24, T24, do24, ph24, band):
    plt.rcParams.update({"figure.dpi": 130, "font.size": 8.5, "axes.grid": True,
                         "grid.alpha": 0.25, "axes.spines.top": False, "axes.spines.right": False})
    cmn = tr[tr.scope == "campaign_mean"].set_index("parameter")
    usp = tr[tr.scope == "uncensored_span"].set_index("parameter")
    step = stepd.set_index("parameter")

    # ── F1: τάσεις ανά παράμετρο ────────────────────────────────────────────────
    show = ["temp_c", "ph", "do_mg_l", "do_sat_s38", "tss_mg_l", "ba_ug_l"]
    fig, axes = plt.subplots(2, 3, figsize=(13, 6.8))
    for ax, p in zip(axes.ravel(), show):
        g = camp_mean[camp_mean.parameter == p].sort_values("time")
        src = cmn.loc[p] if p in cmn.index and bool(cmn.loc[p].get("estimable", False)) else (
            usp.loc[p] if p in usp.index and bool(usp.loc[p].get("estimable", False)) else None)
        for ss, mk, cl, lb in (("warm", "o", "#c0392b", "θερμή (Απρ–Ιούλ)"),
                               ("cold", "s", "#2471a3", "ψυχρή (Οκτ–Δεκ)")):
            gg = g[g.season == ss]
            ax.plot(gg.time, gg.value, mk, color=cl, ms=5.5, label=lb)
        cc = _cens_campaigns(o, p)
        if len(cc):
            ax.plot(cc.time, cc.dl, "v", mfc="none", mec="#7b241c", ms=8, mew=1.2,
                    label="δειγματοληψία με ΚΑΜΙΑ τιμή\n(δείχνει το όριο ανίχνευσης)")
        if src is not None:
            b = float(src.sen_slope_per_decade); sig = bool(src.significant_005)
            sel = g
            if p in usp.index and bool(usp.loc[p].get("estimable", False)) and (
                    p not in cmn.index or not bool(cmn.loc[p].get("estimable", False))):
                sel = g[(g.time >= usp.loc[p].span_first) & (g.time <= usp.loc[p].span_last)]
            for ss, cl in (("warm", "#c0392b"), ("cold", "#2471a3")):
                gg = sel[sel.season == ss]
                if len(gg) < 3:
                    continue
                ic = np.median(gg.value.values - b * gg.t_dec.values)
                ax.plot(gg.time, ic + b * gg.t_dec.values, "-" if sig else "--", color=cl, lw=1.4, alpha=.85)
            mdt = src.get("min_detectable_trend_per_decade", np.nan)
            sp = (f"  [μόνο {src.span_first}→{src.span_last}, χωρίς λογοκρισία]"
                  if isinstance(src.get("span_first", None), str) else "")
            ax.set_title(f"{GR.get(p, p)}{sp}\nSen {b:+.3g}/δεκ  p={src.p_perm:.3f}"
                         f"{' — ΤΑΣΗ' if sig else ' — καμία τάση'}   MDT ±{mdt:.3g}/δεκ", fontsize=8)
        else:
            r0 = cmn.loc[p] if p in cmn.index else None
            ax.set_title(f"{GR.get(p, p)}\nΜΗ ΕΚΤΙΜΗΣΙΜΗ ΤΑΣΗ", fontsize=8, color="#7b241c")
        # η αλλαγή μεθόδου του 2023 πάνω στα O₂ panels
        if p in ("do_mg_l", "do_sat_s38") and p in step.index:
            ax.axvspan(pd.Timestamp("2023-01-01"), pd.Timestamp("2024-12-31"), color="#f9e79f", alpha=.55, zorder=0)
            r = step.loc[p]
            ax.annotate(f"νέα μέθοδος 2023\n(APHA 4500-O G)\nβήμα {r.hodges_lehmann_shift:+.2f}\n"
                        f"[{r.ci95_lo:+.2f}, {r.ci95_hi:+.2f}]",
                        (0.31, 0.03), xycoords="axes fraction", fontsize=6.6, color="#7b241c")
            pre = tr[(tr.parameter == p) & (tr.scope == "campaign_mean")]
            p23 = PRE23.get(p)
            if p23 is not None:
                ax.annotate(f"2014–2022 μόνο: Sen {p23[0]:+.2f}/δεκ, p={p23[1]:.2f}\n→ δεν είναι τάση, είναι ΒΗΜΑ",
                            (0.02, 0.87), xycoords="axes fraction", fontsize=6.6, color="#1a5276")
        if p == "temp_c":
            a = float(design.artefact_C_per_decade.iloc[0])
            ax.annotate(f"η ημερομηνία της θερμής δειγματοληψίας μετακινήθηκε\n"
                        f"{float(design.sen_slope_days_per_year.iloc[0]):+.1f} ημέρες/έτος ⇒ ψευδο-τάση "
                        f"{a:+.1f} °C/δεκ — ΜΕΓΑΛΥΤΕΡΗ από ό,τι μετρήθηκε",
                        (0.03, 0.03), xycoords="axes fraction", fontsize=6.6, color="#7b241c")
        if p == "ph":
            ax.axhline(8.95, color="#7b241c", ls=":", lw=1)
            _ph = o[(o.parameter == "ph") & o.value.notna()]
            ax.annotate(f"8,95 (2024)· {_ph.method.nunique()} μέθοδοι σε {_ph.time.nunique()} δειγματοληψίες"
                        "\nκάθε κλίση είναι κλίση μεθόδου",
                        (0.03, 0.83), xycoords="axes fraction", fontsize=6.6, color="#7b241c")
        if p == "ba_ug_l" and p in usp.index:
            ax.annotate(f"το ΜΟΝΟ μέταλλο με συνεχόμενο κομμάτι χωρίς\nλογοκρισία: "
                        f"{usp.loc[p].span_first} → {usp.loc[p].span_last}",
                        (0.03, 0.86), xycoords="axes fraction", fontsize=6.6, color="#1a5276")
        ax.tick_params(axis="x", rotation=30, labelsize=7)
    h, l = axes[0, 0].get_legend_handles_labels()
    h2, l2 = axes[1, 2].get_legend_handles_labels()
    for hh, ll in zip(h2, l2):
        if ll not in l:
            h.append(hh); l.append(ll)
    fig.legend(h, l, fontsize=7.5, loc="lower center", ncols=3, frameon=False,
               bbox_to_anchor=(0.5, -0.005))
    _t = cmn.loc["temp_c"]
    fig.suptitle(f"a5 — τάσεις ΟΛΘ {o.time.dt.year.min()}–{o.time.dt.year.max()} (ΜΕΤΡΗΣΗ): seasonal Mann-Kendall "
                 f"σε {o.time.nunique()} δειγματοληψίες, δύο εποχές (θερμή n={int(_t.n_warm)} / ψυχρή n={int(_t.n_cold)})\n"
                 "συνεχής γραμμή = τάση p<0,05 · διακεκομμένη = καμία τάση · "
                 "MDT = η μικρότερη τάση που ΘΑ ΜΠΟΡΟΥΣΕ να ανιχνεύσει αυτή η σειρά (80 % power)",
                 fontsize=9.5)
    fig.tight_layout(rect=[0, 0.055, 1, 0.91])
    fig.savefig(FIG / "a5_trends.png", bbox_inches="tight"); plt.close(fig)

    # ── F2: σταθμοί ─────────────────────────────────────────────────────────────
    ps = ["temp_c", "do_mg_l", "ph", "tss_mg_l"]
    fig, axes = plt.subplots(1, 4, figsize=(13.4, 4.3))
    for ax, p in zip(axes, ps):
        w = (o[(o.parameter == p) & (o.qc != "suspect") & o.value.notna()]
             .pivot_table(index="time", columns="station_id", values="value")).dropna()
        if not len(w):
            ax.axis("off"); continue
        dev = w.sub(w.mean(axis=1), axis=0)
        ax.boxplot([dev[c].values for c in dev.columns], tick_labels=list(dev.columns), widths=0.55,
                   medianprops=dict(color="#c0392b"), flierprops=dict(ms=3, mec="#888"))
        for k, c in enumerate(dev.columns, start=1):
            ax.plot(np.full(len(dev), k) + C.rng("fig_jitter_station_dev", p, c).normal(0, 0.05, len(dev)), dev[c], ".",
                    color="#2471a3", ms=3, alpha=.55)
        r = stdf[stdf.parameter == p]
        for k, (_, rr) in enumerate(r.iterrows(), start=1):
            hit = (rr.ci95_lo > 0) or (rr.ci95_hi < 0)
            ax.errorbar(k, rr.mean_dev_from_daily_mean, yerr=[[rr.mean_dev_from_daily_mean - rr.ci95_lo],
                        [rr.ci95_hi - rr.mean_dev_from_daily_mean]], fmt="D", ms=4.5,
                        color="#117864" if hit else "#7f8c8d", capsize=3, lw=1.3, zorder=5)
        ax.axhline(0, color="k", lw=0.8)
        if len(r):
            r0 = r.iloc[0]
            ax.set_title(f"{GR.get(p, p)}\nFriedman (μπλοκ ανά ημέρα) p={r0.friedman_p:.3f} · W={r0.kendall_W:.2f}\n"
                         f"Kruskal (ΧΩΡΙΣ μπλοκ) p={r0.kruskal_p:.2f} — δεν βλέπει τίποτα\n"
                         f"ίδια μέρα: μέσο spread {r0.mean_daily_spread:.2f}, max {r0.max_daily_spread:.2f}",
                         fontsize=7.6)
        ax.set_ylabel("απόκλιση από τον μέσο των 4 σταθμών\nτης ίδιας ημέρας" if p == ps[0] else "", fontsize=7.5)
    fig.suptitle("a5 — διαφέρουν οι 4 «σταθμοί»; (ΜΕΤΡΗΣΗ) · πράσινο = 95 % CI του μέσου που ΔΕΝ περνάει το μηδέν\n"
                 f"ΠΡΟΣΟΧΗ: ο ΟΛΘ δίνει ονομασία σταθμού σε {o.dropna(subset=['station_label']).time.nunique()}/"
                 f"{o.time.nunique()} εκθέσεις και 2 από τους 4 ονομάζονται "
                 "ΔΙΑΦΟΡΕΤΙΚΑ στις δύο — αυτό είναι τεστ στη ΣΤΗΛΗ της έκθεσης, όχι σε θέση στον χάρτη",
                 fontsize=9)
    fig.tight_layout(rect=[0, 0, 1, 0.85])
    fig.savefig(FIG / "a5_stations.png", bbox_inches="tight"); plt.close(fig)

    # ── F3: λογοκριμένα ─────────────────────────────────────────────────────────
    fig, axes = plt.subplots(1, 2, figsize=(13.6, 5.4), width_ratios=[1.15, 1])
    ax = axes[0]
    mets = [m for m in METALS if (cend.parameter == m).any()]
    cd = cend.set_index("parameter")
    for k, m in enumerate(mets):
        g = o[o.parameter == m]
        det = g[~g.censored]; cen = g[g.censored & g.detection_limit.notna()]
        if not bool(cd.loc[m, "pooled_estimable"]):
            ax.axhspan(k - .45, k + .45, color="#fdecea", zorder=0)
        ax.scatter(det.value, np.full(len(det), k) + C.rng("fig_jitter_censored_det", p).normal(0, .07, len(det)), s=17,
                   color="#1e8449", zorder=3, label="μετρημένη τιμή" if k == 0 else None)
        ax.scatter(cen.detection_limit, np.full(len(cen), k) + C.rng("fig_jitter_censored_cen", p).normal(0, .07, len(cen)), s=22,
                   marker="<", color="#c0392b", alpha=.7, zorder=2,
                   label="«< όριο ανίχνευσης» — το σημείο είναι το ΟΡΙΟ,\nη τιμή είναι κάπου αριστερά του"
                   if k == 0 else None)
    ax.set_yticks(range(len(mets)))
    ax.set_yticklabels([f"{m.split('_')[0].upper()}  ({cd.loc[m,'censored_pct']:.0f} % <DL)" for m in mets])
    ax.set_ylim(-.6, len(mets) - .4)
    ax.set_xscale("log"); ax.set_xlabel("µg/L (λογαριθμικός άξονας)")
    ax.legend(fontsize=7.2, loc="upper left", framealpha=.95)
    ax.set_title("Πού κάθεται το όριο ανίχνευσης σε σχέση με ό,τι μετρήθηκε ποτέ\n"
                 "ροζ γραμμή = ΜΗ ΕΚΤΙΜΗΣΙΜΟ. Στο ΑΡΣΕΝΙΚΟ κάθε κόκκινο είναι ΔΕΞΙΑ από κάθε πράσινο:\n"
                 "το «κάτω από όριο» σημαίνει «κάτω από 20–100× τη μεγαλύτερη τιμή που μετρήθηκε ποτέ»",
                 fontsize=8.2)
    ax = axes[1]
    ue = estd.set_index("parameter")
    ys = np.arange(len(mets))[::-1]
    allv = np.concatenate([ue.loc[mets, c].astype(float).values for c in
                           ("subst_half_dl_median", "detects_only_median", "ros_median")])
    allv = allv[np.isfinite(allv) & (allv > 0)]
    xlo, xhi = allv.min() / 4, allv.max() * 2
    ax.set_xlim(xlo, xhi * 9)
    xtxt = xhi * 1.35
    for k, m in zip(ys, mets):
        r = ue.loc[m]
        if not bool(r.pooled_estimable):
            ax.axhspan(k - .45, k + .45, color="#fdecea", zorder=0)
        ax.plot(r.subst_half_dl_median, k, "s", color="#f5b041", ms=8, zorder=3,
                label="substitution DL/2 (ό,τι κάνουν οι περισσότεροι)" if k == ys[0] else None)
        ax.plot(r.detects_only_median, k, "^", color="#c0392b", ms=8, zorder=3,
                label="μόνο τα detects (ό,τι κάνει ένα naive script)" if k == ys[0] else None)
        if np.isfinite(r.get("ros_median", np.nan)):
            lo, hi = r.get("ros_median_ci_lo", np.nan), r.get("ros_median_ci_hi", np.nan)
            if np.isfinite(lo) and np.isfinite(hi):
                ax.plot([lo, hi], [k, k], "-", color="#1a5276", lw=1.6, zorder=2)
            ax.plot(r.ros_median, k, "o", color="#1a5276", ms=8, zorder=4,
                    label="ROS (Helsel-Cohn) + 95 % CI bootstrap" if k == ys[0] else None)
            ax.annotate(f"×{r.subst_halfDL_over_ros:g}  /  ×{r.detects_only_over_ros:g}",
                        (xtxt, k), fontsize=6.8, va="center", color="#444")
    ax.set_yticks(ys); ax.set_yticklabels([m.split("_")[0].upper() for m in mets], fontsize=8)
    ax.set_xscale("log"); ax.set_xlabel("εκτιμώμενος διάμεσος (µg/L, λογαριθμικός άξονας)")
    ax.set_ylim(-.7, len(mets) - .1)
    ax.legend(fontsize=6.8, loc="lower left", framealpha=.95, ncols=1)
    ax.set_title("Ο ίδιος διάμεσος με τρεις μεθόδους.\n"
                 "Το substitution DL/2 τον ανεβάζει έως ×119· τα «μόνο detects» έως ×12.\n"
                 "Δεξιά: DL/2÷ROS  /  μόνο-detects÷ROS", fontsize=8.2)
    _m = cend[cend.parameter.isin(METALS)]
    fig.suptitle(f"a5 — τα μέταλλα του ΟΛΘ: {_m.censored_pct.min():.0f}–{_m.censored_pct.max():.0f} % των τιμών "
                 f"είναι «κάτω από όριο», το όριο αλλάζει έως {_m.dl_ratio.max():.0f}× μέσα στη σειρά,\n"
                 f"και {int(_m.n_censored_without_DL.sum())} από τις {int((_m.n - _m.n_detect).sum())} λογοκριμένες "
                 "γραμμές δεν λένε καν ΠΟΙΟ είναι το όριο (ΜΕΤΡΗΣΗ)", fontsize=9.5)
    fig.tight_layout(rect=[0, 0, 1, 0.90])
    fig.savefig(FIG / "a5_censored.png", bbox_inches="tight"); plt.close(fig)

    # ── F4: το DO που δεν γίνεται ───────────────────────────────────────────────
    fig, axes = plt.subplots(1, 2, figsize=(12.8, 5.2), width_ratios=[1.2, 1])
    ax = axes[0]
    tt = np.linspace(8, 30, 200)
    ax.plot(tt, o2sat_mgL(tt, 0.0), "-", color="#2471a3", lw=1.7,
            label="100 % κορεσμός σε ΓΛΥΚΟ νερό (S=0) — απόλυτο φυσικό μέγιστο")
    ax.plot(tt, o2sat_mgL(tt, 38.0), "-", color="#117864", lw=1.7,
            label="100 % κορεσμός σε θαλασσινό (S=38) — το πραγματικό")
    ax.fill_between(tt, o2sat_mgL(tt, 38.0), o2sat_mgL(tt, 0.0), color="#d6eaf8", alpha=.6)
    ok = phys[~phys.qc_suspect]
    ax.plot(ok.temp_c, ok.do_mg_l, "o", color="#1e8449", ms=5,
            label=f"ΟΛΘ, {int(ok.do_mg_l.notna().sum())} κανονικές τιμές")
    for _, r in sus.iterrows():
        ax.annotate("", xy=(r.temp_c, r.do_mg_l / 2), xytext=(r.temp_c, r.do_mg_l),
                    arrowprops=dict(arrowstyle="->", color="#f39c12", lw=1.1, alpha=.9))
    ax.plot(sus.temp_c, sus.do_mg_l, "X", color="#c0392b", ms=11,
            label=f"ΟΛΘ, {len(sus)} τιμές qc='suspect' ({' & '.join(sorted(sus.time.dt.date.astype(str).unique()))})")
    ax.plot(sus.temp_c, sus.do_mg_l / 2, "P", color="#f39c12", ms=9, mec="k", mew=.4,
            label="οι ίδιες τιμές ÷ 2")
    ax.set_xlabel("θερμοκρασία που μέτρησε ο ΟΛΘ (°C)")
    ax.set_ylabel("διαλυμένο οξυγόνο (mg/L)")
    ax.legend(fontsize=7.2, loc="lower left", framealpha=.95)
    ax.set_ylim(3, 25)
    ax.set_title(f"Οι 8 ύποπτες τιμές είναι {sus.do_sat_fresh.min():.0f}–{sus.do_sat_fresh.max():.0f} % "
                 f"του μέγιστου που επιτρέπει η φυσική\n(Garcia & Gordon 1992 / Benson-Krause). "
                 f"Διά 2 πέφτουν σε {sus.do_halved_sat_fresh.min():.0f}–{sus.do_halved_sat_fresh.max():.0f} % — "
                 f"μέσα στη ζώνη των άλλων {int(ok.do_mg_l.notna().sum())}.", fontsize=8.4)
    ax = axes[1]
    good = phys.dropna(subset=["cs_implied", "temp_c"])
    ax.plot(tt, o2sat_mgL(tt, 0.0), "-", color="#2471a3", lw=1.7, label="Benson-Krause S=0 (γλυκό)")
    ax.plot(tt, o2sat_mgL(tt, 38.0), "-", color="#117864", lw=1.7, label="Benson-Krause S=38 (θαλασσινό)")
    ax.plot(good.temp_c, good.cs_implied, "o", color="#7d3c98", ms=5,
            label="Cs που ΥΠΟΝΟΕΙ η έκθεση = do_mg_l ÷ (do_pct/100)")
    ax.set_xlabel("θερμοκρασία (°C)"); ax.set_ylabel("συγκέντρωση κορεσμού (mg/L)")
    ax.legend(fontsize=7.2)
    ax.set_title("Το «% κορεσμού» της έκθεσης είναι υπολογισμένο σε πίνακα ΓΛΥΚΟΥ νερού:\n"
                 f"διάμεσο σφάλμα {phys.err_fresh.median():+.1f} % ως προς S=0, "
                 f"{phys.err_s38.median():+.1f} % ως προς S=38.\n"
                 "Άρα κάθε ποσοστό της έκθεσης είναι ~20 % ΧΑΜΗΛΑ.", fontsize=8.4)
    fig.suptitle("a5 — «φαίνεται λάθος» → «να ο αριθμός που το κάνει αδύνατο» (ΜΕΤΡΗΣΗ + φυσική)",
                 fontsize=9.5)
    fig.tight_layout(rect=[0, 0, 1, 0.91])
    fig.savefig(FIG / "a5_do_impossible.png", bbox_inches="tight"); plt.close(fig)

    # ── F5: η αντίφαση pH 9,0 ↔ DO ──────────────────────────────────────────────
    fig, axes = plt.subplots(1, 2, figsize=(12.4, 4.9), width_ratios=[1, 1.05])
    ax = axes[0]
    g = piv.dropna(subset=["ph", "do_sat_s38"])
    g0 = g[g.time < "2024-01-01"]; g1 = g[g.time >= "2024-01-01"]
    sub26 = phc[(phc.TA_umol_kg == 2600)]
    need = float(sub26.predicted_sat_pct.min())
    ax.plot(g0.ph, g0.do_sat_s38, "o", color="#2471a3", ms=5.5,
            label=f"{g0.time.dt.year.min()}–{g0.time.dt.year.max()} ({g0.time.nunique()} δειγματοληψίες)")
    ax.plot(g1.ph, g1.do_sat_s38, "X", color="#c0392b", ms=12, label="2024-07-08")
    ax.axhline(100, color="k", lw=.9, ls=":")
    ax.annotate("100 % κορεσμός", (7.86, 103), fontsize=7)
    ax.axhspan(200, 260, color="#fdecea")
    ax.annotate(f"εδώ ↑ θα ήταν το νερό αν το pH 8,95\nοφειλόταν σε φωτοσύνθεση:\n"
                f"{need:.0f} % κορεσμού", (8.55, 212), fontsize=7.4, color="#7b241c")
    ax.annotate("", xy=(8.95, 205), xytext=(8.95, 90),
                arrowprops=dict(arrowstyle="->", color="#7b241c", lw=1.5))
    ax.set_ylim(40, 262)
    ax.set_xlabel("pH (όπως αναφέρθηκε)")
    ax.set_ylabel("κορεσμός O₂ (%) — ξαναϋπολογισμένος σε S=38")
    ax.legend(fontsize=7.4, loc="upper left")
    ax.set_title("Το ζεύγος pH–O₂ δεν εξηγείται:\nτο pH λέει «έντονη άνθιση», το O₂ λέει «υποκορεσμός»", fontsize=8.4)
    ax = axes[1]
    lbl = [f"S={r.S_PSU:.0f}\n{'NBS→total' if 'NBS' in r.ph_scale else 'ως αναφ.'}" for _, r in sub26.iterrows()]
    xs = np.arange(len(sub26))
    ax.bar(xs, sub26.predicted_do_if_no_gas_exchange, .62, color="#a9cce3",
           label="O₂ που ΘΑ έπρεπε να υπάρχει αν το pH οφείλεται σε φωτοσύνθεση")
    ax.bar(xs, [do24] * len(sub26), .62, color="#c0392b", label=f"O₂ που μετρήθηκε ({do24:.2f} mg/L)")
    for x, v in zip(xs, sub26.predicted_do_if_no_gas_exchange):
        ax.annotate(f"{v:.0f}", (x, v + .4), ha="center", fontsize=6.8)
    ax.set_xticks(xs); ax.set_xticklabels(lbl, fontsize=6.6)
    ax.set_ylabel("mg/L O₂"); ax.set_ylim(0, 36)
    ax.legend(fontsize=7, loc="upper left")
    ax.set_title(f"TA = 2600 µmol/kg, T = {T24:.1f} °C. Για pH {ph24:.2f} χρειάζεται απορρόφηση\n"
                 f"{sub26.delta_dic_umol_kg.min():.0f}–{sub26.delta_dic_umol_kg.max():.0f} µmol/kg DIC ⇒ "
                 f"{sub26.implied_O2_production_mg_l.min():.0f}–{sub26.implied_O2_production_mg_l.max():.0f} mg/L O₂. "
                 f"\nΤο συμπέρασμα δεν αλλάζει με την αλατότητα (S=33–39) ούτε με την κλίμακα pH.", fontsize=8.2)
    fig.suptitle("a5 — 2024-07-08: pH 8,90–9,00 μαζί με O₂ ΚΑΤΩ από τον κορεσμό. Τα δύο δεν συνυπάρχουν.\n"
                 "(ανθρακικό σύστημα: Lueker et al. 2000 / Dickson 1990 / Uppström 1974· "
                 "η αλατότητα είναι ΜΟΝΤ και δίνεται ως εύρος)", fontsize=9.3)
    fig.tight_layout(rect=[0, 0, 1, 0.88])
    fig.savefig(FIG / "a5_ph_do_contradiction.png", bbox_inches="tight"); plt.close(fig)


if __name__ == "__main__":
    main()
