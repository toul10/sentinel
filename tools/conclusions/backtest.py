#!/usr/bin/env python3
"""
ΔΟΚΙΜΗ ΤΩΝ ΣΥΜΠΕΡΑΣΜΑΤΩΝ ΣΤΟ ΙΣΤΟΡΙΚΟ ΜΙΑΣ ΠΕΡΙΟΧΗΣ (D-62, D-64) → `conclusions_backtest.json` στον φάκελό της.

Καλεί τις ΙΔΙΕΣ συναρτήσεις με την παραγωγή (`rules.py`), με το ίδιο παράθυρο, για ώρες λήψης 05 και 17 UTC. Δίπλα σε κάθε ποσοστό
γράφεται και τι θα πετύχαινε μια πρόταση που λέει πάντα το ίδιο: ποσοστό χωρίς αυτό δεν σημαίνει τίποτα.

ΑΥΤΟ ΤΟ ΑΡΧΕΙΟ ΕΙΝΑΙ Η ΑΔΕΙΑ ΤΗΣ ΠΕΡΙΟΧΗΣ ΝΑ ΜΙΛΑ. Από εδώ παίρνουν οι κανόνες τη διόρθωση του ανέμου, το κελί στο οποίο ισχύει και τι είναι
ψηλό κύμα, και χωρίς αυτό ένα θέμα σωπαίνει (`rules.unproven`). Το `place` γράφει αν το σημείο του προϊόντος είναι στο ίδιο νερό και κοντά.

ΤΙ ΣΥΓΚΡΙΝΕΤΑΙ ΜΕ ΤΙ
  άνεμος   ICON-EU όπως ήταν 1–3 ημέρες πριν ↔ όργανο αεροδρομίου, στον Θερμαϊκό της Μίκρας (METAR/SYNOP, GHCNh)
           βαθμονόμηση στο 2024, δοκιμή στο 2025 (κλειστά έτη, D-56)
  βροχή    ίδια πρόγνωση ↔ 24ωρα ύψη του αεροδρομίου, 06–06 UTC
  αέρας    CAMS ↔ ωριαίοι σταθμοί του ΕΟΠ (`air.stations` της περιοχής)
  κύμα     οι δικές μας 24ωρες προγνώσεις από το git ↔ η μετέπειτα ανάλυση του ίδιου μοντέλου· Άθως: επανανάλυση ↔ σημαδούρα
  θάλασσα  L4 ↔ L3S για κάθε ημέρα· στον Θερμαϊκό και τα δύο ↔ δειγματοληψίες ΕΚΒΥ

ΟΡΙΑ. Τα παράθυρα επικαλύπτονται, άρα οι περιπτώσεις δεν είναι ανεξάρτητες. Κανένα όργανο κύματος μέσα στον Θερμαϊκό.

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/conclusions/backtest.py            # όλα, γράφει το JSON
        … backtest.py weather                                                      # ένα μέρος, μόνο εκτύπωση
        … backtest.py --region <slug>                                              # άλλη περιοχή (προεπιλογή: thermaikos)
Θέλει το τοπικό ιστορικό: `tools/conclusions/fetch_history.py`, `fetch_sst_satellite.py`, `build_basemap.py`, και στον Θερμαϊκό
`data/external/noaa/ghcnh`, `data/external/copernicus/insitu`.
"""
from __future__ import annotations

import argparse
import datetime as dt
import io
import json
import re
import subprocess
import sys
import warnings
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / "tools")]
import regions as G  # noqa: E402
import rules as R  # noqa: E402
import sea_history as SH  # noqa: E402
from fetch_history import AIR_VARS, AIRPORT_YEARS, WEATHER_MODEL, folder  # noqa: E402

warnings.filterwarnings("ignore")
# «ΙΔΙΟ ΝΕΡΟ ΚΑΙ ΑΡΚΕΤΑ ΚΟΝΤΑ» (D-64). Θάλασσα: η ευθεία από το σημείο αναφοράς ως το pixel δεν περνά από ξηρά· ανοχή μισό pixel του 1 km,
# γιατί η ακτογραμμή και το πλέγμα δεν συμπίπτουν. Κύμα: κάθε κελί της έκτασης αγγίζει το νερό του σημείου αναφοράς, όχι άλλη θάλασσα.
# Πέρασμα στενότερο από περίπου 500 m δεν ενώνει δύο νερά: αλλιώς η διώρυγα της Κορίνθου έκανε τον Κορινθιακό ίδιο νερό με τον Σαρωνικό.
SEA_NEAR_KM, SEA_LAND_KM, WAVE_CELL_DEG, NARROW_DEG = 5.0, 0.5, 1 / 24, 0.0025
TRAIN_END, TEST_END = pd.Timestamp("2025-01-01"), pd.Timestamp("2026-01-01")
LONGEST = pd.Timedelta(hours=60)              # κανένα παράθυρο δεν πατά σε δύο περιόδους
HOURS = (5, 17)
SEASON = {12: "χειμώνας", 1: "χειμώνας", 2: "χειμώνας", 3: "άνοιξη", 4: "άνοιξη", 5: "άνοιξη",
          6: "καλοκαίρι", 7: "καλοκαίρι", 8: "καλοκαίρι", 9: "φθινόπωρο", 10: "φθινόπωρο", 11: "φθινόπωρο"}


