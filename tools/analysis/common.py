"""
common.py — κοινός loader για όλες τις αναλύσεις στο tools/analysis/.

Γιατί υπάρχει: κάθε ανάλυση θέλει τα ίδια πράγματα (τα CSV του Copernicus σε tidy μορφή,
τα 37 «υγρά» κελιά με σταθερά ονόματα, τη μηνιαία κλιματολογία, τις καθαρές τιμές ΟΛΘ).
Αν το ξαναγράφει το κάθε script, τα αποτελέσματα δεν συγκρίνονται μεταξύ τους.

ΠΡΟΣΟΧΗ (αρχή A2, docs/80): το Copernicus είναι ΜΟΝΤΕΛΟ (reanalysis), όχι μέτρηση. Ό,τι
«μοτίβο» βγαίνει από εδώ είναι μοτίβο του μοντέλου — prior/υπόθεση για τον πραγματικό
κόλπο, που επαληθεύεται μόνο εκεί που υπάρχουν ΟΛΘ ή (αργότερα) δεδομένα σημαδούρας.

Χρήση:
    import sys; sys.path.insert(0, "tools/analysis"); import common
    d = common.load("thetao")            # tidy: time, lat, lon, cell_id, thetao
    c = common.CELLS["inner_nearest"]    # {'lat':..,'lon':..,'cell_id':..,...}
    clim = common.seasonal_climatology(d, "thetao")
    a = common.anomaly(d, "thetao")      # + thetao_anom, thetao_z
    y = common.yearly(d, "thetao")
    o = common.olth("do_mg_l")           # καθαρή σειρά ΟΛΘ (χωρίς censored/suspect)
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------- paths
ROOT = Path(__file__).resolve().parents[2]
EXT = ROOT / "data" / "external" / "copernicus"          # read-only
CURATED = ROOT / "data" / "curated" / "observations.csv"  # read-only
CLIM_JSON = ROOT / "data" / "derived" / "climatology.json"
CACHE = ROOT / "data" / "derived" / "cache"               # parquet, gitignored
FIG_DIR = ROOT / "docs" / "assets" / "patterns"           # PNG των αναλύσεων
OUT_DIR = ROOT / "data" / "derived" / "patterns"          # CSV summaries των αναλύσεων
for _d in (CACHE, FIG_DIR, OUT_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# Κείμενο που ΠΡΕΠΕΙ να συνοδεύει κάθε εύρημα (αντιγραφή αυτούσιο).
CAVEAT = (
    "ΠΡΟΣΟΧΗ: το Copernicus MEDSEA είναι reanalysis (ΜΟΝΤΕΛΟ 4,2 km), όχι μέτρηση "
    "(docs/80, αρχή A2). Τα μοτίβα εδώ είναι μοτίβα του μοντέλου — prior/υπόθεση για τον "
    "πραγματικό κόλπο, που επαληθεύεται μόνο εκεί που υπάρχουν δεδομένα ΟΛΘ ή σημαδούρας. "
    "Ο εσωτερικός μυχός (40,616 N) είναι mask στεριάς· το κοντινότερο υγρό κελί (40,479 N, 22,792 E) "
    "απέχει ~19,5 km ΝΔ. Η θέση της σημαδούρας (40,33 N, 22,62 E) είναι ΕΚΤΙΜΗΣΗ από χάρτη."
)

# --------------------------------------------------------------------------- files
# Ποιο αρχείο περιέχει ποια μεταβλητή. Τα δύο climatology αρχεία είναι μηνιαία (12 γραμμές/κελί),
# όλα τα άλλα ημερήσια. Το waterflux ΔΕΝ έχει στήλη depth (2D πεδίο επιφάνειας) και τελειώνει
# 2025-07-31 (ένα έτος νωρίτερα) — γι' αυτό έχει λιγότερες γραμμές, όχι επειδή αλλάζει το grid.
FILES: dict[str, list[str]] = {
    "temperature": ["thetao"],
    "salinity": ["so"],
    "oxygen": ["o2"],
    "ph": ["ph"],
    "chlorophyll": ["chl", "phyc"],
    "nutrients": ["no3", "po4", "nh4"],
    "mixedlayer": ["mlotst"],
    # `friver`: ΕΠΟΧΙΚΟ ΠΛΑΙΣΙΟ ΜΟΝΤΕΛΟΥ — ΟΧΙ παρατηρούμενη παροχή. Ανακατασκευάζεται από τη δική του
    # κλιματολογία ημέρας-του-έτους με R² = 0,99990· τα «γεγονότα» είναι 15–17 Απριλίου κάθε
    # έτους. Ως δυναμικός predictor ισοδυναμεί με dummy μήνα (`24` §2.92).
    "waterflux": ["friver", "pr", "evs"],
    "climatology-phy": ["thetao_avg", "thetao_std", "so_avg", "so_std", "mlotst_avg", "mlotst_std"],
    "climatology-bgc": ["chl_avg", "chl_std", "no3_avg", "no3_std", "o2_avg", "o2_std"],
}
VAR2FILE: dict[str, str] = {v: f for f, vs in FILES.items() for v in vs}
DAILY = [f for f in FILES if not f.startswith("climatology")]

UNITS = {
    "thetao": "°C", "so": "PSU", "o2": "mmol/m³", "ph": "", "chl": "mg/m³", "phyc": "mmol/m³",
    "no3": "mmol/m³", "po4": "mmol/m³", "nh4": "mmol/m³", "mlotst": "m",
    "friver": "kg/m²/s", "pr": "kg/m²/s", "evs": "kg/m²/s",
}
DEPTH_M = 1.0182366  # το μόνο επίπεδο βάθους που κατέβηκε (docs/70 §7.2)

# Grid MEDSEA 1/24°: αρχή του bbox (νοτιοδυτικό κελί) και βήμα. Το cell_id είναι "r{i}c{j}" με
# i = γραμμή από νότο, j = στήλη από δύση — σταθερό σε όλα τα αρχεία, αντί για float keys.
LAT0, LON0, STEP = 40.3125, 22.5, 1.0 / 24.0

# Στόχοι ενδιαφέροντος (lat, lon). Η σημαδούρα είναι ΕΚΤΙΜΗΣΗ από χάρτη — να αναφέρεται έτσι.
TARGETS = {
    "inner": (40.616, 22.936),   # Νέα Παραλία / εσωτερικός μυχός (mask στεριάς στο μοντέλο)
    "buoy": (40.33, 22.62),      # σημαδούρα Περιφέρειας ανοιχτά Μακρύγιαλου — ΕΚΤΙΜΗΣΗ
}


# --------------------------------------------------------------------------- τυχαιότητα
# Ένας RNG ανά ΥΠΟΛΟΓΙΣΜΟ, με seed από το ΟΝΟΜΑ του — όχι ένας κοινός RNG που τον μοιράζονται
# όλοι με τη σειρά. Με κοινό RNG, το να προσθέσεις ένα permutation test κάπου στη μέση μετακινεί
# όλα τα επόμενα νούμερα (τα MDT άλλαξαν έτσι στο 3ο σημαντικό ψηφίο στον έλεγχο 2026-09-07):
# τα αποτελέσματα εξαρτιόνταν από τη ΣΕΙΡΑ των κλήσεων, όχι μόνο από τα δεδομένα.
#
# blake2b και όχι hash(): το built-in hash() των strings έχει διαφορετικό salt σε κάθε process,
# άρα θα έδινε άλλο seed σε κάθε τρέξιμο. Το seed είναι [BASE_SEED, digest] — αλλάζοντας το
# BASE_SEED αλλάζει ΟΛΟΣ ο κόσμος (χρήσιμο για sensitivity), αλλάζοντας το όνομα μόνο ένας.
BASE_SEED = 20260907


def rng(*key) -> np.random.Generator:
    """Ντετερμινιστικός Generator για τον υπολογισμό που ονομάζει το `key`.

    Η ίδια κλήση δίνει τους ίδιους αριθμούς ανεξάρτητα από το πού και πότε γίνεται μέσα στο
    script. Το `key` πρέπει να ταυτοποιεί τον υπολογισμό (π.χ. `C.rng("mdt", "campaign_mean",
    "temp_c")`), όχι τη σειρά του.
    """
    if not key:
        raise ValueError("rng() χωρίς όνομα: κάθε υπολογισμός δηλώνει ποιος είναι")
    name = "|".join(str(k) for k in key)
    digest = hashlib.blake2b(name.encode("utf-8"), digest_size=16).digest()
    return np.random.default_rng([BASE_SEED, int.from_bytes(digest, "big")])


def perm_p_from_counts(b: int, B: int) -> float:
    """Η ίδια διόρθωση, όταν ο υπολογισμός έχει ήδη μετρήσει b υπερβάσεις σε B αναδιατάξεις.

    Υπάρχει ξεχωριστά ώστε ο καλών να μη χρειάζεται να κατασκευάσει ψεύτικο πίνακα μηδενικής
    κατανομής μόνο και μόνο για να περάσει από το `perm_p`. Ένα τέτοιο τέχνασμα δουλεύει και
    είναι ακριβώς το είδος της εξυπνάδας που γίνεται σφάλμα σε έξι μήνες.
    """
    if B <= 0:
        raise ValueError("perm_p_from_counts: B πρέπει να είναι θετικό")
    if not 0 <= b <= B:
        raise ValueError(f"perm_p_from_counts: b={b} εκτός [0, {B}]")
    return (b + 1) / (B + 1)


def perm_p(null, observed, *, two_sided: bool = False) -> float:
    """p-τιμή permutation test με τη διόρθωση πεπερασμένου δείγματος **(b + 1) / (B + 1)**.

    ΓΙΑΤΙ Η ΔΙΟΡΘΩΣΗ ΕΙΝΑΙ ΥΠΟΧΡΕΩΤΙΚΗ ΚΑΙ ΟΧΙ ΚΑΛΛΩΠΙΣΜΟΣ. Ο ωμός λόγος `b / B` μπορεί να
    δώσει **p = 0**, που είναι αδύνατο: το permutation test **δεν μπορεί** να αποκλείσει τη
    μηδενική υπόθεση με βεβαιότητα από πεπερασμένο δείγμα αναδιατάξεων. Με B = 400 και b = 0
    η σωστή δήλωση είναι **p = 1/401 ≈ 0,0025**, δηλαδή «κάτω από το όριο ανάλυσης του τεστ» —
    όχι «μηδέν». Η διόρθωση (Phipson & Smyth 2010) κρατά το τεστ **έγκυρο** (το ποσοστό
    σφάλματος τύπου I δεν ξεπερνά το α)· χωρίς αυτήν, δεν είναι.

    ΚΑΙ ΤΟ ΟΡΙΟ ΑΝΑΛΥΣΗΣ ΔΕΝ ΚΑΤΕΒΑΙΝΕΙ ΜΕ ΠΕΡΙΣΣΟΤΕΡΕΣ ΑΝΑΔΙΑΤΑΞΕΙΣ «ΓΙΑ ΝΑ ΦΑΙΝΕΤΑΙ
    ΜΙΚΡΟΤΕΡΟ». Το B αυξάνεται μόνο αν υπάρχει μεθοδολογικός λόγος — π.χ. αν το κατώφλι
    απόφασης βρίσκεται κάτω από το 1/(B+1).

    `two_sided=True` συγκρίνει απόλυτες τιμές (H0 συμμετρική· έτσι δουλεύει το
    `seasonal_kendall`). Ο προεπιλεγμένος μονόπλευρος έλεγχος είναι ο σωστός όταν το
    στατιστικό είναι **μέγιστο** από πολλές δοκιμές: μόνο το «μεγαλύτερο» είναι ένδειξη.
    """
    null = np.asarray(null, dtype=float)
    B = int(np.isfinite(null).sum())
    if B == 0:
        raise ValueError("perm_p: κενή μηδενική κατανομή")
    if two_sided:
        b = int((np.abs(null) >= abs(float(observed))).sum())
    else:
        b = int((null >= float(observed)).sum())
    return perm_p_from_counts(b, B)


# --------------------------------------------------------------------------- helpers
def cell_id_of(lat, lon) -> pd.Series | str:
    """Σταθερό αναγνωριστικό κελιού από συντεταγμένες (δουλεύει και σε Series)."""
    i = np.rint((np.asarray(lat) - LAT0) / STEP).astype(int)
    j = np.rint((np.asarray(lon) - LON0) / STEP).astype(int)
    ids = np.char.add(np.char.add("r", np.char.zfill(i.astype(str), 2)),
                      np.char.add("c", np.char.zfill(j.astype(str), 2)))
    return pd.Series(ids, index=getattr(lat, "index", None)) if isinstance(lat, pd.Series) else str(ids)


def dist_km(lat1, lon1, lat2, lon2):
    """Haversine σε km — αρκετό για αποστάσεις λίγων δεκάδων km."""
    r = 6371.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi, dlmb = p2 - p1, np.radians(lon2) - np.radians(lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dlmb / 2) ** 2
    return 2 * r * np.arcsin(np.sqrt(a))


# --------------------------------------------------------------------------- loading
def sat_csv(folder: str) -> Path:
    """Το αρχείο ενός δορυφορικού SST: `.csv.zst` όπου υπάρχει, αλλιώς `.csv`.

    Τα δύο παλιά προϊόντα 1 km φυλάσσονται συμπιεσμένα από 2026-12-26 (2,24 GB → 171 MB, ίδιο sha256 μετά την αποσυμπίεση).
    Αποσύρονται 2027-01-12 και δεν ξανακατεβαίνουν. Το REP μένει `.csv`, όπως το γράφει το fetch_sst_satellite.py."""
    plain = EXT / folder / f"{folder}.csv"
    packed = plain.with_name(plain.name + ".zst")
    return packed if packed.exists() else plain


def open_csv(path: Path):
    """Binary stream για το pandas, που δεν ανοίγει `.zst` χωρίς το πακέτο `zstandard`. Το pyarrow το ανοίγει μόνο του."""
    if path.suffix == ".zst":
        from compression import zstd          # standard library, Python 3.14
        return zstd.open(path, "rb")
    return path.open("rb")


def _load_file(name: str) -> pd.DataFrame:
    """Διαβάζει ένα CSV μία φορά και το κρατάει ως parquet στο CACHE. Επιστρέφει ΟΛΑ τα κελιά
    (και τα στεριανά, με NaN) — το φιλτράρισμα γίνεται στο load()."""
    if name not in FILES:
        raise KeyError(f"άγνωστο αρχείο {name!r}· διαθέσιμα: {list(FILES)}")
    pq = CACHE / f"{name}.parquet"
    csv = EXT / name / f"{name}.csv"
    # ΑΚΥΡΩΣΗ CACHE (2026-09-11, `24` §2.41). Εδώ υπήρχε σκέτο `if pq.exists(): return …` —
    # **καμία** σύγκριση με την πηγή. Το `data/derived/cache/` είναι gitignored, άρα δεν
    # καθαρίζεται από κανένα `git clean` της κανονικής ροής και ζει τοπικά για πάντα. Σενάριο:
    # ξανατρέχει το `fetch_*` για να επεκταθεί η σειρά· κάθε `a*/s*` συνεχίζει να διαβάζει τα
    # ΠΑΛΙΑ δεδομένα και γράφει «ενημερωμένα» CSV στο `data/derived/patterns/` — που ΕΙΝΑΙ στο
    # git. Καμία διαφορά, καμία προειδοποίηση, λάθος αριθμοί σε οθόνη.
    if pq.exists() and csv.exists() and pq.stat().st_mtime >= csv.stat().st_mtime:
        return pd.read_parquet(pq)
    if pq.exists() and csv.exists():
        print(f"  cache stale για {name}: το CSV είναι νεότερο — ξαναχτίζεται", flush=True)
    df = pd.read_csv(csv, parse_dates=["time"])
    if "depth" in df.columns:
        # Ένα μόνο επίπεδο· το κρατάμε ως σταθερά (DEPTH_M) και όχι ως στήλη.
        depths = df["depth"].dropna().unique()
        if len(depths) != 1 or abs(depths[0] - DEPTH_M) > 1e-4:
            raise ValueError(f"{name}: απρόσμενα επίπεδα βάθους {depths}")
        df = df.drop(columns="depth")
    df = df.rename(columns={"latitude": "lat", "longitude": "lon"})
    df["cell_id"] = cell_id_of(df["lat"], df["lon"])
    cols = ["time", "lat", "lon", "cell_id"] + FILES[name]
    df = df[cols].sort_values(["cell_id", "time"]).reset_index(drop=True)
    df.to_parquet(pq, index=False)
    return df


def load(var: str, *, dropna: bool = True) -> pd.DataFrame:
    """Tidy DataFrame [time, lat, lon, cell_id, <var>]. Με dropna=True (default) μένουν μόνο
    οι γραμμές με τιμή — δηλαδή τα υγρά κελιά· τα στεριανά είναι εξ ολοκλήρου NaN."""
    if var not in VAR2FILE:
        raise KeyError(f"άγνωστη μεταβλητή {var!r}· διαθέσιμες: {list(VAR2FILE)}")
    df = _load_file(VAR2FILE[var])[["time", "lat", "lon", "cell_id", var]]
    if dropna:
        df = df.dropna(subset=[var])
    return df.reset_index(drop=True)


def cells() -> pd.DataFrame:
    """Τα υγρά κελιά (όσα έχουν έστω μία τιμή thetao): cell_id, lat, lon, i, j."""
    pq = CACHE / "cells.parquet"
    if pq.exists():
        return pd.read_parquet(pq)
    t = load("thetao")
    c = t.groupby("cell_id", as_index=False).agg(lat=("lat", "first"), lon=("lon", "first"))
    c["i"] = np.rint((c.lat - LAT0) / STEP).astype(int)
    c["j"] = np.rint((c.lon - LON0) / STEP).astype(int)
    c = c.sort_values(["i", "j"]).reset_index(drop=True)
    c.to_parquet(pq, index=False)
    return c


def nearest_cell(lat: float, lon: float) -> dict:
    """Κοντινότερο υγρό κελί σε (lat, lon), με την απόσταση σε km."""
    c = cells()
    d = dist_km(c.lat.values, c.lon.values, lat, lon)
    k = int(np.argmin(d))
    return dict(cell_id=c.cell_id[k], lat=float(c.lat[k]), lon=float(c.lon[k]), dist_km=float(d[k]))


def climatology_json() -> dict:
    """Το baseline του app (ένα κελί, 40,479 N)."""
    return json.loads(CLIM_JSON.read_text())


def _clim_cell() -> dict:
    """Ποιο κελί είναι το climatology.json; Το αρχείο κρατάει μόνο lat (40,479 N). Έλεγχος
    (profile.py, 2026-09-05): οι 12 τιμές thetao_avg ταιριάζουν με τον ΜΕΣΟ ΟΡΟ των 4 υγρών κελιών
    της γραμμής 40,479 N (max διαφορά 0,0004 = στρογγυλοποίηση), όχι με ένα κελί (καλύτερο
    μεμονωμένο: 0,15 °C). Άρα το baseline του app είναι γραμμή 4 κελιών (lon 22,667–22,792 E).
    Επιστρέφουμε και τα 4 ids· ως αντιπροσωπευτικό cell_id το καλύτερο μεμονωμένο ταίριασμα
    (ΟΧΙ το r04c05 — εκεί το μοντέλο ρίχνει ΟΛΗ την απορροή των ποταμών, friver > 0 μόνο εκεί)."""
    cj = climatology_json()
    target = np.asarray(cj["vars"]["thetao"]["avg"])
    cp = _load_file("climatology-phy")
    cp = cp[np.isclose(cp.lat, cj["cell_lat"], atol=STEP / 2)].dropna(subset=["thetao_avg"])
    piv = cp.pivot_table(index=cp.time.dt.month, columns="cell_id", values="thetao_avg").sort_index()
    ids = list(piv.columns)
    row_err = float(np.abs(piv.mean(axis=1).values - target).max())
    single = {cid: float(np.abs(piv[cid].values - target).max()) for cid in ids}
    if row_err > 0.01:
        raise RuntimeError(f"το climatology.json δεν ταιριάζει με τη γραμμή {cj['cell_lat']} N (err {row_err})")
    lons = cp.groupby("cell_id").lon.first()
    rep = min(single, key=single.get)
    return dict(cell_id=rep, cell_ids=ids, lat=float(cj["cell_lat"]), lon=float(lons[rep]),
                lon_range=(float(lons[ids].min()), float(lons[ids].max())),
                row_mean_err=row_err, best_single=(rep, single[rep]))


def _named_cells() -> dict:
    c = cells()
    inner = nearest_cell(*TARGETS["inner"])
    buoy = nearest_cell(*TARGETS["buoy"])
    clim = _clim_cell()
    # «Έξω» κελί: νοτιότερη γραμμή του bbox (όχι το στόμιο του κόλπου — ο κόλπος συνεχίζει νότια),
    # και σε αυτήν το κελί πάνω στον άξονα (κοντινότερο στο μέσο lon της γραμμής), μακριά από
    # τις δύο ακτές. Το νοτιοδυτικό άκρο θα συνέπιπτε με το κελί της σημαδούρας.
    south = c[c.i == c.i.min()].copy()
    o = south.iloc[int(np.argmin(np.abs(south.lon.values - south.lon.mean())))]
    return {
        "inner_nearest": {**inner, "target": TARGETS["inner"], "estimate": False,
                          "note": "κοντινότερο υγρό κελί στη Νέα Παραλία (ο μυχός είναι mask στεριάς)"},
        "buoy_nearest": {**buoy, "target": TARGETS["buoy"], "estimate": True,
                         "note": "η θέση της σημαδούρας είναι ΕΚΤΙΜΗΣΗ από χάρτη (Μακρύγιαλος), όχι επίσημη"},
        "clim_cell": {**clim, "estimate": False,
                      "note": "climatology.json = μέσος όρος 4 κελιών στα 40,479 N· cell_id = αντιπροσωπευτικό, "
                              "cell_ids = όλη η γραμμή (χρησιμοποίησε at(df,'clim_cell'))"},
        "outer": {"cell_id": o.cell_id, "lat": float(o.lat), "lon": float(o.lon),
                  "dist_km": float(dist_km(o.lat, o.lon, *TARGETS["inner"])), "target": TARGETS["inner"],
                  "estimate": False,
                  "note": "νοτιότερη γραμμή του bbox, κελί στον άξονα του κόλπου — «ανοιχτό» νερό (όριο bbox, όχι στόμιο)"},
    }


# Υπολογίζεται στην ΠΡΩΤΗ χρήση του `CELLS` (φθηνό μετά το πρώτο cache). Το buoy_nearest είναι ΕΚΤΙΜΗΣΗ.
# Αν λείπει το data/external/ (εκτός git), η πρώτη χρήση σκάει με μήνυμα που λέει τι λείπει και πώς
# έρχεται, αντί για γυμνό FileNotFoundError μέσα από το pandas (audit «stranger» 2026-09-07, S-02).
# ΟΧΙ ΣΤΟ IMPORT (2026-11-02): ως τότε υπολογιζόταν στο import, οπότε έπεφτε ΚΑΘΕ script που έκανε
# `import common` — και όσα θέλουν μόνο το `TARGETS` (CAMS, το EFAS μέσω `rr_v2_series`) δεν έτρεχαν
# στον runner της καθημερινής ανανέωσης, που δεν έχει το data/external/. Οι τιμές είναι οι ίδιες.
_CELLS: dict[str, dict] | None = None


def _cells_named() -> dict[str, dict]:
    global _CELLS
    if _CELLS is None:
        try:
            _CELLS = _named_cells()
        except FileNotFoundError as _e:
            raise FileNotFoundError(
                f"{_e}\n\nΛείπει το data/external/copernicus/ (ΕΚΤΟΣ git). Χρειάζεται δωρεάν λογαριασμό "
                "Copernicus Marine:\n  tools/copernicus/.venv/bin/copernicusmarine login\n"
                "  tools/copernicus/.venv/bin/python tools/copernicus/fetch_thermaikos.py   # ~149 MB — ΒΑΘΜΙΔΑ 1\n\n"
                "ΤΟ ΠΡΩΤΟ DOWNLOAD ΔΕΝ ΑΡΚΕΙ ΓΙΑ ΟΛΑ (`24` §2.60): τα a5/a7 θέλουν fetch_history.py (318 MB), "
                "τα s1–s4/s22/f*/m2 θέλουν fetch_sst_satellite.py (2,2 GB), το s5 θέλει fetch_bottom.py (311 MB).\n"
                "  tools/analysis/regen_derived.sh --list   # τι τρέχει με ό,τι υπάρχει ήδη\n\n"
                "Χωρίς external/ τρέχουν μόνο τα tools/import/* και το tools/model/registry_test.py."
            ) from None
    return _CELLS


def __getattr__(name: str):
    """`common.CELLS` / `from common import CELLS` — υπολογίζεται εδώ, στην πρώτη πρόσβαση (PEP 562)."""
    if name == "CELLS":
        return _cells_named()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def at(df: pd.DataFrame, name: str) -> pd.DataFrame:
    """Γραμμές του df για ένα ονομαστικό κελί. Για το clim_cell επιστρέφει και τα 4 κελιά της
    γραμμής — ο ημερήσιος μέσος τους αναπαράγει το climatology.json."""
    cells_named = _cells_named()
    ids = cells_named[name].get("cell_ids", [cells_named[name]["cell_id"]])
    return df[df.cell_id.isin(ids)]


# --------------------------------------------------------------------------- statistics
FULL_YEARS = (2019, 2025)  # το 2026 φτάνει μόνο ως 31/7 — δεν μπαίνει σε κλιματολογία


def seasonal_climatology(df: pd.DataFrame, var: str, years: tuple[int, int] = FULL_YEARS) -> pd.DataFrame:
    """Μηνιαία mean/std/n ανά κελί πάνω σε ΠΛΗΡΗ έτη. Το std εδώ είναι διασπορά ημερήσιων τιμών
    μέσα στον μήνα (περιλαμβάνει και την ενδομηνιαία κλίση της εποχής), όχι std ετήσιων μέσων —
    διαφορετικό μέγεθος από το *_std του Copernicus climatology· μην τα συγχέεις."""
    d = df[df.time.dt.year.between(*years)]
    g = (d.groupby(["cell_id", d.time.dt.month.rename("month")])[var]
          .agg(mean="mean", std="std", n="count").reset_index())
    return g.merge(cells()[["cell_id", "lat", "lon"]], on="cell_id", how="left")


def anomaly(df: pd.DataFrame, var: str, clim: pd.DataFrame | None = None) -> pd.DataFrame:
    """Προσθέτει <var>_anom = τιμή − μηνιαίος μέσος του κελιού της, και <var>_z = anom/std.
    Οι ημερήσιες ανωμαλίες είναι ισχυρά αυτοσυσχετισμένες — όχι p-values πάνω τους."""
    if clim is None:
        clim = seasonal_climatology(df, var)
    out = df.copy()
    out["month"] = out.time.dt.month
    out = out.merge(clim[["cell_id", "month", "mean", "std"]], on=["cell_id", "month"], how="left")
    out[f"{var}_anom"] = out[var] - out["mean"]
    out[f"{var}_z"] = out[f"{var}_anom"] / out["std"]
    return out.drop(columns=["mean", "std"])


def yearly(df: pd.DataFrame, var: str) -> pd.DataFrame:
    """Ετήσια mean/min/max/std/n ανά κελί. Το `complete` σημαίνει ≥ 360 ημέρες — το 2026 δεν είναι."""
    g = (df.groupby(["cell_id", df.time.dt.year.rename("year")])[var]
          .agg(mean="mean", min="min", max="max", std="std", n="count").reset_index())
    g["complete"] = g.n >= 360
    return g.merge(cells()[["cell_id", "lat", "lon"]], on="cell_id", how="left")


# --------------------------------------------------------------------------- ΟΛΘ
_OBS: pd.DataFrame | None = None


def observations() -> pd.DataFrame:
    global _OBS
    if _OBS is None:
        _OBS = pd.read_csv(CURATED)
        # time είναι day-precision (ISO). Οι 2 γραμμές bathing water είχαν ώρα και έφυγαν με το
        # B5 (2026-09-07)· το slice μένει γιατί η επόμενη πηγή με ώρα δεν πρέπει να σπάσει το parse.
        _OBS["time"] = pd.to_datetime(_OBS["time"].str.slice(0, 10))
    return _OBS


def olth(parameter: str, *, by_campaign: bool = False) -> pd.DataFrame:
    """Καθαρές τιμές ΟΛΘ για μια παράμετρο: χωρίς censored (< όριο ανίχνευσης, value κενό) και
    χωρίς qc='suspect' (16 τιμές DO 2018-12-11/2019-05-21, φυσικά αδύνατες >200 %).
    by_campaign=True → μέσος/min/max των 4 σταθμών ανά ημερομηνία (μία γραμμή ανά δειγματοληψία·
    το πλήθος μετριέται από το CSV, δεν γράφεται εδώ)."""
    o = observations()
    o = o[(o.source == "olth") & (o.parameter == parameter)
          & o.censor.isna() & (o.qc != "suspect") & o.value.notna()]
    o = o[["time", "station_id", "value", "unit", "qc"]].sort_values(["time", "station_id"]).reset_index(drop=True)
    if by_campaign:
        o = o.groupby("time", as_index=False).agg(value=("value", "mean"), min=("value", "min"),
                                                  max=("value", "max"), n=("value", "count"))
    return o
