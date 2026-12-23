#!/usr/bin/env python3
"""
a6 — Αξίζει σε τίποτα η σειρά PM10/PM2.5 του λιμανιού;

ΕΡΩΤΗΣΗ: τα 3.255 ημερήσια PM του σταθμού «Πύλη 10Α» (data/curated/air_pm_measurements.csv,
ΜΕΤΡΗΣΗ, ΟΛΘ ΑΕ) είναι ατμοσφαιρικά, όχι θαλάσσια. Τρεις υποψήφιοι λόγοι να τα κρατήσουμε,
και κάθε ένας ΔΟΚΙΜΑΖΕΤΑΙ, δεν υποτίθεται:
  (α) συνδέονται με κάτι θαλάσσιο; — εισβολές σκόνης Σαχάρας ανεβάζουν το PM10 και ίσως
      τροφοδοτούν τον κόλπο με θρεπτικά → χλωροφύλλη·
  (β) δίνουν κλιματικό context πόλης/λιμανιού που ενδιαφέρει ένα ταμείο·
  (γ) είναι εκτός αντικειμένου.

ΤΙ ΤΡΕΧΕΙ
  1. κάλυψη & ποιότητα ανά έτος, με τα όρια αλλαγής μεθόδου            → a6_coverage.csv
  2. είναι το PM2.5 ανεξάρτητη μέτρηση; (R² PM2.5~PM10 ανά έτος)       → a6_pm25_independence.csv
  3. υπερβάσεις του ημερήσιου ορίου ΕΕ 50 µg/m³ ανά έτος               → a6_exceedances.csv
  4. ανιχνευτής σκόνης από τον λόγο PM2.5/PM10 (ΜΕΤΡΗΣΗ)              → a6_dust_events.csv
  5. event study: chl του Copernicus γύρω από τα επεισόδια σκόνης      → a6_dust_chl_lag.csv
  6. ημερομηνίες δειγματοληψίας ΟΛΘ vs PM την ίδια μέρα                → a6_olth_pm.csv

ΤΡΟΠΟΣ: `tools/copernicus/.venv/bin/python tools/analysis/a6_air.py` από τη ρίζα του repo.
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, "tools/analysis")
import common as C  # noqa: E402

CUR = Path("data/curated/air_pm_measurements.csv")
NAME = "a6"
# Ένας RNG ανά υπολογισμό, με seed από το όνομά του (C.rng, common.py) — όχι μία κοινή
# γεννήτρια που η σειρά των κλήσεων της αλλάζει τα νούμερα (audit 2026-09-07).

# Όρια εποχών μεθόδου — από τα ίδια τα PDF (πεδίο `method`), όχι υπόθεση.
ERA_ORDER = ["gravimetric", "mixed2020", "grimm180", "grimmEDM280"]
ERA_LABEL = {
    "gravimetric": "ΕΝ 12341/14907 βαρυμετρική (2014–2019)",
    "mixed2020": "DustTrak/VEREWA (Μάι–Ιουν 2020)",
    "grimm180": "GRIMM 180+ (2020–2023/09)",
    "grimmEDM280": "GRIMM EDM 280 (2023/10→)",
}
EU_PM10_LIMIT = 50.0      # ημερήσια οριακή τιμή, Οδηγία 2008/50/ΕΚ
EU_PM10_ALLOWED_DAYS = 35  # επιτρεπόμενες υπερβάσεις ανά έτος
# Έτη όπου το PM2.5 δεν είναι ανεξάρτητη μέτρηση (βλ. βήμα 2) — εκτός κάθε ανάλυσης λόγου.
DERIVED_PM25_YEARS = (2014, 2016)


# Λόγοι να ΜΗΝ μετρήσει μια τιμή: λείπει, όργανο σε service, μήνας-διπλότυπο, ή φυσικά αδύνατη.
# Το `valid_reported == "no"` ΔΕΝ είναι εδώ επίτηδες: οι σημαίες υπάρχουν μόνο 2014–2022 και
# λείπουν 2023-03→2024-06, οπότε αν τις εφαρμόζαμε θα μετρούσαμε τα παλιά έτη με άλλον ορισμό
# από τα πρόσφατα. Μετράμε ΟΛΕΣ τις παρούσες τιμές και δίνουμε το `Valid=no` χωριστά.
BAD_FLAGS = {"missing", "service", "duplicate_month_pair", "negative", "pm25_gt_pm10"}


def load_pm() -> pd.DataFrame:
    pm = pd.read_csv(CUR, parse_dates=["date"])
    pm["flag"] = pm["flag"].fillna("")
    pm["valid_reported"] = pm["valid_reported"].fillna("")
    v = pm.pivot_table(index="date", columns="parameter", values="value", aggfunc="first")
    f = pm.pivot_table(index="date", columns="parameter", values="flag", aggfunc="first")
    va = pm.pivot_table(index="date", columns="parameter", values="valid_reported", aggfunc="first")
    m = pm.pivot_table(index="date", columns="parameter", values="method", aggfunc="first")
    d = pd.DataFrame({
        "pm10": v["pm10_ug_m3"].where(~f["pm10_ug_m3"].isin(BAD_FLAGS)),
        "pm25": v["pm25_ug_m3"].where(~f["pm25_ug_m3"].isin(BAD_FLAGS)),
        "valid10": va["pm10_ug_m3"], "valid25": va["pm25_ug_m3"],
        "method": m["pm10_ug_m3"],
    })
    d["era"] = np.where(d.index < "2020-01-01", "gravimetric",
                        np.where(d.index < "2023-10-01", "grimm180", "grimmEDM280"))
    d.loc[d["method"].str.contains("DustTrak|VEREWA", na=False), "era"] = "mixed2020"
    d["year"] = d.index.year
    d["ratio"] = d.pm25 / d.pm10
    return d


# ---------------------------------------------------------------- 1. κάλυψη

def coverage(d: pd.DataFrame, raw: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for y, g in d.groupby("year"):
        # 182 = 1/1→30/6/2024: γεγονός ΚΑΛΥΨΗΣ της λήψης μας, όχι του ημερολογίου — αν κατέβουν
        # τα PDF του 2024-07→, άλλαξέ το αλλιώς η κάλυψη ξεπερνά σιωπηλά το 100 %.
        leap = y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)
        exp = 182 if y == 2024 else (366 if leap else 365)
        r = raw[raw.year == y]
        r10 = r[r.parameter == "pm10_ug_m3"]
        eras = sorted(g.era.dropna().unique(), key=ERA_ORDER.index)
        # Το qc=suspect του importer έχει ΔΥΟ πηγές με ΔΙΑΦΟΡΕΤΙΚΗ μοίρα εδώ (audit «numbers» N-01):
        #   · flag σε BAD_FLAGS (duplicate_month_pair κ.λπ.) → ΕΞΩ από κάθε άθροισμα·
        #   · `Valid=no` χωρίς flag → qc=suspect αλλά ΜΕΤΡΙΕΤΑΙ επίτηδες (βλ. BAD_FLAGS παραπάνω).
        # Οι δύο στήλες τα χωρίζουν, ώστε η σελίδα να μη λέει «77 ημέρες έξω από κάθε άθροισμα»
        # για ημέρες που μετριούνται. Η τρίτη δείχνει πού θα έπεφτε η κάλυψη ΧΩΡΙΣ τις μετρημένες.
        sus10 = r10[r10.qc == "suspect"]
        sus_excl = int(sus10.flag.isin(BAD_FLAGS).sum())
        sus_counted = int((~sus10.flag.isin(BAD_FLAGS) & (sus10.value.astype(str) != "")).sum())
        n10 = int(g.pm10.notna().sum())
        rows.append({
            "year": y, "days_expected": exp,
            "pm10_days": n10, "pm25_days": int(g.pm25.notna().sum()),
            "capture_pm10_pct": round(100 * n10 / exp, 1),
            "capture_pm10_pct_excluding_valid_no": round(100 * (n10 - sus_counted) / exp, 1),
            "service_days": int((r10.flag == "service").sum()),
            "valid_no_days": int((r10.valid_reported == "no").sum()),
            "suspect_days": int((r10.qc == "suspect").sum()),
            "suspect_days_excluded": sus_excl,
            "suspect_days_counted": sus_counted,
            "eras": " + ".join(eras), "method_homogeneous": len(eras) == 1,
            "complete_year": exp in (365, 366) and 100 * n10 / exp >= 90,
        })
    return pd.DataFrame(rows)


# ------------------------------------------------ 2. είναι το PM2.5 μέτρηση;

def pm25_independence(d: pd.DataFrame) -> pd.DataFrame:
    """Ένα ΑΝΕΞΑΡΤΗΤΑ μετρημένο PM2.5 δεν μπορεί να ακολουθεί το PM10 με R²≈1: ο λόγος
    αλλάζει με την πηγή (καύση vs σκόνη). Πολύ υψηλό R² + μηδενική διασπορά λόγου σημαίνει
    ότι η τιμή παρήχθη από το PM10, δεν μετρήθηκε."""
    rows = []
    for y, g in d.dropna(subset=["pm10", "pm25"]).groupby("year"):
        if len(g) < 30:
            continue
        r = float(np.corrcoef(g.pm10, g.pm25)[0, 1])
        rows.append({"year": y, "n": len(g), "r": round(r, 4), "r2": round(r * r, 4),
                     "slope": round(float(np.polyfit(g.pm10, g.pm25, 1)[0]), 3),
                     "ratio_median": round(float(g.ratio.median()), 3),
                     "ratio_sd": round(float(g.ratio.std()), 3),
                     "verdict": "derived_from_pm10" if r * r > 0.95 else "independent"})
    return pd.DataFrame(rows)


# ---------------------------------------------------------- 3. υπερβάσεις ΕΕ

def exceedances(d: pd.DataFrame, cov: pd.DataFrame, w: pd.DataFrame) -> pd.DataFrame:
    """M7 — ΠΕΡΙΓΡΑΦΗ, ΟΧΙ ΣΥΜΜΟΡΦΩΣΗ. Τρία πράγματα εμποδίζουν κάθε compliance claim και
    γράφονται ως στήλες, όχι ως υποσημείωση:
      (α) `reference_method`: μόνο οι βαρυμετρικές εποχές (ΕΝ 12341/14907) είναι reference.
          Τα GRIMM 180 / EDM 280 είναι ΟΠΤΙΚΑ και σε 11 PDF δεν υπάρχει ΚΑΜΙΑ δήλωση
          ισοδυναμίας (grep `16450|ισοδυναμ|διόρθωσ` → 0).
      (β) `exceedances_minus_dust_days`: η οδηγία επιτρέπει αφαίρεση φυσικών συνεισφορών.
          Δεν την κάνουμε εμείς — αλλά χωρίς αυτή τη στήλη ο αριθμός διαβάζεται ως υπέρβαση
          ορίου ενώ περιέχει σαχάρειες εισβολές.
      (γ) το σημείο είναι ιδιόκτητος σταθμός περιμέτρου του ΟΛΘ (Πύλη 10Α), όχι τεκμηριωμένο
          σημείο του δικτύου εκτίμησης της οδηγίας — άρα το «όριο 35 ημερών» δεν εφαρμόζεται
          σε αυτόν τον αριθμό. Καμία στήλη δεν λέγεται «limit» ή «compliance»."""
    dust_days = set(w[w.dust].index.normalize()) if len(w) else set()
    rows = []
    for y, g in d.dropna(subset=["pm10"]).groupby("year"):
        c = cov[cov.year == y].iloc[0]
        exc_all = g.pm10 > EU_PM10_LIMIT
        gv = g[g.valid10 != "no"]          # ο ΑΛΛΟΣ ορισμός, για να φαίνονται και οι δύο
        exc_idx = pd.DatetimeIndex(g.index[exc_all]).normalize()
        # η ανίχνευση σκόνης δεν ορίζεται όπου το PM2.5 δεν είναι μέτρηση ή η εποχή είναι mixed2020
        dust_defined = bool(len(w) and y in set(pd.DatetimeIndex(w.index).year))
        n_dust_exc = int(sum(1 for t in exc_idx if t in dust_days)) if dust_defined else -1
        rows.append({
            "year": y, "days_with_value": len(g),
            "capture_pct": c.capture_pm10_pct,
            "days_pm10_gt50": int(exc_all.sum()),
            "exceedances_gt50": int(exc_all.sum()),          # παλιό όνομα, για συμβατότητα
            "exceedances_valid_only": int((gv.pm10 > EU_PM10_LIMIT).sum()),
            "dust_flagged_days_among_them": n_dust_exc if dust_defined else np.nan,
            "exceedances_minus_dust_days": (int(exc_all.sum()) - n_dust_exc) if dust_defined else np.nan,
            "dust_detection_available": dust_defined,
            "valid_no_days_present": int((g.valid10 == "no").sum()),
            "valid_flags_exist": bool((g.valid10 != "").any()),
            "exceedance_rate_pct": round(100 * exc_all.mean(), 1),
            "pm10_mean": round(float(g.pm10.mean()), 1),
            "pm10_p95": round(float(g.pm10.quantile(.95)), 1),
            "pm10_max": round(float(g.pm10.max()), 1),
            "eras": c.eras,
            "reference_method": bool(str(c.eras) == "gravimetric"),
            "comparable": bool(c.method_homogeneous and c.complete_year),
            "site": "ιδιόκτητος σταθμός ΟΛΘ ΑΕ, Πύλη 10Α — ΟΧΙ τεκμηριωμένο σημείο δικτύου οδηγίας",
        })
    return pd.DataFrame(rows)


# ------------------------------------------------------- 4. ανιχνευτής σκόνης

def dust_events(d: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Εισβολή σκόνης = χονδρόκοκκο σωματίδιο. Ανεβάζει το PM10 πολύ περισσότερο από το PM2.5,
    άρα ο λόγος PM2.5/PM10 ΠΕΦΤΕΙ — ενώ η καύση για θέρμανση τον ανεβάζει. Τα κατώφλια
    βγαίνουν από την ΙΔΙΑ την κατανομή ΑΝΑ ΕΠΟΧΗ ΜΕΘΟΔΟΥ, γιατί η αλλαγή οργάνου μετακινεί
    και το επίπεδο και τον λόγο (ο EDM 280 δίνει διάμεσο λόγο 0,43 έναντι 0,65 της βαρυμετρικής)."""
    w = d.dropna(subset=["pm10", "pm25"]).copy()
    w = w[~w.year.isin(DERIVED_PM25_YEARS)]      # το PM2.5 τους δεν είναι μέτρηση
    # Εδώ ΝΑΙ, οι σημαίες `Valid=no` κόβονται: ένας λόγος δύο τιμών είναι πολύ πιο ευαίσθητος σε
    # μια αμφισβητούμενη μέτρηση από ένα άθροισμα υπερβάσεων. Η ασυμμετρία δηλώνεται στα ευρήματα.
    w = w[(w.valid10 != "no") & (w.valid25 != "no")]
    # Η εποχή mixed2020 έχει 51 ημέρες και p90 ~24 µg/m³ — τρίτο του κατωφλίου των άλλων εποχών·
    # δεν είναι συγκρίσιμο κατώφλι, οπότε δεν συμμετέχει στην ανίχνευση.
    w = w[w.era != "mixed2020"]
    g = w.groupby("era")
    w["pm10_p90_era"] = g.pm10.transform(lambda s: s.quantile(.90))
    w["ratio_p25_era"] = g.ratio.transform(lambda s: s.quantile(.25))
    w["dust"] = (w.pm10 >= w.pm10_p90_era) & (w.ratio <= w.ratio_p25_era)
    thr = {e: (round(float(x.pm10.quantile(.90)), 1), round(float(x.ratio.quantile(.25)), 3))
           for e, x in g}
    return w, thr


