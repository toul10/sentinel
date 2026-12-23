"""
sat.py — loader για το ΔΟΡΥΦΟΡΙΚΟ SST (τρίτη κατηγορία πηγής), στο ύφος του common.py.

ΓΙΑΤΙ ΥΠΑΡΧΕΙ. Το common.py φορτώνει το MEDSEA reanalysis — ΜΟΝΤΕΛΟ 4,2 km, όπου ο μυχός
(Νέα Παραλία, 40,616 N) είναι mask στεριάς και το κοντινότερο υγρό κελί απέχει 19,5 km. Τα
τρία δορυφορικά προϊόντα του tools/copernicus/fetch_sst_satellite.py έχουν άλλο πλέγμα, άλλο
land mask, άλλες μονάδες (K) και άλλη σημασιολογία (skin, με κενά). Αν τα διαβάζει το κάθε
script μόνο του, τα τέσσερα ταςκ του περάσματος S δεν συγκρίνονται μεταξύ τους.

ΟΙ ΤΡΕΙΣ ΚΑΤΗΓΟΡΙΕΣ (κανόνας του έργου, docs/80 A2) — τι είναι το καθένα εδώ:
  l3s  ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ. Ραδιόμετρο, 1 km, 2008→, ΜΕ ΚΕΝΑ (σύννεφα). Η μόνη σειρά εδώ
       που πλησιάζει σε «παρατήρηση». Είναι skin (~10 µm), ΟΧΙ in-situ, ΟΧΙ στο 1 m.
  l4   ΑΝΑΛΥΣΗ (παρεμβολή). 1 km, 2008→, χωρίς κενά — επειδή τα κενά γεμίζουν με OI, όχι
       επειδή μετρήθηκαν. ΠΟΤΕ δεν σημαίνεται σκέτο «μέτρηση»· όπου εμφανίζεται τιμή,
       εμφανίζεται και το analysis_error.
  rep  ΑΝΑΛΥΣΗ (παρεμβολή), 5 km, 1982→. Ο μακρύς ανεξάρτητος έλεγχος τάσης.

ΧΡΗΣΗ:
    import sys; sys.path.insert(0, "tools/analysis"); import sat
    d  = sat.load("l3s")                  # tidy: time, lat, lon, pixel_id, grid, sst_c, ...
    g  = sat.grid("l4")                   # ΟΛΑ τα pixel του bbox (και στεριά), με mask
    c  = sat.cells("l3s")                 # μόνο τα ΥΓΡΑ, με n_obs / first / last
    p  = sat.at_point(*sat.POINTS["mychos"]["lat_lon"], product="l3s")
    s  = sat.series("mychos", "l3s")      # η ημερήσια σειρά του κοντινότερου υγρού pixel

ΤΙ ΠΡΟΣΕΧΕΙ Ο LOADER (κάθε ένα έχει κοστίσει λάθος σε ανάλογο κώδικα):
  • K → °C ΜΟΝΟ στη θερμοκρασία. Το analysis_error είναι ΔΙΑΦΟΡΑ θερμοκρασίας: μένει σε K,
    που αριθμητικά ισούται με °C. Αν του αφαιρεθεί το 273,15 βγαίνει −273 και φαίνεται εύλογο.
  • Το pixel_id ΔΕΝ βγαίνει από γραμμικό τύπο (όπως το cell_id του μοντέλου): οι άξονες του
    rep είναι ανομοιόμορφοι (βήμα 0,050156 / 0,050045). Βγαίνει από τη θέση στον ΤΑΞΙΝΟΜΗΜΕΝΟ
    άξονα του ίδιου του αρχείου. Άρα ισχύει μόνο μέσα στο ίδιο `grid`.
  • Στήλη `grid` (g1km / g5km) σε κάθε πίνακα: l3s και l4 μοιράζονται ΑΚΡΙΒΩΣ τους ίδιους
    άξονες, άρα τα ids τους συγκρίνονται· του rep ΟΧΙ. Το join γίνεται σε (grid, pixel_id).
  • «Υγρό» δεν σημαίνει το ίδιο στα δύο προϊόντα: στο l4/rep είναι το mask του προϊόντος
    (mask==1), στο l3s είναι «παρατηρήθηκε έστω μία φορά». Διαφέρουν ακριβώς στην ακτή.
  • Οι περίοδοι ΔΕΝ ταυτίζονται (το rep τελειώνει 2026-08-09, τα άλλα 2026-08-31). Χρησιμοποίησε
    το span() πριν από κάθε σύγκριση προϊόντων.

Cache: data/derived/cache/sat_<product>.parquet + sat_<product>_grid.parquet (gitignored,
ξαναφτιάχνονται μόνα τους από τα CSV· το πρώτο πέρασμα στο 1 GB θέλει ~1 λεπτό ανά προϊόν).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.csv as pacsv

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common as C  # noqa: E402  — ROOT/CACHE/dist_km/rng: μία πηγή, όχι δεύτερη

ROOT = C.ROOT
EXT = C.EXT
CACHE = C.CACHE
KELVIN = 273.15

# Το καβεάτ που ΠΡΕΠΕΙ να συνοδεύει κάθε εύρημα από αυτόν τον loader (αντιγραφή αυτούσιο).
CAVEAT = (
    "ΠΡΟΣΟΧΗ: δορυφορικό SST = ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ, τρίτη κατηγορία — ούτε ΜΕΤΡΗΣΗ (ΟΛΘ/in-situ) "
    "ούτε ΜΟΝΤΕΛΟ (MEDSEA). Είναι θερμοκρασία επιφάνειας (skin/subskin, ~10 µm), όχι στο 1 m και όχι "
    "στο βάθος δειγματοληψίας του ΟΛΘ. Το L3S είναι παρατήρηση ραδιομέτρου ΜΕ ΚΕΝΑ· το L4 (1 km και "
    "REP 5 km) είναι ΑΝΑΛΥΣΗ — τα κενά του γεμίζουν με παρεμβολή (OI), δεν μετρήθηκαν. Κάθε σύγκριση "
    "με μοντέλο ή ΟΛΘ γράφει τι συγκρίνει."
)

# --------------------------------------------------------------------------- προϊόντα
# value  : η στήλη θερμοκρασίας στο CSV (σε K) — γίνεται sst_c
# extra  : στήλες που περνούν αυτούσιες (ΧΩΡΙΣ μετατροπή K→°C)
# adj    : δεύτερη στήλη θερμοκρασίας σε K (l3s: adjusted → bulk-like) — γίνεται sst_adj_c
PRODUCTS: dict[str, dict] = {
    "l3s": dict(
        folder="sst-l3s-1km", grid="g1km", res_km=1.0,
        value="sea_surface_temperature", adj="adjusted_sea_surface_temperature",
        extra=["quality_level"], mask_col=None,
        kind="ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ",
        label="L3S 1 km — παρατήρηση ραδιομέτρου, με κενά (σύννεφα)",
    ),
    "l4": dict(
        folder="sst-l4-1km", grid="g1km", res_km=1.0,
        value="analysed_sst", adj=None,
        extra=["analysis_error"], mask_col="mask",
        kind="ΑΝΑΛΥΣΗ (παρεμβολή)",
        label="L4 UHR 1 km — ανάλυση OI χωρίς κενά (παρεμβολή, όχι μέτρηση)",
    ),
    "rep": dict(
        folder="sst-l4-rep", grid="g5km", res_km=5.0,
        value="analysed_sst", adj=None,
        extra=["analysis_error"], mask_col="mask",
        kind="ΑΝΑΛΥΣΗ (παρεμβολή)",
        label="L4 REP 5 km — επανεπεξεργασμένη ανάλυση 1982→ (παρεμβολή)",
    ),
}

# Λογικά όρια για τον Θερμαϊκό μετά τη μετατροπή σε °C. Αν κάτι πέσει έξω, ο loader σταματά:
# το συνηθισμένο λάθος είναι λάθος στήλη ή διπλή/μηδενική αφαίρεση του 273,15.
SST_RANGE_C = (-2.0, 35.0)

# --------------------------------------------------------------------------- σημεία
# lat_lon = (lat, lon). `estimate` = η θέση είναι εκτίμηση, όχι επίσημη συντεταγμένη.
# Οι 4 σταθμοί ΟΛΘ μπαίνουν από το data/curated/observations.csv (olth_points()), με κλειδί
# το station_key και ΟΧΙ το station_id: το station_id ΔΕΝ αντιστοιχεί σε σταθερή θέση
# (οι ίδιες 4 τοποθεσίες εναλλάσσονται ανάμεσα στα olth-1..4 από καμπάνια σε καμπάνια).
_POINTS_BASE: dict[str, dict] = {
    "mychos": dict(lat_lon=(40.616, 22.936), estimate=False,
                   label="Μυχός / Νέα Παραλία",
                   note="ο εσωτερικός μυχός· mask στεριάς στο μοντέλο 4,2 km"),
    "r04c07": dict(lat_lon=(40.479, 22.792), estimate=False,
                   label="r04c07 — κελί μοντέλου",
                   note="το κοντινότερο υγρό κελί του MEDSEA στον μυχό (19,5 km ΝΔ)"),
    "buoy_pkm": dict(lat_lon=(40.33, 22.62), estimate=True,
                     label="Σημαδούρα ΠΚΜ (Μακρύγιαλος)",
                     note="η θέση είναι ΕΚΤΙΜΗΣΗ από χάρτη, όχι επίσημη· στο πλέγμα 1 km πέφτει "
                          "σε pixel ΣΤΕΡΙΑΣ (κοντινότερο νερό 1,8 km) — η εκτίμηση χρειάζεται "
                          "διόρθωση πριν χρησιμοποιηθεί ως θέση σύγκρισης"),
}


def olth_points() -> dict[str, dict]:
    """Οι 4 σταθμοί ΟΛΘ από το curated, με κλειδί station_key.

    Οι συντεταγμένες κάθε σταθμού έχουν 2 παραλλαγές στο αρχείο (διαφορετική στρογγυλοποίηση
    ανά καμπάνια, απόκλιση < 60 m). Κρατάμε τη ΔΙΑΜΕΣΟ και γράφουμε την απόκλιση: σε πλέγμα
    1 km (~830 m σε lat) καμία από τις παραλλαγές δεν αλλάζει pixel."""
    o = C.observations()
    o = o[(o.source == "olth")].dropna(subset=["lat", "lon"])
    out: dict[str, dict] = {}
    for key, g in o.groupby("station_key"):
        lat, lon = float(g.lat.median()), float(g.lon.median())
        spread_m = float(C.dist_km(g.lat.min(), g.lon.min(), g.lat.max(), g.lon.max()) * 1000)
        out[f"olth_{key}"] = dict(
            lat_lon=(lat, lon), estimate=False,
            label=f"ΟΛΘ {key} — {g.station_label_canonical.iloc[0]}",
            note=f"σταθμός ΟΛΘ (in-situ ΜΕΤΡΗΣΗ)· διάμεσος "
                 f"{len(g[['lat', 'lon']].drop_duplicates())} παραλλαγών συντεταγμένων, "
                 f"απόκλιση {spread_m:.0f} m",
        )
    return out


POINTS: dict[str, dict] = {**_POINTS_BASE, **olth_points()}


# --------------------------------------------------------------------------- πλέγμα
def _axes(product: str) -> tuple[np.ndarray, np.ndarray, int]:
    """Οι άξονες lat/lon του προϊόντος, από την ΠΡΩΤΗ ημέρα του CSV (που περιέχει όλο το
    πλέγμα, και τα στεριανά pixel ως κενά). Δεν υποθέτουμε σταθερό βήμα — ο άξονας του rep
    είναι ανομοιόμορφος."""
    csv = EXT / PRODUCTS[product]["folder"] / f"{PRODUCTS[product]['folder']}.csv"
    head = pd.read_csv(csv, nrows=200_000, usecols=["time", "latitude", "longitude"])
    d0 = head[head.time == head.time.iloc[0]]
    if len(d0) == len(head):
        raise RuntimeError(f"{product}: η πρώτη ημέρα δεν χώρεσε στις 200k γραμμές")
    lats = np.sort(d0.latitude.unique())
    lons = np.sort(d0.longitude.unique())
    if len(lats) * len(lons) != len(d0):
        raise RuntimeError(f"{product}: η πρώτη ημέρα δεν είναι πλήρες πλέγμα "
                           f"({len(lats)}×{len(lons)} ≠ {len(d0)})")
    return lats, lons, len(d0)


def _pixel_id(lat, lon, lats: np.ndarray, lons: np.ndarray) -> np.ndarray:
    """«r{i}c{j}» με i = γραμμή από νότο, j = στήλη από δύση, πάνω στους άξονες του προϊόντος.

    searchsorted + έλεγχος ταύτισης: αν κάποια συντεταγμένη δεν πέφτει πάνω στον άξονα
    (διαφορετικό grid, χαλασμένο αρχείο) σταματάμε αντί να την κολλήσουμε σε λάθος pixel."""
    i = np.searchsorted(lats, np.asarray(lat, float) - 1e-6)
    j = np.searchsorted(lons, np.asarray(lon, float) - 1e-6)
    i = np.clip(i, 0, len(lats) - 1)
    j = np.clip(j, 0, len(lons) - 1)
    if np.max(np.abs(lats[i] - np.asarray(lat, float))) > 1e-4 or \
       np.max(np.abs(lons[j] - np.asarray(lon, float))) > 1e-4:
        raise RuntimeError("συντεταγμένες εκτός του άξονα του προϊόντος — λάθος πλέγμα")
    return np.char.add(np.char.add("r", np.char.zfill(i.astype(str), 2)),
                       np.char.add("c", np.char.zfill(j.astype(str), 2)))


def _build(product: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Ένα πέρασμα πάνω στο CSV (streaming με pyarrow, ~1 GB): κρατά ΜΟΝΟ τις γραμμές με τιμή,
    μετατρέπει K→°C και γράφει δύο parquet — τα δεδομένα και το ΠΛΗΡΕΣ πλέγμα (με στεριά)."""
    p = PRODUCTS[product]
    csv = EXT / p["folder"] / f"{p['folder']}.csv"
    if not csv.exists():
        how = (
            "Ξανακατεβαίνει με:\n  tools/copernicus/.venv/bin/python tools/copernicus/fetch_sst_satellite.py --only rep"
            if product == "rep" else
            f"Το Copernicus αποσύρει αυτό το προϊόν στις 2027-01-12 (D-61). Ο διάδοχος κατεβαίνει στο "
            f"sst-med-{product}-nrt/ (NetCDF, ίδιες τιμές ως 2026-08-31), αλλά αυτός ο loader ΔΕΝ τον διαβάζει."
        )
        raise FileNotFoundError(f"Λείπει το {csv} (ΕΚΤΟΣ git). {how}")
    lats, lons, per_day = _axes(product)
    keep = ["time", "latitude", "longitude", p["value"], *p["extra"]]
    if p["adj"]:
        keep.append(p["adj"])
    if p["mask_col"]:  # χρειάζεται ΠΡΙΝ το φιλτράρισμα: το mask υπάρχει και στα στεριανά pixel
        keep.append(p["mask_col"])

    reader = pacsv.open_csv(
        csv,
        read_options=pacsv.ReadOptions(block_size=64 << 20),
        convert_options=pacsv.ConvertOptions(include_columns=keep,
                                             column_types={"time": pa.timestamp("s")}),
    )
    parts: list[pd.DataFrame] = []
    mask_seen: dict[tuple[float, float], float] = {}
    all_days: set = set()
    n_rows = 0
    for batch in reader:
        b = batch.to_pandas()
        n_rows += len(b)
        # Ο ΠΛΗΡΗΣ ημερήσιος άξονας μαζεύεται ΠΡΙΝ το φιλτράρισμα: το CSV γράφει κάθε ημέρα
        # ολόκληρο το πλέγμα, ακόμη κι όταν η ημέρα είναι ολόκληρη κενή (2008-01-01 στο l3s).
        # Αν ο άξονας βγει από τις γραμμές που έμειναν, η κενή ημέρα εξαφανίζεται και το
        # ποσοστό κάλυψης βγαίνει αισιόδοξο.
        all_days.update(b.time.unique())
        if p["mask_col"]:  # το mask υπάρχει και στα στεριανά pixel — μαζεύεται πριν το φιλτράρισμα
            m = b.dropna(subset=[p["mask_col"]]).drop_duplicates(subset=["latitude", "longitude"])
            for la, lo, mv in zip(m.latitude, m.longitude, m[p["mask_col"]]):
                mask_seen.setdefault((la, lo), float(mv))
        b = b[b[p["value"]].notna()]
        if len(b):
            parts.append(b)
    if n_rows % per_day:
        raise RuntimeError(f"{product}: {n_rows} γραμμές δεν διαιρούνται με {per_day} ανά ημέρα")
    ax_days = pd.DatetimeIndex(sorted(all_days))
    if len(ax_days) * per_day != n_rows:
        raise RuntimeError(f"{product}: {len(ax_days)} ημέρες × {per_day} pixel ≠ {n_rows} γραμμές — "
                           "κάποια ημέρα δεν έχει πλήρες πλέγμα")

    df = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=keep)
    df = df.rename(columns={"latitude": "lat", "longitude": "lon", p["value"]: "sst_c"})
    df["sst_c"] = df["sst_c"] - KELVIN
    if p["adj"]:
        df = df.rename(columns={p["adj"]: "sst_adj_c"})
        df["sst_adj_c"] = df["sst_adj_c"] - KELVIN
    lo_c, hi_c = SST_RANGE_C
    bad = df[(df.sst_c < lo_c) | (df.sst_c > hi_c)]
    if len(bad):
        raise RuntimeError(f"{product}: {len(bad)} τιμές εκτός {SST_RANGE_C} °C μετά τη μετατροπή "
                           f"(min {df.sst_c.min():.2f}, max {df.sst_c.max():.2f}) — λάθος στήλη ή μονάδα;")
    df["pixel_id"] = _pixel_id(df.lat.values, df.lon.values, lats, lons)
    df["grid"] = p["grid"]
    if "quality_level" in df:
        df["quality_level"] = df["quality_level"].astype("int8")
    cols = ["time", "lat", "lon", "pixel_id", "grid", "sst_c"]
    cols += [c for c in ("sst_adj_c", "quality_level", "analysis_error") if c in df]
    df = df[cols].sort_values(["pixel_id", "time"]).reset_index(drop=True)

    # Πλήρες πλέγμα: ΟΛΑ τα pixel του bbox, με mask όπου το δίνει το προϊόν.
    gi, gj = np.meshgrid(np.arange(len(lats)), np.arange(len(lons)), indexing="ij")
    gr = pd.DataFrame({"i": gi.ravel(), "j": gj.ravel(),
                       "lat": np.repeat(lats, len(lons)), "lon": np.tile(lons, len(lats))})
    gr["pixel_id"] = _pixel_id(gr.lat.values, gr.lon.values, lats, lons)
    gr["grid"] = p["grid"]
    if p["mask_col"] and mask_seen:
        gr["mask"] = [mask_seen.get((la, lo), np.nan) for la, lo in zip(gr.lat, gr.lon)]
    else:
        gr["mask"] = np.nan
    obs = df.groupby("pixel_id").size()
    gr["n_obs"] = gr.pixel_id.map(obs).fillna(0).astype(int)
    gr = gr[["pixel_id", "grid", "i", "j", "lat", "lon", "mask", "n_obs"]]
    gr = gr.sort_values(["i", "j"]).reset_index(drop=True)
    return df, gr, pd.DataFrame({"time": ax_days})


