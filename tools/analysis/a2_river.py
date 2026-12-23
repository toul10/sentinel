"""
a2_river.py — η αλυσίδα ποτάμι → αλατότητα → χλωροφύλλη στο reanalysis.

Ερωτήματα:
 (1) friver: ποια κελιά, μηνιαία κλιματολογία, διαχρονική μεταβλητότητα, «κορυφαία γεγονότα».
     ΕΥΡΗΜΑ-ΚΛΕΙΔΙ: το friver του MEDSEA είναι ΚΛΙΜΑΤΟΛΟΓΙΑ (12 μηνιαίες τιμές, γραμμική
     παρεμβολή σε ημέρες) — ίδιο κάθε χρόνο. Άρα «γεγονότα ποταμού» δεν υπάρχουν σε αυτό·
     χρησιμοποιούμε ως ημερολογιακά γεγονότα (α) την εποχική κορύφωση (16/4) και (β) τα
     γεγονότα βροχής (pr, που ΕΧΕΙ διαχρονική μεταβλητότητα) και (γ) τις ίδιες τις πτώσεις
     αλατότητας του μοντέλου.
 (2) Απόκριση αλατότητας: εποχική υστέρηση (friver→so), lag-correlation ανωμαλιών, σύνθετα
     γεγονότων (composites) στα inner_nearest / buoy_nearest / river cell.
 (3) Χωρική εικόνα αλατότητας χειμώνα-άνοιξη vs καλοκαίρι — πού είναι το plume.
 (4) Απόκριση χλωροφύλλης (lag-correlation με friver / pr / so_anom, composites).
 (5) Έλεγχος ενός παλιού κανόνα (veto P80 ανά μήνα, αποσύρθηκε με το D-60): πόσες ημέρες/έτος πυροδοτεί,
     πόσες πτώσεις αλατότητας «πιάνει», πόσες ημέρες «καταπίνει» χωρίς σήμα.

Τρέξιμο (από τη ρίζα του repo):
    tools/copernicus/.venv/bin/python tools/analysis/a2_river.py
Γράφει ΜΟΝΟ: data/derived/patterns/a2_*.csv, docs/assets/patterns/a2_*.png. Idempotent.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OUT, FIG = C.OUT_DIR, C.FIG_DIR
# `friver`: ΕΠΟΧΙΚΟ ΠΛΑΙΣΙΟ ΜΟΝΤΕΛΟΥ — ΟΧΙ παρατηρούμενη παροχή. Ανακατασκευάζεται από τη δική του
# κλιματολογία ημέρας-του-έτους με R² = 0,99990· τα «γεγονότα» είναι 15–17 Απριλίου κάθε
# έτους. Ως δυναμικός predictor ισοδυναμεί με dummy μήνα (`24` §2.92).
RIVER = "r04c05"          # το μόνο κελί με friver > 0 (PROFILE §2)
NAMED = {"river": RIVER,
         "inner_nearest": C.CELLS["inner_nearest"]["cell_id"],
         "buoy_nearest": C.CELLS["buoy_nearest"]["cell_id"],
         "outer": C.CELLS["outer"]["cell_id"]}
LABEL = {"river": "κελί ποταμών r04c05", "inner_nearest": "inner_nearest r04c07",
         "buoy_nearest": "buoy_nearest r00c03 (ΕΚΤΙΜΗΣΗ)", "outer": "outer r00c08"}
T_END = pd.Timestamp("2025-07-31")   # τέλος waterflux — κοινή περίοδος για όλες τις συσχετίσεις
LAGS = range(0, 31)
MAXLAG = 30


def say(*a):
    print(*a, flush=True)


def wcsv(df: pd.DataFrame, name: str, **kw):
    p = OUT / f"a2_{name}.csv"
    df.to_csv(p, index=kw.pop("index", False), **kw)
    say(f"  → {p.relative_to(C.ROOT)}  ({len(df)} rows)")


def wfig(fig, name: str):
    p = FIG / f"a2_{name}.png"
    fig.savefig(p, dpi=130, bbox_inches="tight")
    plt.close(fig)
    say(f"  → {p.relative_to(C.ROOT)}")


def series(df: pd.DataFrame, var: str, cell_id: str) -> pd.Series:
    """Ημερήσια σειρά ενός κελιού, index=time, κομμένη στην κοινή περίοδο."""
    s = df[df.cell_id == cell_id].set_index("time")[var].sort_index()
    return s[s.index <= T_END]


def lagcorr(x: pd.Series, y: pd.Series, lags=LAGS) -> pd.DataFrame:
    """r(lag) = corr(x[t], y[t+lag]) — ο driver x προηγείται κατά lag ημέρες. Pooled + ανά έτος
    (block resampling ανά έτος αντί για p-values: οι ημερήσιες σειρές είναι αυτοσυσχετισμένες).
    n_eff ≈ n(1−ρx ρy)/(1+ρx ρy) με ρ = lag-1 autocorrelation· «θόρυβος» |r| ≲ 2/√n_eff."""
    x, y = x.align(y, join="inner")
    rows = []
    r1x, r1y = x.autocorr(1), y.autocorr(1)
    n_eff = len(x) * (1 - r1x * r1y) / (1 + r1x * r1y)
    for lag in lags:
        ys = y.shift(-lag)
        pooled = x.corr(ys)
        per_year = {yr: x[x.index.year == yr].corr(ys[ys.index.year == yr]) for yr in sorted(set(x.index.year))}
        vals = np.array([v for v in per_year.values() if pd.notna(v)])
        rows.append(dict(lag=lag, r=pooled, r_year_min=vals.min(), r_year_max=vals.max(),
                         r_year_median=np.median(vals), n_years=len(vals), n=len(x), n_eff=n_eff,
                         noise_floor=2 / np.sqrt(n_eff)))
    return pd.DataFrame(rows)


def pick_events(score: pd.Series, k: int, sep_days: int, largest=True) -> list[pd.Timestamp]:
    """Greedy: τα k μεγαλύτερα (ή μικρότερα) με ελάχιστη απόσταση sep_days μεταξύ τους."""
    s = score.dropna().sort_values(ascending=not largest)
    chosen: list[pd.Timestamp] = []
    for t in s.index:
        if all(abs((t - c).days) >= sep_days for c in chosen):
            chosen.append(t)
        if len(chosen) == k:
            break
    return sorted(chosen)


def composite(ser: pd.Series, events, pre: int, post: int) -> pd.DataFrame:
    """Πίνακας [rel_day × event] γύρω από κάθε γεγονός."""
    cols = {}
    for t in events:
        idx = pd.date_range(t - pd.Timedelta(days=pre), t + pd.Timedelta(days=post), freq="D")
        cols[t.strftime("%Y-%m-%d")] = ser.reindex(idx).values
    return pd.DataFrame(cols, index=range(-pre, post + 1))


# =============================================================================== (1) friver
say("=" * 78)
say("(1) friver — ποια κελιά, κλιματολογία, διαχρονική μεταβλητότητα")
fr_all = C.load("friver", dropna=False)
wet = C.cells()
has = fr_all.groupby("cell_id").friver.agg(mean="mean", max="max", n_pos=lambda s: int((s > 0).sum()),
                                            n_valid="count").reset_index()
has = has.merge(wet[["cell_id", "lat", "lon"]], on="cell_id", how="left")
river_cells = has[has.n_pos > 0]
say(f"  κελιά με friver>0: {len(river_cells)} από {int((has.n_valid > 0).sum())} υγρά / {len(has)} συνολικά")
say(river_cells.to_string(index=False))
wcsv(river_cells, "friver_cells")
assert list(river_cells.cell_id) == [RIVER]
# Πού είναι οι πραγματικές εκβολές; ΠΡΟΣΕΓΓΙΣΤΙΚΕΣ συντεταγμένες από χάρτη (±3 km), όχι επίσημες.
MOUTHS = {"Αξιός": (40.50, 22.72), "Λουδίας": (40.48, 22.70), "Αλιάκμονας": (40.47, 22.65), "Γαλλικός": (40.60, 22.88)}
rc = river_cells.iloc[0]
mouth_rows = []
for nm, (la, lo) in MOUTHS.items():
    near = C.nearest_cell(la, lo)
    mouth_rows.append(dict(river=nm, mouth_lat_approx=la, mouth_lon_approx=lo,
                           dist_to_r04c05_km=float(C.dist_km(rc.lat, rc.lon, la, lo)),
                           nearest_wet_cell=near["cell_id"], nearest_wet_dist_km=near["dist_km"],
                           mouth_is_land_mask=bool(near["dist_km"] > 3.0)))
mouths = pd.DataFrame(mouth_rows)
say("  εκβολές (ΠΡΟΣΕΓΓΙΣΤΙΚΕΣ συντεταγμένες από χάρτη) ως προς το κελί ποταμών r04c05:")
say(mouths.round(2).to_string(index=False))
wcsv(mouths, "river_mouths_vs_cell")

fr = C.load("friver")

# ── ΦΥΛΑΚΑΣ (E-06, 2026-09-09) ────────────────────────────────────────────────────────────
# Το `wflux` (friver/pr/evs) είναι το ΜΟΝΟ dataset χωρίς interim επέκταση: σταματά 2025-07-31,
# ενώ thetao/so/chl/o2 φτάνουν 2026-07-31 (`70` §7.2). Κάθε join ποταμού με αυτά χάνει σιωπηλά
# τις τελευταίες 365 ημέρες. Το λέμε δυνατά αντί να το ανακαλύψει κάποιος από ένα n που δεν
# βγάζει νόημα.
_t_end = C.load("thetao").time.max()
_f_end = fr.time.max()
if _f_end < _t_end:
    say(f"  ⚠ ΠΡΟΣΟΧΗ: το friver σταματά {_f_end.date()} ενώ το thetao φτάνει {_t_end.date()} — "
        f"{(_t_end - _f_end).days} ημέρες ΔΕΝ έχουν ποταμό (wflux χωρίς interim, `70` §7.2). "
        f"Κάθε ένωση των δύο κόβεται εκεί ΧΩΡΙΣ σφάλμα.")

r = series(fr, "friver", RIVER)
# μονάδες: kg/m²/s × (εμβαδόν κελιού) / 1000 = m³/s ισοδύναμη παροχή στο ΕΝΑ κελί
lat_r = float(wet.set_index("cell_id").loc[RIVER, "lat"])
cell_area_m2 = (C.STEP * 111_195) * (C.STEP * 111_195 * np.cos(np.radians(lat_r)))
to_m3s = cell_area_m2 / 1000.0
say(f"  εμβαδόν κελιού {cell_area_m2/1e6:.2f} km² → 1 kg/m²/s = {to_m3s:.0f} m³/s")

# Απόδειξη κλιματολογίας: διασπορά ανά ημερολογιακή ημέρα μεταξύ ετών + δεύτερες διαφορές
md = r.index.strftime("%m-%d")
cal = r.groupby(md).agg(mean="mean", std="std", min="min", max="max", n="count")
cal["range_pct_of_mean"] = 100 * (cal["max"] - cal["min"]) / cal["mean"]
d2 = pd.Series(np.abs(np.diff(r.values, 2)), index=r.index[1:-1])
knots = d2[d2 > 1e-7]
say(f"  ημερολογιακές ημέρες: {len(cal)} · max std μεταξύ ετών {cal['std'].max():.2e} kg/m²/s "
    f"(max εύρος {cal.range_pct_of_mean.max():.2f} % του μέσου — μετατόπιση δίσεκτου έτους)")
say(f"  |2η διαφορά| median {d2.median():.1e}, > 1e-7 σε {len(knots)} ημέρες = κόμβοι παρεμβολής"
    f" (ημέρες μήνα: {sorted(set(knots.index.day))})")
wcsv(cal.reset_index().rename(columns={"time": "calendar_day"}), "friver_calendar_check")

mon = r.groupby(r.index.month).agg(mean="mean", min="min", max="max", n="count")
mon["mean_m3s"] = mon["mean"] * to_m3s
mon["share_of_annual_pct"] = 100 * mon["mean"] / mon["mean"].sum()
mon.index.name = "month"
say("  μηνιαία κλιματολογία friver (kg/m²/s και ισοδύναμα m³/s στο κελί):")
say(mon.round(6).to_string())
wcsv(mon.reset_index(), "friver_monthly")
yr = r.groupby(r.index.year).agg(mean="mean", max="max", n="count")
yr["mean_m3s"] = yr["mean"] * to_m3s
say("  ετήσιοι μέσοι (2025 ως 31/7):")
say(yr.round(6).to_string())
wcsv(yr.reset_index().rename(columns={"time": "year"}), "friver_yearly")

top20 = r.sort_values(ascending=False).head(20).reset_index()
top20.columns = ["time", "friver"]
top20["friver_m3s"] = top20.friver * to_m3s
top20["calendar_day"] = top20.time.dt.strftime("%m-%d")
_cd = sorted(set(top20.calendar_day))
say(f"  top-20 ημερήσιες τιμές (ημερολογιακές ημέρες {_cd[0]}…{_cd[-1]}, {len(_cd)} διαφορετικές — κάθε έτος το ίδιο):")
say(top20.to_string(index=False))
wcsv(top20, "friver_top20")
peak_md = cal["mean"].idxmax()
say(f"  ημερολογιακή κορύφωση: {peak_md} ({cal['mean'].max()*to_m3s:.0f} m³/s) · ελάχιστο: "
    f"{cal['mean'].idxmin()} ({cal['mean'].min()*to_m3s:.0f} m³/s) · λόγος max/min "
    f"{cal['mean'].max()/cal['mean'].min():.1f}")

# Βροχή (pr) στο bbox: η ΜΟΝΗ μεταβλητή του waterflux με πραγματική διαχρονική μεταβλητότητα
pr_df = C.load("pr")
pr = pr_df.groupby("time").pr.mean()
pr = pr[pr.index <= T_END] * 86400.0                     # kg/m²/s → mm/ημέρα (μέσος 37 κελιών)
pr72 = pr.rolling(3, min_periods=1).sum()                # mm / 72 h (ενδεικτικό, στη θάλασσα!)
pr_cal_std = pr.groupby(pr.index.strftime("%m-%d")).std()
say(f"  pr (mm/ημέρα, μέσος bbox): ετήσια αθροίσματα mm: "
    f"{pr.groupby(pr.index.year).sum().round(0).astype(int).to_dict()} · "
    f"median std μεταξύ ετών ανά ημερολογιακή ημέρα {pr_cal_std.median():.2f} mm (friver: ~0)")

# --- figure: κλιματολογία + απόδειξη + timeline
fig, ax = plt.subplots(3, 1, figsize=(11, 10))
for y_, g in r.groupby(r.index.year):
    ax[0].plot(g.index.dayofyear, g.values * to_m3s, lw=1, alpha=0.8, label=str(y_))
ax[0].set_title("friver στο r04c05 (40,479 N, 22,708 E) ανά έτος — οι 7 καμπύλες ΣΥΜΠΙΠΤΟΥΝ (κλιματολογία)")
ax[0].set_xlabel("ημέρα έτους"); ax[0].set_ylabel("m³/s ισοδύναμο"); ax[0].legend(ncol=7, fontsize=8)
ax[1].bar(mon.index, mon.mean_m3s, color="#3b6ea8")
ax[1].set_title("μηνιαία κλιματολογία friver (ισοδύναμη παροχή στο κελί)")
ax[1].set_xlabel("μήνας"); ax[1].set_ylabel("m³/s"); ax[1].set_xticks(range(1, 13))
ax[2].plot(r.index, r.values * to_m3s, color="#3b6ea8", lw=0.9, label="friver (m³/s)")
ax2 = ax[2].twinx()
ax2.bar(pr.index, pr.values, width=1, color="#888", alpha=0.6, label="pr bbox (mm/ημέρα)")
ax[2].set_title("χρονοσειρά 2019-01 → 2025-07: friver (επαναλαμβανόμενη) vs βροχή pr (πραγματική μεταβλητότητα)")
ax[2].set_ylabel("friver m³/s"); ax2.set_ylabel("pr mm/ημέρα")
ax[2].legend(loc="upper left"); ax2.legend(loc="upper right")
fig.suptitle("Α2 — ποτάμια στο MEDSEA reanalysis (ΜΟΝΤΕΛΟ, όχι μέτρηση)", y=1.01)
fig.tight_layout()
wfig(fig, "friver_climatology")

# =============================================================================== (2) salinity
say("=" * 78)
say("(2) απόκριση αλατότητας")
so_df = C.load("so")
# Κλιματολογία (μηνιαίος μέσος/std ανά κελί) σε ΠΛΗΡΗ έτη 2019–2025 — υπολογίζεται ΠΡΙΝ το κόψιμο στο T_END,
# αλλιώς Αυγ–Δεκ θα είχαν 6 έτη (verifier finding). Η κοινή περίοδος συσχετίσεων κόβεται μετά.
so_an = C.anomaly(so_df, "so")
so_df = so_df[so_df.time <= T_END].reset_index(drop=True)
so_an = so_an[so_an.time <= T_END].reset_index(drop=True)
SO = {k: series(so_df, "so", v) for k, v in NAMED.items()}
SOA = {k: series(so_an, "so_anom", v) for k, v in NAMED.items()}
SOZ = {k: series(so_an, "so_z", v) for k, v in NAMED.items()}

# 2a. εποχική υστέρηση: DOY-κλιματολογία (2019–2025), 15-ήμερη κυκλική εξομάλυνση
def doy_clim(s: pd.Series, win: int = 15) -> pd.Series:
    c = s.groupby(s.index.dayofyear).mean().reindex(range(1, 367)).interpolate(limit_direction="both")
    ext = pd.concat([c.iloc[-win:], c, c.iloc[:win]])
    return ext.rolling(win, center=True, min_periods=1).mean().iloc[win:-win]

fr_c = doy_clim(r)
rows = []
for k in NAMED:
    sc = doy_clim(SO[k])
    # κυκλική cross-correlation friver(doy) vs so(doy+lag)
    best = None
    for lag in range(0, 121):
        rr = np.corrcoef(fr_c.values, np.roll(sc.values, -lag))[0, 1]
        if best is None or rr < best[1]:
            best = (lag, rr)
    rows.append(dict(cell=k, cell_id=NAMED[k], friver_peak_doy=int(fr_c.idxmax()), so_min_doy=int(sc.idxmin()),
                     lag_min_days=(int(sc.idxmin()) - int(fr_c.idxmax())) % 366,
                     so_min=sc.min(), so_max=sc.max(), so_range=sc.max() - sc.min(),
                     so_max_doy=int(sc.idxmax()),
                     best_lag_days=best[0], r_at_best_lag=best[1], r_lag0=np.corrcoef(fr_c.values, sc.values)[0, 1]))
seas = pd.DataFrame(rows)
say("  εποχική υστέρηση (DOY κλιματολογία, 15-ήμερη εξομάλυνση): κορύφωση friver → ελάχιστο so")
say(seas.round(3).to_string(index=False))
wcsv(seas, "seasonal_lag")

# 2b. lag-correlation ανωμαλιών: drivers = friver (κλιματολογία!), pr_72h, so_anom(river cell)
lc_rows = []
drivers = {"friver": r, "pr_72h": pr72, "so_anom_river": SOA["river"]}
for dname, d in drivers.items():
    for k in ("river", "inner_nearest", "buoy_nearest", "outer"):
        if dname == "so_anom_river" and k == "river":
            continue
        t = lagcorr(d, SOA[k])
        t.insert(0, "target", f"so_anom@{k}"); t.insert(0, "driver", dname)
        lc_rows.append(t)
lc_so = pd.concat(lc_rows, ignore_index=True)
summ = (lc_so.loc[lc_so.groupby(["driver", "target"]).r.idxmin()]
        [["driver", "target", "lag", "r", "r_year_min", "r_year_max", "n_eff", "noise_floor"]])
summ_pos = (lc_so.loc[lc_so.groupby(["driver", "target"]).r.idxmax()]
            [["driver", "target", "lag", "r", "r_year_min", "r_year_max", "n_eff", "noise_floor"]])
say("  ισχυρότερη ΑΡΝΗΤΙΚΗ συσχέτιση driver→so_anom (lag 0–30 ημ.):")
say(summ.round(3).to_string(index=False))
say("  ισχυρότερη ΘΕΤΙΚΗ (για το so_anom_river → άλλα κελιά = διάδοση του σήματος):")
say(summ_pos[summ_pos.driver == "so_anom_river"].round(3).to_string(index=False))
wcsv(lc_so, "lagcorr_salinity")

# 2c. γεγονότα
# (i) εποχική κορύφωση friver: 16/4 κάθε έτους, παράθυρο −30…+60
peaks = [pd.Timestamp(f"{y}-{peak_md}") for y in range(2019, 2026)]
comp_seas = {k: composite(SO[k], peaks, 30, 60) for k in NAMED}
rows = []
for k in NAMED:
    c = comp_seas[k]
    for ev in c.columns:
        col = c[ev]
        pre = col.loc[-30:-1].mean(); mn = col.loc[0:60].min(); dmin = int(col.loc[0:60].idxmin())
        rows.append(dict(cell=k, event=ev, so_pre30=pre, so_min_post60=mn, drop=mn - pre, day_of_min=dmin))
seas_ev = pd.DataFrame(rows)
seas_sum = seas_ev.groupby("cell").agg(drop_mean=("drop", "mean"), drop_min=("drop", "min"), drop_max=("drop", "max"),
                                       day_of_min_median=("day_of_min", "median"), n=("drop", "count"))
say("  (i) composite γύρω από την εποχική κορύφωση friver (16/4): πτώση so από μέσο −30…−1 στο min 0…+60")
say(seas_sum.round(3).to_string())
wcsv(seas_ev, "composite_seasonal_events")
wcsv(pd.concat({k: comp_seas[k] for k in NAMED}, axis=1).reset_index().rename(columns={"index": "rel_day"}),
     "composite_seasonal_so")

# (ii) top-10 γεγονότα βροχής pr_72h (≥ 15 ημέρες μεταξύ τους)
pr_ev = pick_events(pr72, 10, 15)
pr_tab = pd.DataFrame(dict(time=pr_ev, pr_72h_mm=[pr72[t] for t in pr_ev],
                           friver_m3s=[r.get(t, np.nan) * to_m3s for t in pr_ev]))
for k in ("river", "inner_nearest", "buoy_nearest"):
    c = composite(SOA[k], pr_ev, 10, 30)
    pr_tab[f"so_anom_pre@{k}"] = c.loc[-10:-1].mean().values
    pr_tab[f"so_anom_post10@{k}"] = c.loc[1:10].mean().values
    pr_tab[f"so_anom_min30@{k}"] = c.loc[0:30].min().values
    pr_tab[f"day_min@{k}"] = c.loc[0:30].idxmin().values
say("  (ii) top-10 γεγονότα βροχής (pr_72h, μέσος bbox, mm):")
say(pr_tab.assign(time=pr_tab.time.dt.strftime("%Y-%m-%d")).round(3).to_string(index=False))
wcsv(pr_tab, "events_pr_top10")
comp_pr = {k: composite(SOA[k], pr_ev, 10, 30) for k in ("river", "inner_nearest", "buoy_nearest")}
pr_eff = pd.DataFrame({k: dict(delta_post10_minus_pre10=(c.loc[1:10].mean() - c.loc[-10:-1].mean()).mean(),
                               delta_min=(c.loc[1:10].mean() - c.loc[-10:-1].mean()).min(),
                               delta_max=(c.loc[1:10].mean() - c.loc[-10:-1].mean()).max(),
                               n_events_negative=int(((c.loc[1:10].mean() - c.loc[-10:-1].mean()) < 0).sum()))
                       for k, c in comp_pr.items()}).T
say("  μέση μεταβολή so_anom (+1…+10) − (−10…−1) μετά τα 10 γεγονότα βροχής:")
say(pr_eff.round(3).to_string())
wcsv(pr_eff.reset_index().rename(columns={"index": "cell"}), "composite_pr_effect")
wcsv(pd.concat(comp_pr, axis=1).reset_index().rename(columns={"index": "rel_day"}), "composite_pr_so_anom")

# (iii) top-10 «πτώσεις αλατότητας» του μοντέλου στο κελί ποταμών (≥ 30 ημέρες μεταξύ τους)
fr_ev = pick_events(SOA["river"], 10, 30, largest=False)
rows = []
for t in fr_ev:
    row = dict(time=t, so_anom_river=SOA["river"][t], so_z_river=SOZ["river"][t], so_river=SO["river"][t],
               friver_m3s=r.get(t, np.nan) * to_m3s,
               pr_72h_max_prev10_mm=pr72[t - pd.Timedelta(days=10):t].max(),
               pr_72h_month_pctile=float((pr72[pr72.index.month == t.month] <= pr72[t - pd.Timedelta(days=10):t].max()).mean() * 100))
    for k in ("inner_nearest", "buoy_nearest", "outer"):
        w = SOA[k][t - pd.Timedelta(days=5):t + pd.Timedelta(days=15)]
        row[f"so_anom@{k}_same_day"] = SOA[k][t]
        row[f"so_anom@{k}_min-5..+15"] = w.min()
        row[f"lag_min@{k}"] = int((w.idxmin() - t).days)
    rows.append(row)
fr_tab = pd.DataFrame(rows)
# Προέλευση: αν inner/buoy/outer φτάνουν στο ελάχιστό τους ΜΕΤΑ το κελί ποταμών (lag > 0) το σήμα
# ακτινοβολεί από τις εκβολές («river_first»)· αν το outer (νότος) προηγείται, ήρθε από έξω («outer_first»).
def origin(row):
    lags = [row["lag_min@inner_nearest"], row["lag_min@buoy_nearest"], row["lag_min@outer"]]
    if all(l > 0 for l in lags):
        return "river_first"
    if row["lag_min@outer"] < 0:
        return "outer_first"
    return "basin_wide"
fr_tab["origin"] = fr_tab.apply(origin, axis=1)
# Baseline για το percentile: ο ίδιος δείκτης (max pr_72h των 10 προηγούμενων ημερών, percentile στον μήνα) για ΟΛΕΣ τις ημέρες
prev10max = pr72.rolling(11, min_periods=1).max()
month_pct = pd.Series({m: pr72[pr72.index.month == m] for m in range(1, 13)})
base_pct = pd.Series([float((month_pct[t.month] <= v).mean() * 100) for t, v in prev10max.items()], index=prev10max.index)
say("  (iii) top-10 πτώσεις so_anom στο κελί ποταμών (τι προηγήθηκε; πού πήγε το σήμα;):")
say(fr_tab.assign(time=fr_tab.time.dt.strftime("%Y-%m-%d")).round(3).to_string(index=False))
wcsv(fr_tab, "events_fresh_top10")
say(f"     προέλευση: {fr_tab.origin.value_counts().to_dict()}")
say(f"     μήνες των 10 γεγονότων: {sorted(fr_tab.time.dt.month.tolist())} · "
    f"μέση pr_72h percentile στον μήνα: {fr_tab.pr_72h_month_pctile.mean():.0f} % "
    f"(baseline ίδιου δείκτη σε ΟΛΕΣ τις ημέρες: median {base_pct.median():.0f} %, mean {base_pct.mean():.0f} %) · "
    f"lag min inner median {fr_tab['lag_min@inner_nearest'].median():.0f} ημ., buoy {fr_tab['lag_min@buoy_nearest'].median():.0f} ημ.")

# =============================================================================== (3) χωρική εικόνα
say("=" * 78)
say("(3) χωρική εικόνα αλατότητας: χειμώνας-άνοιξη (Δεκ–Μάι) vs καλοκαίρι (Ιουν–Αυγ)")
seasons = {"winter_spring": [12, 1, 2, 3, 4, 5], "summer": [6, 7, 8]}
so_full = so_df[so_df.time.dt.year.between(*C.FULL_YEARS)]
grid_tabs = {}
cell_rows = []
for sname, months in seasons.items():
    m = so_full[so_full.time.dt.month.isin(months)].groupby("cell_id").so.mean()
    g = wet.set_index("cell_id").join(m.rename("so"))
    g["so_minus_bbox_mean"] = g.so - g.so.mean()
    g["rank_low_to_high"] = g.so.rank(method="min").astype(int)
    g["pctile"] = 100 * (g.so.rank(pct=True))
    tab = g.pivot_table(index="lat", columns="lon", values="so").sort_index(ascending=False)
    grid_tabs[sname] = tab
    say(f"  {sname}: bbox mean {g.so.mean():.3f} PSU, spatial std {g.so.std():.3f}, min {g.so.min():.3f} @ {g.so.idxmin()}, max {g.so.max():.3f} @ {g.so.idxmax()}")
    say(tab.round(2).to_string())
    wcsv(tab.round(3), f"so_grid_{sname}", index=True)
    for k, cid in NAMED.items():
        cell_rows.append(dict(season=sname, cell=k, cell_id=cid, so=g.loc[cid, "so"],
                              so_minus_bbox_mean=g.loc[cid, "so_minus_bbox_mean"],
                              rank_of_37_low_to_high=g.loc[cid, "rank_low_to_high"], pctile=g.loc[cid, "pctile"]))
    # plume = κελιά στο κατώτερο τεταρτημόριο αλατότητας
    q25 = g.so.quantile(0.25)
    plume = g[g.so <= q25].sort_values("so")
    say(f"  plume (κατώτερο 25 % = so ≤ {q25:.3f}): {list(plume.index)}")
cell_tab = pd.DataFrame(cell_rows)
say("  ονομαστικά κελιά μέσα στην κατανομή των 37:")
say(cell_tab.round(3).to_string(index=False))
wcsv(cell_tab, "so_named_cells_seasonal")
diff = grid_tabs["summer"] - grid_tabs["winter_spring"]
wcsv(diff.round(3), "so_grid_summer_minus_winter_spring", index=True)
# διαβάθμιση W→E στη γραμμή του ποταμού και N→S στη στήλη του
row4 = so_full[so_full.cell_id.str.startswith("r04")].groupby("cell_id").so.mean()
col5 = so_full[so_full.cell_id.str.endswith("c05")].groupby("cell_id").so.mean()
say(f"  γραμμή r04 (40,479 N) W→E: {row4.round(3).to_dict()}")
say(f"  στήλη c05 (22,708 E) S→N: {col5.round(3).to_dict()}")

fig, axs = plt.subplots(1, 3, figsize=(16, 4.6))
lons, lats = grid_tabs["summer"].columns.values, grid_tabs["summer"].index.values
vmin = min(t.min().min() for t in grid_tabs.values()); vmax = max(t.max().max() for t in grid_tabs.values())
titles = {"winter_spring": "Δεκ–Μάι (υψηλή απορροή)", "summer": "Ιουν–Αυγ (χαμηλή απορροή)"}
for ax_, (sname, tab) in zip(axs[:2], grid_tabs.items()):
    im = ax_.pcolormesh(lons, lats, tab.values, cmap="viridis", vmin=vmin, vmax=vmax, shading="nearest")
    ax_.set_title(f"μέση so {titles[sname]} 2019–2025"); fig.colorbar(im, ax=ax_, label="PSU")
im = axs[2].pcolormesh(lons, lats, diff.values, cmap="RdBu_r", vmin=-1, vmax=1, shading="nearest")
axs[2].set_title("καλοκαίρι − χειμώνας/άνοιξη"); fig.colorbar(im, ax=axs[2], label="ΔPSU")
mk = {"river": ("R", "white"), "inner_nearest": ("I", "red"), "buoy_nearest": ("B", "red"), "outer": ("O", "red")}
for ax_ in axs:
    for k, cid in NAMED.items():
        c = wet.set_index("cell_id").loc[cid]
        ax_.text(c.lon, c.lat, mk[k][0], color=mk[k][1], ha="center", va="center", fontsize=11, fontweight="bold")
    ax_.plot(*C.TARGETS["inner"][::-1], "r^", ms=7); ax_.plot(*C.TARGETS["buoy"][::-1], "rv", ms=7)
    ax_.set_xlabel("lon E"); ax_.set_ylabel("lat N")
fig.suptitle("Α2 — χωρική εικόνα επιφανειακής αλατότητας (MEDSEA reanalysis, ΜΟΝΤΕΛΟ)· R=κελί ποταμών, I=inner_nearest, B=buoy (ΕΚΤΙΜΗΣΗ), O=outer· ▲ Νέα Παραλία (mask), ▼ σημαδούρα (εκτίμηση)", fontsize=10)
fig.tight_layout()
wfig(fig, "so_maps")

# =============================================================================== (4) chlorophyll
say("=" * 78)
say("(4) απόκριση χλωροφύλλης")
chl_df = C.load("chl")
chl_an = C.anomaly(chl_df, "chl")          # κλιματολογία σε πλήρη έτη 2019–2025, ΠΡΙΝ το κόψιμο (βλ. (2))
chl_df = chl_df[chl_df.time <= T_END].reset_index(drop=True)
chl_an = chl_an[chl_an.time <= T_END].reset_index(drop=True)
CH = {k: series(chl_df, "chl", v) for k, v in NAMED.items()}
CHA = {k: series(chl_an, "chl_anom", v) for k, v in NAMED.items()}
chl_clim = chl_an.groupby(["cell_id", "month"]).chl.mean()

lc_rows = []
for dname, d in {"friver": r, "pr_72h": pr72}.items():
    for k in ("river", "inner_nearest", "buoy_nearest"):
        t = lagcorr(d, CHA[k]); t.insert(0, "target", f"chl_anom@{k}"); t.insert(0, "driver", dname); lc_rows.append(t)
for k in ("river", "inner_nearest", "buoy_nearest"):
    t = lagcorr(SOA[k], CHA[k]); t.insert(0, "target", f"chl_anom@{k}"); t.insert(0, "driver", f"so_anom@{k}"); lc_rows.append(t)
lc_chl = pd.concat(lc_rows, ignore_index=True)
ext = lc_chl.loc[lc_chl.assign(a=lc_chl.r.abs()).groupby(["driver", "target"]).a.idxmax()]
say("  ισχυρότερη |r| driver→chl_anom (lag 0–30):")
say(ext[["driver", "target", "lag", "r", "r_year_min", "r_year_max", "n_eff", "noise_floor"]].round(3).to_string(index=False))
wcsv(lc_chl, "lagcorr_chl")

# composites: chl_anom (και λόγος προς μηνιαίο μέσο) μετά από τα 3 είδη γεγονότων
def chl_effect(events, label):
    rows = []
    for k in ("river", "inner_nearest", "buoy_nearest"):
        ca = composite(CHA[k], events, 30, 30); cr = composite(CH[k], events, 30, 30)
        pre, post = ca.loc[-30:-1].mean(), ca.loc[1:30].mean()
        rpre, rpost = cr.loc[-30:-1].mean(), cr.loc[1:30].mean()
        rows.append(dict(event_type=label, cell=k, n=len(events), chl_anom_pre30_mean=pre.mean(), chl_anom_post30_mean=post.mean(),
                         delta=(post - pre).mean(), delta_min=(post - pre).min(), delta_max=(post - pre).max(),
                         n_events_positive=int(((post - pre) > 0).sum()),
                         ratio_post_over_pre=(rpost / rpre).mean(), chl_pre30_mean=rpre.mean(), chl_post30_mean=rpost.mean()))
    return pd.DataFrame(rows)
chl_eff = pd.concat([chl_effect(peaks, "friver_seasonal_peak_16apr"), chl_effect(pr_ev, "pr_72h_top10"),
                     chl_effect(fr_ev, "so_drop_top10")], ignore_index=True)
say("  chl γύρω από γεγονότα: μέσο (+1…+30) − (−30…−1), anomaly mg/m³ και λόγος raw post/pre")
say(chl_eff.round(3).to_string(index=False))
wcsv(chl_eff, "composite_chl_effect")
comp_chl = {f"{lab}|{k}": composite(CHA[k], ev, 30, 30).mean(axis=1)
            for lab, ev in [("seasonal", peaks), ("pr", pr_ev), ("fresh", fr_ev)] for k in ("river", "inner_nearest", "buoy_nearest")}
wcsv(pd.DataFrame(comp_chl).reset_index().rename(columns={"index": "rel_day"}), "composite_chl_anom_mean")
chl_mon = chl_df[chl_df.time.dt.year.between(*C.FULL_YEARS)]
chl_mon = chl_mon[chl_mon.cell_id.isin(NAMED.values())].groupby([chl_mon.time.dt.month.rename("month"), "cell_id"]).chl.mean().unstack()
say("  μηνιαία κλιματολογία chl (mg/m³) στα ονομαστικά κελιά:")
say(chl_mon.round(3).to_string())
wcsv(chl_mon.reset_index(), "chl_monthly_named")

# --- figures: lag curves + composites
fig, axs = plt.subplots(2, 2, figsize=(13, 9))
for k in ("river", "inner_nearest", "buoy_nearest"):
    for dname, ls in [("friver", ":"), ("pr_72h", "-")]:
        t = lc_so[(lc_so.driver == dname) & (lc_so.target == f"so_anom@{k}")]
        axs[0, 0].plot(t.lag, t.r, ls, label=f"{dname} → so_anom {k}")
axs[0, 0].axhline(0, color="k", lw=0.5); axs[0, 0].set_title("driver → ανωμαλία αλατότητας"); axs[0, 0].set_xlabel("lag (ημέρες, driver προηγείται)"); axs[0, 0].set_ylabel("r"); axs[0, 0].legend(fontsize=7)
for k in ("inner_nearest", "buoy_nearest", "outer"):
    t = lc_so[(lc_so.driver == "so_anom_river") & (lc_so.target == f"so_anom@{k}")]
    axs[0, 1].plot(t.lag, t.r, label=f"so_anom river → so_anom {k}")
axs[0, 1].set_title("διάδοση της ανωμαλίας αλατότητας από το κελί ποταμών"); axs[0, 1].set_xlabel("lag (ημέρες)"); axs[0, 1].set_ylabel("r"); axs[0, 1].legend(fontsize=8)
for k in ("river", "inner_nearest", "buoy_nearest"):
    for dname, ls in [("friver", ":"), ("pr_72h", "-")]:
        t = lc_chl[(lc_chl.driver == dname) & (lc_chl.target == f"chl_anom@{k}")]
        axs[1, 0].plot(t.lag, t.r, ls, label=f"{dname} → chl_anom {k}")
axs[1, 0].axhline(0, color="k", lw=0.5); axs[1, 0].set_title("driver → ανωμαλία χλωροφύλλης"); axs[1, 0].set_xlabel("lag (ημέρες)"); axs[1, 0].set_ylabel("r"); axs[1, 0].legend(fontsize=7)
for k in ("river", "inner_nearest", "buoy_nearest"):
    t = lc_chl[(lc_chl.driver == f"so_anom@{k}") & (lc_chl.target == f"chl_anom@{k}")]
    axs[1, 1].plot(t.lag, t.r, label=f"so_anom → chl_anom {k}")
axs[1, 1].axhline(0, color="k", lw=0.5); axs[1, 1].set_title("ανωμαλία αλατότητας → ανωμαλία χλωροφύλλης (ίδιο κελί)"); axs[1, 1].set_xlabel("lag (ημέρες)"); axs[1, 1].set_ylabel("r"); axs[1, 1].legend(fontsize=8)
nf_pr = lc_so[lc_so.driver == "pr_72h"].noise_floor.max()
nf_prop = lc_so[lc_so.driver == "so_anom_river"].noise_floor.max()
nf_chl = lc_chl[lc_chl.driver != "friver"].noise_floor.max()
nf_fr = max(lc_so[lc_so.driver == "friver"].noise_floor.max(), lc_chl[lc_chl.driver == "friver"].noise_floor.max())
for a_, nf in zip(axs.flat, (nf_pr, nf_prop, nf_chl, nf_chl)):
    a_.axhspan(-nf, nf, color="grey", alpha=0.15)
fig.suptitle(f"Α2 — lag-correlations (ημερήσιες ανωμαλίες, αυτοσυσχετισμένες· γκρι ζώνη ≈ 2/√n_eff για pr/so drivers ±{nf_pr:.2f}–{nf_prop:.2f}· "
             f"για friver (κλιματολογία, n_eff≈20–70) η ζώνη θα ήταν ±{nf_fr:.2f})· ΜΟΝΤΕΛΟ", fontsize=9)
fig.tight_layout()
wfig(fig, "lagcorr")

fig, axs = plt.subplots(2, 3, figsize=(16, 8))
for j, k in enumerate(("river", "inner_nearest", "buoy_nearest")):
    c = comp_seas[k]
    axs[0, j].plot(c.index, c.values, lw=0.8, alpha=0.6); axs[0, j].plot(c.index, c.mean(axis=1), "k", lw=2, label="μέσος 7 ετών")
    axs[0, j].axvline(0, color="r", ls="--"); axs[0, j].set_title(f"so γύρω από 16/4 (κορύφωση friver) — {LABEL[k]}", fontsize=9)
    axs[0, j].set_xlabel("ημέρες από 16/4"); axs[0, j].set_ylabel("PSU"); axs[0, j].legend(fontsize=8)
    cp = comp_pr[k]; cf = composite(SOA[k], fr_ev, 10, 30)
    axs[1, j].plot(cp.index, cp.mean(axis=1), color="#3b6ea8", lw=2, label="μέσος 10 γεγονότων βροχής pr_72h")
    axs[1, j].fill_between(cp.index, cp.quantile(0.25, axis=1), cp.quantile(0.75, axis=1), color="#3b6ea8", alpha=0.2)
    axs[1, j].plot(cf.index, cf.mean(axis=1), color="#a83b3b", lw=2, label="μέσος 10 πτώσεων so_anom (κελί ποταμών)")
    axs[1, j].axvline(0, color="k", ls="--"); axs[1, j].axhline(0, color="k", lw=0.5)
    axs[1, j].set_title(f"so_anom composite — {LABEL[k]}", fontsize=9); axs[1, j].set_xlabel("ημέρες από το γεγονός"); axs[1, j].set_ylabel("PSU anomaly"); axs[1, j].legend(fontsize=7)
fig.suptitle("Α2 — composites αλατότητας (MEDSEA reanalysis, ΜΟΝΤΕΛΟ)", fontsize=11)
fig.tight_layout()
wfig(fig, "composite_so")

fig, axs = plt.subplots(1, 3, figsize=(16, 4.3))
for j, k in enumerate(("river", "inner_nearest", "buoy_nearest")):
    for lab, col in [("seasonal", "k"), ("pr", "#3b6ea8"), ("fresh", "#a83b3b")]:
        s_ = comp_chl[f"{lab}|{k}"]
        axs[j].plot(s_.index, s_.values, color=col, lw=2, label={"seasonal": "16/4 κορύφωση friver", "pr": "top-10 βροχή", "fresh": "top-10 πτώση so"}[lab])
    axs[j].axvline(0, color="k", ls="--"); axs[j].axhline(0, color="k", lw=0.5)
    axs[j].set_title(f"chl_anom composite — {LABEL[k]}", fontsize=9); axs[j].set_xlabel("ημέρες από το γεγονός"); axs[j].set_ylabel("mg/m³ anomaly"); axs[j].legend(fontsize=7)
fig.suptitle("Α2 — composites χλωροφύλλης (ΜΟΝΤΕΛΟ)", fontsize=11)
fig.tight_layout()
wfig(fig, "composite_chl")

# =============================================================================== (5) veto
say("=" * 78)
say("(5) τι θα έκανε ένα river/weather veto (docs/22 §4.4: κατώφλι = P80 του ίδιου μήνα)")
def fire_days(x: pd.Series, pct: float, monthly: bool) -> tuple[pd.Series, pd.Series]:
    if monthly:
        thr = x.groupby(x.index.month).quantile(pct)
        th = x.index.month.map(thr).values
    else:
        th = np.full(len(x), x.quantile(pct))
    fired = pd.Series(x.values >= th, index=x.index)
    return fired, pd.Series(th, index=x.index)

veto_rows, thr_rows = [], []
for name_, x in [("friver", r * to_m3s), ("pr_72h_mm", pr72)]:
    for pct in (0.5, 0.75, 0.8, 0.9, 0.95):
        for monthly in (True, False):
            fired, th = fire_days(x, pct, monthly)
            py = fired.groupby(fired.index.year).sum()
            full = py[py.index < 2025]
            veto_rows.append(dict(variable=name_, threshold=f"P{int(pct*100)}", per_month=monthly,
                                  days_per_year_mean=full.mean(), days_per_year_min=full.min(), days_per_year_max=full.max(),
                                  days_per_year_std=full.std(), **{f"y{y}": int(v) for y, v in py.items()}))
            if pct == 0.8 and monthly:
                mt = x.groupby(x.index.month).quantile(pct)
                thr_rows.append(pd.DataFrame(dict(variable=name_, month=mt.index, P80=mt.values,
                                                  fire_days_per_month_mean=fired.groupby(fired.index.month).sum().values / 6.58)))
veto = pd.DataFrame(veto_rows)
say("  ημέρες/έτος που πυροδοτεί το veto (2019–2024 πλήρη έτη· 2025 ως 31/7 ξεχωριστά):")
say(veto.round(1).to_string(index=False))
wcsv(veto, "veto_days_per_year")
thr_tab = pd.concat(thr_rows, ignore_index=True)
say("  μηνιαία κατώφλια P80 (friver σε m³/s, pr_72h σε mm) — προσοχή σε μήνες με P80 ≈ 0 mm:")
say(thr_tab.round(3).to_string(index=False))
wcsv(thr_tab, "veto_monthly_p80")

# hit-rate: πόσες ημέρες «πτώσης αλατότητας» (so_z < −1,5 / < −1) στο inner/buoy πέφτουν σε veto ημέρα
hit_rows = []
for k in ("inner_nearest", "buoy_nearest", "river"):
    z = SOZ[k]
    for zthr in (-1.0, -1.5, -2.0):
        drop = z < zthr
        for name_, x in [("friver", r * to_m3s), ("pr_72h_mm", pr72)]:
            for pct in (0.8, 0.9):
                fired, _ = fire_days(x, pct, True)
                fired = fired.reindex(drop.index).fillna(False).astype(bool)
                fired_w = fired | fired.shift(1, fill_value=False) | fired.shift(2, fill_value=False) | fired.shift(3, fill_value=False)
                hit_rows.append(dict(cell=k, z_thr=zthr, n_drop_days=int(drop.sum()), veto_var=name_, threshold=f"P{int(pct*100)}",
                                     n_veto_days=int(fired.sum()),
                                     hit_rate_same_day=float(fired[drop].mean()), chance_same_day=float(fired.mean()),
                                     hit_rate_within_3d=float(fired_w[drop].mean()), chance_within_3d=float(fired_w.mean()),
                                     lift_within_3d=float(fired_w[drop].mean() / fired_w.mean()),
                                     veto_days_with_drop=float(drop[fired].mean()),
                                     base_rate_drop=float(drop.mean()), lift_veto_days=float(drop[fired].mean() / drop.mean())))
# Ευρωστία: το 2024 (καλοκαιρινή γενική πτώση αλατότητας που ήρθε από τα νότια) κυριαρχεί στις ημέρες πτώσης — ξανά χωρίς 2024
for k in ("inner_nearest", "buoy_nearest"):
    z = SOZ[k]; z = z[z.index.year != 2024]
    drop = z < -1.5
    for pct in (0.8, 0.9):
        fired, _ = fire_days(pr72, pct, True)
        fired = fired.reindex(drop.index).fillna(False).astype(bool)
        fired_w = fired | fired.shift(1, fill_value=False) | fired.shift(2, fill_value=False) | fired.shift(3, fill_value=False)
        hit_rows.append(dict(cell=f"{k}_excl2024", z_thr=-1.5, n_drop_days=int(drop.sum()), veto_var="pr_72h_mm", threshold=f"P{int(pct*100)}",
                             n_veto_days=int(fired.sum()),
                             hit_rate_same_day=float(fired[drop].mean()), chance_same_day=float(fired.mean()),
                             hit_rate_within_3d=float(fired_w[drop].mean()), chance_within_3d=float(fired_w.mean()),
                             lift_within_3d=float(fired_w[drop].mean() / fired_w.mean()),
                             veto_days_with_drop=float(drop[fired].mean()),
                             base_rate_drop=float(drop.mean()), lift_veto_days=float(drop[fired].mean() / drop.mean())))
hit = pd.DataFrame(hit_rows)
say("  hit-rate: μερίδιο ημερών με so_z < z_thr που έχουν veto (ίδια μέρα / εντός 3 ημ.), και μερίδιο veto-ημερών με πτώση:")
say(hit.round(3).to_string(index=False))
wcsv(hit, "veto_hitrate")

# docs/21 §3.3 κανόνας (α): rain_24h > 8 mm ΚΑΙ z_sal < −1,5 (και z_turb > 1,5 — δεν υπάρχει turbidity εδώ)
rain8 = pr >= 8.0
rule_rows = []
for k in ("inner_nearest", "buoy_nearest", "river"):
    z = SOZ[k].reindex(pr.index)
    drop = z < -1.5
    both = rain8 & (drop | drop.shift(-1, fill_value=False))
    rule_rows.append(dict(cell=k, rain8_days_per_year=float(rain8.groupby(rain8.index.year).sum()[lambda s_: s_.index < 2025].mean()),
                          rain8_days_total=int(rain8.sum()), drop_days_total=int(drop.sum()),
                          rain8_and_drop_same_or_next_day=int(both.sum()),
                          share_of_rain8_days_with_drop=float(both[rain8].mean()),
                          share_of_drop_days_with_rain8_same_or_prev_day=float((drop & (rain8 | rain8.shift(1, fill_value=False)))[drop].mean()),
                          base_rate_drop=float(drop.mean())))
    rule_rows[-1]["chance_share_rain8_same_or_prev_day"] = float((rain8 | rain8.shift(1, fill_value=False)).mean())
rule = pd.DataFrame(rule_rows)
say("  docs/21 §3.3 κανόνας (α) στο μοντέλο: rain_24h ≥ 8 mm (pr bbox) και so_z < −1,5:")
say(rule.round(3).to_string(index=False))
wcsv(rule, "rule_alpha_rain8")
# Πότε συμβαίνουν οι πτώσεις (so_z < −1,5); ανά μήνα και ανά έτος — για το «το veto καταπίνει τον μισό χειμώνα»
dd_rows = []
for k in ("inner_nearest", "buoy_nearest", "river"):
    drop = SOZ[k] < -1.5
    bym = drop.groupby(drop.index.month).sum(); byy = drop.groupby(drop.index.year).sum()
    dd_rows.append(dict(cell=k, n_total=int(drop.sum()), **{f"m{m:02d}": int(bym.get(m, 0)) for m in range(1, 13)},
                        **{f"y{y}": int(byy.get(y, 0)) for y in range(2019, 2026)}))
dropdist = pd.DataFrame(dd_rows)
say("  κατανομή ημερών πτώσης (so_z < −1,5) ανά μήνα (m01..m12) και έτος (y2019..y2025):")
say(dropdist.to_string(index=False))
wcsv(dropdist, "drop_days_distribution")

fig, axs = plt.subplots(1, 3, figsize=(19, 4.6), gridspec_kw=dict(width_ratios=[1, 1, 1.6]))
v = veto[(veto.per_month) & (veto.variable == "pr_72h_mm")]
axs[0].bar(v.threshold, v.days_per_year_mean, yerr=[v.days_per_year_mean - v.days_per_year_min, v.days_per_year_max - v.days_per_year_mean], color="#3b6ea8", capsize=4)
axs[0].set_title("pr_72h veto ανά μήνα: ημέρες/έτος (μέσος, εύρος 2019–24)"); axs[0].set_ylabel("ημέρες/έτος")
v = veto[(veto.per_month) & (veto.variable == "friver")]
axs[1].bar(v.threshold, v.days_per_year_mean, color="#a83b3b"); axs[1].set_title("friver veto ανά μήνα: ίδιες ημέρες ΚΑΘΕ έτος (std=0)"); axs[1].set_ylabel("ημέρες/έτος")
h = hit[(hit.veto_var == "pr_72h_mm") & (hit.z_thr == -1.5)]
w = 0.35; xs = np.arange(len(h))
axs[2].bar(xs - w / 2, h.hit_rate_within_3d, w, label="πτώσεις so_z<−1,5 που πιάνει (εντός 3 ημ.)", color="#3b6ea8")
axs[2].bar(xs + w / 2, h.veto_days_with_drop, w, label="veto-ημέρες που ΕΧΟΥΝ πτώση", color="#888")
axs[2].plot(xs - w / 2, h.chance_within_3d, "k_", ms=18, mew=2, label="τυχαίο επίπεδο (ημέρες εντός 3 ημ. από veto)")
axs[2].plot(xs + w / 2, h.base_rate_drop, "r_", ms=18, mew=2, label="βασικό ποσοστό ημερών πτώσης")
short = lambda c: c.replace("_nearest", "").replace("_excl2024", "\nχωρίς 2024")
axs[2].set_xticks(xs); axs[2].set_xticklabels([f"{short(a)}\n{b}" for a, b in zip(h.cell, h.threshold)], fontsize=6.5)
axs[2].set_ylim(0, 1); axs[2].legend(fontsize=7); axs[2].set_title("pr_72h veto vs πτώσεις αλατότητας (ΜΟΝΤΕΛΟ)")
fig.suptitle("Α2 — τι θα έκανε το veto του docs/22 §4.4 πάνω στο reanalysis (proxy: βροχή ΣΤΗ ΘΑΛΑΣΣΑ, όχι στη λεκάνη)", fontsize=10)
fig.tight_layout()
wfig(fig, "veto")

say("=" * 78)
say(C.CAVEAT)
say("done.")