def pct(x) -> int:
    return int(round(100 * float(np.mean(x)))) if len(x) else None


def end_of(t: pd.Timestamp) -> pd.Timestamp:
    """Το τέλος του παραθύρου ΤΗΣ ΠΑΡΑΓΩΓΗΣ, χωρίς ζώνη ώρας (όλα εδώ είναι UTC)."""
    return pd.Timestamp(R.window_end(t.to_pydatetime().replace(tzinfo=R.UTC))).tz_localize(None)


def fetch_times(a: str, b: str) -> list[pd.Timestamp]:
    return [d + pd.Timedelta(hours=h) for d in pd.date_range(a, b, freq="D") for h in HOURS]


def open_meteo(r: G.Region, part: str) -> tuple[pd.DataFrame, list[float]]:
    """(ωριαίες τιμές, κελί του πλέγματος). Αρχεία από δύο κελιά δεν ανακατεύονται."""
    docs = [json.loads(p.read_text()) for p in sorted((folder(r) / part).glob("*.json"))]
    cells = {(round(x["latitude"], 3), round(x["longitude"], 3)) for x in docs}
    if len(cells) != 1:
        raise SystemExit(f"✗ {part}: αρχεία από {len(cells)} κελιά {sorted(cells)}")
    d = pd.concat([pd.DataFrame(x["hourly"]) for x in docs])
    d.index = pd.to_datetime(d.pop("time"))
    return d[~d.index.duplicated()].astype(float), list(cells.pop())


def _coast(r: G.Region):
    """(στεριά, το νερό του σημείου αναφοράς), σε μοίρες. Νερό που ενώνεται μαζί του μόνο από στενό πέρασμα, ή καθόλου, μένει έξω."""
    sys.path.insert(0, str(ROOT / "tools" / "build"))
    import build_basemap as B
    from shapely.geometry import Point, box, shape
    doc = json.loads(B.paths(r)[1].read_text(encoding="utf-8"))
    land = shape(doc["land"]["geometry"]).buffer(0)
    water = box(*doc["meta"]["bbox"]).difference(land).buffer(-NARROW_DEG)
    here = Point(r.point[1], r.point[0])
    return land, min(getattr(water, "geoms", [water]), key=here.distance).buffer(NARROW_DEG)


# ── ΑΝΕΜΟΣ ΚΑΙ ΒΡΟΧΗ ────────────────────────────────────────────────────────────────────────────────────────────────────────

def _airport(r: G.Region) -> pd.DataFrame:
    st = r.cfg["weather"]["station"]["id"]
    d = ROOT / "data/external/noaa/ghcnh/archive" / st if r.slug == G.HOME else folder(r) / "airport" / st
    o = pd.concat([pd.read_parquet(p, columns=["observed_at", "variable", "value", "report_type"]) for p in (d / f"{y}.parquet" for y in AIRPORT_YEARS)])
    o["t"] = pd.to_datetime(o.observed_at)
    return o


def _forecast(F: pd.DataFrame, var: str, t: pd.Timestamp, end: pd.Timestamp, extra: int = 0) -> pd.Series:
    """Η πρόγνωση των ωρών [t, end) όπως ήταν 24–48 h πριν από κάθε ώρα της 1ης ημέρας, 48–72 h της 2ης κ.ο.κ. (αυστηρότερο από την
    παραγωγή, που έχει φρεσκότερο run). `extra`: τόσες ημέρες παλιότερη ακόμη."""
    parts, a, k = [], t, 1 + extra
    while a < end:
        b = min(a + pd.Timedelta(hours=24), end)
        parts.append(F.loc[a:b - pd.Timedelta(minutes=1), f"{var}_previous_day{min(k, 3)}"])
        a, k = b, k + 1
    return pd.concat(parts)


