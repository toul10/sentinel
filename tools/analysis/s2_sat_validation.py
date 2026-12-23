"""
s2_sat_validation.py — ΕΠΙΚΥΡΩΣΗ ΤΟΥ REANALYSIS ΑΠΕΝΑΝΤΙ ΣΕ ΔΟΡΥΦΟΡΙΚΟ SST.

ΓΙΑΤΙ ΥΠΑΡΧΕΙ. Το `docs/24` §2.5 δηλώνει ρητά, ως τέταρτη υποχρεωτική επιφύλαξη του headline
κλιματικού νούμερου (+0,492 ± 0,094 °C/δεκαετία): **«δεν έχει ελεγχθεί απέναντι σε ανεξάρτητο
παρατηρησιακό SST»**. Από 2026-09-08 υπάρχουν τα τρία δορυφορικά προϊόντα
(`data/external/copernicus/sst-*`). Αυτό το script κλείνει το κενό — και λέει με αριθμούς
**πόσο** το κλείνει, γιατί η «ανεξαρτησία» δεν είναι δεδομένη (βλ. §Α παρακάτω).

ΤΡΕΙΣ ΚΑΤΗΓΟΡΙΕΣ ΠΗΓΗΣ, ΟΧΙ ΔΥΟ (docs/80 αρχή A2):
  ΜΕΤΡΗΣΗ (ΟΛΘ, in-situ) / ΜΟΝΤΕΛΟ (MEDSEA reanalysis 4,2 km, 1,018 m) /
  ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ (skin/sub-skin ~10 µm, L3S με κενά· L4 = ΠΑΡΕΜΒΟΛΗ, όχι μέτρηση).
Κάθε γραμμή εξόδου γράφει ΤΙ συγκρίνει (στήλες `product`, `depth_note`).

Α. ΤΟ ΟΡΙΟ ΤΗΣ «ΑΝΕΞΑΡΤΗΣΙΑΣ» — λέγεται πρώτο, όχι στο τέλος.
   Το MEDSEA reanalysis δεν είναι free-running μοντέλο: η επιφανειακή του θερμοκρασία
   περιορίζεται από δορυφορικό L4 SST (διόρθωση ροών θερμότητας / relaxation) — αυτό είναι
   τεκμηριωμένο στο QUID του προϊόντος, ΑΛΛΑ **δεν το έχουμε επαληθεύσει από τα metadata του
   download μας** (ίδια επιφύλαξη με το docs/24 §1). Άρα η συμφωνία
   μοντέλου–δορυφόρου **δεν είναι ανεξάρτητη επιβεβαίωση με την αυστηρή έννοια**· είναι έλεγχος
   συνέπειας. Το script το ΜΕΤΡΑΕΙ αντί να το υποθέσει: Q4 συγκρίνει το r μοντέλου↔δορυφόρου με
   το r δορυφόρου↔δορυφόρου (L3S↔L4, δύο ανεξάρτητα προϊόντα του ίδιου ραδιομέτρου). Αν το
   πρώτο πλησιάζει το δεύτερο, το μοντέλο είναι σφιχτά δεμένο στο δορυφορικό πεδίο.

ΤΙ ΑΠΑΝΤΑ:
  Q1  Σημείο-προς-σημείο, ΙΔΙΟ ΚΕΛΙ: μέσος όρος των ~25 δορυφορικών pixel του 1 km μέσα σε κάθε
      κελί μοντέλου, ημερησίως 2008–2026. bias (μοντέλο − δορυφόρος), RMSE, MAE, r ανά μήνα και
      ανά έτος, ξεχωριστά για L3S (παρατήρηση με κενά), L3S-adjusted και L4.
      → s2_sat_vs_model.csv
  Q2  skin-vs-bulk: το δορυφορικό είναι επιφάνειας, το μοντέλο στα 1,018 m. Πόσο είναι το bias
      ανά μήνα, και συμπεριφέρεται αλλιώς το `adjusted_sea_surface_temperature` (bulk-like);
      **ΟΡΙΟ ΤΟΥ ΔΕΔΟΜΕΝΟΥ:** τα αρχεία είναι ΗΜΕΡΗΣΙΑ (μία τιμή/pixel/ημέρα) — ΔΕΝ μπορεί να
      γίνει διαχωρισμός ημέρας/νύχτας. Ό,τι λέγεται για diurnal warming λέγεται έμμεσα, από την
      εποχικότητα του bias, και σημαίνεται ως τέτοιο. → s2_skin_bulk.csv
  Q3  Η ΤΑΣΗ, από το REP 5 km (1982–2026), με την ΙΔΙΑ μέθοδο του a7 (ετήσιοι μέσοι πλήρων ετών,
      OLS με CI διορθωμένο για AR(1) n_eff + Theil–Sen), έναντι του +0,492 ± 0,094 του μοντέλου.
      Και ο ΙΣΧΥΡΟΤΕΡΟΣ έλεγχος: τάση της ΔΙΑΦΟΡΑΣ (μοντέλο − δορυφόρος) — αν είναι μηδέν, οι δύο
      τάσεις είναι ίδιες, χωρίς να χρειάζεται να συγκριθούν δύο CI. → s2_sat_trend.csv
  Q4  Πόσο δεμένο είναι το μοντέλο στο δορυφορικό πεδίο (το τεστ της §Α). → s2_independence.csv

ΣΧΗΜΑΤΑ (docs/assets/patterns/): s2_bias_seasonal.png, s2_trend_rep_vs_model.png,
s2_bias_by_year.png

ΤΡΕΞΙΜΟ (από τη ρίζα, idempotent — δύο τρεξίματα δίνουν ίδιο md5 στα CSV):
  tools/copernicus/.venv/bin/python tools/analysis/s2_sat_common.py      # μία φορά, ~10 λεπτά
  tools/copernicus/.venv/bin/python tools/analysis/s2_sat_validation.py

Καμία τυχαιότητα δεν χρησιμοποιείται εδώ (κανένα permutation/bootstrap) — άρα καμία κλήση C.rng().
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from scipy import stats  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common as C  # noqa: E402
import s2_sat_common as S  # noqa: E402
from a7_longterm import load_long, trend_ols_ar1, trend_theilsen  # noqa: E402 — ΙΔΙΑ μέθοδος τάσης

PREFIX = "s2"

# Περίοδοι. Το μοντέλο τελειώνει 2026-07-31, ο δορυφόρος 2026-08-31 → κοινό τέλος 2026-07-31.
SAT0 = "2008-01-01"          # αρχή των προϊόντων 1 km
MODEL_END = "2026-07-31"
REP_FULL = (1982, 2025)      # πλήρη έτη του REP
MODEL_FULL = (1987, 2025)    # πλήρη έτη του μοντέλου (a7)
COMMON_1KM = (2008, 2025)    # κοινή περίοδος των προϊόντων 1 km
MIN_PX = 3                   # ελάχιστα δορυφορικά pixel μέσα στο κελί για να μετρήσει η ημέρα

INNER_CELL = "r04c07"        # inner_nearest — το κελί του headline νουμέρου
MONTHS_GR = ["Ιαν", "Φεβ", "Μαρ", "Απρ", "Μάι", "Ιουν", "Ιουλ", "Αυγ", "Σεπ", "Οκτ", "Νοε", "Δεκ"]

PRODUCTS = {
    "l3s":      ("L3S 1 km sea_surface_temperature", "skin (~10 µm), ραδιόμετρο, με κενά"),
    "l3s_adj":  ("L3S 1 km adjusted_sea_surface_temperature", "bulk-like adjusted, με κενά"),
    "l4":       ("L4 UHR 1 km analysed_sst", "ΠΑΡΕΜΒΟΛΗ (OI) — όχι μέτρηση"),
}
SHORT = {"l3s": "L3S skin (παρατήρηση)", "l3s_adj": "L3S adjusted (bulk-like)",
         "l4": "L4 1 km analysed (παρεμβολή)"}
MODEL_DEPTH = "μοντέλο thetao στα 1,018 m"

INK, INK2, GRID = "#0b0b0b", "#52514e", "#e6e5e1"
COLOR = {"l3s": "#2a78d6", "l3s_adj": "#1baf7a", "l4": "#eb6834", "model": "#0b0b0b", "rep": "#8b5cf6"}

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK,
    "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.6, "axes.spines.top": False, "axes.spines.right": False,
    "legend.frameon": False, "figure.dpi": 130, "axes.axisbelow": True,
})


def out(name: str) -> Path:
    return C.OUT_DIR / f"{PREFIX}_{name}.csv"


def fig(name: str) -> Path:
    return C.FIG_DIR / f"{PREFIX}_{name}.png"


# ============================================================================ κοινά εργαλεία
def _harmonic_resid(t: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Residual μετά από αφαίρεση ετήσιου + ημιετήσιου αρμονικού (κλιματολογία χωρίς κενά-παγίδες).

    ΓΙΑΤΙ: το r σε ΗΜΕΡΗΣΙΕΣ τιμές SST είναι ~0,99 από μόνο του, επειδή και τα δύο πεδία έχουν τον
    ίδιο εποχικό κύκλο 15 °C πλάτους. Δεν λέει τίποτα. Το r που λέει κάτι είναι στις ΑΝΩΜΑΛΙΕΣ.
    Αρμονικό αντί για day-of-year μέσο επειδή το L3S έχει κενά (σύννεφα) και ο doy μέσος θα είχε
    άνιση στήριξη ανά ημέρα· το αρμονικό χρησιμοποιεί όλες τις ημέρες μαζί.
    """
    w = 2 * np.pi / 365.25
    X = np.column_stack([np.ones_like(t), np.cos(w * t), np.sin(w * t),
                         np.cos(2 * w * t), np.sin(2 * w * t)])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return y - X @ beta


