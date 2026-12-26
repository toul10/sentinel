#!/usr/bin/env python3
"""
ΙΣΤΟΡΙΚΟ ΣΤΟΧΟΥ — η ΜΟΝΗ γέφυρα από το dataset του δορυφόρου προς τον predictor (§12).

Η ΑΡΧΙΤΕΚΤΟΝΙΚΗ, ΟΧΙ ΑΠΛΩΣ ΕΝΑ TEST. Ο predictor **δεν διαβάζει ποτέ** το L3S. Διαβάζει αυτό
το αρχείο, που περιέχει **μόνο παρελθόντα** παρατηρημένα σημεία. (Η δοκιμή του predictor σταμάτησε στις 2026-12-26,
docs/50 D-70. Το αρχείο συνεχίζει: το διαβάζουν το `satDay.ts` του site και το `regional_context.py`.) Έτσι:
  • ο predictor τρέχει και σε μηχάνημα **χωρίς** το dataset στόχου (εκτός git)
  • η διαρροή δεν είναι θέμα προσοχής· είναι **αδύνατη από κατασκευή**
  • ο χώρος σφάλματος «ξέχασα ένα φίλτρο ημερομηνίας» παύει να υπάρχει

Ο ΚΑΝΟΝΑΣ PIXEL. Για κάθε ημέρα κρατιέται το QL5 pixel που είναι **πιο κοντά στο σημείο αναφοράς, όσο μακριά κι
αν είναι** μέσα στο κουτί του Θερμαϊκού. Με καθαρό ουρανό είναι στα 0,409 km· με σύννεφα μπορεί να είναι και στην
άλλη άκρη του κόλπου. Ως τις 2026-12-22 κάθε γραμμή έγραφε «@409m», και αυτό ίσχυε για 4 στις 10 ημέρες.
  • Ο κανόνας ΔΕΝ αλλάζει εδώ: άλλος κανόνας από μια ημέρα και μετά θα έκοβε τη σειρά στα δύο.
  • Η απόσταση γράφεται πλέον στη στήλη `pixel_km`. **Όποιος μιλά για «τον μυχό» κρατά μόνο `pixel_km` ≤ 2**
    (ο ορισμός «περιοχή μυχού» του `s4_mychos.py`): `regional_context.py`, `app/src/lib/ui/changes.ts`.

Το αρχείο είναι **append-only**: μια ημέρα που γράφτηκε δεν ξαναγράφεται. Εξαίρεση, με το χέρι: `--rebuild`, όταν
αλλάζει το προϊόν. Θέλει ολόκληρο το ιστορικό από το 2008 και αρνείται να χάσει ημέρα που υπάρχει ήδη.

Τρέξιμο:  tools/copernicus/.venv/bin/python3 tools/model/sst_target_history.py [--rebuild]
"""
from __future__ import annotations

import csv
import math
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
PRODUCT = "cmems_obs-sst_med_phy_nrt_l3s-0.01deg_P1D-m"
PRODUCT_DIR = "sst-med-l3s-nrt"
L3S = ROOT / "data" / "external" / "copernicus" / PRODUCT_DIR / f"{PRODUCT_DIR}.nc"
# Το παράθυρο NRT (`fetch_sst_satellite.py --recent`). Στον runner της καθημερινής ανανέωσης είναι το ΜΟΝΟ που υπάρχει.
L3S_RECENT = L3S.parent / "recent" / "recent.nc"
ERA5 = ROOT / "data" / "external" / "openmeteo" / "mychos_hourly.csv"
HIST = ROOT / "data" / "derived" / "sst_target_history.csv"
FIELDS = ["date", "sst_c", "quality_level", "pixel_km", "source"]
FIRST_DAY = "2008-01-01"
NODE = (40.616, 22.936)
KM_PER_DEG = 111.2
QL = 5


def d(s: str) -> date:
    return date.fromisoformat(s)


def _f(x):
    try:
        v = float(x)
        return None if math.isnan(v) else v
    except (TypeError, ValueError):
        return None


def nearest_per_day(path: Path) -> tuple[dict[str, tuple[float, float]], str]:
    """({ημέρα: (°C, km του pixel)}, πρώτη ημέρα του αρχείου). Το κοντινότερο QL5 pixel κάθε ημέρας."""
    import xarray as xr  # μόνο εδώ: το sst-shadow.yml έχει σκέτο numpy

    with xr.open_dataset(path) as ds:
        days = [str(t)[:10] for t in ds["time"].values.astype("datetime64[D]")]
        lat, lon = np.meshgrid(ds["latitude"].values.astype(float), ds["longitude"].values.astype(float), indexing="ij")
        dd = ((lat - NODE[0]) ** 2 + ((lon - NODE[1]) * 0.76) ** 2).ravel()
        order = np.argsort(dd, kind="stable")          # το κοντινότερο πρώτο
        shape = (len(days), -1)
        v = ds["sea_surface_temperature"].transpose("time", "latitude", "longitude").values.reshape(shape)[:, order]
        ql = ds["quality_level"].transpose("time", "latitude", "longitude").values.reshape(shape)[:, order]
    good = np.isfinite(v) & (ql == QL)
    # ΜΟΝΟ ΚΛΕΙΣΤΕΣ ΗΜΕΡΕΣ (UTC) ΤΗ ΣΤΙΓΜΗ ΤΗΣ ΛΗΨΗΣ, ΟΧΙ ΣΗΜΕΡΑ: ένα παράθυρο κατεβασμένο στις 29/10 έχει τη 29/10
    # μισή, και τέσσερις ημέρες μετά το «< σήμερα» την περνούσε (συνέβη τοπικά 2026-11-02). Ημερομηνία λήψης = mtime
    # του αρχείου· η μετονομασία του `part_…` την κρατά.
    cutoff = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).date().isoformat()
    out: dict[str, tuple[float, float]] = {}
    for i in np.flatnonzero(good.any(axis=1)):
        if days[i] >= cutoff:
            continue
        j = int(good[i].argmax())
        t = float(v[i, j])
        # Kelvin → °C στην είσοδο, μία φορά (το προϊόν δίνει ~300)
        out[days[i]] = (round(t - 273.15 if t > 200 else t, 4), round(math.sqrt(dd[order[j]]) * KM_PER_DEG, 3))
    return out, days[0]


