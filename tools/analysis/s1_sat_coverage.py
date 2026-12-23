"""
s1_sat_coverage.py — ΠΟΣΟ ΣΥΧΝΑ ΞΕΡΟΥΜΕ ΠΡΑΓΜΑΤΙΚΑ τη θερμοκρασία του μυχού.

ΓΙΑΤΙ ΥΠΑΡΧΕΙ. Το δορυφορικό 1 km δίνει για πρώτη φορά pixel ΜΕΣΑ στον μυχό (409 m από τη
Νέα Παραλία, έναντι 19,5 km του μοντέλου). Αυτό όμως απαντά μόνο στο «ΠΟΥ». Το «ΠΟΤΕ» είναι
ανοιχτό και κρίνει τι μπορεί να χτιστεί πάνω του: το L3S είναι ΠΑΡΑΤΗΡΗΣΗ με κενά — ό,τι
κρύβει σύννεφο δεν μετρήθηκε. Πριν πει οποιοδήποτε επόμενο ταςκ «ο δορυφόρος δείχνει X στον
μυχό», πρέπει να ξέρει σε πόσες ημέρες υπάρχει X. Αυτό μετρά αυτό το script.

Ο ΔΙΑΧΩΡΙΣΜΟΣ ΠΟΥ ΚΡΑΤΑΕΙ ΟΛΟ ΤΟ ΥΠΟΛΟΙΠΟ ΤΙΜΙΟ (docs/80 A2):
  L3S  = ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ (skin ~10 µm) — έχει κενά, και τα κενά ΜΕΤΡΙΟΥΝΤΑΙ εδώ.
  L4   = ΑΝΑΛΥΣΗ. Η κάλυψή του είναι 100 % ΕΞ ΟΡΙΣΜΟΥ (OI παρεμβολή), όχι επειδή μετρήθηκε.
         Η διαφορά των δύο ποσοστών είναι ακριβώς το ποσοστό ημερών που το L4 «γνωρίζει»
         χωρίς παρατήρηση στο ίδιο pixel.

ΤΙ ΑΠΑΝΤΑ (§ = ερώτημα του ταςκ S1):
  §2 Κάλυψη L3S στο pixel του μυχού: % ημερών με τιμή, ανά έτος, ανά μήνα, ανά έτος×μήνα·
     εποχική μεροληψία (χειμώνας/σύννεφα)· μεγαλύτερο κενό· μέσο μήκος συνεχόμενης κάλυψης.
     → s1_sat_coverage.csv, s1_coverage_by_year.png, s1_coverage_by_month.png, s1_gaps.png
  §3 Χάρτης: υγρά pixel ανά προϊόν, βόρειο όριο, ποια σημεία ενδιαφέροντος έχουν ΔΙΚΟ ΤΟΥΣ
     υγρό pixel και ποια απλώς ένα κοντινό. → s1_sat_points.csv, s1_sat_grid.csv,
     s1_coverage_map.png

ΤΑ ΚΕΝΑ ΚΟΒΟΝΤΑΙ ΣΤΟ ΟΡΙΟ ΤΗΣ ΠΕΡΙΟΔΟΥ: το longest_gap_days στις γραμμές period_type=year /
month_of_year είναι υπολογισμένο ΜΕΣΑ στη χρονιά (ή στον μήνα), άρα ΥΠΟΕΚΤΙΜΑ — το χειμωνιάτικο
κενό ξεκινά Δεκέμβριο και τελειώνει Μάρτιο (2011: η γραμμή του έτους δείχνει 84 ημέρες, το
πραγματικό κενό 2011-12-10 → 2012-03-18 είναι 100). Το αληθινό μέγιστο είναι στη γραμμή
period_type=all, και τα πραγματικά διαστήματα στο s1_gaps.png (gap_spans()).

ΔΥΟ ΞΕΧΩΡΙΣΤΕΣ ΕΡΩΤΗΣΕΙΣ ΑΝΑ ΣΗΜΕΙΟ (δεν συγχέονται):
  in_pixel_wet  = το σημείο πέφτει μέσα σε ΥΓΡΟ pixel; (οι 4 σταθμοί ΟΛΘ: ΟΧΙ, ακόμη και στο 1 km)
  dist_m        = πόσο απέχει το κοντινότερο υγρό pixel. Σε ΜΕΤΡΑ.

ΜΕΤΡΟ ΣΥΓΚΡΙΣΗΣ (control): το πιο «ανοιχτό» υγρό pixel ΤΟΥ BBOX — αυτό με τη μεγαλύτερη
απόσταση από στεριανό pixel. Προσοχή: κάθεται στη νότια άκρη του bbox, άρα τα 11,8 km του από
τη στεριά είναι ΚΑΤΩ ΟΡΙΟ (ο κόλπος συνεχίζει νότια, εκτός κατεβάσματος) — δεν είναι «το πιο
ανοιχτό νερό του Θερμαϊκού», ίδιο καβεάτ με το `outer` κελί του common.py. Η κάλυψη του μυχού είναι ερμηνεύσιμη μόνο απέναντι σε αυτό:
δείχνει τι είναι σύννεφο (κοινό) και τι είναι γειτνίαση με στεριά (τοπικό).

Τρέξιμο (από τη ρίζα, idempotent — δύο τρεξίματα ίδιο md5):
  tools/copernicus/.venv/bin/python tools/analysis/s1_sat_coverage.py

ΠΡΟΣΟΧΗ: βλ. sat.CAVEAT. Καμία γραμμή εδώ δεν είναι in-situ μέτρηση του Θερμαϊκού.
"""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common as C  # noqa: E402
import sat  # noqa: E402

