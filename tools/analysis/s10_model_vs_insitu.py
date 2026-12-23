#!/usr/bin/env python3
"""
Πόσο κοστίζει να χρησιμοποιείς το μοντέλο ως υποκατάστατο του μυχού — μετρημένο με όργανα.

ΤΟ TASK ΗΤΑΝ ΑΛΛΟ, ΚΑΙ ΑΛΛΑΞΕ ΣΤΟΝ ΠΡΩΤΟ ΕΛΕΓΧΟ (2026-09-10). Το `BACKLOG` §Η2a ζητούσε το
**C8 `model_skill`**: σύγκριση CTD ΕΚΒΥ με το μοντέλο **στα ίδια σημεία**. Πριν γραφτεί γραμμή
κώδικα, μετρήθηκε η απόσταση κάθε σταθμού από το κοντινότερο **υγρό** κελί του μοντέλου:

    LP3 1,29 km από το σημείο μας → κοντινότερο υγρό κελί r04c07, **20,47 km**
    SP2 6,09 km                    → r04c07, **14,07 km**
    …και οι **δέκα** σταθμοί δείχνουν στο **ΙΔΙΟ** κελί, σε 14–21 km.

**Δεν υπάρχει «ίδιο σημείο».** Ολόκληρος ο μυχός είναι land mask στα 4,2 km. Ένα `model_skill`
που συγκρίνει όργανο με κελί 20 km μακριά δεν μετράει την ικανότητα του μοντέλου — μετράει την
**απόσταση ανάμεσα σε δύο διαφορετικά μέρη**. Το gate του C8 («active αν `skill_vs_raw > 0` σε
≥10/12 μήνες») προϋποθέτει σύγκριση σημείου-προς-σημείο και **δεν εφαρμόζεται**.

ΤΙ ΜΕΤΡΑΕΙ ΛΟΙΠΟΝ ΑΥΤΟ ΤΟ SCRIPT, ΚΑΙ ΓΙΑΤΙ ΑΞΙΖΕΙ: το `/climate` και το `/history` δείχνουν
**σήμερα** κλιματολογία αυτού ακριβώς του κελιού ως «περιφερειακό context» για τον μυχό. Κανείς
δεν είχε μετρήσει **πόσο κοστίζει αυτή η αντικατάσταση**, γιατί δεν υπήρχε όργανο. Τώρα υπάρχει.
Το νούμερο που βγαίνει εδώ **δεν** είναι σφάλμα του μοντέλου· είναι το **κόστος του
υποκατάστατου**, και ανήκει δίπλα σε κάθε τιμή του μοντέλου που παρουσιάζεται ως context.

ΜΕΘΟΔΟΣ:
  • Όργανο: η **ρηχότερη** μέτρηση κάθε προφίλ CTD (0,4–1,0 m τυπικά) — το πλησιέστερο στο
    επίπεδο 1,018 m του μοντέλου. Αποκλείονται τα `dup_of` (αντιγραμμένα μπλοκ, `70` §12.4).
  • Μοντέλο: `r04c07`, ίδια **ημερομηνία**. Καμία παρεμβολή, καμία μετατόπιση.
  • **ΔΥΟ ΣΤΡΩΜΑΤΑ, ΓΙΑΤΙ Η ΠΗΓΗ ΕΧΕΙ ΔΥΟ ΑΚΡΙΒΕΙΕΣ** (`70` §12.5). Τα αρχεία 2021-06+ δίνουν
    **ημέρα**· τα 2016 → 2021-05 δίνουν μόνο **μήνα**, και η ημερομηνία τους είναι κατασκευασμένη
    1η του μηνός. Το να ζευγαρωθεί μια μέτρηση αγνώστου ημέρας με την ημερήσια τιμή της 1ης θα
    πρόσθετε ημερήσιο θόρυβο και θα τον έλεγε σφάλμα. Άρα: **ακρίβεια ημέρας → ημερήσια τιμή**
    μοντέλου (αυτό είναι το headline), **ακρίβεια μήνα → μηνιαίος μέσος** μοντέλου, χωριστά.
  • Παράμετροι: **θερμοκρασία** και **αλατότητα** — οι δύο που το μοντέλο δίνει και το CTD μετρά.
  • **ΤΟ r ΠΑΝΤΑ ΜΕ ΤΑ ΔΥΟ σ ΔΙΠΛΑ ΤΟΥ.** Ένα r≈0 ανάμεσα σε μια σειρά που κινείται και μια που
    δεν κινείται είναι ≈0 **εξ ορισμού**, και σκέτο διαβάζεται «το μοντέλο είναι χαλασμένο».
    Το νόημα το δίνει ο λόγος `σ(όργανο)/σ(μοντέλο)`, όχι το r.
  • **N_eff = ΔΙΑΚΡΙΤΕΣ ΗΜΕΡΟΜΗΝΙΕΣ, ΟΧΙ ΖΕΥΓΗ.** Δέκα σταθμοί της ίδιας εκστρατείας μοιράζονται
    **μία** τιμή μοντέλου· τα ~300 ζεύγη είναι ~36 ανεξάρτητες ημέρες. Κανένας ισχυρισμός
    στατιστικής σημαντικότητας δεν βγαίνει από εδώ χωρίς αυτή τη διόρθωση (πρβλ. SCI-09).
  • **Ο ΔΟΡΥΦΟΡΙΚΟΣ ΜΑΡΤΥΡΑΣ** (θερμοκρασία ΜΟΝΟ — δεν υπάρχει δορυφορική αλατότητα στο 1 km).
    Το `l3s` (1 km, ΠΑΡΑΤΗΡΗΣΗ, όχι ανάλυση) **βλέπει** τον μυχό: pixel σε μερικές εκατοντάδες
    μέτρα από κάθε σταθμό, αντί για 14–21 km. Στα **ίδια ζεύγη**, αν ο δορυφόρος τα πάει πολύ
    καλύτερα, η διαφορά είναι **απόσταση**, όχι φυσική του μοντέλου. ΔΥΟ ΕΠΙΦΥΛΑΞΕΙΣ: το `l3s`
    είναι **skin** (~10 µm) ενώ το CTD είναι στα 0,4–1,0 m — μέρος του υπολοίπου είναι το skin
    effect, όχι η απόσταση· και έχει **κενά** (σύννεφα), άρα λιγότερα ζεύγη. Χρησιμοποιείται το
    `l3s` και **όχι** το `l4`: το `l4` είναι παρεμβολή (OI), και ένας «μάρτυρας» που είναι
    ανάλυση δεν μαρτυρά.

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/analysis/s10_model_vs_insitu.py
Έξοδος: data/derived/patterns/s10_*.csv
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
SRC = C.ROOT / "data" / "curated" / "ekby_measurements.csv"
CELL = "r04c07"          # το ΜΟΝΟ υγρό κελί που είναι κοντινότερο σε κάθε σταθμό ΕΚΒΥ
PARAMS = [("temp_c", "thetao", "°C"), ("salinity_psu", "so", "PSU")]


def surface_of_profiles(d: pd.DataFrame) -> pd.DataFrame:
    """Η ρηχότερη μέτρηση κάθε προφίλ — το πλησιέστερο στο επίπεδο του μοντέλου (1,018 m).

    ΤΟ pivot_table ΕΧΕΙ aggfunc='mean' ΩΣ ΠΡΟΕΠΙΛΟΓΗ. Αν υπάρχουν δύο γραμμές για το ίδιο
    (σταθμός, ημερομηνία, βάθος, παράμετρος) τις **μέσο-οροποιεί σιωπηλά**. Εδώ βρέθηκαν 202
    τέτοιες — και δεν ήταν διπλές μετρήσεις, ήταν **δύο μήνες με λάθος label** (`70` §12.5).
    Το assert μένει: αν ξαναεμφανιστούν, θέλουν εξήγηση πριν γίνουν μέσος όρος.
    """
    ctd = d[(d.dataset == "ctd") & (d.parameter != "depth_m")
            & (d.dup_of.isna() | (d.dup_of == ""))].copy()
    key = ["station", "date", "depth_m", "parameter"]
    n_dup = int(ctd.duplicated(key).sum())
    if n_dup:
        sys.exit(f"{n_dup} διπλές εγγραφές {key} — το pivot_table θα τις μέσο-οροποιούσε "
                 f"σιωπηλά. Δες `70` §12.5 πριν προχωρήσεις.")
    w = ctd.pivot_table(index=["station", "date", "depth_m"], columns="parameter",
                        values="value").reset_index()
    # ΤΟ date_precision ΠΑΙΡΝΕΤΑΙ ΑΠΟ ΤΟ **CTD**, ΟΧΙ ΑΠΟ ΟΛΟ ΤΟ ΑΡΧΕΙΟ. Τα θρεπτικά και η
    # χλωροφύλλη του ίδιου αρχείου έχουν ακρίβεια ΗΜΕΡΑΣ στην ίδια (σταθμός, ημερομηνία), και
    # ένα merge πάνω στο πλήρες `d` κόλλαγε «day» σε 145 μηνιαία προφίλ του 2016–2018 —
    # που έτσι ζευγαρώνονταν με ημερήσια τιμή μοντέλου στην κατασκευασμένη 1η του μηνός.
    prec = ctd[["station", "date", "date_precision"]].drop_duplicates()
    if prec.duplicated(["station", "date"]).any():
        sys.exit("το ίδιο (σταθμός, ημερομηνία) CTD έχει δύο ακρίβειες — δες `70` §12.5")
    w = w.merge(prec, on=["station", "date"], how="left")
    return w.loc[w.groupby(["station", "date"]).depth_m.idxmin()].copy()


def stats(obs: pd.Series, mod: pd.Series, dates: pd.Series) -> dict:
    """Bias/MAE/RMSE/r **μαζί με** τα δύο σ και το N_eff — ποτέ το r μόνο του (δες docstring)."""
    diff = obs - mod
    return dict(n=int(len(diff)), n_eff=int(dates.nunique()),
                bias=float(diff.mean()), bias_median=float(diff.median()),
                bias_mad=float(1.4826 * np.median(np.abs(diff - np.median(diff)))),
                mae=float(diff.abs().mean()), rmse=float(np.sqrt((diff**2).mean())),
                sd_obs=float(obs.std()), sd_mod=float(mod.std()),
                # r=NaN όταν μια από τις δύο σειρές δεν κινείται καθόλου μέσα στην ομάδα
                # (μία εκστρατεία σε έναν μήνα → μία τιμή μοντέλου): 0/0, όχι συσχέτιση.
                r=(float(np.corrcoef(obs, mod)[0, 1])
                   if len(diff) > 2 and obs.std() > 0 and mod.std() > 0 else np.nan))


def main() -> None:
    if not SRC.exists():
        sys.exit(f"Λείπει {SRC} — τρέξε πρώτα tools/import/import_ekby.py")
    OUT.mkdir(parents=True, exist_ok=True)
    d = pd.read_csv(SRC)
    sur = surface_of_profiles(d)
    sur["date"] = pd.to_datetime(sur.date)
    print(f"προφίλ με επιφανειακή μέτρηση: {len(sur):,} · "
          f"βάθος {sur.depth_m.min():.2f}–{sur.depth_m.max():.2f} m "
          f"(διάμεσος {sur.depth_m.median():.2f})")

    # Οι αποστάσεις — το νούμερο που ορίζει τι ΕΙΝΑΙ αυτή η σύγκριση.
    st = pd.read_csv(C.ROOT / "data" / "curated" / "ekby_stations.csv")
    st["km_to_cell"] = [C.nearest_cell(r.lat, r.lon)["dist_km"] for r in st.itertuples()]
    st["nearest_cell"] = [C.nearest_cell(r.lat, r.lon)["cell_id"] for r in st.itertuples()]
    st[["station", "km_from_site", "nearest_cell", "km_to_cell"]].round(3).to_csv(
        OUT / "s10_station_to_cell.csv", index=False)
    print(f"απόσταση σταθμού→κοντινότερο υγρό κελί: "
          f"{st.km_to_cell.min():.1f}–{st.km_to_cell.max():.1f} km, "
          f"κελιά: {sorted(st.nearest_cell.unique())}")

    rows, monthly = [], []
    for ek_par, cop_var, unit in PARAMS:
        mser = C.at(C.load(cop_var), "inner_nearest").groupby("time")[cop_var].mean()
        mmon = mser.groupby([mser.index.year, mser.index.month]).mean()   # για το στρώμα «μήνας»
        base = sur.dropna(subset=[ek_par])[
            ["station", "date", "date_precision", ek_par, "depth_m"]].copy()

        for prec, model_kind in (("day", "ημερήσια τιμή"), ("month", "μηνιαίος μέσος")):
            g = base[base.date_precision == prec].copy()
            if g.empty:
                continue
            g["model"] = (g.date.map(mser) if prec == "day"
                          else pd.Series(list(zip(g.date.dt.year, g.date.dt.month)),
                                         index=g.index).map(mmon))
            g = g.dropna(subset=["model"])
            if len(g) < 3:
                continue
            g["diff"] = g[ek_par] - g["model"]         # όργανο − μοντέλο
            g["month"] = g.date.dt.month
            rows.append(dict(parameter=ek_par, model_var=cop_var, unit=unit, cell=CELL,
                             precision=prec, model_kind=model_kind,
                             km_min=float(st.km_to_cell.min()),
                             km_max=float(st.km_to_cell.max()),
                             **stats(g[ek_par], g["model"], g["date"])))
            if prec == "day":                          # ο μηνιαίος κύκλος από το καθαρό στρώμα
                for mo, gg in g.groupby("month"):
                    monthly.append(dict(parameter=ek_par, month=int(mo), unit=unit,
                                        **stats(gg[ek_par], gg["model"], gg["date"])))
            num = [ek_par, "model", "diff", "depth_m"]
            out = g.copy()
            for c in num:                              # ΟΧΙ .round() σε όλο το frame: `date` datetime
                out[c] = out[c].round(4)
            out.to_csv(OUT / f"s10_pairs_{ek_par}_{prec}.csv", index=False)

    # ── Ο ΔΟΡΥΦΟΡΙΚΟΣ ΜΑΡΤΥΡΑΣ ────────────────────────────────────────────────────────
    # Θερμοκρασία μόνο, και μόνο στο στρώμα ΗΜΕΡΑΣ: ένα ημερήσιο, νεφοκομμένο pixel δεν
    # ζευγαρώνει με μέτρηση αγνώστου ημέρας μέσα στον μήνα.
    sat_rows = []
    coords = st.set_index("station")[["lat", "lon"]].to_dict("index")
    day = sur[(sur.date_precision == "day") & sur.temp_c.notna()].copy()
    cache: dict[str, pd.Series] = {}
    for stn in sorted(day.station.unique()):
        if stn not in coords:
            continue
        a = sat.at_point(coords[stn]["lat"], coords[stn]["lon"], "l3s")
        ser = sat.series(coords[stn]["lat"], "l3s", coords[stn]["lon"]).set_index("time").sst_c
        cache[stn] = ser
        sat_rows.append(dict(station=stn, pixel_id=a["pixel_id"], sat_dist_m=round(a["dist_m"], 1),
                             in_pixel_wet=a["in_pixel_wet"]))
    sat_st = pd.DataFrame(sat_rows)
    sat_st.to_csv(OUT / "s10_station_to_satpixel.csv", index=False)

    day["sat"] = [cache[r.station].get(r.date, np.nan) if r.station in cache else np.nan
                  for r in day.itertuples()]
    paired = day.dropna(subset=["sat"]).merge(
        pd.read_csv(OUT / "s10_pairs_temp_c_day.csv", parse_dates=["date"])[
            ["station", "date", "model"]], on=["station", "date"], how="inner")
    witness = []
    if len(paired) >= 3:
        for who, col in (("μοντέλο 14–21 km", "model"), ("δορυφόρος l3s ~0,3 km", "sat")):
            witness.append(dict(against=who, **stats(paired.temp_c, paired[col], paired.date)))
        pd.DataFrame(witness).round(4).to_csv(OUT / "s10_satellite_witness.csv", index=False)

    res = pd.DataFrame(rows).round(4)
    res.to_csv(OUT / "s10_model_vs_insitu.csv", index=False)
    pd.DataFrame(monthly).round(4).to_csv(OUT / "s10_by_month.csv", index=False)

    print("\nΤΟ ΚΟΣΤΟΣ ΤΟΥ ΥΠΟΚΑΤΑΣΤΑΤΟΥ — όργανο μείον μοντέλο (κελί 14–21 km μακριά):")
    for r in res.itertuples():
        print(f"  {r.parameter:13s} [{r.precision:5s} · {r.model_kind:14s}] n={r.n:>3} "
              f"(N_eff={r.n_eff:>2})  bias {r.bias:+.2f} {r.unit}  MAE {r.mae:.2f}  "
              f"RMSE {r.rmse:.2f}  r {r.r:+.3f}")
        print(f"                σ όργανο {r.sd_obs:.2f} · σ μοντέλο {r.sd_mod:.2f} "
              f"→ το μοντέλο κινείται {r.sd_obs / r.sd_mod:.1f}× λιγότερο")
    if witness:
        w = pd.DataFrame(witness)
        print(f"\nΟ ΔΟΡΥΦΟΡΙΚΟΣ ΜΑΡΤΥΡΑΣ — θερμοκρασία, ΤΑ ΙΔΙΑ {int(w.n.iloc[0])} ζεύγη "
              f"(N_eff={int(w.n_eff.iloc[0])}), pixel σε "
              f"{sat_st.sat_dist_m.min():.0f}–{sat_st.sat_dist_m.max():.0f} m:")
        for r in w.itertuples():
            print(f"  έναντι {r.against:24s} MAE {r.mae:.2f} °C  RMSE {r.rmse:.2f}  r {r.r:+.3f}")
        print("  (l3s = skin ~10 µm έναντι CTD 0,4–1,0 m: μέρος του υπολοίπου ΔΕΝ είναι απόσταση)")
    print("\n  ΔΕΝ είναι «σφάλμα του μοντέλου»: είναι το κόστος του να χρησιμοποιείται κελί "
          "14–21 km\n  μακριά ως υποκατάστατο του μυχού — ό,τι ακριβώς κάνουν σήμερα το "
          "/climate και το /history.")
    print(f"\nCSV → {OUT}/s10_*.csv")


if __name__ == "__main__":
    main()
