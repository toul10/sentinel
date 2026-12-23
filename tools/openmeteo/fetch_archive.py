#!/usr/bin/env python3
"""
J6a — Open-Meteo **archive** API: το ωριαίο μετεωρολογικό αρχείο που λείπει.

ΓΙΑΤΙ ΥΠΑΡΧΕΙ (2026-09-09). Το `docs/70` §2 έγραφε ότι το archive API «δεν έχει δοκιμαστεί
ακόμη» και το `docs/23` §4.3 στηρίζει πάνω του δύο σταθερές που σήμερα είναι ΥΠΟΘΕΣΕΙΣ:
`RAIN_THR` και `WIND_THR` του weather veto. Χωρίς αυτές, ο κανόνας του `22`:771-773 (P80 ανά
μήνα σε zero-inflated βροχή) δίνει κατώφλι ~0 mm το καλοκαίρι, δηλαδή **κάθε** candidate
υποβαθμίζεται σε `watch` — μηδέν δημόσια alerts από κατασκευή.

ΤΙ ΚΑΝΕΙ ΔΙΑΦΟΡΕΤΙΚΑ ΑΠΟ ΤΟ `22`, ΚΑΤΑ ΤΟ `23` §4.3:
  - P80 της κατανομής **ΥΓΡΩΝ** ημερών (> 0,5 mm), όχι όλων των ημερών.
  - Δάπεδα: **5 mm/24 h**, **10 mm/72 h**, **8 m/s** άνεμος (όλα `ASSUMED`, `23` §4.3).
  - Τελεστής `>` (όχι `>=`), ώστε μια ημέρα ίση με το κατώφλι να μην vetάρει.
  - **ΧΩΡΙΣ `RIVER_THR`** — αυτό είναι J6b και περιμένει την απόφαση M-13 για τα σημεία λεκάνης.

ΔΥΟ ΠΑΓΙΔΕΣ ΤΟΥ API, ΕΠΑΛΗΘΕΥΜΕΝΕΣ:
  1. Ο άνεμος γυρίζει σε **km/h** by default → `wind_speed_unit=ms` (το ίδιο ζητά και το
     `tools/conclusions/fetch_weather.py`).
  2. Επιστρέφεται το **κέντρο του κελιού**, όχι το ζητούμενο σημείο — και **το archive και το
     forecast API δεν δίνουν το ίδιο κελί**: για 40,616/22,936 το archive γυρίζει
     40,668/22,946 ενώ το forecast 40,5625/23,0. Καταγράφεται ανά σημείο στο
     `veto_thresholds.json` (`grid_returned`) και είναι μέρος της προέλευσης, όχι λεπτομέρεια.

ΧΡΗΣΗ:
  python3 tools/openmeteo/fetch_archive.py [--years N] [--no-forecast-check] [--dry-run]

Έξοδος:
  data/external/openmeteo/<point>_hourly.csv     ωριαίο αρχείο (ΕΚΤΟΣ git, `80` §2)
  data/derived/veto_thresholds.json              RAIN_THR/WIND_THR ανά μήνα ανά σημείο
  data/derived/meteo_baseline.json               μηνιαία κλιματολογία αέρα (z_air, `21`:1262)
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[2]
EXTERNAL = ROOT / "data" / "external" / "openmeteo"
DERIVED = ROOT / "data" / "derived"

ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
FORECAST = "https://api.open-meteo.com/v1/forecast"

# Τα δύο σημεία του `23` §10 J6a. Το buoy είναι **εκτίμηση από χάρτη** (`80` DA-6):
# position_quality = estimated_from_map, όχι surveyed. Γράφεται στην έξοδο.
POINTS: dict[str, tuple[float, float, str]] = {
    "mychos": (40.616, 22.936, "surveyed_target"),
    "buoy": (40.33, 22.62, "estimated_from_map"),
}

HOURLY = [
    "temperature_2m",
    "precipitation",
    "wind_speed_10m",
    "wind_direction_10m",
    "shortwave_radiation",
    "pressure_msl",
]

# `23` §4.3 — όλα ASSUMED, γράφονται στο json ως τέτοια.
WET_DAY_MM = 0.5  # τι μετράει ως «υγρή ημέρα» πριν το P80
FLOOR_RAIN_24H_MM = 5.0
FLOOR_RAIN_72H_MM = 10.0
FLOOR_WIND_MS = 8.0
P = 80  # percentile


def fetch(url: str, params: dict, retries: int = 4) -> dict:
    """Ένα GET με backoff. Το Open-Meteo δίνει 429 σε burst — περιμένουμε, δεν σπάμε."""
    qs = urllib.parse.urlencode(params, doseq=True)
    req = urllib.request.Request(
        f"{url}?{qs}", headers={"User-Agent": "open-data-platform/1.0"}
    )
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503) and attempt < retries - 1:
                wait = 5 * (attempt + 1)
                print(f"    HTTP {e.code} — ξαναδοκιμή σε {wait}s", flush=True)
                time.sleep(wait)
                continue
            raise
    raise RuntimeError("unreachable")


def percentile(xs: list[float], p: int) -> float:
    """Γραμμική παρεμβολή, ίδιος ορισμός με το numpy 'linear' — ώστε τα νούμερα να
    αναπαράγονται από το `a2_river.py` που ήδη χρησιμοποιεί numpy."""
    if not xs:
        return float("nan")
    s = sorted(xs)
    if len(s) == 1:
        return s[0]
    k = (len(s) - 1) * p / 100.0
    lo = int(k)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def rolling_max_12h(rows: list[dict]) -> dict[str, float]:
    """`22`:757 ορίζει `WIND_THR` πάνω σε **wind_max_12h**, όχι σε ημερήσιο max. Επιστρέφει,
    ανά ημέρα, το μέγιστο των κυλιόμενων 12ωρων παραθύρων που τελειώνουν μέσα σε αυτήν —
    δηλαδή τη χειρότερη «τελευταία 12ωρη» κατάσταση που θα έβλεπε ο κανόνας εκείνη την ημέρα."""
    ws = [(r["time"], r["wind_speed_10m"]) for r in rows]
    out: dict[str, float] = {}
    for i, (t, _) in enumerate(ws):
        if i < 11:
            continue
        win = [v for _, v in ws[i - 11 : i + 1] if v is not None]
        if len(win) < 12:
            continue
        d = t[:10]
        m = max(win)
        if m > out.get(d, -1.0):
            out[d] = m
    return out


def daily_from_hourly(rows: list[dict]) -> dict[str, dict]:
    """Ωριαία → ημερήσια (UTC). Ημέρα με **οποιοδήποτε** κενό δεν μπαίνει στα στατιστικά:
    ένα μερικό άθροισμα βροχής μοιάζει με ξηρή ημέρα και θα κατέβαζε το P80."""
    days: dict[str, dict] = {}
    for r in rows:
        d = r["time"][:10]
        s = days.setdefault(d, {"pr": 0.0, "wind": [], "temp": [], "n": 0, "gaps": 0})
        pr, w, t = r["precipitation"], r["wind_speed_10m"], r["temperature_2m"]
        if pr is None or w is None or t is None:
            s["gaps"] += 1
            continue
        s["pr"] += pr
        s["wind"].append(w)
        s["temp"].append(t)
        s["n"] += 1
    return {
        d: {
            "pr_24h": v["pr"],
            "wind_max": max(v["wind"]),
            "temp_mean": sum(v["temp"]) / len(v["temp"]),
            "complete": v["n"] == 24 and v["gaps"] == 0,
        }
        for d, v in days.items()
        if v["n"] > 0
    }


def thresholds(daily: dict[str, dict], w12: dict[str, float]) -> dict:
    """RAIN_THR (24 h και 72 h) + WIND_THR ανά μήνα, κατά `23` §4.3.

    Το `WIND_THR` βγαίνει από το **wind_max_12h** (`22`:757), όχι από το ημερήσιο max — το
    ημερήσιο κρατιέται δίπλα, γιατί η διαφορά τους είναι μικρή αλλά όχι μηδενική και κάποιος
    θα ρωτήσει ποιο από τα δύο τυπώθηκε."""
    keys = sorted(k for k, v in daily.items() if v["complete"])
    idx = {k: i for i, k in enumerate(keys)}
    out: dict[str, dict] = {}
    for m in range(1, 13):
        dm = [k for k in keys if int(k[5:7]) == m]
        wet24 = [daily[k]["pr_24h"] for k in dm if daily[k]["pr_24h"] > WET_DAY_MM]
        pr72: list[float] = []
        for k in dm:
            i = idx[k]
            if i >= 2 and keys[i - 1] == _prev(k) and keys[i - 2] == _prev(_prev(k)):
                pr72.append(sum(daily[keys[j]]["pr_24h"] for j in (i, i - 1, i - 2)))
        wet72 = [x for x in pr72 if x > WET_DAY_MM]
        winds12 = [w12[k] for k in dm if k in w12]
        winds_day = [daily[k]["wind_max"] for k in dm]
        p80_24 = percentile(wet24, P)
        p80_72 = percentile(wet72, P)
        p80_w = percentile(winds12, P)
        out[f"{m:02d}"] = {
            "rain_thr_24h_mm": round(max(p80_24, FLOOR_RAIN_24H_MM), 3),
            "rain_thr_72h_mm": round(max(p80_72, FLOOR_RAIN_72H_MM), 3),
            "wind_thr_ms": round(max(p80_w, FLOOR_WIND_MS), 3),
            "p80_wet_24h_mm": round(p80_24, 3) if wet24 else None,
            "p80_wet_72h_mm": round(p80_72, 3) if wet72 else None,
            "p80_wind_max12h_ms": round(p80_w, 3) if winds12 else None,
            "p80_wind_daily_max_ms": (
                round(percentile(winds_day, P), 3) if winds_day else None
            ),
            "floor_used_24h": p80_24 <= FLOOR_RAIN_24H_MM,
            "floor_used_72h": p80_72 <= FLOOR_RAIN_72H_MM,
            "floor_used_wind": p80_w <= FLOOR_WIND_MS,
            "n_days": len(dm),
            "n_wet_days_24h": len(wet24),
            # Ο έλεγχος του `23` §4.3: πόσες ημέρες/μήνα θα vetάρονταν πραγματικά.
            "veto_days_per_month_24h": round(
                sum(1 for k in dm if daily[k]["pr_24h"] > max(p80_24, FLOOR_RAIN_24H_MM))
                / max(1, len({k[:4] for k in dm})),
                2,
            ),
            "veto_days_per_month_wind": round(
                sum(1 for k in dm if w12.get(k, 0.0) > max(p80_w, FLOOR_WIND_MS))
                / max(1, len({k[:4] for k in dm})),
                2,
            ),
            # Ο πραγματικός veto είναι βροχή Ή άνεμος (`22`:752-779) — αυτός ο αριθμός
            # συγκρίνεται με το [3, 9] του design test, όχι οι δύο επιμέρους.
            "veto_days_per_month_any": round(
                sum(
                    1
                    for k in dm
                    if daily[k]["pr_24h"] > max(p80_24, FLOOR_RAIN_24H_MM)
                    or w12.get(k, 0.0) > max(p80_w, FLOOR_WIND_MS)
                )
                / max(1, len({k[:4] for k in dm})),
                2,
            ),
        }
    return out


def _prev(d: str) -> str:
    return (date.fromisoformat(d) - timedelta(days=1)).isoformat()


def baseline(daily: dict[str, dict]) -> dict:
    """Μηνιαία κλιματολογία αέρα — το `z_air` του `21`:1262-1266 θέλει μ και σ ανά μήνα."""
    out = {}
    for m in range(1, 13):
        t = [v["temp_mean"] for k, v in daily.items() if int(k[5:7]) == m and v["complete"]]
        if not t:
            continue
        mu = sum(t) / len(t)
        var = sum((x - mu) ** 2 for x in t) / max(1, len(t) - 1)
        out[f"{m:02d}"] = {
            "air_temp_mean_c": round(mu, 3),
            "air_temp_sd_c": round(var**0.5, 3),
            "air_temp_median_c": round(median(t), 3),
            "n_days": len(t),
        }
    return out


def forecast_check(lat: float, lon: float) -> dict:
    """archive vs forecast-API `past_days` για 90 ημέρες. ΠΡΟΣΟΧΗ στη διατύπωση (`23` §4.3):
    τα `past_days` του forecast API είναι **ανάλυση** του forecast μοντέλου, όχι πρόγνωση όπως
    εκδόθηκε. Άρα αυτό είναι analysis-vs-analysis και **δεν** είναι το σφάλμα πρόγνωσης."""
    end = datetime.now(timezone.utc).date() - timedelta(days=6)  # archive latency ~5 d
    start = end - timedelta(days=89)
    a = fetch(
        ARCHIVE,
        {
            "latitude": lat,
            "longitude": lon,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "hourly": ",".join(["temperature_2m", "precipitation", "wind_speed_10m"]),
            "wind_speed_unit": "ms",
            "timezone": "UTC",
        },
    )
    f = fetch(
        FORECAST,
        {
            "latitude": lat,
            "longitude": lon,
            "hourly": ",".join(["temperature_2m", "precipitation", "wind_speed_10m"]),
            "wind_speed_unit": "ms",
            "past_days": 92,
            "forecast_days": 1,
            "timezone": "UTC",
        },
    )
    fi = {t: i for i, t in enumerate(f["hourly"]["time"])}
    out = {
        "period": f"{start.isoformat()}..{end.isoformat()}",
        "grid_archive": [a["latitude"], a["longitude"]],
        "grid_forecast": [f["latitude"], f["longitude"]],
        "note": "analysis vs analysis — ΟΧΙ σφάλμα πρόγνωσης όπως εκδόθηκε (23 §4.3)",
    }
    for var in ("temperature_2m", "precipitation", "wind_speed_10m"):
        pairs = [
            (av, f["hourly"][var][fi[t]])
            for t, av in zip(a["hourly"]["time"], a["hourly"][var])
            if t in fi and av is not None and f["hourly"][var][fi[t]] is not None
        ]
        if not pairs:
            continue
        errs = [abs(x - y) for x, y in pairs]
        out[var] = {
            "n_hours": len(pairs),
            "mae": round(sum(errs) / len(errs), 4),
            "max_abs_err": round(max(errs), 4),
        }
    return out


def run(years: int, do_forecast: bool, dry: bool) -> int:
    EXTERNAL.mkdir(parents=True, exist_ok=True)
    end = date.today() - timedelta(days=6)
    start = date(end.year - years, 1, 1)
    veto: dict[str, dict] = {
        "_meta": {
            "generated": date.today().isoformat(),
            "source": "Open-Meteo archive API (ERA5), non-commercial, χωρίς key",
            "period": f"{start.isoformat()}..{end.isoformat()}",
            "spec": "docs/23 §4.3 — P80 ΥΓΡΩΝ ημερών (>0,5 mm) με δάπεδα· τελεστής >",
            "constants_status": {
                "wet_day_mm": [WET_DAY_MM, "ASSUMED (23 §4.3)"],
                "floor_rain_24h_mm": [FLOOR_RAIN_24H_MM, "ASSUMED (23 §4.3)"],
                "floor_rain_72h_mm": [FLOOR_RAIN_72H_MM, "ASSUMED (23 §4.3)"],
                "floor_wind_ms": [FLOOR_WIND_MS, "ASSUMED (23 §4.3)"],
                "percentile": [P, "docs/22:771-773"],
            },
            "river_thr": "ΔΕΝ υπολογίζεται εδώ — J6b, μετά την απόφαση M-13",
        }
    }
    base: dict[str, dict] = dict(veto["_meta"] and {"_meta": veto["_meta"]})

    for name, (lat, lon, quality) in POINTS.items():
        print(f"[{name}] {lat}/{lon} {start}..{end}", flush=True)
        if dry:
            continue
        js = fetch(
            ARCHIVE,
            {
                "latitude": lat,
                "longitude": lon,
                "start_date": start.isoformat(),
                "end_date": end.isoformat(),
                "hourly": ",".join(HOURLY),
                "wind_speed_unit": "ms",
                "timezone": "UTC",
            },
        )
        h = js["hourly"]
        rows = [dict(zip(h.keys(), vals)) for vals in zip(*h.values())]
        out = EXTERNAL / f"{name}_hourly.csv"
        with out.open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(h.keys()))
            w.writeheader()
            w.writerows(rows)
        daily = daily_from_hourly(rows)
        w12 = rolling_max_12h(rows)
        complete = sum(1 for v in daily.values() if v["complete"])
        print(
            f"  {len(rows):,} ώρες → {len(daily):,} ημέρες ({complete:,} πλήρεις) · "
            f"κελί {js['latitude']:.4f}/{js['longitude']:.4f} · {out.name}",
            flush=True,
        )
        veto[name] = {
            "requested": [lat, lon],
            "grid_returned": [js["latitude"], js["longitude"]],
            "position_quality": quality,
            "n_hours": len(rows),
            "n_days_complete": complete,
            "months": thresholds(daily, w12),
        }
        base[name] = {
            "grid_returned": [js["latitude"], js["longitude"]],
            "months": baseline(daily),
        }
        if do_forecast:
            veto[name]["archive_vs_forecast_90d"] = forecast_check(lat, lon)
            print(f"  archive vs forecast: {veto[name]['archive_vs_forecast_90d']}", flush=True)

    if dry:
        return 0
    DERIVED.mkdir(parents=True, exist_ok=True)
    (DERIVED / "veto_thresholds.json").write_text(
        json.dumps(veto, ensure_ascii=False, indent=1) + "\n"
    )
    (DERIVED / "meteo_baseline.json").write_text(
        json.dumps(base, ensure_ascii=False, indent=1) + "\n"
    )
    print("γράφτηκαν: data/derived/veto_thresholds.json, meteo_baseline.json")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", type=int, default=10, help="πόσα πλήρη έτη πίσω (≥5, `23` §10)")
    ap.add_argument("--no-forecast-check", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if a.years < 5:
        print("Το `23` §10 J6a ζητά ≥5 έτη.", file=sys.stderr)
        sys.exit(2)
    sys.exit(run(a.years, not a.no_forecast_check, a.dry_run))