PREFIX = "s1"

INK, INK2, GRID = "#0b0b0b", "#52514e", "#e6e5e1"
COLOR = {"mychos": "#2a78d6", "open_control": "#eda100", "r04c07": "#1baf7a",
         "buoy_pkm": "#eb6834", "wet_mean": "#52514e"}
MONTHS_GR = ["Ιαν", "Φεβ", "Μαρ", "Απρ", "Μάι", "Ιουν", "Ιουλ", "Αυγ", "Σεπ", "Οκτ", "Νοε", "Δεκ"]

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK,
    "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
    "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False, "figure.dpi": 130,
    "axes.axisbelow": True,
})

# Τα σημεία που μπαίνουν στην αναλυτική κάλυψη (τα υπόλοιπα μόνο στο s1_sat_points.csv).
DETAIL_SCOPES = ["mychos", "open_control", "r04c07", "buoy_pkm"]

# Δύο περίοδοι, γιατί η κάλυψη του L3S ΔΕΝ είναι σταθερή στον χρόνο. Το όριο ΔΕΝ διαλέχτηκε
# αυθαίρετα: στο pixel του μυχού τα έτη 2008–2021 κάθονται στο 12,6–31,2 % (μέσος 19,6 %) και
# από το 2022 και μετά στο 34,5–63,8 %. Ένας μέσος όρος 2008–2026 κρύβει και τα δύο άκρα — ό,τι
# λέγεται για «σήμερα» λέγεται με τα νούμερα της δεύτερης περιόδου.
# ΤΙ ΔΕΝ ΞΕΡΟΥΜΕ: ΓΙΑΤΙ ανέβηκε. Η προφανής υπόθεση (περισσότεροι αισθητήρες στο μωσαϊκό του
# προϊόντος) ΔΕΝ ελέγχθηκε εδώ και δεν γράφεται ως αιτία. Ούτε εξηγείται η βουτιά του 2020, που
# χτυπά ταυτόχρονα μυχό (12,6 %), control (36,1 %) και μέσο όρο υγρών pixel (24,2 %) — δηλαδή
# είναι κάτι του προϊόντος/των αισθητήρων, όχι κάτι της ακτής.
ERAS = [(2008, 2021), (2022, 2026)]


def out(name: str) -> Path:
    return C.OUT_DIR / f"{PREFIX}_{name}.csv"


def fig(name: str) -> Path:
    return C.FIG_DIR / f"{PREFIX}_{name}.png"