# ------------------------------------------ 5. event study σκόνη → chl (ΜΟΝΤΕΛΟ)

def dust_chl(w: pd.DataFrame, lags=range(0, 11), win=10, nperm=2000) -> pd.DataFrame:
    """Συστάδα επεισοδίων vs controls ΤΗΣ ΙΔΙΑΣ ΕΠΟΧΗΣ ΤΟΥ ΕΤΟΥΣ (±10 ημέρες day-of-year).
    Χωρίς αυτό, τα επεισόδια (Μάρ–Ιούν) θα συγκρίνονταν με όλο το έτος και η εποχικότητα
    της χλωροφύλλης θα περνούσε για αποτέλεσμα. Το p βγαίνει από permutation ΜΕΣΑ στα ίδια
    εποχικά παράθυρα — όχι από t-test σε ημερήσιες αυτοσυσχετισμένες τιμές (README)."""
    chl = C.anomaly(C.load("chl"), "chl")
    cl = chl.groupby("time")["chl_z"].mean()
    cl.index = pd.to_datetime(cl.index)
    inwin = w.index.intersection(cl.index)
    w = w.loc[inwin]
    ev = w.index[w.dust]
    pool = w.index[~w.dust]
    doy = lambda ix: ix.dayofyear.to_numpy()
    pool_doy = doy(pool)

    # τα εποχικά παράθυρα δεν εξαρτώνται από το lag — υπολογίζονται μία φορά
    ctrls = []
    for e in ev:
        dd = np.abs(pool_doy - e.dayofyear)
        dd = np.minimum(dd, 365 - dd)
        ctrls.append(pool[dd <= win])

    rows = []
    for lag in lags:
        diffs, ctrl_vals = [], []
        for e, ctrl in zip(ev, ctrls):
            a = cl.get(e + pd.Timedelta(days=lag), np.nan)
            b = cl.reindex(ctrl + pd.Timedelta(days=lag)).dropna().to_numpy()
            if np.isnan(a) or len(b) < 10:
                continue
            diffs.append(a - b.mean())
            ctrl_vals.append(b)
        obs = float(np.mean(diffs))
        # permutation: «επεισόδιο» γίνεται μια ΤΥΧΑΙΑ ημέρα του ίδιου εποχικού παραθύρου,
        # συγκρινόμενη με τον ίδιο μέσο όρο παραθύρου → η εποχικότητα δεν μπορεί να περάσει για σήμα
        rg = C.rng("dust_chl_permutation", nperm, win, lag)
        draws = np.stack([rg.choice(b, size=nperm) - b.mean() for b in ctrl_vals])
        null = draws.mean(axis=0)
        # (b+1)/(B+1) — βλ. `common.perm_p`. Ο ωμός λόγος μπορεί να δώσει p = 0, που ένα
        # permutation test με B αναδιατάξεις ΔΕΝ μπορεί να υποστηρίξει: το κάτω όριο είναι 1/(B+1).
        p = C.perm_p(null, obs, two_sided=True)
        # leave-one-year-out: μήπως όλο το «σήμα» το φέρνει μία χρονιά; (README: ετήσιο resampling)
        yrs = np.array([e.year for e, c in zip(ev, ctrls)
                        if not np.isnan(cl.get(e + pd.Timedelta(days=lag), np.nan))
                        and len(cl.reindex(c + pd.Timedelta(days=lag)).dropna()) >= 10])
        dv = np.array(diffs)
        loyo = {int(y): round(float(dv[yrs != y].mean()), 3) for y in np.unique(yrs)}
        rows.append({"lag_days": lag, "n_events": len(diffs),
                     "mean_chl_z_diff": round(obs, 4),
                     "null_sd": round(float(null.std()), 4),
                     "effect_in_null_sd": round(obs / null.std(), 2),
                     "p_permutation": round(p, 4),
                     "loyo_min": min(loyo.values()), "loyo_max": max(loyo.values()),
                     "loyo": loyo})
    return pd.DataFrame(rows)


