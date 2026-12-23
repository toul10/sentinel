"""
s3_representativeness.py — ΠΟΣΟ ΛΑΘΟΣ ΗΤΑΝ ΤΑ 19,5 km.

ΓΙΑΤΙ ΥΠΑΡΧΕΙ. Μέχρι σήμερα κάθε κλιματική πρόταση του site για τη Νέα Παραλία στηρίζεται στο
κελί r04c07 του ΜΟΝΤΕΛΟΥ MEDSEA (40,479 N / 22,792 E), 19,5 km ΝΔ, με χειρόγραφη επιφύλαξη
«representativeness» — δηλαδή με μια παραδοχή που ΚΑΝΕΙΣ δεν είχε μετρήσει. Το δορυφορικό SST
του 1 km έχει υγρό pixel 409 m από τον μυχό (40,6125 N / 22,9375 E). Άρα η παραδοχή μετριέται
τώρα, με ΤΟ ΙΔΙΟ προϊόν και στα δύο σημεία, ώστε η διαφορά να είναι ΧΩΡΙΚΗ και όχι μεθόδου.

ΤΡΕΙΣ ΚΑΤΗΓΟΡΙΕΣ ΠΗΓΗΣ, ποτέ δύο (docs/80 αρχή A2):
  ΜΕΤΡΗΣΗ            ΟΛΘ, in-situ, 21 δειγματοληψίες — εδώ μόνο ως πλάγιος έλεγχος.
  ΜΟΝΤΕΛΟ            MEDSEA reanalysis 4,2 km, thetao στο 1,0182366 m.
  ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ  L3S 1 km (ραδιόμετρο, με κενά από σύννεφα) και L4 UHR 1 km (ΑΝΑΛΥΣΗ:
                     βέλτιστη παρεμβολή των ίδιων παρατηρήσεων — ΠΟΤΕ σκέτο «μέτρηση»).
Το δορυφορικό SST είναι skin (~10 µm), όχι το 1 m του μοντέλου ούτε το βάθος δειγματοληψίας του ΟΛΘ.

ΠΟΙΟ ΠΡΟΪΟΝ ΓΙΑ ΤΙ. Ό,τι ισχυρίζεται κάτι για τον ΠΡΑΓΜΑΤΙΚΟ ωκεανό βγαίνει από το **L3S**. Το L4
δίνει τη συνεχή σειρά (χωρίς κενά) αλλά η ίδια η OI παρεμβολή ΕΠΙΒΑΛΛΕΙ ομοιότητα μεταξύ γειτονικών
pixel: στο L4 η τυπική απόκλιση της διαφοράς δύο ΓΕΙΤΟΝΙΚΩΝ pixel είναι 0,03 °C έναντι 0,17 °C στο
L3S. Γι' αυτό κάθε νούμερο δίνεται και στα δύο προϊόντα: η απόσταση L3S↔L4 ΕΙΝΑΙ το εύρημα —
μετράει πόσο σβήνει η ανάλυση τον μυχό.

Ερωτήσεις που απαντά:
  Q1  Ημερήσια διαφορά SST(μυχός) − SST(pixel του r04c07), ΙΔΙΟ προϊόν: κατανομή, εποχικός
      κύκλος, mean/median/MAD/RMSE/p5/p95, ακραίες ημέρες.        → s3_representativeness.csv, s3_extremes.csv
  Q2  Το ίδιο απέναντι στο ΜΟΝΤΕΛΟ r04c07, με ΑΠΟΣΥΝΘΕΣΗ σε δύο όρους πάνω στις ίδιες ημέρες:
      (μυχός_sat − pixel_r04c07_sat) = ΧΩΡΙΚΟΣ, (pixel_r04c07_sat − μοντέλο) = ΜΕΘΟΔΟΥ
      (skin/bulk + σφάλμα μοντέλου στο ΙΔΙΟ σημείο).               → s3_representativeness.csv
  Q3  Decorrelation length: συσχέτιση ημερήσιας ανωμαλίας μυχού με κάθε άλλο υγρό pixel — σε τι
      απόσταση πέφτει κάτω από 0,9;                                 → s3_decorrelation.csv
  Q4  Η σημαδούρα ΠΚΜ (40,33 N / 22,62 E, ΕΚΤΙΜΗΣΗ θέσης): πόση ΔΕΞΙΟΤΗΤΑ έχει για τον μυχό —
      όχι μόνο r, αλλά RMSE πρόβλεψης έναντι της μηδενικής δεξιότητας (= το std του μυχού).  → s3_skill.csv
  +   Πλάγιος έλεγχος με ΜΕΤΡΗΣΗ: ΟΛΘ temp_c στις 21 ημέρες δειγματοληψίας vs δορυφόρος και
      μοντέλο. Απαντά «μήπως το παράκτιο pixel είναι μολυσμένο από στεριά;»  → s3_olth_check.csv

Σχήματα (docs/assets/patterns/): s3_difference.png, s3_decorrelation.png, s3_model_vs_satellite.png

Τρέξιμο (από τη ρίζα του repo· idempotent — δύο τρεξίματα δίνουν ίδιο md5 στα s3_*.csv):
  tools/copernicus/.venv/bin/python tools/analysis/s3_representativeness.py

Πρώτο τρέξιμο: χτίζει cache data/derived/cache/s3_sat_{l4,l3s}_1km.npz (~330 MB το καθένα,
gitignored) από τα CSV των 1–1,2 GB. Μετά ~15 s φόρτωμα.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.csv as pac
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common as C  # noqa: E402

PREFIX = "s3"
KELVIN = 273.15

# Σημεία. Ο μυχός και η σημαδούρα από C.TARGETS· το r04c07 είναι το ΚΕΝΤΡΟ του κελιού του μοντέλου
# που χρησιμοποιεί σήμερα το site (C.CELLS["inner_nearest"]).
MODEL_CELL = "r04c07"

# Κλιματολογία ανωμαλίας: πλήρη έτη του ΔΟΡΥΦΟΡΟΥ. Το 2026 φτάνει ως 31/8 — μένει έξω από την
# κλιματολογία αλλά ΜΕΣΑ στις σειρές διαφορών (αλλιώς πετάμε 8 μήνες παρατήρησης χωρίς λόγο).
CLIM_Y0, CLIM_Y1 = 2008, 2025
CLIM_WIN = 7          # ±7 ημέρες γύρω από κάθε day-of-year
CLIM_MIN_N = 10       # λιγότερα δείγματα → η κλιματολογία του pixel-doy δεν ορίζεται
CORR_MIN_N = 200      # λιγότερες κοινές ημέρες → δεν δίνεται συσχέτιση
BOOT_BLOCK, BOOT_N = 30, 2000   # moving-block bootstrap: οι ημερήσιες διαφορές είναι αυτοσυσχετισμένες

MONTHS_GR = ["Ιαν", "Φεβ", "Μαρ", "Απρ", "Μαϊ", "Ιουν", "Ιουλ", "Αυγ", "Σεπ", "Οκτ", "Νοε", "Δεκ"]
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e6e5e1"
COL = {"L3S": "#2a78d6", "L3S_adj": "#8fb8e8", "L4": "#eb6834", "model": "#1baf7a", "olth": "#0b0b0b"}
SEQ = LinearSegmentedColormap.from_list("seq", ["#f7f5f0", "#f2c14e", "#eb6834", "#8c2d1a"])

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK,
    "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
    "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False, "figure.dpi": 130,
    "axes.axisbelow": True,
})

SAT_JOBS = {
    "l4": ("sst-l4-1km", ["analysed_sst", "analysis_error", "mask"]),
    "l3s": ("sst-l3s-1km", ["sea_surface_temperature", "adjusted_sea_surface_temperature", "quality_level"]),
}


def out(name: str) -> Path:
    return C.OUT_DIR / f"{PREFIX}_{name}.csv"


def fig(name: str) -> Path:
    return C.FIG_DIR / f"{PREFIX}_{name}.png"


# ============================================================ φόρτωμα δορυφόρου
def _build_cache(key: str) -> Path:
    """CSV 1 GB → npz με πίνακες (χρόνος × lat × lon). Γράφεται ΜΙΑ φορά.

    Γιατί npz και όχι parquet όπως το common._load_file: εδώ κάθε ερώτηση είναι πλεγματική
    (συσχέτιση κάθε pixel με ένα σημείο), οπότε η φυσική μορφή είναι ο πίνακας, όχι tidy γραμμές.
    Γράφεται σε προσωρινό όνομα και μετονομάζεται (os.replace) — αν τρέχει δεύτερο script
    ταυτόχρονα, κανένα από τα δύο δεν διαβάζει μισογραμμένο αρχείο.
    """
    folder, cols = SAT_JOBS[key]
    path = C.CACHE / f"{PREFIX}_sat_{key}_1km.npz"
    if path.exists():
        return path
    csv = C.EXT / folder / f"{folder}.csv"
    types = {"time": pa.date32(), "latitude": pa.float32(), "longitude": pa.float32()}
    types.update({c: pa.float32() for c in cols})
    tab = pac.read_csv(csv, convert_options=pac.ConvertOptions(column_types=types))
    la, lo, tm = tab["latitude"].to_numpy(), tab["longitude"].to_numpy(), tab["time"].to_numpy()
    ula, ulo, utm = np.unique(la), np.unique(lo), np.unique(tm)
    if tab.num_rows != len(ula) * len(ulo) * len(utm):
        raise ValueError(f"{folder}: το πλέγμα δεν είναι πλήρες ({tab.num_rows} γραμμές)")
    flat = ((np.searchsorted(utm, tm) * len(ula) + np.searchsorted(ula, la)) * len(ulo)
            + np.searchsorted(ulo, lo))
    data = {"lat": ula, "lon": ulo, "time": utm.astype("datetime64[D]").astype("int64")}
    for c in cols:
        a = np.full(tab.num_rows, np.nan, dtype=np.float32)
        a[flat] = tab[c].to_numpy()
        data[c] = a.reshape(len(utm), len(ula), len(ulo))
    tmp = f"{path}.tmp{os.getpid()}.npz"
    np.savez(tmp, **data)
    os.replace(tmp, path)
    return path


def load_sat() -> dict:
    """Τα δύο δορυφορικά προϊόντα στο ΙΔΙΟ πλέγμα και τον ίδιο άξονα χρόνου, σε °C."""
    l4 = np.load(_build_cache("l4"))
    l3 = np.load(_build_cache("l3s"))
    if not (np.array_equal(l4["lat"], l3["lat"]) and np.array_equal(l4["lon"], l3["lon"])
            and np.array_equal(l4["time"], l3["time"])):
        raise ValueError("L3S και L4 δεν είναι στο ίδιο πλέγμα/χρόνο — δεν συγκρίνονται pixel προς pixel")
    time = pd.DatetimeIndex(l4["time"].astype("datetime64[D]"))
    mask = l4["mask"]
    if not np.all(np.nan_to_num(mask, nan=-1) == np.nan_to_num(mask[0], nan=-1)[None]):
        raise ValueError("το mask του L4 αλλάζει μέσα στον χρόνο — η έννοια «υγρό pixel» δεν είναι σταθερή")
    wet = mask[0] == 1
    sst4 = l4["analysed_sst"] - KELVIN
    # Έλεγχος (όχι παραδοχή): το L4 έχει τιμή ΑΚΡΙΒΩΣ στα υγρά pixel, ποτέ στη στεριά.
    fin = np.isfinite(sst4)
    if not (fin[:, wet].all() and not fin[:, ~wet].any()):
        raise ValueError("analysed_sst και mask==1 δεν συμπίπτουν")
    q = l3["quality_level"]
    sst3 = np.where(np.isfinite(q), l3["sea_surface_temperature"] - KELVIN, np.nan).astype(np.float32)
    adj3 = np.where(np.isfinite(q), l3["adjusted_sea_surface_temperature"] - KELVIN, np.nan).astype(np.float32)
    for name, a in (("L4", sst4), ("L3S", sst3), ("L3S_adj", adj3)):
        lo_, hi_ = np.nanmin(a), np.nanmax(a)
        if not (0.0 < lo_ < 15.0 and 20.0 < hi_ < 40.0):
            raise ValueError(f"{name}: εύρος {lo_:.1f}–{hi_:.1f} °C εκτός του αναμενόμενου (μονάδες;)")
    return dict(lat=l4["lat"], lon=l4["lon"], time=time, wet=wet, err4=l4["analysis_error"],
                qlev=q, sst={"L3S": sst3, "L3S_adj": adj3, "L4": sst4})


def load_model() -> pd.Series:
    """thetao του ΜΟΝΤΕΛΟΥ στο r04c07, 1987→2026: history download + pilot download.

    Το history CSV έχει ΔΥΟ επίπεδα βάθους — χωρίς φίλτρο κάθε ημέρα θα μετριόταν δύο φορές
    (ίδιος έλεγχος με a7_longterm.py Q0).
    """
    pilot = C.load("thetao")
    pilot = pilot[pilot.cell_id == MODEL_CELL].set_index("time")["thetao"].sort_index()
    hist_dir = C.EXT / "temperature-history"
    files = sorted(hist_dir.glob("*.csv"))
    if not files:
        raise FileNotFoundError(f"λείπει το {hist_dir} (fetch_history.py)")
    h = pd.concat([pd.read_csv(f, parse_dates=["time"]) for f in files], ignore_index=True)
    h = h[np.isclose(h["depth"], C.DEPTH_M)]
    h["cell_id"] = C.cell_id_of(h["latitude"], h["longitude"])
    h = h[h.cell_id == MODEL_CELL].set_index("time")["thetao"].sort_index()
    s = pd.concat([h[h.index < pilot.index.min()], pilot]).sort_index()
    if s.index.duplicated().any() or s.isna().any():
        raise ValueError("η ένωση history+pilot του μοντέλου έχει διπλές ή κενές ημέρες")
    return s


# ============================================================ βοηθητικά
def nearest_wet(sat: dict, lat: float, lon: float, k: int = 1) -> list[tuple[int, int]]:
    """Τα k κοντινότερα ΥΓΡΑ pixel σε ένα σημείο. Δικό μας id πλέγματος — το C.cell_id_of είναι
    δεμένο στο 1/24° του MEDSEA και θα έριχνε δεκάδες δορυφορικά pixel στο ίδιο κελί."""
    d = C.dist_km(sat["lat"][:, None], sat["lon"][None, :], lat, lon)
    d = np.where(sat["wet"], d, np.inf)
    idx = np.argsort(d, axis=None)[:k]
    return [tuple(int(x) for x in np.unravel_index(i, d.shape)) for i in idx]


def px_label(sat: dict, p: tuple[int, int]) -> str:
    return f"{sat['lat'][p[0]]:.4f}N/{sat['lon'][p[1]]:.4f}E"


def nanmean_stack(rows: list[np.ndarray]) -> np.ndarray:
    """Μέσος όρος σειρών αγνοώντας τα NaN, χωρίς το «Mean of empty slice» warning: όπου ΟΛΕΣ οι
    σειρές λείπουν, το αποτέλεσμα είναι NaN — που είναι το σωστό, όχι σφάλμα."""
    a = np.vstack(rows)
    n = np.isfinite(a).sum(axis=0)
    with np.errstate(invalid="ignore"):
        s = np.nansum(a, axis=0)
    return np.where(n > 0, s / np.maximum(n, 1), np.nan)


def stats(d: np.ndarray) -> dict:
    """Τα ίδια μεγέθη για κάθε ζεύγος. Το MAD (μέση ΑΠΟΛΥΤΗ διαφορά) είναι το νούμερο της
    σελίδας: ο σκέτος μέσος όρος μιας διαφοράς +2 το καλοκαίρι / −2 τον χειμώνα βγάζει ~0 και
    θα έδειχνε το μοντέλο σωστό εκεί ακριβώς που είναι πιο λάθος."""
    d = d[np.isfinite(d)]
    if d.size == 0:
        return dict(n=0, **{k: np.nan for k in ("mean", "median", "mad", "rmse", "sd", "p5", "p95", "min", "max")})
    return dict(n=int(d.size), mean=float(d.mean()), median=float(np.median(d)),
                mad=float(np.abs(d).mean()), rmse=float(np.sqrt((d ** 2).mean())), sd=float(d.std(ddof=1)),
                p5=float(np.percentile(d, 5)), p95=float(np.percentile(d, 95)),
                min=float(d.min()), max=float(d.max()))


def block_boot_ci(d: np.ndarray, time: pd.DatetimeIndex, key: str) -> tuple[float, float]:
    """95 % CI της μέσης απόλυτης διαφοράς με moving-block bootstrap (μπλοκ 30 ημερών).

    Απλό bootstrap ημέρα-ημέρα θα έδινε γελοία στενό CI: οι διαφορές είναι αυτοσυσχετισμένες
    (ίδιο συνοπτικό καθεστώς για μέρες). Το RNG παίρνει όνομα, δεν μοιράζεται (C.rng, docs κανόνας).
    """
    d = d[np.isfinite(d)]
    if d.size < 3 * BOOT_BLOCK:
        return (np.nan, np.nan)
    rng = C.rng(PREFIX, "block_bootstrap", key)
    nb = int(np.ceil(d.size / BOOT_BLOCK))
    starts = rng.integers(0, d.size - BOOT_BLOCK + 1, size=(BOOT_N, nb))
    idx = (starts[:, :, None] + np.arange(BOOT_BLOCK)[None, None, :]).reshape(BOOT_N, -1)[:, :d.size]
    means = np.abs(d[idx]).mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def doy365(time: pd.DatetimeIndex) -> np.ndarray:
    """day-of-year 1..365, με την 29η Φεβρουαρίου να μη μετατοπίζει τον υπόλοιπο χρόνο."""
    doy = time.dayofyear.values.copy()
    leap = time.is_leap_year & (doy > 59)
    doy = np.where(leap, doy - 1, doy)
    return np.clip(doy, 1, 365)


def anomalies(arr: np.ndarray, time: pd.DatetimeIndex) -> np.ndarray:
    """Ημερήσια ανωμαλία ανά pixel: τιμή − κλιματολογία day-of-year (παράθυρο ±7 ημ., 2008–2025).

    Η κλιματολογία βγαίνει ΜΟΝΟ από πλήρη έτη· το μερικό 2026 αφαιρείται με αυτήν αλλά δεν τη
    διαμορφώνει. Όπου το pixel-doy έχει < 10 δείγματα (L3S, χειμερινή συννεφιά) η ανωμαλία είναι NaN.
    """
    T = len(time)
    a = arr.reshape(T, -1)
    doy = doy365(time)
    sel = (time.year >= CLIM_Y0) & (time.year <= CLIM_Y1)
    v = np.isfinite(a) & sel[:, None]
    x = np.where(v, a, 0.0)
    s = np.zeros((365, a.shape[1]), dtype=np.float64)
    n = np.zeros((365, a.shape[1]), dtype=np.float64)
    np.add.at(s, doy - 1, x)
    np.add.at(n, doy - 1, v)
    # Κυκλικό παράθυρο ±CLIM_WIN ημερών πάνω σε αθροίσματα (φθηνό: 15 ολισθήσεις αντί 365 σαρώσεων).
    ss = sum(np.roll(s, k, axis=0) for k in range(-CLIM_WIN, CLIM_WIN + 1))
    nn = sum(np.roll(n, k, axis=0) for k in range(-CLIM_WIN, CLIM_WIN + 1))
    clim = np.where(nn >= CLIM_MIN_N, ss / np.maximum(nn, 1), np.nan)
    return (a - clim[doy - 1]).reshape(arr.shape).astype(np.float32)


def corr_map(an: np.ndarray, ref: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Pearson r κάθε pixel με τη σειρά αναφοράς, πάνω στις ΚΟΙΝΕΣ έγκυρες ημέρες του καθενός."""
    T = an.shape[0]
    A = an.reshape(T, -1)
    ok = np.isfinite(A) & np.isfinite(ref)[:, None]
    n = ok.sum(axis=0)
    X = np.where(ok, A, 0.0).astype(np.float64)
    Y = np.where(ok, ref[:, None], 0.0).astype(np.float64)
    sx, sy = X.sum(0), Y.sum(0)
    sxx, syy, sxy = (X * X).sum(0), (Y * Y).sum(0), (X * Y).sum(0)
    with np.errstate(invalid="ignore", divide="ignore"):
        cov = sxy - sx * sy / n
        den = np.sqrt((sxx - sx ** 2 / n) * (syy - sy ** 2 / n))
        r = np.where((n >= CORR_MIN_N) & (den > 0), cov / den, np.nan)
    return r.reshape(an.shape[1:]), n.reshape(an.shape[1:])