# ============================================================================ γεωμετρία
def dist_to_land_km(product: str) -> pd.Series:
    """Απόσταση κάθε ΥΓΡΟΥ pixel από το κοντινότερο ΣΤΕΡΙΑΝΟ pixel του bbox — το μέτρο του
    πόσο «ανοιχτό» είναι. Χρειάζεται και για το control και για την ερμηνεία της κάλυψης:
    το σύννεφο είναι περιφερειακό, η γειτνίαση με στεριά τοπική."""
    g = sat.grid(product)
    wet = sat.is_wet(product)
    w = g[g.pixel_id.map(wet).fillna(False)]
    land = g[~g.pixel_id.map(wet).fillna(False)]
    d = np.array([C.dist_km(land.lat.values, land.lon.values, la, lo).min()
                  for la, lo in zip(w.lat, w.lon)])
    return pd.Series(d, index=w.pixel_id.values, name="dist_land_km")


def open_control(product: str) -> dict:
    """Το πιο ανοιχτό υγρό pixel — ντετερμινιστικό: max απόσταση από στεριά, ισοπαλίες λύνονται
    με το pixel_id (αλφαβητικά) ώστε δύο τρεξίματα να δίνουν το ίδιο."""
    d = dist_to_land_km(product)
    best = d[d == d.max()].sort_index()
    pid = str(best.index[0])
    row = sat.grid(product).set_index("pixel_id").loc[pid]
    return dict(pixel_id=pid, lat=float(row.lat), lon=float(row.lon), dist_land_km=float(d[pid]))


def scope_pixels(product: str) -> dict[str, dict]:
    """pixel_id ανά scope. Για τα ονομαστικά σημεία = το κοντινότερο ΥΓΡΟ pixel τους."""
    sc: dict[str, dict] = {}
    for name in DETAIL_SCOPES:
        if name == "open_control":
            oc = open_control(product)
            sc[name] = dict(pixel_id=oc["pixel_id"], lat=oc["lat"], lon=oc["lon"],
                            label="control: το πιο ανοιχτό υγρό pixel του bbox")
        else:
            a = sat.at_point(*sat.POINTS[name]["lat_lon"], product=product)
            sc[name] = dict(pixel_id=a["pixel_id"], lat=a["lat"], lon=a["lon"],
                            label=sat.POINTS[name]["label"])
    return sc


# ============================================================================ §2 κάλυψη
def runs_of(present: np.ndarray) -> tuple[list[int], list[int]]:
    """Μήκη συνεχόμενων ημερών ΜΕ τιμή και ΧΩΡΙΣ τιμή, πάνω σε ΠΛΗΡΗ ημερήσιο άξονα.
    Αν μετρηθούν στις γραμμές που υπάρχουν, οι απούσες ημέρες γίνονται αόρατες."""
    runs = [(k, len(list(g))) for k, g in itertools.groupby(present)]
    return [n for k, n in runs if k], [n for k, n in runs if not k]


def coverage_rows(product: str, scope: str, pixel_id: str, s: pd.Series) -> list[dict]:
    """Γραμμές κάλυψης για μία σειρά `s` (index = ΠΛΗΡΗΣ ημερήσιος άξονας, τιμές = sst_c)."""
    present = s.notna()
    rows: list[dict] = []

    def block(period_type: str, period, mask: pd.Series) -> dict:
        p = present[mask]
        obs, gaps = runs_of(p.values)
        return dict(
            product=product, scope=scope, pixel_id=pixel_id,
            period_type=period_type, period=period,
            n_days_possible=int(mask.sum()), n_obs=int(p.sum()),
            pct_days=round(100.0 * p.mean(), 2) if mask.sum() else np.nan,
            longest_gap_days=int(max(gaps)) if gaps else 0,
            mean_gap_days=round(float(np.mean(gaps)), 2) if gaps else np.nan,
            mean_run_days=round(float(np.mean(obs)), 2) if obs else np.nan,
            max_run_days=int(max(obs)) if obs else 0,
        )

    all_true = pd.Series(True, index=s.index)
    rows.append(block("all", "1982-2026" if product == "rep" else "2008-2026", all_true))
    for y0, y1 in ERAS:  # η κάλυψη του L3S ΔΕΝ είναι σταθερή στον χρόνο — βλ. ERAS
        rows.append(block("era", f"{y0}-{y1}", pd.Series(s.index.year, index=s.index).between(y0, y1)))
    for y, m in s.groupby(s.index.year).groups.items():
        rows.append(block("year", str(y), s.index.year == y))
    for mo in range(1, 13):
        rows.append(block("month_of_year", f"{mo:02d}", s.index.month == mo))
    y0, y1 = ERAS[-1]
    recent = pd.Series(s.index.year, index=s.index).between(y0, y1).values
    for mo in range(1, 13):
        rows.append(block(f"month_of_year_{y0}_{y1}", f"{mo:02d}", (s.index.month == mo) & recent))
    for (y, mo), _ in s.groupby([s.index.year, s.index.month]).groups.items():
        rows.append(block("year_month", f"{y}-{mo:02d}",
                          (s.index.year == y) & (s.index.month == mo)))
    return rows