# ------------------------------------------------- 6. ΟΛΘ δειγματοληψίες vs PM

def olth_vs_pm(d: pd.DataFrame) -> pd.DataFrame:
    out = []
    for par in ("tss_mg_l", "temp_c"):
        o = C.olth(par, by_campaign=True)
        o["time"] = pd.to_datetime(o["time"])
        j = o.merge(d[["pm10", "pm25"]], left_on="time", right_index=True, how="left")
        j["parameter"] = par
        out.append(j[["time", "parameter", "value", "n", "pm10", "pm25"]])
    j = pd.concat(out, ignore_index=True)
    return j


# ---------------------------------------------------------------- figures

def fig_record(cov, exc, ind):
    fig, ax = plt.subplots(3, 1, figsize=(10.5, 10), sharex=True,
                           gridspec_kw={"height_ratios": [1.1, 1.4, 1.0]})
    yrs = cov.year.to_numpy()
    col = {"gravimetric": "#4C72B0", "mixed2020": "#C44E52",
           "grimm180": "#55A868", "grimmEDM280": "#8172B3"}
    era_of = lambda s: s.split(" + ")[0]

    ax[0].bar(yrs, cov.capture_pm10_pct, color=[col[era_of(e)] for e in cov.eras])
    ax[0].axhline(90, ls="--", lw=1, c="k")
    ax[0].set_ylabel("κάλυψη PM10 (%)")
    ax[0].set_title("Πύλη 10Α, ΟΛΘ ΑΕ — 3.255 ημερήσιες ΜΕΤΡΗΣΕΙΣ, 2014-02 → 2024-06",
                    loc="left", fontsize=12, weight="bold")
    ax[0].text(2015, 30, "2015\nαπουσιάζει\nαπό την πηγή", ha="center", fontsize=8)
    ax[0].set_ylim(0, 108)

    from matplotlib.colors import to_rgba
    ax[1].bar(exc.year, exc.exceedances_gt50,
              color=[to_rgba(col[era_of(e)], 1.0 if c else 0.35)
                     for e, c in zip(exc.eras, exc.comparable)])
    ax[1].axhline(EU_PM10_ALLOWED_DAYS, color="crimson", lw=1.6)
    ax[1].annotate(f"όριο ΕΕ: {EU_PM10_ALLOWED_DAYS} ημέρες/έτος", (2014, 39),
                   color="crimson", fontsize=9)
    ax[1].set_ylabel(f"ημέρες PM10 > {EU_PM10_LIMIT:.0f} µg/m³")
    for _, r in exc.iterrows():
        ax[1].text(r.year, r.exceedances_gt50 + 3, str(r.exceedances_gt50),
                   ha="center", fontsize=8)
    ax[1].text(2015, 105, "ξεθωριασμένα =\nμη συγκρίσιμα\n(μεικτή μέθοδος\nή κάλυψη <90 %)",
               ha="center", fontsize=7.5, color="#555555")

    ax[2].bar(ind.year, ind.r2, color=["#C44E52" if v == "derived_from_pm10" else "#999999"
                                       for v in ind.verdict])
    ax[2].axhline(0.95, ls="--", lw=1, c="k")
    ax[2].set_ylabel("R²  PM2.5 ~ PM10")
    ax[2].set_ylim(0, 1.15)
    ax[2].text(2020.5, 0.90, "2014 & 2016: το PM2.5 δεν είναι ανεξάρτητη μέτρηση "
                             "— παράγεται από το PM10 (R² > 0,95)",
               ha="center", fontsize=8, color="#C44E52")
    ax[2].set_xlabel("έτος")

    handles = [plt.Rectangle((0, 0), 1, 1, color=col[k]) for k in ERA_ORDER]
    fig.legend(handles, [ERA_LABEL[k] for k in ERA_ORDER], fontsize=8,
               loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, 0.035))
    for a in ax:
        a.grid(axis="y", alpha=.25)
        a.set_axisbelow(True)
    fig.text(0.01, 0.005, "ΜΕΤΡΗΣΗ (ΟΛΘ ΑΕ, CC BY-SA 4.0) · η αλλαγή οργάνου δεν συνοδεύεται "
                          "από δήλωση ισοδυναμίας — οι εποχές δεν συγκρίνονται μεταξύ τους",
             fontsize=7.5)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    p = C.FIG_DIR / f"{NAME}_pm_record.png"
    fig.savefig(p, dpi=150)
    plt.close(fig)
    return p