def _quantile_line(x: np.ndarray, y: np.ndarray, q: float) -> tuple[float, float]:
    from scipy.optimize import linprog
    X, n = np.c_[np.ones(len(x)), x], len(x)
    c = np.r_[np.zeros(4), np.full(n, q), np.full(n, 1 - q)]
    r = linprog(c, A_eq=np.c_[X, -X, np.eye(n), -np.eye(n)], b_eq=y, bounds=(0, None), method="highs").x
    return float(r[0] - r[2]), float(r[1] - r[3])


def weather(reg: G.Region) -> dict:
    (F, cell), o = open_meteo(reg, "weather"), _airport(reg)
    w = o[(o.variable == "wind_speed") & o.report_type.isin(["FM15", "FM16", "FM12"])].groupby("t").value.max()
    w = w[(w >= 0) & (w < 45)]
    wd = o[o.variable == "wind_direction"].groupby("t").value.first()
    rows = []
    for t in fetch_times("2024-02-01", str((TEST_END - pd.Timedelta(days=1)).date())):
        end = end_of(t)
        ob, f, late = w[(w.index >= t) & (w.index < end)], _forecast(F, "wind_speed_10m", t, end), _forecast(F, "wind_speed_10m", t, end, 1)
        hours = (end - t).total_seconds() / 3600
        if ob.index.floor("h").nunique() < 0.8 * hours or f.isna().mean() > 0.05 or late.isna().mean() > 0.05:
            continue
        at = f.idxmax()
        fd, od = _forecast(F, "wind_direction_10m", t, end)[at], wd.get(ob.idxmax(), np.nan)
        rows.append((t, ob.max(), f.max(), late.max(), abs((od - fd + 180) % 360 - 180) if od and od > 0 else np.nan))
    d = pd.DataFrame(rows, columns=["t", "obs", "fc", "late", "turn"]).set_index("t")
    tr, te = d[d.index <= TRAIN_END - LONGEST], d[(d.index >= TRAIN_END) & (d.index <= TEST_END - LONGEST)]
    fit = tuple(round(v, 3) for v in _quantile_line(tr.fc.values, tr.obs.values, 0.8))
    ob = te.obs.map(R.beaufort)
    said, late, raw = (te.fc.map(lambda v: R.wind_upper(v, fit)), te.late.map(lambda v: R.wind_upper(v, fit)), te.fc.map(R.beaufort))
    held = (ob <= said) | (said >= R.WIND_OPEN_ENDED)
    const = int(tr.obs.map(R.beaufort).quantile(0.9))
    strong = said >= R.WIND_DIR_FROM
    wind = {
        "fit_q80": fit, "train": len(tr), "test": len(te), "test_from": str(te.index.min().date()), "test_to": str(te.index.max().date()),
        "held": int(held.sum()), "held_pct": pct(held), "held_one_day_older_pct": pct((ob <= late) | (late >= R.WIND_OPEN_ENDED)),
        "raw_forecast_held_pct": pct(ob <= raw), "spare_bft": round(float((said - ob).mean()), 2),
        "missed_by_two_or_more_pct": round(100 * float((ob - said >= 2).mean()), 1),
        "held_by_season_pct": {s: pct(held[te.index.month.map(SEASON) == s]) for s in ("χειμώνας", "άνοιξη", "καλοκαίρι", "φθινόπωρο")},
        "always_same": {"upto_bft": const, "held": int((ob <= const).sum()), "held_pct": pct(ob <= const), "spare_bft": round(float((const - ob).mean()), 2)},
        "six_or_more": {"happened": int((ob >= 6).sum()), "said": int(strong.sum()), "both": int(((ob >= 6) & strong).sum())},
        "direction_within_45_pct": pct(te.turn[strong].dropna() <= 45), "direction_n": int(te.turn[strong].notna().sum()),
    }
    p = o[(o.variable == "precipitation_24_hour") & (o.t.dt.hour == 6)].groupby("t").value.max()
    p = p[p <= 300]
    out = {}
    for tag, extra in (("same", 0), ("one_day_older", 1)):
        rr = []
        for t1 in p.index:
            t2 = t1 + pd.Timedelta(days=1)
            if t2 in p.index:
                f = _forecast(F, "precipitation", t1 - pd.Timedelta(hours=23), t2 + pd.Timedelta(hours=1), extra)
                if f.isna().mean() <= 0.05:
                    rr.append((p[t1] + p[t2], f.sum()))
        r = pd.DataFrame(rr, columns=["obs", "fc"])
        r["cls"] = r.fc.map(R.rain_class)
        out[tag] = {"n": len(r), "rained_pct": pct(r.obs >= R.RAIN_MM[0]),
                    "by_class": {str(k): {"n": len(g), "rained": int((g.obs >= R.RAIN_MM[0]).sum()), "rained_pct": pct(g.obs >= R.RAIN_MM[0])} for k, g in r.groupby("cls")}}
    return {"cell": cell, "wind": wind, "rain": out}