def pair_metrics(model: np.ndarray, sat: np.ndarray, tdays: np.ndarray) -> dict:
    """bias = ΜΟΝΤΕΛΟ − ΔΟΡΥΦΟΡΟΣ (θετικό = το μοντέλο πιο ζεστό). Θετικό πρόσημο μία φορά, εδώ."""
    n = len(model)
    if n < 10:
        return dict(n=n, bias=np.nan, sd=np.nan, rmse=np.nan, mae=np.nan, p05=np.nan, p95=np.nan,
                    r=np.nan, r_anom=np.nan, rmse_anom=np.nan, model_mean=np.nan, sat_mean=np.nan)
    d = model - sat
    rm = _harmonic_resid(tdays, model)
    rs = _harmonic_resid(tdays, sat)
    return dict(
        n=n, bias=float(d.mean()), sd=float(d.std(ddof=1)), rmse=float(np.sqrt((d ** 2).mean())),
        mae=float(np.abs(d).mean()), p05=float(np.percentile(d, 5)), p95=float(np.percentile(d, 95)),
        r=float(np.corrcoef(model, sat)[0, 1]), r_anom=float(np.corrcoef(rm, rs)[0, 1]),
        rmse_anom=float(np.sqrt(((rm - rs) ** 2).mean())),
        model_mean=float(model.mean()), sat_mean=float(sat.mean()))


# ============================================================================ φόρτωση & ζευγάρωμα
def build_pairs() -> pd.DataFrame:
    """Ένα tidy πλαίσιο [time, cell_id, thetao, l3s, l3s_adj, l4, n_px_l3s, n_px_l4]."""
    m = load_long("thetao")
    m = m[(m.time >= SAT0) & (m.time <= MODEL_END)][["time", "cell_id", "thetao"]]

    l3 = S.load("l3s_cells")
    l3 = l3[l3.n_px >= MIN_PX][["time", "cell_id", "sst_c", "adj_c", "n_px"]]
    l3 = l3.rename(columns={"sst_c": "l3s", "adj_c": "l3s_adj", "n_px": "n_px_l3s"})

    l4 = S.load("l4_cells")
    l4 = l4[l4.n_px >= MIN_PX][["time", "cell_id", "sst_c", "n_px"]]
    l4 = l4.rename(columns={"sst_c": "l4", "n_px": "n_px_l4"})

    p = m.merge(l3, on=["time", "cell_id"], how="left").merge(l4, on=["time", "cell_id"], how="left")
    p = p[p.time <= MODEL_END]
    p["year"] = p.time.dt.year
    p["month"] = p.time.dt.month
    p["tdays"] = (p.time - pd.Timestamp(SAT0)).dt.days.astype(float)
    return p.sort_values(["cell_id", "time"]).reset_index(drop=True)


