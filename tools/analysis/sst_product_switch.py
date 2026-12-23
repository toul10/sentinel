#!/usr/bin/env python3
"""
ΑΛΛΑΓΗ ΠΡΟΪΟΝΤΟΣ SST — πόσο διαφέρει ο διάδοχος από αυτό που αποσύρεται (docs/50 D-61).

ΓΙΑΤΙ ΤΩΡΑ. Το Copernicus αποσύρει τα δύο NRT προϊόντα στις 2027-01-12. Μετά, η σύγκριση δεν γίνεται ξανά.
ΠΩΣ. Τα δύο προϊόντα κατεβασμένα **την ίδια ημέρα** (2026-12-22), ίδιο κουτί, 2008-01-01 → 2026-12-21, pixel προς pixel.
Το παλιό CSV της 2026-09-08 ΔΕΝ χρησιμοποιείται: διαφέρει και από το ίδιο το παλιό προϊόν, γιατί οι τιμές NRT
διορθώνονται λίγες ημέρες μετά την πρώτη έκδοση.
Επίσης, η κατανομή της απόστασης pixel της σειράς (`pixel_km`) στις ίδιες ημέρες.

Τα αρχεία του παλιού προϊόντος ζουν στα `sst-l3s-1km/last-copy-2026-12-22/` και `sst-l4-1km/last-copy-2026-12-22/`.
Έξοδος: data/derived/research/sst_product_switch.json, χωρίς timestamp — ίδια αρχεία ⇒ byte-identical.

Τρέξιμο:  tools/copernicus/.venv/bin/python tools/analysis/sst_product_switch.py
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import numpy as np
import xarray as xr

ROOT = Path(__file__).resolve().parents[2]
EXT = ROOT / "data" / "external" / "copernicus"
HIST = ROOT / "data" / "derived" / "sst_target_history.csv"
OUT = ROOT / "data" / "derived" / "research" / "sst_product_switch.json"
LAST_DAY = "2026-12-21"
STEP_K = 0.0101                                         # τα προϊόντα γράφουν ανά 0,01 K
PAIRS = {
    "l3s": ("SST_MED_SST_L3S_NRT_OBSERVATIONS_010_012_b", "sst-l3s-1km/last-copy-2026-12-22/sst-l3s-1km.nc",
            "cmems_obs-sst_med_phy_nrt_l3s-0.01deg_P1D-m", "sst-med-l3s-nrt/sst-med-l3s-nrt.nc", "sea_surface_temperature"),
    "l4": ("SST_MED_SST_L4_NRT_OBSERVATIONS_010_004_c_V2", "sst-l4-1km/last-copy-2026-12-22/sst-l4-1km.nc",
           "cmems_obs-sst_med_phy_nrt_l4-0.01deg_P1D-m", "sst-med-l4-nrt/sst-med-l4-nrt.nc", "analysed_sst"),
}


def compare(old_id: str, old_f: str, new_id: str, new_f: str, var: str) -> dict:
    with xr.open_dataset(EXT / old_f) as o, xr.open_dataset(EXT / new_f) as n:
        n = n.sel(time=slice(None, LAST_DAY))
        for c in ("time", "latitude", "longitude"):
            if o[c].size != n[c].size or not np.allclose(o[c].values.astype(float), n[c].values.astype(float)):
                raise SystemExit(f"✗ άλλος άξονας {c} στα δύο προϊόντα — δεν συγκρίνονται pixel προς pixel")
        a, b, t = o[var].values, n[var].values, o["time"].values.astype("datetime64[D]").astype(str)
    fa, fb = np.isfinite(a), np.isfinite(b)
    both = fa & fb
    v = np.abs(np.where(both, b - a, 0.0))
    per_day = ((v > 0) | (fa != fb)).any(axis=(1, 2))
    return dict(
        old=dict(dataset_id=old_id, file=old_f, sha256=hashlib.sha256((EXT / old_f).read_bytes()).hexdigest()),
        new=dict(dataset_id=new_id, file=new_f), variable=var, days=len(t), first=str(t[0]), last=str(t[-1]),
        values_in_both=int(both.sum()), only_old=int((fa & ~fb).sum()), only_new=int((~fa & fb).sum()),
        identical_pct=round(100 * float((v[both] == 0).mean()), 3), differ_by_more_than_0_01=int((v > STEP_K).sum()),
        max_abs_diff_c=round(float(v.max()), 2), days_with_any_difference=[str(x) for x in t[per_day]])


def main() -> int:
    km = np.array([float(r["pixel_km"]) for r in csv.DictReader(HIST.open(encoding="utf-8")) if r["date"] <= LAST_DAY])
    share = lambda m: dict(days=int(m.sum()), pct=round(100 * float(m.mean()), 1))  # noqa: E731
    out = dict(what="παλιό έναντι νέου προϊόντος SST, κατεβασμένα την ίδια ημέρα", downloaded="2026-12-22",
               retired="2027-01-12", **{k: compare(*p) for k, p in PAIRS.items()},
               series_pixel_distance=dict(days=len(km), at_nearest_pixel_0_409_km=share(km <= 0.45), within_2_km=share(km <= 2),
                                          beyond_5_km=share(km > 5), beyond_20_km=share(km > 20), max_km=float(km.max())))
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for k in PAIRS:
        c = out[k]
        print(f"{k}: {c['days']} ημέρες · {c['values_in_both']} κοινές τιμές · ταυτόσημες {c['identical_pct']} % · "
              f"max {c['max_abs_diff_c']} °C · ημέρες με διαφορά {c['days_with_any_difference']}")
    print("απόσταση pixel της σειράς:", json.dumps(out["series_pixel_distance"], ensure_ascii=False))
    print(f"→ {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
