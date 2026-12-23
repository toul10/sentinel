"""
s2_sat_common.py — loader των ΔΟΡΥΦΟΡΙΚΩΝ SST αρχείων, με cache σε parquet.

ΓΙΑΤΙ ΥΠΑΡΧΕΙ. Τα τρία CSV του `data/external/copernicus/sst-*` είναι 977 MB + 1,2 GB + 97 MB.
Καμία ανάλυση δεν μπορεί να τα ξαναδιαβάζει· και καμία ανάλυση δεν πρέπει να ξαναγράψει τη
δική της αντιστοίχιση pixel→κελί, γιατί τότε τα αποτελέσματα δύο scripts δεν συγκρίνονται.
Εδώ γίνεται **μία** φορά η μόνη πράξη που χρειάζονται όλοι: ο μέσος όρος των δορυφορικών
pixel **μέσα στο ίδιο κελί του μοντέλου** (1/24°, ~4,2 km), ημερησίως.

ΤΡΙΤΗ ΚΑΤΗΓΟΡΙΑ ΠΗΓΗΣ (docs/80 αρχή A2, κανόνας του έργου):
  ΜΕΤΡΗΣΗ (ΟΛΘ, in-situ)  /  ΜΟΝΤΕΛΟ (MEDSEA reanalysis)  /  ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ (εδώ).
Το δορυφορικό SST είναι θερμοκρασία **επιφάνειας (skin/sub-skin, ~10 µm–1 mm)**, όχι στο
1,018 m του μοντέλου και όχι in-situ. Το L4 είναι **παρεμβολή** (optimal interpolation) —
δεν λέγεται ποτέ σκέτο «μέτρηση». Μόνο το L3S είναι ραδιόμετρο χωρίς παρεμβολή, και έχει κενά.

ΤΙ ΠΑΡΑΓΕΙ (cache σε data/derived/cache/, gitignored, ξαναφτιάχνεται μόνο του):
  s2_l3s_cells.parquet   ημερήσιος μέσος L3S ανά κελί μοντέλου: sst_c, adj_c, n_px, n_adj, ql_min/max
  s2_l4_cells.parquet    ημερήσιος μέσος L4 UHR 1 km ανά κελί μοντέλου: sst_c, err, n_px
  s2_rep_pixels.parquet  το REP 5 km ανά pixel (μικρό αρχείο, δεν χρειάζεται aggregation)
  s2_l3s_inner.parquet / s2_l4_inner.parquet   σειρές στο ΠΙΟ ΚΟΝΤΙΝΟ ΥΓΡΟ pixel στη Νέα Παραλία

ΓΙΑΤΙ «μέσος όρος pixel μέσα στο κελί» και όχι «κοντινότερο pixel»: το κελί του μοντέλου είναι
μέσος όρος όγκου ~4,2 km × 4,2 km × 1 m. Το αντίστοιχο του δορυφόρου είναι ο μέσος όρος των
~25 pixel του 1 km που πέφτουν μέσα στο ίδιο τετράγωνο — όχι ένα σημείο. Η σύγκριση σημείου με
μέσο όρο κελιού θα έβαζε representativeness error που δεν είναι bias του μοντέλου.

Τρέξιμο (μία φορά, ~10–15 λεπτά για τα 2,2 GB):
  tools/copernicus/.venv/bin/python tools/analysis/s2_sat_common.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common as C  # noqa: E402

KELVIN = 273.15
CHUNK = 4_000_000

SAT_DIRS = {"l3s": "sst-l3s-1km", "l4": "sst-l4-1km", "rep": "sst-l4-rep"}

# Το πιο κοντινό ΥΓΡΟ pixel του 1 km στη Νέα Παραλία (40,616 N / 22,936 E) — επαληθευμένο
# 2026-09-08 στο fetch_sst_satellite.py: 40,613 N / 22,938 E, ~409 m. Το βρίσκουμε ΞΑΝΑ από τα
# δεδομένα (δεν το γράφουμε σταθερά) ώστε να μη μείνει ξεκάρφωτο αν αλλάξει το bbox.
INNER_TARGET = C.TARGETS["inner"]


def _csv(key: str) -> Path:
    d = C.EXT / SAT_DIRS[key]
    return d / f"{SAT_DIRS[key]}.csv"


def _wet_model_cells() -> set[str]:
    return set(C.cells().cell_id)


def _assign_cell(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    """cell_id του ΜΟΝΤΕΛΟΥ στο οποίο πέφτει το δορυφορικό pixel (rint → όρια ±STEP/2)."""
    i = np.rint((lat - C.LAT0) / C.STEP).astype(int)
    j = np.rint((lon - C.LON0) / C.STEP).astype(int)
    return np.char.add(np.char.add("r", np.char.zfill(i.astype(str), 2)),
                       np.char.add("c", np.char.zfill(j.astype(str), 2)))


# --------------------------------------------------------------------------- 1 km προϊόντα
def _build_1km(key: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Ένα πέρασμα πάνω στο CSV. Επιστρέφει (ανά κελί μοντέλου, ανά inner pixel, στατιστικά pixel)."""
    wet = _wet_model_cells()
    is_l3s = key == "l3s"
    valcol = "sea_surface_temperature" if is_l3s else "analysed_sst"
    parts, inner_parts, px_parts = [], [], []
    ql_counts: dict[float, int] = {}
    for chunk in pd.read_csv(_csv(key), chunksize=CHUNK):
        chunk = chunk[chunk[valcol].notna()]
        if chunk.empty:
            continue
        lat = chunk["latitude"].to_numpy()
        lon = chunk["longitude"].to_numpy()
        if is_l3s:
            vc = chunk["quality_level"].value_counts()
            for k, v in vc.items():
                ql_counts[float(k)] = ql_counts.get(float(k), 0) + int(v)
        else:
            chunk = chunk[chunk["mask"] == 1.0]
            if chunk.empty:
                continue
            lat = chunk["latitude"].to_numpy()
            lon = chunk["longitude"].to_numpy()

        # ποια pixel είναι υγρά (για τον χάρτη κάλυψης) — μετράμε ΗΜΕΡΕΣ με τιμή ανά pixel
        px_parts.append(chunk.groupby(["latitude", "longitude"]).size().rename("n_days").reset_index())

        cid = _assign_cell(lat, lon)
        d = pd.DataFrame({"time": chunk["time"].to_numpy(), "cell_id": cid,
                          "sst": chunk[valcol].to_numpy() - KELVIN})
        if is_l3s:
            d["adj"] = chunk["adjusted_sea_surface_temperature"].to_numpy() - KELVIN
            d["ql"] = chunk["quality_level"].to_numpy()
        else:
            d["err"] = chunk["analysis_error"].to_numpy()

        # (α) σειρά στο inner pixel (κρατάμε ΟΛΑ τα pixel του βορειότερου τμήματος· η επιλογή
        #     του «κοντινότερου υγρού» γίνεται αφού ξέρουμε ποια είναι υγρά — παρακάτω)
        near = (np.abs(lat - INNER_TARGET[0]) < 0.02) & (np.abs(lon - INNER_TARGET[1]) < 0.02)
        if near.any():
            sub = d[near].copy()
            sub["lat"] = lat[near]
            sub["lon"] = lon[near]
            inner_parts.append(sub)

        # (β) άθροισμα ανά (ημέρα, κελί μοντέλου) — μόνο για τα 37 υγρά κελιά
        d = d[pd.Index(d.cell_id).isin(wet)]
        if d.empty:
            continue
        agg = {"sst": ["sum", "count"]}
        if is_l3s:
            agg["adj"] = ["sum", "count"]
            agg["ql"] = ["min", "max"]
        else:
            agg["err"] = ["sum", "count"]
        g = d.groupby(["time", "cell_id"]).agg(agg)
        g.columns = ["_".join(c) for c in g.columns]
        parts.append(g.reset_index())

    cells = pd.concat(parts, ignore_index=True)
    num = [c for c in cells.columns if c.endswith(("_sum", "_count"))]
    how = {c: "sum" for c in num}
    if is_l3s:
        how |= {"ql_min": "min", "ql_max": "max"}
    cells = cells.groupby(["time", "cell_id"], as_index=False).agg(how)
    cells["sst_c"] = cells.sst_sum / cells.sst_count
    cells = cells.rename(columns={"sst_count": "n_px"})
    if is_l3s:
        cells["adj_c"] = cells.adj_sum / cells.adj_count.replace(0, np.nan)
        cells = cells.rename(columns={"adj_count": "n_adj"})
        keep = ["time", "cell_id", "sst_c", "adj_c", "n_px", "n_adj", "ql_min", "ql_max"]
    else:
        cells["err_c"] = cells.err_sum / cells.err_count.replace(0, np.nan)
        keep = ["time", "cell_id", "sst_c", "err_c", "n_px"]
    cells["time"] = pd.to_datetime(cells["time"])
    cells = cells[keep].sort_values(["cell_id", "time"]).reset_index(drop=True)

    px = (pd.concat(px_parts, ignore_index=True)
            .groupby(["latitude", "longitude"], as_index=False)["n_days"].sum())
    px["dist_km"] = C.dist_km(px.latitude.values, px.longitude.values, *INNER_TARGET)
    px["ql_hist"] = ""
    if ql_counts:
        px.loc[0, "ql_hist"] = ";".join(f"{k:.0f}:{v}" for k, v in sorted(ql_counts.items()))

    inner = pd.concat(inner_parts, ignore_index=True) if inner_parts else pd.DataFrame()
    if not inner.empty:
        # κοντινότερο ΥΓΡΟ pixel = αυτό με τις περισσότερες ημέρες τιμής ανάμεσα στα πιο κοντινά
        cand = px[(px.dist_km < 3.0) & (px.n_days > 0)].sort_values("dist_km")
        if len(cand):
            la, lo = cand.iloc[0][["latitude", "longitude"]]
            inner = inner[(inner.lat == la) & (inner.lon == lo)].copy()
            inner["time"] = pd.to_datetime(inner["time"])
            inner = inner.sort_values("time").reset_index(drop=True)
    return cells, inner, px