# ============================================================================ Q1 + Q2
def q1_vs_model(p: pd.DataFrame) -> pd.DataFrame:
    """bias/RMSE/r ανά κελί × προϊόν × (ΟΛΑ | μήνας | έτος). Και «median των 37 κελιών» ως
    ξεχωριστό `scope`, ΠΟΤΕ ανακατεμένο με το ένα κελί (κανόνας C6, docs/24 §2.5)."""
    rows = []
    for prod in PRODUCTS:
        sub = p[p[prod].notna()]
        for cid, g in sub.groupby("cell_id"):
            base = dict(product=prod, product_name=PRODUCTS[prod][0], sat_depth=PRODUCTS[prod][1],
                        model_depth=MODEL_DEPTH, cell_id=cid,
                        cell=("inner_nearest" if cid == INNER_CELL else ""))
            rows.append({**base, "scope": "ALL", "key": 0,
                         **pair_metrics(g.thetao.values, g[prod].values, g.tdays.values)})
            for mth, gm in g.groupby("month"):
                rows.append({**base, "scope": "month", "key": int(mth),
                             **pair_metrics(gm.thetao.values, gm[prod].values, gm.tdays.values)})
            for yr, gy in g.groupby("year"):
                rows.append({**base, "scope": "year", "key": int(yr),
                             **pair_metrics(gy.thetao.values, gy[prod].values, gy.tdays.values)})
    t = pd.DataFrame(rows)
    # ΙΣΟΒΑΡΗΣ ανά μήνα «ALL»: το L3S έχει ΚΑΛΟΚΑΙΡΙΝΗ δειγματοληψία (τα σύννεφα κόβουν τον
    # χειμώνα — 475 ημέρες Ιουλίου έναντι 153 Ιανουαρίου στο r04c07), και το bias είναι έντονα
    # εποχικό. Ο σκέτος μέσος όρος όλων των ημερών είναι λοιπόν artefact δειγματοληψίας. Η γραμμή
    # `ALL_month_equal` δίνει σε κάθε μήνα βάρος 1/12. Για το L4 (97 % κάλυψη) οι δύο σχεδόν
    # ταυτίζονται — γι' αυτό το L4 bias είναι το αξιόπιστο.
    mnum = ["bias", "sd", "rmse", "mae", "p05", "p95", "r", "r_anom", "rmse_anom",
            "model_mean", "sat_mean"]
    me = t[t.scope == "month"].groupby(["product", "cell_id"], as_index=False).agg(
        {**{c: "mean" for c in mnum}, "n": "sum"})
    me["scope"], me["key"] = "ALL_month_equal", 0
    me["cell"] = np.where(me.cell_id == INNER_CELL, "inner_nearest", "")
    me["product_name"] = me["product"].map(lambda k: PRODUCTS[k][0])
    me["sat_depth"] = me["product"].map(lambda k: PRODUCTS[k][1])
    me["model_depth"] = MODEL_DEPTH
    t = pd.concat([t, me[t.columns]], ignore_index=True)
    # median των 37 κελιών ανά (product, scope, key) — ΞΕΧΩΡΙΣΤΕΣ γραμμές με cell_id="MEDIAN37"
    num = ["n", "bias", "sd", "rmse", "mae", "p05", "p95", "r", "r_anom", "rmse_anom",
           "model_mean", "sat_mean"]
    med = (t.groupby(["product", "scope", "key"])[num].median().reset_index())
    med["cell_id"] = "MEDIAN37"
    med["cell"] = "median_37_cells"
    med["product_name"] = med["product"].map(lambda k: PRODUCTS[k][0])
    med["sat_depth"] = med["product"].map(lambda k: PRODUCTS[k][1])
    med["model_depth"] = MODEL_DEPTH
    t = pd.concat([t, med[t.columns]], ignore_index=True)
    t = t.sort_values(["product", "cell_id", "scope", "key"]).reset_index(drop=True)
    t.to_csv(out("sat_vs_model"), index=False, float_format="%.4f")
    return t


def q2_skin_bulk(p: pd.DataFrame) -> pd.DataFrame:
    """Το skin−bulk ζήτημα, ποσοτικά.

    Τρία μεγέθη ανά μήνα, στο ίδιο σύνολο ημερών (όπου υπάρχουν και τα τρία):
      adj_minus_skin  = adjusted − sea_surface_temperature  (η ΔΙΚΗ ΤΟΥ ΠΡΟΪΟΝΤΟΣ διόρθωση skin→bulk)
      l4_minus_l3s    = L4 (παρεμβολή, foundation-like) − L3S skin
      bias_*          = μοντέλο (1,018 m) − κάθε δορυφορικό
    ΔΕΝ γίνεται διαχωρισμός ημέρας/νύχτας: τα αρχεία είναι ημερήσια. Ό,τι φαίνεται ως εποχικό
    σήμα ΜΠΟΡΕΙ να είναι diurnal warming, ΜΠΟΡΕΙ να είναι στρωμάτωση, ΜΠΟΡΕΙ να είναι σφάλμα
    μοντέλου — αυτό το δεδομένο δεν τα ξεχωρίζει.
    """
    q = p[p.l3s.notna() & p.l3s_adj.notna() & p.l4.notna()].copy()
    q["adj_minus_skin"] = q.l3s_adj - q.l3s
    q["l4_minus_l3s"] = q.l4 - q.l3s
    q["bias_l3s"] = q.thetao - q.l3s
    q["bias_l3s_adj"] = q.thetao - q.l3s_adj
    q["bias_l4"] = q.thetao - q.l4
    cols = ["adj_minus_skin", "l4_minus_l3s", "bias_l3s", "bias_l3s_adj", "bias_l4"]
    rows = []
    for scope, keys in (("ALL", [(0, q)]), ("month", list(q.groupby("month")))):
        for key, g in keys:
            for who, gg in (("inner_nearest_r04c07", g[g.cell_id == INNER_CELL]),
                            ("all_37_cells", g)):
                if len(gg) < 10:
                    continue
                row = dict(scope=scope, key=int(key), cells=who, n=len(gg))
                for c in cols:
                    row[f"{c}_mean"] = float(gg[c].mean())
                    row[f"{c}_sd"] = float(gg[c].std(ddof=1))
                rows.append(row)
    t = pd.DataFrame(rows)
    # ίδιος λόγος με το Q1: η διόρθωση skin→bulk είναι ΜΕΓΙΣΤΗ τον χειμώνα (0,61 °C τον Ιαν) και
    # σχεδόν μηδέν τον Αύγουστο — δηλαδή μεγαλύτερη ακριβώς εκεί που το L3S έχει τις λιγότερες
    # ημέρες. Ο σκέτος μέσος την υποτιμά.
    eq = t[t.scope == "month"].groupby("cells", as_index=False).agg(
        {**{c: "mean" for c in t.columns if c.endswith(("_mean", "_sd"))}, "n": "sum"})
    eq["scope"], eq["key"] = "ALL_month_equal", 0
    t = pd.concat([t, eq[t.columns]], ignore_index=True)
    t = t.sort_values(["cells", "scope", "key"]).reset_index(drop=True)
    t.to_csv(out("skin_bulk"), index=False, float_format="%.4f")
    return t


