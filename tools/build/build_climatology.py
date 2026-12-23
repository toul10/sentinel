"""
build_climatology.py — δύο πράγματα, ένα script:

(α) ΑΝΑΠΑΡΑΓΕΙ byte-identical το υπάρχον data/derived/climatology.json από τα δύο CSV
    data/external/copernicus/climatology-{phy,bgc}. Κλείνει το κενό που το docs/80 §2 ισχυρίζεται
    («derived/ = αναπαραγώγιμο») ενώ μέχρι σήμερα ΔΕΝ υπήρχε script που να το φτιάχνει.
    ΕΠΑΛΗΘΕΥΜΕΝΟ: οι 12 τιμές κάθε μεταβλητής είναι ο ΜΕΣΟΣ ΟΡΟΣ των 4 υγρών κελιών της γραμμής
    40,479168 N (r04c04…r04c07, lon 22,667–22,792 E), στρογγυλεμένος στα 3 δεκαδικά — όχι ένα κελί.

(β) ΠΑΡΑΓΕΙ το data/derived/climatology_daily.json: ημερήσια κλιματολογία 2019–2025 για ΚΑΘΕ ένα
    από τα 37 υγρά κελιά, με παράθυρο ±5 ημερών (11 ημέρες, ίδια σύμβαση με τα MHW του a1) —
    (var, cell_id, doy) → mean, std, n, συν μηνιαία mean/std/n για ευκολία.

ΓΙΑΤΙ ΤΟ (β): το climatology.json είναι +0,88 °C ΨΥΧΡΟΤΕΡΟ από το 2019–2025 σε 12/12 μήνες
(docs/71 §1.3) και το `std` του είναι ΔΙΕΤΗΣ διασπορά μηνιαίων μέσων, όχι ημερήσια — δηλαδή ένα
κατώφλι «avg ± 2 std» πάνω του είναι κατώφλι έτους, όχι ημέρας. Το +0,88 ΞΑΝΑΫΠΟΛΟΓΙΖΕΤΑΙ εδώ και
αποθηκεύεται μέσα στο αρχείο, ώστε να μην ξαναγραφτεί ποτέ με το χέρι.

ΤΙ ΔΕΝ ΚΑΝΕΙ (κανόνας α του πλάνου, docs/README): ΔΕΝ αγγίζει το app/. Το swap του
app/src/lib/baseline σε `expected(v, cellId, doy)` είναι το J4b και προϋποθέτει την έγκριση του
patch list docs/23 §13 — που ΔΕΝ έχει δοθεί. Επίσης ΔΕΝ υλοποιεί την αρμονική πρόταση του
docs/23 §4.1 #4: καταγράφεται ως `proposed_variant` με status PROPOSED, όχι ως ενεργή τιμή.

Τρέξιμο (από οπουδήποτε):
  VENV=tools/copernicus/.venv/bin/python
  $VENV tools/build/build_climatology.py
  $VENV .../build_climatology.py --verify-only        # μόνο ο έλεγχος md5, χωρίς daily
  $VENV .../build_climatology.py --write-monthly      # ΞΑΝΑΓΡΑΦΕΙ το climatology.json (default: ΟΧΙ)

Το default ΔΕΝ γράφει το data/derived/climatology.json: το αρχείο είναι ήδη στο git και το
διαβάζει το app· η αναπαραγωγή γράφεται σε προσωρινό αρχείο και συγκρίνεται με md5.

ΠΡΟΣΟΧΗ: το Copernicus είναι ΜΟΝΤΕΛΟ (reanalysis), όχι μέτρηση — βλ. common.CAVEAT.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "analysis"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import common as C  # noqa: E402

EXT = ROOT / "data" / "external" / "copernicus"
MONTHLY = ROOT / "data" / "derived" / "climatology.json"
DAILY = ROOT / "data" / "derived" / "climatology_daily.json"

# --------------------------------------------------------------------------- (α) monthly

# Τα ΤΡΙΑ πεδία που ΔΕΝ παράγονται από τα CSV. Δίνονται ως ορίσματα ώστε η εξάρτηση να είναι ρητή:
# το script αναπαράγει το αρχείο από `data/external/` + αυτά τα τρία literals, τίποτα άλλο.
#   retrieved_at — ημερομηνία λήψης, δεν υπάρχει στα δεδομένα
#   source       — επιμελημένη πρόταση, ΑΝΘΡΩΠΙΝΗ, μη ανακτήσιμη από τα δεδομένα. ΠΡΟΣΟΧΗ: τα ids
#                  `MEDSEA_MULTIYEAR_{PHY_006_004,BGC_006_008}` είναι ids ΠΡΟΪΟΝΤΟΣ και ΔΕΝ
#                  υπάρχουν πουθενά στο tools/copernicus/fetch_thermaikos.py — εκεί ζουν τα ids
#                  DATASET (`cmems_mod_med_{phy,bgc}_my_4.2km-climatology_P1M-m`, γρ. 81/86).
#                  Άρα η γραμμή δεν επαληθεύεται από το repo· ελέγχεται μόνο από άνθρωπο.
#   note         — χειρόγραφη επιφύλαξη
LIT_RETRIEVED_AT = "2026-09-04"
LIT_SOURCE = "Copernicus Marine — MEDSEA_MULTIYEAR_{PHY_006_004,BGC_006_008} climatology P1M"
LIT_NOTE = (
    "Βορειότερο κελί με νερό στο bbox. Ο εσωτερικός μυχός (~40,6 N) είναι mask στεριάς στα 4,2 km "
    "— αυτά είναι περιφερειακή κλιματολογία, ΟΧΙ σημείο-προς-σημείο σύγκριση."
)
# A5 (docs/24 §7.1, BACKLOG B2 — έκλεισε 2026-09-07): η ΠΕΡΙΟΔΟΣ ΑΝΑΦΟΡΑΣ γράφεται μέσα στο αρχείο
# δεδομένων, όχι μόνο στη σταθερά REFERENCE_PERIOD του app. Είναι literal γιατί δεν υπάρχει στα CSV του
# προϊόντος: ταυτοποιήθηκε από το a7_clim_decomposition.csv (json − προϊόν 1993–2020 = 0,0000 °C).
LIT_REFERENCE_PERIOD = "1993-2020"
LIT_REFERENCE_PERIOD_SOURCE = "Copernicus product climatology (*_avg), ταυτοποιημένο στο a7_clim_decomposition.csv"

# Σειρά μεταβλητών όπως στο αρχείο: πρώτα οι φυσικές (phy), μετά οι βιογεωχημικές (bgc).
MONTHLY_VARS = [("thetao", "phy"), ("so", "phy"), ("mlotst", "phy"),
                ("chl", "bgc"), ("no3", "bgc"), ("o2", "bgc")]


def _clim_csv(kind: str) -> pd.DataFrame:
    """Διαβάζει ΑΠΕΥΘΕΙΑΣ το CSV (όχι μέσω του parquet cache): η αναπαραγωγή πρέπει να εξαρτάται
    μόνο από το data/external/, ώστε ένα χαλασμένο cache να μην περνά σιωπηλά τον έλεγχο."""
    df = pd.read_csv(EXT / f"climatology-{kind}" / f"climatology-{kind}.csv", parse_dates=["time"])
    df["month"] = df["time"].dt.month
    return df


def build_monthly(retrieved_at: str = LIT_RETRIEVED_AT, source: str = LIT_SOURCE,
                  note: str = LIT_NOTE) -> tuple[dict, dict]:
    """Ξαναχτίζει το περιεχόμενο του climatology.json. Επιστρέφει (obj, diagnostics)."""
    phy, bgc = _clim_csv("phy"), _clim_csv("bgc")

    # Ποια γραμμή; Η βορειότερη γραμμή με έστω ένα υγρό κελί — αυτό ΟΡΙΖΕΙ το cell_lat, δεν το
    # αντιγράφει από το json (αλλιώς το script θα αναπαρήγαγε τον εαυτό του).
    wet = phy.dropna(subset=["thetao_avg"])
    cell_lat = float(wet["latitude"].max())
    depth = sorted(phy["depth"].dropna().unique())
    if len(depth) != 1:
        raise RuntimeError(f"climatology-phy: περίμενα ένα επίπεδο βάθους, βρήκα {depth}")
    depth_level_m = float(depth[0])

    row_phy = phy[phy["latitude"] == cell_lat].dropna(subset=["thetao_avg"])
    row_bgc = bgc[bgc["latitude"] == cell_lat].dropna(subset=["chl_avg"])
    lons = sorted(round(float(x), 6) for x in row_phy["longitude"].unique())
    if sorted(round(float(x), 6) for x in row_bgc["longitude"].unique()) != lons:
        raise RuntimeError("phy και bgc δεν έχουν το ίδιο σύνολο υγρών κελιών στη γραμμή")
    cell_ids = sorted(C.cell_id_of(pd.Series([cell_lat] * len(lons)), pd.Series(lons)).tolist())

    months = list(range(1, 13))
    vars_out: dict[str, dict] = {}
    for var, kind in MONTHLY_VARS:
        src = row_phy if kind == "phy" else row_bgc
        for stat in ("avg", "std"):
            col = f"{var}_{stat}"
            m = src.groupby("month")[col].mean().reindex(months)
            if m.isna().any():
                raise RuntimeError(f"{col}: λείπουν μήνες {list(m[m.isna()].index)}")
            vars_out.setdefault(var, {})[stat] = [round(float(x), 3) for x in m.to_numpy()]

    obj = {
        "source": source,
        "retrieved_at": retrieved_at,
        "reference_period": LIT_REFERENCE_PERIOD,
        "reference_period_source": LIT_REFERENCE_PERIOD_SOURCE,
        "depth_level_m": depth_level_m,
        "cell_lat": cell_lat,
        "cell_ids": cell_ids,
        "note": note,
        "months": months,
        "vars": vars_out,
    }
    diag = {"cell_lat": cell_lat, "cell_ids": cell_ids, "lons": lons, "n_cells": len(lons)}
    return obj, diag


def monthly_text(obj: dict) -> str:
    """Ακριβώς η σειριοποίηση του υπάρχοντος αρχείου: indent=1, ensure_ascii=False, ΧΩΡΙΣ
    τελικό newline. Ελεγμένο με md5 (βλ. build_test.py)."""
    return json.dumps(obj, ensure_ascii=False, indent=1)


def md5_of(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------- (β) daily

Y0, Y1 = C.FULL_YEARS                      # 2019–2025 πλήρη έτη (το 2026 φτάνει ως 31/7)
DAILY_VARS = ["thetao", "so", "chl", "o2", "ph", "mlotst"]
HALF_WINDOW = 5                            # ±5 ημέρες → παράθυρο 11 ημερών
N_DOY = 366


def doy366(idx: pd.DatetimeIndex) -> np.ndarray:
    """Day-of-year 1..366 όπου η 60ή είναι ΠΑΝΤΑ η 29η Φεβρουαρίου (υπάρχει μόνο σε δίσεκτα έτη)
    και η 61η πάντα η 1η Μαρτίου. Ίδια σύμβαση με tools/analysis/a1_seasonal.py:217 — ώστε η
    κλιματολογία εδώ και τα marine heatwaves του a1 να μιλούν για την ίδια «ημέρα»."""
    return (idx.dayofyear + ((~idx.is_leap_year) & (idx.month > 2)).astype(int)).to_numpy()


def _doy_stats(df: pd.DataFrame, var: str, cell_ids: list[str]) -> dict[str, dict]:
    """Για κάθε κελί: πίνακες [366] με mean/std/n πάνω σε παράθυρο ±HALF_WINDOW ημερών × 7 έτη.

    Υλοποίηση: πίνακας A[cell, doy, year] με NaN όπου η ημέρα δεν υπάρχει (doy 60 σε μη δίσεκτα),
    μετά «στοίβα» 11 κυκλικών ολισθήσεων → W[cell, doy, 11*years] και nanmean/nanstd πάνω του.
    Κυκλικό: η 1η Ιανουαρίου δανείζεται από το τέλος Δεκεμβρίου."""
    years = list(range(Y0, Y1 + 1))
    A = np.full((len(cell_ids), N_DOY, len(years)), np.nan)
    A[df["_ci"].to_numpy(), df["_doy"].to_numpy() - 1, df["_yi"].to_numpy()] = df[var].to_numpy()

    # Έλεγχος: κάθε κελί πρέπει να έχει τιμή σε κάθε (υπαρκτή) ημέρα — το PROFILE.md λέει 0 NaN
    # μέσα στα υγρά κελιά. Αν κάτι λείπει, θέλουμε να το δούμε, όχι να το εξομαλύνουμε.
    expected_days = sum(366 if (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)) else 365 for y in years)
    got = int(np.isfinite(A).sum(axis=(1, 2)).min())
    if got != expected_days:
        raise RuntimeError(f"{var}: κελί με {got} ημέρες αντί για {expected_days} στο {Y0}–{Y1}")

    W = np.concatenate([np.roll(A, -off, axis=1) for off in range(-HALF_WINDOW, HALF_WINDOW + 1)], axis=2)
    n = np.isfinite(W).sum(axis=2)
    with np.errstate(invalid="ignore"):
        mean = np.nanmean(W, axis=2)
        std = np.nanstd(W, axis=2, ddof=1)          # δειγματική std, όπως το pandas
    return {"mean": mean, "std": std, "n": n}


def _round_list(a: np.ndarray) -> list:
    """3 δεκαδικά· NaN → null (δεν υπάρχει NaN στο JSON)."""
    return [None if not np.isfinite(x) else round(float(x), 3) for x in a]


def build_daily(monthly_obj: dict) -> tuple[dict, dict]:
    """Επιστρέφει (meta, cells) — χωριστά, γιατί γράφονται με διαφορετικό formatting."""
    cells_df = C.cells()
    cell_ids = list(cells_df["cell_id"])
    latlon = {r.cell_id: (round(float(r.lat), 6), round(float(r.lon), 6))
              for r in cells_df.itertuples(index=False)}

    out: dict[str, dict] = {c: {"lat": latlon[c][0], "lon": latlon[c][1], "vars": {}} for c in cell_ids}
    ci = {c: k for k, c in enumerate(cell_ids)}
    yi = {y: k for k, y in enumerate(range(Y0, Y1 + 1))}

    for var in DAILY_VARS:
        d = C.load(var)
        d = d[d["time"].dt.year.between(Y0, Y1)].copy()
        d["_ci"] = d["cell_id"].map(ci).astype(int)
        d["_yi"] = d["time"].dt.year.map(yi).astype(int)
        d["_doy"] = doy366(pd.DatetimeIndex(d["time"]))
        st = _doy_stats(d, var, cell_ids)

        mon = C.seasonal_climatology(d, var).set_index(["cell_id", "month"])
        for c in cell_ids:
            k = ci[c]
            mm = mon.loc[c].reindex(range(1, 13))
            out[c]["vars"][var] = {
                "unit": C.UNITS[var],
                "doy_mean": _round_list(st["mean"][k]),
                "doy_std": _round_list(st["std"][k]),
                "doy_n": [int(x) for x in st["n"][k]],
                "month_mean": _round_list(mm["mean"].to_numpy()),
                "month_std": _round_list(mm["std"].to_numpy()),
                "month_n": [int(x) for x in mm["n"].to_numpy()],
            }
        del d, st, mon

    meta = _meta(monthly_obj, cell_ids)
    return meta, out


def bias_vs_monthly(monthly_obj: dict) -> dict:
    """ΞΑΝΑΫΠΟΛΟΓΙΖΕΙ το +0,88 °C του docs/71 §1.3, ώστε να μην ξαναγραφτεί με το χέρι.

    Ορισμός (ΑΚΡΙΒΩΣ ίδιος με tools/analysis/a1_seasonal.py Q4 → a1_clim_bias.csv, ώστε ο αριθμός
    να είναι επαληθεύσιμος από δύο ανεξάρτητα scripts): ημερήσιος μέσος των 4 κελιών της γραμμής
    → μηνιαίος μέσος ΑΝΑ ΕΤΟΣ → μέσος των 7 ετών (ίσο βάρος ανά έτος) → μείον το `avg` του json →
    μέσος στους 12 μήνες.

    ΟΧΙ ο μέσος των παραθυρωμένων doy: το παράθυρο ±5 ημ. ανακατανέμει βάρος στα άκρα των μηνών,
    άρα είναι άλλο μέγεθος. Αποθηκεύεται και ο απλός pooled-daily μέσος (`bias_mean_pooled_daily`)
    για να φαίνεται η διαφορά των δύο ορισμών — 29 Φεβ σε 2 από 7 έτη, ~0,006 °C στον Φεβρουάριο."""
    out: dict[str, dict] = {}
    for var in ("thetao", "so"):
        d = C.at(C.load(var), "clim_cell")
        d = d[d["time"].dt.year.between(Y0, Y1)]
        s = d.groupby("time")[var].mean()                                   # ημερήσιος μέσος 4 κελιών
        ym = s.groupby([s.index.year, s.index.month]).mean()                # μηνιαίος μέσος ανά έτος
        m = ym.groupby(level=1).mean().reindex(range(1, 13)).to_numpy()     # ίσο βάρος ανά έτος
        pooled = s.groupby(s.index.month).mean().reindex(range(1, 13)).to_numpy()
        avg = np.asarray(monthly_obj["vars"][var]["avg"], dtype=float)
        b = m - avg
        out[var] = {
            "unit": C.UNITS[var],
            "monthly_mean_2019_2025": [round(float(x), 4) for x in m],
            "climatology_json_avg": monthly_obj["vars"][var]["avg"],
            "bias_by_month": [round(float(x), 4) for x in b],
            "bias_mean": round(float(b.mean()), 4),
            "bias_mean_pooled_daily": round(float((pooled - avg).mean()), 4),
            "months_positive": int((b > 0).sum()),
        }
    return out


def _meta(monthly_obj: dict, cell_ids: list[str]) -> dict:
    return {
        "generator": "tools/build/build_climatology.py",
        "generated_from": [
            "data/external/copernicus/{temperature,salinity,chlorophyll,oxygen,ph,mixedlayer}/*.csv "
            "— ΜΕΣΩ tools/analysis/common.py load(), δηλαδή μέσω του parquet cache "
            "data/derived/cache/*.parquet όταν αυτό υπάρχει (παράγεται από τα ίδια CSV· "
            "επαληθευμένο ότι δίνει ίδια bytes με κρύο cache)",
            "data/derived/climatology.json (μόνο για τον υπολογισμό του bias)",
            "tools/analysis/common.py (load, cells, seasonal_climatology, CELLS)",
        ],
        "deterministic": True,
        # Το md5 ΔΕΝ γράφεται εδώ: θα ήταν αυτοαναφορικό (θα άλλαζε το ίδιο το αρχείο).
        "deterministic_note": (
            "Ίδια bytes σε δεύτερο τρέξιμο ΚΑΙ με σβησμένο data/derived/cache/ (ελεγμένο 2026-09-06· "
            "ο έλεγχος T8 του build_test.py το ξανατρέχει με ζεστό cache)."
        ),
        "period": f"{Y0}-01-01 … {Y1}-12-31 (πλήρη έτη)",
        "n_years": Y1 - Y0 + 1,
        "excluded": "2026-01-01 … 2026-07-31 — μερικό έτος, θα έγερνε τον εποχικό κύκλο (docs/71 §0)",
        "window": {
            "half_width_days": HALF_WINDOW,
            "width_days": 2 * HALF_WINDOW + 1,
            "wrap": "κυκλικό στο 366 — η 1η Ιαν δανείζεται από το τέλος Δεκ",
            "note": (
                "Παράθυρο ±5 ημερών γύρω από κάθε day-of-year, σε ΟΛΑ τα έτη: n = 11 × 7 = 77 τιμές "
                "ανά doy. Ίδιο παράθυρο με τα marine heatwaves του a1 (Hobday et al. 2016)."
            ),
        },
        "doy_convention": {
            "range": "1…366",
            "rule": "η 60ή = 29 Φεβ (μόνο σε δίσεκτα), η 61η = 1 Μαρ πάντα",
            "code_ref": "tools/analysis/a1_seasonal.py:217 doy366()",
            "doy_60_note": (
                "Στο doy 60 το n είναι μικρότερο (72 αντί 77): η 29η Φεβ υπάρχει μόνο σε 2 από τα 7 "
                "έτη (2020, 2024). ΔΕΝ είναι σφάλμα δεδομένων."
            ),
        },
        "variables": DAILY_VARS,
        "units": {v: C.UNITS[v] for v in DAILY_VARS},
        "depth_level_m": C.DEPTH_M,
        "cells": {
            "n": len(cell_ids),
            "id_scheme": "r{i}c{j} — i γραμμή από νότο (0 = 40,3125 N), j στήλη από δύση (0 = 22,5 E)",
            "geometry": "data/derived/geometry.json (grid_cells)",
        },
        "rounding": "mean/std στα 3 δεκαδικά (μέγεθος αρχείου)· n ακέραιο",
        "std_meaning": (
            "ΠΡΟΣΟΧΗ — τι ΕΙΝΑΙ το doy_std: η δειγματική τυπική απόκλιση των 77 ΗΜΕΡΗΣΙΩΝ τιμών του "
            "παραθύρου. Περιέχει ΜΑΖΙ (α) την κλίση της εποχής μέσα στις 11 ημέρες, (β) τη διετήσια "
            "διακύμανση των 7 ετών και (γ) την καθαρά ημερήσια διασπορά. ΔΕΝ είναι το ίδιο μέγεθος με "
            "το `std` του climatology.json, που είναι διασπορά ΜΗΝΙΑΙΩΝ ΜΕΣΩΝ (διετήσια) — γι' αυτό ένα "
            "«avg ± 2 std» πάνω στο παλιό αρχείο είναι κατώφλι έτους, όχι ημέρας (docs/71 §1.3). "
            "Το month_std είναι διασπορά ημερήσιων τιμών μέσα στον μήνα (common.seasonal_climatology) "
            "— ούτε αυτό είναι διετήσιο."
        ),
        "land_mask_caveat": C.CAVEAT,
        "bias_vs_climatology_json": {
            "definition": (
                "ημερήσιος μέσος των 4 κελιών του climatology.json (r04c04…r04c07, 40,479 N) → "
                "μηνιαίος μέσος ανά έτος → μέσος των 7 ετών (ίσο βάρος ανά έτος) → μείον το avg του "
                "json. Ίδιος ορισμός με tools/analysis/a1_seasonal.py Q4 → a1_clim_bias.csv."
            ),
            "doc_ref": "docs/71-patterns-2019-2026.md §1.3 (+0,88 °C για thetao)",
            "why_stored": (
                "Για να μην ξαναγραφτεί ποτέ ο αριθμός με το χέρι: ο κώδικας που τον χρειάζεται τον "
                "διαβάζει από εδώ."
            ),
            "cell_ids": list(C.CELLS["clim_cell"]["cell_ids"]),
            "values": bias_vs_monthly(monthly_obj),
        },
        "status": {
            "state": "BUILT — δεν είναι σε χρήση από το app",
            "note": (
                "Το app/src/lib/baseline διαβάζει ακόμη το μηνιαίο climatology.json. Το swap σε "
                "expected(v, cellId, doy) είναι το J4b και προϋποθέτει την έγκριση του patch list "
                "docs/23 §13 — ΔΕΝ έχει δοθεί (κανόνας α του πλάνου, docs/README)."
            ),
        },
        "proposed_variant": {
            "status": "PROPOSED — εκκρεμεί η έγκριση του patch list docs/23 §13",
            "method": "2 αρμονικές προσαρμοσμένες στο a1_seasonal_cycle.csv, ανά κελί",
            "doc_ref": "docs/23-models-and-ai.md §4.1 #4 και §10 J4· docs/71 P-10",
            "note": (
                "ΔΕΝ υλοποιείται εδώ. Αυτό το αρχείο κρατά την ΕΜΠΕΙΡΙΚΗ κλιματολογία παραθύρου — "
                "ίδια μέθοδος με τα MHW του a1, χωρίς παραδοχή σχήματος."
            ),
        },
        "source_datasets": [
            "cmems_mod_med_phy-temp_my_4.2km_P1D-m (thetao)",
            "cmems_mod_med_phy-sal_my_4.2km_P1D-m (so)",
            "cmems_mod_med_bgc-plankton_my_4.2km_P1D-m (chl)",
            "cmems_mod_med_bgc-bio_my_4.2km_P1D-m (o2)",
            "cmems_mod_med_bgc-car_my_4.2km_P1D-m (ph)",
            "cmems_mod_med_phy-mld_my_4.2km_P1D-m (mlotst)",
        ],
        "schema": {
            "lookup": "cells[cell_id].vars[var].doy_mean[doy-1] → mean· ίδιο index για doy_std, doy_n",
            "monthly": (
                "cells[cell_id].vars[var].month_mean[month-1] → mean· ίδιο για month_std, month_n. "
                "Ορισμός: pooled ημερήσιες τιμές του μήνα σε 7 έτη (common.seasonal_climatology) — "
                "ΟΧΙ μέσος των ετήσιων μηνιαίων μέσων, που είναι ο ορισμός του a1_seasonal_cycle.csv "
                "και του bias παρακάτω. Διαφέρουν μόνο στον Φεβρουάριο (29 Φεβ σε 2 από 7 έτη), ~0,006 °C."
            ),
            "null": "null σημαίνει «δεν υπάρχει τιμή» (δεν εμφανίζεται σε αυτό το build: n > 0 παντού)",
        },
    }


def daily_text(meta: dict, cells: dict) -> str:
    """Το _meta με indent (διαβάζεται από άνθρωπο), κάθε κελί σε ΜΙΑ συμπαγή γραμμή (διαβάζεται
    από git diff: αλλαγμένο κελί = μία αλλαγμένη γραμμή, αντί για 30.000). Το αποτέλεσμα
    ελέγχεται με round-trip πριν γραφτεί."""
    meta_txt = json.dumps(meta, ensure_ascii=False, indent=1).replace("\n", "\n ")
    rows = [
        f"  {json.dumps(cid)}: {json.dumps(block, ensure_ascii=False, separators=(',', ':'))}"
        for cid, block in cells.items()
    ]
    text = '{\n "_meta": ' + meta_txt + ',\n "cells": {\n' + ",\n".join(rows) + "\n }\n}\n"
    obj = {"_meta": meta, "cells": cells}
    if json.loads(text) != json.loads(json.dumps(obj)):
        raise RuntimeError("η χειροκίνητη σειριοποίηση του climatology_daily.json δεν κάνει round-trip")
    return text


# --------------------------------------------------------------------------- main
def verify_monthly(write: bool = False) -> tuple[bool, str, str]:
    obj, diag = build_monthly()
    text = monthly_text(obj)
    got = md5_of(text)
    have = hashlib.md5(MONTHLY.read_bytes()).hexdigest() if MONTHLY.exists() else "(δεν υπάρχει)"
    same = got == have

    print("── (α) αναπαραγωγή του climatology.json ─────────────────────────────")
    print(f"  γραμμή κελιών: lat {diag['cell_lat']}, {diag['n_cells']} υγρά κελιά "
          f"{diag['cell_ids']} (lon {diag['lons'][0]}–{diag['lons'][-1]} E)")
    print("  ΕΠΑΛΗΘΕΥΣΗ: οι 12 τιμές κάθε var = ΜΕΣΟΣ ΟΡΟΣ αυτών των 4 κελιών, round(x, 3).")
    print(f"  md5 αναπαραγωγής : {got}")
    print(f"  md5 στο repo     : {have}")
    print(f"  → {'ΤΑΥΤΟΣΗΜΑ (byte-identical)' if same else '*** ΔΙΑΦΟΡΑ ***'}")
    print("  Μη παραγώγιμα από τα CSV (δίνονται ως literals/args): retrieved_at, source, note.")

    if not same:
        tmp = Path(tempfile.gettempdir()) / "climatology.rebuilt.json"
        tmp.write_text(text, encoding="utf-8")
        print(f"  γράφτηκε για diff: {tmp}")
    if write:
        MONTHLY.write_text(text, encoding="utf-8")
        print(f"  ΓΡΑΦΤΗΚΕ (--write-monthly): {MONTHLY.relative_to(ROOT)}")
    return same, got, have


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--verify-only", action="store_true", help="μόνο ο έλεγχος (α), χωρίς το daily")
    p.add_argument("--write-monthly", action="store_true",
                   help="ξαναγράφει το data/derived/climatology.json (default: ΟΧΙ — είναι ήδη στο git)")
    p.add_argument("--retrieved-at", default=LIT_RETRIEVED_AT)
    a = p.parse_args()

    same, _, _ = verify_monthly(write=a.write_monthly)
    if a.verify_only:
        sys.exit(0 if same else 1)

    print()
    print("── (β) climatology_daily.json ───────────────────────────────────────")
    monthly_obj, _ = build_monthly(retrieved_at=a.retrieved_at)
    meta, cells = build_daily(monthly_obj)
    text = daily_text(meta, cells)
    DAILY.write_text(text, encoding="utf-8")
    size = len(text.encode("utf-8"))

    b = meta["bias_vs_climatology_json"]["values"]
    print(f"  κελιά: {len(cells)}  μεταβλητές: {', '.join(DAILY_VARS)}  doy: {N_DOY}")
    print(f"  περίοδος: {meta['period']}  παράθυρο: {meta['window']['width_days']} ημ.")
    n0 = cells[next(iter(cells))]["vars"]["thetao"]["doy_n"]
    print(f"  n ανά doy: {min(n0)}…{max(n0)}  (doy 60 = 29 Φεβ → {n0[59]})")
    for v in ("thetao", "so"):
        print(f"  bias vs climatology.json — {v}: μέσος {b[v]['bias_mean']:+.4f} {b[v]['unit']} "
              f"(pooled-daily {b[v]['bias_mean_pooled_daily']:+.4f}), θετικό σε "
              f"{b[v]['months_positive']}/12 μήνες")
        print(f"      ανά μήνα: {b[v]['bias_by_month']}")
    print(f"  → {DAILY.relative_to(ROOT)}  ({size:,} bytes = {size / 1024 / 1024:.2f} MB)")
    print()
    print("ΥΠΕΝΘΥΜΙΣΗ: το swap στο app/src/lib/baseline είναι J4b — μετά την έγκριση του patch list (23 §13).")
    sys.exit(0 if same else 1)


if __name__ == "__main__":
    main()
