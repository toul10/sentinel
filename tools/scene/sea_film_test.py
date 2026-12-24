#!/usr/bin/env python3
"""Φύλακας του `sea_film.py`: ό,τι γράφτηκε διαβάζεται ίδιο, ο βορράς είναι πάνω, και σειρά με τρύπα δεν γίνεται αρχείο."""
from __future__ import annotations

import base64
import datetime as dt
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sea_film as F  # noqa: E402

ok = fail = 0


def check(name: str, cond: bool) -> None:
    global ok, fail
    ok, fail = ok + bool(cond), fail + (not cond)
    if not cond:
        print(f"  ✗ {name}")


def bad(name: str, **kw) -> None:
    try:
        make(**kw)
        check(name, False)
    except F.S.Bad:
        check(name, True)


LAT, LON = np.array([40.30, 40.31, 40.32]), np.array([22.50, 22.51, 22.52, 22.53])           # όπως τα δίνει το NetCDF: από νότο
NOW = dt.datetime(2026, 12, 24, 5, 0, tzinfo=dt.timezone.utc)
D0 = dt.date(2026, 12, 20)
T = np.array([[[15 + 0.1 * r + 0.5 * c - 0.7 * k for c in range(4)] for r in range(3)] for k in range(5)])
T[:, 2, 0] = np.nan                                                                             # στεριά στη βορειοδυτική γωνία


def make(t=T, lat=LAT, lon=LON, days=None, closed=NOW.date()) -> dict:
    return F.pack(t.copy(), lat, lon, days or [D0 + dt.timedelta(days=k) for k in range(len(t))], closed, "δοκιμή", NOW)


def read(doc: dict) -> np.ndarray:
    """Ό,τι κάνει και η σελίδα (`app/src/lib/scene/sea.js`)."""
    m = doc["_meta"]
    wet = np.unpackbits(np.frombuffer(base64.b64decode(doc["mask"]), np.uint8))[: m["nx"] * m["ny"]].astype(bool)
    q = np.cumsum(np.frombuffer(base64.b64decode(doc["t"]), np.uint8).reshape(m["days"], m["wet"]).astype(np.int64), axis=0) & 0xFF
    out = np.full((m["days"], m["nx"] * m["ny"]), np.nan)
    out[:, wet] = m["base_c"] + q * m["step_c"]
    return out.reshape(m["days"], m["ny"], m["nx"])


doc = make()
got, m = read(doc), doc["_meta"]
check("η ημέρα της λήψης δεν έχει κλείσει", m["days"] == 4 and m["from"] == "2026-12-20")
check("οι τιμές ξαναβγαίνουν στο 0,05 °C, και όταν πέφτουν", np.nanmax(np.abs(got - T[:4, ::-1, :])) <= 0.0501)
check("ο βορράς πάνω: η στεριά στην πρώτη γραμμή, πρώτη στήλη", np.isnan(got[0, 0, 0]) and np.isfinite(got[0, 2, 0]))
check("υγρά κελιά", m["wet"] == 11 and (m["nx"], m["ny"]) == (4, 3))
check("το κουτί φτάνει ως την άκρη των κελιών", m["box"] == {"west": 22.495, "east": 22.535, "south": 40.295, "north": 40.325})
check("ίδιο αποτέλεσμα με πλάτη από βορρά", make(t=T[:, ::-1, :], lat=LAT[::-1])["t"] == doc["t"])
hole = T.copy(); hole[1, 0, 1] = np.nan
bad("κελί που λείπει μία ημέρα", t=hole)
bad("ημέρα που λείπει", days=[D0 + dt.timedelta(days=k) for k in (0, 1, 3, 4, 5)], closed=dt.date(2027, 1, 1))
bad("μία μόνο ημέρα", closed=D0 + dt.timedelta(days=1))
bad("Kelvin αντί για Celsius", t=T + 273.15)
bad("πλέγμα με άλλο βήμα", lon=np.array([22.50, 22.51, 22.53, 22.54]))
bad("μήκη από ανατολή", lon=LON[::-1])

print(f"scene/sea_film: {ok} ✓ · {fail} ✗")
sys.exit(1 if fail else 0)