# ============================================================ Q1 + Q2
def q1q2(sat: dict, model: pd.Series, pts: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Οι σειρές διαφοράς και τα στατιστικά τους — συνολικά, ανά μήνα, ανά εποχή.

    ΤΡΙΑ ζεύγη, και τα τρία στις ΙΔΙΕΣ ημέρες όταν ζητείται αποσύνθεση:
      spatial  = μυχός_sat − r04c07_sat  (ίδιο προϊόν → καθαρά ΧΩΡΙΚΗ διαφορά)
      method   = r04c07_sat − r04c07_μοντέλο (ίδιο σημείο → skin/bulk + σφάλμα μοντέλου)
      total    = μυχός_sat − r04c07_μοντέλο (αυτό κάνει σήμερα το site)
    """
    time = sat["time"]
    mod = model.reindex(time).values
    inner, mpx = pts["inner"], pts["model_px"]
    rows, series = [], {}

    def add(pair, product, d):
        d = np.asarray(d, dtype=float)
        series[(pair, product)] = d
        mn = time.month.values
        scopes = [("all", np.ones(len(d), bool)),
                  *[(f"m{m:02d}", mn == m) for m in range(1, 13)],
                  ("JJA", np.isin(mn, [6, 7, 8])), ("DJF", np.isin(mn, [12, 1, 2]))]
        got = {}
        for scope, sel in scopes:
            got[scope] = stats(d[sel])
            rows.append(dict(pair=pair, product=product, scope=scope, **got[scope]))
        # ΕΠΟΧΙΚΑ ΙΣΟΣΤΑΘΜΙΣΜΕΝΟ: μέσος των 12 μηνιαίων μέσων. Το L3S έχει κενά από σύννεφα και
        # ΔΕΝ τα έχει ομοιόμορφα στον χρόνο (χειμώνας λιγότερες ημέρες)· ο σκέτος μέσος όλων των
        # ημερών δίνει τότε μεγαλύτερο βάρος στους μήνες που ο μυχός είναι θερμότερος.
        mo = [got[f"m{m:02d}"] for m in range(1, 13)]
        rows.append(dict(pair=pair, product=product, scope="month_balanced",
                         n=int(sum(x["n"] for x in mo)),
                         mean=float(np.mean([x["mean"] for x in mo])),
                         median=float(np.mean([x["median"] for x in mo])),
                         mad=float(np.mean([x["mad"] for x in mo])),
                         rmse=float(np.sqrt(np.mean([x["rmse"] ** 2 for x in mo]))),
                         sd=np.nan, p5=np.nan, p95=np.nan,
                         min=float(min(x["min"] for x in mo)), max=float(max(x["max"] for x in mo))))

    for prod in ("L3S", "L3S_adj", "L4"):
        a = sat["sst"][prod]
        si = a[:, inner[0], inner[1]]
        sm = a[:, mpx[0], mpx[1]]
        add("inner_px−model_px", prod, si - sm)
        add("inner_px−model_cell", prod, si - mod)
        add("model_px−model_cell", prod, sm - mod)
        # ΤΟ ΙΔΙΟ, στις ΚΟΙΝΕΣ ημέρες και των τριών όρων. Μόνο έτσι ισχύει ταυτοτικά
        # ΣΥΝΟΛΟ = ΧΩΡΙΚΟΣ + ΜΕΘΟΔΟΥ· με διαφορετικά σύνολα ημερών η αποσύνθεση δεν κλείνει.
        both = np.isfinite(si) & np.isfinite(sm) & np.isfinite(mod)
        keep = np.where(both, 0.0, np.nan)
        add("inner_px−model_px@paired", prod, si - sm + keep)
        add("inner_px−model_cell@paired", prod, si - mod + keep)
        add("model_px−model_cell@paired", prod, sm - mod + keep)
    # Ανθεκτικότητα: μέσος 3 κοντινότερων υγρών pixel στον μυχό, και μέσος ΟΛΩΝ των δορυφορικών
    # pixel μέσα στο αποτύπωμα του κελιού 4,2 km — μήπως το μεμονωμένο pixel είναι ιδιοτροπία;
    for prod in ("L3S", "L4"):
        a = sat["sst"][prod]
        i3 = nanmean_stack([a[:, p[0], p[1]] for p in pts["inner3"]])
        mfoot = nanmean_stack([a[:, p[0], p[1]] for p in pts["model_footprint"]])
        add("inner3_mean−model_footprint_mean", prod, i3 - mfoot)
        add("inner3_mean−model_cell", prod, i3 - mod)

    # ΔΕΙΓΜΑΤΟΛΗΨΙΑ ΞΑΣΤΕΡΙΑΣ: το L3S βλέπει μόνο ασυννέφιαστες ημέρες, και τον χειμώνα αυτές
    # είναι κατά κανόνα ημέρες ψυχρής εισβολής (Βαρδάρης) — ακριβώς όταν ο ρηχός μυχός κρυώνει πιο
    # πολύ. Άρα το χειμερινό νούμερο του L3S μπορεί να είναι υπερεκτίμηση. Δεν το υποθέτουμε:
    # μετράμε τη διαφορά του L4 (που έχει ΟΛΕΣ τις ημέρες) πάνω στις ημέρες με L3S έναντι όλων.
    a4 = sat["sst"]["L4"]
    d4 = a4[:, inner[0], inner[1]] - a4[:, mpx[0], mpx[1]]
    clear = np.isfinite(sat["sst"]["L3S"][:, inner[0], inner[1]]) & np.isfinite(sat["sst"]["L3S"][:, mpx[0], mpx[1]])
    for scope, sel in [("all", np.ones(len(d4), bool)),
                       *[(f"m{m:02d}", time.month.values == m) for m in range(1, 13)]]:
        rows.append(dict(pair="inner_px−model_px@L4_on_L3S_days", product="L4", scope=scope,
                         **stats(d4[sel & clear])))

    st = pd.DataFrame(rows)
    # CI μόνο για τα δύο νούμερα που μπορεί να φτάσουν σε σελίδα.
    ci = []
    for pair in ("inner_px−model_px", "inner_px−model_cell", "inner_px−model_cell@paired"):
        for prod in ("L3S", "L4"):
            lo_, hi_ = block_boot_ci(series[(pair, prod)], time, f"{pair}|{prod}")
            ci.append(dict(pair=pair, product=prod, scope="all", mad_ci_lo=lo_, mad_ci_hi=hi_))
    st = st.merge(pd.DataFrame(ci), on=["pair", "product", "scope"], how="left")

    # Ακραίες ημέρες: 20 πιο θετικές και 20 πιο αρνητικές, με ό,τι ξέρουμε για εκείνη την ημέρα.
    ex = []
    for prod in ("L3S", "L4"):
        a = sat["sst"][prod]
        d = a[:, inner[0], inner[1]] - a[:, mpx[0], mpx[1]]
        ok = np.where(np.isfinite(d))[0]
        order = ok[np.argsort(d[ok])]
        for tag, sel in (("min", order[:20]), ("max", order[-20:][::-1])):
            for k in sel:
                ex.append(dict(product=prod, tail=tag, time=time[k].date().isoformat(),
                               inner_sst=float(a[k, inner[0], inner[1]]),
                               model_px_sst=float(a[k, mpx[0], mpx[1]]),
                               diff=float(d[k]), model_cell_thetao=float(mod[k]) if np.isfinite(mod[k]) else np.nan,
                               l4_analysis_error_inner=float(sat["err4"][k, inner[0], inner[1]])))
    return st, pd.DataFrame(ex)


# ============================================================ Q3
def q3(sat: dict, pts: dict) -> tuple[pd.DataFrame, dict]:
    """Πόσο μακριά φτάνει η ομοιότητα της ημερήσιας ανωμαλίας του μυχού.

    Δύο εκδοχές, επίτηδες:
      r        = συσχέτιση ανωμαλιών όπως είναι (περιέχει το κοινό μεγάλης κλίμακας σήμα).
      r_local  = αφού αφαιρεθεί ο ημερήσιος ΜΕΣΟΣ ΟΡΟΣ ΤΟΥ ΠΕΔΙΟΥ από κάθε pixel — μένει μόνο
                 η ΤΟΠΙΚΗ πληροφορία. Το πρώτο απαντά «κινούνται μαζί;», το δεύτερο «ξέρει το ένα
                 κάτι για το άλλο πέρα από τον καιρό όλου του κόλπου;».
    """
    lat, lon, wet = sat["lat"], sat["lon"], sat["wet"]
    inner = pts["inner"]
    dist = C.dist_km(lat[:, None], lon[None, :], lat[inner[0]], lon[inner[1]])
    rows = {}
    diag = {}
    for prod in ("L3S", "L4"):
        an = anomalies(sat["sst"][prod], sat["time"])
        fld = np.where(wet[None], an, np.nan)
        flat = fld.reshape(len(sat["time"]), -1)
        cnt = np.isfinite(flat).sum(axis=1)
        with np.errstate(invalid="ignore"):
            dom = np.where(cnt > 0, np.nansum(flat, axis=1) / np.maximum(cnt, 1), np.nan)
        loc = fld - dom[:, None, None]
        r, n = corr_map(an, an[:, inner[0], inner[1]])
        rl, _ = corr_map(loc, loc[:, inner[0], inner[1]])
        rows[prod] = (r, n, rl)
        diag[f"{prod}_inner_anom_sd"] = float(np.nanstd(an[:, inner[0], inner[1]], ddof=1))
        diag[f"{prod}_domain_anom_sd"] = float(np.nanstd(dom, ddof=1))
        # Θόρυβος ανάκτησης: δύο ΓΕΙΤΟΝΙΚΑ pixel (~0,9 km) δεν έχουν πραγματική διαφορά αξίας
        # λόγου· η διασπορά της διαφοράς τους είναι πάνω όριο για 2×θόρυβο.
        I, J = np.where(wet)
        pairmask = wet[I, np.minimum(J + 1, wet.shape[1] - 1)] & (J + 1 < wet.shape[1])
        dif = sat["sst"][prod][:, I[pairmask], J[pairmask]] - sat["sst"][prod][:, I[pairmask], J[pairmask] + 1]
        diag[f"{prod}_adjacent_pixel_diff_sd"] = float(np.nanmedian(np.nanstd(dif, axis=0, ddof=1)))
        diag[f"{prod}_pixel_noise_est"] = diag[f"{prod}_adjacent_pixel_diff_sd"] / np.sqrt(2)

    # Ποιότητα του ΠΑΡΑΚΤΙΟΥ pixel — δεν την υποθέτουμε. Ένα υγρό pixel 409 m από την ακτή μπορεί
    # να έχει χειρότερη ανάκτηση (λιγότερες ξάστερες ημέρες, μεγαλύτερο analysis_error).
    for name in ("inner", "model_px", "buoy_px"):
        p = pts[name]
        diag[f"avail_L3S_{name}"] = float(np.isfinite(sat["sst"]["L3S"][:, p[0], p[1]]).mean())
        diag[f"l4_analysis_error_{name}"] = float(np.nanmean(sat["err4"][:, p[0], p[1]]))
        diag[f"l3s_skin_minus_adjusted_{name}"] = float(np.nanmean(
            sat["sst"]["L3S"][:, p[0], p[1]] - sat["sst"]["L3S_adj"][:, p[0], p[1]]))

    I, J = np.where(wet)
    df = pd.DataFrame(dict(
        lat=lat[I], lon=lon[J], dist_km=dist[I, J],
        n_l3s=rows["L3S"][1][I, J], r_l3s=rows["L3S"][0][I, J], r_l3s_local=rows["L3S"][2][I, J],
        n_l4=rows["L4"][1][I, J], r_l4=rows["L4"][0][I, J], r_l4_local=rows["L4"][2][I, J],
    ))
    tag = {pts["inner"]: "inner_px", pts["model_px"]: "model_px", pts["buoy_px"]: "buoy_px"}
    df["point"] = [tag.get((i, j), "") for i, j in zip(I, J)]
    df = df.sort_values(["dist_km", "lat", "lon"]).reset_index(drop=True)

    # Πού πέφτει κάτω από 0,9: (α) πρώτο μεμονωμένο pixel, (β) ο μέσος ανά ζώνη 2 km.
    for prod in ("l3s", "l4"):
        for col in (f"r_{prod}", f"r_{prod}_local"):
            v = df[[col, "dist_km"]].dropna()
            below = v[v[col] < 0.9]
            diag[f"{col}_first_below_0.9_km"] = float(below.dist_km.min()) if len(below) else np.nan
            diag[f"{col}_frac_below_0.9"] = float((v[col] < 0.9).mean())
            diag[f"{col}_max_dist_above_0.9_km"] = float(v[v[col] >= 0.9].dist_km.max()) if (v[col] >= 0.9).any() else np.nan
            b = v.groupby(pd.cut(v.dist_km, np.arange(0, 62, 2)), observed=True)[col].mean().dropna()
            cross = np.nan
            mids = np.array([iv.mid for iv in b.index])
            below_bins = np.where(b.values < 0.9)[0]
            if len(below_bins):
                k = below_bins[0]
                if k == 0:
                    cross = float(mids[0])
                else:  # γραμμική παρεμβολή ανάμεσα στις δύο ζώνες που περικλείουν το 0,9
                    x0, x1, y0, y1 = mids[k - 1], mids[k], b.values[k - 1], b.values[k]
                    cross = float(x0 + (0.9 - y0) * (x1 - x0) / (y1 - y0))
            diag[f"{col}_binned_cross_0.9_km"] = cross
    return df, diag


# ============================================================ Q4
def q4(sat: dict, model: pd.Series, pts: dict, deco: pd.DataFrame) -> pd.DataFrame:
    """Δεξιότητα: αν ήξερα την ανωμαλία στο σημείο X, πόσο καλά ξέρω την ανωμαλία στον μυχό;

    Το r μόνο του παραπλανά — μια συσχέτιση 0,83 ακούγεται ισχυρή ενώ μπορεί να είναι σχεδόν
    ολόκληρη κοινό μεγάλης κλίμακας σήμα. Η μονάδα που μετράει είναι °C: RMSE της καλύτερης
    γραμμικής πρόβλεψης, απέναντι στη ΜΗΔΕΝΙΚΗ δεξιότητα = «λέω πάντα την κλιματολογία»
    (RMSE = το std της ανωμαλίας του μυχού).
    """
    time = sat["time"]
    inner = pts["inner"]
    dkm = {name: float(C.dist_km(sat["lat"][pts[key][0]], sat["lon"][pts[key][1]],
                                 sat["lat"][inner[0]], sat["lon"][inner[1]]))
           for name, key in (("buoy_px_sat", "buoy_px"), ("model_px_sat", "model_px"),
                             ("outer_px_sat", "outer_px"))}
    dkm["model_cell_thetao"] = float(C.CELLS["inner_nearest"]["dist_km"])
    rows = []
    for prod in ("L3S", "L4"):
        an = anomalies(sat["sst"][prod], time)
        ai = an[:, pts["inner"][0], pts["inner"][1]]
        cand = {
            "buoy_px_sat": an[:, pts["buoy_px"][0], pts["buoy_px"][1]],
            "model_px_sat": an[:, pts["model_px"][0], pts["model_px"][1]],
            "outer_px_sat": an[:, pts["outer_px"][0], pts["outer_px"][1]],
        }
        # Το ΜΟΝΤΕΛΟ ως προγνώστης: ανωμαλία του thetao r04c07 με τη ΔΙΚΗ του κλιματολογία
        # (ίδιο παράθυρο/έτη), αλλιώς θα του χρεώναμε το σταθερό skin/bulk offset ως σφάλμα.
        m = model.reindex(time)
        cand["model_cell_thetao"] = anomalies(m.values.astype(np.float32)[:, None, None], time)[:, 0, 0]
        # ΚΟΙΝΕΣ ημέρες για όλους τους προγνώστες: αλλιώς η σημαδούρα κρίνεται σε 924 ημέρες και το
        # μοντέλο σε 1816, και η σύγκριση «ποιος βοηθάει περισσότερο» δεν σημαίνει τίποτα.
        common = np.isfinite(ai)
        for x in cand.values():
            common &= np.isfinite(x)
        for day_set, base in (("own_days", None), ("common_days", common)):
            for name, x in cand.items():
                ok = np.isfinite(x) & np.isfinite(ai) if base is None else base.copy()
                if ok.sum() < CORR_MIN_N:
                    continue
                xx, yy = x[ok], ai[ok]
                r = float(np.corrcoef(xx, yy)[0, 1])
                b, a0 = np.polyfit(xx, yy, 1)
                resid = yy - (a0 + b * xx)
                sd0 = float(yy.std(ddof=1))
                rows.append(dict(
                    product=prod, day_set=day_set, predictor=name, dist_km=dkm[name],
                    n=int(ok.sum()), r=r, r2=r ** 2, slope=float(b),
                    rmse_anom_pred=float(np.sqrt((resid ** 2).mean())),
                    rmse_no_skill=sd0,
                    skill_vs_climatology=float(1 - np.sqrt((resid ** 2).mean()) / sd0),
                    rmse_raw_1to1=float(np.sqrt(((yy - xx) ** 2).mean())),
                ))
    return pd.DataFrame(rows)


# ============================================================ πλάγιος έλεγχος με ΜΕΤΡΗΣΗ
def olth_check(sat: dict, model: pd.Series, pts: dict) -> pd.DataFrame:
    """ΟΛΘ (ΜΕΤΡΗΣΗ) στις ημέρες δειγματοληψίας, δίπλα στον δορυφόρο και στο μοντέλο.

    Γιατί χρειάζεται: ένα υγρό pixel 409 m από την ακτή μπορεί να «βλέπει» και στεριά — και η
    υπογραφή της μόλυνσης (ψυχρό τον χειμώνα, θερμό το καλοκαίρι) είναι Η ΙΔΙΑ με την υπογραφή
    ενός ρηχού κλειστού μυχού. Ο ΟΛΘ είναι η μόνη ανεξάρτητη ΜΕΤΡΗΣΗ που έχουμε στον μυχό.
    ΠΡΟΣΟΧΗ: άλλο σημείο (λιμενολεκάνη), άγνωστη ώρα δείγματος, 21 ημέρες — ενδεικτικό, όχι κριτής.
    """
    o = C.olth("temp_c", by_campaign=True)
    pos = pd.Series(np.arange(len(sat["time"])), index=sat["time"])
    mod = model.reindex(sat["time"]).values
    rows = []
    for _, r in o.iterrows():
        if r.time not in pos.index:
            continue
        k = int(pos[r.time])
        row = dict(time=r.time.date().isoformat(), olth_mean_4st=float(r.value), olth_n=int(r.n),
                   model_cell_thetao=float(mod[k]) if np.isfinite(mod[k]) else np.nan)
        for prod in ("L3S", "L4"):
            a = sat["sst"][prod]
            row[f"sat_{prod}_inner"] = float(a[k, pts["inner"][0], pts["inner"][1]])
            row[f"sat_{prod}_model_px"] = float(a[k, pts["model_px"][0], pts["model_px"][1]])
        rows.append(row)
    d = pd.DataFrame(rows)
    d["olth_minus_model_cell"] = d.olth_mean_4st - d.model_cell_thetao
    d["olth_minus_sat_L4_inner"] = d.olth_mean_4st - d.sat_L4_inner
    d["month"] = pd.to_datetime(d.time).dt.month
    return d


# ============================================================ σχήματα
def plot_difference(sat, model, st, pts):
    time = sat["time"]
    inner, mpx = pts["inner"], pts["model_px"]
    f, ax = plt.subplots(1, 3, figsize=(13, 3.9), constrained_layout=True)
    bins = np.arange(-3.0, 3.05, 0.1)
    for prod in ("L4", "L3S"):
        a = sat["sst"][prod]
        d = a[:, inner[0], inner[1]] - a[:, mpx[0], mpx[1]]
        d = d[np.isfinite(d)]
        ax[0].hist(d, bins=bins, density=True, histtype="stepfilled", alpha=0.35, color=COL[prod])
        ax[0].hist(d, bins=bins, density=True, histtype="step", lw=1.6, color=COL[prod],
                   label=f"{prod} (n={d.size}, MAD {np.abs(d).mean():.2f} °C)")
    ax[0].axvline(0, color=INK2, lw=0.8)
    ax[0].set_xlabel("μυχός − pixel r04c07 (°C, ίδιο προϊόν)")
    ax[0].set_ylabel("πυκνότητα")
    ax[0].set_title("Α. Ημερήσια χωρική διαφορά 2008–2026", loc="left", color=INK)
    ax[0].legend(fontsize=7.5)

    m = st[(st.pair == "inner_px−model_px") & st.scope.str.match(r"m\d\d$")]
    for prod in ("L4", "L3S"):
        s = m[m["product"] == prod].sort_values("scope")
        ax[1].plot(range(1, 13), s["mean"], "-o", ms=3.5, color=COL[prod], label=f"{prod} μέση")
        ax[1].fill_between(range(1, 13), s.p5, s.p95, color=COL[prod], alpha=0.13, lw=0)
    ax[1].axhline(0, color=INK2, lw=0.8)
    ax[1].set_xticks(range(1, 13), MONTHS_GR, fontsize=7.5)
    ax[1].set_ylabel("°C")
    ax[1].set_title("Β. Εποχικός κύκλος της διαφοράς (σκιά = p5–p95)", loc="left", color=INK)
    ax[1].legend(fontsize=7.5)

    for prod, ls in (("L3S", "-"), ("L4", "--")):
        a = sat["sst"][prod]
        for k, lbl, c in ((inner, "μυχός 409 m", "#2a78d6"), (mpx, "pixel r04c07", "#e34948")):
            s = pd.Series(a[:, k[0], k[1]], index=time).groupby(time.month).mean()
            ax[2].plot(range(1, 13), s.values, ls, color=c, lw=1.6 if prod == "L3S" else 1.0,
                       label=f"{lbl} · {prod}")
    ax[2].set_xticks(range(1, 13), MONTHS_GR, fontsize=7.5)
    ax[2].set_ylabel("SST (°C)")
    ax[2].set_title("Γ. Μηνιαίος μέσος στα δύο σημεία", loc="left", color=INK)
    ax[2].legend(fontsize=7, ncol=2)
    f.suptitle("ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ 1 km (skin): πόσο διαφέρει ο μυχός από το κελί του μοντέλου, "
               "με το ΙΔΙΟ προϊόν και στα δύο σημεία", fontsize=10, color=INK)
    f.savefig(fig("difference"), bbox_inches="tight")
    plt.close(f)


def plot_decorrelation(sat, deco, diag, pts):
    f, ax = plt.subplots(1, 2, figsize=(12.5, 4.4), constrained_layout=True,
                         gridspec_kw={"width_ratios": [1.15, 1]})
    for prod, col in (("l4", "L4"), ("l3s", "L3S")):
        d = deco.dropna(subset=[f"r_{prod}"])
        ax[0].scatter(d.dist_km, d[f"r_{prod}"], s=5, alpha=0.35, color=COL[col], lw=0)
        b = d.groupby(pd.cut(d.dist_km, np.arange(0, 62, 2)), observed=True)[f"r_{prod}"].mean().dropna()
        ax[0].plot([iv.mid for iv in b.index], b.values, "-", lw=2, color=COL[col],
                   label=f"{col} · μέσος ανά 2 km")
    ax[0].axhline(0.9, color=INK, lw=1.0, ls=":")
    x = diag.get("r_l3s_binned_cross_0.9_km")
    if np.isfinite(x):
        ax[0].axvline(x, color=COL["L3S"], lw=1.0, ls=":")
        ax[0].annotate(f"L3S: κάτω από 0,9 στα {x:.0f} km", (x, 0.755), fontsize=8,
                       color=COL["L3S"], xytext=(x + 1.2, 0.755))
    for k, lbl in ((pts["model_px"], "r04c07"), (pts["buoy_px"], "σημαδούρα ΠΚΜ")):
        row = deco[(deco.lat == sat["lat"][k[0]]) & (deco.lon == sat["lon"][k[1]])].iloc[0]
        ax[0].scatter([row.dist_km], [row.r_l3s], s=52, facecolor="none", edgecolor=INK, lw=1.3, zorder=5)
        ax[0].annotate(f"{lbl}\nr={row.r_l3s:.2f}", (row.dist_km, row.r_l3s), fontsize=7.5,
                       color=INK, xytext=(row.dist_km - 1.5, row.r_l3s - 0.075), ha="center")
    ax[0].set_xlabel("απόσταση από τον μυχό (km)")
    ax[0].set_ylabel("r ημερήσιας ανωμαλίας")
    ax[0].set_ylim(0.7, 1.005)
    ax[0].set_title("Α. Πόσο μακριά φτάνει η ομοιότητα", loc="left", color=INK)
    ax[0].legend(fontsize=7.5, loc="lower left")

    lat, lon, wet = sat["lat"], sat["lon"], sat["wet"]
    grid = np.full(wet.shape, np.nan)
    I = np.searchsorted(lat, deco.lat.values)
    J = np.searchsorted(lon, deco.lon.values)
    grid[I, J] = deco.r_l3s.values
    im = ax[1].pcolormesh(lon, lat, grid, cmap=SEQ, vmin=0.75, vmax=1.0, shading="nearest")
    ax[1].pcolormesh(lon, lat, np.where(wet, np.nan, 1.0), cmap=LinearSegmentedColormap.from_list("l", ["#dedcd6", "#dedcd6"]),
                     shading="nearest", zorder=0)
    for k, lbl, mk in ((pts["inner"], "μυχός", "*"), (pts["model_px"], "r04c07", "s"),
                       (pts["buoy_px"], "ΠΚΜ (ΕΚΤΙΜΗΣΗ)", "^")):
        ax[1].plot(lon[k[1]], lat[k[0]], mk, ms=9 if mk == "*" else 6, color=INK, mfc="w", mew=1.3, label=lbl)
    ax[1].set_aspect(1 / np.cos(np.radians(40.5)))
    ax[1].set_xlabel("°E"); ax[1].set_ylabel("°N")
    ax[1].set_title("Β. r με τον μυχό, L3S (γκρι = στεριά/mask)", loc="left", color=INK)
    ax[1].legend(fontsize=7.5, loc="upper left")
    ax[1].grid(False)
    f.colorbar(im, ax=ax[1], shrink=0.85, label="r")
    f.suptitle("Decorrelation length του εσωτερικού μυχού — πόσο κοντά πρέπει να είναι μια μέτρηση "
               "για να λέει κάτι για τη Νέα Παραλία", fontsize=10, color=INK)
    f.savefig(fig("decorrelation"), bbox_inches="tight")
    plt.close(f)


def plot_model_vs_satellite(sat, model, st, oc, pts):
    time = sat["time"]
    inner, mpx = pts["inner"], pts["model_px"]
    mod = model.reindex(time).values
    f, ax = plt.subplots(1, 3, figsize=(13, 3.9), constrained_layout=True)
    m = st[st.scope.str.match(r"m\d\d$") & (st["product"] == "L3S")]
    for pair, c, lbl in (("inner_px−model_px@paired", "#2a78d6", "ΧΩΡΙΚΟΣ: μυχός_sat − r04c07_sat"),
                         ("model_px−model_cell@paired", "#1baf7a", "ΜΕΘΟΔΟΥ: r04c07_sat − r04c07_μοντέλο"),
                         ("inner_px−model_cell@paired", "#e34948", "ΣΥΝΟΛΟ: μυχός_sat − r04c07_μοντέλο")):
        s = m[m.pair == pair].sort_values("scope")
        ax[0].plot(range(1, 13), s["mean"], "-o", ms=3.5, color=c, label=lbl)
    ax[0].axhline(0, color=INK2, lw=0.8)
    ax[0].set_xticks(range(1, 13), MONTHS_GR, fontsize=7.5)
    ax[0].set_ylabel("°C")
    ax[0].set_title("Α. Αποσύνθεση της διαφοράς (L3S)", loc="left", color=INK)
    ax[0].legend(fontsize=7)

    # Β. Πόσο σβήνει η ΑΝΑΛΥΣΗ τον μυχό: το ίδιο μέγεθος, τρεις τρόποι μέτρησης.
    w = 0.27
    for off, (pair, prod, c, lbl) in enumerate((
            ("inner_px−model_px", "L3S", COL["L3S"], "L3S ΠΑΡΑΤΗΡΗΣΗ (ξάστερες ημέρες)"),
            ("inner_px−model_px@L4_on_L3S_days", "L4", "#f0a58a", "L4 ΑΝΑΛΥΣΗ, ίδιες ημέρες"),
            ("inner_px−model_px", "L4", COL["L4"], "L4 ΑΝΑΛΥΣΗ, όλες οι ημέρες"))):
        s = st[(st.pair == pair) & (st["product"] == prod) & st.scope.str.match(r"m\d\d$")].sort_values("scope")
        ax[1].bar(np.arange(1, 13) + (off - 1) * w, s.mad.values, width=w, color=c, label=lbl)
    ax[1].set_xticks(range(1, 13), MONTHS_GR, fontsize=7.5)
    ax[1].set_ylabel("μέση απόλυτη διαφορά (°C)")
    ax[1].set_title("Β. Πόσο σβήνει ο μυχός στην ανάλυση", loc="left", color=INK)
    ax[1].legend(fontsize=7)

    ax[2].plot([8, 30], [8, 30], color=INK2, lw=0.8, ls="--")
    ax[2].scatter(oc.model_cell_thetao, oc.olth_mean_4st, s=34, color="#e34948", label="ΜΟΝΤΕΛΟ r04c07")
    ax[2].scatter(oc.sat_L4_inner, oc.olth_mean_4st, s=34, color="#2a78d6", label="ΔΟΡΥΦΟΡΟΣ L4 μυχός")
    ax[2].set_xlabel("εκτίμηση (°C)"); ax[2].set_ylabel("ΟΛΘ, μέσος 4 σταθμών (°C)")
    ax[2].set_title(f"Γ. ΜΕΤΡΗΣΗ ΟΛΘ ({len(oc)} ημέρες): MAD μοντέλου "
                    f"{oc.olth_minus_model_cell.abs().mean():.2f} vs δορυφόρου "
                    f"{oc.olth_minus_sat_L4_inner.abs().mean():.2f} °C", loc="left", color=INK, fontsize=8.5)
    ax[2].legend(fontsize=7.5)
    f.suptitle("Απέναντι στο ΜΟΝΤΕΛΟ: πόσο από τη διαφορά είναι απόσταση, πόσο μέθοδος — και πόσο "
               "σβήνει η παρεμβολή", fontsize=10, color=INK)
    f.savefig(fig("model_vs_satellite"), bbox_inches="tight")
    plt.close(f)


# ============================================================ main
def main() -> None:
    sat = load_sat()
    model = load_model()
    inner3 = nearest_wet(sat, *C.TARGETS["inner"], k=3)
    mrow = C.CELLS["inner_nearest"]           # το κελί r04c07 του μοντέλου (κέντρο)
    pts = dict(
        inner=inner3[0], inner3=inner3,
        model_px=nearest_wet(sat, mrow["lat"], mrow["lon"])[0],
        buoy_px=nearest_wet(sat, *C.TARGETS["buoy"])[0],
        outer_px=nearest_wet(sat, C.CELLS["outer"]["lat"], C.CELLS["outer"]["lon"])[0],
    )
    # Όλα τα υγρά δορυφορικά pixel μέσα στο αποτύπωμα 4,2 km του r04c07.
    half = C.STEP / 2
    foot = [(i, j) for i in range(len(sat["lat"])) for j in range(len(sat["lon"]))
            if sat["wet"][i, j] and abs(sat["lat"][i] - mrow["lat"]) <= half and abs(sat["lon"][j] - mrow["lon"]) <= half]
    pts["model_footprint"] = foot

    print("== S3 · γεωμετρία ==")
    print(f"  μυχός (στόχος {C.TARGETS['inner'][0]} N / {C.TARGETS['inner'][1]} E) → pixel {px_label(sat, pts['inner'])}, "
          f"{C.dist_km(sat['lat'][pts['inner'][0]], sat['lon'][pts['inner'][1]], *C.TARGETS['inner']):.3f} km")
    print(f"  κελί μοντέλου {MODEL_CELL} ({mrow['lat']:.4f} N / {mrow['lon']:.4f} E), {mrow['dist_km']:.1f} km από τον μυχό "
          f"→ δορυφορικό pixel {px_label(sat, pts['model_px'])} ({len(foot)} υγρά pixel στο αποτύπωμα 4,2 km)")
    print(f"  σημαδούρα ΠΚΜ (ΕΚΤΙΜΗΣΗ θέσης) → pixel {px_label(sat, pts['buoy_px'])}, "
          f"{C.dist_km(sat['lat'][pts['buoy_px'][0]], sat['lon'][pts['buoy_px'][1]], *C.TARGETS['buoy']):.2f} km από τη δηλωμένη θέση, "
          f"{C.dist_km(sat['lat'][pts['buoy_px'][0]], sat['lon'][pts['buoy_px'][1]], sat['lat'][pts['inner'][0]], sat['lon'][pts['inner'][1]]):.1f} km από τον μυχό")
    print(f"  υγρά pixel στο bbox: {int(sat['wet'].sum())} από {sat['wet'].size} · διαθεσιμότητα L3S στον μυχό: "
          f"{np.isfinite(sat['sst']['L3S'][:, pts['inner'][0], pts['inner'][1]]).sum()}/{len(sat['time'])} ημέρες, "
          f"στο r04c07: {np.isfinite(sat['sst']['L3S'][:, pts['model_px'][0], pts['model_px'][1]]).sum()}")
    ql = sat["qlev"][np.isfinite(sat["qlev"])]
    print(f"  quality_level του L3S στο download: {sorted({int(v) for v in np.unique(ql)})} "
          f"(μόνο μία στάθμη → δεν υπάρχει φίλτρο ποιότητας να επιβληθεί)")

    st, ex = q1q2(sat, model, pts)
    deco, diag = q3(sat, pts)
    skill = q4(sat, model, pts, deco)
    oc = olth_check(sat, model, pts)

    st.round(4).to_csv(out("representativeness"), index=False)
    deco.round(4).to_csv(out("decorrelation"), index=False)
    ex.round(3).to_csv(out("extremes"), index=False)
    skill.round(4).to_csv(out("skill"), index=False)
    oc.round(3).to_csv(out("olth_check"), index=False)
    pd.DataFrame(sorted(diag.items()), columns=["metric", "value"]).round(4).to_csv(out("diagnostics"), index=False)

    plot_difference(sat, model, st, pts)
    plot_decorrelation(sat, deco, diag, pts)
    plot_model_vs_satellite(sat, model, st, oc, pts)

    # ------------------------------------------------------------------ εκτύπωση
    def row(pair, prod, scope="all"):
        return st[(st.pair == pair) & (st["product"] == prod) & (st.scope == scope)].iloc[0]

    print("\n== Q1 · ΧΩΡΙΚΗ διαφορά, ΙΔΙΟ προϊόν: μυχός − pixel r04c07 (2008-01-01 → 2026-08-31) ==")
    cols = ["product", "scope", "n", "mean", "median", "mad", "rmse", "p5", "p95", "min", "max", "mad_ci_lo", "mad_ci_hi"]
    print(st[(st.pair == "inner_px−model_px") & st.scope.isin(["all", "month_balanced"])][cols].round(3).to_string(index=False))
    print("  εποχικά (mean °C · n ημερών):")
    for prod in ("L3S", "L4"):
        s = st[(st.pair == "inner_px−model_px") & (st["product"] == prod)
               & st.scope.str.match(r"m\d\d$")].sort_values("scope")
        print(f"    {prod:8s} " + " ".join(f"{MONTHS_GR[i]} {v:+.2f}" for i, v in enumerate(s["mean"])))
        print(f"    {'':8s} " + " ".join(f"{MONTHS_GR[i]}·{int(v):4d}" for i, v in enumerate(s["n"])))
        print(f"    {'':8s} JJA {row('inner_px−model_px', prod, 'JJA')['mean']:+.2f} · "
              f"DJF {row('inner_px−model_px', prod, 'DJF')['mean']:+.2f}")
    print("  ανθεκτικότητα (μέσος 3 pixel μυχού − μέσος 25 pixel του αποτυπώματος 4,2 km):")
    print(st[(st.pair == "inner3_mean−model_footprint_mean") & (st.scope == "all")][cols[:8]].round(3).to_string(index=False))

    print("\n== Q2 · Απέναντι στο ΜΟΝΤΕΛΟ, αποσύνθεση στις ΙΔΙΕΣ ημέρες (@paired) ==")
    for prod in ("L3S", "L4"):
        tot, sp, me = (row("inner_px−model_cell@paired", prod), row("inner_px−model_px@paired", prod),
                       row("model_px−model_cell@paired", prod))
        print(f"  {prod}: ΣΥΝΟΛΟ mean {tot['mean']:+.3f} MAD {tot.mad:.3f} RMSE {tot.rmse:.3f} (n={int(tot.n)})")
        print(f"        = ΧΩΡΙΚΟΣ mean {sp['mean']:+.3f} MAD {sp.mad:.3f} + ΜΕΘΟΔΟΥ mean {me['mean']:+.3f} MAD {me.mad:.3f}"
              f"   [έλεγχος αθροίσματος μέσων: {sp['mean'] + me['mean']:+.3f}]")
        b = row("inner_px−model_cell@paired", prod, "month_balanced")
        print(f"        εποχικά ισοσταθμισμένο ΣΥΝΟΛΟ: mean {b['mean']:+.3f} MAD {b.mad:.3f}")
        if np.isfinite(tot.get("mad_ci_lo", np.nan)):
            print(f"        95 % CI του MAD (moving-block bootstrap 30 ημ.): {tot.mad_ci_lo:.3f} – {tot.mad_ci_hi:.3f}")
    print("\n  Δειγματοληψία ξαστεριάς — L4 (όλες οι ημέρες) vs L4 μόνο στις ημέρες που υπάρχει L3S:")
    for scope, lab in [("all", "όλο"), ("m01", "Ιαν"), ("m07", "Ιουλ"), ("m12", "Δεκ")]:
        x = row("inner_px−model_px", "L4", scope)
        y = st[(st.pair == "inner_px−model_px@L4_on_L3S_days") & (st.scope == scope)].iloc[0]
        print(f"    {lab:5s} όλες: mean {x['mean']:+.3f} MAD {x.mad:.3f} (n={int(x.n)}) · "
              f"ξάστερες: mean {y['mean']:+.3f} MAD {y.mad:.3f} (n={int(y.n)})")
    print("  ΠΡΟΣΟΧΗ: ο όρος ΜΕΘΟΔΟΥ (ίδιο σημείο) μπλέκει skin (~10 µm) vs 1 m ΚΑΙ σφάλμα του μοντέλου —")
    print("  δεν διαχωρίζονται χωρίς in-situ. Το ΣΥΝΟΛΟ είναι αυτό που κάνει σήμερα το site.")

    print("\n== Q3 · Decorrelation ==")
    for k in sorted(diag):
        print(f"  {k:38s} {diag[k]:.3f}")
    b = deco.dropna(subset=["r_l3s"]).groupby(pd.cut(deco.dropna(subset=["r_l3s"]).dist_km, [0, 2, 5, 10, 15, 20, 25, 30, 40, 60]), observed=True)
    print(b[["r_l3s", "r_l4", "r_l3s_local"]].mean().round(3).to_string())

    print("\n== Q4 · Δεξιότητα προγνωστών για την ανωμαλία του μυχού ==")
    print(skill.round(3).to_string(index=False))

    print("\n== πλάγιος έλεγχος ΜΕΤΡΗΣΗΣ (ΟΛΘ) ==")
    print(oc.round(2).to_string(index=False))
    warm = oc[oc.month.isin([4, 5, 6, 7])]
    cold = oc[oc.month.isin([10, 11, 12])]
    print(f"  ΟΛΘ − ΜΟΝΤΕΛΟ: Απρ–Ιουλ {warm.olth_minus_model_cell.mean():+.2f} °C (n={len(warm)}) · "
          f"Οκτ–Δεκ {cold.olth_minus_model_cell.mean():+.2f} °C (n={len(cold)})")
    print(f"  MAD ΟΛΘ−μοντέλο {oc.olth_minus_model_cell.abs().mean():.2f} °C vs MAD ΟΛΘ−δορυφόρος(L4, μυχός) "
          f"{oc.olth_minus_sat_L4_inner.abs().mean():.2f} °C")

    print("\nΑρχεία:")
    for p in sorted(list(C.OUT_DIR.glob(f"{PREFIX}_*.csv")) + list(C.FIG_DIR.glob(f"{PREFIX}_*.png"))):
        print(f"  {p.relative_to(C.ROOT)}  ({p.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
