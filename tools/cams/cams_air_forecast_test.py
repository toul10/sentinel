"""
Φύλακας της πρόγνωσης CAMS (live-data Phase 6 — `tools/cams/cams_air_forecast.py`). Χωρίς δίκτυο: συνθετικό NetCDF
με το ΙΔΙΟ σχήμα που επέστρεψε το ADS στις 2026-09-14.

T1  ο χρόνος διαβάζεται από το global FORECAST, όχι από το `time`: βάση, 97 βήματα, 0…96 ανά ώρα, ίδια ημέρα στο long_name
T2  άλλη ημέρα / άλλος ορίζοντας / βήματα που λείπουν ⇒ BadFile
T3  μονάδες: μόνο «µg/m3»· αρνητική συγκέντρωση ⇒ BadFile· NaN ⇒ null, ποτέ 0
T4  κελί: το κοντινότερο στο σημείο αναφοράς, απόσταση με τον κανόνα του καταλόγου· έξω από το κελί ⇒ BadFile
T5  δημοσίευση ως σειρά: σκόνη και καπνός ΝΑΙ, PM10 και αέριοι ρύποι ΟΧΙ (μόνο ζώνη στο συμπέρασμα)· και τα δύο δημοσιευμένα σημαίνονται ΠΕΙΡΑΜΑΤΙΚΑ
T6  ημέρες αιτήματος: σήμερα μόνο μετά τις 10:00 UTC· χθες πάντα εφεδρεία
T7  αποτυχία ⇒ καμία εγγραφή: --no-fetch χωρίς τοπικό αρχείο ⇒ έξοδος 3, το προηγούμενο JSON ίδιο
T8  το artefact στον δίσκο: βάση/χρόνοι/σειρές συνεπείς, citation με ημερομηνία πρόσβασης, κανένα key
"""
from __future__ import annotations

import contextlib
import datetime as dt
import io
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import xarray as xr

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/cams"), str(ROOT / "tools")]
import cams_air_forecast as F  # noqa: E402
import regions as G  # noqa: E402

HOME = G.load()
OUT, RAW = HOME.derived / "cams_air_forecast.json", HOME.external("cams")

ok = fail = 0


def check(cond: bool, msg: str) -> None:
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
    except Exception as other:  # noqa: BLE001
        print(f"    (άλλη εξαίρεση: {type(other).__name__}: {other})")
    return False


def synthetic(d: Path, *, day="20260914", horizon="96", steps=97, units="µg/m3", dust_fill=0.2, long_day=None,
              lat0=41.15) -> Path:
    lat = np.round(np.arange(lat0, lat0 - 0.9, -0.1), 2)[:9]
    lon = np.round(np.arange(22.25, 23.2, 0.1), 2)[:10]
    shape = (steps, 1, lat.size, lon.size)
    dust = np.full(shape, dust_fill, dtype="float32")
    ds = xr.Dataset(
        {"dust": (("time", "level", "latitude", "longitude"), dust, {"units": units}),
         "pm10_conc": (("time", "level", "latitude", "longitude"), np.full(shape, 12.0, dtype="float32"), {"units": "µg/m3"}),
         "pmwf_conc": (("time", "level", "latitude", "longitude"), np.full(shape, 0.3, dtype="float32"), {"units": "µg/m3"}),
         **{nc: (("time", "level", "latitude", "longitude"), np.full(shape, v, dtype="float32"), {"units": "µg/m3"})
            for nc, v in (("pm2p5_conc", 8.0), ("no2_conc", 20.0), ("o3_conc", 50.0), ("so2_conc", 3.0))}},
        coords={"time": ("time", np.arange(steps, dtype="float32"), {"units": "hours", "long_name": f"FORECAST time from {long_day or day}"}),
                "level": ("level", np.array([0.0], dtype="float32")), "latitude": lat, "longitude": lon},
        attrs={"FORECAST": f"Europe, {day}+[0H_{horizon}H]", "institution": "Data produced by Meteo France", "source": "Data from ENSEMBLE model"},
    )
    p = d / f"x_{day}_{horizon}_{steps}_{units.replace('/', '')}_{dust_fill}_{lat0}.nc"
    ds.to_netcdf(p)
    return p