# ── ΑΕΡΑΣ ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────

OM_NAME = {"pm2_5": "pm2_5", "pm10": "pm10", "no2": "nitrogen_dioxide", "o3": "ozone", "so2": "sulphur_dioxide", "dust": "dust"}
EEA_ID = {1: "so2", 5: "pm10", 7: "o3", 8: "no2", 6001: "pm2_5"}


def _stations(r: G.Region) -> dict[str, pd.DataFrame]:
    out: dict[str, list] = {}
    for p in sorted((folder(r) / "stations").glob("*.parquet")):
        s = next((s for s in r.cfg["air"]["stations"] if s in p.name), None)
        if s is None:                                                    # παλιό αρχείο σταθμού που έφυγε από τις ρυθμίσεις
            continue
        d = pd.read_parquet(p, columns=["Pollutant", "Start", "Value", "Validity", "AggType"])
        d = d[(d.Validity > 0) & (d.AggType == "hour") & (pd.to_datetime(d.Start) >= "2023-10-01")]
        if len(d):
            t = pd.to_datetime(d.Start) - pd.Timedelta(hours=1)          # το αρχείο του ΕΟΠ γράφει ώρες σε UTC+1
            out.setdefault(s, []).append(pd.DataFrame({"t": t, "p": d.Pollutant.map(EEA_ID), "v": d.Value.astype(float)}))
    res = {}
    for s, parts in out.items():
        x = pd.concat(parts)
        res[s] = x[(x.v > -5) & (x.v < 2000)].pivot_table(index="t", columns="p", values="v", aggfunc="last")
    return res


def _full_index(S: dict[str, pd.DataFrame], names: dict[str, str]) -> None:
    """
    Σταθμός που δεν μετρά όλα όσα θέλει ο δείκτης βγάζει πάντα καλύτερο αέρα από τον πραγματικό, και η σύγκριση δεν σημαίνει τίποτα. Ο ΕΟΠ
    δίνει πλήρη δείκτη μόνο με NO2, O3 και PM10 ή PM2.5 (airindex.eea.europa.eu· σε δρόμο αρκούν NO2 και PM, εδώ ισχύει το αυστηρότερο).
    """
    for s, name in names.items():
        has = {p for p in S.get(s, pd.DataFrame()) if S[s][p].notna().any()}
        lacks = [p for p in ("no2", "o3") if p not in has] + ([] if has & {"pm10", "pm2_5"} else ["pm10 ή pm2_5"])
        if lacks:
            raise SystemExit(f"✗ {s} {name}: δεν μετρά {', '.join(lacks)}, άρα δεν βγάζει πλήρη European AQI — βάλε στις ρυθμίσεις τον επόμενο πιο κοντινό σταθμό")


def _band(p: str, v: np.ndarray) -> np.ndarray:
    return np.searchsorted(R.EAQI[p], v, side="left")


