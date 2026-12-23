#!/usr/bin/env python3
"""
CAMS — ΠΡΟΓΝΩΣΗ ΣΚΟΝΗΣ ΚΑΙ ΚΑΠΝΟΥ ΠΥΡΚΑΓΙΑΣ ΣΤΟ ΚΕΛΙ ΤΟΥ ΣΗΜΕΙΟΥ ΑΝΑΦΟΡΑΣ (live-data Phase 6 μέσω CAMS ADS, owner 2026-09-14).

ΠΗΓΗ. CAMS European air quality forecasts — ADS `cams-europe-air-quality-forecasts`, DOI 10.24381/a4005cee. ENSEMBLE
(διάμεσος έντεκα συστημάτων), επίπεδο 0 (επιφάνεια: πρώτο στρώμα μοντέλου 20–45 m πάνω από το έδαφος, το ύψος εδάφους
δεν αποθηκεύεται), κύκλος 00:00 UTC, ορίζοντας 0–96 h ωριαία, πλέγμα 0,1°. Αρχείο παραγωγής: Meteo France. Άδεια CC BY 4.0.
Τεκμηρίωση που διαβάστηκε: «CAMS Regional: European air quality analysis and forecast data documentation» (ECMWF
Confluence, ενημέρωση 2026-03-16) — εγγυημένη διαθεσιμότητα ensemble 0–48 h ως 08:00 UTC, 49–96 h ως 10:00 UTC.

ΚΛΕΙΔΙ (2026-09-14). Το ADS και το EWDS είναι ο ΙΔΙΟΣ λογαριασμός ECMWF και δέχονται το ίδιο προσωπικό
token (επαληθεύτηκε: verification/pat 200, άδεια `cc-by` αποδεκτή στο ADS). Διαβάζεται από το `~/.ecmwfdatastoresrc` και
στέλνεται ΜΟΝΟ στο ADS. Κανένα δεύτερο αρχείο με key, κανένα key σε έξοδο.

ΤΙ ΚΡΑΤΙΕΤΑΙ.
  • Σκόνη (`dust`) και καπνός πυρκαγιάς (`pm10_wildfires` → `pmwf_conc`). ΚΑΙ ΤΑ ΔΥΟ ΠΕΙΡΑΜΑΤΙΚΑ: η τεκμηρίωση CAMS Regional
    τα γράφει «experimental and without evaluation», ενώ η περιγραφή του dataset στο ADS βάζει τη σκόνη στα επικυρωμένα.
    Δύο επίσημες πηγές διαφωνούν — κρατιέται η συντηρητική ανάγνωση, και η αντίφαση καταγράφεται (docs/24 §2.111).
  • PM10, PM2,5, NO₂, O₃ και SO₂ κατεβαίνουν για το ΣΥΜΠΕΡΑΣΜΑ του αέρα (D-60 κανόνας 4, D-62) και βγαίνουν στην οθόνη ΜΟΝΟ ως
    ζώνη του European AQI, με σήμανση μοντέλου. Ως σειρά τιμών ΔΕΝ δημοσιεύονται. Για το PM10 ο λόγος μένει: ίδια μονάδα με τον σταθμό του ΟΛΘ στο
    /weather — ένα μοντέλο κελιού 10 km δίπλα σε μέτρηση θα διαβαζόταν ως η ίδια σειρά.
  • Καμία σύνδεση σκόνης με χλωροφύλλη ή θρεπτικά του κόλπου (docs/24 §2.15).

ΠΑΓΙΔΑ ΧΡΟΝΟΥ. Το `time` του NetCDF ΔΕΝ είναι χρονοσφραγίδα: float «hours» 0…96, και η βάση ζει μόνο σε κείμενο (global
`FORECAST: 'Europe, 20260914+[0H_96H]'`). Διαβάζεται από εκεί και ελέγχεται: βάση = ζητούμενη ημέρα, 97 βήματα, 0…96 ανά ώρα,
ίδια ημερομηνία και στο `long_name` του `time`.

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/cams/cams_air_forecast.py             # λήψη + artefact
        tools/copernicus/.venv/bin/python tools/cams/cams_air_forecast.py --no-fetch  # μόνο το νεότερο τοπικό αρχείο
        … --region <slug>                                                                  # άλλη περιοχή (προεπιλογή: thermaikos)
ΕΞΟΔΟΙ: 0 εντάξει · 3 καμία πρόγνωση · 4 αρχείο που δεν περνά τους ελέγχους. Σε κάθε αποτυχία το προηγούμενο JSON μένει.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import re
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import xarray as xr

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import regions as G  # noqa: E402

RC = Path.home() / ".ecmwfdatastoresrc"
BASE = "https://ads.atmosphere.copernicus.eu/api/retrieve/v1"
DATASET = "cams-europe-air-quality-forecasts"
DOI = "10.24381/a4005cee"
RAW_GLOB = "cams_eu_aq_forecast_*.nc"
HORIZON_H = 96
GUARANTEED_UTC_HOUR = 10                        # 49–96 h εγγυημένα ως 10:00 UTC (τεκμηρίωση CAMS Regional)
MAX_CELL_KM = 8.0                               # μισή διαγώνιος κελιού 0,1° στα 40,6° ≈ 7 km
POLL_S, MAX_WAIT_S = 8, 1800
UNITS = "µg/m3"
FORECAST_ATTR = re.compile(r"(\d{8})\+\[(\d+)H_(\d+)H\]")

# όνομα στο αίτημα → (όνομα στο NetCDF, κλειδί artefact, δημοσιεύεται ως σειρά τιμών)
VARS = {
    "dust": ("dust", "dust", True),
    "pm10_wildfires": ("pmwf_conc", "smoke", True),
    "particulate_matter_10um": ("pm10_conc", "pm10", False),
    "particulate_matter_2.5um": ("pm2p5_conc", "pm2_5", False),
    "nitrogen_dioxide": ("no2_conc", "no2", False),
    "ozone": ("o3_conc", "o3", False),
    "sulphur_dioxide": ("so2_conc", "so2", False),
}

CITATION = (
    "METEO FRANCE, Institut national de l'environnement industriel et des risques (Ineris), Aarhus University, Norwegian "
    "Meteorological Institute (MET Norway), Jülich Institut für Energie- und Klimaforschung (IEK), Institute of Environmental "
    "Protection – National Research Institute (IEP-NRI), Koninklijk Nederlands Meteorologisch Instituut (KNMI), Nederlandse "
    "Organisatie voor toegepast-natuurwetenschappelijk onderzoek (TNO), Swedish Meteorological and Hydrological Institute "
    "(SMHI), Finnish Meteorological Institute (FMI), Italian National Agency for New Technologies, Energy and Sustainable "
    "Economic Development (ENEA) and Barcelona Supercomputing Center (BSC) (2022): CAMS European air quality forecasts, "
    "ENSEMBLE data. Copernicus Atmosphere Monitoring Service (CAMS) Atmosphere Data Store (ADS). (Accessed on {accessed}), "
    "https://ads.atmosphere.copernicus.eu/datasets/cams-europe-air-quality-forecasts?tab=overview"
)


class NoForecast(RuntimeError):
    pass


class BadFile(RuntimeError):
    pass


def km(a: float, b: float, c: float, d: float) -> float:
    """Ίδια προσέγγιση με το `build_river_series.km` — οι αποστάσεις του καταλόγου συγκρίνονται μεταξύ τους."""
    return float(math.hypot((a - c) * 111.32, (b - d) * 111.32 * math.cos(math.radians(a))))


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ── ΛΗΨΗ ─────────────────────────────────────────────────────────────────────────────────────────────────────────────

def token() -> str:
    if not RC.exists():
        raise NoForecast(f"λείπει το {RC} — ο λογαριασμός ECMWF του EWDS είναι και του ADS")
    for line in RC.read_text().splitlines():
        if line.startswith("key:"):
            return line.split(":", 1)[1].strip()
    raise NoForecast(f"το {RC} δεν έχει γραμμή `key:`")


def _call(url: str, key: str, body: dict | None = None) -> tuple[int, dict]:
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"PRIVATE-TOKEN": key, "Content-Type": "application/json"},
                                 method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {}


def area(region: G.Region) -> list[float]:
    """Το κουτί με τη σειρά του ADS: [N, W, S, E]. Του Θερμαϊκού είναι ίδιο με το EFAS."""
    b = region.cfg["air"]["box"]
    return [b["north"], b["west"], b["south"], b["east"]]


def raw_path(day: dt.date, raw: Path) -> Path:
    return raw / f"cams_eu_aq_forecast_{day:%Y%m%d}.nc"


def request_inputs(day: dt.date, region: G.Region) -> dict:
    return {"variable": list(VARS), "model": ["ensemble"], "level": ["0"], "date": [f"{day}/{day}"],
            "type": ["forecast"], "time": ["00:00"], "leadtime_hour": [str(h) for h in range(HORIZON_H + 1)],
            "data_format": "netcdf_zip", "area": area(region)}


def fetch_day(day: dt.date, key: str, region: G.Region) -> Path:
    raw = region.external("cams")
    s, r = _call(f"{BASE}/processes/{DATASET}/execution", key, {"inputs": request_inputs(day, region)})
    job = r.get("jobID")
    if not job:
        raise NoForecast(f"{day}: το αίτημα απορρίφθηκε (HTTP {s}) {str(r.get('title', ''))[:80]}")
    t0, status = time.time(), "accepted"
    while time.time() - t0 < MAX_WAIT_S:
        status = _call(f"{BASE}/jobs/{job}", key)[1].get("status", "?")
        if status in ("successful", "failed", "rejected", "dismissed"):
            break
        time.sleep(POLL_S)
    if status != "successful":
        raise NoForecast(f"{day}: εργασία «{status}»")
    asset = _call(f"{BASE}/jobs/{job}/results", key)[1].get("asset", {}).get("value", {})
    if not asset.get("href"):
        raise NoForecast(f"{day}: δεν επιστράφηκε σύνδεσμος")
    raw.mkdir(parents=True, exist_ok=True)
    zpart = raw / f".{day:%Y%m%d}.zip.part"
    urllib.request.urlretrieve(asset["href"], zpart)
    if asset.get("file:size") and zpart.stat().st_size != asset["file:size"]:
        zpart.unlink()
        raise NoForecast(f"{day}: μέγεθος {zpart.stat().st_size if zpart.exists() else '—'} ≠ δηλωμένο")
    with zipfile.ZipFile(zpart) as z:
        members = [n for n in z.namelist() if n.endswith(".nc")]
        if len(members) != 1:
            raise BadFile(f"{day}: το zip έχει {members} — περίμενα ένα NetCDF")
        npart = raw_path(day, raw).with_suffix(".part.nc")
        npart.write_bytes(z.read(members[0]))
    zpart.unlink()
    npart.replace(raw_path(day, raw))
    return raw_path(day, raw)


def candidate_days(now: dt.datetime) -> list[dt.date]:
    """Σήμερα μόνο μετά την εγγυημένη ώρα όλου του ορίζοντα· αλλιώς χθες. Χθες είναι πάντα η εφεδρεία."""
    today = now.date()
    return ([today] if now.hour >= GUARANTEED_UTC_HOUR else []) + [today - dt.timedelta(days=1)]


# ── ΑΝΑΓΝΩΣΗ ΚΑΙ ΕΛΕΓΧΟΙ ─────────────────────────────────────────────────────────────────────────────────────────────

def read_forecast(path: Path, ref: tuple[float, float], expect_day: dt.date | None = None) -> dict:
    with xr.open_dataset(path) as ds:
        m = FORECAST_ATTR.search(str(ds.attrs.get("FORECAST", "")))
        if not m:
            raise BadFile(f"{path.name}: χωρίς global FORECAST «ΕΕΕΕΜΜΗΗ+[0H_96H]» — η βάση δεν είναι γνωστή")
        base_day = dt.datetime.strptime(m.group(1), "%Y%m%d").date()
        if (int(m.group(2)), int(m.group(3))) != (0, HORIZON_H):
            raise BadFile(f"{path.name}: ορίζοντας {m.group(2)}–{m.group(3)} h ≠ 0–{HORIZON_H}")
        if expect_day is not None and base_day != expect_day:
            raise BadFile(f"{path.name}: βάση {base_day} ≠ ζητούμενη {expect_day}")
        t = ds["time"]
        if t.attrs.get("units") != "hours" or m.group(1) not in str(t.attrs.get("long_name", "")):
            raise BadFile(f"{path.name}: `time` χωρίς «hours» ή με άλλη ημερομηνία στο long_name")
        if t.size != HORIZON_H + 1 or not np.array_equal(t.values.astype(float), np.arange(HORIZON_H + 1, dtype=float)):
            raise BadFile(f"{path.name}: βήματα {t.size}, όχι 0…{HORIZON_H} ανά ώρα")
        if "level" in ds.coords and not np.array_equal(ds["level"].values, [0]):
            raise BadFile(f"{path.name}: επίπεδο {ds['level'].values} ≠ επιφάνεια")
        la, lo = ref
        lats, lons = ds["latitude"].values, ds["longitude"].values
        i, j = int(np.abs(lats - la).argmin()), int(np.abs(lons - lo).argmin())
        clat, clon = float(lats[i]), float(lons[j])
        dist = km(la, lo, clat, clon)
        if dist > MAX_CELL_KM:
            raise BadFile(f"{path.name}: το κοντινότερο κελί απέχει {dist:.1f} km — εκτός κελιού του σημείου")
        series = {}
        for req, (nc, keyname, _pub) in VARS.items():
            if nc not in ds:
                raise BadFile(f"{path.name}: λείπει η μεταβλητή {nc} ({req})")
            if ds[nc].attrs.get("units") != UNITS:
                raise BadFile(f"{path.name}: {nc} σε «{ds[nc].attrs.get('units')}» ≠ «{UNITS}»")
            v = ds[nc].isel(latitude=i, longitude=j).squeeze().values.astype(float)
            if v.shape != (HORIZON_H + 1,):
                raise BadFile(f"{path.name}: {nc} σχήμα {v.shape}")
            if np.any(v[np.isfinite(v)] < 0):
                raise BadFile(f"{path.name}: {nc} αρνητική συγκέντρωση")
            # Απουσία = null, ΠΟΤΕ 0.
            series[keyname] = [None if not np.isfinite(x) else round(float(x), 3) for x in v]
        attrs = {k: str(ds.attrs.get(k)) for k in ("title", "institution", "source") if k in ds.attrs}
    base = dt.datetime.combine(base_day, dt.time(0, 0), tzinfo=dt.timezone.utc)
    return dict(base_time=base.strftime("%Y-%m-%dT%H:%M:%SZ"),
                times=[(base + dt.timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ") for h in range(HORIZON_H + 1)],
                cell=dict(lat=round(clat, 4), lon=round(clon, 4), km_from_reference=round(dist, 2)),
                series=series, attrs=attrs)


def build(fc: dict, path: Path, fetched_at: dt.datetime, now: dt.datetime, region: G.Region) -> dict:
    return {"_meta": dict(
        region=region.slug,
        dataset=DATASET, title="CAMS European air quality forecasts", doi=DOI, doi_url=f"https://doi.org/{DOI}",
        model="ensemble", level="0", type="forecast", units="µg/m³",
        variables={key: f"{req} ({nc})" for req, (nc, key, _pub) in VARS.items()},
        published=["dust", "smoke"],
        conclusion_only=dict(keys=["pm10", "pm2_5", "no2", "o3", "so2"], why="μόνο μέσα στο συμπέρασμα του αέρα, ως ζώνη του European AQI "
                             "(D-60, D-62)· ποτέ ως σειρά τιμών δίπλα σε μέτρηση σταθμού"),
        validation=dict(
            status="EXPERIMENTAL",
            documentation="CAMS Regional documentation (ECMWF Confluence, ενημέρωση 2026-03-16): DUST και PM10_WF «experimental and without evaluation and to be used with caution»",
            ads_description="περιγραφή dataset στο ADS: «only nitrogen monoxide, nitrogen dioxide, sulphur dioxide, ozone, PM2.5, PM10 and dust are regularly validated»",
            reading="οι δύο πηγές διαφωνούν για τη σκόνη — κρατιέται η συντηρητική ανάγνωση: και τα δύο πειραματικά",
        ),
        base_time=fc["base_time"], horizon_hours=HORIZON_H,
        timestamp_semantics="βήμα h = βάση 00:00 UTC + h ώρες (βήμα 0 = βάση)· αν η ωριαία τιμή είναι στιγμιαία ή ωριαίος μέσος δεν δηλώνεται στην τεκμηρίωση που διαβάστηκε",
        availability="εγγυημένη διαθεσιμότητα ensemble: 0–48 h ως 08:00 UTC, 49–96 h ως 10:00 UTC (τεκμηρίωση CAMS Regional)",
        fetched_at=fetched_at.strftime("%Y-%m-%dT%H:%M:%SZ"), generated_at=now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        file=dict(path=str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path), sha256=sha256(path),
                  bytes=path.stat().st_size),
        producer_file=fc["attrs"],
        cell=dict(fc["cell"], size="GRID_CELL 0,1°: ~11,1 km Β–Ν × ~8,4 km Α–Δ"),
        reference_point=dict(lat=region.point[0], lon=region.point[1], source=f"config/regions/{region.slug}.json"),
        surface_note="επίπεδο 0 = πρώτο στρώμα μοντέλου, 20–45 m πάνω από το έδαφος· το ύψος εδάφους δεν αποθηκεύεται",
        licence="CC BY 4.0", licence_url="https://spdx.org/licenses/CC-BY-4.0",
        attribution="CAMS European air quality forecasts, ENSEMBLE — Copernicus Atmosphere Monitoring Service (CC BY 4.0), τροποποιημένο: σειρά στο κελί του σημείου αναφοράς",
        citation=CITATION.format(accessed=fetched_at.strftime("%d-%b-%Y").upper()),
        not_measuring="πρόγνωση μοντέλου, όχι μέτρηση· καμία σύνδεση σκόνης με το νερό του κόλπου",
    ), "times": fc["times"], "series": fc["series"]}


def have(day: dt.date, out: Path) -> bool:
    """Έχει το JSON ήδη αυτή τη βάση (ή νεότερη) με όλους τους ρύπους;"""
    try:
        d = json.loads(out.read_text(encoding="utf-8"))
        return d["_meta"]["base_time"][:10] >= day.isoformat() and set(d["series"]) == {key for _nc, key, _pub in VARS.values()}
    except (OSError, ValueError, KeyError):
        return False


def newest_local(raw: Path) -> Path | None:
    files = sorted(raw.glob(RAW_GLOB))
    return files[-1] if files else None


def main(argv: list[str] | None = None, out: Path | None = None, raw: Path | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--no-fetch", action="store_true", help="μόνο το νεότερο τοπικό αρχείο")
    ap.add_argument("--if-newer", action="store_true", help="τίποτα αν το JSON έχει ήδη τη νεότερη διαθέσιμη βάση")
    ap.add_argument("--region", **G.ARG)
    a = ap.parse_args(argv)
    region = G.load(a.region)
    out, raw = out or region.derived / "cams_air_forecast.json", raw or region.external("cams")
    now = dt.datetime.now(dt.timezone.utc)
    path, day = None, None
    if a.if_newer and have(candidate_days(now)[0], out):
        print(f"ίδια βάση ({candidate_days(now)[0]}) — το αρχείο μένει")
        return 0
    try:
        if not a.no_fetch:
            key, errors = token(), []
            for d in candidate_days(now):
                try:
                    path, day = fetch_day(d, key, region), d
                    break
                except (NoForecast, BadFile) as e:
                    errors.append(str(e))
            if path is None:
                raise NoForecast(" · ".join(errors))
            for old in raw.glob(RAW_GLOB):
                if old != path:
                    old.unlink()
        else:
            path = newest_local(raw)
            if path is None:
                raise NoForecast(f"κανένα {RAW_GLOB} στο {raw}")
        fc = read_forecast(path, region.point, expect_day=day)
        art = build(fc, path, dt.datetime.fromtimestamp(path.stat().st_mtime, dt.timezone.utc), now, region)
    except NoForecast as e:
        print(f"✗ καμία πρόγνωση: {e} — το προηγούμενο JSON μένει")
        return 3
    except BadFile as e:
        print(f"✗ αρχείο: {e} — το προηγούμενο JSON μένει")
        return 4
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.stem + ".part.json")
    tmp.write_text(json.dumps(art, ensure_ascii=False, indent=1) + "\n")
    tmp.replace(out)
    s = art["series"]
    print(f"✓ {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out} · βάση {art['_meta']['base_time']} · κελί "
          f"{art['_meta']['cell']['lat']}/{art['_meta']['cell']['lon']} ({art['_meta']['cell']['km_from_reference']} km) · "
          f"μέγιστο σκόνη {max(x for x in s['dust'] if x is not None)} · καπνός {max(x for x in s['smoke'] if x is not None)} µg/m³")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