def fig_dust(w, lagdf, thr):
    fig, ax = plt.subplots(1, 3, figsize=(13, 4))
    dst, non = w[w.dust], w[~w.dust]
    ax[0].scatter(non.pm10, non.ratio, s=6, alpha=.25, c="#999999", label="υπόλοιπες")
    ax[0].scatter(dst.pm10, dst.ratio, s=12, alpha=.85, c="#C44E52", label="επεισόδιο σκόνης")
    ax[0].set_xscale("log")
    ax[0].set_xlabel("PM10 (µg/m³)")
    ax[0].set_ylabel("PM2.5 / PM10")
    ax[0].set_title(f"ανιχνευτής: PM10 ≥ p90 & λόγος ≤ p25\n{len(dst)} ημέρες από {len(w)}",
                    fontsize=10)
    ax[0].legend(fontsize=8)

    m = dst.groupby(dst.index.month).size().reindex(range(1, 13), fill_value=0)
    ax[1].bar(m.index, m.values, color="#C44E52")
    ax[1].set_xticks(range(1, 13))
    ax[1].set_xlabel("μήνας")
    ax[1].set_ylabel("ημέρες επεισοδίου")
    ax[1].set_title("εποχικότητα: αιχμή Μάρ–Ιούν\n(εποχή σκόνης Σαχάρας)", fontsize=10)

    ax[2].axhline(0, c="k", lw=1)
    ax[2].fill_between(lagdf.lag_days, -2 * lagdf.null_sd, 2 * lagdf.null_sd,
                       color="#cccccc", alpha=.6, label="±2 SD μηδενικής υπόθεσης")
    ax[2].plot(lagdf.lag_days, lagdf.mean_chl_z_diff, "o-", c="#4C72B0")
    ax[2].set_xlabel("ημέρες μετά το επεισόδιο")
    ax[2].set_ylabel("διαφορά chl_z vs εποχικά controls")
    ax[2].set_title("ΜΟΝΤΕΛΟ chl: η απόκλιση είναι ΑΡΝΗΤΙΚΗ\n— αντίθετη από τη λίπανση με σκόνη",
                    fontsize=10)
    ax[2].legend(fontsize=8, loc="upper right")
    ax[2].margins(y=0.30)
    for a in ax:
        a.grid(alpha=.25)
        a.set_axisbelow(True)
    w2 = lagdf.loc[lagdf.mean_chl_z_diff.abs().idxmax()]
    ax[2].text(0.03, 0.02, f"leave-one-year-out στο lag {int(w2.lag_days)}: "
                           f"{w2.loyo_min:.2f} έως {w2.loyo_max:.2f}\n→ δεν είναι σταθερό στα έτη",
               transform=ax[2].transAxes, fontsize=7.5, color="#555555", va="bottom", ha="left")
    fig.text(0.01, 0.005, "αριστερά/μέση: ΜΕΤΡΗΣΗ · δεξιά: ΜΟΝΤΕΛΟ Copernicus MEDSEA — "
                          "η εναπόθεση σκόνης δεν επαληθεύεται ότι είναι στο forcing του, "
                          "άρα το μοντέλο ούτε επιβεβαιώνει ούτε αναιρεί τη σύνδεση",
             fontsize=7.5)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    p = C.FIG_DIR / f"{NAME}_dust_test.png"
    fig.savefig(p, dpi=150)
    plt.close(fig)
    return p