def load_target() -> dict[str, tuple[float, float]]:
    """{ημέρα: (°C, km)} από ό,τι υπάρχει. Σε ημέρα που είναι και στα δύο αρχεία μένει η τιμή του μακρού."""
    out: dict[str, tuple[float, float]] = {}
    for src in (L3S_RECENT, L3S):
        if src.exists():
            out.update(nearest_per_day(src)[0])
    return out


def load_l3s() -> dict[str, float]:
    return {k: v for k, (v, _) in load_target().items()}


def load_era5_archive() -> dict[str, float]:
    daily: dict[str, list[float]] = {}
    with ERA5.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            v = _f(r.get("temperature_2m"))
            if v is not None:
                daily.setdefault(r["time"][:10], []).append(v)
    return {k: round(sum(v) / len(v), 4) for k, v in daily.items() if len(v) == 24}


def harmonics(days: list[str]) -> np.ndarray:
    t = np.array([datetime.strptime(x, "%Y-%m-%d").timetuple().tm_yday for x in days], float)
    w = 2 * math.pi * t / 365.25
    return np.column_stack([np.ones_like(t), np.sin(w), np.cos(w), np.sin(2 * w), np.cos(2 * w)])


def fit_harmonic(days, vals):
    beta, *_ = np.linalg.lstsq(harmonics(days), np.array(vals, float), rcond=None)
    return [float(x) for x in beta]


def harm(beta, day: str) -> float:
    return float((harmonics([day]) @ np.array(beta))[0])


def read_rows() -> dict[str, dict[str, str]]:
    """Οι υπάρχουσες γραμμές ΟΠΩΣ ΕΙΝΑΙ, ως κείμενο: η προσθήκη μιας ημέρας δεν ξαναγράφει τις παλιές."""
    if not HIST.exists():
        return {}
    with HIST.open(encoding="utf-8", newline="") as fh:
        return {r["date"]: r for r in csv.DictReader(fh)}


def as_row(day: str, sst: float, km: float) -> dict[str, str]:
    return {"date": day, "sst_c": str(sst), "quality_level": str(QL), "pixel_km": str(km), "source": PRODUCT}


def main(argv: list[str] | None = None) -> int:
    rebuild = "--rebuild" in (sys.argv[1:] if argv is None else argv)
    have = read_rows()
    if rebuild:
        if not L3S.exists():
            print(f"✗ το --rebuild θέλει όλο το ιστορικό ({L3S.name}) — τρέξε fetch_sst_satellite.py --only l3s", file=sys.stderr)
            return 3
        first = nearest_per_day(L3S)[1]
        if first != FIRST_DAY:
            print(f"✗ το {L3S.name} ξεκινά {first}, όχι {FIRST_DAY} — δεν ξαναχτίζεται σειρά από μισό ιστορικό", file=sys.stderr)
            return 4
        obs = load_target()
        lost = sorted(set(have) - set(obs))
        if lost:
            print(f"✗ θα χάνονταν {len(lost)} ημέρες που υπάρχουν ήδη ({lost[0]} … {lost[-1]}) — δεν γράφτηκε τίποτα", file=sys.stderr)
            return 4
        merged = {k: as_row(k, *v) for k, v in obs.items()}
        diff = {k: abs(float(have[k]["sst_c"]) - obs[k][0]) for k in have if float(have[k]["sst_c"]) != obs[k][0]}
        print(f"  ξαναχτίστηκε: {len(diff)} από {len(have)} ημέρες άλλαξαν τιμή"
              + (f", μέγιστη διαφορά {max(diff.values()):.2f} °C ({', '.join(sorted(diff)[:12])})" if diff else ""))
    else:
        if not (L3S.exists() or L3S_RECENT.exists()):
            print(f"✗ ούτε {L3S.relative_to(ROOT)} ούτε το παράθυρο NRT — τρέξε fetch_sst_satellite.py --recent 60",
                  file=sys.stderr)
            return 3
        if have and any(set(r) != set(FIELDS) for r in have.values()):
            print(f"✗ το {HIST.name} έχει παλιά μορφή (χωρίς pixel_km) — τρέξε --rebuild", file=sys.stderr)
            return 4
        obs = load_target()
        merged = {**{k: as_row(k, *v) for k, v in obs.items()}, **have}
    HIST.parent.mkdir(parents=True, exist_ok=True)
    part = HIST.with_name(HIST.name + ".part")
    with part.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(merged[k] for k in sorted(merged))
    part.replace(HIST)
    print(f"✓ {HIST.name} — {len(merged)} ημέρες (+{len(set(merged) - set(have))} νέες)")
    if merged:
        print(f"  {min(merged)} → {max(merged)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