def air(reg: G.Region) -> dict:
    M, S, names = open_meteo(reg, "air")[0].rename(columns={v: k for k, v in OM_NAME.items()}), _stations(reg), reg.cfg["air"]["stations"]
    _full_index(S, names)
    MB = {p: _band(p, M[p].values) for p in R.EAQI}
    band = pd.Series(np.max(list(MB.values()), axis=0), M.index)
    SB = {s: pd.DataFrame({p: np.where(d[p].notna(), _band(p, d[p].values), -1) for p in d}, index=d.index).max(axis=1)[d["no2"].notna()]
          for s, d in S.items()}
    rows = []
    for t in fetch_times("2023-10-02", str((M.index.max() - pd.Timedelta(days=4)).date())):
        end = end_of(t)
        z = slice(t, end - pd.Timedelta(minutes=1))
        m = M.loc[z]
        k, main = R.air_worst({p: list(m[p]) for p in R.EAQI}, list(range(len(m))))
        assert k == int(band.loc[z].max()), (t, k)                       # δύο ανεξάρτητοι υπολογισμοί της ίδιας ζώνης
        r = {"t": t, "k": k, "main": main}
        for s, b in SB.items():
            x = b.loc[z]
            if len(x) >= 0.75 * len(m):
                r[s] = int(x.max())
                pk = S[s].loc[x.index].max().dropna()
                r[s + "main"] = max(pk.index, key=lambda p: R.eaqi_index(p, pk[p]))
        rows.append(r)
    d = pd.DataFrame(rows).set_index("t")
    out: dict = {"windows": len(d), "from": str(d.index.min().date()), "to": str(d.index.max().date()),
                 "model_band_share_pct": {R.EAQI_EL[k]: pct(d.k == k) for k in sorted(d.k.unique())}, "stations": {}}
    for s, name in names.items():
        g = d.dropna(subset=[s])
        o, k = g[s].astype(int), g.k
        out["stations"][s] = {
            "name": name, "n": len(g), "same_pct": pct(o == k), "one_worse_pct": pct(o == k + 1), "two_or_more_worse_pct": pct(o >= k + 2),
            "better_pct": pct(o < k), "worse_pct": pct(o > k), "same_or_worse": int((o >= k).sum()), "same_or_worse_pct": pct(o >= k),
            "main_is_no2_when_model_says_pct": {p: {"n": int((g.main == p).sum()), "pct": pct(g[s + "main"][g.main == p] == "no2")} for p in sorted(g.main.unique())},
            "main_same_pct": pct(g[s + "main"] == g.main),
            "bad_or_worse_when_model_says_pct": {R.EAQI_EL[b]: {"n": int((k == b).sum()), "pct": pct(o[k == b] >= 3)} for b in sorted(k.unique())},
            "always_moderate_same_pct": pct(o == 2),
        }
    # σκόνη: ημέρες που ο κανόνας λέει «σκόνη», έναντι των PM10 στους σταθμούς που τα μετρούν. Κανένας τέτοιος σταθμός = δεν δοκιμάστηκε.
    out.update(dust=None, smoke=None)
    with_pm = [S[s].pm10.resample("D") for s in names if "pm10" in S[s]]
    if with_pm:
        day = M.resample("D").mean()
        dusty = (day.dust >= R.DUST_UGM3) & (day.dust / day.pm10 >= R.DUST_SHARE)
        pm = pd.concat([x.mean().where(x.count() >= 18) for x in with_pm], axis=1).median(axis=1).dropna()
        q = dusty.reindex(pm.index).fillna(False).astype(bool)
        out["dust"] = {"days": int(q.sum()), "of": len(pm), "station_pm10_median": round(float(pm[q].median())), "other_days_median": round(float(pm[~q].median())),
                       "over_45_pct": pct(pm[q] > 45), "other_days_over_45_pct": pct(pm[~q] > 45)}
        out["smoke"] = _smoke(reg, day.pm10, pm)
    out["real_forecasts"] = _cams_leads(reg, S, SB, M)
    return out


CAMS_NC = {"no2_conc": "no2", "o3_conc": "o3", "pm2p5_conc": "pm2_5", "pm10_conc": "pm10", "pmwf_conc": "smoke"}


def _archive_days(path: Path, r: G.Region):
    """
    (ημέρα βάσης, τιμές ανά 3 ώρες στο κελί μας) για κάθε παλιά πρόγνωση μέσα στο zip του ADS. Δύο μορφές, και τις δύο τις λέει το
    `FORECAST` του αρχείου: «20250101+[0H_93H]» = μία βάση, «20250701-20250930+[0H_21H]» = πολλές βάσεις στη σειρά, η καθεμία ως 24 h.
    """
    import xarray as xr
    with zipfile.ZipFile(path) as z:
        for n in sorted(x for x in z.namelist() if x.endswith(".nc")):
            with xr.open_dataset(io.BytesIO(z.read(n)), engine="scipy", decode_times=False) as ds:
                m = re.search(r"(\d{8})(?:-(\d{8}))?\+\[0H_(\d+)H\]", ds.attrs["FORECAST"])
                if not m or (m[2] and int(m[3]) >= 24):
                    raise SystemExit(f"✗ {path.name}/{n}: άγνωστη δομή, {ds.attrs['FORECAST']}")
                px = ds.sel(latitude=r.point[0], longitude=r.point[1], method="nearest").squeeze()
                d = pd.DataFrame({k: px[nc].values.astype(float) for nc, k in CAMS_NC.items() if nc in px},
                                 index=pd.Timestamp(m[1]) + pd.to_timedelta(px.time.values.astype(float), "h"))
                yield from d.groupby(d.index.normalize()) if m[2] else [(pd.Timestamp(m[1]), d)]


