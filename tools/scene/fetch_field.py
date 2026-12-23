#!/usr/bin/env python3
"""
Ο ΑΝΕΜΟΣ, Η ΒΡΟΧΗ ΚΑΙ ΤΑ ΣΥΝΝΕΦΑ ΤΗΣ ΣΚΗΝΗΣ (D-67) → `app/public/scene/<περιοχή>-field.json`. Μόνο stdlib, χωρίς key.

ΤΟ ΙΔΙΟ ΜΟΝΤΕΛΟ ΜΕ ΤΗΝ ΠΡΟΤΑΣΗ ΤΟΥ ΚΑΙΡΟΥ (ICON-EU μέσω Open-Meteo), σε 12×10 σημεία πάνω στο κάδρο της σκηνής, αντί για ένα. Κάθε σημείο
είναι άλλο κελί του μοντέλου (κελί περίπου 7 km). `cell_selection=nearest`: η προεπιλογή της πηγής διαλέγει κελί ΣΤΕΡΙΑΣ, και ο άνεμος
πάνω από τη θάλασσα θα έβγαινε μικρότερος.

ΔΕΝ ΒΓΑΖΕΙ ΚΑΜΙΑ ΠΡΟΤΑΣΗ ΚΑΙ ΚΑΝΕΝΑΝ ΑΡΙΘΜΟ ΣΤΗΝ ΟΘΟΝΗ. Το site το δείχνει μόνο όσο μιλά η πρόταση του καιρού ΚΑΙ είναι από το ίδιο run
(`app/src/lib/reference/scene.ts`)· αλλιώς η σκηνή μένει χωρίς άνεμο και βροχή. Γι' αυτό αποτυχία εδώ δεν ρίχνει την ανανέωση.

ΜΟΡΦΗ: base64, σειρά ώρα → γραμμή (από βορρά) → στήλη (από δύση). u, v: int8 επί 0,25 m/s (προς τα πού φυσά: u ανατολή, v βορράς) ·
rain: uint8 επί 0,1 mm/ώρα · cloud: uint8 %. Περίπου 40 KB, επειδή γράφεται στο git τέσσερις φορές την ημέρα.

ΧΡΗΣΗ:  python tools/scene/fetch_field.py [--region thermaikos]
ΕΞΟΔΟΙ: 0 εντάξει · 2 η περιοχή δεν έχει σκηνή · 3 η πηγή δεν απάντησε · 4 απάντηση που δεν στέκει. Σε αποτυχία το προηγούμενο αρχείο μένει.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import math
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "conclusions"))
import fetch_weather as W  # noqa: E402
import regions as G  # noqa: E402

NX, NY = 12, 10
HOURS = 61                 # όσο το μεγαλύτερο παράθυρο της πρότασης (rules.window_end) και μία ώρα
STEP = {"wind": 0.25, "rain": 0.1}
LIMITS = {"wind_speed_10m": (0, 120), "wind_direction_10m": (0, 360), "precipitation": (0, 400), "cloud_cover": (0, 100)}


def grid(b: dict) -> list[tuple[float, float]]:
    """Σημεία (lat, lon) από βορρά προς νότο, και σε κάθε γραμμή από δύση προς ανατολή, με τις άκρες του κουτιού μέσα."""
    return [(round(b["north"] - (b["north"] - b["south"]) * j / (NY - 1), 4), round(b["west"] + (b["east"] - b["west"]) * i / (NX - 1), 4))
            for j in range(NY) for i in range(NX)]


def query(b: dict) -> str:
    pts = grid(b)
    q = dict(latitude=",".join(str(a) for a, _ in pts), longitude=",".join(str(o) for _, o in pts), hourly=",".join(LIMITS), models=W.MODEL,
             wind_speed_unit="ms", timezone="UTC", forecast_days=W.DAYS, cell_selection="nearest")
    return f"{W.API}?{urllib.parse.urlencode(q, safe=',')}"


def build(raw: list, meta: dict | None, fetched: dt.datetime, slug: str, b: dict) -> dict:
    pts = grid(b)
    if not isinstance(raw, list) or len(raw) != len(pts):
        raise W.Bad(f"{len(raw) if isinstance(raw, list) else type(raw).__name__} σημεία αντί για {len(pts)}")
    start = fetched.replace(minute=0, second=0, microsecond=0)
    want = [(start + dt.timedelta(hours=k)).strftime("%Y-%m-%dT%H:%M") for k in range(HOURS)]
    out = {k: bytearray(HOURS * len(pts)) for k in ("u", "v", "rain", "cloud")}
    for p, (x, (lat, lon)) in enumerate(zip(raw, pts)):
        if abs(x["latitude"] - lat) > 0.1 or abs(x["longitude"] - lon) > 0.1:
            raise W.Bad(f"το σημείο {lat}/{lon} γύρισε για {x['latitude']}/{x['longitude']}: άλλαξε η σειρά ή το μοντέλο")
        h = x["hourly"]
        if x.get("utc_offset_seconds") != 0 or x["hourly_units"]["wind_speed_10m"] != "m/s" or x["hourly_units"]["precipitation"] != "mm":
            raise W.Bad(f"μονάδες {x.get('hourly_units')}")
        at = {t: i for i, t in enumerate(h["time"])}
        for k, t in enumerate(want):
            if t not in at:
                raise W.Bad(f"η πρόγνωση δεν φτάνει ως {t}")
            vals = [h[name][at[t]] for name in LIMITS]
            if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi for v, (lo, hi) in zip(vals, LIMITS.values())):
                raise W.Bad(f"τιμή εκτός ορίων στο {lat}/{lon} {t}: {vals}")
            speed, from_deg, rain, cloud = vals
            r, i = math.radians(from_deg), k * len(pts) + p
            for name, v in (("u", -speed * math.sin(r)), ("v", -speed * math.cos(r))):
                out[name][i] = max(-127, min(127, round(v / STEP["wind"]))) & 0xFF
            out["rain"][i], out["cloud"][i] = min(255, round(rain / STEP["rain"])), round(cloud)
    run = (meta or {}).get("last_run_initialisation_time")
    known = isinstance(run, int) and abs(fetched.timestamp() - run) < 10 * 86400
    z = lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    return {"_meta": {"generator": "tools/scene/fetch_field.py", "region": slug, "provider": "Open-Meteo", "model": W.MODEL, "producer": "DWD ICON-EU",
                      "homepage": "https://open-meteo.com/", "source_type": "model", "licence": "Όροι Open-Meteo (non-commercial, χωρίς key) — αναφορά με link",
                      "run_at": z(dt.datetime.fromtimestamp(run, dt.timezone.utc) if known else fetched), "run_at_from": "meta.json" if known else "ώρα λήψης",
                      "fetched_at": z(fetched), "box": b, "nx": NX, "ny": NY, "from": z(start), "hours": HOURS, "wind_step_ms": STEP["wind"], "rain_step_mm": STEP["rain"]},
            **{k: base64.b64encode(bytes(v)).decode() for k, v in out.items()}}


def main() -> int:
    ap = argparse.ArgumentParser(description="Άνεμος, βροχή και σύννεφα για τη σκηνή")
    ap.add_argument("--region", **G.ARG)
    region = G.load(ap.parse_args().region)
    if "scene" not in region.cfg:
        print(f"✗ η περιοχή {region.slug} δεν έχει σκηνή", file=sys.stderr)
        return 2
    b, out = region.cfg["scene"]["box"], G.ROOT / "app" / "public" / "scene" / f"{region.slug}-field.json"
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    try:
        raw = W.get(query(b))
        try:
            meta = W.get(W.META)
        except OSError:
            meta = None
        doc = build(raw, meta, now, region.slug, b)
    except OSError as e:
        print(f"✗ Open-Meteo: {e} — το προηγούμενο αρχείο μένει", file=sys.stderr)
        return 3
    except (W.Bad, KeyError, TypeError) as e:
        print(f"✗ απάντηση: {type(e).__name__} {e} — το προηγούμενο αρχείο μένει", file=sys.stderr)
        return 4
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_name(out.name + ".part")
    part.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    part.replace(out)
    print(f"✓ {out.relative_to(G.ROOT)}: run {doc['_meta']['run_at']}, {NX}×{NY} σημεία, {HOURS} ώρες, {out.stat().st_size / 1024:.0f} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
