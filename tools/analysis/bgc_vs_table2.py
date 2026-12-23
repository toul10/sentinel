#!/usr/bin/env python3
"""
Table 2 (παρατήρηση, ακρίβεια ημέρας) ↔ MEDSEA BGC (μοντέλο, 4,2 km) — επικύρωση.

Η ΕΡΩΤΗΣΗ: **περιέχει το BGC χρησιμοποιήσιμη ΤΟΠΙΚΗ πληροφορία για την παρατηρούμενη
κατάσταση;** Όχι «είναι σωστό». Τέσσερις πιθανές απαντήσεις, και διαλέγουμε με μέτρηση:
USABLE AS FEATURE · GRADIENT ONLY · SEASONAL CONTEXT ONLY · NO LOCAL SKILL.

ΟΙ ΚΑΝΟΝΕΣ ΔΗΛΩΝΟΝΤΑΙ ΠΡΙΝ ΔΟΥΜΕ ΑΠΟΤΕΛΕΣΜΑ — αλλιώς διαλέγουμε την ανοχή που κολακεύει:
  • ΠΡΩΤΕΥΩΝ κανόνας: **ίδια ημέρα**, **πλησιέστερο υγρό κελί** στον σταθμό, **επιφάνεια**.
  • Δευτερεύοντες, ΜΟΝΟ ως ευαισθησία: ±1 και ±3 ημέρες.
  • Βάθος: το μοναδικό επίπεδο του μοντέλου είναι **1,018 m**· ο Table 2 δειγματίζει **~1 m**.
    Συμβατό, χωρίς παρεμβολή.

ΜΟΝΑΔΕΣ — ΚΑΜΙΑ ΜΕΤΑΤΡΟΠΗ ΔΕΝ ΓΙΝΕΤΑΙ, ΚΑΙ ΓΙ' ΑΥΤΟ ΕΠΙΤΡΕΠΕΤΑΙ Η ΣΥΓΚΡΙΣΗ:
  no3/po4/nh4 μοντέλου = **mmol m⁻³** · Table 2 = **µmol L⁻¹** → **ταυτόσημες** (1:1).
  chl μοντέλου = **mg m⁻³** · Table 2 = **µg L⁻¹** → **ταυτόσημες** (1:1).

ΣΗΜΑΣΙΟΛΟΓΙΑ ΠΟΥ ΔΕΝ ΤΑΙΡΙΑΖΕΙ, ΚΑΙ ΤΙ ΓΙΝΕΤΑΙ:
  Ο Table 2 δίνει **NO₃+NO₂ αθροιστικά**· το μοντέλο δίνει **NO₃ μόνο**. Δεν συγκρίνονται.
  Επειδή όμως ο Table 2 δίνει **και** το NO₂ χωριστά, το NO₃ ανακτάται με **αφαίρεση**:
  `no3 = no3_no2 − no2`. Αυτό **δεν είναι μετατροπή μονάδας** — είναι αριθμητική ταυτότητα
  μεταξύ δύο δημοσιευμένων στηλών, και δηλώνεται σε κάθε γραμμή εξόδου.

ΤΟ ΟΡΙΟ ΠΟΥ ΟΡΙΖΕΙ ΤΟ ΑΠΟΤΕΛΕΣΜΑ: στο bbox υπάρχουν **37 υγρά κελιά** και το βορειότερο είναι
**40,479 N**. Οι σταθμοί του Table 2 (40,57–40,63 N) είναι **mask στεριάς** στα 4,2 km. Άρα το
«πλησιέστερο υγρό κελί» απέχει **δεκάδες χιλιόμετρα**. Η σύγκριση είναι **μυχός ↔ ανοιχτό
νερό**, και αυτό ΕΙΝΑΙ το ερώτημα — όχι ελάττωμα.

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/analysis/bgc_vs_table2.py
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
TAB = ROOT / "data" / "curated" / "diversity2019_table2.csv"
EXT = ROOT / "data" / "external" / "copernicus"
# Οι αριθμοί που τυπώνονται, και ΜΟΝΟ αυτοί, γράφονται και εδώ (`24` §0: γραμμή §2 ⇒ artefact).
# Χωρίς timestamp/commit: το αρχείο ξαναπαράγεται byte-identical. Τίποτε δεν τυπώνεται γι' αυτό.
OUT = ROOT / "data" / "derived" / "research" / "bgc_vs_table2.json"
CMD = "tools/copernicus/.venv/bin/python tools/analysis/bgc_vs_table2.py"


def _sha256(f: Path) -> str:
    h = hashlib.sha256()
    with open(f, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _write(rec: dict, inputs: list[Path]) -> None:
    rec = dict(script="tools/analysis/bgc_vs_table2.py", command=CMD,
               inputs={str(f.relative_to(ROOT)): _sha256(f) for f in inputs}, **rec)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rec, ensure_ascii=False, indent=1, allow_nan=False) + "\n",
                   encoding="utf-8")

# (όνομα, στήλη Table 2, στήλη μοντέλου, μονάδα, σημείωση σημασιολογίας)
PAIRS = [
    ("chlorophyll-a", "chl_a", "chl", "µg/L ≡ mg/m³", "ίδιος ορισμός"),
    ("NO3", "_no3_derived", "no3", "µmol/L ≡ mmol/m³", "NO₃ = (NO₃+NO₂) − NO₂ από τον Table 2"),
    ("NH4", "nh4", "nh4", "µmol/L ≡ mmol/m³", "ίδιος ορισμός"),
    ("PO4", "po4", "po4", "µmol/L ≡ mmol/m³", "ίδιος ορισμός"),
]
TOLERANCES = [0, 1, 3]
PRIMARY = 0


def load_model() -> pd.DataFrame:
    fr = []
    for folder, cols in (("chlorophyll-backfill", ["chl"]),
                         ("nutrients-backfill", ["no3", "po4", "nh4"]),
                         ("oxygen-backfill", ["o2"])):
        f = EXT / folder / f"{folder}.csv"
        d = pd.read_csv(f, parse_dates=["time"])
        fr.append(d.set_index(["time", "latitude", "longitude"])[cols])
    m = pd.concat(fr, axis=1).reset_index()
    return m.dropna(subset=["chl", "no3", "po4", "nh4"], how="all")


def km(a, b, c, d):
    return np.hypot((a - c) * 111.32, (b - d) * 111.32 * np.cos(np.radians(a)))


def main() -> int:
    obs = pd.read_csv(TAB, parse_dates=["date"])
    obs["_no3_derived"] = obs["no3_no2"] - obs["no2"]
    mod = load_model()

    wet = mod.groupby(["latitude", "longitude"]).size().reset_index()[["latitude", "longitude"]]
    print(f"ΠΛΕΓΜΑ: {len(wet)} υγρά κελιά · βορειότερο {wet.latitude.max():.4f} N")
    rec: dict = dict(grid=dict(n_wet_cells=int(len(wet)), northernmost_lat=float(wet.latitude.max())),
                     stations={}, same_day_and_sensitivity=[], seasonal_dependence=[])
    stations = obs.groupby("site")[["latitude", "longitude"]].first()
    near = {}
    for s, r in stations.iterrows():
        d = km(r.latitude, r.longitude, wet.latitude.values, wet.longitude.values)
        i = int(np.argmin(d))
        near[s] = (float(wet.latitude.iloc[i]), float(wet.longitude.iloc[i]), float(d[i]))
        print(f"  {s}: σταθμός {r.latitude:.4f}N → κελί {near[s][0]:.4f}N {near[s][1]:.4f}E "
              f"— **{near[s][2]:.1f} km**")
        rec["stations"][s] = dict(station_lat=float(r.latitude), station_lon=float(r.longitude),
                                  cell_lat=near[s][0], cell_lon=near[s][1], km=near[s][2])

    print(f"\nΠΡΩΤΕΥΩΝ ΚΑΝΟΝΑΣ: ίδια ημέρα (±{PRIMARY}), πλησιέστερο υγρό κελί, επιφάνεια 1,018 m")
    print(f"{'μεταβλητή':<15} {'±ημ':>3} {'n':>4} {'bias':>9} {'MAE':>8} "
          f"{'r':>7} {'ρ Spearman':>11} {'λόγος διαμέσων':>15}")
    verdict = {}
    for name, ocol, mcol, unit, note in PAIRS:
        for tol in TOLERANCES:
            rows = []
            for _, o in obs.dropna(subset=[ocol]).iterrows():
                la, lo, _ = near[o.site]
                w = mod[(mod.latitude == la) & (mod.longitude == lo)
                        & (mod.time >= o.date - pd.Timedelta(days=tol))
                        & (mod.time <= o.date + pd.Timedelta(days=tol))][mcol].dropna()
                if len(w):
                    rows.append((float(o[ocol]), float(w.mean())))
            if len(rows) < 5:
                print(f"{name:<15} {tol:>3} {len(rows):>4}   — λίγα ζεύγη")
                rec["same_day_and_sensitivity"].append(dict(variable=name, tol_days=tol,
                                                            n=len(rows), too_few_pairs=True))
                continue
            a = np.array([r[0] for r in rows]); b = np.array([r[1] for r in rows])
            la_, lb = np.log(np.maximum(a, 1e-6)), np.log(np.maximum(b, 1e-6))
            r = float(np.corrcoef(la_, lb)[0, 1])
            rs = float(pd.Series(a).corr(pd.Series(b), method="spearman"))
            print(f"{name:<15} {tol:>3} {len(rows):>4} {np.median(b - a):>9.3f} "
                  f"{np.mean(np.abs(b - a)):>8.3f} {r:>7.3f} {rs:>11.3f} "
                  f"{np.median(b) / np.median(a):>14.2f}×")
            rec["same_day_and_sensitivity"].append(dict(
                variable=name, tol_days=tol, primary=tol == PRIMARY, n=len(rows), unit=unit,
                semantics=note, bias_median=float(np.median(b - a)),
                mae=float(np.mean(np.abs(b - a))), r_log=r, rho_spearman=rs,
                median_ratio_model_over_obs=float(np.median(b) / np.median(a))))
            if tol == PRIMARY:
                verdict[name] = dict(n=len(rows), r=r, rs=rs,
                                     ratio=float(np.median(b) / np.median(a)))
        print()

    # ── εποχική εξάρτηση: μένει κάτι αφού αφαιρεθεί η εποχή; ───────────────────────────
    print("ΕΠΟΧΙΚΗ ΕΞΑΡΤΗΣΗ — r ΠΡΙΝ και ΜΕΤΑ την αφαίρεση της εποχής (±3 ημ., για n)")
    for name, ocol, mcol, unit, note in PAIRS:
        rows = []
        for _, o in obs.dropna(subset=[ocol]).iterrows():
            la, lo, _ = near[o.site]
            w = mod[(mod.latitude == la) & (mod.longitude == lo)
                    & (mod.time >= o.date - pd.Timedelta(days=3))
                    & (mod.time <= o.date + pd.Timedelta(days=3))][mcol].dropna()
            if len(w):
                rows.append((o.date.dayofyear, float(o[ocol]), float(w.mean())))
        if len(rows) < 8:
            continue
        doy = np.array([r[0] for r in rows])
        A = np.log(np.maximum(np.array([r[1] for r in rows]), 1e-6))
        B = np.log(np.maximum(np.array([r[2] for r in rows]), 1e-6))
        X = np.column_stack([np.ones_like(doy, float),
                             np.sin(2 * np.pi * doy / 365.25), np.cos(2 * np.pi * doy / 365.25)])
        ra = A - X @ np.linalg.lstsq(X, A, rcond=None)[0]
        rb = B - X @ np.linalg.lstsq(X, B, rcond=None)[0]
        print(f"  {name:<15} n={len(rows):>3}  r = {np.corrcoef(A, B)[0, 1]:+.3f}  →  "
              f"αποεποχικοποιημένο r = {np.corrcoef(ra, rb)[0, 1]:+.3f}")
        rec["seasonal_dependence"].append(dict(
            variable=name, tol_days=3, harmonics=1, n=len(rows),
            r_log_raw=float(np.corrcoef(A, B)[0, 1]), r_log_deseasonalised=float(np.corrcoef(ra, rb)[0, 1])))
    rec["notes"] = dict(
        seasonal_dependence_tolerance="Το αποεποχικοποιημένο r υπολογίζεται σε ±3 ημέρες (όπως τυπώνεται), "
                                      "ΟΧΙ στο ίδιο σύνολο ζευγών με τον πρωτεύοντα κανόνα ±0.",
        model_surface_depth_m="1,018 — σταθερά του docstring (μοναδικό επίπεδο του backfill), δεν μετριέται εδώ.")
    _write(rec, [TAB] + [EXT / f / f"{f}.csv" for f in
                         ("chlorophyll-backfill", "nutrients-backfill", "oxygen-backfill")])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