def check_quality_levels() -> list[int]:
    """«Ανά quality_level» — και η απάντηση είναι ότι δεν υπάρχει «ανά».

    Στο κατέβασμα του 2026-09-08 ΟΛΕΣ οι 2.710.246 τιμές του L3S έχουν quality_level = 5
    (best). Το προϊόν δεν παραδίδει χαμηλότερες βαθμίδες: δεν υπάρχει «χαλαρότερο» κατώφλι
    να πέσουμε για να κερδίσουμε κάλυψη — η κάλυψη που μετράμε ΕΙΝΑΙ ήδη η κάλυψη best
    quality. Αν κάποτε ένα νέο κατέβασμα φέρει και άλλες βαθμίδες, αυτό εδώ σπάει και η
    ανάλυση ξαναγράφεται με ανάλυση ανά βαθμίδα (αντί να το προσπεράσει σιωπηλά)."""
    q = sorted(int(x) for x in sat.load("l3s").quality_level.unique())
    if q != [5]:
        raise RuntimeError(f"το L3S έχει πλέον quality_level {q} — η κάλυψη πρέπει να σπάσει ανά βαθμίδα")
    return q


def coverage_table() -> pd.DataFrame:
    """§2. Αναλυτική κάλυψη L3S στα scopes· για L4/REP μόνο η γραμμή «all» + ανά έτος, γιατί
    είναι 100 % ΕΞ ΟΡΙΣΜΟΥ και το CSV δεν πρέπει να μοιάζει σαν να μετρήθηκε κάτι."""
    rows: list[dict] = []

    # --- L3S, αναλυτικά
    sc = scope_pixels("l3s")
    d3 = sat.load("l3s")
    idx = sat.days("l3s")
    for name, info in sc.items():
        s = (d3[d3.pixel_id == info["pixel_id"]].set_index("time").sst_c.reindex(idx))
        rows += coverage_rows("l3s", name, info["pixel_id"], s)

    # --- L3S, μέσος όρος ΟΛΩΝ των υγρών pixel: το «περιφερειακό» σήμα (σύννεφα), για να
    #     ξεχωρίζει από το τοπικό (γειτνίαση με στεριά).
    n_wet = int(sat.is_wet("l3s").sum())
    per_day = d3.groupby("time").size().reindex(idx, fill_value=0)
    frac = per_day / n_wet
    yr = pd.Series(idx.year, index=idx)
    e0, e1 = ERAS[-1]
    for period_type, keys in (
            ("all", [("2008-2026", pd.Series(True, index=idx))]),
            ("era", [(f"{y0}-{y1}", yr.between(y0, y1)) for y0, y1 in ERAS]),
            ("year", [(str(y), idx.year == y) for y in sorted(set(idx.year))]),
            ("month_of_year", [(f"{m:02d}", idx.month == m) for m in range(1, 13)]),
            (f"month_of_year_{e0}_{e1}",
             [(f"{m:02d}", (idx.month == m) & yr.between(e0, e1).values) for m in range(1, 13)])):
        for period, m in keys:
            m = pd.Series(np.asarray(m), index=idx) if not isinstance(m, pd.Series) else m
            rows.append(dict(product="l3s", scope="wet_mean", pixel_id=f"{n_wet} υγρά pixel",
                             period_type=period_type, period=period,
                             n_days_possible=int(m.sum()), n_obs=int(round(frac[m].sum())),
                             pct_days=round(100.0 * float(frac[m].mean()), 2),
                             longest_gap_days=np.nan, mean_gap_days=np.nan,
                             mean_run_days=np.nan, max_run_days=np.nan))

    # --- L4 / REP: γεμάτα εξ ορισμού. Ελέγχεται (δεν υποτίθεται) και γράφεται μία γραμμή.
    for prod in ("l4", "rep"):
        idx_p = sat.days(prod)
        a = sat.at_point(*sat.POINTS["mychos"]["lat_lon"], product=prod)
        d = sat.load(prod)
        s = d[d.pixel_id == a["pixel_id"]].set_index("time").sst_c.reindex(idx_p)
        rows += [r for r in coverage_rows(prod, "mychos", a["pixel_id"], s)
                 if r["period_type"] in ("all", "year")]

    # --- Μία γραμμή ανά προϊόν για τον χάρτη (§3): πόσα υγρά pixel, πού φτάνει βόρεια.
    for prod in sat.PRODUCTS:
        g, c = sat.grid(prod), sat.cells(prod)
        d = sat.load(prod)
        idx_p = sat.days(prod)
        rows.append(dict(product=prod, scope="product", pixel_id=f"{g.i.max()+1}x{g.j.max()+1}",
                         period_type="all", period=f"{idx_p[0]:%Y-%m-%d}..{idx_p[-1]:%Y-%m-%d}",
                         n_days_possible=len(idx_p), n_obs=int(d.time.nunique()),
                         pct_days=round(100.0 * d.time.nunique() / len(idx_p), 2),
                         longest_gap_days=np.nan, mean_gap_days=np.nan,
                         mean_run_days=np.nan, max_run_days=np.nan,
                         n_wet_pixels=len(c), north_wet_lat=round(float(c.lat.max()), 4),
                         north_bbox_lat=round(float(g.lat.max()), 4)))

    t = pd.DataFrame(rows)
    order = {"all": 0, "era": 1, "year": 2, "month_of_year": 3,
             f"month_of_year_{ERAS[-1][0]}_{ERAS[-1][1]}": 4, "year_month": 5}
    t = t.sort_values(["product", "scope", "period_type", "period"],
                      key=lambda s: s.map(order) if s.name == "period_type" else s)
    return t.reset_index(drop=True)


