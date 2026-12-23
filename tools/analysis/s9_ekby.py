#!/usr/bin/env python3
"""
Τι λένε τα ΟΡΓΑΝΑ του μυχού — και πού διαφωνούν με το μοντέλο.

ΤΟ ΠΛΑΙΣΙΟ. Ως τις 2026-09-09 το έργο απαντούσε τρία ερωτήματα με μοντέλο, επειδή δεν είχε άλλο:
υποξία πυθμένα (E-10), χλωροφύλλη για το Bloom Risk (M-05), pH στο νερό. Και στα τρία το
κοντινότερο υγρό κελί του μοντέλου απέχει **19,5 km** και ο μυχός είναι mask στεριάς. Τα δεδομένα
ΕΚΒΥ (`import_ekby.py`) είναι όργανα **μέσα** στον μυχό: ο κοντινότερος σταθμός στο υποψήφιο
σημείο μας είναι **1,29 km** — δεκαπέντε φορές πιο κοντά από το μοντέλο.

ΤΙ ΑΠΑΝΤΑ ΕΔΩ, ΚΑΙ ΜΕ ΠΟΣΗ ΔΥΝΑΜΗ:
  1. **DO πυθμένα** — 50 προφίλ, 2016–2019. Λίγα, αλλά είναι τα ΜΟΝΑ που υπάρχουν.
  2. **Στρωμάτωση οξυγόνου** — εδώ το μοντέλο και τα όργανα **διαφωνούν στο πρόσημο**, και αυτό
     είναι το εύρημα.
  3. **Χλωροφύλλη** — οι πρώτες μετρημένες τιμές, σε επιφάνεια ΚΑΙ πυθμένα, απέναντι στο `f_temp`
     gate του `21` §2.4 που ως τώρα κρινόταν μόνο από το μοντέλο.

ΤΙ ΔΕΝ ΑΠΑΝΤΑ: τίποτα για το **σημείο μας** ειδικά (ο κοντινότερος σταθμός είναι 1,29 km, όχι 0),
τίποτα για **σήμερα** (η σειρά σταματά 2019), και τίποτα με **στατιστική ισχύ ετών** — 50 προφίλ
σε 10 μήνες δεν είναι κλιματολογία. Κάθε αριθμός εδώ είναι **ΜΕΤΡΗΣΗ ΤΡΙΤΟΥ**, `80` A2.

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/analysis/s9_ekby.py
Έξοδος: data/derived/patterns/s9_*.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

OUT = C.ROOT / "data" / "derived" / "patterns"
SRC = C.ROOT / "data" / "curated" / "ekby_measurements.csv"
HYPOXIA, LOW = 2.0, 2.8          # mg/L — ίδια κατώφλια με το s5 (μοντέλο), ώστε να συγκρίνονται
FTEMP_LO, FTEMP_HI = 18.0, 26.0  # `21` §2.4: το gate του Bloom Risk


def profiles(d: pd.DataFrame) -> pd.DataFrame:
    """Μόνο **πρώτες εμφανίσεις**: τα αντιγραμμένα μπλοκ του `dup_of` (ο Αύγουστος 2021 και ο
    Σεπτέμβριος 2023 κουβαλούν pH/DO/Secchi του προηγούμενου μήνα) μένουν εκτός, αλλιώς μια
    μέτρηση μετριέται δύο φορές και το δείγμα φαίνεται μεγαλύτερο απ' ό,τι είναι.

    ΚΑΙ, από 2026-09-10: εκτός μένουν και οι τιμές με `qc_flag` — οι 5 `do_mg_l` που το δικό τους
    `do_pct` διαψεύδει (`import_ekby.py`, ΕΛΕΓΧΟΣ ΣΥΝΕΠΕΙΑΣ DO). Σήμερα **δεν αλλάζει κανένα
    νούμερο**: το χειρότερο από αυτά (1,13 mg/L, SP1 2023-10-25, 15 m) δεν είναι το βαθύτερο
    σημείο του προφίλ του, οπότε δεν έγινε ποτέ `bottom`. Ο φύλακας μπαίνει **πριν** χρειαστεί:
    μια μελλοντική δειγματοληψία που θα τερματίζει στα 15 m θα το έκανε ελάχιστο πυθμένα και θα
    ανακοίναζε **υποξία που δεν συνέβη**."""
    ctd = d[(d.dataset == "ctd") & (d.parameter != "depth_m")
            & (d.dup_of.isna() | (d.dup_of == ""))
            & (d.qc_flag.isna() | (d.qc_flag == ""))]
    w = ctd.pivot_table(index=["station", "date", "depth_m"], columns="parameter",
                        values="value").reset_index()
    return w


def main() -> None:
    if not SRC.exists():
        sys.exit(f"Λείπει {SRC} — τρέξε πρώτα tools/import/import_ekby.py")
    d = pd.read_csv(SRC)
    OUT.mkdir(parents=True, exist_ok=True)
    w = profiles(d)

    # ── 1. Πυθμένας: το ερώτημα του E-10, με όργανο ───────────────────────────────────
    o2 = w.dropna(subset=["do_mg_l"])
    bot = o2.loc[o2.groupby(["station", "date"]).depth_m.idxmax()].copy()
    sur = o2.loc[o2.groupby(["station", "date"]).depth_m.idxmin()].copy()
    m = bot.merge(sur, on=["station", "date"], suffixes=("_bot", "_sur"))
    m["strat_mgl"] = m.do_mg_l_sur - m.do_mg_l_bot
    m["month"] = pd.to_datetime(m.date).dt.month
    m[["station", "date", "month", "depth_m_bot", "do_mg_l_bot", "do_pct_bot",
       "temp_c_bot", "depth_m_sur", "do_mg_l_sur", "strat_mgl"]].round(3).to_csv(
        OUT / "s9_bottom_oxygen.csv", index=False)

    print(f"── 1. ΟΞΥΓΟΝΟ ΠΥΘΜΕΝΑ — {len(bot)} προφίλ, {o2.date.nunique()} μήνες, "
          f"{o2.station.nunique()} σταθμοί")
    print(f"   βάθος πυθμένα: διάμεσος {bot.depth_m.median():.1f} m, μέγιστο {bot.depth_m.max():.1f} m")
    lo = bot.loc[bot.do_mg_l.idxmin()]          # το % ΤΗΣ ΙΔΙΑΣ γραμμής, όχι το min της στήλης
    print(f"   DO ελάχιστο **{lo.do_mg_l:.2f} mg/L** ({lo.do_pct:.1f} % κορεσμός, {lo.station} "
          f"{lo.date}, {lo.depth_m:.1f} m) · P05 {bot.do_mg_l.quantile(.05):.2f} · "
          f"διάμεσος {bot.do_mg_l.median():.2f}")
    print(f"   κάτω από {HYPOXIA} mg/L (υποξία): **{(bot.do_mg_l < HYPOXIA).sum()}/{len(bot)}** · "
          f"κάτω από {LOW}: {(bot.do_mg_l < LOW).sum()}/{len(bot)} · "
          f"κάτω από 5,0: {(bot.do_mg_l < 5).sum()}/{len(bot)}")

    print(f"\n── 2. ΣΤΡΩΜΑΤΩΣΗ — ΕΔΩ ΤΟ ΜΟΝΤΕΛΟ ΕΧΕΙ ΛΑΘΟΣ ΠΡΟΣΗΜΟ")
    print(f"   ΟΡΓΑΝΟ (επιφ. − πυθμ.): μέση **{m.strat_mgl.mean():+.2f}** mg/L, "
          f"μέγιστη {m.strat_mgl.max():+.2f} — η επιφάνεια είναι **πλουσιότερη**, όπως σε κάθε "
          f"στρωματωμένη λεκάνη")
    print(f"   ΜΟΝΤΕΛΟ (`s5_bottom_seasonal.csv`): −0,50 τον Ιούλιο, −0,66 τον Αύγουστο — "
          f"ο **πυθμένας** πλουσιότερος")
    ms = m.groupby("month").strat_mgl.agg(["mean", "count"]).round(2)
    print("   ανά μήνα (όργανο): " + " ".join(f"{i}:{r['mean']:+.2f}" for i, r in ms.iterrows()))
    ms.to_csv(OUT / "s9_stratification_by_month.csv")

    # ── 3. Χλωροφύλλη: ground truth για το Bloom Risk ─────────────────────────────────
    # ΤΟ ΙΔΙΟ ΦΙΛΤΡΟ dup_of ΠΟΥ ΙΣΧΥΕΙ ΣΤΟ CTD (§2.22): ο Νοέμβριος 2018 είναι αυτούσιο
    # αντίγραφο του Οκτωβρίου 2018 σε 5 σταθμούς. Ως τις 2026-09-10 η χλωροφύλλη δεν
    # φιλτραριζόταν καθόλου, γιατί ο ανιχνευτής κοίταζε μόνο CTD.
    chl = d[(d.dataset == "chlorophyll") & (d.parameter == "chl_a_ug_l")
            & (d.dup_of.isna() | (d.dup_of == ""))].copy()
    chl["month"] = pd.to_datetime(chl.date).dt.month
    print(f"\n── 3. ΧΛΩΡΟΦΥΛΛΗ — {len(chl)} μετρήσεις, {chl.station.nunique()} σταθμοί, "
          f"{chl.date.min()} → {chl.date.max()}")
    print(f"   εύρος {chl.value.min():.2f} – **{chl.value.max():.2f}** µg/L · "
          f"διάμεσος {chl.value.median():.2f} · P90 {chl.value.quantile(.9):.2f}")
    for dc in ("surface", "bottom"):
        g = chl[chl.depth_class == dc]
        if len(g):
            print(f"   {dc:8s} n={len(g):>3} διάμεσος {g.value.median():.2f} µg/L, "
                  f"max {g.value.max():.2f}")
    mm = chl.groupby("month").value.agg(["median", "max", "count"]).round(2)
    mm.to_csv(OUT / "s9_chlorophyll_by_month.csv")
    print("   μηνιαία διάμεσος: " + " ".join(f"{i}:{r['median']:.2f}" for i, r in mm.iterrows()))

    # Το gate του `21` §2.4 δουλεύει σε ΘΕΡΜΟΚΡΑΣΙΑ. Ποιες από τις πραγματικές αιχμές
    # χλωροφύλλης συμβαίνουν μέσα στο παράθυρο 18–26 °C;
    tmp = w.dropna(subset=["temp_c"]).copy()
    tmp["month"] = pd.to_datetime(tmp.date).dt.month
    tsur = tmp.loc[tmp.groupby(["station", "date"]).depth_m.idxmin()]
    mt = tsur.groupby("month").temp_c.median()
    hi = chl[chl.value >= chl.value.quantile(0.9)]
    inside = sum(1 for mo in hi.month if mo in mt.index and FTEMP_LO <= mt[mo] <= FTEMP_HI)
    print(f"\n   **Ο ΕΛΕΓΧΟΣ ΤΟΥ f_temp GATE ({FTEMP_LO:.0f}–{FTEMP_HI:.0f} °C):** από τις "
          f"{len(hi)} υψηλότερες μετρήσεις χλωροφύλλης (P90+), **{inside}** συμβαίνουν σε μήνα με "
          f"διάμεση επιφανειακή θερμοκρασία εντός του gate.")
    print(f"   μηνιαία διάμεση θερμοκρασία επιφάνειας: "
          + " ".join(f"{i}:{v:.1f}" for i, v in mt.round(1).items()))

    # ── 4. pH in situ — υπάρχει, αλλά ΔΕΝ είναι χρησιμοποιήσιμο ως έχει ───────────────
    #
    # Η σημαδούρα της ΠΚΜ δεν έχει pH· αυτό το dataset έχει. Αλλά πριν χαρακτηριστεί «η πρώτη
    # in-situ σειρά pH του έργου», ελέγχεται — και δεν περνά. Το 2016 δίνει **43 % των τιμών
    # πάνω από 9,0** (ως 9,63) και μία στο 3,09, ενώ ο Αύγουστος 2017 και ο Μάιος 2019 είναι
    # στενοί και εύλογοι (8,23–8,55). Η θερμοκρασία και η αλατότητα των ΙΔΙΩΝ φύλλων είναι
    # φυσιολογικές, άρα δεν είναι λάθος στηλών: είναι **το όργανο του 2016**.
    # Το γράφουμε, δεν το διορθώνουμε — ίδια αντιμετώπιση με το pH 9,00 του ΟΛΘ (`80` DA-4).
    ph = w.dropna(subset=["ph"]).copy()
    ph["year"] = ph.date.str[:4]
    ph["plausible"] = ph.ph.between(7.0, 9.0)
    print(f"\n── 4. pH IN SITU — {len(ph):,} μετρήσεις· **ΣΗΜΑΙΝΕΤΑΙ SUSPECT, ΔΕΝ ΧΡΗΣΙΜΟΠΟΙΕΙΤΑΙ**")
    g = ph.groupby("year").agg(n=("ph", "size"), lo=("ph", "min"), hi=("ph", "max"),
                               med=("ph", "median"), pct_out=("plausible", lambda x: 100 * (~x).mean()))
    for y, r in g.round(2).iterrows():
        print(f"   {y}: n={int(r.n):>3}  {r.lo:.2f}–{r.hi:.2f}  διάμεσος {r.med:.2f}  "
              f"**{r.pct_out:.0f} % εκτός 7,0–9,0**")
    g.round(3).to_csv(OUT / "s9_ph_quality.csv")
    print(f"   Η θερμοκρασία/αλατότητα των ίδιων φύλλων είναι φυσιολογικές ⇒ όργανο, όχι στήλες.")
    print(f"   (ΟΛΘ 2014–2024, εργαστήριο: 7,87 – 9,00, διάμεσος 8,20 — `70` §8.2· ίδια σήμανση)")

    # ── 5. Σταθμοί + σύνοψη, ΓΙΑ ΤΗ ΣΕΛΙΔΑ ────────────────────────────────────────────
    # Οι σελίδες διαβάζουν μόνο από `data/derived/patterns/` (`patternsCsv.ts`). Ό,τι θα δείξει
    # το `/point` γράφεται εδώ ως CSV, ώστε **κανένας αριθμός να μη γραφτεί με το χέρι** στο app.
    st = pd.read_csv(C.ROOT / "data" / "curated" / "ekby_stations.csv")
    used = set(d.station.unique())
    st["has_data"] = st.station.isin(used)
    st.sort_values("km_from_site").to_csv(OUT / "s9_stations.csv", index=False)

    chl_s = chl[chl.depth_class == "surface"]
    chl_b = chl[chl.depth_class == "bottom"]
    summary = [
        ("n_rows_total", len(d), "γραμμές"),
        ("n_stations_with_coords", len(st), "σταθμοί"),
        ("nearest_station_km", float(st.km_from_site.min()), "km"),
        ("nearest_station", st.loc[st.km_from_site.idxmin(), "station"], ""),
        ("farthest_station_km", float(st.km_from_site.max()), "km"),
        ("ctd_first", w.date.min(), ""), ("ctd_last", w.date.max(), ""),
        ("n_bottom_profiles", len(bot), "προφίλ"),
        ("bottom_depth_median_m", float(bot.depth_m.median()), "m"),
        ("bottom_depth_max_m", float(bot.depth_m.max()), "m"),
        ("bottom_do_min_mgl", float(lo.do_mg_l), "mg/L"),
        ("bottom_do_min_pct", float(lo.do_pct), "%"),
        ("bottom_do_median_mgl", float(bot.do_mg_l.median()), "mg/L"),
        ("n_hypoxic_profiles", int((bot.do_mg_l < HYPOXIA).sum()), "προφίλ"),
        ("n_below_5_mgl", int((bot.do_mg_l < 5).sum()), "προφίλ"),
        ("strat_mean_mgl", float(m.strat_mgl.mean()), "mg/L"),
        ("strat_max_mgl", float(m.strat_mgl.max()), "mg/L"),
        ("strat_months_positive", int((ms["mean"] > 0).sum()), f"από {len(ms)}"),
        ("chl_n", len(chl), "μετρήσεις"),
        ("chl_min_ug_l", float(chl.value.min()), "µg/L"),
        ("chl_max_ug_l", float(chl.value.max()), "µg/L"),
        ("chl_median_ug_l", float(chl.value.median()), "µg/L"),
        ("chl_surface_median_ug_l", float(chl_s.value.median()), "µg/L"),
        ("chl_bottom_median_ug_l", float(chl_b.value.median()), "µg/L"),
        ("chl_first", chl.date.min(), ""), ("chl_last", chl.date.max(), ""),
        ("ph_n", len(ph), "μετρήσεις"),
        ("ph_2016_pct_implausible", float(g.loc["2016", "pct_out"]), "%"),
    ]
    pd.DataFrame(summary, columns=["key", "value", "unit"]).to_csv(
        OUT / "s9_summary.csv", index=False)
    print(f"\nCSV → {OUT}/s9_*.csv (5 αρχεία, μαζί με s9_summary.csv για τη σελίδα)")


if __name__ == "__main__":
    main()
