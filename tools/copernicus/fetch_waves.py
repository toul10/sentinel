#!/usr/bin/env python3
"""
ΚΥΜΑΤΑ ΜΙΑΣ ΠΕΡΙΟΧΗΣ (προεπιλογή: Θερμαϊκός) — Copernicus Marine `MEDSEA_ANALYSISFORECAST_WAV_006_017` (MEDWAM4, ΕΛΚΕΘΕ/HCMR).

ΤΙ ΕΙΝΑΙ: **ΜΟΝΤΕΛΟ** (ανάλυση + πρόγνωση), ωριαίες στιγμιαίες τιμές, πλέγμα 1/24° (~4,2 km).
Dataset `cmems_mod_med_wav_anfc_4.2km_PT1H-i`. Ποτέ «μέτρηση», ποτέ «η θάλασσα στον σταθμό».

Ο ΜΥΧΟΣ ΕΙΝΑΙ ΕΚΤΟΣ ΠΛΕΓΜΑΤΟΣ — ΜΕΤΡΗΜΕΝΟ 2026-09-14: στο κουτί 22,55–23,20 Α / 40,20–40,70 Β
κανένα κελί με τιμή βόρεια του 40,48 Β· το κοντινότερο στο σημείο αναφοράς απέχει 19,5 km ΝΔ. Το
script ΞΑΝΑΜΕΤΡΑ την απόσταση σε κάθε λήψη και τη γράφει στο αρχείο — η σελίδα τη διαβάζει, δεν τη γράφει.

ΤΙ ΚΑΤΕΒΑΙΝΕΙ (μόνο ό,τι χρειάζεται — owner 2026-09-14):
  VHM0  σημαντικό ύψος κύματος (m)
  VMDR  μέση διεύθυνση ΑΠΟ την οποία έρχεται το κύμα (μοίρες)
  VTM10 μέση περίοδος, ροπή −1 του φάσματος (s)
  VTPK  περίοδος στη μέγιστη φασματική πυκνότητα (s)
Χρονικό παράθυρο: από 3 ώρες πριν ως 24 ώρες μετά τη λήψη. Ίχνος ~50 KB ανά λήψη.
Για το συμπέρασμα (D-62) και `outer_gulf_max`: ανά ώρα ως +90 h η ψηλότερη τιμή στην έκταση που ονομάζει η πρόταση (`wave.area` στο
`config/regions`, στον Θερμαϊκό ο έξω κόλπος), και πότε εκδόθηκε το δελτίο.

Έξοδος: `waves_copernicus.json` στον φάκελο της περιοχής — κελιά με τιμή στο κουτί (για τον χάρτη) + το κοντινότερο
κελί, με πηγή, προϊόν, ώρα λήψης, άδεια και απόδοση. Καμία ανασύνθεση τιμής· εκτός φυσικών ορίων → null.

Τρέξιμο:
  tools/copernicus/.venv/bin/python3 tools/copernicus/fetch_waves.py            # λήψη + αρχείο
  tools/copernicus/.venv/bin/python3 tools/copernicus/fetch_waves.py --dry-run  # μόνο έλεγχος
  … --region <slug>                                                            # άλλη περιοχή
Απαιτεί `copernicusmarine login` (το `subset` χωρίς credentials περιμένει stdin — βλ. fetch_thermaikos.py).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import regions as G  # noqa: E402

CRED_FILE = Path.home() / ".copernicusmarine" / ".copernicusmarine-credentials"

PRODUCT = "MEDSEA_ANALYSISFORECAST_WAV_006_017"
DATASET = "cmems_mod_med_wav_anfc_4.2km_PT1H-i"
HOURS_BACK, HOURS_FWD = 3, 24
# ΣΥΜΠΕΡΑΣΜΑ ΚΥΜΑΤΟΣ (D-62): μόνο το μέγιστο της έκτασης ανά ώρα, για μεγαλύτερο ορίζοντα. Τα κελιά μένουν στις 24 ώρες, για
# να μην τριπλασιαστεί το αρχείο που γράφεται κάθε μέρα.
# 90 ώρες: το παράθυρο φτάνει τις 60, και μια λήψη 30 ωρών το καλύπτει ακόμη.
OUTER_FWD, WINDOW_MAX_H = 90, 60
FORECAST_DAYS = 10                            # ορίζοντας κάθε δελτίου: από το τέλος του άξονα βγαίνει ΠΟΤΕ εκδόθηκε
VARS = {
    "VHM0": {"unit": "m", "standard_name": "sea_surface_wave_significant_height", "digits": 3, "range": (0.0, 20.0)},
    "VMDR": {"unit": "degree", "standard_name": "sea_surface_wave_from_direction", "digits": 1, "range": (0.0, 360.0)},
    "VTM10": {"unit": "s", "standard_name": "sea_surface_wave_mean_period_from_variance_spectral_density_inverse_frequency_moment", "digits": 2, "range": (0.0, 30.0)},
    "VTPK": {"unit": "s", "standard_name": "sea_surface_wave_period_at_variance_spectral_density_maximum", "digits": 2, "range": (0.0, 30.0)},
}
LICENCE = "Copernicus Marine Service — https://marine.copernicus.eu/user-corner/service-commitments-and-licence"
ATTRIBUTION = "Generated using E.U. Copernicus Marine Service Information"


def km(a_lat: float, a_lon: float, b_lat: float, b_lon: float) -> float:
    r = 6371.0088
    p1, p2 = math.radians(a_lat), math.radians(b_lat)
    dp, dl = p2 - p1, math.radians(b_lon - a_lon)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def clean(v: float, spec: dict, rejected: dict, name: str):
    """Φυσικά όρια, όχι QC πρόγνωσης: ό,τι είναι NaN ή εκτός ορίων γίνεται null και μετριέται."""
    if v is None or not math.isfinite(v):
        return None
    lo, hi = spec["range"]
    if v < lo or v > hi:
        rejected[name] = rejected.get(name, 0) + 1
        return None
    return round(float(v), spec["digits"])


def outer_max(ds, times: list[str], now: dt.datetime, area: list) -> dict:
    """Ανά ώρα από τώρα και μετά, η ψηλότερη τιμή στα κελιά μέσα στο πολύγωνο `area`. Ώρα χωρίς καμία τιμή = null, ποτέ 0."""
    inside = [(i, j) for i, la in enumerate(ds["latitude"].values) for j, lo in enumerate(ds["longitude"].values) if G.in_area(float(la), float(lo), area)]
    if not inside:
        raise SystemExit("fetch_waves: κανένα κελί του πλέγματος μέσα στο wave.area")
    ii, jj = zip(*inside)
    box = ds["VHM0"].values[:, ii, jj]
    keep = [i for i, t in enumerate(times) if dt.datetime.fromisoformat(t.replace("Z", "+00:00")) >= now]
    lo, hi = VARS["VHM0"]["range"]
    out = []
    for i in keep:
        v = [float(x) for x in box[i].ravel() if math.isfinite(x) and lo <= x <= hi]
        out.append(round(max(v), 3) if v else None)
    cells = int(sum(1 for x in box[keep[0]].ravel() if math.isfinite(x))) if keep else 0
    lats = [y for _x, y in area]
    return {"south": min(lats), "north": max(lats), "cells": cells, "times": [times[i] for i in keep], "VHM0": out}


def have(bulletin: dt.datetime, now: dt.datetime, path: Path) -> bool:
    """Έχουμε ήδη αυτό το δελτίο, και οι ώρες του φτάνουν ως το τέλος του μεγαλύτερου παραθύρου;"""
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        end = dt.datetime.fromisoformat(d["outer_gulf_max"]["times"][-1].replace("Z", "+00:00"))
        return d["_meta"]["bulletin_at"] == bulletin.strftime("%Y-%m-%dT%H:%M:%SZ") and end >= now + dt.timedelta(hours=WINDOW_MAX_H)
    except (OSError, ValueError, KeyError, IndexError):
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--if-newer", action="store_true", help="τίποτα αν έχουμε ήδη το τελευταίο δελτίο και καλύπτει το παράθυρο")
    ap.add_argument("--region", **G.ARG)
    args = ap.parse_args()

    region = G.load(args.region)
    place, out, (s_lat, s_lon) = region.topic("wave"), region.derived / "waves_copernicus.json", region.point
    bbox = G.bounds(place["box"])
    now = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
    start, end = now - dt.timedelta(hours=HOURS_BACK), now + dt.timedelta(hours=OUTER_FWD)
    print(f"{DATASET}: {start:%Y-%m-%dT%H:%M}Z → {end:%Y-%m-%dT%H:%M}Z, κουτί {bbox}, σημείο {s_lat},{s_lon}")
    env_creds = os.environ.get("COPERNICUSMARINE_SERVICE_USERNAME") and os.environ.get("COPERNICUSMARINE_SERVICE_PASSWORD")
    if not (CRED_FILE.exists() or env_creds):
        print("fetch_waves: λείπουν credentials — τρέξε `tools/copernicus/.venv/bin/copernicusmarine login`", file=sys.stderr)
        return 2
    if args.dry_run:
        return 0

    import copernicusmarine as cm
    import xarray as xr

    # Το τέλος ΟΛΟΚΛΗΡΟΥ του άξονα χρόνου του προϊόντος. Αν παγώσει, παγώνει και το `bulletin_at`, και το συμπέρασμα λήγει μόνο του.
    last = str(cm.open_dataset(dataset_id=DATASET, variables=["VHM0"], **bbox)["time"].values[-1])[:16]
    bulletin = min(dt.datetime.fromisoformat(last).replace(tzinfo=dt.timezone.utc) + dt.timedelta(hours=1) - dt.timedelta(days=FORECAST_DAYS), now)
    if args.if_newer and have(bulletin, now, out):
        print(f"ίδιο δελτίο ({bulletin:%Y-%m-%dT%H:%M}Z) — το αρχείο μένει")
        return 0

    with tempfile.TemporaryDirectory() as tmp:
        cm.subset(dataset_id=DATASET, variables=list(VARS), **bbox,
                  start_datetime=f"{start:%Y-%m-%dT%H:%M:%S}", end_datetime=f"{end:%Y-%m-%dT%H:%M:%S}",
                  output_directory=tmp, output_filename="waves.nc", disable_progress_bar=True)
        ds = xr.open_dataset(Path(tmp) / "waves.nc").load()

    all_times = [f"{str(t)[:16]}Z" for t in ds["time"].values]
    outer = outer_max(ds, all_times, now, place["area"])
    ds = ds.isel(time=slice(0, HOURS_BACK + HOURS_FWD + 1))
    times = all_times[:ds.sizes["time"]]
    lats, lons = [float(x) for x in ds["latitude"].values], [float(x) for x in ds["longitude"].values]
    rejected: dict[str, int] = {}
    cells = []
    for i, la in enumerate(lats):
        for j, lo in enumerate(lons):
            series = {name: [clean(float(ds[name].values[t, i, j]), spec, rejected, name) for t in range(len(times))]
                      for name, spec in VARS.items()}
            if all(v is None for v in series["VHM0"]):
                continue                       # στεριά στο πλέγμα του μοντέλου — δεν είναι μηδέν κύμα
            cells.append({"lat": round(la, 5), "lon": round(lo, 5), "km": round(km(s_lat, s_lon, la, lo), 2), **series})
    if not cells:
        print("fetch_waves: κανένα κελί με τιμή στο κουτί — δεν γράφεται αρχείο", file=sys.stderr)
        return 3
    cells.sort(key=lambda c: (c["km"], c["lat"], c["lon"]))
    nearest = cells[0]
    north = max(c["lat"] for c in cells)

    doc = {
        "_meta": {
            "generator": "tools/copernicus/fetch_waves.py",
            "region": region.slug,
            "source_type": "model",
            "provider": "Copernicus Marine Service · παραγωγή ΕΛΚΕΘΕ/HCMR (MEDWAM4)",
            "product_id": PRODUCT,
            "dataset_id": DATASET,
            "institution": ds.attrs.get("institution"),
            "model": ds.attrs.get("source"),
            "field_type": ds.attrs.get("field_type"),
            "spatial_resolution": "1/24° (~4,2 km)",
            "temporal_resolution": "ωριαίο, στιγμιαίες τιμές",
            "fetched_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "bulletin_at": bulletin.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "bulletin_from": f"τέλος άξονα χρόνου του προϊόντος ({last}Z) μείον {FORECAST_DAYS} ημέρες",
            "window": {"from": times[0], "to": times[-1], "hours_back": HOURS_BACK, "hours_forward": HOURS_FWD},
            "bbox": bbox,
            "reference_point": {"lat": s_lat, "lon": s_lon, "from": f"config/regions/{region.slug}.json"},
            "nearest_valid_cell": {"lat": nearest["lat"], "lon": nearest["lon"], "km": nearest["km"]},
            "northmost_valid_lat": north,
            "mask_note": f"Κανένα κελί με τιμή βόρεια του {north:.3f} Β στο κουτί. {place['note']}",
            "variables": {k: {"unit": v["unit"], "standard_name": v["standard_name"]} for k, v in VARS.items()},
            "rejected_out_of_range": rejected,
            "licence": LICENCE,
            "attribution": ATTRIBUTION,
            "update_cadence_note": "Αν το προϊόν ενημερώνεται δύο φορές την ημέρα δεν έχει επαληθευτεί.",
        },
        "times": times,
        "outer_gulf_max": outer,
        "cells": cells,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"→ {out.relative_to(G.ROOT)}: {len(cells)} κελιά, κοντινότερο {nearest['km']} km, βορειότερο {north:.3f} Β, {len(times)} ώρες")
    return 0


if __name__ == "__main__":
    sys.exit(main())