# ---------------------------------------------------------------- main

def main() -> int:
    raw = pd.read_csv(CUR, parse_dates=["date"])
    d = load_pm()
    C.OUT_DIR.mkdir(parents=True, exist_ok=True)
    C.FIG_DIR.mkdir(parents=True, exist_ok=True)

    cov = coverage(d, raw)
    ind = pm25_independence(d)
    w, thr = dust_events(d)
    exc = exceedances(d, cov, w)
    lagdf = dust_chl(w)
    olth = olth_vs_pm(d)

    for name, df in (("coverage", cov), ("pm25_independence", ind), ("exceedances", exc),
                     ("dust_events", w[w.dust][["pm10", "pm25", "ratio", "era"]].round(3)),
                     ("dust_chl_lag", lagdf), ("olth_pm", olth)):
        p = C.OUT_DIR / f"{NAME}_{name}.csv"
        df.to_csv(p, index=(name == "dust_events"))
        print("→", p)

    print("\n=== 1. ΚΑΛΥΨΗ ==="); print(cov.to_string(index=False))
    print("\n=== 2. ΕΙΝΑΙ ΤΟ PM2.5 ΑΝΕΞΑΡΤΗΤΗ ΜΕΤΡΗΣΗ; ==="); print(ind.to_string(index=False))
    print("\n=== 3. ΗΜΕΡΕΣ ΜΕ PM10 > 50 µg/m³ στον ΙΔΙΟΚΤΗΤΟ ΣΤΑΘΜΟ ΟΛΘ (Πύλη 10Α) ===")
    print("ΠΡΟΣΟΧΗ (M7): περιγραφή, ΟΧΙ compliance. Το «όριο 35 ημερών» της οδηγίας ορίζεται για "
          "σημεία του δικτύου εκτίμησης με χωροθέτηση κατά την οδηγία και σε reference method· "
          "δεν έχει τεκμηριωθεί ότι αυτό το σημείο είναι τέτοιο, και οι φυσικές συνεισφορές "
          "(σαχάρεια σκόνη) ΔΕΝ αφαιρούνται από αυτούς τους αριθμούς.")
    print(exc[["year", "capture_pct", "days_pm10_gt50", "dust_flagged_days_among_them",
               "exceedances_minus_dust_days", "dust_detection_available", "eras",
               "reference_method", "comparable"]].to_string(index=False))
    cmpb = exc[exc.comparable]
    ref = exc[exc.comparable & exc.reference_method]
    print(f"συγκρίσιμα έτη (ομοιογενής μέθοδος & κάλυψη ≥90 %): {list(cmpb.year)}")
    print(f"   ημέρες > 50 σε αυτά: {list(cmpb.days_pm10_gt50)}")
    print(f"   μείον ημέρες σκόνης: {list(cmpb.exceedances_minus_dust_days)}")
    print(f"ΜΟΝΟ σε reference method (βαρυμετρική ΕΝ 12341/14907): έτη {list(ref.year)}, "
          f"ημέρες > 50 {list(ref.days_pm10_gt50)}, μείον σκόνη {list(ref.exceedances_minus_dust_days)}")
    print("τα υπόλοιπα συγκρίσιμα έτη είναι ΟΠΤΙΚΑ όργανα (GRIMM) χωρίς δήλωση ισοδυναμίας — "
          "οι αριθμοί τους δεν συγκρίνονται με βαρυμετρικούς")
    print("\n=== 4. ΕΠΕΙΣΟΔΙΑ ΣΚΟΝΗΣ ===")
    print("κατώφλια ανά εποχή μεθόδου (PM10 p90, λόγος p25):", thr)
    dst = w[w.dust]
    print(f"{len(dst)} ημέρες από {len(w)} ({100*len(dst)/len(w):.1f} %)  "
          f"· PM10 μέσος {dst.pm10.mean():.1f} vs {w[~w.dust].pm10.mean():.1f} µg/m³"
          f" · λόγος {dst.ratio.mean():.3f} vs {w[~w.dust].ratio.mean():.3f}")
    print("ανά μήνα:", dict(dst.groupby(dst.index.month).size()))
    print("\n=== 5. EVENT STUDY: chl (ΜΟΝΤΕΛΟ) μετά από σκόνη ===")
    print(lagdf.to_string(index=False))
    sig = lagdf[lagdf.p_permutation < 0.05]
    print("lags με p<0,05 (σε 11 δοκιμές, ~0,55 αναμένονται τυχαία):",
          list(sig.lag_days) or "καμία")
    print("\n=== 6. ΟΛΘ vs PM την ίδια ημέρα ===")
    both = olth.dropna(subset=["pm10"])
    print(f"δειγματοληψίες ΟΛΘ με PM την ίδια μέρα: "
          f"{both[both.parameter=='tss_mg_l'].shape[0]} (tss) — ΥΠΟΤΟΝΟ, χωρίς ισχύ")
    print(both.to_string(index=False))

    print("\n→", fig_record(cov, exc, ind))
    print("→", fig_dust(w, lagdf, thr))
    print("\n" + C.CAVEAT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
