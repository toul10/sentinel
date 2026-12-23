"""
a1_seasonal.py — Εποχικός κύκλος, ετήσιες ανωμαλίες, θαλάσσιοι καύσωνες (MHW) και έλεγχος
του climatology.json πάνω στο Copernicus MEDSEA reanalysis 2019-01-01 → 2026-07-31.

Ερωτήσεις που απαντά (βλ. tools/analysis/FINDINGS_a1.md):
  Q1  Εποχικός κύκλος thetao/so/o2/ph/chl/mlotst στα 4 ονομαστικά κελιά (C.CELLS):
      πλάτος, μήνας max/min, διαετής διασπορά.               → a1_seasonal_cycle.csv, a1_seasonal_summary.csv
  Q2  Ανωμαλίες ανά έτος 2019–2025 (πλήρη έτη) για inner_nearest & buoy_nearest,
      κατάταξη ετών (θερμά/ψυχρά, γλυκά/αλμυρά, υψηλή/χαμηλή chl). → a1_yearly_anomalies.csv, a1_monthly_anomalies.csv
  Q3  Marine heatwaves κατά Hobday et al. 2016 (ημερήσια κλιματολογία, παράθυρο 11 ημ.,
      90ό εκατοστημόριο, ≥5 συνεχόμενες ημέρες, ένωση κενών ≤2 ημ., κατηγορίες Hobday 2018).
      Βάση 2019–2025 = 7 έτη αντί 30 → περιορισμός, βλ. FINDINGS.  → a1_mhw_events.csv, a1_mhw_days_by_year.csv, a1_mhw_sensitivity.csv
  Q4  Πόσο καλά περιγράφει το climatology.json (γραμμή 4 κελιών 40,479 N) την περίοδο
      2019–2026; bias ανά μήνα για thetao/so.                 → a1_clim_bias.csv, a1_clim_bias_yearly.csv
  +   Πλάγιος έλεγχος: thetao inner_nearest vs ΟΛΘ temp_c στις ημερομηνίες δειγματοληψίας ≥2019. → a1_olth_temp_check.csv

Σχήματα (docs/assets/patterns/): a1_seasonal_cycles.png, a1_anomaly_heatmap_thetao.png,
a1_anomaly_heatmap_chl.png, a1_mhw_2023_2025.png, a1_mhw_timeline.png, a1_clim_bias.png

Τρέξιμο (από τη ρίζα του repo, idempotent — ξαναγράφει μόνο τα a1_* αρχεία):
  tools/copernicus/.venv/bin/python tools/analysis/a1_seasonal.py

ΠΡΟΣΟΧΗ: το Copernicus είναι ΜΟΝΤΕΛΟ (reanalysis), όχι μέτρηση — βλ. common.CAVEAT.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common as C  # noqa: E402

PREFIX = "a1"
VARS = ["thetao", "so", "o2", "ph", "chl", "mlotst"]
NAMED = ["inner_nearest", "buoy_nearest", "clim_cell", "outer"]
ANOM_CELLS = ["inner_nearest", "buoy_nearest"]
Y0, Y1 = C.FULL_YEARS  # 2019, 2025

GREEK_VAR = {
    "thetao": "Θερμοκρασία thetao (°C)",
    "so": "Αλατότητα so (PSU)",
    "o2": "Οξυγόνο o2 (mmol/m³)",
    "ph": "pH",
    "chl": "Χλωροφύλλη chl (mg/m³)",
    "mlotst": "Βάθος ανάμειξης mlotst (m)",
}
MONTHS_GR = ["Ιαν", "Φεβ", "Μαρ", "Απρ", "Μαϊ", "Ιουν", "Ιουλ", "Αυγ", "Σεπ", "Οκτ", "Νοε", "Δεκ"]

# Παλέτα (dataviz skill, validated light-mode): σταθερή σειρά ανά κελί, ποτέ κυκλική.
COLOR = {"inner_nearest": "#2a78d6", "buoy_nearest": "#eb6834", "clim_cell": "#1baf7a", "outer": "#eda100"}
MARKER = {"inner_nearest": "o", "buoy_nearest": "s", "clim_cell": "^", "outer": "D"}
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e6e5e1"
DIVERGING = LinearSegmentedColormap.from_list("bluegrayred", ["#2a78d6", "#f0efec", "#e34948"])
MHW_CAT_COLOR = {1: "#f4b6b5", 2: "#e66767", 3: "#c62828", 4: "#7a0f0f"}
MHW_CAT_NAME = {1: "I Moderate", 2: "II Strong", 3: "III Severe", 4: "IV Extreme"}

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK,
    "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
    "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False, "figure.dpi": 130,
    "axes.axisbelow": True,
})


def label(name: str) -> str:
    c = C.CELLS[name]
    if name == "clim_cell":
        return f"clim_cell (μέσος 4 κελιών {C.CELLS[name]['cell_ids'][0]}–{C.CELLS[name]['cell_ids'][-1]}, 40,479 N)"
    est = " ΕΚΤΙΜΗΣΗ" if c.get("estimate") else ""
    return f"{name} {c['cell_id']} ({c['lat']:.3f} N {c['lon']:.3f} E){est}"


def series(df: pd.DataFrame, var: str, name: str) -> pd.Series:
    """Ημερήσια σειρά για ονομαστικό κελί. Για clim_cell = μέσος των 4 κελιών (όπως το climatology.json)."""
    d = C.at(df, name)
    s = d.groupby("time")[var].mean().sort_index()
    s.index = pd.DatetimeIndex(s.index)
    return s


def out(name: str) -> Path:
    return C.OUT_DIR / f"{PREFIX}_{name}.csv"


def fig(name: str) -> Path:
    return C.FIG_DIR / f"{PREFIX}_{name}.png"


# ============================================================================ Q1 seasonal cycle
def q1_seasonal(data: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows, summ = [], []
    for var in VARS:
        for name in NAMED:
            s = series(data[var], var, name)
            s = s[(s.index.year >= Y0) & (s.index.year <= Y1)]
            ym = s.groupby([s.index.year.rename("year"), s.index.month.rename("month")]).mean().unstack("month")
            clim = ym.mean(axis=0)
            inter = ym.std(axis=0, ddof=1)
            daily_std = s.groupby(s.index.month).std(ddof=1)
            for m in range(1, 13):
                rows.append(dict(var=var, unit=C.UNITS[var], cell=name, cell_id=C.CELLS[name]["cell_id"], month=m,
                                 mean=clim[m], std_daily=daily_std[m], std_interannual=inter[m],
                                 min_year_mean=ym[m].min(), max_year_mean=ym[m].max(),
                                 year_of_min=int(ym[m].idxmin()), year_of_max=int(ym[m].idxmax()), n_years=int(ym[m].count())))
            annual = ym.mean(axis=1)
            summ.append(dict(var=var, unit=C.UNITS[var], cell=name, cell_id=C.CELLS[name]["cell_id"],
                             annual_mean=annual.mean(), amplitude=clim.max() - clim.min(),
                             month_max=int(clim.idxmax()), mean_max=clim.max(), month_min=int(clim.idxmin()), mean_min=clim.min(),
                             interannual_std_mean=inter.mean(), interannual_std_max=inter.max(),
                             month_of_max_spread=int(inter.idxmax()), annual_mean_range=annual.max() - annual.min(),
                             amplitude_over_interannual=(clim.max() - clim.min()) / inter.mean()))
    cyc, sm = pd.DataFrame(rows), pd.DataFrame(summ)
    cyc.to_csv(out("seasonal_cycle"), index=False, float_format="%.4f")
    sm.to_csv(out("seasonal_summary"), index=False, float_format="%.4f")

    # --- figure: 2×3, τα 4 κελιά overlaid, ζώνη = ±1 διαετής std
    f, axes = plt.subplots(2, 3, figsize=(12.5, 6.8), constrained_layout=True)
    for ax, var in zip(axes.ravel(), VARS):
        for name in NAMED:
            d = cyc[(cyc["var"] == var) & (cyc.cell == name)].sort_values("month")
            ax.fill_between(d.month, d["mean"] - d.std_interannual, d["mean"] + d.std_interannual, color=COLOR[name], alpha=0.10, lw=0)
            ax.plot(d.month, d["mean"], color=COLOR[name], lw=1.8, marker=MARKER[name], ms=4, mfc="white", mew=1.2)
        ax.set_title(GREEK_VAR[var], loc="left", fontsize=10, color=INK)
        ax.set_xticks(range(1, 13)); ax.set_xticklabels(MONTHS_GR, fontsize=7.5)
        ax.set_xlim(0.6, 12.4)
        if var == "chl":
            ax.set_yscale("log")
    handles = [Line2D([], [], color=COLOR[n], marker=MARKER[n], mfc="white", lw=1.8, label=label(n)) for n in NAMED]
    f.legend(handles=handles, loc="lower center", ncol=2, bbox_to_anchor=(0.5, -0.06), fontsize=8)
    f.suptitle(f"Εποχικός κύκλος (μηνιαίοι μέσοι {Y0}–{Y1}, ζώνη = ±1 διαετής std) — Copernicus MEDSEA reanalysis, ΜΟΝΤΕΛΟ 4,2 km, βάθος 1 m",
               fontsize=10, color=INK)
    f.savefig(fig("seasonal_cycles"), bbox_inches="tight")
    plt.close(f)
    return cyc, sm


# ============================================================================ Q2 yearly anomalies
SEASONS = {"annual": None, "DJF": (12, 1, 2), "MAM": (3, 4, 5), "JJA": (6, 7, 8), "SON": (9, 10, 11)}


def q2_yearly(data: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows, mrows = [], []
    for var in VARS:
        for name in ANOM_CELLS:
            s_all = series(data[var], var, name)
            s = s_all[(s_all.index.year >= Y0) & (s_all.index.year <= Y1)]
            # "season year": Δεκέμβριος πάει στο επόμενο έτος (DJF 2020 = Δεκ 2019 + Ιαν–Φεβ 2020)
            syear = s.index.year + (s.index.month == 12).astype(int)
            for season, months in SEASONS.items():
                if months is None:
                    g = s.groupby(s.index.year)
                else:
                    mask = s.index.month.isin(months)
                    g = s[mask].groupby(syear[mask])
                agg = g.agg(["mean", "count"])
                agg = agg[(agg.index >= Y0) & (agg.index <= Y1)]
                mu, sd = agg["mean"].mean(), agg["mean"].std(ddof=1)
                rank = agg["mean"].rank(ascending=False).astype(int)
                for y, r in agg.iterrows():
                    rows.append(dict(cell=name, cell_id=C.CELLS[name]["cell_id"], var=var, unit=C.UNITS[var], season=season, year=int(y),
                                     mean=r["mean"], anom=r["mean"] - mu, z=(r["mean"] - mu) / sd, rank_high_to_low=int(rank[y]),
                                     n_days=int(r["count"]), period_mean=mu, period_std=sd))
            # μηνιαίες ανωμαλίες (και το 2026 μερικό) ως προς μηνιαία κλιματολογία 2019–2025
            ym = s_all.groupby([s_all.index.year, s_all.index.month]).agg(["mean", "count"])
            ym.index.names = ["year", "month"]
            base = ym[(ym.index.get_level_values("year") >= Y0) & (ym.index.get_level_values("year") <= Y1)]["mean"]
            clim = base.groupby(level="month").mean()
            inter = base.groupby(level="month").std(ddof=1)
            for (y, m), r in ym.iterrows():
                mrows.append(dict(cell=name, cell_id=C.CELLS[name]["cell_id"], var=var, unit=C.UNITS[var], year=int(y), month=int(m),
                                  mean=r["mean"], clim=clim[m], anom=r["mean"] - clim[m], z_interannual=(r["mean"] - clim[m]) / inter[m],
                                  ratio=r["mean"] / clim[m], n_days=int(r["count"]), in_baseline=bool(Y0 <= y <= Y1)))
    ya, ma = pd.DataFrame(rows), pd.DataFrame(mrows)
    ya.to_csv(out("yearly_anomalies"), index=False, float_format="%.4f")
    ma.to_csv(out("monthly_anomalies"), index=False, float_format="%.4f")

    # --- heatmaps year×month, 2 κελιά, thetao & chl
    for var in ["thetao", "chl"]:
        f, axes = plt.subplots(1, 2, figsize=(12, 4.2), constrained_layout=True, sharey=True)
        d = ma[ma["var"] == var]
        vmax = float(np.nanpercentile(np.abs(d.anom), 99))
        norm = TwoSlopeNorm(vcenter=0.0, vmin=-vmax, vmax=vmax)
        for ax, name in zip(axes, ANOM_CELLS):
            piv = d[d.cell == name].pivot(index="year", columns="month", values="anom").sort_index()
            im = ax.imshow(piv.values, cmap=DIVERGING, norm=norm, aspect="auto")
            ax.set_xticks(range(12)); ax.set_xticklabels(MONTHS_GR, fontsize=8)
            ax.set_yticks(range(len(piv.index))); ax.set_yticklabels([f"{y}{'*' if y > Y1 else ''}" for y in piv.index])
            ax.grid(False)
            for i, y in enumerate(piv.index):
                for j, m in enumerate(piv.columns):
                    v = piv.loc[y, m]
                    if np.isfinite(v):
                        ax.text(j, i, f"{v:+.1f}" if var == "thetao" else f"{v:+.2f}", ha="center", va="center", fontsize=6.5,
                                color=INK if abs(v) < 0.6 * vmax else "white")
            ax.set_title(label(name), loc="left", fontsize=9)
        cb = f.colorbar(im, ax=axes, shrink=0.85, pad=0.01)
        cb.set_label(f"ανωμαλία {var} ({C.UNITS[var]}) από μηνιαίο μέσο {Y0}–{Y1}")
        f.suptitle(f"Μηνιαία ανωμαλία {GREEK_VAR[var]} ανά έτος — Copernicus MEDSEA reanalysis (ΜΟΝΤΕΛΟ). * = μερικό έτος (έως 2026-07)",
                   fontsize=10)
        f.savefig(fig(f"anomaly_heatmap_{var}"), bbox_inches="tight")
        plt.close(f)
    return ya, ma


# ============================================================================ Q3 marine heatwaves (Hobday 2016)
def doy366(idx: pd.DatetimeIndex) -> np.ndarray:
    """Ημέρα έτους σε ημερολόγιο 366 ημερών: 1 Μαρτίου = 61 πάντα (η 29/2 = 60 μόνο σε δίσεκτα)."""
    return (idx.dayofyear + ((~idx.is_leap_year) & (idx.month > 2)).astype(int)).to_numpy()


def hobday_clim(s: pd.Series, clim_years: list[int], window: int = 5, pctile: float = 90, smooth: int = 31):
    """Ημερήσια κλιματολογία και κατώφλι (εκατοστημόριο) κατά Hobday et al. 2016.
    Για κάθε doy: όλες οι τιμές των clim_years μέσα σε ±window ημέρες (11 ημέρες) → mean, percentile·
    μετά κυκλικός κινητός μέσος smooth ημερών. Επιστρέφει (clim[366], thr[366], n_per_doy)."""
    base = s[s.index.year.isin(clim_years)]
    d = doy366(base.index)
    v = base.to_numpy()
    by = {k: v[d == k] for k in range(1, 367)}
    clim, thr, n = np.zeros(366), np.zeros(366), np.zeros(366, int)
    for k in range(1, 367):
        pool = np.concatenate([by[((k - 1 + off) % 366) + 1] for off in range(-window, window + 1)])
        clim[k - 1], thr[k - 1], n[k - 1] = pool.mean(), np.percentile(pool, pctile), len(pool)
    half = smooth // 2
    def circ(x):
        pad = np.concatenate([x[-half:], x, x[:half]])
        return np.convolve(pad, np.ones(smooth) / smooth, mode="valid")
    return circ(clim), circ(thr), n


def mhw_events(s: pd.Series, clim: np.ndarray, thr: np.ndarray, min_dur: int = 5, max_gap: int = 2) -> pd.DataFrame:
    """Γεγονότα: ≥min_dur συνεχόμενες ημέρες > thr· γεγονότα που χωρίζονται από κενό ≤max_gap ενώνονται
    (Hobday 2016, joinAcrossGaps). Κατηγορία Hobday et al. 2018 = floor(max_int / (thr−clim) στην κορυφή)."""
    d = doy366(s.index)
    c, t = clim[d - 1], thr[d - 1]
    x = s.to_numpy()
    above = x > t
    runs = []
    i, n = 0, len(x)
    while i < n:
        if above[i]:
            j = i
            while j + 1 < n and above[j + 1]:
                j += 1
            if j - i + 1 >= min_dur:
                runs.append([i, j])
            i = j + 1
        else:
            i += 1
    merged = []
    for r in runs:
        if merged and r[0] - merged[-1][1] - 1 <= max_gap:
            merged[-1][1] = r[1]
        else:
            merged.append(r)
    rows = []
    for a, b in merged:
        anom = x[a:b + 1] - c[a:b + 1]
        k = int(np.argmax(anom))
        width = t[a + k] - c[a + k]
        cat = int(min(4, max(1, np.floor(anom[k] / width)))) if width > 0 else 1
        rows.append(dict(start=s.index[a].date(), end=s.index[b].date(), duration_days=b - a + 1,
                         peak_date=s.index[a + k].date(), max_intensity=anom[k], mean_intensity=anom.mean(),
                         cum_intensity=anom.sum(), max_over_threshold=float((x[a:b + 1] - t[a:b + 1]).max()),
                         thr_minus_clim_at_peak=width, category=cat, category_name=MHW_CAT_NAME[cat],
                         peak_thetao=x[a + k]))
    return pd.DataFrame(rows)


def q3_mhw(thetao: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    clim_years = list(range(Y0, Y1 + 1))
    all_ids = list(C.cells().cell_id)
    named_id = {C.CELLS[n]["cell_id"]: n for n in NAMED if n != "clim_cell"}
    ev_rows, day_rows, sens_rows = [], [], []
    curves = {}
    for cid in all_ids:
        s = thetao[thetao.cell_id == cid].set_index("time")["thetao"].sort_index()
        s.index = pd.DatetimeIndex(s.index)
        assert s.index.is_monotonic_increasing and (s.index.to_series().diff().dropna() == pd.Timedelta("1D")).all()
        clim, thr, npd = hobday_clim(s, clim_years)
        ev = mhw_events(s, clim, thr)
        ev.insert(0, "cell", named_id.get(cid, ""))
        ev.insert(1, "cell_id", cid)
        ev_rows.append(ev)
        d = doy366(s.index)
        anom = s.to_numpy() - clim[d - 1]
        in_ev = np.zeros(len(s), bool)
        for _, e in ev.iterrows():
            in_ev[(s.index.date >= e.start) & (s.index.date <= e.end)] = True
        for y in range(Y0, 2027):
            m = s.index.year == y
            day_rows.append(dict(cell=named_id.get(cid, ""), cell_id=cid, year=y, baseline="2019-2025",
                                 mhw_days=int(in_ev[m].sum()), n_events=int(((ev.start.map(lambda x: x.year) == y)).sum()),
                                 mean_anom=anom[m].mean(), max_anom=anom[m].max(), n_days=int(m.sum()),
                                 cum_intensity=float(anom[m & in_ev].sum())))
        if cid in named_id:
            curves[named_id[cid]] = dict(s=s, clim=clim, thr=thr, ev=ev, npd=npd)
            # Ευαισθησία: leave-one-year-out κλιματολογία (το έτος δεν «φουσκώνει» το δικό του κατώφλι)
            for y in clim_years:
                others = [k for k in clim_years if k != y]
                c2, t2, _ = hobday_clim(s, others)
                ev2 = mhw_events(s, c2, t2)
                m = s.index.year == y
                in2 = np.zeros(len(s), bool)
                for _, e in ev2.iterrows():
                    in2[(s.index.date >= e.start) & (s.index.date <= e.end)] = True
                sens_rows.append(dict(cell=named_id[cid], cell_id=cid, year=y,
                                      mhw_days_7yr=int(in_ev[m].sum()), mhw_days_loyo=int(in2[m].sum()),
                                      n_events_7yr=int((ev.start.map(lambda x: x.year) == y).sum()),
                                      n_events_loyo=int((ev2.start.map(lambda x: x.year) == y).sum()),
                                      thr_mean_shift_loyo_minus_7yr=float((t2 - thr).mean())))
    wrows = []
    for name, cv in curves.items():
        idx = pd.date_range("2020-01-01", "2020-12-31", freq="D")  # δίσεκτο → 366 doy
        d = doy366(idx)
        w = pd.Series(cv["thr"][d - 1] - cv["clim"][d - 1], index=idx)
        for m, v in w.groupby(idx.month).mean().items():
            wrows.append(dict(cell=name, cell_id=C.CELLS[name]["cell_id"], month=int(m), thr_minus_clim=float(v),
                              clim=float(pd.Series(cv["clim"][d - 1], index=idx).groupby(idx.month).mean()[m])))
    pd.DataFrame(wrows).to_csv(out("mhw_threshold_width"), index=False, float_format="%.3f")
    events = pd.concat(ev_rows, ignore_index=True)
    days = pd.DataFrame(day_rows)
    sens = pd.DataFrame(sens_rows)
    events.to_csv(out("mhw_events"), index=False, float_format="%.3f")
    days.to_csv(out("mhw_days_by_year"), index=False, float_format="%.3f")
    sens.to_csv(out("mhw_sensitivity"), index=False, float_format="%.3f")

    # --- figure 2023–2025 with threshold, inner & buoy
    f, axes = plt.subplots(2, 1, figsize=(12.5, 7), constrained_layout=True, sharex=True)
    t0, t1 = pd.Timestamp("2023-01-01"), pd.Timestamp("2025-12-31")
    for ax, name in zip(axes, ANOM_CELLS):
        cv = curves[name]
        s = cv["s"][(cv["s"].index >= t0) & (cv["s"].index <= t1)]
        d = doy366(s.index)
        c, t = cv["clim"][d - 1], cv["thr"][d - 1]
        ax.plot(s.index, c, color=INK2, lw=1.0, label=f"κλιματολογία {Y0}–{Y1} (11-ημ. παράθυρο, 31-ημ. εξομάλυνση)")
        ax.plot(s.index, t, color="#e34948", lw=1.0, ls="--", label="κατώφλι = 90ό εκατοστημόριο")
        ax.plot(s.index, s.values, color=COLOR[name], lw=1.1, label="thetao ημερήσιο (ΜΟΝΤΕΛΟ)")
        ax.fill_between(s.index, t, s.values, where=s.values > t, color="#e34948", alpha=0.35, lw=0, label="ημέρες > κατώφλι")
        k = 0
        for _, e in cv["ev"].iterrows():
            if pd.Timestamp(e.end) < t0 or pd.Timestamp(e.start) > t1:
                continue
            ax.axvspan(pd.Timestamp(e.start), pd.Timestamp(e.end) + pd.Timedelta("1D"), color=MHW_CAT_COLOR[e.category], alpha=0.18, lw=0)
            ax.text(pd.Timestamp(e.peak_date), 33.4 - 1.3 * (k % 2), f"{e.duration_days}ημ·{e.category_name.split()[0]}",
                    ha="center", va="top", fontsize=6.5, color=INK2)
            k += 1
        ax.set_title(label(name), loc="left", fontsize=9.5)
        ax.set_ylabel("°C")
        ax.set_ylim(8, 33.6)
    h, l = axes[0].get_legend_handles_labels()
    f.legend(h, l, loc="lower center", ncol=4, fontsize=8, bbox_to_anchor=(0.5, -0.04))
    f.suptitle("Θαλάσσιοι καύσωνες (MHW, Hobday et al. 2016) 2023–2025 — Copernicus MEDSEA reanalysis, ΜΟΝΤΕΛΟ, βάθος 1 m. "
               f"Βάση {Y0}–{Y1} (7 έτη, όχι 30). Σκίαση = γεγονός ≥5 ημ.", fontsize=9.5)
    f.savefig(fig("mhw_2023_2025"), bbox_inches="tight")
    plt.close(f)

    # --- timeline 2019–2026, 3 named cells (inner, buoy, outer)
    show = [n for n in NAMED if n in curves]
    f, ax = plt.subplots(figsize=(12.5, 3.6), constrained_layout=True)
    for i, name in enumerate(show):
        for _, e in curves[name]["ev"].iterrows():
            ax.barh(i, (pd.Timestamp(e.end) - pd.Timestamp(e.start)).days + 1, left=pd.Timestamp(e.start), height=0.6,
                    color=MHW_CAT_COLOR[e.category], edgecolor="white", lw=0.5)
    ax.set_yticks(range(len(show))); ax.set_yticklabels([label(n) for n in show], fontsize=8)
    ax.invert_yaxis()
    ax.set_xlim(pd.Timestamp("2019-01-01"), pd.Timestamp("2026-08-01"))
    ax.grid(axis="y", visible=False)
    ax.legend(handles=[Patch(color=MHW_CAT_COLOR[k], label=MHW_CAT_NAME[k]) for k in range(1, 5)], loc="lower left", ncol=4, fontsize=8,
              bbox_to_anchor=(0, -0.30))
    ax.set_title(f"Χρονογραμμή MHW 2019–2026 (Hobday 2016, βάση {Y0}–{Y1}) — ΜΟΝΤΕΛΟ Copernicus, όχι μέτρηση", loc="left", fontsize=10)
    f.savefig(fig("mhw_timeline"), bbox_inches="tight")
    plt.close(f)
    return events, days, sens


# ============================================================================ Q4 climatology.json vs 2019–2026
def q4_clim_bias(data: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame]:
    cj = C.climatology_json()
    rows, yrows = [], []
    curves = {}
    for var in ["thetao", "so"]:
        s = series(data[var], var, "clim_cell")  # μέσος 4 κελιών = ό,τι αναπαράγει το json
        ym = s.groupby([s.index.year.rename("year"), s.index.month.rename("month")]).mean().unstack("month")
        avg = np.asarray(cj["vars"][var]["avg"]); std = np.asarray(cj["vars"][var]["std"])
        full = ym.loc[Y0:Y1]
        for m in range(1, 13):
            col_all = ym[m].dropna()  # περιλαμβάνει 2026 για Ιαν–Ιουλ
            col = full[m]
            rows.append(dict(var=var, unit=C.UNITS[var], month=m, json_avg=avg[m - 1], json_std=std[m - 1],
                             recent_mean_2019_2025=col.mean(), recent_std_interannual=col.std(ddof=1),
                             bias_2019_2025=col.mean() - avg[m - 1], bias_over_json_std=(col.mean() - avg[m - 1]) / std[m - 1],
                             n_years_above_json=int((col > avg[m - 1]).sum()), n_years=int(col.count()),
                             recent_mean_incl_2026=col_all.mean(), n_years_incl_2026=int(col_all.count()),
                             bias_incl_2026=col_all.mean() - avg[m - 1], min_year=col_all.min(), year_of_min=int(col_all.idxmin()),
                             max_year=col_all.max(), year_of_max=int(col_all.idxmax()),
                             p_above_json_plus_1std=float((col_all > avg[m - 1] + std[m - 1]).mean())))
        for y, r in ym.iterrows():
            b = r.values - avg
            ok = np.isfinite(b)
            yrows.append(dict(var=var, unit=C.UNITS[var], year=int(y), n_months=int(ok.sum()), mean_bias=np.nanmean(b),
                              months_above_json=int((b[ok] > 0).sum()), months_above_json_plus_1std=int((b[ok] > std[ok]).sum()),
                              max_month_bias=np.nanmax(b), month_of_max_bias=int(np.nanargmax(b) + 1)))
        curves[var] = dict(ym=ym, avg=avg, std=std)
    bias, ybias = pd.DataFrame(rows), pd.DataFrame(yrows)
    bias.to_csv(out("clim_bias"), index=False, float_format="%.4f")
    ybias.to_csv(out("clim_bias_yearly"), index=False, float_format="%.4f")

    # --- figure 2×2: curves + bias bars (σε μονάδες json std)
    f, axes = plt.subplots(2, 2, figsize=(12, 7), constrained_layout=True)
    for j, var in enumerate(["thetao", "so"]):
        cv = curves[var]; x = np.arange(1, 13)
        ax = axes[0, j]
        ax.fill_between(x, cv["avg"] - cv["std"], cv["avg"] + cv["std"], color=INK2, alpha=0.15, lw=0, label="climatology.json ±1 std")
        ax.plot(x, cv["avg"], color=INK2, lw=1.8, label="climatology.json (προϊόν Copernicus, πολυετές)")
        for y, r in cv["ym"].iterrows():
            ax.plot(x, r.values, color=COLOR["clim_cell"], lw=0.7, alpha=0.5)
        ax.plot(x, cv["ym"].loc[Y0:Y1].mean(axis=0).values, color=COLOR["clim_cell"], lw=2.2, marker="^", ms=4, mfc="white",
                label=f"μέσος {Y0}–{Y1} (λεπτές: κάθε έτος 2019–2026)")
        ax.set_title(GREEK_VAR[var] + " — γραμμή 4 κελιών 40,479 N", loc="left", fontsize=10)
        ax.set_xticks(x); ax.set_xticklabels(MONTHS_GR, fontsize=8)
        ax.legend(fontsize=7.5, loc="upper left")
        ax = axes[1, j]
        b = bias[bias["var"] == var]
        ax.bar(x, b.bias_over_json_std, color=np.where(b.bias_over_json_std > 0, "#e34948", "#2a78d6"), width=0.7)
        for xi, (v, n) in enumerate(zip(b.bias_over_json_std, b.n_years_above_json), start=1):
            ax.text(xi, v + (0.05 if v >= 0 else -0.05), f"{n}/7", ha="center", va="bottom" if v >= 0 else "top", fontsize=7, color=INK2)
        ax.axhline(0, color=INK2, lw=0.8); ax.axhline(1, color=INK2, lw=0.6, ls=":")
        ax.set_title(f"Bias {Y0}–{Y1} − json, σε μονάδες json std (ετικέτα: έτη πάνω από το json / 7)", loc="left", fontsize=9)
        ax.set_xticks(x); ax.set_xticklabels(MONTHS_GR, fontsize=8)
    f.suptitle("Πόσο περιγράφει το climatology.json την περίοδο 2019–2026; — Copernicus MEDSEA reanalysis (ΜΟΝΤΕΛΟ vs κλιματολογία του ίδιου μοντέλου)",
               fontsize=10)
    f.savefig(fig("clim_bias"), bbox_inches="tight")
    plt.close(f)
    return bias, ybias


# ============================================================================ side check: OLTH temp vs model
def olth_temp_check(thetao: pd.DataFrame) -> pd.DataFrame:
    o = C.olth("temp_c", by_campaign=True)
    s = series(thetao, "thetao", "inner_nearest")
    o = o[o.time >= s.index.min()].copy()
    o["thetao_inner_nearest"] = s.reindex(pd.DatetimeIndex(o.time)).to_numpy()
    o["diff_olth_minus_model"] = o.value - o.thetao_inner_nearest
    o = o.rename(columns={"value": "olth_mean_4st", "min": "olth_min", "max": "olth_max", "n": "olth_n"})
    o.to_csv(out("olth_temp_check"), index=False, float_format="%.3f")
    return o


# ============================================================================ side check: pH baseline window (spec #2)
def ph_window_check(ph: pd.DataFrame) -> pd.DataFrame:
    """Πόσο «εποχικό» z βγάζει ένα rolling baseline pH ΧΩΡΙΣ trend όρο (μορφή docs/21 §0.9 T2, floor MIN_SIGMA[ph]=0,03):
    residual = ph − trailing median(win)· σ = max(1,4826·MAD trailing(win) του residual, 0,03)· z ανά ημέρα.
    Το ερώτημα (F4 / spec #2, verifier): στην εποχική πτώση Μάι→Ιουν, πόσο συχνά |z|>2 μόνο από την εποχή, για win 14 vs 30 d."""
    rows = []
    for name in ANOM_CELLS:
        s = series(ph, "ph", name)
        for win in (14, 30):
            base = s.rolling(win, min_periods=win).median().shift(1)
            resid = s - base
            mad = resid.rolling(win, min_periods=win).apply(lambda x: np.median(np.abs(x - np.median(x))), raw=True).shift(1)
            sig = (1.4826 * mad).clip(lower=0.03)
            z = resid / sig
            full = (z.index.year >= Y0) & (z.index.year <= Y1)
            allz = z[full].dropna()
            mj = z[full & z.index.month.isin([5, 6])].dropna()
            rows.append(dict(cell=name, window_d=win, n_days_may_jun=len(mj), z_mean_may_jun=mj.mean(),
                             z_p05_may_jun=mj.quantile(0.05), z_min_may_jun=mj.min(),
                             n_abs_z_gt2_may_jun=int((mj.abs() > 2).sum()), n_abs_z_gt3_may_jun=int((mj.abs() > 3).sum()),
                             frac_sigma_floored=float((1.4826 * mad.reindex(allz.index) < 0.03).mean()),
                             n_days_all=len(allz), n_abs_z_gt2_all=int((allz.abs() > 2).sum()),
                             n_abs_z_gt3p5_all=int((allz.abs() > 3.5).sum())))
    t = pd.DataFrame(rows)
    t.to_csv(out("ph_window_check"), index=False, float_format="%.3f")
    return t


# ============================================================================ main
def main() -> None:
    print(C.CAVEAT)
    data = {v: C.load(v) for v in VARS}
    pd.set_option("display.width", 200, "display.max_columns", 30)

    cyc, sm = q1_seasonal(data)
    print("\n== Q1 seasonal summary ==")
    print(sm[["var", "cell", "annual_mean", "amplitude", "month_max", "mean_max", "month_min", "mean_min",
              "interannual_std_mean", "interannual_std_max", "month_of_max_spread", "annual_mean_range"]].round(3).to_string(index=False))

    print("\n== Q1 max month-to-month step of the seasonal cycle (|Δ mean| between consecutive months) ==")
    for var in VARS:
        for name in ANOM_CELLS:
            d = cyc[(cyc["var"] == var) & (cyc.cell == name)].sort_values("month")["mean"].to_numpy()
            step = np.abs(np.diff(np.r_[d, d[0]]))
            print(f"{var:7s} {name:14s} max step {step.max():.3f} {C.UNITS[var]} (μήνας {int(step.argmax()) + 1}→{(int(step.argmax()) + 1) % 12 + 1}), "
                  f"amplitude/interannual_std = {sm[(sm['var'] == var) & (sm.cell == name)].amplitude_over_interannual.iloc[0]:.1f}")

    ya, ma = q2_yearly(data)
    print("\n== Q2 annual anomaly ranking (rank 1 = highest) ==")
    for var in VARS:
        for name in ANOM_CELLS:
            d = ya[(ya["var"] == var) & (ya.cell == name) & (ya.season == "annual")].sort_values("rank_high_to_low")
            print(f"{var:7s} {name:14s} " + "  ".join(f"{int(r.year)}:{r.anom:+.3f}" for _, r in d.iterrows())
                  + f"   (std ετήσιων μέσων {d.period_std.iloc[0]:.3f} {C.UNITS[var]})")
    print("\n== Q2 JJA thetao anomaly ==")
    d = ya[(ya["var"] == "thetao") & (ya.season == "JJA")].pivot(index="year", columns="cell", values="anom").round(2)
    print(d.to_string())

    events, days, sens = q3_mhw(data["thetao"])
    print("\n== Q3 MHW events (inner_nearest, buoy_nearest, outer) ==")
    named_ev = events[events.cell != ""]
    print(named_ev[["cell", "start", "end", "duration_days", "max_intensity", "mean_intensity", "cum_intensity", "category_name", "peak_thetao"]]
          .round(2).to_string(index=False))
    print("\n== Q3 MHW days per year (named cells) ==")
    print(days[days.cell != ""].pivot(index="year", columns="cell", values="mhw_days").to_string())
    print("\n== Q3 MHW days per year — gulf mean over 37 cells ==")
    print(days.groupby("year").agg(mhw_days_mean=("mhw_days", "mean"), mhw_days_min=("mhw_days", "min"), mhw_days_max=("mhw_days", "max"),
                                   mean_anom=("mean_anom", "mean")).round(2).to_string())
    print("\n== Q3 threshold width (90ό εκατοστημόριο − κλιματολογία) ανά μήνα, °C ==")
    print(pd.read_csv(out("mhw_threshold_width")).pivot(index="month", columns="cell", values="thr_minus_clim").round(2).T.to_string())
    print(f"γεγονότα ανά ονομαστικό κελί: {named_ev.cell.value_counts().to_dict()}")
    cold = named_ev[named_ev.start.map(lambda x: x.month).isin([10, 11, 12, 1, 2])].cell.value_counts()
    print("γεγονότα που ξεκινούν Οκτ–Φεβ ανά κελί: " + ", ".join(f"{c}: {int(cold.get(c, 0))}/{int(n)}" for c, n in named_ev.cell.value_counts().items()))
    print("\n== Q3 sensitivity 7yr vs leave-one-year-out ==")
    print(sens.to_string(index=False))
    print(f"\nκατηγορίες σε όλα τα 37 κελιά: {events.category_name.value_counts().to_dict()}, σύνολο γεγονότων {len(events)}, "
          f"μέση διάρκεια {events.duration_days.mean():.1f} ημ., max διάρκεια {events.duration_days.max()} ημ.")

    bias, ybias = q4_clim_bias(data)
    print("\n== Q4 climatology.json bias per month ==")
    print(bias[["var", "month", "json_avg", "json_std", "recent_mean_2019_2025", "recent_std_interannual", "bias_2019_2025",
                "bias_over_json_std", "n_years_above_json", "bias_incl_2026", "p_above_json_plus_1std"]].round(3).to_string(index=False))
    print("\n== Q4 extreme year-month per month (min/max μηνιαίου μέσου 2019–2026 και έτος) ==")
    print(bias[["var", "month", "json_avg", "min_year", "year_of_min", "max_year", "year_of_max"]].round(3).to_string(index=False))
    print("\n== Q4 yearly bias ==")
    print(ybias.round(3).to_string(index=False))
    for var in ["thetao", "so"]:
        b = bias[bias["var"] == var]
        print(f"{var}: μέσο bias {Y0}–{Y1} = {b.bias_2019_2025.mean():+.3f} {C.UNITS[var]} "
              f"(min {b.bias_2019_2025.min():+.3f} μήνας {int(b.loc[b.bias_2019_2025.idxmin(), 'month'])}, "
              f"max {b.bias_2019_2025.max():+.3f} μήνας {int(b.loc[b.bias_2019_2025.idxmax(), 'month'])}); "
              f"μέσο bias/std = {b.bias_over_json_std.mean():+.2f}; μήνες με bias>0: {int((b.bias_2019_2025 > 0).sum())}/12; "
              f"έτη-μήνες πάνω από json: {int(b.n_years_above_json.sum())}/{int(b.n_years.sum())}; "
              f"json std μέσο {b.json_std.mean():.3f} vs διαετές std 2019–2025 μέσο {b.recent_std_interannual.mean():.3f}")

    o = olth_temp_check(data["thetao"])
    print("\n== side check: ΟΛΘ temp_c (μέσος 4 σταθμών) vs thetao inner_nearest την ίδια ημέρα ==")
    print(o.assign(time=o.time.dt.strftime("%Y-%m-%d")).round(2).to_string(index=False))
    print(f"n={len(o)}, μέση διαφορά ΟΛΘ−μοντέλο = {o.diff_olth_minus_model.mean():+.2f} °C, "
          f"RMSE = {np.sqrt((o.diff_olth_minus_model ** 2).mean()):.2f} °C, |diff| max = {o.diff_olth_minus_model.abs().max():.2f} °C")

    pw = ph_window_check(data["ph"])
    print("\n== side check: pH rolling baseline χωρίς trend όρο — z Μάι–Ιουν (2019–2025) για παράθυρο 14 vs 30 ημ., floor 0,03 ==")
    print(pw.round(3).to_string(index=False))

    print("\nΑρχεία:")
    for p in sorted(list(C.OUT_DIR.glob(f"{PREFIX}_*.csv")) + list(C.FIG_DIR.glob(f"{PREFIX}_*.png"))):
        print(f"  {p.relative_to(C.ROOT)}  ({p.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
