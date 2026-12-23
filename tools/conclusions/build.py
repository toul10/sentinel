#!/usr/bin/env python3
"""
ΤΑ ΣΥΜΠΕΡΑΣΜΑΤΑ ΜΙΑΣ ΠΕΡΙΟΧΗΣ (D-62, D-64) → `conclusions.json` στον φάκελό της· του Θερμαϊκού στο `data/derived/`.

Διαβάζει μόνο αρχεία του repo, κανένα δίκτυο, μόνο stdlib. Οι κανόνες ζουν στο `rules.py`· εδώ μόνο συνδέονται με τα αρχεία τους.

ΚΑΘΕ ΘΕΜΑ ΜΟΝΟ ΤΟΥ: αν λείπει ή σπάσει ένα αρχείο, σωπαίνει αυτό το θέμα και τα άλλα τέσσερα βγαίνουν κανονικά. Η αιτία γράφεται στο
log ως `::warning::` και η έξοδος μένει 0, αλλιώς το `step.sh` θα γύριζε πίσω και τα τέσσερα που πέτυχαν.

ΜΙΑ ΠΕΡΙΟΧΗ ΜΙΛΑ ΜΟΝΟ ΓΙΑ ΟΣΑ ΔΟΚΙΜΑΣΤΗΚΑΝ ΕΚΕΙ (`rules.unproven`), και μόνο με δικά της αρχεία: κάθε αρχείο γράφει σε ποια περιοχή ανήκει.

Ό,τι δημοσιεύτηκε μένει στο git: `git log -p data/derived/conclusions.json` είναι το αρχείο όσων έχουμε πει.

ΧΡΗΣΗ:  python tools/conclusions/build.py [--region thermaikos] [--now 2026-12-23T06:00:00Z] [--print]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import regions as G  # noqa: E402
import rules as R  # noqa: E402
import sea_history as SH  # noqa: E402

# Τι είναι η καθεμία πηγή και πού ανοίγει. `catalog`: το id στο data/catalog/sources.json.
SOURCES = {
    "sea": {"kind": "satellite", "name": "Copernicus Marine", "url": "https://doi.org/10.48670/moi-00172", "catalog": "copernicus-sst"},
    "weather": {"kind": "model", "name": "ICON-EU μέσω Open-Meteo", "url": "https://open-meteo.com/", "catalog": "openmeteo-icon-eu"},
    "air": {"kind": "model", "name": "CAMS (Copernicus)", "url": "https://doi.org/10.24381/a4005cee", "catalog": "cams-europe-aq-forecast"},
    "wave": {"kind": "model", "name": "ΕΛΚΕΘΕ μέσω Copernicus Marine", "url": "https://doi.org/10.48670/mds-00373", "catalog": "copernicus-med-waves"},
    "shellfish": {"kind": "official", "name": "{authority} μέσω Διαύγειας", "url": "https://diavgeia.gov.gr/", "catalog": "diavgeia-shellfish"},
}


def source(topic: str, region: G.Region) -> dict:
    s = SOURCES[topic]
    return {**s, "name": s["name"].format(**region.topic(topic))}


def _read(d: Path, name: str, region: G.Region) -> dict:
    doc = json.loads((d / name).read_text(encoding="utf-8"))
    whose = doc["_meta"].get("region", G.HOME)          # τα παλιά αρχεία, χωρίς όνομα περιοχής, είναι όλα του Θερμαϊκού
    if whose != region.slug:
        raise ValueError(f"{name}: είναι της περιοχής «{whose}», όχι «{region.slug}»")
    return doc


def _times(xs: list[str]) -> list[dt.datetime]:
    return [R.parse(x) for x in xs]


def sea(now: dt.datetime, d: Path, r: G.Region, cal: dict) -> dict:
    rows = SH.load(d / "sea_daily.csv")
    return R.sea(now, *({day: x[k] for day, x in rows.items() if x[k] is not None} for k in ("l4_c", "l3_c")), r.topic("sea"))


def weather(now: dt.datetime, d: Path, r: G.Region, cal: dict) -> dict:
    w = _read(d, "weather_forecast.json", r)
    m, s = w["_meta"], w["series"]
    return R.weather(now, R.parse(m["run_at"]), _times(w["times"]), s["wind_speed_ms"], s["wind_dir_deg"], s["precipitation_mm"],
                     (m["cell"]["lat"], m["cell"]["lon"]), r.topic("weather"), cal)


def air(now: dt.datetime, d: Path, r: G.Region, cal: dict) -> dict:
    a = _read(d, "cams_air_forecast.json", r)
    return R.air(now, R.parse(a["_meta"]["base_time"]), _times(a["times"]), a["series"], r.topic("air"), cal)


def wave(now: dt.datetime, d: Path, r: G.Region, cal: dict) -> dict:
    w = _read(d, "waves_copernicus.json", r)
    o = w["outer_gulf_max"]
    return R.wave(now, R.parse(w["_meta"]["bulletin_at"]), _times(o["times"]), o["VHM0"], r.topic("wave"), cal)


def shellfish(now: dt.datetime, d: Path, r: G.Region, cal: None) -> dict:
    z = _read(d, "zone_status.json", r)
    return R.shellfish(z["zones"], z["_meta"]["as_of"], z["_meta"]["synced_at"], r.topic("shellfish"))


TOPICS = {"sea": sea, "weather": weather, "air": air, "wave": wave, "shellfish": shellfish}


def build(now: dt.datetime, region: G.Region, d: Path | None = None) -> tuple[dict, list[str]]:
    d = d or region.derived
    items, broken = [], []
    try:
        tested = _read(d, "conclusions_backtest.json", region)
    except (OSError, ValueError, KeyError) as e:         # χωρίς δοκιμή δεν μιλά κανένα θέμα που κρίνει
        tested = {}
        broken.append(f"δοκιμή: {type(e).__name__}: {str(e)[:200]}")
    for topic in region.topics:
        cal = tested.get(topic)
        try:
            why = R.unproven(topic, cal)
            r = R.silent(topic, why) if why else TOPICS[topic](now, d, region, cal)
        except Exception as e:  # noqa: BLE001 — ένα θέμα που σπάει δεν παίρνει μαζί του τα υπόλοιπα
            broken.append(f"{topic}: {type(e).__name__}: {str(e)[:200]}")
            r = R.silent(topic, "δεν υπολογίστηκε, λείπει ή άλλαξε το αρχείο της πηγής")
        items.append({**r, "source": source(topic, region)})
    return {"_meta": {"generator": "tools/conclusions/build.py", "rules": "tools/conclusions/rules.py", "region": region.slug,
                      "tested_in": str((region.derived / "conclusions_backtest.json").relative_to(G.ROOT)), "generated_at": R.iso(now),
                      "note": "Σταθεροί κανόνες, όχι κείμενο από γλωσσικό μοντέλο. Μετά το valid_until η πρόταση δεν ισχύει."},
            "items": items}, broken


def main() -> int:
    ap = argparse.ArgumentParser(description="Τα συμπεράσματα μιας περιοχής")
    ap.add_argument("--region", **G.ARG)
    ap.add_argument("--now", help="ώρα αναφοράς ISO με ζώνη, για δοκιμή")
    ap.add_argument("--print", action="store_true", help="μόνο εκτύπωση, καμία εγγραφή")
    a = ap.parse_args()
    now = R.parse(a.now) if a.now else dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    region = G.load(a.region)
    out = region.derived / "conclusions.json"
    doc, broken = build(now, region)
    for b in broken:
        print(f"::warning::συμπέρασμα {b}", file=sys.stderr)
    for x in doc["items"]:
        print(f"{x['topic']:<10}" + (f"— σιωπή: {x['reason']}" if x["silent"] else f"{x['sentence']}  [ως {x['valid_until'] or '—'}]"))
    if not a.print:
        out.parent.mkdir(parents=True, exist_ok=True)     # μια νέα περιοχή αρχίζει από εδώ, χωρίς κανένα άλλο αρχείο
        part = out.with_name(out.name + ".part")
        part.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        part.replace(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
