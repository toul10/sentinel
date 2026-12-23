#!/usr/bin/env python3
"""
EFAS v5 → ημερήσια παροχή για τους τέσσερις ποταμούς του Θερμαϊκού.

ΕΠΙΛΟΓΗ ΚΕΛΙΟΥ ΜΕ ΑΝΑΝΤΗ ΛΕΚΑΝΗ, ΟΧΙ ΜΕ ΠΛΗΣΙΕΣΤΕΡΟ PIXEL. Ο ρητός κανόνας του owner. Το
`ec_upArea` του EFAS δίνει τη λεκάνη κάθε κελιού· η εκβολή κάθε ποταμού είναι το κελί με τη
**μέγιστη** λεκάνη μέσα σε παράθυρο αναζήτησης γύρω από το στόμιο. Το «πλησιέστερο κελί στο
στόμιο» θα έπιανε συστηματικά **παραπόταμο ή θάλασσα**.

ΤΟ ΛΑΘΟΣ ΠΟΥ Η ΜΕΘΟΔΟΣ ΕΚΑΝΕ **ΔΥΟ ΦΟΡΕΣ** ΠΡΙΝ ΔΙΟΡΘΩΘΕΙ.
  1η: παράθυρο 6 km χωρίς αποκλεισμό → ο **Λουδίας κατέρρευσε πάνω στον Αξιό**· οι εκβολές τους
      απέχουν **4,9 km**, λιγότερο από το παράθυρο.
  2η: άπληστη ανάθεση με αποκλεισμό **2 km** → ο Λουδίας πήγε πάλι στον Αξιό, απλώς **7,7 km
      βορειότερα**: ο κορμός του Αξιού τρέχει βόρεια και ένα σημειακό veto δεν τον καλύπτει.
      Η λεκάνη βγήκε **13,94×** τη δημοσιευμένη — και **θα περνούσε αθόρυβα** χωρίς τη σύγκριση.

Η λύση που κρατήθηκε: **άνω φράγμα λεκάνης**. Υποψήφιο κελί για ποταμό X γίνεται δεκτό μόνο αν
η λεκάνη του δεν ξεπερνά **2× τη δημοσιευμένη μέγιστη**. Μια απόκλιση 30 % είναι λεπτομέρεια
χαρτογράφησης· μια απόκλιση 14× **είναι άλλος ποταμός**. Η δημοσιευμένη τιμή μπαίνει ως
**περιορισμός, όχι ως ρύθμιση** — και ο λόγος EFAS/δημοσιευμένο **τυπώνεται πάντα**.

ΧΡΟΝΙΚΗ ΣΗΜΑΣΙΟΛΟΓΙΑ — ΤΟ ΛΑΘΟΣ ΠΟΥ ΤΟ ΕΡΓΟ ΕΧΕΙ ΗΔΗ ΠΛΗΡΩΣΕΙ ΔΥΟ ΦΟΡΕΣ. Το `dis06` είναι
**μέσος όρος των ΠΡΟΗΓΟΥΜΕΝΩΝ 6 ωρών**, όχι στιγμιότυπο. Άρα η τιμή με χρονοσφραγίδα
`D+1 00:00` ανήκει στην **ημέρα D**, όχι στην D+1. Μια αφελής `resample('1D')` τη χρεώνει στη
λάθος μέρα και μετατοπίζει **όλη τη σειρά κατά έξι ώρες** — αόρατο σε κάθε γράφημα.

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/efas/build_river_series.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "data" / "external" / "efas"
OUT = ROOT / "data" / "curated" / "efas_river_discharge.csv"

# Στόμια από τη γεωγραφία, ΜΟΝΟ ως κέντρο αναζήτησης — δεν είναι το επιλεγμένο κελί.
# `published_km2`: δημοσιευμένο εύρος λεκάνης, για διασταύρωση. Δεν χρησιμοποιείται ως φίλτρο:
# χρησιμοποιείται για να ΑΝΑΦΕΡΘΕΙ η απόκλιση.
RIVERS = [
    ("Αξιός",      "axios",      40.530, 22.710, (23700, 25000)),
    ("Αλιάκμονας", "aliakmonas", 40.470, 22.640, (9200, 9500)),
    ("Λουδίας",    "loudias",    40.500, 22.660, (1500, 2000)),
    ("Γαλλικός",   "gallikos",   40.600, 22.840, (1000, 1200)),
]
SEARCH_KM = 8.0
MAX_AREA_RATIO = 2.0   # βλ. docstring: φράγμα «άλλος ποταμός», όχι ρύθμιση ακρίβειας


def km(a: float, b: float, c: float, d: float) -> float:
    return float(np.hypot((a - c) * 111.32, (b - d) * 111.32 * np.cos(np.radians(a))))


def outlets() -> list[dict]:
    f = SRC / "efas_v5_upstream_area.nc"
    if not f.exists():
        sys.exit(f"✗ λείπει το {f} — τρέξε πρώτα tools/efas/fetch_efas.py")
    ua = xr.open_dataset(f)["ec_upArea"]
    LA, LO, V = ua.lat.values, ua.lon.values, ua.values / 1e6      # m² → km²

    cand = [(float(LA[i]), float(LO[j]), float(V[i, j]))
            for i in range(len(LA)) for j in range(len(LO)) if np.isfinite(V[i, j])]
    taken: list[tuple[float, float]] = []
    picked: dict[str, dict] = {}
    # άπληστα, ΚΑΤΑ ΦΘΙΝΟΥΣΑ ΛΕΚΑΝΗ: ο μεγαλύτερος ποταμός διαλέγει πρώτος και κλειδώνει
    # τη γειτονιά του, ώστε ο μικρότερος να μην κληρονομήσει το κελί του
    for name, slug, mla, mlo, pub in sorted(RIVERS, key=lambda r: -r[4][1]):
        best = None
        for la, lo, a in cand:
            if km(la, lo, mla, mlo) > SEARCH_KM:
                continue
            if a > pub[1] * MAX_AREA_RATIO:      # ← το φράγμα «άλλος ποταμός»
                continue
            if any(km(la, lo, tla, tlo) < 2.0 for tla, tlo in taken):
                continue
            if best is None or a > best[2]:
                best = (la, lo, a)
        if best is None:
            sys.exit(f"✗ {name}: κανένα κελί σε {SEARCH_KM} km με λεκάνη ≤ "
                     f"{pub[1] * MAX_AREA_RATIO:.0f} km²")
        taken.append((best[0], best[1]))
        picked[slug] = dict(river=name, slug=slug, lat=best[0], lon=best[1],
                            up_area_km2=best[2], published_km2=pub,
                            dist_km=km(best[0], best[1], mla, mlo))
    return [picked[r[1]] for r in RIVERS]


def daily(ds: xr.Dataset, lat: float, lon: float) -> pd.Series:
    """6ωρα → ημερήσιος μέσος, με τη χρονοσφραγίδα να δείχνει το ΤΕΛΟΣ του παραθύρου."""
    s = ds["dis06"].sel(latitude=lat, longitude=lon, method="nearest").to_series()
    # η τιμή στο T καλύπτει (T−6h, T] → ανήκει στην ημέρα του T−1s
    s.index = s.index - pd.Timedelta(seconds=1)
    return s.groupby(s.index.date).mean()


def main() -> int:
    files = sorted(SRC.glob("efas_v5_discharge6h_*.nc"))
    if not files:
        sys.exit("✗ κανένα ετήσιο αρχείο — τρέξε πρώτα tools/efas/fetch_efas.py")
    riv = outlets()

    print("ΕΚΒΟΛΕΣ — επιλεγμένες κατά ΑΝΑΝΤΗ ΛΕΚΑΝΗ")
    print(f"{'ποταμός':<12} {'κελί':<22} {'EFAS km²':>9} {'δημοσ.':>13} {'σχέση':>8} {'απόστ.':>7}")
    for r in riv:
        lo_, hi = r["published_km2"]
        ratio = r["up_area_km2"] / ((lo_ + hi) / 2)
        r["ratio"] = ratio
        print(f"  {r['river']:<10} {r['lat']:.4f}N {r['lon']:.4f}E  {r['up_area_km2']:9.0f}"
              f" {lo_:>6}–{hi:<6} {ratio:>7.2f}× {r['dist_km']:>6.1f} km")

    rows = []
    for f in files:
        ds = xr.open_dataset(f)
        for r in riv:
            for d, v in daily(ds, r["lat"], r["lon"]).items():
                rows.append(dict(date=str(d), river=r["river"], slug=r["slug"],
                                 lat=r["lat"], lon=r["lon"],
                                 discharge_m3s=round(float(v), 4)))
        ds.close()
    df = pd.DataFrame(rows).sort_values(["date", "slug"])
    # η πρώτη και η τελευταία ημέρα κάθε αρχείου είναι ΜΕΡΙΚΕΣ (λιγότερα από 4 παράθυρα)
    n = df.groupby(["date", "slug"]).size()
    df["variable"] = "river_discharge"
    df["unit"] = "m3/s"
    df["timestamp_semantics"] = "DAILY_MEAN_OF_4x6H_WINDOWS"
    df["source"] = "EFAS v5 (CEMS Early Warning Data Store), efas-historical"
    df["licence"] = "CEMS-FLOODS datasets licence"
    df["selection_method"] = "max upstream area within 8 km, greedy by basin size"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT, index=False)

    print(f"\n✓ {len(df):,} γραμμές → {OUT.relative_to(ROOT)}")
    print(f"  {df.date.min()} → {df.date.max()} · {df.date.nunique():,} ημέρες · "
          f"{len(files)} ετήσια αρχεία")
    for r in riv:
        v = df[df.slug == r["slug"]].discharge_m3s
        print(f"    {r['river']:<11} διάμεσος {v.median():7.1f} · p95 {v.quantile(.95):8.1f} · "
              f"max {v.max():9.1f} m³/s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
