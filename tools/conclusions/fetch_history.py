#!/usr/bin/env python3
"""
ΙΣΤΟΡΙΚΟ ΓΙΑ ΤΗ ΔΟΚΙΜΗ ΤΩΝ ΣΥΜΠΕΡΑΣΜΑΤΩΝ (D-62) — ό,τι χρειάζεται το `backtest.py` και δεν είναι σε git.

ΤΙ ΚΑΤΕΒΑΖΕΙ, στο `data/external/conclusions/` (gitignored), με `MANIFEST.csv` (αρχείο, bytes, sha256, πηγή, ώρα)· για κάθε άλλη
περιοχή στο `data/external/regions/<slug>/conclusions/`:
  weather   Open-Meteo Previous Runs, ICON-EU στο σημείο καιρού: η πρόγνωση όπως ήταν 1, 2 και 3 ημέρες πριν
  airport   GHCNh (NOAA), το όργανο της δοκιμής για τα δύο κλειστά έτη — ΟΧΙ για τον Θερμαϊκό, που έχει το δικό του αρχείο (D-55)
  air       Open-Meteo, αρχείο CAMS Europe: ΜΟΝΟ οι πρώτες 24 ώρες κάθε κύκλου (ίδιες με το δικό μας αίτημα στο ADS)
  stations  ΕΟΠ, ωριαίες τιμές των σταθμών της περιοχής (ώρες αρχείου σε UTC+1)
  waves     Copernicus Marine: ανάλυση κυμάτων στην έκταση της πρότασης· στον Θερμαϊκό και επανανάλυση στον Άθω, για τη σημαδούρα
  cams      ADS, παλιές προγνώσεις CAMS με ΟΛΟ τον ορίζοντα, για τέσσερις μήνες — συμπληρωματικός έλεγχος για τις ώρες 24–95. Πέντε
            αιτήματα στη σειρά, ως 30 λεπτά το καθένα: τρέχει μόνο αν ζητηθεί με το όνομά του

Οι δορυφορικές θερμοκρασίες έρχονται με το `tools/copernicus/fetch_sst_satellite.py`· η σημαδούρα Άθως υπάρχει ήδη στο `data/external`.

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/conclusions/fetch_history.py [weather airport air stations waves cams] [--region <slug>] [--force]
        Χωρίς όνομα: όλα εκτός από το cams. Ό,τι υπάρχει δεν ξανακατεβαίνει. Κλειδιά: μόνο τα αρχεία του χρήστη, ποτέ σε έξοδο.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import sys
import time
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import regions as G  # noqa: E402

UA = {"User-Agent": "research-backtest/1.0", "Accept": "*/*"}

WEATHER_MODEL = "icon_eu"
WEATHER_VARS = ("wind_speed_10m", "wind_direction_10m", "precipitation")
AIR_VARS = ("pm10", "pm2_5", "nitrogen_dioxide", "ozone", "sulphur_dioxide", "dust")
# ΜΟΝΟ ΚΛΕΙΣΤΑ ΕΤΗ από το αρχείο της NOAA (D-56): το τρέχον έτος ξαναγράφεται στην πηγή. Βαθμονόμηση στο 2024, δοκιμή σε όλο το 2025.
AIRPORT_YEARS = (2024, 2025)
CAMS_MONTHS = ("2025-01", "2025-04", "2025-07", "2025-10")
CAMS_VARS = ("particulate_matter_2.5um", "particulate_matter_10um", "nitrogen_dioxide", "ozone")
SMOKE_SPAN = ("2025-07-01", "2025-09-30")


def _get(url: str, data: bytes | None = None, timeout: int = 120) -> bytes:
    head = {**UA, **({"Content-Type": "application/json"} if data else {})}
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=head), timeout=timeout) as r:
        return r.read()


def folder(r: G.Region) -> Path:
    return r.external("conclusions")


def _save(r: G.Region, rel: str, body: bytes, source: str) -> str:
    p = folder(r) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    part = p.with_name(p.name + ".part")
    part.write_bytes(body)
    part.replace(p)
    _manifest(r, p, source)
    return f"✓ {rel} ({len(body):,} bytes)"


def _manifest(r: G.Region, p: Path, source: str) -> None:
    m = folder(r) / "MANIFEST.csv"
    rows = {x["file"]: x for x in csv.DictReader(m.open(encoding="utf-8"))} if m.exists() else {}
    rel = str(p.relative_to(folder(r)))
    rows[rel] = dict(file=rel, bytes=p.stat().st_size, sha256=hashlib.sha256(p.read_bytes()).hexdigest(), source=source,
                     fetched_at=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    with m.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["file", "bytes", "sha256", "source", "fetched_at"])
        w.writeheader()
        w.writerows(rows[k] for k in sorted(rows))


def _years(first: dt.date) -> list[tuple[str, str]]:
    last, out, a = dt.date.today() - dt.timedelta(days=2), [], first
    while a <= last:
        b = min(dt.date(a.year, 12, 31), last)
        out.append((a.isoformat(), b.isoformat()))
        a = b + dt.timedelta(days=1)
    return out


def weather(r: G.Region, force: bool) -> None:
    lags = ("", "_previous_day1", "_previous_day2", "_previous_day3")
    for a, b in _years(dt.date(2024, 1, 25)):
        rel = f"weather/{WEATHER_MODEL}_{a[:4]}.json"
        if (folder(r) / rel).exists() and not force:
            continue
        q = dict(latitude=r.weather_point[0], longitude=r.weather_point[1], models=WEATHER_MODEL, timezone="UTC", wind_speed_unit="ms",
                 start_date=a, end_date=b, hourly=",".join(v + s for v in WEATHER_VARS for s in lags))
        print(_save(r, rel, _get("https://previous-runs-api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(q)),
                    "Open-Meteo Previous Runs API"))


def airport(r: G.Region, force: bool) -> None:
    """Το ετήσιο αρχείο της NOAA στη δική μας μακριά μορφή, ίδια με του Θερμαϊκού (`tools/noaa/ghcnh.py`), για να το διαβάζει το ίδιο backtest."""
    if r.slug == G.HOME:
        print("airport: ο Θερμαϊκός έχει το αρχείο του στο data/external/noaa/ghcnh (tools/noaa)")
        return
    sys.path.insert(0, str(ROOT / "tools" / "noaa"))
    import ghcnh as N
    import pyarrow.parquet as pq
    st = r.cfg["weather"]["station"]["id"]
    for y in AIRPORT_YEARS:
        rel = f"airport/{st}/{y}.parquet"
        if (folder(r) / rel).exists() and not force:
            continue
        url = N.year_url(st, y)
        body = io.BytesIO()
        N.normalize(pq.read_table(io.BytesIO(_get(url))), station_id=st, year=y, raw_ref=url).to_parquet(body, index=False)
        print(_save(r, rel, body.getvalue(), "NOAA/NCEI GHCNh, by-year parquet"))


def air(r: G.Region, force: bool) -> None:
    for a, b in _years(dt.date(2023, 10, 1)):
        rel = f"air/cams_first_day_{a[:4]}.json"
        if (folder(r) / rel).exists() and not force:
            continue
        q = dict(latitude=r.point[0], longitude=r.point[1], domains="cams_europe", timezone="UTC", start_date=a, end_date=b,
                 hourly=",".join(AIR_VARS))
        print(_save(r, rel, _get("https://air-quality-api.open-meteo.com/v1/air-quality?" + urllib.parse.urlencode(q)),
                    "Open-Meteo Air Quality API (CAMS Europe)"))


def stations(r: G.Region, force: bool) -> None:
    api = "https://eeadmz1-downloads-api-appservice.azurewebsites.net/ParquetFile/urls"
    jobs = []
    # Τέλος = χθες (UTC): με ημερομηνία που δεν έχει τελειώσει η υπηρεσία επιστρέφει κενή λίστα για τα up-to-date, χωρίς σφάλμα.
    for ds, tag in ((1, "e2a"), (2, "e1a")):
        body = dict(countries=["GR"], cities=[r.cfg["air"]["city"]], pollutants=["PM10", "PM2.5", "NO2", "O3", "SO2"], dataset=ds,
                    dateTimeStart="2023-10-01T00:00:00.000Z", dateTimeEnd=f"{dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=1)}T00:00:00.000Z",
                    aggregationType="hour")
        for u in _get(api, json.dumps(body).encode()).decode().splitlines():
            u = u.strip()
            if u.endswith(".parquet") and any(s in u for s in r.cfg["air"]["stations"]):
                rel = f"stations/{tag}_{u.rsplit('/', 1)[-1]}"
                if force or not (folder(r) / rel).exists():
                    jobs.append((rel, u))
    with ThreadPoolExecutor(5) as ex:
        for (rel, _), body in zip(jobs, ex.map(lambda j: _get(j[1]), jobs)):
            print(_save(r, rel, body, "ΕΟΠ (EEA) Air Quality download service"))


def cams(r: G.Region, force: bool) -> None:
    sys.path.insert(0, str(ROOT / "tools" / "cams"))
    import cams_air_forecast as C  # το ίδιο κλειδί και το ίδιο κουτί με την καθημερινή λήψη
    todo = []
    for m in CAMS_MONTHS:
        y, mo = map(int, m.split("-"))
        last = (dt.date(y + mo // 12, mo % 12 + 1, 1) - dt.timedelta(days=1)).isoformat()
        todo.append((f"cams/leads_{m}.zip", f"{m}-01/{last}", CAMS_VARS, range(0, 96, 3)))
    todo.append((f"cams/smoke_{SMOKE_SPAN[0][:4]}.zip", "/".join(SMOKE_SPAN), ("pm10_wildfires",), range(0, 24, 3)))
    todo = [t for t in todo if force or not (folder(r) / t[0]).exists()]
    if not todo:
        return
    key = C.token()
    # ΕΝΑ ΑΙΤΗΜΑ ΤΗ ΦΟΡΑ: πέντε μαζί απορρίφθηκαν τα τέσσερα (2026-12-23).
    for rel, dates, variables, leads in todo:
        body = {"variable": list(variables), "model": ["ensemble"], "level": ["0"], "date": [dates], "type": ["forecast"],
                "time": ["00:00"], "leadtime_hour": [str(h) for h in leads], "data_format": "netcdf_zip", "area": C.area(r)}
        t0 = time.time()
        s, ans = C._call(f"{C.BASE}/processes/{C.DATASET}/execution", key, {"inputs": body})
        job, st = ans.get("jobID"), ans.get("status", "?")
        while job and st in ("accepted", "running") and time.time() - t0 < 1800:
            time.sleep(10)
            st = C._call(f"{C.BASE}/jobs/{job}", key)[1].get("status", "?")
        res = C._call(f"{C.BASE}/jobs/{job}/results", key)[1] if job else ans
        if st != "successful":
            print(f"✗ {rel}: HTTP {s}, «{st}» — {str(res.get('traceback') or res.get('detail') or res.get('title'))[-300:]}", flush=True)
            continue
        # Ένα NetCDF ανά ημέρα βάσης (ENS_FORECAST_2025-01-01.nc), ή ΕΝΑ για όλο το διάστημα όταν ζητιέται μόνο η πρώτη ημέρα. Μένει το
        # zip όπως ήρθε, και το backtest διαβάζει μέσα του.
        raw = _get(res["asset"]["value"]["href"], timeout=600)
        a, b = (dt.date.fromisoformat(x) for x in dates.split("/"))
        with zipfile.ZipFile(io.BytesIO(raw)) as zf:
            n = sum(name.endswith(".nc") for name in zf.namelist())
        if n not in (1, (b - a).days + 1):
            print(f"✗ {rel}: {n} αρχεία για {(b - a).days + 1} ημέρες", flush=True)
            continue
        print(_save(r, rel, raw, f"ADS {C.DATASET}"), f"σε {time.time() - t0:.0f} s", flush=True)


def waves(r: G.Region, force: bool) -> None:
    import copernicusmarine as cm
    lons, lats = zip(*r.cfg["wave"]["area"])
    jobs = [("waves/outer_gulf.nc", "cmems_mod_med_wav_anfc_4.2km_PT1H-i", (min(lats), max(lats), min(lons), max(lons)), "2024-11-06",
             (dt.date.today() - dt.timedelta(days=2)).isoformat())]
    if r.slug == G.HOME:
        jobs.append(("waves/athos_reanalysis.nc", "cmems_mod_med_wav_my_4.2km_PT1H-i", (39.95, 40.0, 24.70, 24.76), "2000-05-01", "2022-12-01"))
    for rel, ds, (s, n, w, e), a, b in jobs:
        path = folder(r) / rel
        if path.exists() and not force:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        cm.subset(dataset_id=ds, variables=["VHM0"], minimum_latitude=s, maximum_latitude=n, minimum_longitude=w, maximum_longitude=e,
                  start_datetime=a, end_datetime=b, output_directory=str(path.parent), output_filename=path.name,
                  overwrite=True, disable_progress_bar=True, service="timeseries")
        _manifest(r, path, f"Copernicus Marine {ds}")
        print(f"✓ {rel} ({path.stat().st_size:,} bytes)")


PARTS = dict(weather=weather, airport=airport, air=air, stations=stations, waves=waves, cams=cams)
TOPIC = dict(weather="weather", airport="weather", air="air", stations="air", waves="wave", cams="air")      # ποιο θέμα το χρειάζεται

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Ιστορικό για το backtest των συμπερασμάτων")
    ap.add_argument("parts", nargs="*", choices=[*PARTS, []], default=[])
    ap.add_argument("--region", **G.ARG)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    region = G.load(a.region)
    folder(region).mkdir(parents=True, exist_ok=True)
    for name in a.parts or [p for p in PARTS if p != "cams"]:
        if TOPIC[name] in region.topics:
            PARTS[name](region, a.force)