with tempfile.TemporaryDirectory() as t:
    d = Path(t)
    # T1
    fc = F.read_forecast(synthetic(d), HOME.point, expect_day=dt.date(2026, 9, 14))
    check(fc["base_time"] == "2026-09-14T00:00:00Z", f"T1 βάση {fc['base_time']}")
    check(len(fc["times"]) == 97 and fc["times"][0] == "2026-09-14T00:00:00Z" and fc["times"][-1] == "2026-09-18T00:00:00Z",
          f"T1 χρόνοι {fc['times'][:1]}…{fc['times'][-1:]}")
    # T2
    check(raises(lambda: F.read_forecast(synthetic(d), HOME.point, expect_day=dt.date(2026, 9, 13)), F.BadFile), "T2 άλλη ημέρα ⇒ BadFile")
    check(raises(lambda: F.read_forecast(synthetic(d, horizon="72"), HOME.point), F.BadFile), "T2 ορίζοντας 72 h ⇒ BadFile")
    check(raises(lambda: F.read_forecast(synthetic(d, steps=90), HOME.point), F.BadFile), "T2 λιγότερα βήματα ⇒ BadFile")
    check(raises(lambda: F.read_forecast(synthetic(d, long_day="20260913"), HOME.point), F.BadFile), "T2 long_name άλλης ημέρας ⇒ BadFile")
    # T3
    check(raises(lambda: F.read_forecast(synthetic(d, units="kg m-3"), HOME.point), F.BadFile), "T3 άλλη μονάδα ⇒ BadFile")
    check(raises(lambda: F.read_forecast(synthetic(d, dust_fill=-1.0), HOME.point), F.BadFile), "T3 αρνητική τιμή ⇒ BadFile")
    fcn = F.read_forecast(synthetic(d, dust_fill=float("nan")), HOME.point)
    check(all(x is None for x in fcn["series"]["dust"]) and 0 not in fcn["series"]["dust"], "T3 NaN ⇒ null, ποτέ 0")
    # T4
    c = fc["cell"]
    check((c["lat"], c["lon"]) == (40.65, 22.95), f"T4 κελί {c}")
    check(abs(c["km_from_reference"] - 3.97) < 0.01, f"T4 απόσταση {c['km_from_reference']} ≠ 3,97 km του καταλόγου")
    check(raises(lambda: F.read_forecast(synthetic(d, lat0=42.15), HOME.point), F.BadFile), "T4 πλέγμα χωρίς το σημείο ⇒ BadFile")
    # T5
    art = F.build(fc, synthetic(d), dt.datetime(2026, 9, 14, 12, tzinfo=dt.timezone.utc), dt.datetime(2026, 9, 14, 12, 5, tzinfo=dt.timezone.utc), HOME)
    m = art["_meta"]
    check(m["region"] == "thermaikos" and m["reference_point"]["lat"] == HOME.point[0], "T5 το αρχείο γράφει σε ποια περιοχή ανήκει")
    check(m["published"] == ["dust", "smoke"] and m["conclusion_only"]["keys"] == ["pm10", "pm2_5", "no2", "o3", "so2"],
          "T5 PM10 και αέριοι ρύποι: μόνο μέσα στο συμπέρασμα, ποτέ ως σειρά")
    check(set(art["series"]) == {"dust", "smoke", *m["conclusion_only"]["keys"]} == set(m["variables"]), "T5 κάθε σειρά δηλώνει πού βγαίνει")
    check({k: v[0] for k, v in art["series"].items() if k in ("pm2_5", "no2", "o3", "so2")} == {"pm2_5": 8.0, "no2": 20.0, "o3": 50.0, "so2": 3.0},
          "T5 κάθε ρύπος στο δικό του κλειδί")
    check(m["validation"]["status"] == "EXPERIMENTAL", "T5 και τα δύο πειραματικά")
    check("(Accessed on 14-SEP-2026)" in m["citation"] and "Barcelona Supercomputing Center (BSC) (2022)" in m["citation"],
          "T5 citation: παραλλαγή μετά το 15/06/2022, με ημερομηνία πρόσβασης")
    # T7
    out = d / "cams_air_forecast.json"
    out.write_text("ΠΡΟΗΓΟΥΜΕΝΟ")
    (d / "empty").mkdir()
    with contextlib.redirect_stdout(io.StringIO()):
        code = F.main(["--no-fetch"], out=out, raw=d / "empty")
    check(code == 3 and out.read_text() == "ΠΡΟΗΓΟΥΜΕΝΟ", f"T7 έξοδος {code} ή άλλαξε το προηγούμενο JSON")
    check(not list(d.glob("*.part.json")), "T7 έμεινε μισό αρχείο")

    # T9 (D-62): «--if-newer» — ίδια βάση δεν ξανακατεβαίνει· παλιότερη βάση ή λειψοί ρύποι, ναι
    good = d / "have.json"
    good.write_text(json.dumps(art))
    check(F.have(dt.date(2026, 9, 14), good) and not F.have(dt.date(2026, 9, 15), good), "T9 σύγκριση βάσης")
    good.write_text(json.dumps({**art, "series": {k: v for k, v in art["series"].items() if k != "no2"}}))
    check(not F.have(dt.date(2026, 9, 14), good), "T9 JSON χωρίς NO₂ πέρασε για πλήρες")
    check(not F.have(dt.date(2026, 9, 14), d / "δεν-υπάρχει.json"), "T9 αρχείο που λείπει")

