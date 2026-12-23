#!/usr/bin/env python3
"""
ΗΜΕΡΗΣΙΑ ΘΕΡΜΟΚΡΑΣΙΑ ΕΠΙΦΑΝΕΙΑΣ ΓΙΑ ΤΟ ΣΥΜΠΕΡΑΣΜΑ ΤΗΣ ΘΑΛΑΣΣΑΣ (D-62) → `sea_daily.csv` στον φάκελο της περιοχής, από το 2008.

ΓΙΑΤΙ ΔΕΥΤΕΡΟ ΑΡΧΕΙΟ ΔΙΠΛΑ ΣΤΟ `sst_target_history.csv`. Εκείνο κρατά το κοντινότερο καθαρό pixel, που με σύννεφα φτάνει ως τα
42 km (D-61): στόχος για το shadow μοντέλο, όχι «ίδιο σημείο». Εδώ το σημείο μένει σταθερό:
  l4_c       ανάλυση χωρίς κενά (L4), στο θαλάσσιο pixel της περιοχής (`sea.pixel`, 0,4 km από τη Νέα Παραλία)
  l3_c       μέσος των ΚΑΘΑΡΩΝ pixel (quality 5) του L3S ως 5 km — κενό όταν έχει σύννεφα
  l3_pixels  πόσα καθαρά pixel

Τα δύο ΔΕΝ ανακατεύονται ποτέ: στον Θερμαϊκό, τον χειμώνα το L4 βγαίνει 1–1,5 °C πιο ζεστό. Ο κανόνας συγκρίνει το καθένα με το δικό του παρελθόν.

ΧΡΗΣΗ:  python tools/conclusions/sea_history.py            # οι τελευταίες 10 κλειστές ημέρες, από τα `recent/recent.nc`
        python tools/conclusions/sea_history.py --rebuild  # όλα, από τα πλήρη τοπικά NetCDF — έτσι ξεκινά κάθε νέα περιοχή
        … --region <slug>                                  # άλλη περιοχή (προεπιλογή: thermaikos)
ΕΞΟΔΟΙ: 0 εντάξει · 3 λείπει αρχείο ή ημέρα · 4 τιμές που δεν στέκουν. Σε αποτυχία το CSV δεν αλλάζει.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import regions as G  # noqa: E402

L4, L3 = "sst-med-l4-nrt", "sst-med-l3s-nrt"
RADIUS_KM, QUALITY = 5.0, 5
REVISE_DAYS = 10                              # οι νεότερες ημέρες ξαναδιαβάζονται: το L3S συμπληρώνεται όσο έρχονται λήψεις
FIELDS = ["date", "l4_c", "l3_c", "l3_pixels"]
SANE = (4.0, 32.0)


class Bad(Exception):
    pass


def _km(lat, lon, ref: tuple[float, float]):
    import numpy as np
    return np.hypot((lat - ref[0]) * 111.2, (lon - ref[1]) * 111.2 * np.cos(np.radians(ref[0])))


def _days(ds) -> list[dt.date]:
    return [dt.date.fromisoformat(str(t)[:10]) for t in ds["time"].values]


def _celsius(a):
    import numpy as np
    return np.where(a > 200, a - 273.15, a)


def read(l4_path: Path, l3_path: Path, region: G.Region) -> dict[dt.date, dict]:
    import numpy as np
    import xarray as xr
    for p in (l4_path, l3_path):
        if not p.exists():
            raise FileNotFoundError(p)
    out: dict[dt.date, dict] = {}
    lat, lon = region.cfg["sea"]["pixel"]["lat"], region.cfg["sea"]["pixel"]["lon"]
    with xr.open_dataset(l4_path) as ds:
        px = ds["analysed_sst"].sel(latitude=lat, longitude=lon, method="nearest")
        if abs(float(px.latitude) - lat) > 0.002 or abs(float(px.longitude) - lon) > 0.002:
            raise Bad(f"το πλέγμα L4 άλλαξε: κοντινότερο pixel {float(px.latitude):.4f}/{float(px.longitude):.4f}")
        for d, v in zip(_days(ds), _celsius(px.values.astype(float))):
            out.setdefault(d, {})["l4_c"] = float(v) if np.isfinite(v) else None
        closed_l4 = dt.datetime.fromtimestamp(l4_path.stat().st_mtime, dt.timezone.utc).date()
    with xr.open_dataset(l3_path) as ds:
        la, lo = np.meshgrid(ds["latitude"].values, ds["longitude"].values, indexing="ij")
        near = _km(la, lo, region.point) <= RADIUS_KM
        t = _celsius(ds["sea_surface_temperature"].values[:, near].astype(float))
        t = np.where(ds["quality_level"].values[:, near] == QUALITY, t, np.nan)
        for d, row in zip(_days(ds), t):
            n = int(np.isfinite(row).sum())
            out.setdefault(d, {}).update(l3_c=float(np.nanmean(row)) if n else None, l3_pixels=n)
        closed_l3 = dt.datetime.fromtimestamp(l3_path.stat().st_mtime, dt.timezone.utc).date()
    closed = min(closed_l4, closed_l3)
    for d, v in out.items():
        for k in ("l4_c", "l3_c"):
            if v.get(k) is not None and not SANE[0] <= v[k] <= SANE[1]:
                raise Bad(f"{d}: {k} = {v[k]:.2f} °C, εκτός {SANE}")
    return {d: v for d, v in out.items() if d < closed}      # η ημέρα της λήψης δεν έχει κλείσει


def load(path: Path) -> dict[dt.date, dict]:
    with path.open(encoding="utf-8") as f:
        rd = csv.DictReader(f)
        if rd.fieldnames != FIELDS:            # αλλιώς ένα χαλασμένο αρχείο θα περνούσε για «δεν ήρθαν στοιχεία»
            raise Bad(f"{path.name}: στήλες {rd.fieldnames}")
        return {dt.date.fromisoformat(r["date"]): {"l4_c": float(r["l4_c"]) if r["l4_c"] else None,
                                                   "l3_c": float(r["l3_c"]) if r["l3_c"] else None,
                                                   "l3_pixels": int(r["l3_pixels"] or 0)} for r in rd}


def merge(old: dict[dt.date, dict], new: dict[dt.date, dict]) -> dict[dt.date, dict]:
    """Οι παλιές ημέρες δεν ξαναγράφονται ποτέ· οι τελευταίες REVISE_DAYS ναι. Κενό ανάμεσα στο αρχείο και στα νέα = σφάλμα."""
    last = max(old)
    if min(new) > last + dt.timedelta(days=1):
        raise Bad(f"λείπουν ημέρες ανάμεσα στις {last} και {min(new)} — τρέξε --rebuild")
    keep = last - dt.timedelta(days=REVISE_DAYS)
    out = dict(old)
    for d, v in new.items():
        if d > keep and v.get("l4_c") is not None:
            out[d] = {"l4_c": v["l4_c"], "l3_c": v.get("l3_c"), "l3_pixels": v.get("l3_pixels", 0)}
    return out


def write(rows: dict[dt.date, dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    with part.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(FIELDS)
        for d in sorted(rows):
            v = rows[d]
            w.writerow([d, *("" if v.get(k) is None else f"{v[k]:.2f}" for k in ("l4_c", "l3_c")), v.get("l3_pixels") or 0])
    part.replace(path)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rebuild", action="store_true")
    ap.add_argument("--region", **G.ARG)
    a = ap.parse_args()
    region = G.load(a.region)
    ext, out = region.external("copernicus"), region.derived / "sea_daily.csv"
    sub = (lambda j: ext / j / f"{j}.nc") if a.rebuild else (lambda j: ext / j / "recent" / "recent.nc")
    try:
        new = read(sub(L4), sub(L3), region)
        if not new:
            raise Bad("καμία κλειστή ημέρα στα αρχεία")
        rows = {d: v for d, v in new.items() if v.get("l4_c") is not None} if a.rebuild else merge(load(out), new)
        write(rows, out)
    except FileNotFoundError as e:
        print(f"✗ λείπει το {e}", file=sys.stderr)
        return 3
    except Bad as e:
        print(f"✗ {e}", file=sys.stderr)
        return 4
    last = max(rows)
    clear = max(d for d, v in rows.items() if v["l3_c"] is not None)
    print(f"✓ {out.relative_to(G.ROOT)}: {len(rows)} ημέρες, {min(rows)} → {last}, τελευταία καθαρή λήψη {clear}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
