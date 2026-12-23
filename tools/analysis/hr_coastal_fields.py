#!/usr/bin/env python3
"""
ΠΑΡΑΚΤΙΑ ΠΕΔΙΑ 100 m — ΠΕΡΙΓΡΑΦΗ, ΟΧΙ ΠΡΟΒΛΕΨΗ.

ΤΙ ΕΠΙΤΡΕΠΕΤΑΙ ΚΑΙ ΤΙ ΟΧΙ (C-5). Μετρήθηκε ότι η οπτική απουσία **δεν είναι τυχαία**: ημέρες με
ορατότητα → μέση βροχή 0,491 mm· ημέρες χωρίς → 2,958 mm· βροχή > 1 mm σε **9,0 %** των ορατών
έναντι **33,5 %** των μη ορατών. Άρα:

  • **ΑΠΑΓΟΡΕΥΕΤΑΙ πρόβλεψη πλουμίου** από αυτόν τον στόχο: ο μηχανισμός απορροής λείπει
    συστηματικά από κάθε δυνατό δείγμα εκπαίδευσης.
  • **ΕΠΙΤΡΕΠΕΤΑΙ περιγραφή** — αλλά μόνο ημέρες που περνούν **πύλη κάλυψης**, και με το κλάσμα
    κάλυψης γραμμένο δίπλα σε κάθε αριθμό.
  • **ΚΑΜΙΑ παρέκταση στις ημέρες καταιγίδας.**

Η ΠΑΓΙΔΑ ΠΟΥ ΛΥΝΕΙ Η ΠΥΛΗ. Η ωμή **έκταση** πλουμίου συσχετίζεται **ρ = +0,524** με το πόσο του
κόλπου απεικονίστηκε εκείνη την ημέρα — δηλαδή είναι artefact λήψης. Δύο διορθώσεις τη λύνουν:
(α) κανονικοποίηση σε **κλάσμα** του απεικονισμένου νερού, (β) πύλη `valid_fraction ≥ 0,80`.

ΤΑ ΠΕΔΙΑ ΠΟΥ ΠΑΡΑΓΟΝΤΑΙ, ανά ημέρα και μόνο όταν η πύλη περνά:
  valid_pixel_fraction · valid_pixel_count · distance_to_nearest_valid_km (από το σημείο) ·
  median/IQR σε 500 m, 1 km, 2 km · spatial gradient (εκβολές − μυχός) · plume_share ·
  connected_high_area_km2 · centroid των υψηλών τιμών · απόσταση κεντροειδούς από τις εκβολές.

Κανένα από αυτά **δεν είναι μέτρηση στο σημείο του σταθμού**. Κάθε ένα φέρει το αποτύπωμά του.

Έξοδος: `data/derived/hr_coastal_fields.csv` + `.json` σύνοψη.
Τρέξιμο:  tools/copernicus/.venv/bin/python3 tools/analysis/hr_coastal_fields.py
"""
from __future__ import annotations

import csv
import json
import math
import statistics as st
import sys
from pathlib import Path

import numpy as np
import xarray as xr

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "data" / "external" / "copernicus" / "oc-hr-turspmchl"
OUT_C = ROOT / "data" / "derived" / "hr_coastal_fields.csv"
OUT_J = ROOT / "data" / "derived" / "hr_coastal_fields.json"

NODE = (40.616, 22.936)
MOUTHS = {"Αξιός": (40.50, 22.72), "Γαλλικός": (40.60, 22.88)}
COVERAGE_GATE = 0.80          # δικαιολογημένη στο C-5· χωρίς αυτήν η έκταση είναι artefact
PLUME_FNU = 5.0               # πάνω από το p95 του μυχού (2,72), μέσα στο σώμα του Αξιού
RADII_KM = (0.5, 1.0, 2.0)


def long_file() -> Path | None:
    """ΤΟ ένα μακρύ αρχείο του φακέλου — ή None αν δεν έχει κατέβει.

    Ως τις 2026-09-14 το script έπαιρνε σιωπηλά το `sorted(...)[0]`: ένα δεύτερο κατέβασμα στον ίδιο φάκελο θα
    άφηνε την ανάλυση πάνω στο παλιό αρχείο χωρίς καμία ένδειξη. Τώρα δύο αρχεία σπάνε δυνατά. Το παράθυρο NRT
    της live-data Phase 5 ζει στον υποφάκελο `recent/`, που το glob (μη αναδρομικό) δεν βλέπει.
    """
    files = sorted(SRC.glob("*.nc"))
    if len(files) > 1:
        raise RuntimeError(f"{len(files)} αρχεία .nc στο {SRC.relative_to(ROOT)} — ποιο είναι το μακρύ; "
                           f"{', '.join(f.name for f in files)}")
    return files[0] if files else None