def _smoke(r: G.Region, pm10: pd.Series, stations: pd.Series) -> dict | None:
    """Ο καπνός πυρκαγιάς με τον κανόνα της σκόνης, σε ένα ολόκληρο καλοκαίρι. Λίγες ή μηδέν ημέρες = δεν δοκιμάζεται, άρα δεν λέγεται."""
    files = sorted((folder(r) / "cams").glob("smoke_*.zip"))
    if not files:
        return None
    s = pd.Series({base: float(d.smoke.mean()) for f in files for base, d in _archive_days(f, r)})
    share = s / pm10.reindex(s.index)
    q = (s >= R.DUST_UGM3) & (share >= R.DUST_SHARE)
    o = stations.reindex(s.index)
    return {"from": str(s.index.min().date()), "to": str(s.index.max().date()), "of": len(s), "max_ugm3": round(float(s.max()), 1),
            "days": int(q.sum()), "over_5_ugm3": int((s >= 5).sum()), "max_share_pct": pct([share.max()]),
            "station_pm10_median": round(float(o[q].median())) if q.any() else None, "other_days_median": round(float(o[~q].median()))}


def _cams_leads(reg: G.Region, S: dict[str, pd.DataFrame], SB: dict[str, pd.Series], M: pd.DataFrame) -> dict | None:
    """
    Η μεγάλη δοκιμή χρησιμοποιεί την πρώτη ημέρα κάθε πρόγνωσης, γιατί μόνο αυτή υπάρχει για τρία χρόνια. Στην παραγωγή όμως το παράθυρο
    φτάνει την τρίτη. Εδώ: ΠΡΑΓΜΑΤΙΚΕΣ προγνώσεις τεσσάρων μηνών, διαβασμένες στις 12 UTC της ημέρας τους, με το παράθυρο της παραγωγής.
    """
    files = sorted((folder(reg) / "cams").glob("leads_*.zip"))
    if not files:
        return None
    P, rows = ["no2", "o3", "pm2_5", "pm10"], []
    for f in files:
        for base, d in _archive_days(f, reg):
            t = base + pd.Timedelta(hours=12)
            z = slice(t, end_of(t) - pd.Timedelta(minutes=1))
            x = d.loc[z]
            y = M[P].reindex(x.index)
            r = {"t": t, "real": max(_band(p, x[p].values).max() for p in P), "first_day": max(_band(p, y[p].values).max() for p in P)}
            for s, b in SB.items():
                o = b.loc[z]
                if len(o) >= 0.75 * (end_of(t) - t).total_seconds() / 3600:
                    r[s] = int(o.max())
            rows.append(r)
    d = pd.DataFrame(rows).set_index("t")
    out = {"months": [f.stem.split("_")[1] for f in files], "n": len(d), "same_band_as_first_day_pct": pct(d.real == d.first_day), "stations": {}}
    for s in reg.cfg["air"]["stations"]:
        if s in d:
            g = d.dropna(subset=[s])
            out["stations"][s] = {"n": len(g), **{f"{k}_{n}": pct(v) for k in ("real", "first_day")
                                                  for n, v in (("same_pct", g[s] == g[k]), ("same_or_worse_pct", g[s] >= g[k]))}}
    return out


# ── ΚΥΜΑ ────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def _git_versions(path: str) -> list[dict]:
    log = subprocess.run(["git", "-C", str(ROOT), "log", "--format=%H", "--", path], capture_output=True, text=True, check=True).stdout.split()
    raw = subprocess.run(["git", "-C", str(ROOT), "cat-file", "--batch"], input="".join(f"{c}:{path}\n" for c in log).encode(),
                         capture_output=True, check=True).stdout
    out, i = [], 0
    for _ in log:
        e = raw.index(b"\n", i)
        head = raw[i:e].split()
        if head[-1] == b"missing":
            i = e + 1
            continue
        n = int(head[2])
        out.append(json.loads(raw[e + 1:e + 1 + n]))
        i = e + n + 2
    return out