# ============================================================================ §3 σημεία & χάρτης
SOURCE_CLASS = {"mychos": "σημείο ενδιαφέροντος (καμία πηγή ως σήμερα)",
                "r04c07": "ΜΟΝΤΕΛΟ (MEDSEA 4,2 km — το κοντινότερο υγρό κελί του)",
                "buoy_pkm": "μελλοντική ΜΕΤΡΗΣΗ (σημαδούρα ΠΚΜ — θέση ΕΚΤΙΜΗΣΗ)"}


def points_table() -> pd.DataFrame:
    """§3. Ανά σημείο × προϊόν: έχει ΔΙΚΟ του υγρό pixel; πόσο απέχει το κοντινότερο; πόσο
    καλυμμένο είναι αυτό;"""
    rows = []
    for prod in sat.PRODUCTS:
        idx = sat.days(prod)
        dl = dist_to_land_km(prod)
        c = sat.cells(prod).set_index("pixel_id")
        names = list(sat.POINTS) + ["open_control"]
        for name in names:
            if name == "open_control":
                oc = open_control(prod)
                a = sat.at_point(oc["lat"], oc["lon"], product=prod)
                label, est, note = ("control: πιο ανοιχτό υγρό pixel", False,
                                    "μέγιστη απόσταση από στεριανό pixel — μέτρο σύγκρισης")
                cls = "control (ίδιο προϊόν)"
            else:
                p = sat.POINTS[name]
                a = sat.at_point(*p["lat_lon"], product=prod)
                label, est, note = p["label"], p["estimate"], p["note"]
                cls = SOURCE_CLASS.get(name, "ΜΕΤΡΗΣΗ (ΟΛΘ, in-situ) — μέσα στη λιμενολεκάνη")
            cc = c.loc[a["pixel_id"]]
            rows.append(dict(
                product=prod, grid=a["grid"], point=name, label=label, source_class=cls,
                position_is_estimate=est,
                target_lat=round(a["target_lat"], 6), target_lon=round(a["target_lon"], 6),
                own_pixel_id=a["own_pixel_id"], in_pixel_wet=a["in_pixel_wet"],
                own_mask=a["own_mask"],
                nearest_wet_pixel_id=a["pixel_id"],
                nearest_wet_lat=round(a["lat"], 5), nearest_wet_lon=round(a["lon"], 5),
                nearest_wet_dist_m=round(a["dist_m"], 0),
                dist_land_km=round(float(dl[a["pixel_id"]]), 2),
                n_days_possible=len(idx), n_obs=int(a["n_obs"]),
                pct_days=round(100.0 * a["n_obs"] / len(idx), 2),
                first_obs=f"{cc['first']:%Y-%m-%d}", last_obs=f"{cc['last']:%Y-%m-%d}",
                note=note,
            ))
    t = pd.DataFrame(rows).sort_values(["product", "point"]).reset_index(drop=True)
    return t


