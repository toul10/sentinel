#!/usr/bin/env python3
"""
Το gate των 18 °C έναντι 57 τεκμηριωμένων επεισοδίων τοξικού φυτοπλαγκτού.
(`BACKLOG` §Θ11, `24` §2.30)

ΓΙΑΤΙ ΑΥΤΟ ΕΙΝΑΙ ΤΟ ΚΑΛΥΤΕΡΟ ΤΕΣΤ ΠΟΥ ΕΧΟΥΜΕ ΚΑΝΕΙ ΓΙΑ ΤΟ `f_temp`. Ως τώρα το ερώτημα
«μηδενίζει ο Bloom Risk πραγματικές ανθίσεις;» απαντήθηκε δύο φορές, και τις δύο με **λίγα**
γεγονότα: `24` §2.26 με **20 ημερομηνίες** χλωροφύλλης ΕΚΒΥ, και `research` §7.3 με **8**
επεισόδια ενός paper. Η σειρά της Διαύγειας (`70` §13) δίνει **57 εργαστηριακά επιβεβαιωμένα
επεισόδια τοξικού φυτοπλαγκτού** σε δεκαετία — μεγαλύτερο και εντελώς ανεξάρτητο δείγμα.

ΚΑΙ ΓΙΑΤΙ ΓΙΝΕΤΑΙ ΣΩΣΤΑ ΜΟΝΟ ΤΩΡΑ. Το `70` §13.1 (Θ10) έδωσε τις **συντεταγμένες** των 18
σημείων δειγματοληψίας. Χωρίς αυτές, το τεστ θα έπρεπε να χρησιμοποιήσει SST **στον μυχό** για
γεγονότα που συνέβησαν **7,9–24 km μακριά** — και η ένσταση «άλλο νερό» θα ήταν σωστή. Τώρα κάθε
γεγονός κρίνεται με τη θερμοκρασία **του δικού του σημείου**.

ΤΟ ΕΡΩΤΗΜΑ, ΣΤΕΝΟ ΕΠΙΤΗΔΕΣ: **σε πόσα από τα 57 επεισόδια το νερό ήταν κάτω από 18 °C;**
Εκεί το `f_temp` του `21` §2.4 δίνει 0, το `gate = f_temp^0,5` μηδενίζει το σκορ, και το
`bloom_level()` επιστρέφει `base_level` **αγνοώντας το `confirm`** — δηλαδή ο δείκτης λέει
**«Χαμηλό»** ό,τι κι αν δείχνουν οι υπόλοιποι τρεις παράγοντες.

ΔΕΝ χρειάζεται μετεωρολογία για να απαντηθεί αυτό: το gate εξαρτάται **μόνο** από το `t_abs`.
Γι' αυτό το τεστ είναι πολύ πιο ανθεκτικό από το `24` §2.26 — δεν κουβαλά υποθέσεις για
ακτινοβολία, άνεμο ή βροχή, ούτε για το πού μετρήθηκαν.

ΕΠΙΦΥΛΑΞΕΙΣ ΠΟΥ ΤΑΞΙΔΕΥΟΥΝ ΜΕ ΚΑΘΕ ΑΡΙΘΜΟ:
  • **Η ημερομηνία είναι της ΑΠΟΦΑΣΗΣ**, όχι της δειγματοληψίας — που προηγείται **1–7 ημέρες**
    (`research` §4.1). Γι' αυτό η θερμοκρασία δίνεται και ως **μέσος όρος −7…0 ημερών**, και το
    συμπέρασμα ελέγχεται και με τα δύο.
  • Το SST είναι δορυφορικό **l4**, δηλαδή **ΑΝΑΛΥΣΗ (παρεμβολή OI)**, όχι παρατήρηση — το
    `l3s` έχει νέφη. Είναι η ίδια επιλογή και ο ίδιος περιορισμός με το `24` §2.26.
  • **Το τεστ δεν λέει τι ΕΠΡΕΠΕ να κάνει ο δείκτης.** Λέει τι **θα έκανε**. Η αλλαγή του
    `f_temp` είναι απόφαση ιδιοκτήτη (J10) και **δεν γίνεται εδώ**.

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/analysis/s16_bloom_vs_closures.py
Έξοδος: data/derived/patterns/s16_*.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import sat  # noqa: E402

OUT = C.ROOT / "data" / "derived" / "patterns"
CLOSURES = C.ROOT / "data" / "curated" / "shellfish_closures.csv"
STATIONS = C.ROOT / "data" / "curated" / "zdm_stations.csv"
ZONE_PLACES_CSV = C.ROOT / "data" / "curated" / "zdm_zone_distance.csv"
T_GATE = 18.0            # `21` §2.4: f_temp = clamp01((T − 18)/8) ⇒ 0 στους ≤18 °C
T_FULL = 26.0            # …και 1 στους ≥26


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    cl = pd.read_csv(CLOSURES)
    st = pd.read_csv(STATIONS)
    zd = pd.read_csv(ZONE_DIST := ZONE_PLACES_CSV)

    tox = cl[(cl.reason_class == "toxic_phytoplankton") & (cl.act_type == "λήψη")].copy()
    tox["date"] = pd.to_datetime(tox.issue_date)
    zone_st = {r.zone: str(r.stations).split() for r in zd.itertuples() if str(r.stations).strip()}
    coords = st.set_index("station")[["lat", "lon", "place", "km_from_site"]]

    # Ανά ζώνη, μία σειρά SST: το **κοντινότερο στο σημείο μας** από τα σημεία της ζώνης, ώστε η
    # επιλογή να είναι ντετερμινιστική και όχι αυθαίρετη. Οι αποστάσεις μέσα σε ζώνη είναι ≤3 km.
    series: dict[str, pd.Series] = {}
    pick: dict[str, str] = {}
    for zone, codes in zone_st.items():
        codes = [c for c in codes if c in coords.index]
        if not codes:
            continue
        best = min(codes, key=lambda c: coords.loc[c, "km_from_site"])
        pick[zone] = best
        r = coords.loc[best]
        series[zone] = sat.series(float(r.lat), "l4", float(r.lon)).set_index("time").sst_c

    rows = []
    for e in tox.itertuples():
        s = series.get(e.zone)
        if s is None:
            rows.append(dict(ada=e.ada, date=e.date, zone=e.zone, station="", km_from_site=np.nan,
                             species=e.species, cells_per_l=e.cells_per_l,
                             sst_day=np.nan, sst_7d=np.nan, note="ζώνη εκτός μητρώου"))
            continue
        day = float(s.get(e.date, np.nan))
        w = s.loc[e.date - pd.Timedelta(days=7):e.date]
        rows.append(dict(ada=e.ada, date=e.date, zone=e.zone, station=pick[e.zone],
                         km_from_site=float(coords.loc[pick[e.zone], "km_from_site"]),
                         species=e.species, cells_per_l=e.cells_per_l,
                         sst_day=day, sst_7d=float(w.mean()) if len(w) else np.nan, note=""))
    ev = pd.DataFrame(rows)
    ok = ev.dropna(subset=["sst_day"]).copy()
    ok["f_temp_day"] = np.clip((ok.sst_day - T_GATE) / (T_FULL - T_GATE), 0, 1)
    ok["f_temp_7d"] = np.clip((ok.sst_7d - T_GATE) / (T_FULL - T_GATE), 0, 1)
    ok["month"] = ok.date.dt.month

    o = ok.copy()
    for c in ("sst_day", "sst_7d", "f_temp_day", "f_temp_7d", "km_from_site"):
        o[c] = o[c].round(3)
    o.to_csv(OUT / "s16_events_sst.csv", index=False)

    n = len(ok)
    zero_day = int((ok.f_temp_day <= 0).sum())
    zero_7d = int((ok.f_temp_7d <= 0).sum())
    summary = pd.DataFrame([
        dict(key="n_toxic_events_total", value=len(tox)),
        dict(key="n_with_sst", value=n),
        dict(key="n_gate_zero_dayof", value=zero_day),
        dict(key="pct_gate_zero_dayof", value=round(100 * zero_day / n, 1)),
        dict(key="n_gate_zero_7d_mean", value=zero_7d),
        dict(key="pct_gate_zero_7d_mean", value=round(100 * zero_7d / n, 1)),
        dict(key="sst_min_c", value=round(float(ok.sst_day.min()), 2)),
        dict(key="sst_median_c", value=round(float(ok.sst_day.median()), 2)),
        dict(key="sst_max_c", value=round(float(ok.sst_day.max()), 2)),
        dict(key="n_eff_distinct_dates", value=int(ok.date.nunique())),
    ])
    summary.to_csv(OUT / "s16_gate_summary.csv", index=False)

    by_m = ok.groupby("month").agg(n=("ada", "size"), sst_median=("sst_day", "median"),
                                   n_gate_zero=("f_temp_day", lambda x: int((x <= 0).sum()))
                                   ).reset_index()
    by_m.round(3).to_csv(OUT / "s16_by_month.csv", index=False)

    print(f"τοξικά επεισόδια (λήψη μέτρων): {len(tox)} · με SST: {n} · "
          f"διακριτές ημερομηνίες (N_eff): {ok.date.nunique()}")
    print(f"ζώνες → σημείο SST: " + " · ".join(
        f"{z}:{c}({coords.loc[c, 'km_from_site']:.0f}km)" for z, c in sorted(pick.items())))
    print(f"\nSST στα επεισόδια: {ok.sst_day.min():.1f}–{ok.sst_day.max():.1f} °C "
          f"(διάμεσος {ok.sst_day.median():.1f})")
    print(f"\nΤΟ GATE ΤΩΝ {T_GATE:.0f} °C:")
    print(f"  επεισόδια με νερό ≤ {T_GATE:.0f} °C την ημέρα της απόφασης: "
          f"**{zero_day}/{n} = {100 * zero_day / n:.1f} %** → Bloom Risk **0**, «Χαμηλό»")
    print(f"  με μέσο όρο 7 ημερών (καλύπτει τη δειγματοληψία):        "
          f"**{zero_7d}/{n} = {100 * zero_7d / n:.1f} %**")
    print("\nΑΝΑ ΜΗΝΑ:")
    for r in by_m.itertuples():
        bar = "█" * r.n_gate_zero + "·" * (r.n - r.n_gate_zero)
        print(f"  {int(r.month):2}  n={r.n:2}  SST διάμ. {r.sst_median:5.1f} °C  "
              f"μηδενισμένα {r.n_gate_zero:2}/{r.n:2}  {bar}")
    print("\n  █ = ο δείκτης θα έλεγε «Χαμηλό» · · = θα έδινε κάποιο σκορ")
    print("  ΚΑΝΕΝΑ ΚΑΤΩΦΛΙ ΔΕΝ ΑΛΛΑΞΕ. Η αλλαγή του `f_temp` είναι J10.")
    print(f"CSV → {OUT}/s16_*.csv")


if __name__ == "__main__":
    main()