# T6
u = dt.timezone.utc
check(F.candidate_days(dt.datetime(2026, 9, 14, 9, 59, tzinfo=u)) == [dt.date(2026, 9, 13)], "T6 πριν τις 10:00 UTC μόνο χθες")
check(F.candidate_days(dt.datetime(2026, 9, 14, 10, 0, tzinfo=u)) == [dt.date(2026, 9, 14), dt.date(2026, 9, 13)], "T6 μετά τις 10:00 σήμερα, μετά χθες")
check(F.raw_path(dt.date(2026, 9, 14), RAW).parent == RAW and "data/external" in str(RAW), "T6 ακατέργαστο στο data/external (gitignored)")
check(F.request_inputs(dt.date(2026, 9, 14), HOME)["area"] == [41.2, 22.2, 40.3, 23.2], "T6 κουτί με τη σειρά του ADS: N, W, S, E")

# T8
if OUT.exists():
    a = json.loads(OUT.read_text())
    m, times, s = a["_meta"], a["times"], a["series"]
    check(len(times) == 97 and times[0] == m["base_time"], "T8 χρόνοι ≠ βάση")
    check(set(s) == {"dust", "smoke", "pm10", "pm2_5", "no2", "o3", "so2"} and all(len(v) == 97 for v in s.values()), "T8 σειρές 97 βημάτων")
    check(all(x is None or x >= 0 for k in s for x in s[k]), "T8 αρνητική τιμή στο artefact")
    check(m["validation"]["status"] == "EXPERIMENTAL" and m["published"] == ["dust", "smoke"], "T8 δημοσίευση/επικύρωση")
    check(m["cell"]["km_from_reference"] <= F.MAX_CELL_KM, "T8 κελί μακριά από το σημείο")
    check(m["licence"] == "CC BY 4.0" and "(Accessed on " in m["citation"] and "{accessed}" not in m["citation"], "T8 άδεια/citation")
    flat = json.dumps(a)
    check("PRIVATE-TOKEN" not in flat and '"key"' not in flat, "T8 ίχνος κλειδιού στο artefact")
    raw = ROOT / m["file"]["path"]
    if raw.exists():
        check(F.sha256(raw) == m["file"]["sha256"], "T8 sha του ακατέργαστου ≠ artefact")

print(f"cams_air_forecast: {ok} ✓ · {fail} ✗")
sys.exit(1 if fail else 0)