def q2_seasonal_phase(p: pd.DataFrame) -> pd.DataFrame:
    """ΠΟΣΟ και ΠΟΤΕ: πλάτος και φάση του ετήσιου κύκλου, ανά σειρά, στις ΙΔΙΕΣ ημέρες.

    Το μηνιαίο bias του Q1 δεν είναι σταθερή μετατόπιση — αλλάζει πρόσημο (αρνητικό την άνοιξη,
    θετικό το φθινόπωρο). Αυτό είναι η υπογραφή **διαφοράς φάσης**, όχι offset: το στρώμα του
    1 m έχει θερμική αδράνεια που το skin (~10 µm) δεν έχει, άρα καθυστερεί στη θέρμανση της
    άνοιξης και μένει ζεστό στην ψύξη του φθινοπώρου. Το ποσοτικοποιούμε με το ετήσιο αρμονικό:
    πλάτος A = √(a₁²+b₁²), κορυφή σε ημέρα του έτους. Η διαφορά κορυφών σε ΗΜΕΡΕΣ είναι το νούμερο.
    """
    w = 2 * np.pi / 365.25
    rows = []
    # Δύο ΔΕΙΓΜΑΤΑ ημερών, γραμμένα ρητά: το L3S έχει κενά (σύννεφα) και η δειγματοληψία του είναι
    # καλοκαιρινή (475 ημέρες Ιουλίου έναντι 153 Ιανουαρίου στο r04c07) — άρα η φάση που βγαίνει από
    # τις ημέρες του L3S ΔΕΝ είναι η ίδια πράξη με αυτήν που βγαίνει από τις (σχεδόν πλήρεις) του L4.
    samples = {
        "l3s_days": (lambda d: d[d.l3s.notna() & d.l4.notna()],
                     ["model_1.018m", "l3s_skin", "l3s_adjusted", "l4_analysed"]),
        "l4_days": (lambda d: d[d.l4.notna()], ["model_1.018m", "l4_analysed"]),
    }
    col = {"model_1.018m": "thetao", "l3s_skin": "l3s", "l3s_adjusted": "l3s_adj",
           "l4_analysed": "l4"}
    for who, sel in (("inner_nearest_r04c07", p[p.cell_id == INNER_CELL]), ("all_37_cells", p)):
        for sname, (filt, names) in samples.items():
            q = filt(sel)
            t = q.tdays.values
            X = np.column_stack([np.ones_like(t), np.cos(w * t), np.sin(w * t),
                                 np.cos(2 * w * t), np.sin(2 * w * t)])
            for nm in names:
                y = q[col[nm]].values
                beta, *_ = np.linalg.lstsq(X, y, rcond=None)
                a1, b1 = beta[1], beta[2]
                rows.append(dict(cells=who, sample=sname, series=nm, n=len(t), mean=float(beta[0]),
                                 amplitude_annual=float(np.hypot(a1, b1)),
                                 peak_day_of_year=float((np.arctan2(b1, a1) / w) % 365.25) + 1.0,
                                 amplitude_semiannual=float(np.hypot(beta[3], beta[4]))))
    t = pd.DataFrame(rows)
    base = (t[t.series == "model_1.018m"].set_index(["cells", "sample"])["peak_day_of_year"])
    key = pd.MultiIndex.from_arrays([t.cells, t["sample"]])
    t["peak_lag_vs_model_days"] = t.peak_day_of_year.to_numpy() - base.reindex(key).to_numpy()
    t["peak_lag_vs_model_days"] = ((t.peak_lag_vs_model_days + 182.6) % 365.25) - 182.6
    t = t.sort_values(["cells", "sample", "series"]).reset_index(drop=True)
    t.to_csv(out("seasonal_phase"), index=False, float_format="%.4f")
    return t


# ============================================================================ Q3 τάση
def _rep_series() -> dict[str, pd.Series]:
    """Ημερήσιες σειρές REP 5 km. ΚΑΘΕ ορισμός γράφεται — δεν υπάρχει «η» δορυφορική σειρά.

    ΠΡΟΣΟΧΗ στο pixel size: το REP pixel (0,05° ≈ 5 km) είναι ΜΕΓΑΛΥΤΕΡΟ από το κελί του
    μοντέλου (1/24° ≈ 4,2 km). Δεν υπάρχει «μέσος όρος pixel μέσα στο κελί» — η αντιστοίχιση
    είναι «κοντινότερο pixel», και αυτό είναι representativeness error, όχι bias μοντέλου.
    """
    r = S.load("rep_pixels")
    px = r.groupby(["lat", "lon"], as_index=False).size()
    c = C.cells()
    lat0, lat1 = c.lat.min() - C.STEP / 2, c.lat.max() + C.STEP / 2
    lon0, lon1 = c.lon.min() - C.STEP / 2, c.lon.max() + C.STEP / 2

    inner = C.CELLS["inner_nearest"]
    d = C.dist_km(px.lat.values, px.lon.values, inner["lat"], inner["lon"])
    k = int(np.argmin(d))
    near_lat, near_lon, near_d = float(px.lat[k]), float(px.lon[k]), float(d[k])

    foot = px[(px.lat.between(lat0, lat1)) & (px.lon.between(lon0, lon1))]
    north = px[px.lat > c.lat.max() + C.STEP / 2]

    def mean_of(sel: pd.DataFrame) -> pd.Series:
        m = r.merge(sel[["lat", "lon"]], on=["lat", "lon"])
        s = m.groupby("time")["sst_c"].mean().sort_index()
        s.index = pd.DatetimeIndex(s.index)
        return s

    one = r[(r.lat == near_lat) & (r.lon == near_lon)].set_index("time")["sst_c"].sort_index()
    one.index = pd.DatetimeIndex(one.index)
    return {
        f"rep_nearest_to_{INNER_CELL}": one,
        "rep_model_footprint_mean": mean_of(foot),
        "rep_north_of_model_mean": mean_of(north),
        "rep_all_bbox_mean": mean_of(px),
    }, dict(near_lat=near_lat, near_lon=near_lon, near_dist_km=near_d,
            n_footprint=len(foot), n_north=len(north), n_all=len(px))


def _annual(s: pd.Series, min_days: int = 360) -> pd.DataFrame:
    g = s.groupby(s.index.year).agg(mean="mean", n="count")
    g.index.name = "year"
    return g[g.n >= min_days].reset_index()


