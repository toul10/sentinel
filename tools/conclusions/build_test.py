#!/usr/bin/env python3
"""
ΦΥΛΑΚΑΣ ΤΟΥ ΧΤΙΣΙΜΑΤΟΣ (D-62). Μόνο stdlib και αρχεία του repo.

B1  το δημοσιευμένο conclusions.json βγαίνει ΙΔΙΟ από τα αρχεία του ίδιου commit: τίποτα δεν γράφτηκε με το χέρι
B2  αρχείο που λείπει ή χάλασε: σωπαίνει μόνο το δικό του θέμα
B3  κάθε συμπέρασμα έχει πηγή που υπάρχει στον κατάλογο
B4  λήψη καιρού: μονάδες, ελλιπής απάντηση, αδύνατες τιμές, άγνωστη ώρα run
B5  ημερήσιο αρχείο θάλασσας: χωρίς τρύπες, οι παλιές ημέρες δεν ξαναγράφονται
B6  κύμα: το μέγιστο είναι των κελιών της έκτασης που λέει η πρόταση, και ίδιο δελτίο δεν ξανακατεβαίνει
B7  αρχείο άλλης περιοχής, ή δοκιμή που λείπει: σιωπή, ποτέ πρόταση με ξένους αριθμούς (D-64)

Χωρίς όρισμα ελέγχει τον Θερμαϊκό. `--region <slug>`: τα ίδια για άλλη περιοχή. Οι αδημοσίευτες ΔΕΝ ελέγχονται από το `run_guards.py`,
ώστε ένα δοκιμαστικό αρχείο να μην μπορεί να σταματήσει την ανανέωση του ζωντανού site.

Αν το βήμα των συμπερασμάτων αποτύχει στον runner, το B1 θα έβρισκε παλιά πρόταση με νέα δεδομένα: το `live-refresh.yml` τότε το παραλείπει.
"""
from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent)]
import build as B  # noqa: E402
import fetch_weather as W  # noqa: E402
import regions as G  # noqa: E402
import rules as R  # noqa: E402
import sea_history as SH  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--region", **G.ARG)
REG = G.load(ap.parse_args().region)
D = REG.derived
ok = fail = 0


def check(cond, msg: str) -> None:
    global ok, fail
    if cond:
        ok += 1
    else:
        fail += 1
        print(f"  ✗ {msg}")


def raises(fn, exc) -> bool:
    try:
        fn()
    except exc:
        return True
    return False


# ── B1 ──
doc = json.loads((D / "conclusions.json").read_text(encoding="utf-8"))
now = R.parse(doc["_meta"]["generated_at"])
again, broken = B.build(now, REG)
check(not broken, f"B1 θέμα που δεν υπολογίζεται: {broken}")
for old, new in zip(doc["items"], again["items"]):
    check(old == new, f"B1 {old['topic']}: το αρχείο λέει «{old.get('sentence') or old.get('reason')}», οι κανόνες «{new.get('sentence') or new.get('reason')}»"
                      " — ξανατρέξε το tools/conclusions/build.py")
check([x["topic"] for x in doc["items"]] == REG.topics and doc["_meta"]["region"] == REG.slug, "B1 τα θέματα της περιοχής, με σταθερή σειρά")
if REG.slug == G.HOME:
    check(REG.topics == ["sea", "weather", "air", "wave", "shellfish"], "B1 ο Θερμαϊκός έχει και τα πέντε")

# ── B2 ──
tested = json.loads((D / "conclusions_backtest.json").read_text(encoding="utf-8"))
check(tested["_meta"]["unproven"] == R.all_unproven(tested) and set(REG.topics) - {"shellfish"} == set(tested) - {"_meta"},
      "B7 το unproven του αρχείου δεν είναι ό,τι λένε σήμερα οι κανόνες — ξανατρέξε το backtest.py")
FILES = {t: name for t, name in {"sea": "sea_daily.csv", "weather": "weather_forecast.json", "air": "cams_air_forecast.json", "wave": "waves_copernicus.json",
                                 "shellfish": "zone_status.json"}.items() if t in REG.topics and not R.unproven(t, tested.get(t))}
