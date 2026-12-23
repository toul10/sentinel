#!/usr/bin/env python3
"""Φύλακας του `fetch_field.py`: φορά του ανέμου, σειρά των σημείων, και ότι μισή απάντηση δεν γίνεται πεδίο. Χωρίς δίκτυο."""
from __future__ import annotations

import base64
import copy
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_field as F  # noqa: E402

ok = fail = 0


def check(cond: object, what: str) -> None:
    global ok, fail
    ok, fail = ok + bool(cond), fail + (not cond)
    if not cond:
        print("✗", what)


NOW = dt.datetime(2026, 12, 23, 20, 40, tzinfo=dt.timezone.utc)
B = F.G.load("thermaikos").cfg["scene"]["box"]
PTS = F.grid(B)
T = [(NOW.replace(hour=0, minute=0) + dt.timedelta(hours=k)).strftime("%Y-%m-%dT%H:%M") for k in range(96)]
UNITS = {"wind_speed_10m": "m/s", "precipitation": "mm"}


def point(lat, lon, **v):
    base = dict(wind_speed_10m=5.0, wind_direction_10m=0, precipitation=0.0, cloud_cover=40)
    return {"latitude": lat, "longitude": lon, "utc_offset_seconds": 0, "hourly_units": UNITS, "hourly": {"time": T, **{k: [x] * 96 for k, x in {**base, **v}.items()}}}


RAW = [point(a, o) for a, o in PTS]
META = {"last_run_initialisation_time": int(dt.datetime(2026, 12, 23, 18, tzinfo=dt.timezone.utc).timestamp())}


def signed(doc, k):
    return [x - 256 if x > 127 else x for x in base64.b64decode(doc[k])]


doc = F.build(RAW, META, NOW, "thermaikos", B)
check(len(PTS) == 120 and PTS[0] == (B["north"], B["west"]) and PTS[-1] == (B["south"], B["east"]), "σειρά σημείων: βορειοδυτικά → νοτιοανατολικά")
check(set(signed(doc, "u")) == {0} and set(signed(doc, "v")) == {-20}, "βοριάς 5 m/s: φυσά ΠΡΟΣ τον νότο, v = −20 × 0,25")
west = F.build([point(a, o, wind_direction_10m=270, wind_speed_10m=10.0) for a, o in PTS], META, NOW, "thermaikos", B)
check(set(signed(west, "u")) == {40}, "δυτικός 10 m/s: φυσά ΠΡΟΣ την ανατολή, u = +40 × 0,25")
check(len(base64.b64decode(doc["rain"])) == 120 * F.HOURS and doc["_meta"]["from"] == "2026-12-23T20:00:00Z", "ώρες: από την τρέχουσα, ολόκληρη")
check(doc["_meta"]["run_at"] == "2026-12-23T18:00:00Z" and F.build(RAW, None, NOW, "thermaikos", B)["_meta"]["run_at_from"] == "ώρα λήψης", "ώρα του run")
one = copy.deepcopy(RAW)
one[13]["hourly"]["precipitation"] = [0.0] * 21 + [2.54] + [0.0] * 74
wet = base64.b64decode(F.build(one, META, NOW, "thermaikos", B)["rain"])
check([(i, x) for i, x in enumerate(wet) if x] == [(120 + 13, 25)], "βροχή μιας ώρας σε ένα σημείο: σωστή ώρα, σωστό σημείο")
storm = F.build([point(a, o, wind_speed_10m=60.0, precipitation=90.0) for a, o in PTS], META, NOW, "thermaikos", B)
check(set(signed(storm, "v")) == {-127} and set(base64.b64decode(storm["rain"])) == {255}, "ακραίες τιμές κόβονται, δεν γυρίζουν πρόσημο")

for name, broken in {
    "λιγότερα σημεία": RAW[:-1],
    "σημεία με άλλη σειρά": list(reversed(RAW)),
    "τρύπα": [*RAW[:5], point(*PTS[5], wind_speed_10m=None), *RAW[6:]],
    "αρνητική βροχή": [point(*PTS[0], precipitation=-1.0), *RAW[1:]],
    "άλλες μονάδες": [{**RAW[0], "hourly_units": {**UNITS, "wind_speed_10m": "km/h"}}, *RAW[1:]],
    "κοντή πρόγνωση": [{**x, "hourly": {k: v[:60] for k, v in x["hourly"].items()}} for x in RAW],
    "μήνυμα σφάλματος": {"error": True, "reason": "limit"},
}.items():
    try:
        F.build(broken, META, NOW, "thermaikos", B)
        check(False, f"πέρασε: {name}")
    except F.W.Bad:
        check(True, name)
check("cell_selection=nearest" in F.query(B) and F.query(B).count(",") >= 238 and len(F.query(B)) < 8000, "ερώτημα")

live = F.G.ROOT / "app" / "public" / "scene" / "thermaikos-field.json"
if live.exists():
    m = json.loads(live.read_text(encoding="utf-8"))
    n = m["_meta"]["nx"] * m["_meta"]["ny"] * m["_meta"]["hours"]
    check(m["_meta"]["box"] == B and all(len(base64.b64decode(m[k])) == n for k in ("u", "v", "rain", "cloud")), "το αρχείο του site δεν είναι του κάδρου της σκηνής")
print(f"scene/fetch_field: {ok} ✓ · {fail} ✗")
raise SystemExit(1 if fail else 0)