def _trend_row(name: str, kind: str, s: pd.Series, y0: int, y1: int, note: str) -> dict:
    a = _annual(s)
    a = a[a.year.between(y0, y1)]
    # Η σειρά πρέπει να ΚΑΛΥΠΤΕΙ την περίοδο· αλλιώς η ετικέτα `period` θα έλεγε ψέματα
    # (π.χ. «1987-2025» για σειρά L4 που ξεκινά το 2008).
    if len(a) < 10 or int(a.year.min()) > y0 or int(a.year.max()) < y1:
        return {}
    y, v = a.year.to_numpy(float), a["mean"].to_numpy()
    return dict(series=name, kind=kind, period=f"{y0}-{y1}", year_first=int(y[0]),
                year_last=int(y[-1]), mean_all=float(v.mean()), note=note,
                **trend_ols_ar1(y, v), **trend_theilsen(y, v))


def q3_trend(p: pd.DataFrame) -> tuple[pd.DataFrame, dict, dict]:
    reps, meta = _rep_series()
    m = load_long("thetao")
    mi = m[m.cell_id == INNER_CELL].set_index("time")["thetao"].sort_index()
    mi.index = pd.DatetimeIndex(mi.index)
    md = m.groupby("time")["thetao"].mean().sort_index()          # μέσος 37 κελιών
    md.index = pd.DatetimeIndex(md.index)

    series = {**reps,
              f"model_{INNER_CELL}": mi,
              "model_37cell_mean": md}
    kinds = {k: ("ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ (L4 REP 5 km — ΠΑΡΕΜΒΟΛΗ)" if k.startswith("rep")
                 else "ΜΟΝΤΕΛΟ (MEDSEA 4,2 km, 1,018 m)") for k in series}
    notes = {
        f"rep_nearest_to_{INNER_CELL}": f"κοντινότερο REP pixel στο {INNER_CELL}: "
                                        f"{meta['near_lat']:.4f} N {meta['near_lon']:.4f} E, "
                                        f"{meta['near_dist_km']:.1f} km",
        "rep_model_footprint_mean": f"μέσος {meta['n_footprint']} REP pixel μέσα στο αποτύπωμα "
                                    f"των 37 κελιών του μοντέλου",
        "rep_north_of_model_mean": f"μέσος {meta['n_north']} REP pixel ΒΟΡΕΙΑ του μοντέλου "
                                   f"(νερό που το μοντέλο ΔΕΝ έχει καθόλου)",
        "rep_all_bbox_mean": f"μέσος και των {meta['n_all']} υγρών REP pixel του bbox",
        f"model_{INNER_CELL}": "το κελί του headline νουμέρου (docs/24 §2.5)",
        "model_37cell_mean": "μέσος όρος πεδίου — ΟΧΙ 37 ανεξάρτητα δείγματα (N_eff = 1,01)",
    }
    rows = []
    for name, s in series.items():
        for (y0, y1) in [REP_FULL, MODEL_FULL, COMMON_1KM]:
            if name.startswith("model") and y0 < MODEL_FULL[0]:
                continue
            r = _trend_row(name, kinds[name], s, y0, y1, notes[name])
            if r:
                rows.append(r)

    # --- ΤΟ ΚΥΡΙΟ ΤΕΣΤ: τάση της ΔΙΑΦΟΡΑΣ. Αν οι δύο τάσεις είναι ίδιες, αυτή είναι 0.
    #     Ισχυρότερο από τη σύγκριση δύο CI: η κοινή διακύμανση (ίδια έτη, ίδιος καιρός)
    #     απαλείφεται, άρα το SE είναι πολύ μικρότερο και το τεστ πολύ πιο ευαίσθητο.
    diffs = {
        f"diff_model_{INNER_CELL}_minus_rep_nearest": (mi, reps[f"rep_nearest_to_{INNER_CELL}"]),
        "diff_model_37mean_minus_rep_footprint": (md, reps["rep_model_footprint_mean"]),
    }
    # Το L4 UHR 1 km στο ίδιο ΑΚΡΙΒΩΣ κελί (μέσος των ~25 pixel μέσα του) — καλύτερη χωρική
    # αντιστοίχιση από το REP (5 km, κοντινότερο pixel), αλλά μόνο 18 έτη.
    l4c = p[(p.cell_id == INNER_CELL) & p.l4.notna()].set_index("time")["l4"].sort_index()
    l4c.index = pd.DatetimeIndex(l4c.index)
    diffs[f"diff_model_{INNER_CELL}_minus_l4_1km_same_cell"] = (mi, l4c)

    # Επιπλέον τομές εποχής: το δορυφορικό αρχείο ΔΕΝ είναι ομοιογενές — πριν το ~1991 στηρίζεται
    # σε λιγότερους AVHRR. Αν η διαφορά τάσης βγαίνει μόνο από την πρώτη περίοδο, το λέμε.
    EPOCHS = [MODEL_FULL, COMMON_1KM, (1987, 2006), (2007, 2025)]
    for name, (a, b) in diffs.items():
        idx = a.index.intersection(b.index)
        s = (a.loc[idx] - b.loc[idx]).sort_index()
        for (y0, y1) in EPOCHS:
            r = _trend_row(name, "ΔΙΑΦΟΡΑ μοντέλο − δορυφόρος", s, y0, y1,
                           "τάση ~0 ⇒ οι δύο τάσεις είναι η ίδια· το πρόσημο λέει ποιος τρέχει πιο γρήγορα")
            if r:
                rows.append(r)

    # --- και το L4 1 km (2008–2025) στο ίδιο κελί, για σταυρωτό έλεγχο του σύντομου παραθύρου
    l4 = p[(p.cell_id == INNER_CELL) & p.l4.notna()].set_index("time")["l4"].sort_index()
    l4.index = pd.DatetimeIndex(l4.index)
    for nm, s, kd in [("l4_1km_" + INNER_CELL, l4, "ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ (L4 UHR 1 km — ΠΑΡΕΜΒΟΛΗ, NRT)")]:
        r = _trend_row(nm, kd, s, *COMMON_1KM,
                       note="18 έτη μόνο — ΠΟΛΥ σύντομο για κλιματική τάση· μπαίνει ως έλεγχος συνέπειας")
        if r:
            rows.append(r)

    t = pd.DataFrame(rows)
    t = t.sort_values(["kind", "series", "period"]).reset_index(drop=True)
    t.to_csv(out("sat_trend"), index=False, float_format="%.4f")
    return t, series, meta


