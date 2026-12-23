#!/usr/bin/env python3
"""
ΦΥΛΑΚΑΣ ΤΟΥ ΙΣΤΟΡΙΚΟΥ ΣΤΟΧΟΥ (`sst_target_history.py`). Τρέχει με συνθετικά αρχεία, άρα και στον runner.

 Κ1 Ο ΚΑΝΟΝΑΣ PIXEL: το κοντινότερο QL5, όσο μακριά κι αν είναι — και η απόσταση γράφεται (ως 2026-12-22 δεν γραφόταν).
 Κ2 ΜΟΝΟ ΚΛΕΙΣΤΕΣ ΗΜΕΡΕΣ τη στιγμή της λήψης.
 Κ3 APPEND-ONLY: στον runner υπάρχει μόνο το παράθυρο NRT. Οι παλιές γραμμές μένουν byte-identical, με όλες τις στήλες.
 Κ4 ΤΟ --rebuild ΑΡΝΕΙΤΑΙ: χωρίς όλο το ιστορικό, με ιστορικό που δεν ξεκινά το 2008, ή αν θα χανόταν ημέρα.
 Κ5 ΤΟ ΑΡΧΕΙΟ ΤΟΥ REPO: κάθε γραμμή έχει απόσταση και προϊόν, σε αυστηρά αύξουσες ημερομηνίες.
 Κ6 ΤΑ ΑΠΟΣΥΡΜΕΝΑ ΠΡΟΪΟΝΤΑ: κανένα job δεν τα ζητά και κανένα δεν γράφει στους φακέλους τους — δεν ξανακατεβαίνουν.

Τρέξιμο:  tools/copernicus/.venv/bin/python3 tools/model/sst_target_history_test.py
"""
from __future__ import annotations

import ast
import contextlib
import csv
import importlib.util
import io
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import xarray as xr

ROOT = Path(__file__).resolve().parents[2]
fails: list[str] = []
n = 0


def ok(cond: bool, msg: str) -> None:
    global n
    n += 1
    if not cond:
        fails.append(msg)