with tempfile.TemporaryDirectory() as t:
    for topic, name in FILES.items():
        for how in ("λείπει", "χάλασε"):
            d = Path(t) / f"{topic}-{how}"
            d.mkdir()
            for f in (*FILES.values(), "conclusions_backtest.json"):
                shutil.copy(D / f, d / f)
            (d / name).unlink() if how == "λείπει" else (d / name).write_text('{"_meta": {}}', encoding="utf-8")
            r, b = B.build(now, REG, d)
            got = {x["topic"]: x for x in r["items"]}
            check(got[topic]["silent"] and got[topic]["reason"] and len(b) == 1, f"B2 {name} {how}: το «{topic}» δεν σώπασε")
            check(all(got[x["topic"]] == x for x in again["items"] if x["topic"] != topic), f"B2 {name} {how}: επηρέασε και άλλο θέμα")

    # ── B7 ──
    d = Path(t) / "ξένα"
    d.mkdir()
    for f in (*FILES.values(), "conclusions_backtest.json"):
        shutil.copy(D / f, d / f)
    for topic, name in FILES.items():
        if name.endswith(".json"):
            mine = json.loads((d / name).read_text(encoding="utf-8"))
            (d / name).write_text(json.dumps({**mine, "_meta": {**mine["_meta"], "region": "allou"}}), encoding="utf-8")
            r, b = B.build(now, REG, d)
            got = {x["topic"]: x for x in r["items"]}
            check(got[topic]["silent"] and any("allou" in x for x in b), f"B7 {name}: αρχείο άλλης περιοχής έβγαλε πρόταση")
            shutil.copy(D / name, d / name)
    for how in ("ξένη", "λείπει"):
        p = d / "conclusions_backtest.json"
        p.write_text(json.dumps({**tested, "_meta": {**tested["_meta"], "region": "allou"}}), encoding="utf-8") if how == "ξένη" else p.unlink()
        r, b = B.build(now, REG, d)
        check(all(x["silent"] == (x["topic"] != "shellfish") for x in r["items"]) and len(b) == 1, f"B7 δοκιμή {how}: κάποιο θέμα μίλησε χωρίς τη δική του")

# ── B3 ──
cat = {x["id"] for x in json.loads((ROOT / "data/catalog/sources.json").read_text(encoding="utf-8"))["sources"]}
for topic, s in ((t, B.source(t, REG)) for t in REG.topics):
    check(s["catalog"] in cat, f"B3 {topic}: η πηγή «{s['catalog']}» λείπει από τον κατάλογο")
    check(s["url"].startswith("https://") and s["name"] and "{" not in s["name"], f"B3 {topic}: πηγή χωρίς όνομα ή σύνδεσμο")
# Στον Θερμαϊκό κάθε αρχείο πρέπει να υπάρχει. Σε άλλη περιοχή λείπει ό,τι δεν ήρθε ακόμη, ή δεν χρειάζεται γιατί το θέμα σωπαίνει.
have = lambda name: REG.slug == G.HOME or (D / name).exists()  # noqa: E731
if have("cams_air_forecast.json"):
    air = json.loads((D / "cams_air_forecast.json").read_text(encoding="utf-8"))["_meta"]
    check(B.SOURCES["air"]["url"] == air["doi_url"], f"B3 DOI του CAMS ≠ {air['doi_url']}")

# ── B4 ──
N = 24 * W.DAYS
T0 = dt.datetime(2026, 12, 23, 6, tzinfo=dt.timezone.utc)
RAW = {"latitude": 40.666, "longitude": 22.89, "utc_offset_seconds": 0, "hourly_units": {"wind_speed_10m": "m/s"},
       "hourly": {"time": [(T0.replace(hour=0) + dt.timedelta(hours=k)).strftime("%Y-%m-%dT%H:%M") for k in range(N)],
                  "wind_speed_10m": [3.123] * N, "wind_direction_10m": [350] * N, "precipitation": [0.0] * N}}
good = W.build(RAW, {"last_run_initialisation_time": int(T0.timestamp()) - 3 * 3600}, T0, REG)
check(good["_meta"]["run_at"] == "2026-12-23T03:00:00Z" and good["times"][0] == "2026-12-23T00:00:00Z" and good["series"]["wind_speed_ms"][0] == 3.12, "B4 σωστή απάντηση")
blind = W.build(RAW, None, T0, REG)["_meta"]
check(blind["run_at"] == "2026-12-23T06:00:00Z" and blind["run_at_from"] == "ώρα λήψης", "B4 άγνωστο run: πρέπει να γράφει ότι μπήκε η ώρα λήψης")
bent = {**RAW, "hourly": {**RAW["hourly"], "wind_speed_10m": [500.0, None, "3", True] + [3.0] * (N - 4)}}
check(W.build(bent, None, T0, REG)["series"]["wind_speed_ms"][:5] == [None, None, None, None, 3.0], "B4 αδύνατη τιμή ⇒ null, ποτέ 0")
for name, broke in {"άλλη μονάδα": {**RAW, "hourly_units": {"wind_speed_10m": "km/h"}}, "άλλη ζώνη ώρας": {**RAW, "utc_offset_seconds": 7200},
                    "λιγότερες ώρες": {**RAW, "hourly": {**RAW["hourly"], "time": RAW["hourly"]["time"][:48]}},
                    "χωρίς βροχή": {**RAW, "hourly": {k: v for k, v in RAW["hourly"].items() if k != "precipitation"}}}.items():
    check(raises(lambda: W.build(broke, None, T0, REG), W.Bad), f"B4 {name}: πέρασε")  # noqa: B023