def _step_and_trend(y: np.ndarray, v: np.ndarray, seam: int | None) -> dict:
    """mean ~ a + b·(year−ȳ) [+ c·1[year≥seam]]. Επιστρέφει b (ανά δεκαετία) ΚΑΙ c, με SE/CI.

    ΓΙΑΤΙ: μια θετική κλίση της διαφοράς μπορεί να είναι (α) πραγματική διαφορά τάσης ή (β) ένα
    ΣΚΑΛΟΠΑΤΙ στάθμης κάπου στη μέση, που η ευθεία το διαβάζει ως ράμπα. Τα δύο έχουν εντελώς
    διαφορετική ερμηνεία: το (α) λέει «το μοντέλο ζεσταίνεται πιο γρήγορα», το (β) λέει «το ένα
    από τα δύο αρχεία άλλαξε στάθμη» — και το πιθανότερο αρχείο να αλλάξει στάθμη είναι το
    ΔΟΡΥΦΟΡΙΚΟ (πριν το ~1992 στηρίζεται σε λιγότερους AVHRR, χωρίς ATSR). Αν το c απορροφά την
    κλίση, η σωστή πρόταση δεν είναι «το μοντέλο τρέχει 15 % γρηγορότερα».
    Ίδια αλγεβρική μορφή με το a7_longterm._step_dummy — εδώ επιστρέφονται ΚΑΙ οι δύο συντελεστές.
    """
    cols = [np.ones_like(y), y - y.mean()]
    names = ["a", "b"]
    if seam is not None:
        cols.append((y >= seam).astype(float))
        names.append("c")
    X = np.column_stack(cols)
    beta, *_ = np.linalg.lstsq(X, v, rcond=None)
    resid = v - X @ beta
    dof = len(y) - X.shape[1]
    s2 = float(resid @ resid / dof)
    cov = s2 * np.linalg.inv(X.T @ X)
    se = np.sqrt(np.diag(cov))
    tcrit = float(stats.t.ppf(0.975, dof))
    r2 = 1.0 - (resid @ resid) / float(((v - v.mean()) ** 2).sum())
    o = dict(seam=(0 if seam is None else int(seam)), n=len(y), r2=float(r2),
             b_dec=float(beta[1] * 10), se_b_dec=float(se[1] * 10),
             ci_b_lo_dec=float((beta[1] - tcrit * se[1]) * 10),
             ci_b_hi_dec=float((beta[1] + tcrit * se[1]) * 10),
             t_b=float(beta[1] / se[1]), p_b=float(2 * stats.t.sf(abs(beta[1] / se[1]), dof)))
    if seam is not None:
        o |= dict(step_c=float(beta[2]), se_c=float(se[2]), t_c=float(beta[2] / se[2]),
                  p_c=float(2 * stats.t.sf(abs(beta[2] / se[2]), dof)))
    else:
        o |= dict(step_c=np.nan, se_c=np.nan, t_c=np.nan, p_c=np.nan)
    return o


def q3b_step_vs_trend(series: dict, meta: dict) -> pd.DataFrame:
    """Σκαλοπάτι ή ράμπα; Σάρωση όλων των πιθανών ετών τομής 1992–2020 στη ΔΙΑΦΟΡΑ.

    ΠΡΟΣΟΧΗ ΣΤΗΝ ΕΠΙΛΟΓΗ: το «καλύτερο» seam είναι ΕΠΙΛΕΓΜΕΝΟ ΑΠΟ ΤΑ ΔΕΔΟΜΕΝΑ — το p του δεν
    είναι έγκυρο p (29 δοκιμές). Μπαίνει για να δείξει ΑΝ υπάρχει τομή που απορροφά την κλίση,
    όχι για να «αποδείξει» ότι υπάρχει σκαλοπάτι. Τα 2002 και 2007 είναι τα ΠΡΟΚΑΘΟΡΙΣΜΕΝΑ
    (2002 = η τομή του a7 §Q5· 2007 = μέση της περιόδου / πριν τα προϊόντα 1 km).
    """
    mi = series[f"model_{INNER_CELL}"]
    rows = []
    for name, sat in [(f"diff_model_{INNER_CELL}_minus_rep_nearest", series[f"rep_nearest_to_{INNER_CELL}"]),
                      ("diff_model_37mean_minus_rep_footprint",
                       series["rep_model_footprint_mean"])]:
        m = series[f"model_{INNER_CELL}"] if name.endswith("rep_nearest") else series["model_37cell_mean"]
        idx = m.index.intersection(sat.index)
        a = _annual((m.loc[idx] - sat.loc[idx]).sort_index())
        a = a[a.year.between(*MODEL_FULL)]
        y, v = a.year.to_numpy(float), a["mean"].to_numpy()
        for seam in [None, 2002, 2007] + [k for k in range(1992, 2021) if k not in (2002, 2007)]:
            kind = ("χωρίς σκαλοπάτι (μόνο ράμπα)" if seam is None else
                    "προκαθορισμένο seam" if seam in (2002, 2007) else "σάρωση (ΕΠΙΛΕΓΜΕΝΟ ΑΠΟ ΤΑ ΔΕΔΟΜΕΝΑ)")
            rows.append(dict(series=name, model=("MEDSEA " + (INNER_CELL if name.endswith("rep_nearest")
                                                              else "μέσος 37")),
                             kind=kind, **_step_and_trend(y, v, seam)))
    t = pd.DataFrame(rows).sort_values(["series", "kind", "seam"]).reset_index(drop=True)
    t.to_csv(out("diff_step_or_trend"), index=False, float_format="%.4f")
    return t


# ============================================================================ Q4 ανεξαρτησία
def q4_independence(p: pd.DataFrame) -> pd.DataFrame:
    """Πόσο δεμένο είναι το μοντέλο στο δορυφορικό πεδίο;

    Συγκρίνει, στις ΙΔΙΕΣ ημέρες και στο ίδιο κελί, τρία ζεύγη ανωμαλιών (αφαιρεμένος ο εποχικός
    κύκλος): μοντέλο↔L4, μοντέλο↔L3S και L3S↔L4. Το τελευταίο είναι το ΑΝΩΤΑΤΟ r που μπορεί να
    πιάσει οτιδήποτε εδώ — **όχι** επειδή είναι δύο ανεξάρτητα συστήματα (δεν είναι: το L4 είναι
    η OI ανάλυση των ίδιων παρατηρήσεων L3S), αλλά επειδή είναι τα ίδια δεδομένα δύο φορές.

    ΤΙ ΜΕΤΡΑΕΙ ΚΑΙ ΤΙ ΔΕΝ ΜΕΤΡΑΕΙ: μετράει **ημερήσια** σύζευξη. Δεν αποκλείει relaxation με
    μεγάλη σταθερά χρόνου, που αφήνει τις ημερήσιες ανωμαλίες ελεύθερες και καρφώνει τον
    πολυδεκαετή μέσο. Δηλαδή δεν είναι άδεια για τη φράση «ανεξάρτητη επιβεβαίωση της τάσης».
    """
    q = p[p.l3s.notna() & p.l4.notna()]
    rows = []
    for cid, g in q.groupby("cell_id"):
        t = g.tdays.values
        a = {"model": _harmonic_resid(t, g.thetao.values),
             "l3s": _harmonic_resid(t, g.l3s.values),
             "l4": _harmonic_resid(t, g.l4.values)}
        for x, y in [("model", "l4"), ("model", "l3s"), ("l3s", "l4")]:
            rows.append(dict(cell_id=cid, cell=("inner_nearest" if cid == INNER_CELL else ""),
                             pair=f"{x}~{y}", n=len(t),
                             r_anom=float(np.corrcoef(a[x], a[y])[0, 1]),
                             rmsd_anom=float(np.sqrt(((a[x] - a[y]) ** 2).mean())),
                             sd_x=float(a[x].std(ddof=1)), sd_y=float(a[y].std(ddof=1))))
    t = pd.DataFrame(rows)
    med = t.groupby("pair")[["n", "r_anom", "rmsd_anom", "sd_x", "sd_y"]].median().reset_index()
    med["cell_id"] = "MEDIAN37"
    med["cell"] = "median_37_cells"
    t = pd.concat([t, med[t.columns]], ignore_index=True)
    t = t.sort_values(["cell_id", "pair"]).reset_index(drop=True)
    t.to_csv(out("independence"), index=False, float_format="%.4f")
    return t