def load():
    spec = importlib.util.spec_from_file_location("hist_under_test", ROOT / "tools/model/sst_target_history.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def nc(path: Path, days: list[str], cells: dict[tuple[int, int, int], tuple[float, float]], downloaded: str) -> None:
    """Πλέγμα 3×2· `cells[(ημέρα, lat, lon)] = (Kelvin, quality_level)`, όλα τα άλλα σύννεφο."""
    lat, lon = [40.4125, 40.6125, 40.6208], [22.9375, 23.1042]
    v = np.full((len(days), 3, 2), np.nan)
    q = np.full((len(days), 3, 2), np.nan)
    for k, (t, ql) in cells.items():
        v[k], q[k] = t, ql
    path.parent.mkdir(parents=True, exist_ok=True)
    dims = ("time", "latitude", "longitude")
    xr.Dataset({"sea_surface_temperature": (dims, v), "quality_level": (dims, q)},
               coords={"time": np.array(days, dtype="datetime64[ns]"), "latitude": lat, "longitude": lon}).to_netcdf(path)
    ts = datetime.fromisoformat(downloaded).replace(tzinfo=timezone.utc).timestamp()
    os.utime(path, (ts, ts))


def run(m, *argv: str) -> int:
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return m.main(list(argv))


def main() -> int:
    NEAR, FAR = (1, 0), (0, 1)                           # ~0,41 km και ~27 km από το σημείο αναφοράς
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        m = load()
        m.L3S, m.L3S_RECENT, m.HIST = t / "a.nc", t / "recent" / "recent.nc", t / "hist.csv"

        # Κ1 + Κ2
        nc(m.L3S, ["2008-01-01", "2008-01-02", "2008-01-03", "2008-01-04", "2008-01-05"], {
            (0, *NEAR): (285.15, 5), (0, *FAR): (290.15, 5),      # καθαρά και τα δύο ⇒ το κοντινό
            (1, *NEAR): (285.15, 4), (1, *FAR): (290.15, 5),      # το κοντινό QL4 ⇒ το μακρινό
            (2, *NEAR): (285.15, 3),                              # κανένα QL5 ⇒ καμία γραμμή
            (3, *FAR): (291.15, 5),
            (4, *NEAR): (286.15, 5),                              # η ημέρα της λήψης, δεν έχει κλείσει
        }, "2008-01-05T09:00")
        ok(run(m, "--rebuild") == 0, "Κ1: το rebuild από πλήρες ιστορικό απέτυχε")
        rows = list(csv.DictReader(m.HIST.open(encoding="utf-8")))
        ok([r["date"] for r in rows] == ["2008-01-01", "2008-01-02", "2008-01-04"], f"Κ1/Κ2: λάθος ημέρες {[r['date'] for r in rows]}")
        ok(rows[0]["sst_c"] == "12.0" and float(rows[0]["pixel_km"]) < 0.45, f"Κ1: δεν πήρε το κοντινό pixel — {rows[0]}")
        ok(rows[1]["sst_c"] == "17.0" and float(rows[1]["pixel_km"]) > 20, f"Κ1: το μακρινό pixel δεν γράφει την απόστασή του — {rows[1]}")
        ok(list(rows[0]) == m.FIELDS and all(r["source"] == m.PRODUCT for r in rows), "Κ1: στήλες ή προϊόν")

        # Κ3 — ο runner: μόνο παράθυρο NRT, με άλλη τιμή για ημέρα που υπάρχει ήδη
        before = m.HIST.read_text(encoding="utf-8")
        archive, m.L3S = m.L3S, t / "λείπει.nc"
        nc(m.L3S_RECENT, ["2008-01-04", "2008-01-06"], {(0, *NEAR): (299.15, 5), (1, *NEAR): (287.15, 5)}, "2008-01-07T10:00")
        ok(run(m) == 0, "Κ3: η καθημερινή προσθήκη απέτυχε χωρίς το μακρύ αρχείο")
        after = m.HIST.read_text(encoding="utf-8")
        ok(after.startswith(before) and after.count("\n") == before.count("\n") + 1, "Κ3: ξαναγράφτηκε παλιά γραμμή")
        ok(after.splitlines()[-1].startswith("2008-01-06,14.0,5,0.4"), f"Κ3: λάθος νέα γραμμή {after.splitlines()[-1]}")

        # Κ4
        kept = after
        ok(run(m, "--rebuild") == 3 and m.HIST.read_text(encoding="utf-8") == kept, "Κ4: rebuild χωρίς ιστορικό")
        m.L3S = archive
        m.L3S_RECENT.unlink()
        ok(run(m, "--rebuild") == 4 and m.HIST.read_text(encoding="utf-8") == kept, "Κ4: rebuild που χάνει ημέρα δεν αρνήθηκε")
        nc(m.L3S, ["2019-01-01"], {(0, *NEAR): (285.15, 5)}, "2019-01-05T09:00")
        m.HIST.unlink()                                   # χωρίς παλιές γραμμές, άρα κρίνει μόνο η αρχή του ιστορικού
        ok(run(m, "--rebuild") == 4 and not m.HIST.exists(), "Κ4: rebuild από μισό ιστορικό δεν αρνήθηκε")
        m.HIST.write_text("date,sst_c,quality_level,source\n2008-01-01,12.0,5,L3S 1 km @409m\n", encoding="utf-8")
        old = m.HIST.read_text(encoding="utf-8")
        ok(run(m) == 4 and m.HIST.read_text(encoding="utf-8") == old, "Κ4: παλιά μορφή χωρίς pixel_km δεν σταμάτησε την προσθήκη")

    # Κ5
    m = load()
    real = list(csv.DictReader(m.HIST.open(encoding="utf-8")))
    days = [r["date"] for r in real]
    ok(days == sorted(set(days)) and days[0] < "2008-01-10", "Κ5: ημερομηνίες όχι αυστηρά αύξουσες, ή λείπει η αρχή")
    ok(all(r["source"] == m.PRODUCT and 0.4 < float(r["pixel_km"]) < 60 for r in real), "Κ5: γραμμή χωρίς προϊόν ή απόσταση")

    # Κ6
    tree = ast.parse((ROOT / "tools/copernicus/fetch_sst_satellite.py").read_text(encoding="utf-8"))
    jobs = next(ast.literal_eval(x.value) for x in tree.body if isinstance(x, ast.AnnAssign) and x.target.id == "JOBS")
    ok(jobs[0][0] == m.PRODUCT and jobs[0][2] == m.PRODUCT_DIR, "Κ6: το fetch και το ιστορικό δεν μιλούν για το ίδιο προϊόν")
    ok(not [j for j in jobs if "NRT_OBSERVATIONS" in j[0] or j[2] in ("sst-l3s-1km", "sst-l4-1km")],
       "Κ6: job για αποσυρμένο προϊόν ή προς φάκελο που δεν ξανακατεβαίνει")

    if fails:
        print(f"✖ {len(fails)} από {n} έλεγχοι απέτυχαν:")
        for f in fails:
            print("  • " + f)
        return 1
    print(f"✓ ιστορικό στόχου SST: {n} έλεγχοι, όλοι πέρασαν")
    return 0


if __name__ == "__main__":
    sys.exit(main())
