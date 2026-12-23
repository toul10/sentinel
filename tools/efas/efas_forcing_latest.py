#!/usr/bin/env python3
"""
EFAS — Η ΤΕΛΕΥΤΑΙΑ ΔΙΑΘΕΣΙΜΗ ΥΔΡΟΛΟΓΙΚΗ ΦΟΡΤΙΣΗ ΤΟΥ ΑΞΙΟΥ (docs/24 §2.110).

ΤΙ ΕΙΝΑΙ. Για κάθε ΠΛΗΡΗ ημέρα του παραθύρου: είναι ο ημερήσιος μέσος του EFAS στο κελί εκβολής του Αξιού ≥ του p90 των
ημερήσιων μέσων του ΙΔΙΟΥ κελιού 1992–2025; Δυαδικό και σχετικό ως προς το αρχείο του ίδιου του μοντέλου — η μόνη χρήση
που αφήνει η επικύρωση (docs/24 §2.103: «κάθε χρήση σχετική»· γεγονότα με quantile
matching, σύγκριση `>=` όπως στο `validate_gevgelija.event_skill`).

ΤΙ ΔΕΝ ΕΙΝΑΙ — και γιατί:
  • παροχή σε m³/s: το μέγεθος απέτυχε (bias +70,9 · RMSE 176,4 m³/s, docs/24 §2.103). Κανένα m³/s δεν γράφεται
    στο αρχείο, ούτε το κατώφλι: όποιος το διάβαζε εκεί θα το έπαιρνε για μέτρηση.
  • εποχή: ο κύκλος του EFAS είναι λάθος (κορυφή Δεκέμβριο, η μέτρηση Μάρτιο). Γι' αυτό η μηνιαία κατανομή των ημερών
    πάνω από τη βάση γράφεται στο artefact — να φαίνεται, όχι να κρύβεται.
  • ανωμαλία ημέρας-του-έτους: η κατασκευή `doy_percentile_anomaly` είναι ακριβώς αυτή που απέτυχε τη φραγή εποχής του
    V2 (STILL INADEQUATE). Δεν χρησιμοποιείται.
  • φορτίο θρεπτικών, θολότητα ή απόκριση του κόλπου: River Response BLOCKED.
  • προειδοποίηση πλημμύρας: οι όροι CEMS-FLOODS το αποκλείουν ρητά.

ΠΑΓΩΜΕΝΑ, ΜΟΝΟ ΑΝΑΓΝΩΣΗ. Η βάση είναι το `data/derived/river_response_v2/efas_daily.csv` — η σειρά που έφτιαξε το
`rr_v2_series.py` από τα ετήσια αρχεία. Το sha256 του ελέγχεται έναντι του `series_manifest.json` ΠΡΙΝ διαβαστεί·
αν διαφέρει, το script σταματά. Ούτε αυτό ούτε τα ετήσια `efas_v5_discharge6h_*.nc` γράφονται ποτέ από εδώ: τα
επικαλείται η παγωμένη φραγή του V2 (`rr_v2_gate.verify_inputs`).

ΠΑΡΑΘΥΡΟ. `data/external/efas/recent/efas_v5_recentwindow_*.nc` (`fetch_efas.py --recent`). Ίδια συνάθροιση με τη βάση
(`rr_v2_series.efas_daily_frame`: η τιμή στο T καλύπτει (T−6h, T] → ημέρα του T−1s· ημέρα ΜΟΝΟ με τα 4 παράθυρα).
Σε ΚΑΘΕ τρέξιμο οι κοινές ημέρες παραθύρου και βάσης πρέπει να ταυτίζονται — αυτό πιάνει μετατόπιση ημέρας, άλλο κελί
ή αναθεώρηση του EFAS.

ΚΕΛΙΑ. Εκβολή = `cells.ax` του manifest (κανόνας V1, μέγιστη λεκάνη)· αυτό δημοσιεύεται. Κορμός της επικύρωσης =
`cells.ge` (1,0 km από τον σταθμό MK63090, ~74 km ανάντη)· υπολογίζεται ως έλεγχος μεταφοράς: η επικύρωση έγινε
ΕΚΕΙ, όχι στην εκβολή.

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/efas/efas_forcing_latest.py
ΕΞΟΔΟΙ: 0 εντάξει · 3 λείπει το παράθυρο · 4 η διασταύρωση απέτυχε · 5 η παγωμένη βάση άλλαξε.
Σε κάθε αποτυχία το προηγούμενο JSON μένει ανέγγιχτο.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "efas"))
from rr_v2_series import efas_daily_frame  # noqa: E402  — η ΙΔΙΑ συνάρτηση που έφτιαξε τη βάση

FROZEN_DIR = ROOT / "data" / "derived" / "river_response_v2"
FROZEN = FROZEN_DIR / "efas_daily.csv"
MANIFEST = FROZEN_DIR / "series_manifest.json"
RECENT_DIR = ROOT / "data" / "external" / "efas" / "recent"
RECENT_GLOB = "efas_v5_recentwindow_*.nc"
OUT = ROOT / "data" / "derived" / "efas_forcing_latest.json"

BASELINE_YEARS = (1992, 2025)     # πλήρη έτη· το 2026 είναι μερικό και θα μετακινούσε το κατώφλι
QUANTILE = 0.90                   # quantile matching της επικύρωσης (np.percentile 90, γραμμική παρεμβολή)
MIN_OVERLAP_DAYS = 7
TOLERANCE_M3S = 1e-5              # το CSV γράφτηκε με %.6f
WINDOW_DAYS = 45
CELLS = ("ax", "ge")              # εκβολή Αξιού · κορμός της επικύρωσης

DATASET = "efas-historical"
DATASET_TITLE = "River discharge and related historical data from the European Flood Awareness System"
SYSTEM_VERSION = "version_5_0"
VARIABLE = "river_discharge_in_the_last_6_hours"
DOI = "10.24381/cds.e3458969"
LICENCE = "CEMS-FLOODS datasets licence"
LICENCE_URL = ("https://object-store.os-api.cci2.ecmwf.int:443/cci2-prod-catalogue/licences/cems-floods/"
               "cems-floods_428a6e1019ec50b3dad9c37a90d630fab139059933a939dd5df620bfcb420cc3.pdf")


class MissingWindow(RuntimeError):
    pass


class CrossCheckFailed(RuntimeError):
    pass


class FrozenChanged(RuntimeError):
    pass


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def frozen_baseline(frozen: Path = FROZEN, manifest: Path = MANIFEST) -> tuple[pd.DataFrame, dict]:
    """Η παγωμένη σειρά — ΜΟΝΟ αν το sha256 της είναι αυτό που κατέγραψε το manifest."""
    man = json.loads(manifest.read_text())
    want = man.get("outputs", {}).get(frozen.name)
    got = sha256(frozen)
    if not want or got != want:
        raise FrozenChanged(f"{frozen.name}: sha256 {got[:12]}… ≠ manifest {str(want)[:12]}…")
    fz = pd.read_csv(frozen, parse_dates=["date"]).set_index("date")
    return fz, man


def thresholds(fz: pd.DataFrame) -> tuple[dict[str, float], pd.DataFrame]:
    y0, y1 = BASELINE_YEARS
    base = fz[(fz.index.year >= y0) & (fz.index.year <= y1)][list(CELLS)].dropna()
    return {c: float(np.percentile(base[c].to_numpy(), QUANTILE * 100)) for c in CELLS}, base


def exceedance(base: pd.DataFrame, thr: dict[str, float]) -> dict:
    """Πόσες ημέρες της βάσης είναι ≥ του κατωφλιού, ανά μήνα — η εποχή του EFAS, ορατή — και πόσο συμφωνούν τα κελιά."""
    em, et = base["ax"] >= thr["ax"], base["ge"] >= thr["ge"]
    months = [int(em[base.index.month == m].sum()) for m in range(1, 13)]
    both = int((em & et).sum())
    return dict(
        mouth_days=int(em.sum()), months=months,
        month_share=[round(n / max(int(em.sum()), 1), 4) for n in months],
        transfer=dict(both=both, mouth_only=int((em & ~et).sum()), trunk_only=int((~em & et).sum()),
                      trunk_given_mouth=round(both / max(int(em.sum()), 1), 4),
                      same_state=round(float((em == et).mean()), 4)),
    )


def window_daily(files: list[Path], cells: dict[str, tuple[float, float]]) -> tuple[pd.DataFrame, str]:
    """Ημερήσιοι μέσοι του παραθύρου στα κελιά — ΜΟΝΟ πλήρεις ημέρες — και το τελευταίο 6ωρο που παραδόθηκε."""
    if not files:
        raise MissingWindow(f"κανένα {RECENT_GLOB} στο {RECENT_DIR} — τρέξε fetch_efas.py --recent 45")
    parts, last = [], None
    for f in files:
        with xr.open_dataset(f) as ds:
            parts.append(daily_cells(ds, cells))
            t = pd.Timestamp(ds["valid_time"].values.max())
            last = t if last is None or t > last else last
    q = pd.concat(parts).sort_index()
    if q.index.duplicated().any():
        raise CrossCheckFailed("διπλή ημέρα ανάμεσα στα αρχεία του παραθύρου")
    return q.dropna(), last.strftime("%Y-%m-%dT%H:%M:%SZ")


def daily_cells(ds: xr.Dataset, cells: dict[str, tuple[float, float]]) -> pd.DataFrame:
    if ds["dis06"].attrs.get("units") not in ("m**3 s**-1", "m3 s-1"):
        raise CrossCheckFailed(f"dis06: μονάδα «{ds['dis06'].attrs.get('units')}»")
    vals = {}
    for k, (la, lo) in cells.items():
        da = ds["dis06"].sel(latitude=la, longitude=lo, method="nearest")
        if abs(float(da.latitude) - la) > 1e-3 or abs(float(da.longitude) - lo) > 1e-3:
            raise CrossCheckFailed(f"κελί {k} εκτός πλέγματος του παραθύρου")
        vals[k] = da.values
    return efas_daily_frame(ds["valid_time"].values, vals)


def crosscheck(win: pd.DataFrame, fz: pd.DataFrame) -> dict:
    j = win.join(fz[list(CELLS)], rsuffix="_fz", how="inner").dropna()
    if len(j) < MIN_OVERLAP_DAYS:
        raise CrossCheckFailed(f"μόνο {len(j)} κοινές πλήρεις ημέρες με τη βάση (< {MIN_OVERLAP_DAYS})")
    diff = max(float((j[c] - j[f"{c}_fz"]).abs().max()) for c in CELLS)
    if diff > TOLERANCE_M3S:
        raise CrossCheckFailed(f"οι κοινές ημέρες διαφέρουν έως {diff:.3g} m³/s — άλλη συνάθροιση, κελί ή αναθεώρηση")
    return dict(overlap_days=len(j), first=str(j.index[0].date()), last=str(j.index[-1].date()),
                max_abs_diff_m3s=diff, tolerance_m3s=TOLERANCE_M3S)


def day_states(win: pd.DataFrame, thr: dict[str, float]) -> list[dict]:
    return [dict(date=str(d.date()), mouth_elevated=bool(r["ax"] >= thr["ax"]), trunk_elevated=bool(r["ge"] >= thr["ge"]))
            for d, r in win.iterrows()]


def runs(days: list[dict]) -> list[dict]:
    """Συνεχόμενες ημέρες εκβολής ≥ κατωφλιού. Κενή ημέρα στο ημερολόγιο διακόπτει τη σειρά."""
    out: list[dict] = []
    prev = None
    for d in days:
        day = dt.date.fromisoformat(d["date"])
        if d["mouth_elevated"]:
            if out and prev is not None and out[-1]["end"] == str(prev) and day - prev == dt.timedelta(days=1):
                out[-1]["end"], out[-1]["days"] = d["date"], out[-1]["days"] + 1
            else:
                out.append(dict(start=d["date"], end=d["date"], days=1))
        prev = day
    return out


def build(fz: pd.DataFrame, man: dict, files: list[Path], now: dt.datetime) -> dict:
    cells = {k: (man["cells"][k]["lat"], man["cells"][k]["lon"]) for k in CELLS}
    thr, base = thresholds(fz)
    win, last_valid = window_daily(files, cells)
    xc = crosscheck(win, fz)
    first_keep = win.index[-1] - pd.Timedelta(days=WINDOW_DAYS - 1) if len(win) else None
    shown = win[win.index >= first_keep] if len(win) else win
    days = day_states(shown, thr)
    latest = days[-1] if days else None
    fetched = max(dt.datetime.fromtimestamp(f.stat().st_mtime, dt.timezone.utc) for f in files)
    return {"_meta": dict(
        dataset=DATASET, dataset_title=DATASET_TITLE, system_version=SYSTEM_VERSION, variable=VARIABLE,
        short_name="dis06", units="m3 s-1", doi=DOI, doi_url=f"https://doi.org/{DOI}",
        licence=LICENCE, licence_url=LICENCE_URL,
        attribution=f"Contains modified Copernicus Emergency Management Service information {now.year}",
        disclaimer="CEMS-FLOODS: information purposes only — not a flood warning; only national/regional institutions issue warnings",
        label="LATEST AVAILABLE EFAS FORCING",
        classification="DYNAMIC HYDROLOGICAL FORCING / ANOMALY FEATURE — not calibrated discharge, not nutrient load, not river response",
        timestamp_semantics="dis06 στο T = μέσος (T−6h, T] · ημέρα = μέσος των 4 παραθύρων με λήξη 06/12/18 της ημέρας και 00 της επόμενης (UTC) · μόνο πλήρεις ημέρες",
        latency=dict(documented="«available from 1992-01-01 up until near-real time, with a delay of 6 days» (EWDS, περιγραφή efas-historical)",
                     measured=f"τελευταίο 6ωρο {last_valid} σε λήψη {fetched.strftime('%Y-%m-%dT%H:%MZ')}"),
        fetched_at=fetched.strftime("%Y-%m-%dT%H:%M:%SZ"), generated_at=now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        cells=dict(mouth=dict(man["cells"]["ax"], role="published"),
                   trunk=dict(man["cells"]["ge"], role="validation locus — έλεγχος μεταφοράς, όχι δημοσίευση",
                              station=man["cells"].get("gevgelija_station"))),
        baseline=dict(source=str(FROZEN.relative_to(ROOT)), sha256=sha256(FROZEN),
                      verified_against=str(MANIFEST.relative_to(ROOT)), first_day=str(base.index[0].date()),
                      last_day=str(base.index[-1].date()), n_days=len(base), quantile=QUANTILE, comparator=">=",
                      **exceedance(base, thr)),
        window=dict(files=[dict(path=str(f.relative_to(ROOT)), sha256=sha256(f), bytes=f.stat().st_size) for f in files],
                    first_complete_day=days[0]["date"] if days else None,
                    last_complete_day=latest["date"] if latest else None,
                    last_valid_time=last_valid, days=days, mouth_runs=runs(days)),
        crosscheck=xc,
        latest=(dict(day=latest["date"], state="ELEVATED" if latest["mouth_elevated"] else "NOT_ELEVATED",
                     trunk_state="ELEVATED" if latest["trunk_elevated"] else "NOT_ELEVATED",
                     cells_agree=latest["mouth_elevated"] == latest["trunk_elevated"]) if latest else None),
        not_measuring="μοντέλο, όχι μέτρηση· καμία παροχή· τίποτα για το νερό του κόλπου",
    )}


def main(out: Path = OUT, recent_dir: Path = RECENT_DIR) -> int:
    try:
        fz, man = frozen_baseline()
        files = sorted(recent_dir.glob(RECENT_GLOB))
        art = build(fz, man, files, dt.datetime.now(dt.timezone.utc))
    except MissingWindow as e:
        print(f"✗ {e} — το προηγούμενο JSON μένει")
        return 3
    except CrossCheckFailed as e:
        print(f"✗ διασταύρωση: {e} — το προηγούμενο JSON μένει")
        return 4
    except FrozenChanged as e:
        print(f"✗ παγωμένη βάση: {e} — ΣΤΑΣΗ, το προηγούμενο JSON μένει")
        return 5
    tmp = out.with_name(out.stem + ".part.json")
    tmp.write_text(json.dumps(art, ensure_ascii=False, indent=1) + "\n")
    tmp.replace(out)
    m = art["_meta"]
    lt = m["latest"]
    print(f"✓ {out.relative_to(ROOT)} · τελευταία πλήρης ημέρα {lt and lt['day']} · {lt and lt['state']} "
          f"(κορμός {lt and lt['trunk_state']}) · διασταύρωση {m['crosscheck']['overlap_days']} ημέρες")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