# ============================================================================ σχήματα
def fig_bias_seasonal(vs: pd.DataFrame, sk: pd.DataFrame) -> None:
    f, axes = plt.subplots(1, 2, figsize=(11.2, 4.2), constrained_layout=True)
    ax = axes[0]
    for prod in PRODUCTS:
        g = vs[(vs["product"] == prod) & (vs.scope == "month") & (vs.cell_id == INNER_CELL)].sort_values("key")
        ax.plot(g.key, g.bias, marker="o", ms=4, color=COLOR[prod], label=SHORT[prod])
    ax.axhline(0, color=INK, lw=0.9)
    ax.set_xticks(range(1, 13))
    ax.set_xticklabels(MONTHS_GR, fontsize=7.5)
    ax.set_ylabel("bias = μοντέλο (1,018 m) − δορυφόρος (°C)")
    ax.set_title(f"Μηνιαίο bias στο {INNER_CELL} (40,479 N 22,792 E), 2008–2026", fontsize=9.5)
    ax.legend(fontsize=7.5)

    ax = axes[1]
    g = sk[(sk.scope == "month") & (sk.cells == "inner_nearest_r04c07")].sort_values("key")
    ax.plot(g.key, g.adj_minus_skin_mean, marker="s", ms=4, color="#1baf7a",
            label="adjusted − skin (διόρθωση του ΠΡΟΪΟΝΤΟΣ)")
    ax.plot(g.key, g.l4_minus_l3s_mean, marker="^", ms=4, color="#eb6834",
            label="L4 (παρεμβολή) − L3S (skin)")
    ax.axhline(0, color=INK, lw=0.9)
    ax.set_xticks(range(1, 13))
    ax.set_xticklabels(MONTHS_GR, fontsize=7.5)
    ax.set_ylabel("διαφορά (°C)")
    ax.set_title("skin vs bulk-like, μέσα στα ίδια δορυφορικά δεδομένα", fontsize=9.5)
    ax.legend(fontsize=7.5)
    f.suptitle("ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ (skin ~10 µm) έναντι ΜΟΝΤΕΛΟΥ (1,018 m). Ημερήσια δεδομένα — "
               "ΔΕΝ γίνεται διαχωρισμός ημέρας/νύχτας.", fontsize=7.6, color=INK2, y=1.06)
    f.savefig(fig("bias_seasonal"), bbox_inches="tight")
    plt.close(f)


def fig_bias_by_year(vs: pd.DataFrame) -> None:
    f, ax = plt.subplots(figsize=(9.5, 4.0), constrained_layout=True)
    for prod in PRODUCTS:
        g = vs[(vs["product"] == prod) & (vs.scope == "year") & (vs.cell_id == INNER_CELL)].sort_values("key")
        ax.plot(g.key, g.bias, marker="o", ms=4, color=COLOR[prod], label=SHORT[prod])
    ax.axhline(0, color=INK, lw=0.9)
    ax.set_ylabel("bias μοντέλο − δορυφόρος (°C)")
    ax.set_title(f"Ετήσιο bias στο {INNER_CELL} — σταθερό ή με ολίσθηση; (ολίσθηση = διαφορά τάσης)",
                 fontsize=9.5)
    ax.legend(fontsize=7.5)
    f.savefig(fig("bias_by_year"), bbox_inches="tight")
    plt.close(f)