def water_mask(tur: xr.DataArray) -> np.ndarray:
    """ΥΓΡΟ PIXEL = έστω μία έγκυρη τιμή σε όλο το αρχείο. Σε κομμάτια, ώστε τα 3,7 GB να μη φορτώνονται μαζί.
    Ο ίδιος ορισμός για την πύλη κάλυψης εδώ και για την εικόνα της live-data Phase 5 (`hr_latest_view.py`)."""
    ever = np.zeros(tur.shape[1:], dtype=bool)
    for i in range(0, tur.shape[0], 60):
        ever |= np.isfinite(tur.isel(time=slice(i, i + 60)).values).any(axis=0)
    return ever


def main() -> int:
    try:
        f0 = long_file()
    except RuntimeError as exc:
        print(f"✖ {exc}")
        return 1
    if f0 is None:
        print(f"✖ λείπει το {SRC.relative_to(ROOT)}")
        return 1
    ds = xr.open_dataset(f0)
    lat = ds["latitude"].values
    lon = ds["longitude"].values
    LA, LO = np.meshgrid(lat, lon, indexing="ij")
    coslat = math.cos(math.radians(float(np.mean(lat))))

    def dist_km(p):
        return 111.0 * np.hypot(LA - p[0], (LO - p[1]) * coslat)

    d_node = dist_km(NODE)
    d_mouth = {k: dist_km(v) for k, v in MOUTHS.items()}
    inner = d_node <= 5.0                       # «μυχός»
    near_mouth = np.minimum.reduce([d_mouth[k] for k in MOUTHS]) <= 5.0

    tur = ds["TUR"]
    ever = water_mask(tur)
    n_water = int(ever.sum())
    times = ds["time"].values

    rows = []
    for i, t in enumerate(times):
        f = tur.values[i]
        ok = np.isfinite(f)
        n_ok = int(ok.sum())
        frac = n_ok / max(n_water, 1)
        day = str(np.datetime_as_string(t, unit="D"))
        rec = dict(date=day, valid_pixel_count=n_ok, valid_pixel_fraction=round(frac, 4),
                   gate_passed=int(frac >= COVERAGE_GATE))
        if n_ok:
            dn = d_node[ok]
            rec["distance_to_nearest_valid_km"] = round(float(dn.min()), 3)
        else:
            rec["distance_to_nearest_valid_km"] = None
        for r in RADII_KM:
            sel = ok & (d_node <= r)
            vals = f[sel]
            if vals.size >= 3:
                q = np.percentile(vals, [25, 50, 75])
                rec[f"median_{r}km"] = round(float(q[1]), 4)
                rec[f"iqr_{r}km"] = round(float(q[2] - q[0]), 4)
                rec[f"n_{r}km"] = int(vals.size)
            else:
                rec[f"median_{r}km"] = rec[f"iqr_{r}km"] = None
                rec[f"n_{r}km"] = int(vals.size)
        # Η ΩΜΗ ΕΚΤΑΣΗ ΥΠΟΛΟΓΙΖΕΤΑΙ ΓΙΑ ΚΑΘΕ ΗΜΕΡΑ — ΟΧΙ για να δημοσιευτεί, αλλά για να
        # ΜΕΤΡΗΘΕΙ το artefact. Αν το υπολογίζαμε μόνο στις ημέρες που περνούν την πύλη, ο
        # έλεγχος θα έτρεχε πάνω σε ήδη καθαρισμένο δείγμα και θα έβγαινε ψευδώς αθώος.
        high_all = ok & (f > PLUME_FNU)
        rec["high_area_km2_ungated"] = round(float(high_all.sum()) * 0.0103 ** 2 * 100, 3)
        # Τα παρακάτω ΜΟΝΟ με πύλη — αλλιώς είναι artefact λήψης
        if frac >= COVERAGE_GATE:
            high = high_all
            rec["plume_share"] = round(float(high.sum()) / max(n_ok, 1), 4)
            rec["high_area_km2"] = round(float(high.sum()) * 0.0103 ** 2 * 100, 3)  # ~103 m pixel
            if high.any():
                rec["centroid_lat"] = round(float(LA[high].mean()), 4)
                rec["centroid_lon"] = round(float(LO[high].mean()), 4)
                rec["centroid_km_from_node"] = round(float(
                    111.0 * math.hypot(LA[high].mean() - NODE[0],
                                       (LO[high].mean() - NODE[1]) * coslat)), 2)
            i_in = f[ok & inner]
            i_mo = f[ok & near_mouth]
            if i_in.size >= 10 and i_mo.size >= 10:
                rec["gradient_mouth_minus_inner"] = round(float(np.median(i_mo) - np.median(i_in)), 4)
        rows.append(rec)

    cols = ["date", "valid_pixel_count", "valid_pixel_fraction", "gate_passed",
            "distance_to_nearest_valid_km"]
    for r in RADII_KM:
        cols += [f"median_{r}km", f"iqr_{r}km", f"n_{r}km"]
    cols += ["high_area_km2_ungated", "plume_share", "high_area_km2", "centroid_lat", "centroid_lon",
             "centroid_km_from_node", "gradient_mouth_minus_inner"]

    OUT_C.parent.mkdir(parents=True, exist_ok=True)
    with OUT_C.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c) for c in cols})

    gated = [r for r in rows if r["gate_passed"]]
    shares = [r["plume_share"] for r in gated if r.get("plume_share") is not None]
    # Ο ΕΛΕΓΧΟΣ ΤΟΥ ARTEFACT, ΞΑΝΑ ΜΕΤΡΗΜΕΝΟΣ ΜΕΤΑ ΤΗΝ ΠΥΛΗ
    def pearson(a, b):
        n = len(a)
        if n < 3:
            return None
        ma, mb = sum(a) / n, sum(b) / n
        num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
        da = math.sqrt(sum((x - ma) ** 2 for x in a)); db = math.sqrt(sum((y - mb) ** 2 for y in b))
        return None if da == 0 or db == 0 else round(num / (da * db), 3)

    raw = [(r["valid_pixel_fraction"], r["high_area_km2_ungated"]) for r in rows
           if r["valid_pixel_count"] > 0]
    gat = [(r["valid_pixel_fraction"], r["plume_share"]) for r in gated
           if r.get("plume_share") is not None]
    summary = dict(
        product="cmems_obs_oc_med_bgc_tur-spm-chl_nrt_l3-hr-mosaic_P1D-m (103 m)",
        variable="TUR (FNU)", node=dict(lat=NODE[0], lon=NODE[1]),
        coverage_gate=COVERAGE_GATE, plume_threshold_fnu=PLUME_FNU,
        water_pixels=n_water, calendar_days=len(rows),
        days_with_any_valid=sum(1 for r in rows if r["valid_pixel_count"] > 0),
        days_passing_gate=len(gated),
        artefact_check=dict(
            note="ωμή έκταση ↔ κάλυψη ημέρας· πρέπει να καταρρέει μετά την κανονικοποίηση+πύλη",
            corr_area_vs_coverage_all_days=pearson([a for a, _ in raw], [b for _, b in raw]),
            corr_share_vs_coverage_gated=pearson([a for a, _ in gat], [b for _, b in gat]),
        ),
        plume_share=dict(n=len(shares),
                         median=round(st.median(shares), 4) if shares else None,
                         p90=round(sorted(shares)[int(0.9 * len(shares))], 4) if shares else None,
                         max=round(max(shares), 4) if shares else None),
        caveat_C5=("ΠΕΡΙΓΡΑΦΗ, ΟΧΙ ΠΡΟΒΛΕΨΗ (C-5). Η απουσία παρατήρησης ΔΕΝ είναι τυχαία: "
                   "η κάλυψη είναι συσχετισμένη με τον καιρό· κάθε "
                   "αριθμός ισχύει ΓΙΑ ΤΙΣ ΗΜΕΡΕΣ ΠΟΥ ΠΕΡΑΣΑΝ ΤΗΝ ΠΥΛΗ, και δεν παρεκτείνεται."),
    )
    OUT_J.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"✓ {OUT_C.relative_to(ROOT)} — {len(rows)} ημέρες, {n_water} υγρά pixel")
    print(f"  ημέρες με έστω ένα έγκυρο pixel: {summary['days_with_any_valid']} "
          f"({summary['days_with_any_valid']/len(rows):.1%})")
    print(f"  ημέρες που περνούν την πύλη ≥{COVERAGE_GATE:.0%}: {len(gated)}")
    ac = summary["artefact_check"]
    print(f"  artefact: ωμή έκταση ↔ κάλυψη r={ac['corr_area_vs_coverage_all_days']} → "
          f"μετά την πύλη r={ac['corr_share_vs_coverage_gated']}")
    ps = summary["plume_share"]
    print(f"  plume_share: n={ps['n']} διάμεσος {ps['median']} p90 {ps['p90']} max {ps['max']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
