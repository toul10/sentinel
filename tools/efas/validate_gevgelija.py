#!/usr/bin/env python3
"""
EFAS v5 ↔ **παρατηρούμενη παροχή Γευγελής** — ο έλεγχος που πρέπει να περάσει πριν από κάθε χρήση.

Η ΕΡΩΤΗΣΗ ΔΕΝ ΕΙΝΑΙ «πιάνει το μέγεθος;». Είναι: **κουβαλά πληροφορία ημέρας-προς-ημέρα και
κλίμακας γεγονότος;** Το `friver` του MEDSEA απέτυχε ακριβώς εδώ: αναπαράγει την εποχή τέλεια
(R² ανακατασκευής **0,99990** από την κλιματολογία ημέρας-του-έτους) και **τίποτα άλλο**, οπότε
ως δυναμικός predictor ισοδυναμεί με dummy μήνα. Αν το EFAS κάνει το ίδιο, αποτυγχάνει το ίδιο.

**Ο κρίσιμος αριθμός είναι το ΑΠΟΕΠΟΧΙΚΟΠΟΙΗΜΕΝΟ r**, όχι το ωμό. Το ωμό r μπορεί να είναι 0,9
με μηδενική χρήσιμη πληροφορία, αν και τα δύο απλώς ανεβοκατεβαίνουν με τον χρόνο.

ΤΟ `friver` ΤΟΥ MEDSEA — **ΕΠΟΧΙΚΟ ΠΛΑΙΣΙΟ ΜΟΝΤΕΛΟΥ**, όχι παρατηρούμενη παροχή: αναφέρεται εδώ
ΜΟΝΟ ως μέτρο σύγκρισης, γιατί ανακατασκευάζεται από την κλιματολογία ημέρας-του-έτους με
R² = 0,99990. Δεν διαβάζεται και δεν χρησιμοποιείται από αυτό το αρχείο.

Ο ΣΤΑΘΜΟΣ: **MK63090 = GEVGELIJA**, 41,15 N 22,53 E, **74,0 km από τις εκβολές**, 1.096 ημέρες
συνεχούς ημερήσιας μέτρησης σε 2005, 2008, 2009. Το κελί EFAS επιλέγεται **στη θέση του
σταθμού** με ανάντη λεκάνη — όχι στις εκβολές, γιατί ο σταθμός είναι 74 km ανάντη.

ΤΡΕΙΣ ΚΑΝΟΝΕΣ ΚΛΕΙΔΩΜΕΝΟΙ ΠΡΙΝ ΤΗ ΒΑΘΜΟΛΟΓΗΣΗ (owner, 2026-09-13)

**(1) ΑΦΑΙΡΕΣΗ ΕΠΟΧΗΣ — δύο μέθοδοι, και οι δύο αναφέρονται πάντα.**
  ΠΡΩΤΕΥΟΥΣΑ:  **μία αρμονική** (ετήσιος κύκλος, 3 παράμετροι). Είναι η **λιγότερο ευέλικτη**,
               άρα η λιγότερο πιθανή να **απορροφήσει πραγματικό σήμα γεγονότων** — ακριβώς ο
               κίνδυνος που ζητήθηκε να αποφευχθεί με μόλις τρία έτη επικάλυψης.
  ΕΥΑΙΣΘΗΣΙΑ:  **τρεις αρμονικές** (7 παράμετροι).
  **ΔΗΛΩΣΗ ΕΝΤΙΜΟΤΗΤΑΣ:** οι τρεις αρμονικές είχαν **ήδη τρέξει** σε μερικά δεδομένα
  (2005+2008) πριν φτάσει αυτός ο κανόνας. Γι' αυτό τοποθετούνται ως **ευαισθησία** και όχι ως
  πρωτεύουσα, και **και οι δύο τυπώνονται πάντα**: το συμπέρασμα δεν επιτρέπεται να εξαρτάται
  από την επιλογή.

**(2) ΕΥΑΙΣΘΗΣΙΑ ΚΕΛΙΟΥ.** Τα κελιά του κορμού μέσα στο παράθυρο διαφέρουν μόλις ~2 % σε
  λεκάνη. Όλες οι βασικές μετρικές υπολογίζονται σε **κάθε** νόμιμο κελί κορμού και αναφέρεται
  το **εύρος**. Αν το συμπέρασμα αλλάζει με την επιλογή κελιού, το EFAS δεν είναι αρκετά
  ανθεκτικό για τη χρήση μας.

**(3) ΜΕΤΡΙΚΕΣ ΓΕΓΟΝΟΤΟΣ.** Κατώφλι **p90 της ΠΑΡΑΤΗΡΗΣΗΣ**, δηλωμένο πριν. Για το μοντέλο
  αναφέρονται **δύο** συμβάσεις, χωρίς να διαλέγουμε την βολική: (α) **quantile matching** — το
  δικό του p90, που είναι αμερόληπτο ως προς το σφάλμα μεγέθους· (β) **το ίδιο απόλυτο κατώφλι**
  με την παρατήρηση. TP/FN/FP, precision, recall, F1, και συμφωνία σε ±0/±1/±2 ημέρες.
  **Το κατώφλι δεν βελτιστοποιείται μετά τα αποτελέσματα.**

**(4) ΔΟΜΗΜΕΝΟ NULL ΓΙΑ ΤΑ ΓΕΓΟΝΟΤΑ** (owner, 2026-09-13). Το ποσοστό βάσης 0,10 **δεν είναι
  σωστό null** για ανοχές ±1/±2: το παράθυρο ανοχής αυξάνει **μηχανικά** τις τυχαίες
  συμπτώσεις, και το EFAS έχει δικά του συσσωματώματα γεγονότων. Το null πρέπει να διατηρεί
  τη χρονική δομή:
    ΠΡΩΤΕΥΟΝ  — **κυκλική μετατόπιση** της σειράς γεγονότων του μοντέλου. Διατηρεί **ακριβώς**
                αυτοσυσχέτιση, συσσωμάτωση και πλήθος γεγονότων· καταστρέφει **μόνο** την
                αντιστοίχιση με την παρατήρηση. Απαριθμούνται **όλες** οι έγκυρες μετατοπίσεις
                (≥ MIN_SHIFT ημέρες) → **ακριβές** τεστ, όχι δειγματοληψία.
    ΕΥΑΙΣΘΗΣΙΑ — **moving-block bootstrap** με μήκος μπλοκ ίσο με τον χρόνο αποσυσχέτισης.
  p-τιμή πάντα με τη διόρθωση **(b+1)/(B+1)** (`common.perm_p`).

**(5) ΤΟ 2009 ΕΙΝΑΙ HOLDOUT ΕΠΙΒΕΒΑΙΩΣΗΣ.** Τα 2005 και 2008 είχαν ήδη επιθεωρηθεί όταν
  κλειδώθηκαν οι κανόνες (commit `1a183fb`, 02:16:48· το αρχείο 2009 ολοκληρώθηκε 02:18:19).
  Αναφέρεται **χωριστά και πρώτο**, πριν από κάθε συγκέντρωση. **ΔΗΛΩΣΗ:** το συγκεντρωτικό
  τριετές αποτέλεσμα είχε ήδη υπολογιστεί όταν έφτασε αυτός ο κανόνας — **καμία παράμετρος δεν
  ρυθμίστηκε πάνω του**, και η αμεταβλητότητα των σταθερών φαίνεται στο ίδιο το commit.

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/efas/validate_gevgelija.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

sys.path.insert(0, "tools/analysis")
import common as C  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "data" / "external" / "efas"
OBS = ROOT / "data" / "curated" / "river_discharge.csv"
STATION = "MK63090"
SEARCH_KM = 8.0
# Οι αριθμοί που τυπώνονται γράφονται και εδώ (`24` §0: γραμμή §2 ⇒ artefact). Χωρίς
# timestamp/commit: ξαναπαράγεται byte-identical. Τίποτε δεν τυπώνεται γι' αυτό.
OUT = ROOT / "data" / "derived" / "research" / "efas_gevgelija_validation.json"
CMD = "tools/copernicus/.venv/bin/python tools/efas/validate_gevgelija.py"


def _sha256(f: Path) -> str:
    h = hashlib.sha256()
    with open(f, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _jsonable(x):
    """numpy → python· ΟΧΙ στρογγυλοποίηση (οι τιμές είναι αυτές που τυπώνονται, σε πλήρη ακρίβεια)."""
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items() if not str(k).startswith("_")}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        return float(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    return x


def _write(rec: dict, inputs: list[Path]) -> None:
    rec = dict(script="tools/efas/validate_gevgelija.py", command=CMD,
               inputs={str(f.relative_to(ROOT)): _sha256(f) for f in inputs}, **_jsonable(rec))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rec, ensure_ascii=False, indent=1, allow_nan=False) + "\n",
                   encoding="utf-8")


def km(a, b, c, d):
    return np.hypot((a - c) * 111.32, (b - d) * 111.32 * np.cos(np.radians(a)))


def efas_cell(la: float, lo: float) -> tuple[float, float, float, float]:
    """Κελί EFAS για **σταθμό μέτρησης** — και ο κανόνας ΔΕΝ είναι ο ίδιος με τις εκβολές.

    Για **εκβολή** σωστό είναι το «μέγιστη ανάντη λεκάνη»: ψάχνεις το κατάντη άκρο του ποταμού.
    Για **σταθμό** είναι λάθος: αφού η λεκάνη αυξάνεται προς τα κατάντη, το «μέγιστο μέσα σε
    ακτίνα R» επιστρέφει πάντα το **πιο κατάντη** κελί του παραθύρου. Στη Γευγελή αυτό έδινε
    κελί **6,6 km** μακριά, ενώ ο κορμός περνά **1,0 km** από τον σταθμό.

    Ο κανόνας εδώ: **κορμός πρώτα, μετά εγγύτητα.** «Κορμός» = λεκάνη ≥ 90 % του μεγίστου του
    παραθύρου — αποκλείει παραποτάμους χωρίς να απαιτεί δίκτυο ροής. Ανάμεσα στα κελιά του
    κορμού διαλέγεται το **πλησιέστερο**. (Στη Γευγελή όλα τα κελιά του κορμού μέσα σε 8 km
    διαφέρουν μόλις **2 %** σε λεκάνη, άρα η επιλογή είναι θέμα ακρίβειας, όχι υδρολογίας.)
    """
    ua = xr.open_dataset(SRC / "efas_v5_upstream_area.nc")["ec_upArea"]
    LA, LO, V = ua.lat.values, ua.lon.values, ua.values / 1e6
    near = [(float(a), float(b), float(V[i, j]), km(a, b, la, lo))
            for i, a in enumerate(LA) for j, b in enumerate(LO)
            if np.isfinite(V[i, j]) and km(a, b, la, lo) <= SEARCH_KM]
    if not near:
        sys.exit("✗ κανένα κελί EFAS κοντά στον σταθμό")
    vmax = max(c[2] for c in near)
    stem = [c for c in near if c[2] >= 0.90 * vmax]
    stem.sort(key=lambda c: (round(c[3], 2), -c[2]))   # εγγύτητα, μετά μεγαλύτερη λεκάνη
    return stem[0]


def trunk_cells(la: float, lo: float) -> list[tuple[float, float, float, float]]:
    """ΟΛΑ τα νόμιμα κελιά κορμού μέσα στο παράθυρο — ο ίδιος ορισμός με το `efas_cell`."""
    ua = xr.open_dataset(SRC / "efas_v5_upstream_area.nc")["ec_upArea"]
    LA, LO, V = ua.lat.values, ua.lon.values, ua.values / 1e6
    near = [(float(a), float(b), float(V[i, j]), km(a, b, la, lo))
            for i, a in enumerate(LA) for j, b in enumerate(LO)
            if np.isfinite(V[i, j]) and km(a, b, la, lo) <= SEARCH_KM]
    vmax = max(c[2] for c in near)
    return sorted([c for c in near if c[2] >= 0.90 * vmax], key=lambda c: c[3])


def daily(f: Path, la: float, lo: float) -> pd.Series:
    ds = xr.open_dataset(f)
    s = ds["dis06"].sel(latitude=la, longitude=lo, method="nearest").to_series()
    s.index = s.index - pd.Timedelta(seconds=1)   # το παράθυρο κλείνει ΣΤΗ χρονοσφραγίδα
    out = s.groupby(s.index.date).mean()
    ds.close()
    return out


MIN_SHIFT = 30        # ημέρες — κάτω από αυτό η κυκλική μετατόπιση δεν σπάει τη σύμπτωση
N_BLOCK_BOOT = 500
PRIMARY_HARMONICS = 1      # βλ. κανόνα (1) στο docstring — ΚΛΕΙΔΩΜΕΝΟ
SENSITIVITY_HARMONICS = 3


def deseason(idx: pd.DatetimeIndex, y: np.ndarray, harmonics: int) -> np.ndarray:
    doy = idx.dayofyear.to_numpy()
    X = np.column_stack([np.ones_like(doy, float)]
                        + [f(2 * np.pi * h * doy / 365.25)
                           for h in range(1, harmonics + 1) for f in (np.sin, np.cos)])
    return y - X @ np.linalg.lstsq(X, y, rcond=None)[0]


def ac1(x: np.ndarray) -> float:
    x = x - x.mean()
    return float(np.dot(x[:-1], x[1:]) / np.dot(x, x))


def f1_of(eo: np.ndarray, em: np.ndarray, k: int) -> float:
    w = np.zeros_like(em)
    wo = np.zeros_like(eo)
    for sh in range(-k, k + 1):
        w |= np.roll(em, sh)
        wo |= np.roll(eo, sh)
    tp, fn, fp = int((eo & w).sum()), int((eo & ~w).sum()), int((em & ~wo).sum())
    prec, rec = tp / max(tp + fp, 1), tp / max(tp + fn, 1)
    return 2 * prec * rec / max(prec + rec, 1e-9)


def structured_null(eo: np.ndarray, em: np.ndarray, k: int) -> dict:
    """F1 έναντι null που ΔΙΑΤΗΡΕΙ τη χρονική δομή του μοντέλου."""
    n = len(em)
    obs = f1_of(eo, em, k)
    # ΠΡΩΤΕΥΟΝ: πλήρης απαρίθμηση κυκλικών μετατοπίσεων
    shifts = [s for s in range(n) if MIN_SHIFT <= min(s, n - s)]
    null = np.array([f1_of(eo, np.roll(em, s), k) for s in shifts])
    # ΕΥΑΙΣΘΗΣΙΑ: moving-block bootstrap, μήκος μπλοκ = χρόνος αποσυσχέτισης του μοντέλου
    x = em.astype(float) - em.mean()
    denom = np.dot(x, x)
    r1 = float(np.dot(x[:-1], x[1:]) / denom) if denom > 0 else 0.0
    L = max(int(round(-1 / np.log(max(min(abs(r1), 0.99), 1e-6)))), 2)
    rg = C.rng("efas_event_null", "block_bootstrap", k, L)
    boot = []
    for _ in range(N_BLOCK_BOOT):
        out = []
        while len(out) < n:
            st = int(rg.integers(0, n))
            out.extend(em[(st + np.arange(L)) % n])
        boot.append(f1_of(eo, np.array(out[:n], dtype=bool), k))
    boot = np.array(boot)
    return dict(obs=obs, B=len(null), median=float(np.median(null)),
                p90=float(np.percentile(null, 90)), p95=float(np.percentile(null, 95)),
                p=C.perm_p(null, obs), block_L=L,
                p_block=C.perm_p(boot, obs), block_median=float(np.median(boot)))


def event_skill(idx: pd.DatetimeIndex, o: np.ndarray, m: np.ndarray,
                thr_o: float, thr_m: float) -> dict:
    """TP/FN/FP με ανοχή ±k ημερών: ένα παρατηρούμενο γεγονός μετράει ως πιασμένο αν το
    μοντέλο δηλώνει γεγονός **οπουδήποτε** μέσα στο παράθυρο ±k."""
    eo, em = o >= thr_o, m >= thr_m
    out = {"obs_events": int(eo.sum()), "mod_events": int(em.sum())}
    for k in (0, 1, 2):
        w = np.zeros_like(em)
        for sh in range(-k, k + 1):
            w |= np.roll(em, sh)
        tp = int((eo & w).sum())
        fn = int((eo & ~w).sum())
        # false positive συμμετρικά: μοντέλο λέει γεγονός, παρατήρηση όχι μέσα σε ±k
        wo = np.zeros_like(eo)
        for sh in range(-k, k + 1):
            wo |= np.roll(eo, sh)
        fp = int((em & ~wo).sum())
        prec = tp / max(tp + fp, 1)
        rec = tp / max(tp + fn, 1)
        out[k] = dict(tp=tp, fn=fn, fp=fp, precision=prec, recall=rec,
                      f1=2 * prec * rec / max(prec + rec, 1e-9))
    return out


def core(j: pd.DataFrame) -> dict:
    """Οι βασικές μετρικές για ΕΝΑ κελί. Χρησιμοποιείται και για το επιλεγμένο και για την
    ευαισθησία, ώστε να μην υπάρχει δεύτερη υλοποίηση που μπορεί να αποκλίνει."""
    o, m = j.obs.to_numpy(), j["mod"].to_numpy()
    lo, lm = np.log(o), np.log(m)
    out = dict(n=len(j), bias=float(np.mean(m - o)), mae=float(np.mean(np.abs(m - o))),
               rmse=float(np.sqrt(np.mean((m - o) ** 2))),
               pearson=float(np.corrcoef(o, m)[0, 1]),
               spearman=float(pd.Series(o).corr(pd.Series(m), method="spearman")))
    for tag, H in (("primary", PRIMARY_HARMONICS), ("sens", SENSITIVITY_HARMONICS)):
        ro, rm = deseason(j.index, lo, H), deseason(j.index, lm, H)
        pa, pb = ac1(ro), ac1(rm)
        n_eff = len(ro) * (1 - pa * pb) / (1 + pa * pb)
        r = float(np.corrcoef(ro, rm)[0, 1])
        z, se = np.arctanh(r), 1 / np.sqrt(max(n_eff - 3, 1))
        out[f"r_anom_{tag}"] = r
        out[f"n_eff_{tag}"] = float(n_eff)
        out[f"ci_{tag}"] = (float(np.tanh(z - 1.96 * se)), float(np.tanh(z + 1.96 * se)))
        if tag == "primary":
            out["_ro"], out["_rm"] = ro, rm
    thr_o = float(np.percentile(o, 90))
    out["thr_o"] = thr_o
    out["ev_q"] = event_skill(j.index, o, m, thr_o, float(np.percentile(m, 90)))
    out["ev_abs"] = event_skill(j.index, o, m, thr_o, thr_o)
    return out


def main() -> int:
    obs = pd.read_csv(OBS, parse_dates=["date"])
    g = obs[(obs.station_id == STATION) & (obs.series_type == "continuous_daily")]
    if g.empty:
        sys.exit(f"✗ δεν βρέθηκε ο σταθμός {STATION}")
    gla, glo = float(g.lat.iloc[0]), float(g.lon.iloc[0])
    years = sorted({d.year for d in g.date})
    la, lo_, area, dist = efas_cell(gla, glo)
    print(f"ΣΤΑΘΜΟΣ {STATION} (GEVGELIJA) {gla:.4f}N {glo:.4f}E · {len(g):,} ημέρες · έτη {years}")
    print(f"ΚΕΛΙ EFAS  {la:.4f}N {lo_:.4f}E · ανάντη λεκάνη {area:,.0f} km² · απόσταση {dist:.1f} km")
    rec: dict = dict(
        station=dict(id=STATION, lat=gla, lon=glo, n_days_curated=int(len(g)), years=years,
                     km_from_mouth_curated=float(g.km_from_mouth.iloc[0]),
                     identity_note_curated=str(g.identity_note.iloc[0])),
        cell=dict(lat=la, lon=lo_, upstream_area_km2=area, km_from_station=dist))

    have = [SRC / f"efas_v5_discharge6h_{y}.nc" for y in years]
    miss = [p.name.split("_")[-1][:4] for p in have if not p.exists()]
    have = [p for p in have if p.exists()]
    if not have:
        sys.exit("✗ κανένα ετήσιο αρχείο EFAS — τρέξε tools/efas/fetch_efas.py")
    rec["partial_coverage_missing_years"] = miss
    if miss:
        print(f"\n⚠ ΜΕΡΙΚΗ ΕΠΙΚΑΛΥΨΗ: λείπουν {miss}· τα νούμερα αφορούν "
              f"{[p.name.split('_')[-1][:4] for p in have]} και ΘΑ ΑΛΛΑΞΟΥΝ.")

    def joined(cla: float, clo: float) -> pd.DataFrame:
        mod = pd.concat([daily(p, cla, clo) for p in have])
        mod.index = pd.to_datetime(list(mod.index))
        jj = pd.DataFrame({"obs": g.set_index("date").value_m3s, "mod": mod}).dropna()
        return jj[(jj.obs > 0) & (jj["mod"] > 0)]

    j = joined(la, lo_)

    def best_lag(sub: pd.DataFrame) -> tuple[int, float]:
        c = core(sub)
        ro, rm = c["_ro"], c["_rm"]
        out = (0, -9.0)
        for lag in range(-5, 6):
            r = float(np.corrcoef(ro[5 + lag:len(ro) - 5 + lag], rm[5:len(rm) - 5])[0, 1])
            out = max(out, (lag, r), key=lambda t: t[1])
        return out

    # ── (5) ΤΟ 2009 ΠΡΩΤΟ ΚΑΙ ΜΟΝΟ ΤΟΥ — holdout επιβεβαίωσης ────────────────────────
    h = j[j.index.year == 2009]
    if len(h) > 200:
        H = core(h)
        eo = h.obs.to_numpy() >= np.percentile(h.obs.to_numpy(), 90)
        em = h["mod"].to_numpy() >= np.percentile(h["mod"].to_numpy(), 90)
        bl, br = best_lag(h)
        print(f"\n{'=' * 74}\n2009 — HOLDOUT ΕΠΙΒΕΒΑΙΩΣΗΣ, ΜΟΝΟ ΤΟΥ, ΠΡΙΝ ΑΠΟ ΚΑΘΕ "
              f"ΣΥΓΚΕΝΤΡΩΣΗ\n{'=' * 74}")
        print(f"  n {H['n']} ημέρες")
        print(f"  Pearson {H['pearson']:+.3f} · Spearman {H['spearman']:+.3f}")
        print(f"  **αποεποχ. r ΠΡΩΤΕΥΟΥΣΑ (1 αρμ.) = {H['r_anom_primary']:+.3f}**  "
              f"n_eff {H['n_eff_primary']:.0f}  CI [{H['ci_primary'][0]:+.3f}, "
              f"{H['ci_primary'][1]:+.3f}]")
        print(f"    ευαισθησία (3 αρμ.)          = {H['r_anom_sens']:+.3f}   "
              f"CI [{H['ci_sens'][0]:+.3f}, {H['ci_sens'][1]:+.3f}]")
        print(f"  γεγονότα p90 (quantile matching): "
              + " · ".join(f"±{k}: P {H['ev_q'][k]['precision']:.3f} R "
                           f"{H['ev_q'][k]['recall']:.3f} F1 {H['ev_q'][k]['f1']:.3f}"
                           for k in (0, 1, 2)))
        print(f"  καλύτερη υστέρηση ανωμαλιών: lag {bl:+d} με r = {br:+.3f}")
        rec["holdout_2009"] = dict(core=H, best_lag=bl, best_lag_r=br, structured_null={})
        for k in (0, 1, 2):
            nl = structured_null(eo, em, k)
            print(f"    null ±{k}: obs F1 {nl['obs']:.3f} · διάμ. {nl['median']:.3f} · "
                  f"p95 {nl['p95']:.3f} · **p = {nl['p']:.4f}** (B={nl['B']})")
            rec["holdout_2009"]["structured_null"][k] = nl

    # ── ΑΝΑ ΕΤΟΣ — σταθερότητα, όχι μόνο συγκεντρωτικό ──────────────────────────────
    print(f"\n{'=' * 74}\nΑΝΑ ΕΤΟΣ — σταθερότητα\n{'=' * 74}")
    print(f"  {'έτος':<7}{'n':>5}{'αποεποχ. r':>12}{'F1 γεγ. ±1':>12}{'καλύτ. lag':>12}")
    for y in sorted({d.year for d in j.index}):
        sub = j[j.index.year == y]
        if len(sub) < 200:
            continue
        c = core(sub)
        bl, br = best_lag(sub)
        print(f"  {y:<7}{c['n']:>5}{c['r_anom_primary']:>12.3f}"
              f"{c['ev_q'][1]['f1']:>12.3f}{f'{bl:+d} ({br:+.2f})':>12}")
        rec.setdefault("per_year", {})[y] = dict(n=c["n"], r_anom_primary=c["r_anom_primary"],
                                                 f1_events_quantile_pm1=c["ev_q"][1]["f1"],
                                                 best_lag=bl, best_lag_r=br)

    R = core(j)
    rec["pooled"] = dict(core=R)
    print(f"\n{'=' * 74}\nΣΥΓΚΕΝΤΡΩΤΙΚΑ, ΤΡΙΑ ΕΤΗ — επιλεγμένο κελί\n{'=' * 74}")
    print(f"  n {R['n']:,} κοινές ημέρες · bias {R['bias']:+.1f} · MAE {R['mae']:.1f} · "
          f"RMSE {R['rmse']:.1f} m³/s")
    print(f"  Pearson {R['pearson']:+.3f} · Spearman {R['spearman']:+.3f}")
    print(f"\n  **ΠΡΩΤΕΥΟΥΣΑ (1 αρμονική):   αποεποχ. r = {R['r_anom_primary']:+.3f}**  "
          f"n_eff {R['n_eff_primary']:.0f}  CI [{R['ci_primary'][0]:+.3f}, {R['ci_primary'][1]:+.3f}]")
    print(f"    ΕΥΑΙΣΘΗΣΙΑ (3 αρμονικές):  αποεποχ. r = {R['r_anom_sens']:+.3f}   "
          f"n_eff {R['n_eff_sens']:.0f}  CI [{R['ci_sens'][0]:+.3f}, {R['ci_sens'][1]:+.3f}]")
    print("    (το `friver` του MEDSEA θα έδινε ≈ 0 και στις δύο: είναι ημερολόγιο)")

    print(f"\n{'=' * 74}\nΕΠΟΧΙΚΗ ΣΥΜΠΕΡΙΦΟΡΑ — μηνιαίες διάμεσοι (m³/s)\n{'=' * 74}")
    mm = j.groupby(j.index.month).median()
    print("  μήνας " + " ".join(f"{i:>6d}" for i in mm.index))
    print("  παρατ." + " ".join(f"{v:>6.0f}" for v in mm.obs))
    print("  μοντ. " + " ".join(f"{v:>6.0f}" for v in mm["mod"]))
    rec["monthly_median_m3s"] = dict(
        month=[int(i) for i in mm.index], obs=[float(v) for v in mm.obs],
        mod=[float(v) for v in mm["mod"]],
        peak_month_obs=int(mm.obs.idxmax()), peak_month_mod=int(mm["mod"].idxmax()))
    rec["annual_extreme_timing"] = {}
    for lab, fn in (("ΥΨΗΛΗΣ", "idxmax"), ("ΧΑΜΗΛΗΣ", "idxmin")):
        print(f"\n  ΧΡΟΝΙΣΜΟΣ {lab} ΡΟΗΣ — ετήσιο άκρο")
        for y in sorted({d.year for d in j.index}):
            sub = j[j.index.year == y]
            if sub.empty:
                continue
            a, b = getattr(sub.obs, fn)(), getattr(sub["mod"], fn)()
            print(f"    {y}: παρατ. {a.date()} · μοντ. {b.date()} · "
                  f"διαφορά {abs((a - b).days)} ημέρες")
            rec["annual_extreme_timing"].setdefault(fn, {})[y] = dict(
                obs=str(a.date()), mod=str(b.date()), diff_days=abs((a - b).days))

    print(f"\n{'=' * 74}\nΜΕΤΡΙΚΕΣ ΓΕΓΟΝΟΤΟΣ — κατώφλι = p90 ΤΗΣ ΠΑΡΑΤΗΡΗΣΗΣ "
          f"({R['thr_o']:.0f} m³/s)\n{'=' * 74}")
    for name, ev, note in (("quantile matching (p90 του μοντέλου)", R["ev_q"],
                            "αμερόληπτο ως προς το σφάλμα μεγέθους"),
                           ("ίδιο ΑΠΟΛΥΤΟ κατώφλι", R["ev_abs"],
                            "τιμωρεί το σφάλμα μεγέθους")):
        print(f"\n  {name} — {note}")
        print(f"    ημέρες γεγονότος: παρατ. {ev['obs_events']} · μοντ. {ev['mod_events']}")
        print(f"    {'ανοχή':<8}{'TP':>4}{'FN':>4}{'FP':>4}{'precision':>11}"
              f"{'recall':>9}{'F1':>7}")
        for k in (0, 1, 2):
            e = ev[k]
            print(f"    ±{k} ημ.  {e['tp']:>4}{e['fn']:>4}{e['fp']:>4}"
                  f"{e['precision']:>11.3f}{e['recall']:>9.3f}{e['f1']:>7.3f}")
    base = R["ev_q"]["obs_events"] / R["n"]
    print(f"\n  (ποσοστό βάσης {base:.2f} — ΑΛΛΑ αυτό ΔΕΝ είναι σωστό null για ±1/±2)")
    rec["events"] = dict(threshold_obs_p90_m3s=R["thr_o"], base_rate=base,
                         quantile_matching=R["ev_q"], same_absolute_threshold=R["ev_abs"],
                         abs_threshold_mod_over_obs_event_days=R["ev_abs"]["mod_events"]
                         / R["ev_abs"]["obs_events"])
    rec["pooled_structured_null"] = {}

    print(f"\n{'=' * 74}\nΔΟΜΗΜΕΝΟ NULL — κυκλικές μετατοπίσεις (ακριβής απαρίθμηση)\n{'=' * 74}")
    o_, m_ = j.obs.to_numpy(), j["mod"].to_numpy()
    eo = o_ >= np.percentile(o_, 90)
    em = m_ >= np.percentile(m_, 90)
    print(f"  {'ανοχή':<7}{'obs F1':>9}{'null διάμ.':>12}{'p90':>8}{'p95':>8}"
          f"{'p':>9}{'block p':>9}")
    for k in (0, 1, 2):
        nl = structured_null(eo, em, k)
        print(f"  ±{k} ημ. {nl['obs']:>9.3f}{nl['median']:>12.3f}{nl['p90']:>8.3f}"
              f"{nl['p95']:>8.3f}{nl['p']:>9.4f}{nl['p_block']:>9.4f}")
        rec["pooled_structured_null"][k] = nl
    print(f"  (κυκλικές μετατοπίσεις: πλήρης απαρίθμηση ≥{MIN_SHIFT} ημερών· "
          f"block bootstrap: {N_BLOCK_BOOT} δείγματα, μήκος μπλοκ από τον χρόνο αποσυσχέτισης)")

    print(f"\n{'=' * 74}\nΥΣΤΕΡΗΣΗ — ετεροσυσχέτιση ΑΝΩΜΑΛΙΩΝ (πρωτεύουσα μέθοδος), "
          f"lag ±5\n{'=' * 74}")
    ro, rm = R["_ro"], R["_rm"]
    best = (None, -9)
    for lag in range(-5, 6):
        r = float(np.corrcoef(ro[5 + lag:len(ro) - 5 + lag], rm[5:len(rm) - 5])[0, 1])
        best = max(best, (lag, r), key=lambda t: t[1])
        print(f"  lag {lag:+d} (θετικό = το μοντέλο ΠΡΟΗΓΕΙΤΑΙ): r = {r:+.3f}")
        rec.setdefault("anomaly_lag_xcorr", {})[lag] = r
    print(f"  → μέγιστο στο lag {best[0]:+d} με r = {best[1]:+.3f}")
    rec["anomaly_lag_best"] = dict(lag=best[0], r=best[1])

    print(f"\n{'=' * 74}\nΕΥΑΙΣΘΗΣΙΑ ΚΕΛΙΟΥ — όλα τα νόμιμα κελιά κορμού\n{'=' * 74}")
    print(f"  {'κελί':<22}{'km':>5}{'λεκάνη':>9}{'Pears':>8}{'Spear':>8}"
          f"{'r_anom1':>9}{'r_anom3':>9}{'MAE':>8}{'RMSE':>8}{'F1±1':>7}")
    rows = []
    for cla, clo, ar, dd in trunk_cells(gla, glo):
        jj = joined(cla, clo)
        if len(jj) < 100:
            continue
        c = core(jj)
        rows.append(c)
        rec.setdefault("cell_sensitivity", []).append(dict(
            lat=cla, lon=clo, km=dd, upstream_area_km2=ar,
            selected=bool(abs(cla - la) < 1e-9 and abs(clo - lo_) < 1e-9),
            n=c["n"], pearson=c["pearson"], spearman=c["spearman"],
            r_anom_primary=c["r_anom_primary"], r_anom_sens=c["r_anom_sens"],
            mae=c["mae"], rmse=c["rmse"], f1_events_quantile_pm1=c["ev_q"][1]["f1"]))
        mark = " ←" if (abs(cla - la) < 1e-9 and abs(clo - lo_) < 1e-9) else ""
        print(f"  {cla:.4f}N {clo:.4f}E{dd:>5.1f}{ar:>9.0f}{c['pearson']:>8.3f}"
              f"{c['spearman']:>8.3f}{c['r_anom_primary']:>9.3f}{c['r_anom_sens']:>9.3f}"
              f"{c['mae']:>8.1f}{c['rmse']:>8.1f}{c['ev_q'][1]['f1']:>7.3f}{mark}")
    if rows:
        def rng(k, f=lambda c, k: c[k]):
            v = [f(c, k) for c in rows]
            return f"{min(v):+.3f} … {max(v):+.3f}  (εύρος {max(v) - min(v):.3f})"
        print(f"\n  ΕΥΡΟΣ σε {len(rows)} κελιά:")
        print(f"    Pearson            {rng('pearson')}")
        print(f"    Spearman           {rng('spearman')}")
        print(f"    **αποεποχ. r (1 αρμ.) {rng('r_anom_primary')}**")
        print(f"    αποεποχ. r (3 αρμ.)  {rng('r_anom_sens')}")
        mae = [c["mae"] for c in rows]; rmse = [c["rmse"] for c in rows]
        f1 = [c["ev_q"][1]["f1"] for c in rows]
        print(f"    MAE                {min(mae):.1f} … {max(mae):.1f} m³/s")
        print(f"    RMSE               {min(rmse):.1f} … {max(rmse):.1f} m³/s")
        print(f"    F1 γεγονότων ±1    {min(f1):.3f} … {max(f1):.3f}")
    rec["notes"] = dict(
        holdout_honesty="Το συγκεντρωτικό τριετές είχε ήδη υπολογιστεί όταν δηλώθηκε το 2009 ως holdout "
                        "(docstring κανόνας 5).",
        harmonics_honesty="Η εκδοχή 3 αρμονικών είχε τρέξει σε μερικά δεδομένα πριν κλειδώσει ο κανόνας "
                          "(docstring κανόνας 1) — γι' αυτό είναι ευαισθησία.")
    _write(rec, [OBS, SRC / "efas_v5_upstream_area.nc"] + have)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
