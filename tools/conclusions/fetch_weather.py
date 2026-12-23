#!/usr/bin/env python3
"""
ΠΡΟΓΝΩΣΗ ΑΝΕΜΟΥ ΚΑΙ ΒΡΟΧΗΣ ΓΙΑ ΤΟ ΣΥΜΠΕΡΑΣΜΑ (D-62) → `weather_forecast.json` στον φάκελο της περιοχής.

Open-Meteo, μοντέλο ICON-EU ΡΗΤΑ, στο σημείο καιρού της περιοχής. Όχι «best_match»: η διόρθωση που βγήκε στη δοκιμή ισχύει για το
συγκεκριμένο κελί του συγκεκριμένου μοντέλου, και μια σιωπηλή αλλαγή μοντέλου θα την ακύρωνε χωρίς να φανεί.

Η ώρα του run έρχεται από το `meta.json` του μοντέλου. Μόνο αν λείψει, μπαίνει η ώρα της λήψης, και γράφεται ότι μπήκε.
Κάθε λήψη γίνεται commit: έτσι μαζεύουμε δικό μας αρχείο προγνώσεων, και η επόμενη δοκιμή δεν θα χρειάζεται ξένο.

ΧΡΗΣΗ:  python tools/conclusions/fetch_weather.py [--region thermaikos]        (μόνο stdlib, χωρίς key)
ΕΞΟΔΟΙ: 0 εντάξει · 3 η πηγή δεν απάντησε · 4 απάντηση που δεν στέκει. Σε αποτυχία το προηγούμενο JSON μένει.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import regions as G  # noqa: E402

MODEL, META = "icon_eu", "https://api.open-meteo.com/data/dwd_icon_eu/static/meta.json"
API = "https://api.open-meteo.com/v1/forecast"
DAYS = 4
UA = {"User-Agent": "open-data-platform/1.0", "Accept": "application/json"}
# Φυσικά όρια, όχι QC πρόγνωσης: φράγμα σε απάντηση που δεν είναι μετεωρολογικά δεδομένα.
FIELDS = {"wind_speed_10m": ("wind_speed_ms", 0, 120, 2), "wind_direction_10m": ("wind_dir_deg", 0, 360, 0), "precipitation": ("precipitation_mm", 0, 400, 2)}
MAX_BYTES = 1_000_000


class Bad(Exception):
    pass


def get(url: str) -> dict:
    err: Exception | None = None
    for wait in (0, 4, 15):
        time.sleep(wait)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
                body = r.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise Bad("απάντηση πάνω από το όριο μεγέθους")
            return json.loads(body)
        except (OSError, ValueError) as e:
            err = e
    raise OSError(f"{type(err).__name__}: {str(err)[:120]}")


def build(raw: dict, meta: dict | None, fetched: dt.datetime, region: G.Region) -> dict:
    h = raw.get("hourly") or {}
    t = [f"{x}:00Z" if len(x) == 16 else x for x in h.get("time", [])]
    if len(t) != 24 * DAYS or raw.get("utc_offset_seconds") != 0 or (raw.get("hourly_units") or {}).get("wind_speed_10m") != "m/s":
        raise Bad(f"{len(t)} ώρες, offset {raw.get('utc_offset_seconds')}, μονάδες {raw.get('hourly_units')}")
    series, rejected = {}, {}
    for src, (name, lo, hi, nd) in FIELDS.items():
        v = h.get(src)
        if not isinstance(v, list) or len(v) != len(t):
            raise Bad(f"λείπει η σειρά {src}")
        ok = [isinstance(x, (int, float)) and not isinstance(x, bool) and lo <= x <= hi for x in v]
        series[name] = [round(x, nd) if k else None for x, k in zip(v, ok)]
        rejected[name] = ok.count(False)
    run = (meta or {}).get("last_run_initialisation_time")
    known = isinstance(run, int) and abs(fetched.timestamp() - run) < 10 * 86400
    base = dt.datetime.fromtimestamp(run, dt.timezone.utc) if known else fetched
    z = lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    lat, lon = region.weather_point
    return {"_meta": {"generator": "tools/conclusions/fetch_weather.py", "region": region.slug, "provider": "Open-Meteo", "model": MODEL,
                      "producer": "DWD ICON-EU", "homepage": "https://open-meteo.com/", "source_type": "model",
                      "licence": "Όροι Open-Meteo (non-commercial, χωρίς key) — αναφορά με link",
                      "requested": {"lat": lat, "lon": lon}, "cell": {"lat": raw["latitude"], "lon": raw["longitude"]},
                      "run_at": z(base), "run_at_from": "meta.json" if known else "ώρα λήψης", "fetched_at": z(fetched),
                      "rejected_out_of_range": rejected},
            "times": t, "series": series}


def main() -> int:
    ap = argparse.ArgumentParser(description="Πρόγνωση ανέμου και βροχής")
    ap.add_argument("--region", **G.ARG)
    region = G.load(ap.parse_args().region)
    out, (lat, lon) = region.derived / "weather_forecast.json", region.weather_point
    q = dict(latitude=lat, longitude=lon, models=MODEL, hourly=",".join(FIELDS), forecast_days=DAYS, timezone="UTC", wind_speed_unit="ms")
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    try:
        raw = get(f"{API}?{urllib.parse.urlencode(q)}")
        try:
            meta = get(META)
        except OSError:
            meta = None
        doc = build(raw, meta, now, region)
    except OSError as e:
        print(f"✗ Open-Meteo: {e} — το προηγούμενο JSON μένει", file=sys.stderr)
        return 3
    except (Bad, KeyError) as e:
        print(f"✗ απάντηση: {e} — το προηγούμενο JSON μένει", file=sys.stderr)
        return 4
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_name(out.name + ".part")
    part.write_text(json.dumps(doc, ensure_ascii=False, indent=None, separators=(",", ":")) + "\n", encoding="utf-8")
    part.replace(out)
    m = doc["_meta"]
    print(f"✓ {out.relative_to(G.ROOT)}: {MODEL}, run {m['run_at']} ({m['run_at_from']}), κελί {m['cell']['lat']:.3f}/{m['cell']['lon']:.3f}, {len(doc['times'])} ώρες")
    return 0


if __name__ == "__main__":
    sys.exit(main())