def grid_table() -> pd.DataFrame:
    """§3. Ο χάρτης: κάθε ΥΓΡΟ pixel κάθε προϊόντος με την κάλυψή του. Το join με άλλα ταςκ
    γίνεται σε (grid, pixel_id) — τα l3s/l4 μοιράζονται πλέγμα, το rep ΟΧΙ."""
    rows = []
    for prod in sat.PRODUCTS:
        idx = sat.days(prod)
        dl = dist_to_land_km(prod)
        c = sat.cells(prod).copy()
        c["product"] = prod
        c["dist_land_km"] = c.pixel_id.map(dl).round(2)
        c["pct_days"] = (100.0 * c.n_obs / len(idx)).round(2)
        c["n_days_possible"] = len(idx)
        c["first_obs"] = c["first"].dt.strftime("%Y-%m-%d")
        c["last_obs"] = c["last"].dt.strftime("%Y-%m-%d")
        c["lat"] = c.lat.round(5)
        c["lon"] = c.lon.round(5)
        rows.append(c[["product", "grid", "pixel_id", "i", "j", "lat", "lon", "mask",
                       "dist_land_km", "n_days_possible", "n_obs", "pct_days",
                       "first_obs", "last_obs"]])
    t = pd.concat(rows, ignore_index=True)
    return t.sort_values(["product", "pixel_id"]).reset_index(drop=True)


# ============================================================================ σχήματα
def fig_by_year(cov: pd.DataFrame) -> None:
    f, ax = plt.subplots(figsize=(7.4, 3.4))
    d = cov[(cov["product"] == "l3s") & (cov.period_type == "year")]
    for scope in ["wet_mean", "open_control", "mychos"]:
        s = d[d.scope == scope].sort_values("period")
        ax.plot(s.period.astype(int), s.pct_days, marker="o", ms=3.5, lw=1.6,
                color=COLOR[scope],
                label={"wet_mean": "μέσος όρος όλων των υγρών pixel",
                       "open_control": "control: πιο ανοιχτό pixel",
                       "mychos": "pixel του μυχού (409 m)"}[scope])
    ax.axhline(100, color=INK2, lw=0.8, ls="--")
    ax.text(2008.2, 97, "L4: 100 % — ΠΑΡΕΜΒΟΛΗ, όχι παρατήρηση", color=INK2, fontsize=8, va="top")
    ax.set_ylim(0, 105)
    ax.set_ylabel("% ημερών με ΠΑΡΑΤΗΡΗΣΗ L3S")
    ax.set_title("Πόσο συχνά υπάρχει πραγματική δορυφορική παρατήρηση, ανά έτος\n"
                 "L3S 1 km (ΠΑΡΑΤΗΡΗΣΗ, skin ~10 µm) — το 2026 φτάνει ως 31/8", loc="left", fontsize=10)
    ax.set_xticks(range(2008, 2027, 2))
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncols=3, fontsize=8)
    f.savefig(fig("coverage_by_year"), bbox_inches="tight")
    plt.close(f)