def wave(reg: G.Region) -> dict:
    import xarray as xr
    area, mine = reg.cfg["wave"]["area"], reg.derived / "waves_copernicus.json"
    with xr.open_dataset(folder(reg) / "waves/outer_gulf.nc") as ds:
        v, la, lo = ds.VHM0.values, ds.latitude.values, ds.longitude.values
        cells = [(i, j) for i in range(len(la)) for j in range(len(lo)) if G.in_area(float(la[i]), float(lo[j]), area) and np.isfinite(v[:, i, j]).any()]
        A = pd.Series(np.nanmax(np.stack([v[:, i, j] for i, j in cells], axis=1), axis=1), pd.to_datetime(ds.time.values))
    from shapely.geometry import box
    (_land, water), h = _coast(reg), WAVE_CELL_DEG / 2
    other = sum(not water.intersects(box(lo[j] - h, la[i] - h, lo[j] + h, la[i] + h)) for i, j in cells)
    place = {"cells": len(cells), "cells_in_other_water": other, "ok": other == 0}
    top = pd.Series({t: A.loc[t:end_of(t) - pd.Timedelta(minutes=1)].max() for t in fetch_times(str(A.index[0].date()), str((A.index[-1] - pd.Timedelta(days=3)).date()))})
    rows, seen = [], set()
    for j in _git_versions(str(mine.relative_to(ROOT))):
        at = j["_meta"]["fetched_at"]
        if at in seen:
            continue
        seen.add(at)
        t0, tm = pd.Timestamp(at).tz_localize(None), pd.to_datetime([x.replace("Z", "") for x in j["times"]])
        k = (tm >= t0) & (tm <= t0 + pd.Timedelta(hours=24)) & (tm <= A.index[-1])
        if k.sum() < 18:
            continue
        f = np.nanmax(np.array([c["VHM0"] for c in j["cells"] if G.in_area(c["lat"], c["lon"], area)], float)[:, k])
        before = A[(A.index < t0) & (A.index >= t0 - pd.Timedelta(hours=24))].max()
        rows.append((t0, f, A.reindex(tm[k]).max(), before))
    d = pd.DataFrame(rows, columns=["t", "fc", "an", "before"])
    up, keep, high = d.fc.map(R.wave_upper), d.before.map(R.wave_upper), round(float(top.quantile(0.9)), 2)
    out = {"place": place, "forecasts_24h": None if d.empty else {"n": len(d), "from": str(d.t.min().date()), "to": str(d.t.max().date()), "mae_m": round(float((d.fc - d.an).abs().mean()), 2),
                             "bias_m": round(float((d.fc - d.an).mean()), 2), "held": int((d.an <= up).sum()), "held_pct": pct(d.an <= up), "spare_m": round(float((up - d.an).mean()), 2),
                             "same_as_yesterday": {"held_pct": pct(d.an <= keep), "spare_m": round(float((keep - d.an).mean()), 2)}},
           "windows": {"n": len(top), "from": str(A.index[0].date()), "to": str(A.index[-1].date()), "median_m": round(float(top.median()), 2),
                       "p90_m": high, "over_high_pct": pct(top >= high)}}
    if reg.slug != G.HOME:
        return out
    with xr.open_dataset(folder(reg) / "waves/athos_reanalysis.nc") as ds, xr.open_dataset(ROOT / "data/external/copernicus/insitu/MO_TS_MO_ATHOS.nc") as b:
        m = pd.Series(np.nanmean(ds.VHM0.values, axis=(1, 2)), pd.to_datetime(ds.time.values))
        h = np.where(b.VHM0_QC.values == 1, b.VHM0.values, np.nan)
        o = pd.Series(np.nanmax(h, axis=1) if h.ndim == 2 else h, pd.to_datetime(b.TIME.values).round("h")).dropna()
    x = pd.concat([o[~o.index.duplicated()].rename("o"), m.rename("m")], axis=1).dropna()
    e = x.m - x.o
    out["athos_buoy"] = {"hours": len(x), "from": str(x.index[0].date()), "to": str(x.index[-1].date()), "bias_m": round(float(e.mean()), 2),
                         "rmse_m": round(float(np.sqrt((e ** 2).mean())), 2), "r": round(float(x.corr().iloc[0, 1]), 2)}
    return out


# ── ΘΑΛΑΣΣΑ ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def _sea_place(reg: G.Region) -> dict:
    from shapely.geometry import LineString
    px, (land, _water), (lat, lon) = reg.cfg["sea"]["pixel"], _coast(reg), reg.point
    line = LineString([(lon, lat), (px["lon"], px["lat"])])
    km = float(SH._km(px["lat"], px["lon"], reg.point))
    over = km * line.intersection(land).length / line.length
    return {"km": round(km, 2), "over_land_km": round(over, 2), "ok": km <= SEA_NEAR_KM and over <= SEA_LAND_KM}