def _build_rep() -> pd.DataFrame:
    """Το REP 5 km είναι 97 MB — φορτώνεται ολόκληρο. Δεν γίνεται aggregation σε κελιά μοντέλου:
    το pixel του (5 km) είναι ΜΕΓΑΛΥΤΕΡΟ από το κελί του μοντέλου (4,2 km), άρα «μέσος όρος
    pixel μέσα στο κελί» δεν ορίζεται. Η αντιστοίχιση γίνεται με κοντινότερο pixel, ρητά."""
    d = pd.read_csv(_csv("rep"), parse_dates=["time"])
    d = d[d.analysed_sst.notna()].copy()
    d["sst_c"] = d.analysed_sst - KELVIN
    # analysis_error ≈ −90 είναι fill (10 pixel του bbox το έχουν ΠΑΝΤΑ)· η τιμή SST τους είναι
    # κανονική — σημαίνεται, δεν πετιέται.
    d["err_fill"] = d.analysis_error < 0
    d = d.rename(columns={"latitude": "lat", "longitude": "lon", "analysis_error": "err"})
    return d[["time", "lat", "lon", "sst_c", "err", "err_fill"]].sort_values(
        ["lat", "lon", "time"]).reset_index(drop=True)


# --------------------------------------------------------------------------- public
def load(what: str) -> pd.DataFrame:
    """what ∈ {l3s_cells, l4_cells, rep_pixels, l3s_inner, l4_inner, l3s_px, l4_px}."""
    pq = C.CACHE / f"s2_{what}.parquet"
    if pq.exists():
        return pd.read_parquet(pq)
    build()
    return pd.read_parquet(pq)


def build(force: bool = False) -> None:
    if force or not (C.CACHE / "s2_rep_pixels.parquet").exists():
        print("→ REP 5 km …", flush=True)
        _build_rep().to_parquet(C.CACHE / "s2_rep_pixels.parquet", index=False)
    for key in ("l3s", "l4"):
        if not force and (C.CACHE / f"s2_{key}_cells.parquet").exists():
            continue
        print(f"→ {key.upper()} 1 km (ένα πέρασμα στο CSV) …", flush=True)
        cells, inner, px = _build_1km(key)
        cells.to_parquet(C.CACHE / f"s2_{key}_cells.parquet", index=False)
        inner.to_parquet(C.CACHE / f"s2_{key}_inner.parquet", index=False)
        px.to_parquet(C.CACHE / f"s2_{key}_px.parquet", index=False)
        print(f"   {key}: {len(cells):,} γραμμές κελιών, inner {len(inner):,} ημέρες, "
              f"{int((px.n_days > 0).sum())} υγρά pixel", flush=True)


if __name__ == "__main__":
    build(force="--force" in sys.argv)