def fig_by_month(cov: pd.DataFrame) -> None:
    f, ax = plt.subplots(figsize=(7.4, 3.4))
    d = cov[(cov["product"] == "l3s") & (cov.period_type == "month_of_year")]
    w = 0.27
    x = np.arange(12)
    for k, scope in enumerate(["mychos", "open_control", "wet_mean"]):
        s = d[d.scope == scope].sort_values("period")
        ax.bar(x + (k - 1) * w, s.pct_days.values, width=w, color=COLOR[scope],
               label={"wet_mean": "μέσος όρος υγρών pixel",
                      "open_control": "control: πιο ανοιχτό pixel",
                      "mychos": "pixel του μυχού"}[scope])
    ax.set_xticks(x, MONTHS_GR)
    ax.set_ylabel("% ημερών με παρατήρηση")
    ax.set_title("Εποχική μεροληψία: τον χειμώνα ο δορυφόρος δεν βλέπει\n"
                 "L3S 1 km, όλα τα έτη 2008–2026", loc="left", fontsize=10)
    ax.legend(loc="upper left", fontsize=8)
    f.savefig(fig("coverage_by_month"), bbox_inches="tight")
    plt.close(f)


def gap_spans(s: pd.Series) -> pd.DataFrame:
    """Τα κενά ως διαστήματα (start, end, n) — ΧΩΡΙΣ κόψιμο στο όριο του έτους. Το χειμωνιάτικο
    κενό ξεκινά Δεκέμβριο και τελειώνει Μάρτιο: αν μετρηθεί ανά ημερολογιακό έτος (όπως στις
    γραμμές period_type=year του CSV) εμφανίζεται μικρότερο απ' ό,τι είναι."""
    v = s.notna().values
    rows, i = [], 0
    for k, grp in itertools.groupby(v):
        n = len(list(grp))
        if not k:
            rows.append((s.index[i], s.index[i + n - 1], n))
        i += n
    g = pd.DataFrame(rows, columns=["start", "end", "n"])
    g["mid_month"] = (g.start + (g.end - g.start) / 2).dt.month
    return g


def fig_gaps(series_mychos: pd.Series) -> None:
    g = gap_spans(series_mychos)
    gaps = g.n.values
    top = g.assign(year=g.start.dt.year).sort_values("n", ascending=False).groupby("year").head(1)
    winter = int(top.mid_month.isin([10, 11, 12, 1, 2]).sum())
    f, (a1, a2) = plt.subplots(1, 2, figsize=(7.6, 3.2))
    bins = [1, 2, 3, 4, 6, 8, 11, 16, 21, 31, 61, 101]
    a1.hist(gaps, bins=bins, color=COLOR["mychos"], edgecolor="white", lw=0.4)
    a1.set_xscale("log")
    a1.set_xticks([1, 3, 10, 30, 100], ["1", "3", "10", "30", "100"])
    a1.set_xlabel("μήκος κενού (ημέρες χωρίς παρατήρηση)")
    a1.set_ylabel("πλήθος κενών")
    a1.set_title(f"Κενά στο pixel του μυχού\n{len(gaps)} κενά, μέγιστο {max(gaps)} ημέρες, "
                 f"διάμεσος {int(np.median(gaps))}", loc="left", fontsize=9)
    top = top.sort_values("year")
    a2.bar(top.year, top.n, color=COLOR["mychos"])
    a2.set_ylabel("μήκος (ημέρες)")
    a2.set_title(f"Το μεγαλύτερο κενό που ΞΕΚΙΝΑ κάθε έτος\n{winter}/{len(top)} κεντράρονται Οκτ–Φεβ "
                 f"(το 2026 φτάνει ως 31/8)", loc="left", fontsize=9)
    f.savefig(fig("gaps"), bbox_inches="tight")
    plt.close(f)


