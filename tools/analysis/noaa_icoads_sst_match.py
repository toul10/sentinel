#!/usr/bin/env python3
"""
SST ΠΛΟΙΩΝ (ICOADS) ΕΝΑΝΤΙ ΤΟΥ ΚΕΛΙΟΥ ΤΟΥ `/climate` — έλεγχος ΣΤΑΘΜΗΣ, όχι τάσης.

ΓΙΑΤΙ ΥΠΑΡΧΕΙ. Η σελίδα `/climate` γράφει «Σύγκριση με όργανο στο νερό που να κρίνει την τάση δεν
υπάρχει ακόμη», και εξηγεί γιατί η σύγκριση με δορυφορικό SST δεν είναι ανεξάρτητη: το reanalysis
αφομοιώνει δορυφορικό SST. Το αρχείο ICOADS (D-55) δίνει την πρώτη ΑΝΕΞΑΡΤΗΤΗ in-situ σύγκριση που
έχει το έργο για το κελί `r04c07`.

ΓΙΑΤΙ ΕΙΝΑΙ ΑΝΕΞΑΡΤΗΤΗ — ΚΑΙ ΠΟΙΟ ΚΟΜΜΑΤΙ ΔΕΝ ΕΙΝΑΙ. Κατά το PUM του προϊόντος
(CMEMS-MED-PUM-006-004, «Assimilated observations», ανακτήθηκε 2026-09-16) το reanalysis αφομοιώνει
«In-situ vertical profiles of Temperature and Salinity from CTDs, XBTs, MBTs, bottles, ARGO floats;
Sea Level Anomaly», και η SST μπαίνει ΜΟΝΟ μέσω διόρθωσης θερμικής ροής προς δορυφορικά OA-SST.
Επιφανειακές αναφορές ΠΛΟΙΩΝ δεν είναι στη λίστα. ΑΛΛΑ το ICOADS περιέχει και επιφανειακές τιμές από
ΠΡΟΦΙΛ: κατά τον πίνακα PT του IMMA (R3.0-imma1_short.pdf, NCEI) οι τύποι 10 (bottle / low-res CTD),
11 (MBT), 12 (XBT), 17 (high-res CTD/XCTD) είναι ακριβώς τα είδη που αφομοιώνονται. Αυτά ΔΕΝ είναι
ανεξάρτητα και ΔΕΝ μπαίνουν στο κύριο αποτέλεσμα — δίνονται χωριστά, ως έλεγχος συνέπειας.
Ανεξάρτητες: PT 0 (US Navy/deck log/άγνωστο — «probably should be regarded as equivalent to ship
data»), 1 (εμπορικό), 5 (πλοίο).

ΤΙ ΜΕΤΡΑ. Για κάθε ΗΜΕΡΑ με αναφορά πλοίου μέσα σε απόσταση d από το κέντρο του κελιού: διάμεσος SST
των πλοίων εκείνης της ημέρας ΜΕΙΟΝ ημερήσιος μέσος `thetao` του κελιού (1,02 m). Στατιστικά ΑΝΑ
ΗΜΕΡΑ (όχι ανά αναφορά: 50 αναφορές ενός πλοίου την ίδια μέρα είναι μία ανεξάρτητη πληροφορία).
Τέσσερις ζώνες 5/10/15/20 km, ώστε να φαίνεται το αντάλλαγμα πλήθους–αντιπροσωπευτικότητας.

ΤΙ ΔΕΝ ΜΕΤΡΑ — ΚΑΙ ΠΟΤΕ ΔΕΝ ΘΑ ΓΡΑΨΕΙ.
  • ΤΑΣΗ. Οι ημέρες συγκεντρώνονται στη δεκαετία του '90 και σχεδόν λείπουν 2003–2018. Μια κλίση πάνω
    σε αυτό το δείγμα μετρά πότε πέρασαν πλοία, όχι το νερό. Το artefact δεν έχει πεδίο τάσης.
  • ΣΦΑΛΜΑ ΤΟΥ ΜΟΝΤΕΛΟΥ ΣΕ ΚΑΘΑΡΗ ΜΟΡΦΗ. Η διαφορά περιέχει: μέθοδο πλοίου (κουβάς ψύχεται, εισαγωγή
    μηχανής θερμαίνει — άγνωστη ανά αναφορά), στιγμιαία τιμή έναντι ημερήσιου μέσου, βάθος πρόσληψης
    έναντι 1,02 m, και απόσταση πλοίου–κέντρου κελιού με θέση στρογγυλεμένη σε 0,1° (~11 km).

ΧΡΗΣΗ:  noaa_icoads_sst_match.py      → data/derived/noaa_icoads_sst_match.json
Διαβάζει: data/external/noaa/icoads/archive/*.parquet (D-55),
          data/external/copernicus/temperature-history/*.csv + temperature/temperature.csv (reanalysis).
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "analysis"))
sys.path.insert(0, str(ROOT / "tools" / "noaa"))
import common as C  # noqa: E402
import ghcnh as G  # noqa: E402

OUT = ROOT / "data" / "derived" / "noaa_icoads_sst_match.json"
ICOADS = ROOT / "data" / "external" / "noaa" / "icoads" / "archive"
MODEL_FILES = sorted(glob.glob(str(ROOT / "data/external/copernicus/temperature-history/*.csv"))) + \
    [str(ROOT / "data/external/copernicus/temperature/temperature.csv")]

# Το κελί της σελίδας (`longterm.ts` → CELL, `a7_annual_means.csv` inner_nearest).
CELL_ID, CELL_LAT, CELL_LON = "r04c07", 40.4792, 22.7917
TIERS_KM = (5, 10, 15, 20)
SHIP_PT = {"0", "1", "5"}
PROFILE_PT = {"10", "11", "12", "17"}
BOOT = 5000

# ΔΙΟΡΘΩΣΕΙΣ ΜΕΤΑ ΤΟΝ ΕΛΕΓΧΟ ΠΡΙΝ ΤΗ ΔΗΜΟΣΙΕΥΣΗ (2026-09-16). Η πρώτη εκδοχή είχε τέσσερα ελαττώματα που
# βρήκαν ανεξάρτητοι ελεγκτές· οι αριθμοί της δεν δημοσιεύτηκαν ποτέ. Η ζώνη της σελίδας (10 km) ΔΕΝ άλλαξε.
#  1. ΒΑΘΟΣ. Το history CSV έχει ΔΥΟ επίπεδα (1,0182 και 3,1657 m, 11.688 ημέρες το καθένα) και το
#     `drop_duplicates(keep="last")` κρατούσε τα 3,17 m για όλο το 1987–2018. Τώρα `common.DEPTH_M`,
#     όπως το `a7_longterm.py`, με έλεγχο ότι το επίπεδο υπάρχει.
#  2. ΚΛΕΙΣΤΑ ΕΤΗ. Το D-56 ορίζει ότι κάθε παράγωγο χρησιμοποιεί μόνο κλειστά έτη, και η κάρτα 1 της ίδιας
#     σελίδας λέει ότι από 01/08/2025 το προϊόν είναι interim, με άλλο DOI. Τέλος: 2025-07-31.
#  3. ΑΝΕΞΑΡΤΗΣΙΑ ΑΝΑ ΗΜΕΡΑ. Ένα ερευνητικό σκάφος (π.χ. SXYY, R/V ΑΙΓΑΙΟ) δηλώνεται PT 5 αλλά την ίδια
#     μέρα κάνει και καταδύσεις CTD, που το μοντέλο αφομοιώνει. Ημέρα πλοίου με αναφορά ΠΡΟΦΙΛ μέσα σε
#     PROFILE_EXCLUSION_KM από το κελί, ±1 ημέρα, ΑΦΑΙΡΕΙΤΑΙ — και μετριέται πόσες αφαιρέθηκαν.
#  4. ΔΙΑΣΤΗΜΑ. Οι ημέρες έρχονται σε πλόες του ίδιου πλοίου. Το bootstrap αναδειγματοληπτεί ΟΜΑΔΕΣ
#     (πλοίο × μήνας), όχι ημέρες — αλλιώς το διάστημα είναι στενότερο απ' όσο δικαιολογεί το δείγμα.
LAST_DAY = "2025-07-31"
PROFILE_EXCLUSION_KM = 20.0
PROFILE_EXCLUSION_DAYS = 1


def model_series(last_day: str = LAST_DAY) -> pd.Series:
    """Ημερήσια `thetao` του κελιού r04c07 στο βάθος `common.DEPTH_M`, ως το `last_day`."""
    parts = []
    for f in MODEL_FILES:
        for chunk in pd.read_csv(f, usecols=["depth", "latitude", "longitude", "time", "thetao"],
                                 chunksize=500_000):
            m = (chunk["latitude"].sub(CELL_LAT).abs() < 0.01) & \
                (chunk["longitude"].sub(CELL_LON).abs() < 0.01) & \
                (chunk["depth"].sub(C.DEPTH_M).abs() < 1e-3)
            if m.any():
                parts.append(chunk.loc[m, ["depth", "time", "thetao"]])
    s = pd.concat(parts).dropna()
    depths = s["depth"].unique()
    if len(depths) != 1:
        raise ValueError(f"απρόσμενα επίπεδα βάθους για το κελί: {depths}")
    s["time"] = s["time"].astype(str).str[:10]
    if s["time"].duplicated().any():
        raise ValueError("διπλή ημέρα στο ίδιο βάθος — τα δύο downloads επικαλύπτονται")
    s = s[s["time"] <= last_day]
    return s.set_index("time")["thetao"].astype(float)


def ship_reports() -> pd.DataFrame:
    frames = [pd.read_parquet(p) for p in sorted(ICOADS.glob("*.parquet"))]
    df = pd.concat(frames, ignore_index=True)
    s = df[(df["variable"] == "SEA_SURF_TEMP") & df["value"].notna()].copy()
    s["d_cell_km"] = [round(G.dist_km(CELL_LAT, CELL_LON, a, b), 2)
                      for a, b in zip(s["latitude"], s["longitude"])]
    s["day"] = s["observed_at"].astype(str).str[:10]
    s["pt"] = s["platform_type"].astype(str)
    s["group"] = np.where(s["pt"].isin(SHIP_PT), "ship",
                          np.where(s["pt"].isin(PROFILE_PT), "profile", "other"))
    return s


def boot_ci(x: np.ndarray, clusters: np.ndarray, key: str, seed_tag: str = "") -> list[float] | None:
    """Percentile bootstrap του διαμέσου με αναδειγματοληψία ΟΜΑΔΩΝ (πλοίο × μήνας)."""
    groups = [x[clusters == c] for c in np.unique(clusters)]
    if len(x) < 5 or len(groups) < 5:
        return None
    r = C.rng("noaa_icoads_sst_match", key, seed_tag) if seed_tag else C.rng("noaa_icoads_sst_match", key)
    meds = np.empty(BOOT)
    for b in range(BOOT):
        pick = r.integers(0, len(groups), size=len(groups))
        meds[b] = np.median(np.concatenate([groups[i] for i in pick]))
    return [round(float(np.percentile(meds, 2.5)), 3), round(float(np.percentile(meds, 97.5)), 3)]


def profile_days(reports: pd.DataFrame) -> set[str]:
    """Ημέρες (±PROFILE_EXCLUSION_DAYS) με αναφορά ΠΡΟΦΙΛ κοντά στο κελί — ύποπτες για αφομοίωση."""
    p = reports[(reports["group"] == "profile") & (reports["d_cell_km"] <= PROFILE_EXCLUSION_KM)]
    out: set[str] = set()
    for d in pd.to_datetime(p["day"].unique()):
        for k in range(-PROFILE_EXCLUSION_DAYS, PROFILE_EXCLUSION_DAYS + 1):
            out.add((d + pd.Timedelta(days=k)).strftime("%Y-%m-%d"))
    return out


def match(reports: pd.DataFrame, model: pd.Series, km: float, group: str, key: str,
          dups: set[str] | None = None, exclude_days: set[str] | None = None) -> dict:
    r = reports[(reports["d_cell_km"] <= km) & (reports["group"] == group)]
    if dups is not None:
        r = r[r["dup_status"].astype(str).isin(dups)]
    r = r[r["day"].isin(model.index)]
    removed = {}
    if exclude_days:
        gone = r[r["day"].isin(exclude_days)]
        removed = {"days": int(gone["day"].nunique()),
                   "platforms": sorted(gone["platform"].astype(str).unique().tolist())}
        r = r[~r["day"].isin(exclude_days)]
    if r.empty:
        return {"days": 0, "reports": 0, "removed_profile_coincident": removed}
    daily = r.groupby("day").agg(ship_sst=("value", "median"), reports=("value", "size"),
                                 platforms=("platform", "nunique"),
                                 lead=("platform", lambda s: s.astype(str).value_counts().index[0]))
    daily["model_sst"] = model.loc[daily.index].values
    daily["diff"] = daily["ship_sst"] - daily["model_sst"]
    d = daily["diff"].to_numpy()
    clusters = (daily["lead"] + "|" + daily.index.str[:7]).to_numpy()
    years = sorted({int(x[:4]) for x in daily.index})
    decade = pd.Series([f"{int(x[:4]) // 10 * 10}s" for x in daily.index]).value_counts().sort_index()
    season = pd.Series(pd.to_datetime(daily.index).month, index=daily.index).map(
        lambda m: "DJF" if m in (12, 1, 2) else "MAM" if m in (3, 4, 5) else "JJA" if m in (6, 7, 8) else "SON")
    by_season = {k: {"days": int(len(g)), "median_diff_c": round(float(g.median()), 3)}
                 for k, g in daily["diff"].groupby(season)}
    return {
        # ΚΑΤΑ ΕΠΟΧΗ, γιατί ο συνολικός διάμεσος ΚΡΥΒΕΙ αντίθετα πρόσημα: μετρήθηκε (10 km) καλοκαίρι
        # +1,17 °C (πλοία πιο ζεστά) και φθινόπωρο −0,84 °C, που αλληλοαναιρούνται. Χωρίς αυτό, το
        # «διάμεσος ≈ 0» θα διαβαζόταν ως «το μοντέλο συμφωνεί με τα πλοία».
        "by_season": by_season,
        "days": int(len(daily)),
        "reports": int(daily["reports"].sum()),
        "platforms": int(r["platform"].nunique()),
        "years": len(years), "first_day": daily.index.min(), "last_day": daily.index.max(),
        "days_by_decade": {k: int(v) for k, v in decade.items()},
        "median_diff_c": round(float(np.median(d)), 3),
        "median_diff_ci95_c": boot_ci(d, clusters, key),
        "ci_method": "percentile bootstrap του διαμέσου, αναδειγματοληψία ομάδων πλοίο×μήνας",
        "clusters": int(len(np.unique(clusters))),
        "removed_profile_coincident": removed,
        "mean_diff_c": round(float(np.mean(d)), 3),
        "mae_c": round(float(np.mean(np.abs(d))), 3),
        "iqr_diff_c": [round(float(np.percentile(d, 25)), 3), round(float(np.percentile(d, 75)), 3)],
        "share_days_ship_warmer": round(float(np.mean(d > 0)), 3),
        "median_distance_to_cell_km": round(float(r["d_cell_km"].median()), 1),
    }


def robustness(rep: pd.DataFrame, model: pd.Series, model_ext: pd.Series, km: float) -> dict:
    """ΠΡΟΚΑΘΟΡΙΣΜΕΝΕΣ παραλλαγές της ζώνης της σελίδας — για να φανεί αν το αποτέλεσμα αντέχει.

    Γράφτηκε ΜΕΤΑ τον έλεγχο που έδειξε ότι, με τις διορθώσεις, το αν το διάστημα περιέχει το μηδέν εξαρτάται
    από επιλογές. Η σελίδα λέει το ΕΥΡΟΣ αυτών των παραλλαγών, όχι το αποτέλεσμα μιας επιλεγμένης.
      main                     αποκλεισμός ημερών με προφίλ, ως 2025-07-31, bootstrap ανά ομάδα
      without_profile_exclusion  όπως main, χωρίς τον αποκλεισμό
      research_vessels_dropped   όπως main, και οι πλατφόρμες που αποκλείστηκαν έστω μία ημέρα φεύγουν ΟΛΕΣ
      through_2025_12_31         όπως main, αλλά ως 2025-12-31 (μαζί το interim του reanalysis)
      day_bootstrap              όπως main, αλλά αναδειγματοληψία ημερών (το λάθος της πρώτης εκδοχής)
    """
    excl = profile_days(rep)
    out = {}
    main_r = match(rep, model, km, "ship", f"ship_{km}", exclude_days=excl)
    out["main"] = main_r
    out["without_profile_exclusion"] = match(rep, model, km, "ship", f"rob_noex_{km}")
    dropped = set(main_r.get("removed_profile_coincident", {}).get("platforms", []))
    out["research_vessels_dropped"] = match(rep[~rep["platform"].astype(str).isin(dropped)], model, km,
                                            "ship", f"rob_rv_{km}", exclude_days=excl)
    out["through_2025_12_31"] = match(rep, model_ext, km, "ship", f"rob_ext_{km}", exclude_days=excl)
    # bootstrap ανά ημέρα: κάθε ημέρα δική της ομάδα
    r = rep[(rep["d_cell_km"] <= km) & (rep["group"] == "ship") & rep["day"].isin(model.index)
            & ~rep["day"].isin(excl)]
    daily = r.groupby("day")["value"].median() - model.loc[r["day"].unique()].sort_index()
    d = daily.dropna().to_numpy()
    out["day_bootstrap"] = {"days": int(len(d)), "median_diff_c": round(float(np.median(d)), 3),
                            "median_diff_ci95_c": boot_ci(d, np.arange(len(d)).astype(str), f"rob_day_{km}")}
    variants = [v for v in out.values() if v.get("days")]
    meds = [v["median_diff_c"] for v in variants]
    cis = [v.get("median_diff_ci95_c") for v in variants if v.get("median_diff_ci95_c")]

    # Σταθερότητα ως προς το seed του bootstrap, στην κύρια παραλλαγή.
    rr = rep[(rep["d_cell_km"] <= km) & (rep["group"] == "ship") & rep["day"].isin(model.index)
             & ~rep["day"].isin(excl)]
    dd = rr.groupby("day").agg(ship=("value", "median"),
                               lead=("platform", lambda z: z.astype(str).value_counts().index[0]))
    dd["diff"] = dd["ship"] - model.loc[dd.index].values
    cl = (dd["lead"] + "|" + dd.index.str[:7]).to_numpy()
    sweep = [boot_ci(dd["diff"].to_numpy(), cl, f"ship_{km}", seed_tag=f"seed{i}") for i in range(20)]
    sweep = [c for c in sweep if c]
    return {
        "variants": out,
        "median_range_c": [round(min(meds), 3), round(max(meds), 3)] if meds else None,
        "variants_with_ci": len(cis),
        "variants_ci_excludes_zero": sum(1 for c in cis if c[0] > 0 or c[1] < 0),
        "seed_sweep_main": {"seeds": len(sweep),
                            "excludes_zero": sum(1 for c in sweep if c[0] > 0 or c[1] < 0),
                            "lower_bound_range_c": [round(min(c[0] for c in sweep), 3), round(max(c[0] for c in sweep), 3)],
                            "upper_bound_range_c": [round(min(c[1] for c in sweep), 3), round(max(c[1] for c in sweep), 3)]},
    }


def main() -> int:
    if not any(ICOADS.glob("*.parquet")):
        print("✗ δεν υπάρχει αρχείο ICOADS — τρέξε tools/noaa/icoads_archive.py", file=sys.stderr)
        return 3
    model = model_series()
    model_ext = model_series("2025-12-31")
    rep = ship_reports()
    # Μία αναφορά = (πλατφόρμα, στιγμή, DECK, SOURCE). Το αρχείο είναι ήδη αποδιπλασιασμένο σε αυτήν.
    groups = rep["group"].value_counts().to_dict()

    excl = profile_days(rep)
    tiers = {}
    for km in TIERS_KM:
        tiers[f"{km}km"] = {
            "independent_ships": match(rep, model, km, "ship", f"ship_{km}", exclude_days=excl),
            # Ευαισθησία, ΟΧΙ επιχείρημα: το DUP_STATUS=0 δεν είναι φίλτρο ποιότητας (IMMA D8).
            "sensitivity_unique_records_only": match(rep, model, km, "ship", f"ship_u_{km}", {"0"}, excl),
            "sensitivity_without_profile_exclusion": match(rep, model, km, "ship", f"ship_all_{km}"),
            "profile_surface_NOT_independent": match(rep, model, km, "profile", f"prof_{km}"),
        }

    out = {
        "generated": G.utcnow_iso(),
        "what": ("SST πλοίων ICOADS μείον ημερήσιο thetao (1,02 m) του κελιού r04c07 του Copernicus "
                 "MEDSEA reanalysis, ανά ημέρα με αναφορά. Διαφορά > 0: το πλοίο πιο ζεστό."),
        "cell": {"id": CELL_ID, "lat": CELL_LAT, "lon": CELL_LON,
                 "note": "ίδιο κελί με τη σελίδα /climate (longterm.ts CELL)"},
        "model": {"product": "cmems_mod_med_phy-temp_my_4.2km_P1D-m (MEDSEA_MULTIYEAR_PHY_006_004)",
                  "depth_m": float(C.DEPTH_M),
                  "first_day": model.index.min(), "last_day": model.index.max(),
                  "last_day_rule": ("κλειστά έτη (D-56) και τέλος του reanalysis πριν το interim "
                                    "(01/08/2025, κάρτα 1 του /climate)"),
                  "days": int(model.size)},
        "independence_filter": {
            "rule": (f"αφαιρείται κάθε ημέρα πλοίου με αναφορά προφίλ (PT 10/11/12/17) σε "
                     f"{PROFILE_EXCLUSION_KM:g} km από το κελί, ±{PROFILE_EXCLUSION_DAYS} ημέρα"),
            "limit": ("πληρεξούσιο: προφίλ που αφομοιώθηκαν χωρίς να υπάρχουν στο ICOADS δεν πιάνονται"),
        },
        "independence": {
            "source": "CMEMS-MED-PUM-006-004 («Assimilated observations»), ανακτήθηκε 2026-09-16",
            "assimilated": ("in-situ κατακόρυφα προφίλ T/S (CTD, XBT, MBT, bottles, Argo) και SLA· "
                            "SST μόνο ως διόρθωση θερμικής ροής προς δορυφορικά OA-SST"),
            "independent_platform_types": {"0": "US Navy / deck log / άγνωστο (≈ πλοίο κατά IMMA)",
                                           "1": "εμπορικό ή ξένο στρατιωτικό", "5": "πλοίο"},
            "not_independent_platform_types": {"10": "bottle / low-res CTD", "11": "MBT",
                                               "12": "XBT", "17": "high-res CTD/XCTD"},
            "platform_type_source": "IMMA R3.0 short documentation (NCEI), πίνακας PT",
        },
        "reports_by_group_all_distances": {k: int(v) for k, v in groups.items()},
        "dup_status_meaning": ("IMMA πίνακας D8: 0 = μοναδική, 1 = καλύτερη διπλότυπη (η εγγραφή που "
                               "ΚΡΑΤΗΘΗΚΕ), 2 = καλύτερη με υποκατάσταση. Οι χειρότερες (≥3) δεν "
                               "βγαίνουν στο τελικό προϊόν. Η παραλλαγή «unique_only» κρατά μόνο 0."),
        "tiers": tiers,
        "headline_tier": "10km",
        "robustness_headline": robustness(rep, model, model_ext, 10),
        "headline_group": "independent_ships",
        "caveats": [
            "ΟΧΙ ΤΑΣΗ: λίγες ημέρες, άνισα κατανεμημένες στις δεκαετίες (βλ. days_by_decade)· το artefact δεν έχει πεδίο τάσης",
            "μέθοδος SST πλοίου άγνωστη ανά αναφορά: ο κουβάς ψύχεται, η εισαγωγή μηχανής θερμαίνει",
            "στιγμιαία τιμή πλοίου έναντι ημερήσιου μέσου μοντέλου· βάθος πρόσληψης έναντι 1,02 m",
            "θέση πλοίου στρογγυλεμένη σε 0,1° (~11 km)· η ζώνη 5 km είναι όριο κελιού, όχι ακρίβεια",
            "η διαφορά ΔΕΝ είναι καθαρό σφάλμα μοντέλου — είναι διαφορά δύο διαφορετικών μετρήσεων",
            "ο συνολικός διάμεσος μπορεί να κρύβει αντίθετα πρόσημα ανά εποχή (βλ. by_season)· με λίγες ημέρες ανά εποχή δεν ξεχωρίζει σφάλμα μοντέλου από μέθοδο πλοίου",
            "η ζώνη 20 km φτάνει ως τον εσωτερικό κόλπο (το σημείο αναφοράς απέχει 19,5 km από το κελί): εκεί η διαφορά περιέχει και διαφορετικό νερό",
        ],
        "not_inferred": "καμία τάση, καμία διόρθωση του μοντέλου, καμία δημόσια «σωστή» θερμοκρασία",
    }
    G.write_json(out, OUT)
    h = tiers["10km"]["independent_ships"]
    print(f"μοντέλο {model.index.min()}→{model.index.max()} ({model.size} ημέρες)")
    for k, t in tiers.items():
        s = t["independent_ships"]
        p = t["profile_surface_NOT_independent"]
        print(f"  {k:>5}: πλοία {s.get('days', 0):>3} ημ./{s.get('years', 0):>2} έτη  "
              f"διάμεσος Δ {s.get('median_diff_c')} CI {s.get('median_diff_ci95_c')}  "
              f"MAE {s.get('mae_c')} | προφίλ {p.get('days', 0)} ημ. Δ {p.get('median_diff_c')}")
    print(f"→ {G.rel(OUT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
