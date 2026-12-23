#!/usr/bin/env python3
"""
s4_mychos.py — Ο ΜΥΧΟΣ ΤΟΥ ΘΕΡΜΑΪΚΟΥ ΩΣ ΑΥΤΟΤΕΛΗΣ ΣΕΙΡΑ, ΑΠΟ ΔΟΡΥΦΟΡΟ.

ΓΙΑΤΙ ΥΠΑΡΧΕΙ. Μέχρι το a7 κάθε αριθμός θερμοκρασίας του έργου αφορούσε το κοντινότερο ΥΓΡΟ
κελί του μοντέλου MEDSEA (r04c07, 40,479 N / 22,792 E) — 19,5 km ΝΔ από τη Νέα Παραλία, γιατί
στο πλέγμα των 4,2 km ο μυχός είναι mask στεριάς. Το δορυφορικό πλέγμα του 1 km έχει υγρό pixel
στα 409 m από τον στόχο (40,613 N / 22,938 E). Αυτό το script ΔΕΝ κάνει σύγκριση δορυφόρου με
μοντέλο ως επικύρωση (αυτό είναι άλλη δουλειά)· φτιάχνει τη σειρά ΤΟΥ ΜΥΧΟΥ και ρωτάει τι
δείχνει από μόνη της: εποχή, τάση, θαλάσσιοι καύσωνες, ημέρες πάνω από κατώφλια.

ΣΗΜΑΝΣΗ (docs/80 αρχή A2, τρίτη κατηγορία πηγής). Ό,τι βγαίνει από εδώ είναι
**ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ**, όχι ΜΕΤΡΗΣΗ (ΟΛΘ/in-situ) και όχι ΜΟΝΤΕΛΟ (MEDSEA). Επιπλέον:
  - το L4 (UHR 1 km και REP 5 km) είναι **ΑΝΑΛΥΣΗ/ΠΑΡΕΜΒΟΛΗ** (optimal interpolation) πάνω σε
    παρατηρήσεις — ποτέ δεν λέγεται σκέτο «μέτρηση»·
  - το L3S είναι η καθαρή παρατήρηση ραδιομέτρου, αλλά **με κενά** (σύννεφα)·
  - η θερμοκρασία είναι επιφάνειας (skin/subskin, ~10 μm για το L3S· foundation-like ημερήσια
    ανάλυση για το L4), **όχι** το 1 m του node ούτε το βάθος δειγματοληψίας του ΟΛΘ.

ΕΡΩΤΗΣΕΙΣ ΠΟΥ ΑΠΑΝΤΑ:
  Q0  ΓΚΕΪΤ — βλέπει πραγματικά ο δορυφόρος τον μυχό; Ποσοστό ημερών με έγκυρη L3S ανάκτηση
      στο pixel του μυχού vs στα pixel του r04c07, ανά μήνα, και `analysis_error` του L4 στα
      δύο σημεία. Αν ο μυχός είναι πολύ πιο φτωχός σε ανακτήσεις, η σειρά του L4 εκεί είναι σε
      μεγάλο βαθμό παρεμβολή και ΚΑΘΕ πρόταση παρακάτω το γράφει. → s4_mychos_coverage.csv
  Q1  Εποχικός κύκλος του μυχού (doy climatology) — εύρος, ημερομηνία μεγίστου/ελαχίστου —
      και σύγκριση με τη doy-κλιματολογία του ΜΟΝΤΕΛΟΥ (data/derived/climatology_daily.json,
      κελί r04c07, βάση 2019–2025). Ο δορυφόρος υπολογίζεται ΚΑΙ στην περίοδο 2019–2025
      (period-matched) ΚΑΙ στην πλήρη 2008–2025. → s4_mychos_climatology.csv
  Q2  Τάση 2008–2025 (18 πλήρη έτη) στον μυχό και στο r04c07, δορυφορικά, OLS σε ετήσιους
      μέσους με CI διορθωμένο για lag-1 αυτοσυσχέτιση (Weatherhead 1998) + Theil–Sen· και
      έλεγχος του ίδιου παραθύρου στο ΑΛΛΟ προϊόν (REP 5 km) + η μακρά τάση 1982–2025 του REP.
      18 έτη είναι κοντά στο όριο ανιχνευσιμότητας — το CI λέει την αλήθεια. → s4_mychos_trends.csv
  Q3  Θαλάσσιοι καύσωνες (Hobday et al. 2016) στον μυχό vs στο r04c07, με ΤΡΕΙΣ βάσεις δίπλα
      δίπλα: (α) REP 1991–2020 στο pixel του REP, (β) UHR in-sample 2008–2025, (γ) ΓΕΦΥΡΩΜΕΝΗ
      (REP 1991–2020 μεταφερμένη στο UHR με doy-wise shift+scale από την επικάλυψη 2008–2025),
      με ΔΥΟ δότες REP για να φανεί η αβεβαιότητα της γεφύρωσης. → s4_mychos_mhw.csv,
      s4_mychos_mhw_events.csv
  Q4  Ημέρες ≥26/28/30 °C ανά έτος στον μυχό και στο r04c07 (L4 πρωτεύον, L3S ως έλεγχος σε
      ΠΟΣΟΣΤΟ έγκυρων ημερών — όχι ωμό πλήθος). → s4_mychos_thresholds.csv

ΕΞΟΔΟΙ: data/derived/patterns/s4_mychos_*.csv (idempotent — δύο τρεξίματα, ίδιο md5)
        docs/assets/patterns/s4_mychos_{seasonal,mhw,thresholds}.png

ΤΡΕΞΙΜΟ (από τη ρίζα του repo):
  tools/copernicus/.venv/bin/python tools/analysis/s4_mychos.py

CACHE: data/derived/cache/s4_{l4,l3s,rep}.parquet (gitignored). Τα CSV του data/external είναι
1 GB· διαβάζονται ΜΙΑ φορά σε chunks, κρατιούνται μόνο τα pixel δύο περιοχών (μυχός, r04c07)
και γράφονται σε parquet. Το data/external ΔΕΝ γράφεται ποτέ.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from scipy import stats  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common as C  # noqa: E402

PREFIX = "s4"

# --------------------------------------------------------------------------- γεωμετρία
TARGET = C.TARGETS["inner"]           # (40.616, 22.936) Νέα Παραλία / μυχός
MODEL_CELL = "r04c07"                 # το κοντινότερο υγρό κελί του ΜΟΝΤΕΛΟΥ (40,479 N / 22,792 E)
MODEL_LAT, MODEL_LON = 40.3125 + 4 / 24, 22.5 + 7 / 24
HALF = 1 / 48                         # μισό κελί μοντέλου (1/24° / 2)
AREA_RADIUS_KM = 2.0                  # «περιοχή μυχού» = υγρά pixel ≤ 2 km από τον στόχο

# Κουτιά που κρατάμε από τα 1 km CSV (τα υπόλοιπα ~2 300 pixel δεν χρειάζονται εδώ).
BOX_HEAD = dict(lat=(40.57, 40.70), lon=(22.87, 23.00))
BOX_CELL = dict(lat=(MODEL_LAT - HALF - 1e-4, MODEL_LAT + HALF + 1e-4),
                lon=(MODEL_LON - HALF - 1e-4, MODEL_LON + HALF + 1e-4))

KELVIN = 273.15
QL_MIN = 4                            # GHRSST quality_level: 5 = best, 4 = acceptable
FULL0, FULL1 = 2008, 2025             # πλήρη έτη του UHR (το 2026 σταματά 31/8 — έξω)
REP0, REP1 = 1982, 2025               # πλήρη έτη του REP
BASE0, BASE1 = 1991, 2020             # WMO normal για τα MHW
MODEL_CLIM_YEARS = (2019, 2025)       # η βάση του climatology_daily.json

plt.rcParams.update({
    "figure.dpi": 130, "savefig.dpi": 130, "font.size": 9,
    "axes.grid": True, "grid.alpha": 0.25, "axes.axisbelow": True,
})


def out(name: str) -> Path:
    return C.OUT_DIR / f"{PREFIX}_mychos_{name}.csv"


def fig(name: str) -> Path:
    return C.FIG_DIR / f"{PREFIX}_mychos_{name}.png"


# --------------------------------------------------------------------------- loading
def _chunked(csv: Path, cols: list[str]) -> pd.DataFrame:
    """Διαβάζει ένα ~1 GB CSV σε chunks και κρατάει μόνο τα pixel των δύο κουτιών."""
    keep = []
    for ch in pd.read_csv(csv, usecols=["time", "latitude", "longitude"] + cols,
                          parse_dates=["time"], chunksize=2_000_000):
        la, lo = ch.latitude.to_numpy(), ch.longitude.to_numpy()
        m = (((la >= BOX_HEAD["lat"][0]) & (la <= BOX_HEAD["lat"][1])
              & (lo >= BOX_HEAD["lon"][0]) & (lo <= BOX_HEAD["lon"][1]))
             | ((la >= BOX_CELL["lat"][0]) & (la <= BOX_CELL["lat"][1])
                & (lo >= BOX_CELL["lon"][0]) & (lo <= BOX_CELL["lon"][1])))
        if m.any():
            keep.append(ch[m])
    df = pd.concat(keep, ignore_index=True)
    return df.rename(columns={"latitude": "lat", "longitude": "lon"})


def _px(df: pd.DataFrame) -> pd.DataFrame:
    """Σταθερό αναγνωριστικό pixel (τα float lat/lon δεν είναι κλειδί)."""
    df = df.copy()
    df["px"] = (df.lat.round(5).astype(str) + "_" + df.lon.round(5).astype(str))
    return df


def load_l4() -> pd.DataFrame:
    """L4 UHR 1 km, 2008→2026: [time, lat, lon, px, sst, err, mask]. sst σε °C."""
    pq = C.CACHE / f"{PREFIX}_l4.parquet"
    if pq.exists():
        return pd.read_parquet(pq)
    d = _chunked(C.EXT / "sst-l4-1km" / "sst-l4-1km.csv", ["analysed_sst", "analysis_error", "mask"])
    d = d.rename(columns={"analysed_sst": "sst", "analysis_error": "err"})
    d["sst"] = d["sst"] - KELVIN
    d = _px(d)[["time", "lat", "lon", "px", "sst", "err", "mask"]]
    d = d.sort_values(["px", "time"]).reset_index(drop=True)
    d.to_parquet(pq, index=False)
    return d


def load_l3s() -> pd.DataFrame:
    """L3S 1 km, 2008→2026: [time, lat, lon, px, sst_skin, sst_adj, ql]. °C, μόνο έγκυρες γραμμές."""
    pq = C.CACHE / f"{PREFIX}_l3s.parquet"
    if pq.exists():
        return pd.read_parquet(pq)
    d = _chunked(C.EXT / "sst-l3s-1km" / "sst-l3s-1km.csv",
                 ["sea_surface_temperature", "adjusted_sea_surface_temperature", "quality_level"])
    d = d.rename(columns={"sea_surface_temperature": "sst_skin",
                          "adjusted_sea_surface_temperature": "sst_adj", "quality_level": "ql"})
    d = d.dropna(subset=["sst_skin"])
    d["sst_skin"] = d["sst_skin"] - KELVIN
    d["sst_adj"] = d["sst_adj"] - KELVIN
    d = _px(d)[["time", "lat", "lon", "px", "sst_skin", "sst_adj", "ql"]]
    d = d.sort_values(["px", "time"]).reset_index(drop=True)
    d.to_parquet(pq, index=False)
    return d


def load_rep() -> pd.DataFrame:
    """L4 REP 5 km, 1982→2026, ΟΛΟ το bbox (97 MB): [time, lat, lon, px, sst, err].

    ΠΡΟΣΟΧΗ: pixel με analysis_error < 0 (≈ −90) είναι fill/άκυρα και πετιούνται. Επιπλέον
    το REP δίνει τιμή και σε pixel που είναι σε μεγάλο βαθμό ΣΤΕΡΙΑ (π.χ. 40,658 N / 22,913 E,
    μέσα στην πόλη) — γι' αυτό ο δότης της γεφύρωσης επιλέγεται ρητά, όχι «ο κοντινότερος».
    """
    pq = C.CACHE / f"{PREFIX}_rep.parquet"
    if pq.exists():
        return pd.read_parquet(pq)
    d = pd.read_csv(C.EXT / "sst-l4-rep" / "sst-l4-rep.csv", parse_dates=["time"],
                    usecols=["time", "latitude", "longitude", "analysed_sst", "analysis_error"])
    d = d.rename(columns={"latitude": "lat", "longitude": "lon",
                          "analysed_sst": "sst", "analysis_error": "err"})
    d = d[d.sst.notna() & (d.err >= 0)]
    d["sst"] = d["sst"] - KELVIN
    d = _px(d)[["time", "lat", "lon", "px", "sst", "err"]]
    d = d.sort_values(["px", "time"]).reset_index(drop=True)
    d.to_parquet(pq, index=False)
    return d


# --------------------------------------------------------------------------- επιλογή pixel
def pick_pixels(l4: pd.DataFrame) -> dict:
    """Ποια pixel είναι «ο μυχός» και ποια «το r04c07 δορυφορικά».

    Υγρό pixel = mask == 1 (θάλασσα) σε ΟΛΕΣ τις ημέρες και με τιμή. Ο έλεγχος σταθερότητας
    του mask είναι μέρος του Q0 — αν κάποιο pixel αλλάζει mask μέσα στα 18 έτη, δεν μπαίνει.
    """
    g = l4.groupby("px").agg(lat=("lat", "first"), lon=("lon", "first"),
                             mask_min=("mask", "min"), mask_max=("mask", "max"),
                             n=("sst", "count"), n_rows=("sst", "size")).reset_index()
    wet = g[(g.mask_min == 1) & (g.mask_max == 1) & (g.n == g.n_rows)].copy()
    wet["dist_km"] = C.dist_km(wet.lat.values, wet.lon.values, *TARGET)

    head = wet.sort_values("dist_km").iloc[0]
    area = wet[wet.dist_km <= AREA_RADIUS_KM].sort_values(["lat", "lon"])
    cellpx = wet[(wet.lat.between(*BOX_CELL["lat"])) & (wet.lon.between(*BOX_CELL["lon"]))].sort_values(["lat", "lon"])
    return dict(
        wet=wet,
        head_px=str(head.px), head_lat=float(head.lat), head_lon=float(head.lon),
        head_dist_km=float(head.dist_km),
        area_px=list(area.px), area_n=len(area),
        cell_px=list(cellpx.px), cell_n=len(cellpx),
        unstable=int((g.mask_min != g.mask_max).sum()),
    )


# --------------------------------------------------------------------------- Q0 κάλυψη
def q0_coverage(l4: pd.DataFrame, l3s: pd.DataFrame, P: dict) -> pd.DataFrame:
    """Πόσο «παρατήρηση» και πόσο «παρεμβολή» είναι η τιμή στον μυχό.

    Δύο ανεξάρτητοι δείκτες: (α) ποσοστό ημερών με έγκυρη ανάκτηση L3S (ql ≥ 4) στο pixel,
    (β) μέσο analysis_error του L4 στο ίδιο pixel — το ίδιο το προϊόν λέει πόσο αβέβαιο είναι.
    """
    l3 = l3s[l3s.ql >= QL_MIN]
    ndays = l4.time.nunique()
    rows = []
    groups = {"head": [P["head_px"]], "head_area": P["area_px"], "r04c07": P["cell_px"]}
    for name, pxs in groups.items():
        a4 = l4[l4.px.isin(pxs)]
        a3 = l3[l3.px.isin(pxs)]
        # ανά pixel: πόσες ημέρες έχει ανάκτηση· ανά ομάδα: ο μέσος όρος των pixel
        cov_px = a3.groupby("px").time.nunique() / ndays
        for m in range(1, 13):
            d4 = a4[a4.time.dt.month == m]
            d3 = a3[a3.time.dt.month == m]
            nd = l4[l4.time.dt.month == m].time.nunique()
            rows.append(dict(group=name, n_px=len(pxs), month=m,
                             l3s_valid_frac=float(d3.groupby("px").time.nunique().mean() / nd) if nd else np.nan,
                             l4_err_mean=float(d4.err.mean()), l4_sst_mean=float(d4.sst.mean()),
                             n_days=int(nd)))
        rows.append(dict(group=name, n_px=len(pxs), month=0,
                         l3s_valid_frac=float(cov_px.mean()),
                         l4_err_mean=float(a4.err.mean()), l4_sst_mean=float(a4.sst.mean()),
                         n_days=int(ndays)))
    t = pd.DataFrame(rows).sort_values(["group", "month"]).reset_index(drop=True)
    t.to_csv(out("coverage"), index=False, float_format="%.4f")
    return t


def q0_l3s_check(d: pd.DataFrame) -> pd.DataFrame:
    """Δύο έλεγχοι που κρίνουν αν το L4 (ΠΑΡΕΜΒΟΛΗ) λέει την ίδια ιστορία με το L3S (ΑΝΑΚΤΗΣΗ).

    (α) L4 − L3S στο ΙΔΙΟ pixel, μόνο σε ημέρες με έγκυρη ανάκτηση: πόσο απέχει η ανάλυση από
        την παρατήρηση στον μυχό σε σχέση με το r04c07.
    (β) Η ΑΝΤΙΘΕΣΗ μυχός − r04c07, υπολογισμένη ΚΑΙ με τα δύο προϊόντα σε ημέρες που είναι
        έγκυρες ΚΑΙ στα δύο σημεία. Αν το L3S δίνει μεγαλύτερη αντίθεση από το L4, τότε η OI
        παρεμβολή «ισοπεδώνει» τον μυχό προς τα ανοιχτά και κάθε νούμερο εύρους από L4 είναι
        ΥΠΟΤΙΜΗΣΗ. Αυτός ο έλεγχος γίνεται πριν ειπωθεί οτιδήποτε για «μεγαλύτερο εύρος».
    """
    rows = []
    for m in list(range(1, 13)) + [0]:
        s = d if m == 0 else d[d.time.dt.month == m]
        both = s.dropna(subset=["head_l3s_adj", "cell_l3s_adj"])
        hv = s.dropna(subset=["head_l3s_adj"])
        cv = s.dropna(subset=["cell_l3s_adj"])
        rows.append(dict(
            month=m,
            n_head_l3s=len(hv), n_both_l3s=len(both),
            l4_minus_l3s_head=float((hv.head_l4 - hv.head_l3s_adj).mean()),
            l4_minus_l3s_cell=float((cv.cell_l4 - cv.cell_l3s_adj).mean()),
            l4_minus_l3s_head_sd=float((hv.head_l4 - hv.head_l3s_adj).std()),
            contrast_l4=float((both.head_l4 - both.cell_l4).mean()),
            contrast_l3s=float((both.head_l3s_adj - both.cell_l3s_adj).mean()),
            contrast_l4_all_days=float((s.head_l4 - s.cell_l4).mean()),
        ))
    t = pd.DataFrame(rows).sort_values("month").reset_index(drop=True)
    t.to_csv(out("l3s_check"), index=False, float_format="%.4f")
    return t


# --------------------------------------------------------------------------- σειρές
def daily(l4: pd.DataFrame, l3s: pd.DataFrame, P: dict) -> pd.DataFrame:
    """Η ημερήσια σειρά — τρεις εκδοχές του «μυχού» + το r04c07 δορυφορικά."""
    l3 = l3s[l3s.ql >= QL_MIN]

    def g4(pxs, pre):
        a = l4[l4.px.isin(pxs)].groupby("time").agg(**{f"{pre}_l4": ("sst", "mean"),
                                                       f"{pre}_l4_err": ("err", "mean"),
                                                       f"{pre}_l4_n": ("sst", "size")})
        return a

    def g3(pxs, pre):
        a = l3[l3.px.isin(pxs)].groupby("time").agg(**{f"{pre}_l3s_adj": ("sst_adj", "mean"),
                                                       f"{pre}_l3s_skin": ("sst_skin", "mean"),
                                                       f"{pre}_l3s_n": ("sst_adj", "size")})
        return a

    parts = []
    for name, pxs in (("head", [P["head_px"]]), ("area", P["area_px"]), ("cell", P["cell_px"])):
        parts += [g4(pxs, name), g3(pxs, name)]
    d = pd.concat(parts, axis=1).reset_index().sort_values("time")
    for c in d.columns:
        if c.endswith("_n"):
            d[c] = d[c].fillna(0).astype(int)
    d.insert(1, "year", d.time.dt.year)
    d.insert(2, "doy", doy366(pd.DatetimeIndex(d.time)))
    return d.reset_index(drop=True)


def series_of(d: pd.DataFrame, col: str) -> pd.Series:
    s = d.set_index("time")[col].dropna().sort_index()
    s.index = pd.DatetimeIndex(s.index)
    return s


# --------------------------------------------------------------------------- doy helpers (a7)
def doy366(idx: pd.DatetimeIndex) -> np.ndarray:
    """Ημέρα έτους σε ημερολόγιο 366 ημερών: 1 Μαρτίου = 61 πάντα (σύμβαση του έργου, a7:393)."""
    return (idx.dayofyear + ((~idx.is_leap_year) & (idx.month > 2)).astype(int)).to_numpy()


def hobday_clim(s: pd.Series, clim_years: list[int], window: int = 5, pctile: float = 90,
                smooth: int = 31):
    """Ημερήσια κλιματολογία + κατώφλι κατά Hobday et al. 2016 (αντιγραφή a1/a7, ίδιες παράμετροι:
    παράθυρο ±5 ημ., p90, κυκλικός κινητός μέσος 31 ημ.). Επιστρέφει (clim[366], thr[366], std[366], n[366])."""
    base = s[s.index.year.isin(clim_years)]
    d = doy366(base.index)
    v = base.to_numpy()
    by = {k: v[d == k] for k in range(1, 367)}
    clim, thr, sd, n = np.zeros(366), np.zeros(366), np.zeros(366), np.zeros(366, int)
    for k in range(1, 367):
        pool = np.concatenate([by[((k - 1 + off) % 366) + 1] for off in range(-window, window + 1)])
        clim[k - 1], thr[k - 1] = pool.mean(), np.percentile(pool, pctile)
        sd[k - 1], n[k - 1] = pool.std(ddof=1), len(pool)
    half = smooth // 2

    def circ(x):
        pad = np.concatenate([x[-half:], x, x[:half]])
        return np.convolve(pad, np.ones(smooth) / smooth, mode="valid")
    return circ(clim), circ(thr), circ(sd), n


MHW_CAT = {1: "moderate", 2: "strong", 3: "severe", 4: "extreme"}


def mhw_events(s: pd.Series, clim: np.ndarray, thr: np.ndarray, min_dur: int = 5,
               max_gap: int = 2) -> pd.DataFrame:
    """Γεγονότα ≥5 συνεχόμενες ημέρες > κατώφλι, ένωση κενών ≤2 ημ. (Hobday 2016)· κατηγορία
    Hobday 2018. Αντιγραφή του a7 ώστε τα νούμερα να συγκρίνονται με τα υπάρχοντα."""
    d = doy366(s.index)
    c, t = clim[d - 1], thr[d - 1]
    x = s.to_numpy()
    above = x > t
    runs, i, n = [], 0, len(x)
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
                         peak_date=s.index[a + k].date(), max_intensity=float(anom[k]),
                         mean_intensity=float(anom.mean()), cum_intensity=float(anom.sum()),
                         peak_sst=float(x[a + k]), category=cat, category_name=MHW_CAT[cat]))
    return pd.DataFrame(rows, columns=["start", "end", "duration_days", "peak_date",
                                       "max_intensity", "mean_intensity", "cum_intensity",
                                       "peak_sst", "category", "category_name"])


def mhw_days_by_year(s: pd.Series, ev: pd.DataFrame, y0: int, y1: int) -> pd.DataFrame:
    in_ev = np.zeros(len(s), bool)
    dates = np.array([d.date() for d in s.index])
    for _, e in ev.iterrows():
        in_ev[(dates >= e.start) & (dates <= e.end)] = True
    rows = []
    for y in range(y0, y1 + 1):
        m = s.index.year == y
        if not m.any():
            continue
        rows.append(dict(year=y, mhw_days=int(in_ev[m].sum()), n_days=int(m.sum()),
                         n_events=int((ev.start.map(lambda x: x.year) == y).sum()) if len(ev) else 0))
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- τάσεις (a7)
def trend_ols_ar1(years: np.ndarray, vals: np.ndarray) -> dict:
    """OLS σε ετήσιους μέσους, CI διορθωμένο για lag-1 αυτοσυσχέτιση (Weatherhead 1998·
    αντιγραφή a7:227 ώστε οι τάσεις να είναι συγκρίσιμες). Τάση ανά ΔΕΚΑΕΤΙΑ."""
    n = len(years)
    lr = stats.linregress(years, vals)
    resid = vals - (lr.intercept + lr.slope * years)
    r1 = float(np.corrcoef(resid[:-1], resid[1:])[0, 1]) if n > 3 else 0.0
    r1c = float(np.clip(r1, 0.0, 0.95))
    n_eff = n * (1 - r1c) / (1 + r1c)
    infl = np.sqrt((1 + r1c) / (1 - r1c))
    se = lr.stderr * infl
    dof = max(n_eff - 2, 1.0)
    tcrit = float(stats.t.ppf(0.975, dof))
    p = float(2 * stats.t.sf(abs(lr.slope / se), dof)) if se > 0 else np.nan
    return dict(n=n, slope_dec=lr.slope * 10, se_dec=se * 10,
                ci_lo_dec=(lr.slope - tcrit * se) * 10, ci_hi_dec=(lr.slope + tcrit * se) * 10,
                r1_resid=r1, n_eff=n_eff, p_ar1=p, r2=lr.rvalue ** 2)


def trend_theilsen(years: np.ndarray, vals: np.ndarray) -> dict:
    sl, ic, lo, hi = stats.theilslopes(vals, years, 0.95)
    tau, p = stats.kendalltau(years, vals)
    return dict(ts_slope_dec=sl * 10, ts_ci_lo_dec=lo * 10, ts_ci_hi_dec=hi * 10,
                kendall_tau=float(tau), kendall_p=float(p))


def circ_smooth(x: np.ndarray, smooth: int = 31) -> np.ndarray:
    """Κυκλικός κινητός μέσος πάνω σε πίνακα 366 τιμών (ίδιος με τον εσωτερικό του hobday_clim)."""
    half = smooth // 2
    pad = np.concatenate([x[-half:], x, x[:half]])
    return np.convolve(pad, np.ones(smooth) / smooth, mode="valid")


def doy_window_mean(s: pd.Series, years: list[int], window: int = 5) -> tuple[np.ndarray, np.ndarray]:
    """Μέσος ±window ημερών ανά doy, ΧΩΡΙΣ εξομάλυνση — ακριβώς η μέθοδος του
    tools/build/build_climatology.py (παράθυρο ±5, κυκλικό στο 366), ώστε η σύγκριση με το
    climatology_daily.json να είναι like-for-like. Επιστρέφει (mean[366], n[366])."""
    base = s[s.index.year.isin(years)]
    d = doy366(base.index)
    v = base.to_numpy()
    by = {k: v[d == k] for k in range(1, 367)}
    m, n = np.full(366, np.nan), np.zeros(366, int)
    for k in range(1, 367):
        pool = np.concatenate([by[((k - 1 + off) % 366) + 1] for off in range(-window, window + 1)])
        if len(pool):
            m[k - 1], n[k - 1] = pool.mean(), len(pool)
    return m, n


DOY_LABEL = pd.date_range("2020-01-01", "2020-12-31", freq="D")   # δίσεκτο → 366 doy = ημερομηνία


def doy_date(k: int) -> str:
    """doy (1…366) → «DD MMM» στο δίσεκτο ημερολόγιο του doy366."""
    return DOY_LABEL[k - 1].strftime("%d/%m")


def _cycle_row(name: str, source: str, period: str, m: np.ndarray, n: np.ndarray) -> dict:
    sm = circ_smooth(m)
    return dict(series=name, source=source, period=period,
                mean=float(np.nanmean(m)), min=float(np.nanmin(m)), max=float(np.nanmax(m)),
                range=float(np.nanmax(m) - np.nanmin(m)),
                doy_max=int(np.nanargmax(m) + 1), date_max=doy_date(int(np.nanargmax(m)) + 1),
                doy_min=int(np.nanargmin(m) + 1), date_min=doy_date(int(np.nanargmin(m)) + 1),
                range_smooth31=float(sm.max() - sm.min()),
                doy_max_smooth31=int(sm.argmax() + 1), date_max_smooth31=doy_date(int(sm.argmax()) + 1),
                doy_min_smooth31=int(sm.argmin() + 1), date_min_smooth31=doy_date(int(sm.argmin()) + 1),
                n_min=int(np.nanmin(n)), n_max=int(np.nanmax(n)))


# ============================================================================ Q1 εποχικός κύκλος
def q1_cycle(d: pd.DataFrame) -> tuple[pd.DataFrame, dict, pd.DataFrame]:
    """Ο εποχικός κύκλος του μυχού και του r04c07 δορυφορικά, σε ΔΥΟ περιόδους, δίπλα στη
    doy-κλιματολογία του ΜΟΝΤΕΛΟΥ. Η σύγκριση που μετράει είναι η period-matched (2019–2025):
    αλλιώς αλλάζουν ΚΑΙ η θέση ΚΑΙ η περίοδος ταυτόχρονα."""
    import json
    cj = json.loads((C.ROOT / "data" / "derived" / "climatology_daily.json").read_text())
    model = np.asarray(cj["cells"][MODEL_CELL]["vars"]["thetao"]["doy_mean"], float)
    model_n = np.asarray(cj["cells"][MODEL_CELL]["vars"]["thetao"]["doy_n"], int)

    full = list(range(FULL0, FULL1 + 1))
    matched = list(range(MODEL_CLIM_YEARS[0], MODEL_CLIM_YEARS[1] + 1))
    mp = f"{MODEL_CLIM_YEARS[0]}-{MODEL_CLIM_YEARS[1]}"
    rows, curves = [], {}
    for col, name in (("head_l4", "μυχός (1 km, pixel 409 m)"),
                      ("area_l4", "περιοχή μυχού (≤2 km)"),
                      ("cell_l4", "r04c07 δορυφορικά (1 km μέσα στο κελί)")):
        s = series_of(d, col)
        for period, yrs in ((f"{FULL0}-{FULL1}", full), (mp, matched)):
            m, n = doy_window_mean(s, yrs)
            rows.append(_cycle_row(name, "ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ (L4 UHR 1 km, ανάλυση/παρεμβολή)", period, m, n))
            curves[(col, period)] = m
    rows.append(_cycle_row(f"{MODEL_CELL} μοντέλο (4,2 km, 1 m)", "ΜΟΝΤΕΛΟ MEDSEA reanalysis",
                           mp, model, model_n))
    curves[("model", mp)] = model

    t = pd.DataFrame(rows)
    t.to_csv(out("climatology"), index=False, float_format="%.3f")

    # και η πλήρης καμπύλη ανά doy, για να μπορεί να ξανασχεδιαστεί χωρίς το 1 GB CSV
    cur = pd.DataFrame({"doy": np.arange(1, 367), "date": [doy_date(k) for k in range(1, 367)]})
    for (col, period), v in curves.items():
        cur[f"{col}_{period}"] = np.round(v, 3)
    cur.to_csv(out("climatology_curves"), index=False, float_format="%.3f")

    # ΦΑΣΗ ΚΑΙ ΑΝΤΙΘΕΣΗ: πόσο μπροστά/πίσω πάει η μία καμπύλη από την άλλη και πόσο απέχουν.
    # Η μετατόπιση βρίσκεται με κυκλική συσχέτιση (±30 ημ.) — δεν υποθέτει ημιτονοειδή εποχή.
    def _pair(name_a, a, name_b, b) -> dict:
        best = max(((sh, float(np.corrcoef(a, np.roll(b, sh))[0, 1])) for sh in range(-30, 31)),
                   key=lambda x: x[1])
        d = b - a
        return dict(pair=f"{name_b} − {name_a}", shift_days_b_vs_a=best[0], corr_at_shift=best[1],
                    diff_mean=float(d.mean()), diff_min=float(d.min()), diff_min_doy=int(d.argmin() + 1),
                    diff_min_date=doy_date(int(d.argmin()) + 1), diff_max=float(d.max()),
                    diff_max_doy=int(d.argmax() + 1), diff_max_date=doy_date(int(d.argmax()) + 1),
                    swing=float(d.max() - d.min()))
    M = curves[("model", mp)]
    cc = pd.DataFrame([
        _pair(f"ΜΟΝΤΕΛΟ {MODEL_CELL} {mp}", M, f"δορυφόρος μυχός {mp}", curves[("head_l4", mp)]),
        _pair(f"ΜΟΝΤΕΛΟ {MODEL_CELL} {mp}", M, f"δορυφόρος {MODEL_CELL} {mp}", curves[("cell_l4", mp)]),
        _pair(f"δορυφόρος {MODEL_CELL} {mp}", curves[("cell_l4", mp)],
              f"δορυφόρος μυχός {mp}", curves[("head_l4", mp)]),
        _pair(f"δορυφόρος {MODEL_CELL} 2008-2025", curves[("cell_l4", "2008-2025")],
              "δορυφόρος μυχός 2008-2025", curves[("head_l4", "2008-2025")]),
    ])
    cc.to_csv(out("cycle_contrast"), index=False, float_format="%.4f")
    return t, curves, cc


# ============================================================================ Q2 τάση
def annual_mean(s: pd.Series, y0: int, y1: int, min_days: int = 360) -> pd.DataFrame:
    g = s.groupby(s.index.year).agg(["mean", "count"])
    g = g[(g.index >= y0) & (g.index <= y1) & (g["count"] >= min_days)]
    return g.reset_index(names="year")


def q2_trends(d: pd.DataFrame, rep: pd.DataFrame, donors: dict) -> pd.DataFrame:
    """Τάση σε ετήσιους μέσους. ΤΡΕΙΣ έλεγχοι στην ίδια γραμμή σκέψης:
    (α) UHR 1 km 2008–2025 στον μυχό και στο r04c07 — αυτό ζητά το task·
    (β) REP 5 km στο ΙΔΙΟ παράθυρο 2008–2025 — αν τα δύο προϊόντα διαφωνούν, η τάση του UHR
        δεν είναι αξιοποιήσιμη (τα NRT προϊόντα αλλάζουν εκδόσεις μέσα σε 18 έτη)·
    (γ) REP 5 km 1982–2025 (44 έτη) — εκεί ΜΠΟΡΕΙ να ανιχνευθεί τάση, και δίνει το μέτρο
        σύγκρισης για το πόσο κοντά στο όριο είναι τα 18 έτη."""
    rows = []
    def add(series_name, product, y0, y1, s):
        a = annual_mean(s, y0, y1)
        if len(a) < 8:
            return
        y, v = a.year.to_numpy(float), a["mean"].to_numpy()
        rows.append(dict(series=series_name, product=product, year_first=int(y[0]), year_last=int(y[-1]),
                         mean_all=float(v.mean()), **trend_ols_ar1(y, v), **trend_theilsen(y, v)))
    add("μυχός", "L4 UHR 1 km", FULL0, FULL1, series_of(d, "head_l4"))
    add("περιοχή μυχού ≤2 km", "L4 UHR 1 km", FULL0, FULL1, series_of(d, "area_l4"))
    add("r04c07 δορυφορικά", "L4 UHR 1 km", FULL0, FULL1, series_of(d, "cell_l4"))
    for tag, px in donors.items():
        s = rep[rep.px == px].set_index("time").sst.sort_index()
        s.index = pd.DatetimeIndex(s.index)
        add(f"{tag} (REP pixel {px})", "L4 REP 5 km", FULL0, FULL1, s)
        add(f"{tag} (REP pixel {px})", "L4 REP 5 km", REP0, REP1, s)
    t = pd.DataFrame(rows)
    t.to_csv(out("trends"), index=False, float_format="%.4f")
    return t


# ============================================================================ Q3 θαλάσσιοι καύσωνες
# Δότες REP για τη γεφύρωση της 30ετούς βάσης. ΔΥΟ ανά σημείο, επίτηδες: ο κοντινότερος και
# ένας αναμφισβήτητα θαλάσσιος πιο νότια. Το REP δίνει τιμή και σε pixel που είναι κατά ένα
# μέρος στεριά (π.χ. 40,658 N / 22,913 E = μέσα στην πόλη) — η διαφορά των δύο δοτών ΕΙΝΑΙ η
# αβεβαιότητα της γεφύρωσης και γράφεται στο CSV.
DONORS = {
    "head": {"rep_2km": "40.60797_22.91268", "rep_7km": "40.55781_22.91268"},
    "cell": {"rep_3km": "40.45749_22.81259", "rep_4km": "40.50765_22.81259"},
}


def rep_series(rep: pd.DataFrame, px: str) -> pd.Series:
    s = rep[rep.px == px].set_index("time").sst.sort_index()
    s.index = pd.DatetimeIndex(s.index)
    return s.asfreq("D").interpolate(limit=3)   # το REP έχει ελάχιστες τρύπες· ≤3 ημ. γεμίζουν


def bridge_baseline(rep_s: pd.Series, uhr_s: pd.Series, base_years: list[int],
                    overlap_years: list[int]) -> tuple[np.ndarray, np.ndarray, dict]:
    """Μεταφέρει την 30ετή βάση 1991–2020 του REP 5 km πάνω στη σειρά του UHR 1 km.

    ΓΙΑΤΙ ΧΡΕΙΑΖΕΤΑΙ: το UHR ξεκινά το 2008 — 18 έτη, όχι 30. Μια in-sample βάση 2008–2025
    πάνω σε σειρά που θερμαίνεται ΥΠΟΤΙΜΑ τις ημέρες MHW της τελευταίας δεκαετίας (το κατώφλι
    «μαθαίνει» τη θέρμανση). Μια σκέτη βάση REP δεν κάνει: άλλο προϊόν, άλλη ανάλυση, άλλη
    διασπορά — και το p90 είναι στατιστικό ΔΙΑΣΠΟΡΑΣ, όχι μόνο μέσου.

    ΠΩΣ: doy-wise shift ΚΑΙ scale από την κοινή περίοδο 2008–2025:
        x_uhr = m_uhr_ov + (x_rep − m_rep_ov) × (s_uhr_ov / s_rep_ov)
    εφαρμοσμένο ΚΑΙ στη μέση κλιματολογία ΚΑΙ στο κατώφλι p90 του REP 1991–2020.
    Η αβεβαιότητα δεν εκτιμάται αναλυτικά — δίνεται ως το ΕΥΡΟΣ ΔΥΟ ΔΟΤΩΝ REP και ως η
    απόσταση από την in-sample εκδοχή. Και οι τρεις αριθμοί μπαίνουν στο CSV.
    """
    clim_rep, thr_rep, _, n_rep = hobday_clim(rep_s, base_years)
    m_rep_ov, _, s_rep_ov, _ = hobday_clim(rep_s, overlap_years)
    m_uhr_ov, _, s_uhr_ov, _ = hobday_clim(uhr_s, overlap_years)
    ratio = np.clip(s_uhr_ov / s_rep_ov, 0.5, 2.0)
    clim_b = m_uhr_ov + (clim_rep - m_rep_ov) * ratio
    thr_b = m_uhr_ov + (thr_rep - m_rep_ov) * ratio
    diag = dict(shift_mean=float((clim_rep - m_rep_ov).mean()), scale_mean=float(ratio.mean()),
                scale_min=float(ratio.min()), scale_max=float(ratio.max()),
                n_base_min=int(n_rep.min()))
    return clim_b, thr_b, diag


def q3_mhw(d: pd.DataFrame, rep: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    base_years = list(range(BASE0, BASE1 + 1))
    over_years = list(range(FULL0, FULL1 + 1))
    sites = {"head": ("μυχός (UHR 1 km, 409 m)", series_of(d, "head_l4")),
             "cell": (f"{MODEL_CELL} δορυφορικά (UHR 1 km)", series_of(d, "cell_l4"))}
    rows, ev_rows = [], []

    def record(site, label, method, baseline, donor, s, clim, thr, diag=None):
        ev = mhw_events(s, clim, thr)
        dy = mhw_days_by_year(s, ev, FULL0, FULL1)
        for _, r in dy.iterrows():
            rows.append(dict(site=site, series=label, method=method, baseline=baseline, donor=donor,
                             year=int(r.year), mhw_days=int(r.mhw_days), n_events=int(r.n_events),
                             n_days=int(r.n_days), thr_mean=float(np.mean(thr)),
                             thr_minus_clim_mean=float(np.mean(thr - clim)),
                             **(diag or {})))
        e = ev.copy()
        e.insert(0, "site", site); e.insert(1, "method", method); e.insert(2, "donor", donor)
        ev_rows.append(e)

    for site, (label, s) in sites.items():
        # (β) in-sample UHR 2008–2025 — η βάση που «μαθαίνει» τη θέρμανση
        clim_i, thr_i, _, _ = hobday_clim(s, over_years)
        record(site, label, "uhr_insample", f"{FULL0}-{FULL1} (18 έτη, UHR)", "", s, clim_i, thr_i)
        for tag, px in DONORS[site].items():
            r = rep_series(rep, px)
            # (α) REP-only: γεγονότα ΠΑΝΩ ΣΤΗ ΣΕΙΡΑ ΤΟΥ REP με τη δική του 30ετή βάση
            clim_r, thr_r, _, _ = hobday_clim(r, base_years)
            # η ανίχνευση τρέχει σε ΟΛΗ τη σειρά του REP (1982→) και μόνο η ΚΑΤΑΜΕΤΡΗΣΗ περιορίζεται
            # στα 2008–2025 — αλλιώς ένα γεγονός που ξεκινά τον Δεκ 2007 θα κοβόταν στο 1/1/2008.
            record(site, f"REP 5 km {px}", "rep_only", f"{BASE0}-{BASE1} (30 έτη, REP)", tag,
                   r, clim_r, thr_r)
            # (γ) γεφυρωμένη: 30ετής βάση REP μεταφερμένη στο UHR
            clim_b, thr_b, diag = bridge_baseline(r, s, base_years, over_years)
            record(site, label, "uhr_bridged", f"{BASE0}-{BASE1} (30 έτη, REP→UHR)", tag,
                   s, clim_b, thr_b, diag)
    t = pd.DataFrame(rows).sort_values(["site", "method", "donor", "year"]).reset_index(drop=True)
    t.to_csv(out("mhw"), index=False, float_format="%.3f")
    ev = pd.concat(ev_rows, ignore_index=True).sort_values(["site", "method", "donor", "start"])
    ev.to_csv(out("mhw_events"), index=False, float_format="%.3f")
    return t, ev


# ============================================================================ Q4 κατώφλια
THRESHOLDS = (26.0, 28.0, 30.0)


def q4_thresholds(d: pd.DataFrame) -> pd.DataFrame:
    """Ημέρες πάνω από κατώφλι ανά έτος.

    ΤΙ ΜΕΤΡΙΕΤΑΙ: το `analysed_sst` του L4 είναι ΜΙΑ ημερήσια τιμή ανάλυσης επιφάνειας
    (foundation-like), όχι η απογευματινή κορυφή ενός ρηχού μυχού. Οι μετρήσεις εδώ είναι
    ΚΑΤΩ ΟΡΙΟ για την πραγματική ημερήσια μέγιστη επιφανειακή θερμοκρασία.
    Το L3S μπαίνει ΜΟΝΟ ως ποσοστό των ΕΓΚΥΡΩΝ ημερών (έχει κενά από σύννεφα· ωμό πλήθος
    ημερών του L3S δεν συγκρίνεται με του L4) και με το `adjusted_` (bulk-like), όχι το skin.
    """
    rows = []
    for col, l3col, name in (("head_l4", "head_l3s_adj", "μυχός"),
                             ("area_l4", "area_l3s_adj", "περιοχή μυχού ≤2 km"),
                             ("cell_l4", "cell_l3s_adj", f"{MODEL_CELL} δορυφορικά")):
        s4 = series_of(d, col)
        s3 = series_of(d, l3col)
        for y in range(FULL0, FULL1 + 1):
            a4 = s4[s4.index.year == y]
            a3 = s3[s3.index.year == y]
            m4 = a4.reindex(a3.index)          # το L4 ΜΟΝΟ στις ημέρες που το L3S είναι έγκυρο
            for thr in THRESHOLDS:
                rows.append(dict(series=name, year=y, threshold_c=thr,
                                 l4_days=int((a4 >= thr).sum()), l4_n_days=int(len(a4)),
                                 l4_frac=float((a4 >= thr).mean()) if len(a4) else np.nan,
                                 l4_max=float(a4.max()) if len(a4) else np.nan,
                                 l3s_valid_days=int(len(a3)),
                                 l3s_days_of_valid=int((a3 >= thr).sum()),
                                 l3s_frac_of_valid=float((a3 >= thr).mean()) if len(a3) else np.nan,
                                 l4_frac_on_l3s_days=float((m4 >= thr).mean()) if len(m4) else np.nan,
                                 l3s_max=float(a3.max()) if len(a3) else np.nan))
    t = pd.DataFrame(rows).sort_values(["series", "threshold_c", "year"]).reset_index(drop=True)
    t.to_csv(out("thresholds"), index=False, float_format="%.4f")
    return t


def q4_rep_check(rep: pd.DataFrame) -> pd.DataFrame:
    """Ο ίδιος μετρητής πάνω στο ΑΛΛΟ προϊόν (REP 5 km, 1982→), στο pixel-δότη του μυχού.

    ΓΙΑΤΙ: «το 30 °C ξεπεράστηκε πρώτη φορά το 2021» θα το παρήγαγε και ένα σκαλοπάτι έκδοσης
    0,2 °C μέσα σε 18 έτη NRT. Το REP είναι επανεπεξεργασμένο (μία έκδοση σε όλη τη σειρά).
    Αν το REP δείχνει την ίδια χρονική εικόνα, το εύρημα είναι φυσικό· αν το REP δεν φτάνει ποτέ
    στο κατώφλι (πιθανό — 5 km, πιο εξομαλυμένο), τότε η ΧΡΟΝΙΑ της πρώτης υπέρβασης είναι
    ιδιότητα της διασποράς του 1 km και αναφέρεται η ΤΡΟΧΙΑ του ετήσιου μεγίστου, όχι η χρονιά.
    """
    rows = []
    for tag, px in DONORS["head"].items():
        s = rep_series(rep, px)
        for y in range(REP0, REP1 + 1):
            a = s[s.index.year == y].dropna()
            if len(a) < 360:
                continue
            r = dict(donor=tag, px=px, year=y, n_days=int(len(a)), max_sst=float(a.max()))
            for thr in THRESHOLDS:
                r[f"days_ge_{int(thr)}"] = int((a >= thr).sum())
            rows.append(r)
    t = pd.DataFrame(rows).sort_values(["donor", "year"]).reset_index(drop=True)
    t.to_csv(out("thresholds_rep_check"), index=False, float_format="%.4f")
    return t


# ============================================================================ σχήματα
CAV_SAT = ("ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ (Copernicus SST L4 UHR 1 km = ΑΝΑΛΥΣΗ/παρεμβολή, όχι in-situ· "
           "θερμοκρασία επιφάνειας, όχι 1 m)")


def fig_seasonal(cyc: pd.DataFrame, curves: dict) -> None:
    mp = f"{MODEL_CLIM_YEARS[0]}-{MODEL_CLIM_YEARS[1]}"
    x = np.arange(1, 367)
    f, axes = plt.subplots(2, 1, figsize=(11, 7), constrained_layout=True, sharex=True,
                           height_ratios=[2.2, 1])
    ax = axes[0]
    ax.plot(x, curves[("head_l4", "2008-2025")], lw=2.0, color="#b2182b",
            label="μυχός — δορυφόρος 1 km, 2008–2025")
    ax.plot(x, curves[("head_l4", mp)], lw=1.2, color="#b2182b", ls="--",
            label=f"μυχός — δορυφόρος 1 km, {mp}")
    ax.plot(x, curves[("cell_l4", mp)], lw=1.2, color="#2166ac", ls="--",
            label=f"{MODEL_CELL} — δορυφόρος 1 km, {mp}")
    ax.plot(x, curves[("model", mp)], lw=2.0, color="#2166ac",
            label=f"{MODEL_CELL} — ΜΟΝΤΕΛΟ MEDSEA 4,2 km @1 m, {mp}")
    ax.set_ylabel("SST (°C)")
    ax.legend(loc="upper left", fontsize=8)
    ax.set_title("Εποχικός κύκλος στον μυχό του Θερμαϊκού — παράθυρο ±5 ημερών ανά ημέρα του έτους",
                 loc="left", fontsize=10)
    ax2 = axes[1]
    ax2.axhline(0, color="#555", lw=0.8)
    ax2.plot(x, curves[("head_l4", mp)] - curves[("model", mp)], lw=1.6, color="#762a83",
             label=f"μυχός (δορυφόρος) − {MODEL_CELL} (μοντέλο), {mp}")
    ax2.plot(x, curves[("head_l4", mp)] - curves[("cell_l4", mp)], lw=1.2, color="#1b7837",
             label=f"μυχός − {MODEL_CELL}, ΚΑΙ ΤΑ ΔΥΟ δορυφορικά, {mp}")
    ax2.set_ylabel("διαφορά (°C)")
    ax2.set_xlabel("ημέρα του έτους (1 Μαρ = 61)")
    ax2.set_xlim(1, 366)
    ax2.legend(loc="upper left", fontsize=8)
    f.suptitle(CAV_SAT + " · η πράσινη γραμμή απομονώνει τη ΘΕΣΗ (ίδιο προϊόν), η μοβ μπερδεύει "
               "θέση+προϊόν+βάθος.", fontsize=8)
    f.savefig(fig("seasonal"), bbox_inches="tight")
    plt.close(f)


def fig_mhw(mhw: pd.DataFrame) -> None:
    f, axes = plt.subplots(2, 1, figsize=(11, 7), constrained_layout=True, sharex=True)
    for ax, site, tt in zip(axes, ["head", "cell"],
                            ["μυχός (1 km, 409 m από τη Νέα Παραλία)",
                             f"{MODEL_CELL} δορυφορικά (19,5 km ΝΔ)"]):
        sub = mhw[mhw.site == site]
        keys = [("uhr_insample", "", "in-sample UHR 2008–2025", "#999999"),
                ("uhr_bridged", list(DONORS[site])[0], f"γεφυρωμένη 1991–2020 ({list(DONORS[site])[0]})", "#b2182b"),
                ("uhr_bridged", list(DONORS[site])[1], f"γεφυρωμένη 1991–2020 ({list(DONORS[site])[1]})", "#ef8a62"),
                ("rep_only", list(DONORS[site])[0], f"REP 5 km 1991–2020 ({list(DONORS[site])[0]})", "#2166ac")]
        w = 0.2
        for i, (meth, donor, lab, col) in enumerate(keys):
            g = sub[(sub.method == meth) & (sub.donor == donor)].sort_values("year")
            ax.bar(g.year + (i - 1.5) * w, g.mhw_days, width=w, color=col, label=lab)
        ax.set_ylabel("ημέρες MHW / έτος")
        ax.set_title(tt, loc="left", fontsize=10)
        ax.set_xticks(range(FULL0, FULL1 + 1))
        ax.tick_params(axis="x", labelrotation=90, labelsize=7.5)
        ax.legend(fontsize=7.5, ncol=2)
    axes[1].set_xlabel("έτος")
    f.suptitle("Θαλάσσιοι καύσωνες (Hobday et al. 2016, p90, ≥5 ημ.) — " + CAV_SAT
               + ". Η διαφορά ΜΕΤΑΞΥ των βάσεων είναι η αβεβαιότητα της 30ετούς γεφύρωσης.",
               fontsize=8)
    f.savefig(fig("mhw"), bbox_inches="tight")
    plt.close(f)


def fig_thresholds(th: pd.DataFrame) -> None:
    f, axes = plt.subplots(1, 3, figsize=(12, 3.6), constrained_layout=True, sharey=True)
    for ax, thr in zip(axes, THRESHOLDS):
        for name, col in (("μυχός", "#b2182b"), (f"{MODEL_CELL} δορυφορικά", "#2166ac")):
            g = th[(th.series == name) & (th.threshold_c == thr)].sort_values("year")
            ax.plot(g.year, g.l4_days, "o-", ms=3.5, color=col, label=name)
        ax.set_title(f"ημέρες ≥ {thr:.0f} °C", loc="left", fontsize=9)
        ax.set_xlabel("έτος")
    axes[0].set_ylabel("ημέρες / έτος")
    axes[0].legend(fontsize=8)
    f.suptitle("Ημέρες πάνω από κατώφλι, " + CAV_SAT
               + ". Ημερήσια τιμή ανάλυσης — ΚΑΤΩ ΟΡΙΟ για την απογευματινή κορυφή.", fontsize=8)
    f.savefig(fig("thresholds"), bbox_inches="tight")
    plt.close(f)


# ============================================================================ main
def main() -> None:
    l4, l3s, rep = load_l4(), load_l3s(), load_rep()
    P = pick_pixels(l4)
    print(f"pixel μυχού: {P['head_px']} ({P['head_lat']:.5f} N, {P['head_lon']:.5f} E), "
          f"{P['head_dist_km'] * 1000:.0f} m από τον στόχο {TARGET}")
    print(f"περιοχή μυχού ≤{AREA_RADIUS_KM} km: {P['area_n']} υγρά pixel· "
          f"{MODEL_CELL} δορυφορικά: {P['cell_n']} υγρά pixel μέσα στο κελί 1/24°· "
          f"pixel με ασταθές mask: {P['unstable']}")

    d = daily(l4, l3s, P)
    meta = pd.DataFrame([dict(key="head_px", value=P["head_px"]),
                         dict(key="head_lat", value=f"{P['head_lat']:.5f}"),
                         dict(key="head_lon", value=f"{P['head_lon']:.5f}"),
                         dict(key="head_dist_m", value=f"{P['head_dist_km'] * 1000:.0f}"),
                         dict(key="area_n_px", value=str(P["area_n"])),
                         dict(key="cell_n_px", value=str(P["cell_n"])),
                         dict(key="l3s_quality_levels", value=",".join(
                             str(int(q)) for q in sorted(l3s.ql.unique())))])
    meta.to_csv(out("pixels"), index=False)
    d.to_csv(out("series"), index=False, float_format="%.3f")
    print(f"\ns4_mychos_series.csv: {len(d)} ημέρες {d.time.min().date()} → {d.time.max().date()}")

    cov = q0_coverage(l4, l3s, P)
    l3c = q0_l3s_check(d)
    a = cov[cov.month == 0].set_index("group")
    print("\n== Q0 ΓΚΕΪΤ: πόσο «παρατήρηση» είναι ο μυχός ==")
    print(a[["l3s_valid_frac", "l4_err_mean"]].round(3).to_string())
    print(cov[cov.month > 0].pivot(index="month", columns="group", values="l3s_valid_frac").round(3).to_string())
    print("\nL4 (ανάλυση) − L3S (ανάκτηση) στο ίδιο pixel, και η αντίθεση μυχός−r04c07 με τα δύο προϊόντα:")
    print(l3c[["month", "n_head_l3s", "n_both_l3s", "l4_minus_l3s_head", "l4_minus_l3s_cell",
               "l4_minus_l3s_head_sd", "contrast_l4", "contrast_l3s"]].round(3).to_string(index=False))

    cyc, curves, cc = q1_cycle(d)
    print("\n== Q1 εποχικός κύκλος ==")
    print(cyc[["series", "period", "mean", "min", "max", "range", "date_max", "date_min",
               "range_smooth31", "date_max_smooth31", "date_min_smooth31"]].round(3).to_string(index=False))
    print("\nφάση και αντίθεση (θετικό shift = η ΔΕΥΤΕΡΗ καμπύλη προηγείται της πρώτης):")
    print(cc[["pair", "shift_days_b_vs_a", "corr_at_shift", "diff_mean", "diff_min", "diff_min_date",
              "diff_max", "diff_max_date", "swing"]].round(3).to_string(index=False))

    tr = q2_trends(d, rep, {"μυχός": DONORS["head"]["rep_2km"], MODEL_CELL: DONORS["cell"]["rep_3km"]})
    print("\n== Q2 τάση (°C/δεκαετία, CI 95 % με διόρθωση AR1) ==")
    print(tr[["series", "product", "year_first", "year_last", "n", "slope_dec", "ci_lo_dec",
              "ci_hi_dec", "p_ar1", "ts_slope_dec", "kendall_p"]].round(4).to_string(index=False))

    mhw, ev = q3_mhw(d, rep)
    print("\n== Q3 θαλάσσιοι καύσωνες: ημέρες/έτος (μέσος 2008–2025 και 2016–2025) ==")
    g = (mhw.groupby(["site", "method", "donor"])
            .apply(lambda x: pd.Series({
                "days_mean_08_25": x.mhw_days.mean(),
                "days_mean_16_25": x[x.year >= 2016].mhw_days.mean(),
                "days_max": x.mhw_days.max(),
                "year_max": int(x.loc[x.mhw_days.idxmax(), "year"]),
                "thr_minus_clim": x.thr_minus_clim_mean.iloc[0]}), include_groups=False)
            .round(2))
    print(g.to_string())
    print("\nημέρες MHW ανά έτος (γεφυρωμένη βάση, πρώτος δότης):")
    b = mhw[(mhw.method == "uhr_bridged") & (mhw.donor.isin([list(DONORS["head"])[0], list(DONORS["cell"])[0]]))]
    print(b.pivot(index="year", columns="site", values="mhw_days").to_string())

    th = q4_thresholds(d)
    rc = q4_rep_check(rep)
    print("\n== Q4 ημέρες πάνω από κατώφλι (L4) ==")
    print(th[th.series.isin(["μυχός", f"{MODEL_CELL} δορυφορικά"])]
          .pivot(index="year", columns=["series", "threshold_c"], values="l4_days").to_string())
    print("\nL3S vs L4 στις ΙΔΙΕΣ ημέρες (ποσοστό ημερών ≥ κατώφλι με έγκυρο L3S, μυχός) —")
    print("οι ημέρες με έγκυρο L3S είναι καλοκαιρινές κατά πλειοψηφία, γι' αυτό τα ποσοστά")
    print("ΔΕΝ συγκρίνονται με το l4_frac (όλες οι ημέρες)· συγκρίνονται μόνο μεταξύ τους:")
    hh = th[th.series == "μυχός"]
    print(hh.pivot(index="year", columns="threshold_c",
                   values=["l3s_frac_of_valid", "l4_frac_on_l3s_days"]).round(3).to_string())

    print("\nέλεγχος στο ΑΛΛΟ προϊόν (REP 5 km, δότης rep_2km): ετήσιο μέγιστο και ημέρες ≥28/30 °C")
    r2 = rc[rc.donor == "rep_2km"].set_index("year")
    print(r2.loc[r2.index >= 2000, ["max_sst", "days_ge_26", "days_ge_28", "days_ge_30"]].T.round(2).to_string())
    print("REP 1982–1999 max_sst: %.2f · 2000–2019: %.2f · 2020–2025: %.2f"
          % (rc[(rc.donor == "rep_2km") & (rc.year < 2000)].max_sst.max(),
             rc[(rc.donor == "rep_2km") & rc.year.between(2000, 2019)].max_sst.max(),
             rc[(rc.donor == "rep_2km") & (rc.year >= 2020)].max_sst.max()))

    fig_seasonal(cyc, curves)
    fig_mhw(mhw)
    fig_thresholds(th)
    print("\nγράφτηκαν:", ", ".join(sorted(p.name for p in C.OUT_DIR.glob(f"{PREFIX}_mychos_*.csv"))))
    print("σχήματα:", ", ".join(sorted(p.name for p in C.FIG_DIR.glob(f"{PREFIX}_mychos_*.png"))))


if __name__ == "__main__":
    main()