def fig_map(gt: pd.DataFrame, pts: pd.DataFrame) -> None:
    g3 = gt[gt["product"] == "l3s"]
    land = sat.grid("l3s")
    land = land[~land.pixel_id.isin(g3.pixel_id)]
    f, ax = plt.subplots(figsize=(6.6, 5.4))
    ax.scatter(land.lon, land.lat, s=4, c="#efeee9", marker="s", linewidths=0)
    sc = ax.scatter(g3.lon, g3.lat, s=5, c=g3.pct_days, cmap="viridis", marker="s",
                    vmin=0, vmax=55, linewidths=0)
    cb = f.colorbar(sc, ax=ax, shrink=0.8)
    cb.set_label("% ημερών με παρατήρηση L3S (2008–2026)")
    p = pts[(pts["product"] == "l3s")].set_index("point")
    for name, marker, col in (("mychos", "*", "#eb2f2f"), ("r04c07", "^", "#1baf7a"),
                              ("buoy_pkm", "s", "#eb6834"), ("open_control", "D", "#eda100")):
        r = p.loc[name]
        ax.plot(r.target_lon, r.target_lat, marker, ms=10 if marker == "*" else 6,
                color=col, mec="white", mew=0.8, zorder=5,
                label=f"{name} — {'έχει' if r.in_pixel_wet else 'ΔΕΝ έχει'} υγρό pixel "
                      f"({r.nearest_wet_dist_m:.0f} m)")
    o = p[p.index.str.startswith("olth_")]
    ax.plot(o.target_lon, o.target_lat, "o", ms=5, color="#7a2fd6", mec="white", mew=0.8, zorder=5,
            label=f"4 σταθμοί ΟΛΘ — mask στεριάς ({o.nearest_wet_dist_m.min():.0f}–"
                  f"{o.nearest_wet_dist_m.max():.0f} m)")
    ax.set_xlabel("lon (°E)")
    ax.set_ylabel("lat (°N)")
    ax.set_title("Πλέγμα 1 km: πού υπάρχει νερό και πόσο συχνά το βλέπει ο δορυφόρος\n"
                 "γκρι = mask στεριάς (ταυτόσημο σε L3S και L4)", loc="left", fontsize=10)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.13), ncols=2, fontsize=7.2,
              frameon=False)
    ax.set_aspect(1 / np.cos(np.radians(40.5)))
    f.savefig(fig("coverage_map"), bbox_inches="tight")
    plt.close(f)


# ============================================================================ main
def main() -> int:
    q = check_quality_levels()
    cov = coverage_table()
    pts = points_table()
    gt = grid_table()
    # ΧΩΡΙΣ float_format: κάθε στήλη έχει ήδη στρογγυλοποιηθεί στα ψηφία που της αξίζουν
    # (συντεταγμένες 5, ποσοστά 2, μέτρα 0). Ένα καθολικό "%.2f" θα έκοβε το lat στο 40,61 —
    # δηλαδή θα διέλυε ακριβώς το εύρημα των 409 m.
    cov.to_csv(out("sat_coverage"), index=False)
    pts.to_csv(out("sat_points"), index=False)
    gt.to_csv(out("sat_grid"), index=False)

    idx = sat.days("l3s")
    d3 = sat.load("l3s")
    pid = scope_pixels("l3s")["mychos"]["pixel_id"]
    sm = d3[d3.pixel_id == pid].set_index("time").sst_c.reindex(idx)

    fig_by_year(cov)
    fig_by_month(cov)
    fig_gaps(sm)
    fig_map(gt, pts)

    my = cov[(cov["product"] == "l3s") & (cov.scope == "mychos")]
    a = my[my.period_type == "all"].iloc[0]
    r = my[(my.period_type == "era") & (my.period == f"{ERAS[-1][0]}-{ERAS[-1][1]}")].iloc[0]
    print(f"quality_level στο L3S: {q} (μόνο best — δεν υπάρχει χαμηλότερη βαθμίδα να πέσουμε)")
    print(f"μυχός / L3S {idx[0]:%Y-%m-%d}→{idx[-1]:%Y-%m-%d}: {a.pct_days:.1f} % των ημερών "
          f"({a.n_obs:.0f}/{a.n_days_possible:.0f}), μεγαλύτερο κενό {a.longest_gap_days:.0f} ημέρες, "
          f"μέσο συνεχόμενο {a.mean_run_days} ημέρες. Στην περίοδο {r.period}: {r.pct_days:.1f} %.")
    for f_ in (out("sat_coverage"), out("sat_points"), out("sat_grid")):
        print(f"  → {f_.relative_to(C.ROOT)}  ({len(pd.read_csv(f_))} γραμμές)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