# ── B6 ── κύμα: το μέγιστο είναι του ΕΞΩ κόλπου, ώρα χωρίς τιμή = null, και το «έχουμε ήδη το δελτίο» δεν λέει ψέματα
spec = importlib.util.spec_from_file_location("fetch_waves", ROOT / "tools/copernicus/fetch_waves.py")
V = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V)
WAVES = D / "waves_copernicus.json"
# Το παράθυρο αρχίζει από την ώρα που ΞΕΚΙΝΗΣΕ η λήψη, το `fetched_at` γράφεται στο τέλος της: από 10:59 ως 11:01 απέχουν μία ώρα
starts = lambda first, stamp: dt.timedelta(0) <= stamp.replace(minute=0, second=0) - first <= dt.timedelta(hours=1)  # noqa: E731
ten = dt.datetime(2026, 12, 23, 10, tzinfo=dt.timezone.utc)
check([starts(ten, ten + dt.timedelta(minutes=m)) for m in (0, 59, 61, 119, 120, -1)] == [True, True, True, True, False, False], "B6 λήψη που πέρασε σε άλλη ώρα")
if have(WAVES.name):
    wv = json.loads(WAVES.read_text(encoding="utf-8"))
    o, at = wv["outer_gulf_max"], R.parse(wv["_meta"]["fetched_at"]).replace(minute=0, second=0)
    south = [c for c in wv["cells"] if G.in_area(c["lat"], c["lon"], REG.cfg["wave"]["area"])]
    for i, t in enumerate(wv["times"]):
        if t in o["times"]:
            top = max(c["VHM0"][i] for c in south if c["VHM0"][i] is not None)
            check(o["VHM0"][o["times"].index(t)] == top, f"B6 {t}: μέγιστο {o['VHM0'][o['times'].index(t)]} ≠ {top} των κελιών")
    check(o["cells"] == len(south) and starts(R.parse(o["times"][0]), at), "B6 κελιά ή αρχή του μεγίστου")
    bul = R.parse(wv["_meta"]["bulletin_at"])
    check(V.have(bul, at, WAVES) and not V.have(bul + dt.timedelta(days=1), at, WAVES) and not V.have(bul, at + dt.timedelta(hours=40), WAVES), "B6 «έχουμε ήδη το δελτίο»")

# ── B5 ──
if have("sea_daily.csv"):
    rows = SH.load(D / "sea_daily.csv")
    days = sorted(rows)
    check(days[0] == dt.date(2008, 1, 1) and len(days) == (days[-1] - days[0]).days + 1, "B5 λείπουν ημέρες από το sea_daily.csv")
    check(all(v["l4_c"] is not None and SH.SANE[0] <= v["l4_c"] <= SH.SANE[1] for v in rows.values()), "B5 L4 κενό ή εκτός ορίων")
    check(all((v["l3_c"] is None) == (v["l3_pixels"] == 0) for v in rows.values()), "B5 θερμοκρασία χωρίς καθαρά pixel, ή το αντίθετο")
    last = days[-1]
    new = {last + dt.timedelta(days=k): {"l4_c": 9.0, "l3_c": None, "l3_pixels": 0} for k in range(-30, 2)}
    m = SH.merge(rows, new)
    check(m[last - dt.timedelta(days=SH.REVISE_DAYS)] == rows[last - dt.timedelta(days=SH.REVISE_DAYS)] and m[last]["l4_c"] == 9.0 and len(m) == len(rows) + 1,
          "B5 ξαναγράφτηκε ημέρα παλιότερη από το παράθυρο διόρθωσης")
    check(raises(lambda: SH.merge(rows, {last + dt.timedelta(days=5): new[last]}), SH.Bad), "B5 τρύπα ανάμεσα στο αρχείο και στα νέα: πέρασε")

print(f"conclusions/build: {ok} ✓ · {fail} ✗")
raise SystemExit(1 if fail else 0)