def _cached(product: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    if product not in PRODUCTS:
        raise KeyError(f"άγνωστο προϊόν {product!r}· διαθέσιμα: {list(PRODUCTS)}")
    pq = CACHE / f"sat_{product}.parquet"
    pg = CACHE / f"sat_{product}_grid.parquet"
    pd_ = CACHE / f"sat_{product}_days.parquet"
    if pq.exists() and pg.exists() and pd_.exists():
        return pd.read_parquet(pq), pd.read_parquet(pg), pd.read_parquet(pd_)
    df, gr, dy = _build(product)
    df.to_parquet(pq, index=False)
    gr.to_parquet(pg, index=False)
    dy.to_parquet(pd_, index=False)
    return df, gr, dy


# --------------------------------------------------------------------------- API
def load(product: str) -> pd.DataFrame:
    """Tidy: time, lat, lon, pixel_id, grid, sst_c[, sst_adj_c, quality_level, analysis_error].
    Μόνο γραμμές ΜΕ τιμή — στο l3s αυτό σημαίνει «υπήρξε παρατήρηση εκείνη την ημέρα»."""
    return _cached(product)[0]


def grid(product: str) -> pd.DataFrame:
    """ΟΛΑ τα pixel του bbox (και τα στεριανά): pixel_id, grid, i, j, lat, lon, mask, n_obs.
    mask: 1 = θάλασσα, 2 = στεριά (l4, rep — στο rep το προϊόν δεν το έστειλε: NaN)· NaN στο l3s."""
    return _cached(product)[1]


def is_wet(product: str) -> pd.Series:
    """Boolean ανά pixel_id — τι σημαίνει «υγρό» σε κάθε προϊόν.

    ΔΕΝ είναι ο ίδιος ορισμός: στο l4 είναι το mask του προϊόντος (mask==1)· στο l3s δεν
    υπάρχει mask, άρα υγρό = «παρατηρήθηκε έστω μία φορά» (n_obs > 0). Διαφέρουν ακριβώς
    στην ακτή, εκεί που κρίνεται ο μυχός."""
    g = grid(product).set_index("pixel_id")
    wet = (g["mask"] == 1) if g["mask"].notna().any() else (g["n_obs"] > 0)
    return wet.rename("wet")


def cells(product: str) -> pd.DataFrame:
    """Τα ΥΓΡΑ pixel με κάλυψη: pixel_id, grid, i, j, lat, lon, mask, n_obs, first, last."""
    df, gr, _ = _cached(product)
    w = is_wet(product)
    c = gr[gr.pixel_id.map(w).fillna(False)].copy()
    t = df.groupby("pixel_id").time.agg(first="min", last="max")
    c = c.merge(t, on="pixel_id", how="left")
    return c.sort_values(["i", "j"]).reset_index(drop=True)


def span(product: str) -> dict:
    """Πραγματικό χρονικό εύρος του προϊόντος. ΤΟ ΧΡΗΣΙΜΟΠΟΙΕΙΣ ΠΡΙΝ από κάθε σύγκριση
    προϊόντων: το rep τελειώνει 2026-08-09, τα άλλα δύο 2026-08-31.

    `start/end` = ο ΑΞΟΝΑΣ του αρχείου (όλες οι ημέρες που κατέβηκαν, και οι ολόκληρα κενές)·
    `first_data/last_data` = οι ημέρες με έστω μία τιμή κάπου στο bbox."""
    df, _, dy = _cached(product)
    return dict(product=product, start=dy.time.min(), end=dy.time.max(), n_days=len(dy),
                first_data=df.time.min(), last_data=df.time.max(),
                n_days_with_data=int(df.time.nunique()))


def days(product: str) -> pd.DatetimeIndex:
    """ΠΛΗΡΗΣ ημερήσιος άξονας, όπως τον έχει το CSV (και οι ολόκληρα κενές ημέρες μέσα).

    Κάθε ποσοστό κάλυψης και κάθε κενό μετριέται πάνω σε αυτόν — αν μετρηθεί στις γραμμές
    που υπάρχουν, οι απούσες ημέρες γίνονται αόρατες και κάθε κενό βγαίνει μηδέν."""
    return pd.DatetimeIndex(_cached(product)[2].time)


def at_point(lat: float, lon: float, product: str) -> dict:
    """Το κοντινότερο ΥΓΡΟ pixel σε (lat, lon) — και, χωριστά, αν το σημείο πέφτει ΜΕΣΑ σε
    υγρό pixel.

    Τα δύο δεν ταυτίζονται και η διαφορά είναι το όλο ζήτημα: οι 4 σταθμοί ΟΛΘ πέφτουν σε
    pixel ΣΤΕΡΙΑΣ ακόμη και στο 1 km (in_pixel_wet=False) και έχουν απλώς ένα υγρό pixel
    κάπου κοντά. Η απόσταση δίνεται σε ΜΕΤΡΑ (το νούμερο του μυχού είναι 409 m).
    """
    g, c = grid(product), cells(product)
    d_all = C.dist_km(g.lat.values, g.lon.values, lat, lon)
    own = g.iloc[int(np.argmin(d_all))]
    w = is_wet(product)
    d = C.dist_km(c.lat.values, c.lon.values, lat, lon)
    k = int(np.argmin(d))
    n = c.iloc[k]
    return dict(
        product=product, grid=PRODUCTS[product]["grid"],
        target_lat=float(lat), target_lon=float(lon),
        own_pixel_id=str(own.pixel_id), in_pixel_wet=bool(w.get(own.pixel_id, False)),
        own_mask=(float(own["mask"]) if pd.notna(own["mask"]) else np.nan),
        own_n_obs=int(own.n_obs),
        pixel_id=str(n.pixel_id), lat=float(n.lat), lon=float(n.lon),
        dist_m=float(d[k] * 1000.0), n_obs=int(n.n_obs),
    )


def point(name: str, product: str) -> dict:
    """at_point για ένα ονομαστικό σημείο του POINTS (mychos, r04c07, buoy_pkm, olth_*)."""
    p = POINTS[name]
    return dict(name=name, label=p["label"], estimate=p["estimate"], note=p["note"],
                **at_point(*p["lat_lon"], product=product))


def series(name_or_lat, product: str, lon: float | None = None) -> pd.DataFrame:
    """Η ημερήσια σειρά του κοντινότερου υγρού pixel, ΣΕ ΠΛΗΡΗ ημερήσιο άξονα (οι ημέρες
    χωρίς παρατήρηση υπάρχουν ως γραμμές με NaN — αλλιώς τα κενά εξαφανίζονται).
    `series("mychos", "l3s")` ή `series(40.616, "l3s", 22.936)`."""
    if isinstance(name_or_lat, str):
        lat, lon = POINTS[name_or_lat]["lat_lon"]
    else:
        lat = float(name_or_lat)
        if lon is None:
            raise ValueError("δώσε lon, ή όνομα σημείου από το POINTS")
    a = at_point(lat, lon, product)
    d = load(product)
    s = d[d.pixel_id == a["pixel_id"]].drop(columns=["pixel_id", "grid", "lat", "lon"])
    s = s.set_index("time").reindex(days(product))
    s.index.name = "time"
    return s.reset_index()


if __name__ == "__main__":  # smoke test: χτίζει τα cache και τυπώνει τι βρήκε
    for prod in PRODUCTS:
        g, c, s = grid(prod), cells(prod), span(prod)
        print(f"\n=== {prod}: {PRODUCTS[prod]['label']}")
        print(f"    πλέγμα {g.i.max()+1}×{g.j.max()+1} = {len(g)} pixel, υγρά {len(c)}, "
              f"βορειότερο υγρό {c.lat.max():.4f} N")
        print(f"    άξονας {s['start']:%Y-%m-%d} → {s['end']:%Y-%m-%d} ({s['n_days']} ημέρες), "
              f"ημέρες με έστω μία τιμή {s['n_days_with_data']}")
        for nm in ("mychos", "buoy_pkm"):
            a = point(nm, prod)
            print(f"    {nm:10s} in_pixel_wet={a['in_pixel_wet']!s:5s} κοντινότερο υγρό "
                  f"{a['pixel_id']} ({a['lat']:.4f},{a['lon']:.4f}) στα {a['dist_m']:.0f} m, n_obs={a['n_obs']}")