def fig_trend(tr: pd.DataFrame, series: dict, meta: dict) -> None:
    """Δύο πάνελ. Αριστερά οι δύο σειρές· δεξιά η ΔΙΑΦΟΡΑ τους, που είναι το πραγματικό τεστ:
    αν οι δύο τάσεις ήταν ίδιες, η διαφορά θα ήταν οριζόντια."""
    f, axes = plt.subplots(1, 2, figsize=(12.4, 4.6), constrained_layout=True,
                           gridspec_kw={"width_ratios": [1.55, 1.0]})
    ax = axes[0]
    ann = {}
    for name, col, lab in [
        (f"rep_nearest_to_{INNER_CELL}", COLOR["rep"],
         f"ΔΟΡΥΦΟΡΟΣ L4 REP 5 km, κοντινότερο pixel ({meta['near_dist_km']:.1f} km)"),
        (f"model_{INNER_CELL}", COLOR["model"], f"ΜΟΝΤΕΛΟ MEDSEA {INNER_CELL} (1,018 m)"),
    ]:
        a = _annual(series[name])
        a = a[a.year.between(*REP_FULL)]
        ann[name] = a
        ax.plot(a.year, a["mean"], marker="o", ms=3.5, lw=1.1, color=col, alpha=0.85, label=lab)
        aa = a[a.year.between(*MODEL_FULL)]
        lr = stats.linregress(aa.year.to_numpy(float), aa["mean"].to_numpy())
        yy = np.array(MODEL_FULL, float)
        ax.plot(yy, lr.intercept + lr.slope * yy, color=col, lw=2.4, alpha=0.5)
    txt = []
    for name, col in [(f"model_{INNER_CELL}", COLOR["model"]), (f"rep_nearest_to_{INNER_CELL}", COLOR["rep"])]:
        r = tr[(tr.series == name) & (tr.period == f"{MODEL_FULL[0]}-{MODEL_FULL[1]}")].iloc[0]
        txt.append(((f"{'ΜΟΝΤΕΛΟ' if name.startswith('model') else 'ΔΟΡΥΦΟΡΟΣ'}  "
                     f"{r.slope_dec:+.3f} ± {(r.ci_hi_dec - r.ci_lo_dec) / 2:.3f} °C/δεκ.  "
                     f"({MODEL_FULL[0]}–{MODEL_FULL[1]})"), col))
    for k, (line, col) in enumerate(txt):
        ax.text(0.02, 0.93 - 0.075 * k, line, transform=ax.transAxes, fontsize=8, color=col,
                fontweight="bold")
    ax.set_ylabel("ετήσιος μέσος SST (°C)")
    ax.set_title("Δύο συστήματα, ίδιο νερό: δορυφόρος 1982–2025 vs μοντέλο 1987–2025", fontsize=9.5)
    ax.legend(fontsize=7.4, loc="lower right")

    ax = axes[1]
    a, b = ann[f"model_{INNER_CELL}"], ann[f"rep_nearest_to_{INNER_CELL}"]
    d = a.merge(b, on="year", suffixes=("_m", "_s"))
    d["diff"] = d.mean_m - d.mean_s
    ax.plot(d.year, d["diff"], marker="o", ms=3.5, lw=1.1, color="#c0392b")
    ax.axhline(0, color=INK, lw=0.9)
    dd = d[d.year.between(*MODEL_FULL)]
    lr = stats.linregress(dd.year.to_numpy(float), dd["diff"].to_numpy())
    yy = np.array(MODEL_FULL, float)
    ax.plot(yy, lr.intercept + lr.slope * yy, color="#c0392b", lw=2.4, alpha=0.5)
    r = tr[(tr.series == f"diff_model_{INNER_CELL}_minus_rep_nearest")
           & (tr.period == f"{MODEL_FULL[0]}-{MODEL_FULL[1]}")].iloc[0]
    ax.set_title("ΔΙΑΦΟΡΑ μοντέλο − δορυφόρος (το πραγματικό τεστ)", fontsize=9.5)
    ax.set_ylabel("°C")
    ax.text(0.03, 0.93, f"κλίση της διαφοράς {r.slope_dec:+.3f} °C/δεκ.\n"
                        f"95 % CI {r.ci_lo_dec:+.3f}…{r.ci_hi_dec:+.3f} · p = {r.p_ar1:.3f}",
            transform=ax.transAxes, fontsize=8, color="#c0392b", va="top", fontweight="bold")
    f.suptitle("Ο δορυφόρος είναι SST επιφάνειας (skin/foundation), το μοντέλο στα 1,018 m — η ΣΤΑΘΜΗ "
               "διαφέρει, η ΚΛΙΣΗ είναι το συγκρίσιμο μέγεθος. Και τα δύο είναι πεδία, όχι θερμόμετρα.",
               fontsize=7.6, color=INK2, y=1.05)
    f.savefig(fig("trend_rep_vs_model"), bbox_inches="tight")
    plt.close(f)


# ============================================================================ main
def main() -> None:
    print("→ φόρτωση & ζευγάρωμα (μοντέλο ∩ δορυφόρος, ίδιο κελί, ίδια ημέρα) …", flush=True)
    p = build_pairs()
    print(f"   {len(p):,} ζεύγη ημέρα×κελί· L3S {p.l3s.notna().sum():,} ({100*p.l3s.notna().mean():.1f} %), "
          f"L4 {p.l4.notna().sum():,} ({100*p.l4.notna().mean():.1f} %)", flush=True)

    vs = q1_vs_model(p)
    sk = q2_skin_bulk(p)
    ph = q2_seasonal_phase(p)
    tr, series, meta = q3_trend(p)
    st = q3b_step_vs_trend(series, meta)
    ind = q4_independence(p)

    fig_bias_seasonal(vs, sk)
    fig_bias_by_year(vs)
    fig_trend(tr, series, meta)

    # ---------------------------------------------------------------- εκτύπωση για το FINDINGS
    def show(df, cols, title):
        print(f"\n--- {title}")
        print(df[cols].to_string(index=False))

    a = vs[(vs.scope == "ALL") & (vs.cell_id.isin([INNER_CELL, "MEDIAN37"]))]
    show(a, ["product", "cell_id", "n", "bias", "sd", "rmse", "mae", "r", "r_anom", "rmse_anom",
             "model_mean", "sat_mean"], "Q1 συνολικά (2008–2026)")
    show(vs[(vs.scope == "month") & (vs.cell_id == INNER_CELL)],
         ["product", "key", "n", "bias", "rmse", "r_anom"], f"Q1 ανά μήνα, {INNER_CELL}")
    show(vs[(vs.scope == "year") & (vs.cell_id == INNER_CELL)],
         ["product", "key", "n", "bias", "rmse"], f"Q1 ανά έτος, {INNER_CELL}")
    show(sk[sk.cells == "inner_nearest_r04c07"],
         ["scope", "key", "n", "adj_minus_skin_mean", "l4_minus_l3s_mean", "bias_l3s_mean",
          "bias_l3s_adj_mean", "bias_l4_mean"], "Q2 skin vs bulk")
    show(ph, ["cells", "sample", "series", "n", "mean", "amplitude_annual", "peak_day_of_year",
              "peak_lag_vs_model_days", "amplitude_semiannual"], "Q2 πλάτος & φάση ετήσιου κύκλου")
    show(tr, ["series", "period", "n", "slope_dec", "se_dec", "ci_lo_dec", "ci_hi_dec", "r1_resid",
              "n_eff", "p_ar1", "r2", "ts_slope_dec", "kendall_tau", "kendall_p"], "Q3 τάσεις")
    best = (st[st.kind.str.startswith("σάρωση")]
              .assign(abst=lambda d: d.t_c.abs())
              .sort_values(["series", "abst"], ascending=[True, False])
              .groupby("series").head(3))
    show(pd.concat([st[~st.kind.str.startswith("σάρωση")], best]).sort_values(["series", "seam"]),
         ["series", "kind", "seam", "n", "b_dec", "se_b_dec", "ci_b_lo_dec", "ci_b_hi_dec", "p_b",
          "step_c", "se_c", "t_c", "p_c", "r2"], "Q3b σκαλοπάτι ή ράμπα;")
    show(ind[ind.cell_id.isin([INNER_CELL, "MEDIAN37"])],
         ["cell_id", "pair", "n", "r_anom", "rmsd_anom", "sd_x", "sd_y"], "Q4 ανεξαρτησία")
    print("\nCSV:", ", ".join(sorted(p_.name for p_ in C.OUT_DIR.glob(f"{PREFIX}_*.csv"))))
    print("PNG:", ", ".join(sorted(p_.name for p_ in C.FIG_DIR.glob(f"{PREFIX}_*.png"))))


if __name__ == "__main__":
    main()
