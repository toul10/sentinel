#!/usr/bin/env python3
"""
RIVER RESPONSE V2 — οι σειρές εισόδου της φραγής εποχικής προσαρμογής. **ΚΑΝΕΝΑ στατιστικό της φραγής.**

Γράφει στο `data/derived/river_response_v2/`:
  efas_daily.csv        date, ax, al, ge      — EFAS ημερήσια παροχή (m³/s), 1992–2026
  gevgelija_obs.csv     date, q_m3s           — MK63090, 2005/2008/2009
  friver_r04c05.csv     date, friver          — MEDSEA `friver` (kg/m²/s), 2019-01 → 2025-07
                        ΕΠΟΧΙΚΟ ΠΛΑΙΣΙΟ ΜΟΝΤΕΛΟΥ, όχι παρατηρούμενη παροχή: ανακατασκευάζεται από την
                        κλιματολογία ημέρας-έτους με R² = 0,99990. Εδώ ΜΟΝΟ ως negative control.
  series_manifest.json  κελιά, hashes πηγών, πλήθη

ΤΥΦΛΟ ΩΣ ΠΡΟΣ ΤΟΝ ΣΤΟΧΟ, ΣΕ ΕΠΙΠΕΔΟ ΚΩΔΙΚΑ. Το αρχείο **δεν εισάγει** το `river_response` (που γνωρίζει
τη διαδρομή του KD490) και αρνείται κάθε διαδρομή που ταιριάζει σε `kd490` / `_oc_`. Ο φύλακας
`rr_v2_test.py` ελέγχει και τα δύο στον πηγαίο κώδικα.

Κελιά: εκβολές με τον κανόνα του V1 (`build_river_series.outlets`, μέγιστη λεκάνη με φράγμα «άλλος
ποταμός»)· Γευγελή με τον κανόνα της επικύρωσης (`validate_gevgelija.efas_cell`, κορμός πρώτα, μετά εγγύτητα).

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/efas/rr_v2_series.py
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "analysis"))
sys.path.insert(0, str(ROOT / "tools" / "efas"))
import build_river_series as BRS  # noqa: E402
import common as C  # noqa: E402
import validate_gevgelija as VG  # noqa: E402

EFAS_DIR = ROOT / "data" / "external" / "efas"
OBS_CSV = ROOT / "data" / "curated" / "river_discharge.csv"
FRIVER_CSV = ROOT / "data" / "external" / "copernicus" / "waterflux" / "waterflux.csv"
OUT = ROOT / "data" / "derived" / "river_response_v2"

STATION = "MK63090"
FRIVER_CELL = "r04c05"
EFAS_NAN_DAYS = {"1992-01-01", "2026-09-09"}
EXPECT = dict(efas_days=12671, obs_days=1096, obs_years=[2005, 2008, 2009], friver_days=2404)
FORBIDDEN = re.compile(r"kd490|_oc_", re.IGNORECASE)


def safe(p: Path) -> Path:
    if FORBIDDEN.search(str(p)):
        sys.exit(f"✗ ΑΠΑΓΟΡΕΥΜΕΝΗ ΔΙΑΔΡΟΜΗ (στόχος): {p}")
    return p


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with safe(p).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def efas_daily_frame(valid_time, values: dict[str, np.ndarray]) -> pd.DataFrame:
    """Αντίγραφο του V1: η τιμή στο T καλύπτει (T−6h, T] → ημέρα του T−1s· ημέρα μόνο με 4 παράθυρα."""
    day = (pd.DatetimeIndex(valid_time) - pd.Timedelta(seconds=1)).normalize()
    g = pd.DataFrame(values, index=day).groupby(level=0)
    return g.mean().where(g.count() == 4)


def main() -> int:
    files = sorted(EFAS_DIR.glob("efas_v5_discharge6h_*.nc"))
    years = [int(f.name[-7:-3]) for f in files]
    if years != list(range(1992, 2027)):
        sys.exit(f"✗ EFAS ελλιπές: {years}")

    obs = pd.read_csv(safe(OBS_CSV), parse_dates=["date"])
    g = obs[(obs.station_id == STATION) & (obs.series_type == "continuous_daily")].sort_values("date")
    gla, glo = float(g.lat.iloc[0]), float(g.lon.iloc[0])

    out = {r["slug"]: r for r in BRS.outlets()}
    ge = VG.efas_cell(gla, glo)
    points = {"ax": (out["axios"]["lat"], out["axios"]["lon"]),
              "al": (out["aliakmonas"]["lat"], out["aliakmonas"]["lon"]),
              "ge": (ge[0], ge[1])}

    parts = []
    for f in files:
        ds = xr.open_dataset(safe(f))
        vals = {}
        for k, (la, lo) in points.items():
            da = ds["dis06"].sel(latitude=la, longitude=lo, method="nearest")
            if abs(float(da.latitude) - la) > 1e-3 or abs(float(da.longitude) - lo) > 1e-3:
                sys.exit(f"✗ κελί {k} εκτός πλέγματος στο {f.name}")
            vals[k] = da.values
        parts.append(efas_daily_frame(ds["valid_time"].values, vals))
        ds.close()
    q = pd.concat(parts).sort_index()
    if q.index.duplicated().any():
        sys.exit("✗ διπλή ημερομηνία EFAS")
    q = q.asfreq("D")
    for c in q.columns:
        nan_days = {str(d.date()) for d in q.index[q[c].isna()]}
        if nan_days != EFAS_NAN_DAYS:
            sys.exit(f"✗ EFAS {c}: ημέρες χωρίς 4 παράθυρα {sorted(nan_days)[:8]}")
        if (q[c].dropna() <= 0).any():
            sys.exit(f"✗ EFAS {c}: μη θετική παροχή — ο λογάριθμος δεν ορίζεται")
    if len(q) != EXPECT["efas_days"]:
        sys.exit(f"✗ EFAS: {len(q)} ημέρες ≠ {EXPECT['efas_days']}")

    go = g.set_index("date")["value_m3s"].rename("q_m3s")
    if len(go) != EXPECT["obs_days"] or sorted(go.index.year.unique()) != EXPECT["obs_years"] \
            or go.isna().any() or (go <= 0).any():
        sys.exit("✗ Γευγελή: απρόσμενη σειρά")

    fr = C.load("friver")
    fr = fr[fr.cell_id == FRIVER_CELL].set_index("time")["friver"].sort_index()
    if len(fr) != EXPECT["friver_days"] or (fr <= 0).any() or fr.index.duplicated().any():
        sys.exit("✗ friver: απρόσμενη σειρά")

    OUT.mkdir(parents=True, exist_ok=True)
    q.rename_axis("date").to_csv(OUT / "efas_daily.csv", float_format="%.6f")
    go.rename_axis("date").to_csv(OUT / "gevgelija_obs.csv", float_format="%.6f")
    fr.rename_axis("date").to_csv(OUT / "friver_r04c05.csv", float_format="%.10e")
    man = dict(
        purpose="RIVER RESPONSE V2 — σειρές εισόδου φραγής εποχικής προσαρμογής· καμία τιμή στόχου",
        cells=dict(ax=out["axios"], al=out["aliakmonas"],
                   ge=dict(lat=ge[0], lon=ge[1], up_area_km2=ge[2], dist_km=ge[3]),
                   gevgelija_station=dict(id=STATION, lat=gla, lon=glo), friver=FRIVER_CELL),
        counts=dict(efas_days=len(q), efas_first=str(q.index[0].date()), efas_last=str(q.index[-1].date()),
                    obs_days=len(go), friver_days=len(fr),
                    friver_first=str(fr.index[0].date()), friver_last=str(fr.index[-1].date())),
        sources=[dict(name=f.name, sha256=sha256(f)) for f in files + [EFAS_DIR / "efas_v5_upstream_area.nc"]]
        + [dict(name=str(OBS_CSV.relative_to(ROOT)), sha256=sha256(OBS_CSV)),
           dict(name=str(FRIVER_CSV.relative_to(ROOT)), sha256=sha256(FRIVER_CSV))],
        outputs={p.name: sha256(p) for p in (OUT / "efas_daily.csv", OUT / "gevgelija_obs.csv",
                                             OUT / "friver_r04c05.csv")},
    )
    (OUT / "series_manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1, default=str),
                                               encoding="utf-8")
    print(f"AX {points['ax'][0]:.4f}N {points['ax'][1]:.4f}E {out['axios']['up_area_km2']:,.0f} km² · "
          f"AL {points['al'][0]:.4f}N {points['al'][1]:.4f}E · GE {ge[0]:.4f}N {ge[1]:.4f}E "
          f"{ge[2]:,.0f} km² ({ge[3]:.1f} km από σταθμό)")
    print(f"EFAS {len(q):,} ημ. {q.index[0].date()} → {q.index[-1].date()} · Γευγελή {len(go):,} ημ. · "
          f"friver {len(fr):,} ημ. {fr.index[0].date()} → {fr.index[-1].date()}")
    print(f"✓ {OUT.relative_to(ROOT)} — κανένα στατιστικό φραγής, καμία τιμή στόχου")
    return 0


if __name__ == "__main__":
    sys.exit(main())
