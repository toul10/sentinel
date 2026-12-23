#!/usr/bin/env python3
"""
Περιφερειακό πλαίσιο: ο μυχός απέναντι στη σημαδούρα Άθως του ΕΛΚΕΘΕ (ανοιχτός Β. Αιγαίος).

ΔΥΟ ΕΡΩΤΗΣΕΙΣ, ΚΑΙ ΜΟΝΟ ΑΥΤΕΣ (docs/24 §2.107, §2.108 — «Τι έχουμε μάθει» του /method):

  Α. ΘΕΡΜΟΚΡΑΣΙΑ — είναι οι ανωμαλίες του μυχού εν μέρει περιφερειακές;
     Μυχός   = `data/derived/sst_target_history.csv` (L3S 1 km, ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ, skin). ΜΟΝΟ ανάγνωση, και
               ΜΟΝΟ ημέρες με `pixel_km` ≤ 2: η σειρά παίρνει το κοντινότερο καθαρό pixel, που με σύννεφα
               μπορεί να είναι έξω από τον μυχό. Ως 2026-12-22 έμπαιναν όλες (docs/50 D-61). Κλειστή
               περίοδος ως GULF_LAST: η σειρά μεγαλώνει κάθε μέρα, το εύρημα όχι.
     Άθως    = `TEMP` στο επίπεδο DEPH = 1 m, QC ∈ {1, 2}, ημερήσιος μέσος (ημερομηνία UTC).
     Εποχικός κύκλος: 2 ετήσιες αρμονικές, OLS, **η καθεμία σειρά στο δικό της ρεκόρ**, σε συνεχή
     χρόνο (ίδιος ορισμός με το `s2_sat_validation._harmonic_resid`). Ευαισθησία: φάση ανά
     day-of-year. Όλα τα στατιστικά στις ΚΟΙΝΕΣ ημέρες· τα p90 υπολογίζονται επίσης στις κοινές ημέρες.

  Β. ΟΞΥΓΟΝΟ — το χαμηλό οξυγόνο πυθμένα του κόλπου εμφανίζεται και ανοιχτά;
     Κόλπος  = `data/curated/ekby_measurements.csv`, CTD `do_mg_l`, `dup_of` και `qc_flag` κενά,
               βαθύτερο δείγμα ανά (σταθμός, ημερομηνία) — ο ίδιος ορισμός με το `s9_ekby.py`, και το
               script ΣΠΑΕΙ αν τα πλήθη/το ελάχιστο διαφέρουν από το `s9_summary.csv`.
     Άθως    = `DOX1` (ml/l × 1,429 → mg/L) στα 20/50/75/100 m, QC ∈ {1, 2}, κάθε εγγραφή.

ΕΠΙΦΥΛΑΞΕΙΣ ΠΟΥ ΤΑΞΙΔΕΥΟΥΝ ΜΑΖΙ (γράφονται και στο JSON): skin δορυφόρου ≠ θερμόμετρο 1 m · 168 km
απόσταση · η Άθως σταματά το 2022 · συσχέτιση ≠ αιτιότητα · στο οξυγόνο: άλλα βάθη (20–100 m ανοιχτά
έναντι πυθμένα ≤22 m), άλλες περίοδοι, όχι σύγκριση ίδιου βάθους.

ARGO 6903298: τα αρχεία καταγράφονται (sha256, προέλευση) αλλά ΔΕΝ χρησιμοποιούνται στα Α/Β. Ό,τι
περιγραφικό βγαίνει από αυτά μπαίνει ΜΟΝΟ στο `exploratory_not_on_site` και δεν έχει γραμμή στο §2.

ΧΡΗΣΗ (από τη ρίζα του repo):
  tools/copernicus/.venv/bin/python tools/analysis/regional_context.py            # υπολογισμός
  tools/copernicus/.venv/bin/python tools/analysis/regional_context.py --fetch    # ξανακατέβασμα + υπολογισμός
Το `--fetch` ΑΝΤΙΚΑΘΙΣΤΑ τα αρχεία εισόδου: τα sha256 του JSON αλλάζουν αν η πηγή ανανεώθηκε.
Χωρίς timestamp στο JSON — ίδια αρχεία ⇒ byte-identical έξοδος.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

import common as C

ROOT = C.ROOT
REL = lambda p: str(Path(p).relative_to(ROOT))  # noqa: E731

INSITU_DIR = ROOT / "data" / "external" / "copernicus" / "insitu"
ATHOS = INSITU_DIR / "MO_TS_MO_ATHOS.nc"
GULF = ROOT / "data" / "derived" / "sst_target_history.csv"
EKBY = ROOT / "data" / "curated" / "ekby_measurements.csv"
S9 = ROOT / "data" / "derived" / "patterns" / "s9_summary.csv"
ARGO_DIR = ROOT / "data" / "external" / "argo" / "6903298"
ARGO_FILES = ["6903298_meta.nc", "6903298_prof.nc"]
OUT = ROOT / "data" / "derived" / "research" / "regional_context.json"
CMD = "tools/copernicus/.venv/bin/python tools/analysis/regional_context.py"

CMEMS = dict(
    dataset_id="cmems_obs-ins_med_phybgcwav_mynrt_na_irr",
    dataset_part="history",
    filter="*MO_TS_MO_ATHOS.nc",
    licence="https://marine.copernicus.eu/user-corner/service-commitments-and-licence",
)
ARGO_URL = "https://data-argo.ifremer.fr/dac/coriolis/6903298/"

REF_LAT, REF_LON = C.TARGETS["inner"]          # 40,616 N / 22,936 E — σημείο αναφοράς του μυχού
GULF_MAX_KM = 2.0                              # «περιοχή μυχού» — ίδιος ορισμός με το AREA_RADIUS_KM του s4_mychos.py
GULF_LAST = "2026-08-31"
QC_OK = (1, 2)                                 # good_data, probably_good_data
SST_DEPTH_M = 1.0
DOX_DEPTHS_M = (20.0, 50.0, 75.0, 100.0)
ML_L_TO_MG_L = 1.429                           # 1 ml O₂ ≈ 1,429 mg (πυκνότητα O₂ σε STP)
MONTH_MIN_COMMON_DAYS = 8
PCTL = 90
O2_THRESHOLDS = (4.0, 2.0)                     # mg/L· το 2,0 είναι το κατώφλι υποξίας του s9/s5
YEAR_DAYS = 365.25


# ─────────────────────────────────────────────────────────────── βοηθητικά
def sha256(f: Path) -> str:
    h = hashlib.sha256()
    with open(f, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_manifest(folder: Path, names: list[str]) -> Path:
    """Ίδιο σχήμα με το `data/external/seadatanet/MANIFEST.csv`: file,bytes,sha256 — τοπικό στον φάκελο."""
    rows = ["file,bytes,sha256"] + [f"{n},{(folder / n).stat().st_size},{sha256(folder / n)}" for n in names]
    out = folder / "MANIFEST.csv"
    out.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return out


def iso(t) -> str:
    t = pd.Timestamp(t)
    return t.strftime("%Y-%m-%d") if t == t.normalize() else t.strftime("%Y-%m-%dT%H:%M:%S")


def fl(x) -> float:
    x = float(x)
    if not np.isfinite(x):
        raise ValueError("μη πεπερασμένη τιμή — δεν γράφεται NaN στο artefact")
    return x


# ─────────────────────────────────────────────────────────────── --fetch
def fetch() -> None:
    before = {p: sha256(p) for p in [ATHOS] + [ARGO_DIR / n for n in ARGO_FILES] if p.exists()}
    cli = Path(sys.executable).with_name("copernicusmarine")
    cmd = [str(cli), "get", "--dataset-id", CMEMS["dataset_id"], "--dataset-part", CMEMS["dataset_part"],
           "--filter", CMEMS["filter"], "--output-directory", str(INSITU_DIR), "--no-directories",
           "--overwrite"]
    print("fetch:", " ".join(cmd))
    INSITU_DIR.mkdir(parents=True, exist_ok=True)
    subprocess.run(cmd, check=True)
    ARGO_DIR.mkdir(parents=True, exist_ok=True)
    for n in ARGO_FILES:
        tmp = ARGO_DIR / (n + ".part")
        print(f"fetch: {ARGO_URL}{n}")
        urllib.request.urlretrieve(ARGO_URL + n, tmp)
        tmp.replace(ARGO_DIR / n)
    for p, h in before.items():
        now = sha256(p)
        print(f"   {REL(p)}: {'αμετάβλητο' if now == h else f'ΑΛΛΑΞΕ {h[:12]} → {now[:12]}'}")


# ─────────────────────────────────────────────────────────────── Άθως
def athos_level(ds: xr.Dataset, var: str, depth_m: float) -> pd.Series:
    """Μία στήλη (TIME) στο επίπεδο DEPH == depth_m, μόνο QC ∈ {1,2} (και TIME_QC ∈ {1,2})."""
    deph = ds["DEPH"].values
    if deph.ndim != 1:
        raise ValueError("DEPH δεν είναι μονοδιάστατο — άλλαξε η δομή του αρχείου")
    j = np.where(deph == depth_m)[0]
    if len(j) != 1:
        raise ValueError(f"DEPH = {depth_m} m: {len(j)} επίπεδα")
    v = ds[var].values[:, j[0]]
    q = ds[f"{var}_QC"].values[:, j[0]]
    tq = ds["TIME_QC"].values
    ok = np.isfinite(v) & np.isin(q, QC_OK) & np.isin(tq, QC_OK)
    return pd.Series(v[ok].astype(float), index=pd.to_datetime(ds["TIME"].values[ok]))


def harmonic(s: pd.Series, phase: str = "continuous") -> tuple[pd.Series, dict]:
    """2 ετήσιες αρμονικές, OLS, στο ρεκόρ της ίδιας της σειράς. Επιστρέφει ανωμαλία και συντελεστές."""
    if phase == "continuous":
        t = ((s.index - pd.Timestamp("1970-01-01")) / pd.Timedelta(days=1)).to_numpy(float)
    else:  # day-of-year (ευαισθησία)
        t = (s.index.dayofyear.to_numpy() - 1).astype(float)
    w = 2 * np.pi / YEAR_DAYS
    X = np.column_stack([np.ones_like(t), np.cos(w * t), np.sin(w * t), np.cos(2 * w * t), np.sin(2 * w * t)])
    beta, *_ = np.linalg.lstsq(X, s.to_numpy(float), rcond=None)
    fit = dict(mean_c=fl(beta[0]), amplitude_h1_c=fl(np.hypot(beta[1], beta[2])),
               amplitude_h2_c=fl(np.hypot(beta[3], beta[4])), n_days_fit=int(len(s)),
               first=iso(s.index.min()), last=iso(s.index.max()))
    return s - X @ beta, fit


def anomaly_stats(gulf: pd.Series, athos: pd.Series, phase: str) -> dict:
    ga, gfit = harmonic(gulf, phase)
    aa, afit = harmonic(athos, phase)
    common = ga.index.intersection(aa.index).sort_values()
    x, y = ga[common].to_numpy(), aa[common].to_numpy()
    df = pd.DataFrame({"g": x, "a": y}, index=common)
    mon = df.groupby(common.to_period("M")).agg(n=("g", "size"), g=("g", "mean"), a=("a", "mean"))
    mon = mon[mon.n >= MONTH_MIN_COMMON_DAYS]
    gp, ap = np.percentile(x, PCTL), np.percentile(y, PCTL)
    hot = x > gp
    return dict(
        gulf_fit=gfit, athos_fit=afit,
        common=dict(n_days=int(len(common)), first=iso(common.min()), last=iso(common.max())),
        daily_anomaly_r=fl(np.corrcoef(x, y)[0, 1]),
        monthly=dict(min_common_days=MONTH_MIN_COMMON_DAYS, n_months=int(len(mon)),
                     anomaly_r=fl(np.corrcoef(mon.g, mon.a)[0, 1])),
        extremes=dict(percentile=PCTL, basis="κοινές ημέρες",
                      gulf_p90_anomaly_c=fl(gp), athos_p90_anomaly_c=fl(ap),
                      n_days_gulf_above_p90=int(hot.sum()),
                      share_athos_anomaly_positive_given_gulf_above_p90=fl((y[hot] > 0).mean()),
                      share_athos_above_own_p90_given_gulf_above_p90=fl((y[hot] > ap).mean()),
                      n_days_athos_positive_given_gulf_above_p90=int((y[hot] > 0).sum()),
                      n_days_athos_above_own_p90_given_gulf_above_p90=int((y[hot] > ap).sum())),
    ), common


def heat_regional(ds: xr.Dataset) -> dict:
    g = pd.read_csv(GULF, parse_dates=["date"])
    n_all = int((g["date"] <= GULF_LAST).sum())
    g = g[(g["date"] <= GULF_LAST) & (g["pixel_km"] <= GULF_MAX_KM)]
    sources = sorted(g["source"].unique().tolist())
    gulf = g.set_index("date")["sst_c"].astype(float).sort_index()
    if gulf.index.has_duplicates:
        raise ValueError(f"{REL(GULF)}: διπλές ημερομηνίες")
    raw = athos_level(ds, "TEMP", SST_DEPTH_M)
    athos = raw.groupby(raw.index.normalize()).mean().sort_index()

    main, common = anomaly_stats(gulf, athos, "continuous")
    sens, _ = anomaly_stats(gulf, athos, "day_of_year")

    diff = gulf[common] - athos[common]
    by_m = diff.groupby(common.month).agg(["median", "size"])
    months = [dict(month=int(m), n_days=int(r["size"]), median_c=fl(r["median"])) for m, r in by_m.iterrows()]
    lo = min(months, key=lambda r: r["median_c"])
    hi = max(months, key=lambda r: r["median_c"])

    return dict(
        definition=dict(
            gulf=f"{REL(GULF)} · sst_c · source {sources} (L3S 1 km, skin) · μόνο pixel_km ≤ {GULF_MAX_KM:g}, ως {GULF_LAST}",
            gulf_days=dict(within_max_km=int(len(gulf)), in_series=n_all),
            athos=f"TEMP, DEPH = {SST_DEPTH_M:g} m, QC ∈ {list(QC_OK)}, ημερήσιος μέσος σε ημερομηνία UTC",
            seasonal_cycle="2 ετήσιες αρμονικές (OLS) στο δικό της ρεκόρ κάθε σειράς, συνεχής χρόνος, ω = 2π/365,25 ημέρες",
            statistics="στις κοινές ημέρες· μηνιαίοι μέσοι ανωμαλίας μόνο σε μήνες με ≥ 8 κοινές ημέρες· "
                       "p90 κάθε σειράς στις κοινές ημέρες",
            median_difference="μυχός − Άθως, ωμές θερμοκρασίες, διάμεσος των ημερήσιων διαφορών ανά ημερολογιακό μήνα",
        ),
        athos_1m=dict(n_records_qc_ok=int(len(raw)), n_days=int(len(athos)),
                      first=iso(athos.index.min()), last=iso(athos.index.max())),
        **main,
        median_diff_gulf_minus_athos_by_month=months,
        median_diff_coldest_month=lo,
        median_diff_warmest_month=hi,
        sensitivity_day_of_year_phase={k: sens[k] for k in ("daily_anomaly_r", "monthly", "extremes")},
        caveats=[
            "δορυφόρος skin (~10 µm) στον μυχό έναντι θερμομέτρου 1 m στη σημαδούρα — άλλο μέγεθος",
            "168 km απόσταση, ανοιχτός Βόρειος Αιγαίος έναντι κλειστού μυχού",
            "η σειρά 1 m της Άθως τελειώνει 2022-10-29 (το αρχείο 2022-11-26)· δεν λέει τίποτα για μετά",
            "συσχέτιση, όχι αιτιότητα: κοινός καιρός/εποχή μπορεί να οδηγεί και τις δύο",
        ],
    )


# ─────────────────────────────────────────────────────────────── οξυγόνο
def ekby_bottom() -> dict:
    d = pd.read_csv(EKBY, low_memory=False)
    empty = lambda c: d[c].isna() | (d[c].astype(str) == "")  # noqa: E731
    c = d[(d.dataset == "ctd") & (d.parameter == "do_mg_l") & empty("dup_of") & empty("qc_flag")]
    w = c.groupby(["station", "date", "depth_m"]).value.mean().reset_index().dropna(subset=["value"])
    bot = w.loc[w.groupby(["station", "date"]).depth_m.idxmax()].sort_values(["date", "station"])
    lo = bot.loc[bot.value.idxmin()]

    # Ο ίδιος ορισμός με το s9_ekby.py — αν αποκλίνει, ΣΠΑΕΙ (δεν τυπώνονται δύο «214»).
    s9 = pd.read_csv(S9).set_index("key")["value"]
    checks = {"n_bottom_profiles": (len(bot), int(s9["n_bottom_profiles"])),
              "bottom_do_min_mgl": (float(lo.value), float(s9["bottom_do_min_mgl"])),
              "n_hypoxic_profiles": (int((bot.value < 2.0).sum()), int(s9["n_hypoxic_profiles"]))}
    bad = {k: v for k, v in checks.items() if abs(v[0] - v[1]) > 1e-9}
    if bad:
        raise SystemExit(f"ΕΚΒΥ: απόκλιση από το {REL(S9)}: {bad}")

    below = {f"n_profiles_below_{t:g}_mg_l": int((bot.value < t).sum()) for t in O2_THRESHOLDS}
    b4 = bot[bot.value < O2_THRESHOLDS[0]].sort_values("value")
    return dict(
        definition=f"{REL(EKBY)} · dataset ctd · do_mg_l · dup_of και qc_flag κενά · βαθύτερο δείγμα ανά "
                   "(station, date) — ίδιο με το s9_ekby.py, ελεγμένο απέναντι στο s9_summary.csv",
        n_profiles=int(len(bot)), first=str(bot.date.min()), last=str(bot.date.max()),
        years=[int(str(bot.date.min())[:4]), int(str(bot.date.max())[:4])],
        max_depth_m=fl(bot.depth_m.max()), median_depth_m=fl(bot.depth_m.median()),
        min_mg_l=fl(lo.value), min_station=str(lo.station), min_date=str(lo.date),
        min_month=int(str(lo.date)[5:7]), min_depth_m=fl(lo.depth_m),
        **below,
        profiles_below_4_mg_l=[dict(station=str(r.station), date=str(r.date), depth_m=fl(r.depth_m),
                                    do_mg_l=fl(r.value)) for r in b4.itertuples()],
        note="«βαθύτερο δείγμα» δεν είναι πάντα κοντά στον πυθμένα: ένα από τα προφίλ < 4 mg/L τελειώνει στα ~2 m",
        s9_crosscheck="ok",
    )


def athos_oxygen(ds: xr.Dataset) -> dict:
    depths, allv = [], []
    for dm in DOX_DEPTHS_M:
        s = athos_level(ds, "DOX1", dm) * ML_L_TO_MG_L
        allv.append(pd.DataFrame({"v": s.to_numpy(), "t": s.index, "depth_m": dm}))
        depths.append(dict(
            depth_m=dm, n_records=int(len(s)), first=iso(s.index.min()), last=iso(s.index.max()),
            min_mg_l=fl(s.min()), min_time=iso(s.idxmin()), p01_mg_l=fl(s.quantile(0.01)),
            median_mg_l=fl(s.median()),
            **{f"n_below_{t:g}_mg_l": int((s < t).sum()) for t in O2_THRESHOLDS},
        ))
    a = pd.concat(allv, ignore_index=True)
    lo = a.loc[a.v.idxmin()]
    return dict(
        definition=f"DOX1 (ml/l) × {ML_L_TO_MG_L} → mg/L, DEPH ∈ {[f'{d:g}' for d in DOX_DEPTHS_M]} m, "
                   f"QC ∈ {list(QC_OK)}, κάθε εγγραφή (όχι ημερήσιος μέσος)",
        conversion_ml_l_to_mg_l=ML_L_TO_MG_L,
        by_depth=depths,
        overall=dict(n_records=int(len(a)), first=iso(a.t.min()), last=iso(a.t.max()),
                     min_mg_l=fl(lo.v), min_depth_m=fl(lo.depth_m), min_time=iso(lo.t),
                     **{f"n_below_{t:g}_mg_l": int((a.v < t).sum()) for t in O2_THRESHOLDS}),
    )


# ─────────────────────────────────────────────────────────────── Argo (ΜΟΝΟ καταγραφή)
def argo_exploratory() -> dict:
    p = xr.open_dataset(ARGO_DIR / "6903298_prof.nc")
    m = xr.open_dataset(ARGO_DIR / "6903298_meta.nc")
    def b(v) -> str:  # χαρακτήρες Argo: bytes (S/object) → καθαρό str
        x = np.asarray(v).item()
        return (x.decode(errors="replace") if isinstance(x, (bytes, np.bytes_)) else str(x)).strip()
    juld = pd.to_datetime(p["JULD"].values)

    def pick(var):  # ADJUSTED όπου υπάρχει, αλλιώς το ωμό — με το αντίστοιχο QC
        adj, adjq = p[f"{var}_ADJUSTED"].values, p[f"{var}_ADJUSTED_QC"].values.astype(str)
        raw, rawq = p[var].values, p[f"{var}_QC"].values.astype(str)
        use = np.isfinite(adj)
        val, q = np.where(use, adj, raw), np.where(use, adjq, rawq)
        return np.where(np.isin(q, ["1", "2"]), val, np.nan)

    pres, temp, psal = pick("PRES"), pick("TEMP"), pick("PSAL")
    t400 = []
    for i in range(pres.shape[0]):
        ok = np.isfinite(pres[i]) & np.isfinite(temp[i])
        if not ok.any():
            continue
        k = np.argmin(np.abs(pres[i][ok] - 400.0))
        if abs(pres[i][ok][k] - 400.0) <= 25.0:
            t400.append((juld[i].year, float(temp[i][ok][k])))
    t4 = pd.DataFrame(t400, columns=["year", "t"]).groupby("year").t.agg(["mean", "size"])
    surf = np.where(pres <= 10.0, psal, np.nan)
    has = np.isfinite(surf).any(axis=1)                    # προφίλ χωρίς τιμή ≤ 10 dbar μένουν έξω
    smin = np.full(surf.shape[0], np.inf)
    smin[has] = np.nanmin(surf[has], axis=1)
    i = int(np.argmin(smin))
    return dict(
        status="ΔΙΕΡΕΥΝΗΤΙΚΟ — δεν εμφανίζεται στο site, δεν έχει γραμμή στο docs/24 §2, δεν χρησιμοποιείται στα Α/Β",
        argo_6903298=dict(
            # ΚΑΝΕΝΑ ΟΝΟΜΑ ΦΥΣΙΚΟΥ ΠΡΟΣΩΠΟΥ σε tracked αρχείο (docs/24 §2.45): το PI_NAME ΔΕΝ γράφεται.
            source=ARGO_URL, platform_type=b(m["PLATFORM_TYPE"].values),
            institution=b(m["OPERATING_INSTITUTION"].values), launch=b(m["LAUNCH_DATE"].values),
            n_profiles=int(p.sizes["N_PROF"]), first=iso(juld.min()), last=iso(juld.max()),
            lat_range=[fl(np.nanmin(p["LATITUDE"])), fl(np.nanmax(p["LATITUDE"]))],
            lon_range=[fl(np.nanmin(p["LONGITUDE"])), fl(np.nanmax(p["LONGITUDE"]))],
            temp_near_400dbar_by_year=[dict(year=int(y), mean_c=fl(r["mean"]), n_profiles=int(r["size"]))
                                       for y, r in t4.iterrows()],
            min_surface_psal=dict(value=fl(smin[i]), time=iso(juld[i]), lat=fl(p["LATITUDE"].values[i]),
                                  lon=fl(p["LONGITUDE"].values[i]), max_pres_dbar=10.0),
            caveat="ένας πλωτήρας που μετακινείται· καμία τάση ή υδάτινη μάζα δεν ισχυρίζεται από αυτά",
        ),
    )


# ─────────────────────────────────────────────────────────────── main
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("--fetch", action="store_true", help="ξανακατέβασμα Άθως (copernicusmarine) και Argo πριν τον υπολογισμό")
    args = ap.parse_args()
    if args.fetch:
        fetch()

    inputs = [ATHOS, GULF, EKBY, S9] + [ARGO_DIR / n for n in ARGO_FILES]
    missing = [REL(f) for f in inputs if not f.exists()]
    if missing:
        sys.exit(f"Λείπουν: {missing} — τρέξε με --fetch (Άθως/Argo) ή τα scripts που τα παράγουν")

    ds = xr.open_dataset(ATHOS)
    lat, lon = float(ds["LATITUDE"].values), float(ds["LONGITUDE"].values)
    athos_meta = dict(
        platform_code=str(ds.attrs.get("platform_code")), wmo_platform_code=str(ds.attrs.get("wmo_platform_code")),
        institution=str(ds.attrs.get("institution")), source=str(ds.attrs.get("source")),
        lat=lat, lon=lon, distance_km_from_reference=fl(C.dist_km(REF_LAT, REF_LON, lat, lon)),
        time_coverage_start=str(ds.attrs.get("time_coverage_start")),
        time_coverage_end=str(ds.attrs.get("time_coverage_end")),
        date_modified=str(ds.attrs.get("date_modified")),
        dataset_id=CMEMS["dataset_id"], dataset_part=CMEMS["dataset_part"], file_filter=CMEMS["filter"],
        licence=str(ds.attrs.get("license", CMEMS["licence"])),
        citation=str(ds.attrs.get("citation", "")),  # το κείμενο απόδοσης που ζητά η άδεια, αυτολεξεί από το αρχείο
        source_label="IN-SITU ΜΕΤΡΗΣΗ ΤΡΙΤΟΥ (ΕΛΚΕΘΕ) μέσω Copernicus Marine",
    )

    heat = heat_regional(ds)
    oxy = dict(
        ekby_bottom=ekby_bottom(),
        athos_dox1=athos_oxygen(ds),
        caveats=[
            "βάθη 20–100 m σε ανοιχτή θάλασσα έναντι πυθμένα ≤ 22 m στον κόλπο",
            "διαφορετικές περίοδοι (ΕΚΒΥ 2016–2023 μηνιαία · Άθως 2008 – αρχές 2022 ωριαία/τριωριαία)",
            "όχι σύγκριση ίδιου βάθους: δείχνει ότι ο ανοιχτός Β. Αιγαίος δεν έδειξε χαμηλό οξυγόνο, όχι γιατί το δείχνει ο κόλπος",
            "η Άθως απέχει 168 km από το σημείο αναφοράς",
        ],
    )

    manifests = [REL(write_manifest(INSITU_DIR, [ATHOS.name])), REL(write_manifest(ARGO_DIR, ARGO_FILES))]
    rec = dict(
        script="tools/analysis/regional_context.py",
        command=CMD,
        fetch_command=CMD + " --fetch",
        inputs={REL(f): sha256(f) for f in inputs},
        external_manifests=manifests,
        reference_point=dict(lat=REF_LAT, lon=REF_LON, name="Νέα Παραλία / μυχός (common.TARGETS['inner'])"),
        athos=athos_meta,
        heat_regional=heat,
        oxygen_offshore=oxy,
        exploratory_not_on_site=argo_exploratory(),
    )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rec, ensure_ascii=False, indent=1, allow_nan=False) + "\n", encoding="utf-8")

    # ── περίληψη ──
    h, e, a = heat, oxy["ekby_bottom"], oxy["athos_dox1"]
    x = h["extremes"]
    print(f"Άθως {athos_meta['platform_code']} (WMO {athos_meta['wmo_platform_code']}) · "
          f"{athos_meta['distance_km_from_reference']:.1f} km από {REF_LAT} N / {REF_LON} E")
    print("── Α. ΘΕΡΜΟΚΡΑΣΙΑ (μυχός L3S skin έναντι Άθως 1 m)")
    print(f"   κοινές ημέρες {h['common']['n_days']} ({h['common']['first']} → {h['common']['last']})")
    print(f"   r ημερήσιων ανωμαλιών {h['daily_anomaly_r']:.4f} · r μηνιαίων {h['monthly']['anomaly_r']:.4f} "
          f"σε {h['monthly']['n_months']} μήνες (≥{MONTH_MIN_COMMON_DAYS} ημέρες)")
    print(f"   μυχός > p90 ({x['n_days_gulf_above_p90']} ημέρες): Άθως > 0 σε "
          f"{x['share_athos_anomaly_positive_given_gulf_above_p90']:.4f} · Άθως > δικό της p90 σε "
          f"{x['share_athos_above_own_p90_given_gulf_above_p90']:.4f}")
    print(f"   πλάτος 1ης αρμονικής: μυχός {h['gulf_fit']['amplitude_h1_c']:.3f} °C · Άθως {h['athos_fit']['amplitude_h1_c']:.3f} °C")
    print("   διάμεσος (μυχός − Άθως) ανά μήνα: " +
          " ".join(f"{r['month']}:{r['median_c']:+.2f}" for r in h["median_diff_gulf_minus_athos_by_month"]))
    s = h["sensitivity_day_of_year_phase"]
    print(f"   ευαισθησία (φάση doy): r {s['daily_anomaly_r']:.4f} · μηνιαίο {s['monthly']['anomaly_r']:.4f} · "
          f"{s['extremes']['share_athos_anomaly_positive_given_gulf_above_p90']:.4f} / "
          f"{s['extremes']['share_athos_above_own_p90_given_gulf_above_p90']:.4f}")
    print("── Β. ΟΞΥΓΟΝΟ")
    print(f"   ΕΚΒΥ: {e['n_profiles']} προφίλ {e['first']} → {e['last']}, ≤{e['max_depth_m']:.3f} m · ελάχιστο "
          f"{e['min_mg_l']:.2f} mg/L ({e['min_station']} {e['min_date']}, {e['min_depth_m']:g} m) · "
          f"<4: {e['n_profiles_below_4_mg_l']} · <2: {e['n_profiles_below_2_mg_l']}")
    for r in a["by_depth"]:
        print(f"   Άθως {r['depth_m']:>5g} m: n {r['n_records']:>6} {r['first']} → {r['last']} · ελάχιστο "
              f"{r['min_mg_l']:.3f} mg/L ({r['min_time']}) · p01 {r['p01_mg_l']:.3f} · <4: {r['n_below_4_mg_l']}")
    o = a["overall"]
    print(f"   Άθως συνολικά: ελάχιστο {o['min_mg_l']:.3f} mg/L στα {o['min_depth_m']:g} m ({o['min_time']}) · "
          f"<4: {o['n_below_4_mg_l']} · <2: {o['n_below_2_mg_l']}")
    print(f"→ {REL(OUT)} · manifests: {', '.join(manifests)}")


if __name__ == "__main__":
    main()