def sea(reg: G.Region) -> dict:
    rows = SH.load(reg.derived / "sea_daily.csv")
    l4 = {d: v["l4_c"] for d, v in rows.items() if v["l4_c"] is not None}
    l3 = {d: v["l3_c"] for d, v in rows.items() if v["l3_c"] is not None}
    clear = sorted(l3)
    res, side = {}, {}
    j = 0
    for d in sorted(l4):
        if d.year < 2008 + R.SEA_MIN_YEARS:
            continue
        r = R.sea_verdict(l4, l3, d)
        res[d] = r["verdict"]
        a = r.get("l4") or R.sea_compare(l4, d, 0, 2008)
        b = r.get("l3")
        side[d] = (a["side"] if a else None, b["side"] if b else None)
    days, both = sorted(res), [d for d, (a, b) in side.items() if a is not None and b is not None]
    spoke = [d for d in days if res[d] != "silent"]
    gap_back = [d for d in both if d in l3 and (j := clear.index(d)) and (d - clear[j - 1]).days > R.SEA_MAX_AGE_D]
    same_next = [res[a] == res[b] for a, b in zip(spoke, spoke[1:]) if (b - a).days == 1]
    winter = [l4[d] - l3[d] for d in days if d.month in (12, 1, 2) and d in l3]
    out = {"place": _sea_place(reg), "winter_l4_minus_l3_c": round(float(np.median(winter)), 1), "winter_n": len(winter),
           "days": len(days), "from": str(days[0]), "to": str(days[-1]), "spoke_pct": pct([res[d] != "silent" for d in days]),
           "spoke_by_month_pct": {str(m): pct([res[d] != "silent" for d in days if d.month == m]) for m in range(1, 13)},
           "verdict_pct": {k: pct([res[d] == k for d in spoke]) for k in ("cold", "usual", "unclear", "warm")},
           "compared": len(both), "same_side_pct": pct([side[d][0] == side[d][1] for d in both]), "opposite": int(sum(side[d][0] * side[d][1] < 0 for d in both)),
           "after_cloudy_gap": {"n": len(gap_back), "same_side_pct": pct([side[d][0] == side[d][1] for d in gap_back])},
           "changes_next_day_pct": 100 - pct(same_next)}
    if reg.cfg["sea"].get("in_situ") != "ekby":
        return out
    m, st = pd.read_csv(ROOT / "data/curated/ekby_measurements.csv", low_memory=False), pd.read_csv(ROOT / "data/curated/ekby_stations.csv")
    m = m[(m.parameter == "temp_c") & m.dup_of.isna() & (m.date_precision == "day")].assign(depth=lambda x: pd.to_numeric(x.depth_m, errors="coerce"))
    near = set(st[st.km_from_site <= R_KM].station)
    c = m[(m.depth <= 1.5) & m.station.isin(near)].groupby("date").value.mean()
    pairs = [(dt.date.fromisoformat(d), v) for d, v in c.items() if 4 < v < 33]
    win = [(l4.get(d), l3.get(d), v) for d, v in pairs if d.month in (12, 1, 2)]
    out["ekby"] = {"days": len(pairs), "radius_km": R_KM,
                   "winter_l4_minus_water_c": round(float(np.median([a - v for a, _, v in win if a is not None])), 1) if win else None,
                   "winter_l3_minus_water_c": round(float(np.median([b - v for _, b, v in win if b is not None])), 1) if any(b is not None for _, b, _ in win) else None,
                   "winter_days": len(win), "winter_clear_days": sum(b is not None for _, b, _ in win)}
    return out


R_KM = 8.0
PARTS = dict(sea=sea, weather=weather, air=air, wave=wave)


def main() -> int:
    ap = argparse.ArgumentParser(description="Δοκιμή των συμπερασμάτων στο ιστορικό")
    ap.add_argument("parts", nargs="*", choices=[*PARTS, []], default=[])
    ap.add_argument("--region", **G.ARG)
    a = ap.parse_args()
    reg = G.load(a.region)
    names = a.parts or [t for t in PARTS if t in reg.topics]
    if len(names) == 1:
        res = {names[0]: PARTS[names[0]](reg)}
    else:
        with ProcessPoolExecutor(3) as ex:
            res = dict(zip(names, ex.map(_run, names, [reg.slug] * len(names))))
    text = json.dumps(res, ensure_ascii=False, indent=1)
    print(text)
    if a.parts:
        return 0
    doc = {"_meta": {"generator": "tools/conclusions/backtest.py", "rules": "tools/conclusions/rules.py", "region": reg.slug,
                     "generated_on": dt.datetime.now(dt.timezone.utc).date().isoformat(), "weather_model": WEATHER_MODEL,
                     "note": "Τα παράθυρα επικαλύπτονται: οι περιπτώσεις δεν είναι ανεξάρτητες.",
                     "need_held_pct": R.PROOF_HELD, "unproven": R.all_unproven(res)}, **res}
    out = reg.derived / "conclusions_backtest.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"→ {out.relative_to(ROOT)}", file=sys.stderr)
    for t, why in doc["_meta"]["unproven"].items():
        print(f"{t}: " + (f"ΣΩΠΑΙΝΕΙ — {why}" if why else "μιλά"), file=sys.stderr)
    return 0


def _run(name: str, slug: str) -> dict:
    return PARTS[name](G.load(slug))


if __name__ == "__main__":
    sys.exit(main())
