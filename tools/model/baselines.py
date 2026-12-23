#!/usr/bin/env python3
"""
baselines.py — ΤΟ NAIVE ΠΟΥ ΠΡΕΠΕΙ ΝΑ ΝΙΚΗΘΕΙ, στο pixel του μυχού (δορυφόρος 1 km).

ΓΙΑΤΙ ΥΠΑΡΧΕΙ. Το `23` §8.2/§8.4 (M-01) δεν επιτρέπει σε κανένα fitted στοιχείο να γίνει
`active` πριν νικήσει naive baseline, και το `71` γρ. 272 ονομάζει ρητά το damped-anomaly
persistence «baseline προς νίκη». Και τα δύο νούμερα όμως έχουν μετρηθεί ΜΟΝΟ πάνω στο
ΜΟΝΤΕΛΟ (MEDSEA 4,2 km, κελί r04c07, 19,5 km ΝΔ του μυχού). Ο μυχός δεν υπάρχει στο μοντέλο:
είναι mask στεριάς. Άρα ο πήχης για ό,τι θα τρέξει ΣΤΟΝ ΜΥΧΟ δεν είχε μετρηθεί ποτέ. Αυτό το
script τον μετράει, στο ίδιο το pixel (r37c52, 40,6125 N / 22,9375 E — 409 m από τη Νέα
Παραλία), και τον παραδίδει στο F2 ως αριθμό, όχι ως αναλογία.

ΤΙ ΕΙΝΑΙ Ο ΣΤΟΧΟΣ — ΚΑΙ ΤΙ ΔΕΝ ΕΙΝΑΙ (κανόνας των ΤΡΙΩΝ κατηγοριών, `80` A2):
  ιστορικό + αλήθεια : **L4 UHR 1 km** = ΑΝΑΛΥΣΗ (OI παρεμβολή), ΟΧΙ μέτρηση, ΟΧΙ in-situ.
                       Επιλέγεται επειδή είναι η μόνη σειρά ΧΩΡΙΣ κενά στο pixel (6.818/6.818
                       ημέρες)· χωρίς συνέχεια δεν ορίζεται καν «η τιμή του t−h».
  ημέρες βαθμολογίας : **μόνο** οι ημέρες με πραγματική παρατήρηση **L3S** στο ΙΔΙΟ pixel
                       (1.845 από 6.818 ημέρες = 27,1 %). Έτσι δεν παίρνουμε βαθμό πάνω σε
                       ημέρα που η «τιμή» της είναι καθαρή παρεμβολή.
  Και τα δύο μαζί είναι skin/subskin (~10 µm), ΟΧΙ 1 m, ΟΧΙ το βάθος δειγματοληψίας του ΟΛΘ.

Η ΜΙΑ ΑΠΟΦΑΣΗ ΠΟΥ ΠΡΕΠΕΙ ΝΑ ΕΙΝΑΙ ΡΗΤΗ. Η ημέρα έκδοσης t = target − h παίρνει την τιμή του
L4 **ανεξάρτητα** από το αν υπήρχε L3S εκείνη την ημέρα. Το αντίθετο (να απαιτούμε L3S και
στην έκδοση) θα έδινε στην εμμονή τυχαία πραγματική καθυστέρηση — μέσο συνεχόμενο κενό
1,81 ημέρες, μέγιστο 100 — και το skill score θα σύγκρινε άλλους ορίζοντες μεταξύ τους.
Το φίλτρο L3S μπαίνει ΜΟΝΟ στην ημέρα-στόχο.

ΤΑ ΕΠΤΑ BASELINES (τα (α)–(δ) του ταςκ, συν τρεις παραλλαγές που υπάρχουν ΜΟΝΟ για να μη
δοθεί στο F2 εξασθενημένος πήχης):
  climatology            κλιματολογία doy (±5 ημ.), υπολογισμένη ΜΟΝΟ από το train
  persistence            η τιμή της ημέρας έκδοσης — ο ορισμός του naive στο SS
  anomaly_persistence    clim(target) + ανωμαλία της ημέρας έκδοσης
  damped_anomaly         clim(target) + ρ₁^h · ανωμαλία   (ο τύπος του `71` γρ. 272, ώστε να
                         συγκρίνεται κατά γράμμα με τα 0,18 / 0,39 / 0,57 °C του μοντέλου)
  damped_anomaly_opt     clim(target) + β_h · ανωμαλία, με β_h = OLS slope της ανωμαλίας στο
                         t+h πάνω στην ανωμαλία στο t, **προσαρμοσμένο στο train**. Υπάρχει
                         επειδή το ρ₁^h υπο-αποσβένει σε μεγάλο h: αν ο πήχης δοθεί στο F2
                         εξασθενημένος, το F2 κερδίζει τζάμπα.
  clim_trend             clim(target) + (a + b·έτος): γραμμική διόρθωση ΣΤΑΘΜΗΣ πάνω στο
                         residual του train. ΠΡΟΣΟΧΗ στην ερμηνεία: σε 1–14 ημέρες η τάση
                         συνεισφέρει ~0,002 °C. Ό,τι κερδίζει το κερδίζει επειδή διορθώνει
                         **παλιά κλιματολογία** (train που τελειώνει χρόνια πριν το test),
                         όχι επειδή «προβλέπει τη θέρμανση».
  damped_anomaly_trend   ο συνδυασμός: διορθωμένη στάθμη ΚΑΙ απόσβεση ανωμαλίας. Ο λόγος που
                         υπάρχει είναι μετρημένος, όχι θεωρητικός: η κλιματολογία του train
                         βγαίνει ΚΡΥΑ κατά −0,42 °C στα έτη αξιολόγησης, και το
                         `damped_anomaly` το κληρονομεί (bias −0,32 °C στο h=14, δηλαδή ~38 %
                         του MAE του). Χωρίς αυτή τη γραμμή, το F2 θα «νικούσε» τον πήχη
                         ξαναϋπολογίζοντας απλώς έναν μέσο όρο.

ΤΙΜΙΟΤΗΤΑ ΤΗΣ ΑΞΙΟΛΟΓΗΣΗΣ — τα πέντε που συνήθως παραλείπονται:
  1. **Walk-forward**, ποτέ τυχαίο split. Train = ό,τι προηγείται της 1ης Ιανουαρίου του
     έτους αξιολόγησης· έτη 2012→2026 (το L4 αρχίζει 2008, άρα το 2012 έχει μόλις 4 έτη
     train — γράφεται, δεν κρύβεται).
  2. **Purge gap** `2·τ` ημέρες ανάμεσα σε train και test, με το τ (integral time scale του
     residual) υπολογισμένο εδώ από την ACF — ίδια συνάρτηση με το `learn_sst.py`, όχι
     αντιγραφή.
  3. **Κλιματολογία μόνο από το train.** Αν έμπαινε ολόκληρη η σειρά, κάθε skill θα ήταν
     φουσκωμένο (η κλασική διαρροή σε εποχικά δεδομένα).
  4. **ΙΣΟΒΑΡΗΣ ΑΝΑ ΜΗΝΑ, πάντα δίπλα στον σκέτο μέσο.** Η κάλυψη L3S στο pixel είναι
     Ιαν 10,7 % έναντι Αυγ 51,1 %: το υποσύνολο βαθμολογίας είναι καλοκαιρινό. Ένας pooled
     μέσος πάνω του είναι artefact της νέφωσης, όχι μετρική πρόγνωσης. Κάθε μετρική
     εμφανίζεται και ως `ALL` και ως `ALL_month_equal` (μέσος των 12 μηνιαίων).
  5. **Το 2026 χωριστά.** Το L4 τελειώνει 2026-08-31 → το 2026 είναι Ιαν–Αυγ, δηλαδή μόνο η
     ζεστή μισή χρονιά. Δεν μπαίνει στα headline `ALL`/`ALL_month_equal` (υπάρχει η γραμμή
     `ALL_with_2026` για όποιον τη θέλει).

ΔΕΥΤΕΡΕΥΟΥΣΑ ΑΝΑΓΝΩΣΗ (truth = `l3s_skin`). Οι ίδιες προβλέψεις βαθμολογούνται και απέναντι
στην ΠΑΡΑΤΗΡΗΣΗ L3S. Δεν είναι το headline και δεν πρέπει να γίνει: το S2 μέτρησε ότι
L4 − L3S skin είναι +0,13…+0,43 °C ανάλογα με τον μήνα, άρα αυτή η ανάγνωση φορτώνει σε κάθε
MAE ένα offset skin/bulk που δεν έχει σχέση με ικανότητα πρόβλεψης. Δίνεται και
`l3s_skin_debiased` (αφαίρεση της μηνιαίας διαφοράς, υπολογισμένης ΜΟΝΟ στο train).

CRPS. Μόνο για το `damped_anomaly_trend` (το καλύτερο baseline): κανονική κατανομή γύρω από
την πρόβλεψη, με σ ανά (ορίζοντα, μήνα) από residuals **του train**. Δίπλα του πάντα η κάλυψη
90 % — ένα CRPS χωρίς έλεγχο κάλυψης δεν λέει αν η κατανομή είναι βαθμονομημένη, και εδώ ΔΕΝ
είναι (βγαίνει ~0,85 έναντι 0,90 ονομαστικού: η κανονική είναι λίγο στενή).

ΤΡΕΞΙΜΟ:  tools/copernicus/.venv/bin/python tools/model/baselines.py
ΕΞΟΔΟΣ:   data/derived/patterns/f1_baselines.csv      (η μία απαιτούμενη έξοδος)
          data/derived/patterns/f1_baselines_diag.csv (τ, purge gap, ρ₁, β_h, n ανά έτος)
          docs/assets/patterns/f1_baselines.png
Idempotent: δύο τρεξίματα δίνουν ίδιο md5 (η μόνη τυχαιότητα είναι το bootstrap CI, μέσω
C.rng("f1_ci", ...) — ονοματοχώρος δικός του, ποτέ μοιρασμένο RNG).
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "analysis"))
import common as C  # noqa: E402
import sat  # noqa: E402
sys.path.insert(0, str(ROOT / "tools" / "model"))
# Οι τρεις συναρτήσεις που ΔΕΝ ξαναγράφονται: αν το F1 και το F2 κρίνονται με άλλη
# κλιματολογία ή άλλο purge gap, η σύγκρισή τους δεν σημαίνει τίποτα.
from learn_sst import as_doy, doy_climatology, integral_time_scale  # noqa: E402

OUT = C.OUT_DIR
FIG = C.FIG_DIR

POINT = "mychos"
HIST_PRODUCT = "l4"          # ιστορικό + αλήθεια (ΑΝΑΛΥΣΗ — παρεμβολή, όχι μέτρηση)
SCORE_PRODUCT = "l3s"        # ποιες ημέρες βαθμολογούνται (ΠΑΡΑΤΗΡΗΣΗ ραδιομέτρου)
HORIZONS = (1, 3, 7, 14)
FIRST_TEST_YEAR = 2012       # 4 έτη train στο πρώτο — το λέει η §1 του docstring
HEADLINE_LAST_YEAR = 2025    # το 2026 είναι Ιαν–Αυγ, μένει εκτός των headline aggregates
MIN_SCORED_DAYS_YEAR = 40    # κάτω από αυτό, το έτος δεν παράγει γραμμή
MIN_N_MONTH = 20             # κάτω από αυτό, ο μήνας δεν μπαίνει στο ALL_month_equal
CLIM_WINDOW = 5              # ±5 ημέρες, ίδιο με learn_sst
N_BOOT = 2000
CRPS_MODEL = "damped_anomaly_trend"   # η κατανομή δίνεται για το ΚΑΛΥΤΕΡΟ baseline
# ΚΑΤΩΦΛΙ ΥΛΙΚΟΤΗΤΑΣ — ΔΑΝΕΙΚΟ, ΚΑΙ ΤΟ ΓΡΑΦΩ. Το 0,10 °C έρχεται από την ακρίβεια του PT-1000
# (config/indices.yaml, MIN_SIGMA_TEMP «πάνω από το ±0,1 °C του PT-1000») — αισθητήρα σημαδούρας
# που ΔΕΝ έχει τοποθετηθεί. Ο στόχος εδώ δεν είναι αισθητήρας: είναι δορυφορική ΑΝΑΛΥΣΗ skin, με
# δικό της analysis_error 0,034 K και με απόκλιση 0,50 °C από την ίδια την παρατήρηση L3S. Το να
# κριθεί μια ανάλυση με το κατώφλι ενός αισθητήρα είναι ακριβώς η σύγχυση κατηγοριών που
# απαγορεύει ο κανόνας #1 του έργου. Κρατιέται ΜΟΝΟ ως κατώφλι ΑΠΟΦΑΣΗΣ — «βελτίωση κάτω από
# 0,1 °C δεν αλλάζει alert» — και είναι ΑΝΕΠΑΛΗΘΕΥΤΟ για αυτή τη σειρά.
SENSOR_ACCURACY_C = 0.10
MODELS = ("climatology", "persistence", "anomaly_persistence",
          "damped_anomaly", "damped_anomaly_opt", "clim_trend", "damped_anomaly_trend")
# ΔΕΝ είναι baseline και δεν μπαίνει στον πήχη: είναι η ΤΕΛΕΙΑ γνώση του L4 την ημέρα-στόχο.
# Δύο δουλειές: (α) αυτοέλεγχος ευθυγράμμισης — απέναντι σε truth=l4 πρέπει να δώσει ΑΚΡΙΒΩΣ
# MAE 0· αν δεν το δώσει, οι ημέρες-στόχοι δεν είναι αυτές που νομίζουμε και κάθε αριθμός
# παρακάτω είναι ψεύτικος· (β) απέναντι σε truth=l3s_skin δίνει το ΔΑΠΕΔΟ σφάλματος
# αναπαράστασης: πόσο μακριά είναι η ανάλυση από την παρατήρηση ακόμη κι όταν η πρόγνωση
# είναι τέλεια. Καμία πρόγνωση με στόχο το L4 δεν μπορεί να πέσει κάτω από αυτό.
ORACLE = "oracle_l4_perfect"
ALL_SERIES = MODELS + (ORACLE,)
NAIVE = "persistence"        # ο ορισμός του SS στο ταςκ: SS = 1 − MAE/MAE_naive
MONTHS_GR = ["Ιαν", "Φεβ", "Μαρ", "Απρ", "Μάι", "Ιουν",
             "Ιουλ", "Αυγ", "Σεπ", "Οκτ", "Νοε", "Δεκ"]


# ─────────────────────────────────────────────────────────── δεδομένα
def load_target() -> tuple[pd.Series, pd.Series, pd.Series, dict]:
    """L4 (πλήρης ημερήσια σειρά), L3S (με κενά) και το analysis_error, ΣΤΟ ΙΔΙΟ pixel.

    Ο έλεγχος ταυτότητας pixel δεν είναι διακοσμητικός: όλο το σχέδιο στηρίζεται στο ότι το
    ιστορικό (L4) και το φίλτρο ημερών (L3S) αφορούν το ΙΔΙΟ κομμάτι θάλασσας. Τα δύο
    προϊόντα μοιράζονται πλέγμα (g1km) αλλά έχουν ΑΛΛΟΝ ορισμό «υγρού» (mask vs n_obs > 0) —
    στην ακτή είναι ακριβώς εκεί που θα μπορούσαν να διαφωνήσουν.
    """
    a4 = sat.point(POINT, HIST_PRODUCT)
    a3 = sat.point(POINT, SCORE_PRODUCT)
    if a4["pixel_id"] != a3["pixel_id"] or a4["grid"] != a3["grid"]:
        raise AssertionError(
            f"το L4 δείχνει {a4['grid']}/{a4['pixel_id']} και το L3S {a3['grid']}/{a3['pixel_id']} — "
            "ιστορικό και ημέρες βαθμολογίας δεν είναι το ίδιο pixel· η ανάλυση δεν στέκει")

    d4 = sat.series(POINT, HIST_PRODUCT).set_index("time")
    d3 = sat.series(POINT, SCORE_PRODUCT).set_index("time")
    s4 = d4["sst_c"].astype(float)
    if s4.isna().any():
        raise AssertionError(f"το L4 έχει {int(s4.isna().sum())} κενά στο {a4['pixel_id']} — "
                             "χάνεται ο λόγος που το επιλέξαμε (συνέχεια)")
    s3 = d3["sst_c"].astype(float).reindex(s4.index)
    aerr = d4["analysis_error"].astype(float).reindex(s4.index)
    meta = dict(pixel_id=a4["pixel_id"], grid=a4["grid"], lat=a4["lat"], lon=a4["lon"],
                dist_m=a4["dist_m"], n_l4=int(s4.notna().sum()), n_l3s=int(s3.notna().sum()))
    return s4, s3, aerr, meta


# ─────────────────────────────────────────────────────────── baselines
def fit_on_train(train: pd.Series, h: int) -> dict:
    """Ό,τι μαθαίνεται από το ΠΑΡΕΛΘΟΝ και μόνο: κλιματολογία, ρ₁, β_h, τάση, σ ανά μήνα."""
    clim = doy_climatology(train, CLIM_WINDOW)
    anom = train - clim.reindex(as_doy(train.index)).to_numpy()
    rho1 = float(pd.Series(anom.to_numpy()).autocorr(1))

    # β_h: OLS slope της ανωμαλίας στο t+h πάνω στην ανωμαλία στο t (η βέλτιστη γραμμική
    # συρρίκνωση για MSE). Το ρ₁^h είναι η AR(1) υπόθεσή του — εδώ δεν υποτίθεται, μετριέται.
    a0 = anom.to_numpy()
    ah = pd.Series(a0, index=train.index).shift(-h).to_numpy()
    m = np.isfinite(a0) & np.isfinite(ah)
    beta_h = float(np.sum(a0[m] * ah[m]) / np.sum(a0[m] * a0[m])) if m.sum() > 30 else rho1 ** h

    # τάση της ΣΤΑΘΜΗΣ (residual μετά την κλιματολογία) — °C/έτος, με έτος ως δεκαδικό
    yr = train.index.year + (train.index.dayofyear - 1) / 365.25
    ok = np.isfinite(a0)
    b_trend, a_trend = np.polyfit(yr[ok], a0[ok], 1)

    # σ του residual του ΚΑΛΥΤΕΡΟΥ baseline (damped_anomaly_trend) ανά μήνα, ΜΕΣΑ στο train —
    # για το CRPS. Ανά μήνα και όχι ένα σ: το σφάλμα είναι 2,5× μεγαλύτερο την άνοιξη απ' ό,τι
    # τον χειμώνα, και ένα ενιαίο σ θα έδινε κατανομή υπερβολικά πλατιά τον Ιανουάριο και
    # υπερβολικά στενή τον Μάιο — δηλαδή βαθμονόμηση που «κατά μέσο όρο» στέκει και ποτέ
    # πραγματικά.
    climc_tr = clim.reindex(as_doy(train.index)).to_numpy() + a_trend + b_trend * yr
    pred_tr = climc_tr + beta_h * (train.to_numpy() - climc_tr)
    tgt_tr = pd.Series(train.to_numpy(), index=train.index).shift(-h).to_numpy()
    r = pd.Series(tgt_tr - pred_tr, index=train.index).dropna()
    sig = r.groupby(r.index.month).std()
    sigma_month = {m_: float(sig.get(m_, r.std())) for m_ in range(1, 13)}
    return dict(clim=clim, rho1=rho1, beta_h=beta_h, a_trend=float(a_trend),
                b_trend=float(b_trend), sigma_month=sigma_month, tau_anom=anom)


def predict(fit: dict, s_hist: pd.Series, target_idx: pd.DatetimeIndex, h: int) -> dict[str, np.ndarray]:
    """Οι έξι προβλέψεις για τις ημέρες `target_idx`, με ημέρα έκδοσης target − h.

    Η ημέρα έκδοσης παίρνει τιμή L4 πάντα (βλ. «Η ΜΙΑ ΑΠΟΦΑΣΗ» στο docstring).
    """
    clim = fit["clim"]
    origin = target_idx - pd.Timedelta(days=h)
    last = s_hist.reindex(origin).to_numpy()
    clim_t = clim.reindex(as_doy(target_idx)).to_numpy()
    clim_o = clim.reindex(as_doy(origin)).to_numpy()
    anom = last - clim_o
    yr = target_idx.year + (target_idx.dayofyear - 1) / 365.25
    yr_o = origin.year + (origin.dayofyear - 1) / 365.25
    # ΚΛΙΜΑΤΟΛΟΓΙΑ ΜΕ ΔΙΟΡΘΩΜΕΝΗ ΣΤΑΘΜΗ. Χρειάζεται επειδή η κλιματολογία του train τελειώνει
    # χρόνια πριν το έτος αξιολόγησης και είναι ΚΡΥΑ κατά ~0,4 °C. Το `damped_anomaly` το
    # κληρονομεί αυτούσιο (bias −0,32 °C στο h=14) — δηλαδή, χωρίς αυτή τη γραμμή, ο πήχης
    # παραδίδεται στο F2 με ένα δωρεάν σφάλμα ΣΤΑΘΜΗΣ μέσα του, και το F2 «νικά» απλώς
    # ξαναϋπολογίζοντας τον μέσο. Ο πήχης πρέπει να είναι ο ΚΑΛΥΤΕΡΟΣ naive, όχι ο βολικός.
    climc_t = clim_t + fit["a_trend"] + fit["b_trend"] * yr
    climc_o = clim_o + fit["a_trend"] + fit["b_trend"] * yr_o
    return {
        "climatology": clim_t,
        "persistence": last,
        "anomaly_persistence": clim_t + anom,
        "damped_anomaly": clim_t + (fit["rho1"] ** h) * anom,
        "damped_anomaly_opt": clim_t + fit["beta_h"] * anom,
        "clim_trend": climc_t,
        "damped_anomaly_trend": climc_t + fit["beta_h"] * (last - climc_o),
        ORACLE: s_hist.reindex(target_idx).to_numpy(),
    }


def crps_gauss(y: np.ndarray, mu: np.ndarray, sigma: np.ndarray) -> np.ndarray:
    """CRPS κλειστού τύπου για N(mu, sigma). Gneiting & Raftery 2007, εξ. (21)."""
    z = (y - mu) / sigma
    return sigma * (z * (2 * stats.norm.cdf(z) - 1) + 2 * stats.norm.pdf(z) - 1 / np.sqrt(np.pi))


# ─────────────────────────────────────────────────────────── walk-forward
def walk_forward(s4: pd.Series, s3: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Μία γραμμή ανά (ορίζοντα, έτος, μοντέλο, truth, ημέρα) — σε long μορφή, ώστε κάθε
    aggregate (έτος / μήνας / ισοβαρής) να βγαίνει ΑΠΟ ΤΙΣ ΙΔΙΕΣ ημέρες."""
    years = [y for y in range(FIRST_TEST_YEAR, int(s4.index.year.max()) + 1)]
    recs, diag = [], []
    for h in HORIZONS:
        for year in years:
            cut0 = pd.Timestamp(year=year, month=1, day=1)
            tr0 = s4[s4.index < cut0]
            clim0 = doy_climatology(tr0, CLIM_WINDOW)
            tau = integral_time_scale(tr0 - clim0.reindex(as_doy(tr0.index)).to_numpy())
            gap = int(np.ceil(2 * tau))
            train = s4[s4.index < cut0 - pd.Timedelta(days=gap)]
            fit = fit_on_train(train, h)

            # ημέρες-στόχοι: μέσα στο έτος, ΜΕ παρατήρηση L3S, και με έγκυρη ημέρα έκδοσης
            cand = s4.index[(s4.index.year == year)]
            cand = cand[np.isfinite(s3.reindex(cand).to_numpy())]
            cand = cand[(cand - pd.Timedelta(days=h)) >= s4.index.min()]
            if len(cand) < MIN_SCORED_DAYS_YEAR:
                continue
            preds = predict(fit, s4, cand, h)
            y4 = s4.reindex(cand).to_numpy()
            y3 = s3.reindex(cand).to_numpy()
            # απομεροληψία skin/bulk ΑΝΑ ΜΗΝΑ, από ημέρες του TRAIN μόνο
            dtr = (s4 - s3).reindex(train.index).dropna()
            bm = dtr.groupby(dtr.index.month).mean()
            bias_m = np.array([bm.get(m_, float(dtr.mean())) for m_ in cand.month])
            sig = np.array([fit["sigma_month"][m_] for m_ in cand.month])

            for name in ALL_SERIES:
                p = preds[name]
                for truth, yv, pv in (("l4", y4, p),
                                      ("l3s_skin", y3, p),
                                      ("l3s_skin_debiased", y3, p - bias_m)):
                    m = np.isfinite(yv) & np.isfinite(pv)
                    if not m.any():
                        continue
                    rec = pd.DataFrame(dict(
                        horizon_d=h, year=year, model=name, truth=truth,
                        month=cand[m].month, err=pv[m] - yv[m]))
                    if name == CRPS_MODEL:
                        rec["crps"] = crps_gauss(yv[m], pv[m], sig[m])
                        rec["in90"] = (np.abs(pv[m] - yv[m]) <= 1.6448536269514722 * sig[m]).astype(float)
                    recs.append(rec)

            diag.append(dict(horizon_d=h, year=year, tau_days=round(tau, 2), purge_gap_d=gap,
                             n_train=len(train), n_eff_train=round(len(train) / tau, 1),
                             train_from=str(train.index.min().date()),
                             train_to=str(train.index.max().date()),
                             rho1=round(fit["rho1"], 4),
                             rho1_pow_h=round(fit["rho1"] ** h, 4),
                             beta_h=round(fit["beta_h"], 4),
                             trend_c_per_decade=round(10 * fit["b_trend"], 4),
                             clim_offset_at_test_c=round(
                                 fit["a_trend"] + fit["b_trend"] * (year + 0.5), 4),
                             n_scored_days=int(len(cand)),
                             sigma_month_min=round(min(fit["sigma_month"].values()), 3),
                             sigma_month_max=round(max(fit["sigma_month"].values()), 3)))
    return pd.concat(recs, ignore_index=True), pd.DataFrame(diag)


# ─────────────────────────────────────────────────────────── aggregates
def _metrics(g: pd.DataFrame) -> dict:
    e = g.err.to_numpy()
    out = dict(n=int(len(e)), mae=float(np.mean(np.abs(e))),
               rmse=float(np.sqrt(np.mean(e ** 2))), bias=float(np.mean(e)))
    if "crps" in g and g.crps.notna().any():
        out["crps"] = float(g.crps.mean())
        out["coverage90"] = float(g.in90.mean())
    return out


def aggregate(long: pd.DataFrame) -> pd.DataFrame:
    """Οι πέντε αναγνώσεις της ίδιας ημέρας: έτος, μήνας, ALL, ισοβαρής/μήνα, εποχή.

    Το `ALL_month_equal` είναι ο μέσος των 12 μηνιαίων MAE — ΟΧΙ pooled. Χωρίς αυτό, το
    77 % των ημερών βαθμολογίας που πέφτουν Απρ–Οκτ αποφασίζουν μόνα τους τον πήχη.
    """
    key = ["horizon_d", "model", "truth"]
    head = long[long.year <= HEADLINE_LAST_YEAR]
    rows = []

    def push(df, ptype, period, grp=key):
        for k, g in df.groupby(grp, sort=True):
            rows.append(dict(zip(grp, k if isinstance(k, tuple) else (k,)),
                             period_type=ptype, period=period, **_metrics(g)))

    push(head, "ALL", "2012-2025")
    push(long, "ALL_with_2026", "2012-2026")
    for y, g in long.groupby("year"):
        push(g, "year", str(y))
    for mo, g in head.groupby("month"):
        push(g, "month_of_year", f"{mo:02d}")
    for era, g in (("2012-2021", head[head.year <= 2021]), ("2022-2025", head[head.year >= 2022])):
        push(g, "era", era)

    out = pd.DataFrame(rows)

    # ισοβαρής ανά μήνα: μέσος των 12 μηνιαίων τιμών (μόνο μήνες με n ≥ MIN_N_MONTH)
    mo = out[(out.period_type == "month_of_year") & (out.n >= MIN_N_MONTH)]
    # ΠΡΟΣΟΧΗ ΣΤΟ RMSE. Ο μέσος των 12 μηνιαίων τιμών είναι σωστός ΜΟΝΟ για μεγέθη γραμμικά
    # στο ημερήσιο σφάλμα (mae, bias, crps, coverage). Για το RMSE ο μέσος των ριζών είναι,
    # κατά Jensen, ΜΙΚΡΟΤΕΡΟΣ από τη ρίζα του μέσου — δηλαδή θα εμφάνιζε την ισοβαρή ανάγνωση
    # καλύτερη απ' ό,τι είναι, για μαθηματικό λόγο και όχι για λόγο επαναζύγισης. Άρα:
    # μέσος των MSE, μετά ρίζα.
    lin = ["mae", "bias"] + [c for c in ("crps", "coverage90") if c in mo]
    mo = mo.assign(mse=mo.rmse ** 2)
    eq = mo.groupby(key)[lin + ["mse"]].mean().reset_index()
    eq["rmse"] = np.sqrt(eq.pop("mse"))
    eq["n"] = mo.groupby(key).n.sum().to_numpy()
    eq["period_type"] = "ALL_month_equal"
    eq["period"] = "2012-2025"
    eq["months_used"] = mo.groupby(key).size().to_numpy()
    out = pd.concat([out, eq], ignore_index=True)

    # SS = 1 − MAE/MAE_naive, με naive = persistence, ΜΕΣΑ στην ίδια (period, truth, h)
    idx = ["horizon_d", "truth", "period_type", "period"]
    nv = (out[out.model == NAIVE].set_index(idx)[["mae", "rmse"]]
          .rename(columns={"mae": "mae_naive", "rmse": "rmse_naive"}))
    out = out.merge(nv, left_on=idx, right_index=True, how="left")
    out["ss_mae"] = 1 - out.mae / out.mae_naive
    out["ss_rmse"] = 1 - out.rmse / out.rmse_naive
    out = out.drop(columns=["mae_naive", "rmse_naive"])
    return out.sort_values(["truth", "horizon_d", "period_type", "period", "model"]).reset_index(drop=True)


def paired_by_year(long: pd.DataFrame) -> pd.DataFrame:
    """Ο πραγματικός έλεγχος «πόσο δύσκολα νικιέται»: ζευγαρωτή σύγκριση ανά έτος του κάθε
    baseline με την ΕΜΜΟΝΗ, και του καλύτερου baseline με το δεύτερο καλύτερο.

    Ο σταθμισμένος μέσος όλων των ετών μπορεί να είναι ένα καλό έτος. Το sign test + bootstrap
    CI της διάμεσης βελτίωσης λέει αν η διαφορά επαναλαμβάνεται.
    """
    # Ο ORACLE βγαίνει έξω: δεν είναι πρόγνωση (ξέρει την ημέρα-στόχο) και αν μείνει μέσα
    # «κερδίζει» κάθε σύγκριση με 100 % — ο πήχης θα γινόταν το αδύνατο αντί για το naive.
    d = long[(long.truth == "l4") & (long.year <= HEADLINE_LAST_YEAR) & (long.model != ORACLE)]
    per = (d.groupby(["horizon_d", "year", "model"])
             .err.apply(lambda e: float(np.mean(np.abs(e)))).rename("mae").reset_index())
    piv = per.pivot_table(index=["horizon_d", "year"], columns="model", values="mae")
    rows = []
    for h in HORIZONS:
        gy = piv.loc[h]
        best = gy.drop(columns=[NAIVE]).mean().idxmin()
        for name in MODELS:
            if name == NAIVE:
                continue
            gain = (gy[NAIVE] - gy[name]).dropna()          # °C, θετικό = καλύτερο από εμμονή
            pct = (100 * gain / gy[NAIVE]).dropna()
            boot = np.array([np.median(C.rng("f1_ci", h, name, k).choice(pct.to_numpy(), len(pct)))
                             for k in range(N_BOOT)])
            rows.append(dict(
                horizon_d=h, model=name, vs="persistence", is_best_baseline=(name == best),
                years_tested=int(len(pct)), years_won=int((pct > 0).sum()),
                median_gain_pct=round(float(np.median(pct)), 3),
                gain_ci_lo_pct=round(float(np.percentile(boot, 2.5)), 3),
                gain_ci_hi_pct=round(float(np.percentile(boot, 97.5)), 3),
                sign_test_p=round(float(stats.binomtest(int((pct > 0).sum()), len(pct), 0.5).pvalue), 5),
                mean_gain_c=round(float(gain.mean()), 4),
                material=bool(abs(float(gain.mean())) >= SENSOR_ACCURACY_C)))
        # ο πήχης: το καλύτερο baseline απέναντι στο δεύτερο καλύτερο (πόσο «γεμάτος» είναι)
        order = gy.mean().sort_values()
        b1, b2 = order.index[0], order.index[1]
        gp = (100 * (gy[b2] - gy[b1]) / gy[b2]).dropna()
        rows.append(dict(horizon_d=h, model=b1, vs=f"second_best:{b2}", is_best_baseline=True,
                         years_tested=int(len(gp)), years_won=int((gp > 0).sum()),
                         median_gain_pct=round(float(np.median(gp)), 3),
                         gain_ci_lo_pct=np.nan, gain_ci_hi_pct=np.nan, sign_test_p=np.nan,
                         mean_gain_c=round(float((gy[b2] - gy[b1]).mean()), 4),
                         material=bool(abs(float((gy[b2] - gy[b1]).mean())) >= SENSOR_ACCURACY_C)))
    return pd.DataFrame(rows)


# ─────────────────────────────────────────────────────────── figure
def figure(agg: pd.DataFrame, long: pd.DataFrame) -> None:
    fig, ax = plt.subplots(1, 3, figsize=(14.5, 4.4))
    for ptype, ls, lab in (("ALL", "-", "σκέτος μέσος"), ("ALL_month_equal", "--", "ισοβαρής/μήνα")):
        p = agg[(agg.truth == "l4") & (agg.period_type == ptype)]
        piv = p.pivot_table(index="horizon_d", columns="model", values="mae")
        for m in MODELS:
            if m in piv:
                ax[0].plot(piv.index, piv[m], ls, marker="o" if ptype == "ALL" else "s",
                           ms=4, label=f"{m} ({lab})" if ptype == "ALL" else None,
                           color=f"C{MODELS.index(m)}", alpha=1.0 if ptype == "ALL" else .45)
    ax[0].set_xlabel("ορίζοντας (ημέρες)"); ax[0].set_ylabel("MAE (°C)")
    ax[0].set_title("Ο πήχης: MAE ανά ορίζοντα\n(συνεχής = pooled, διακεκομμένη = ισοβαρής/μήνα)",
                    fontsize=9)
    ax[0].legend(fontsize=6.5); ax[0].grid(alpha=.3)

    p = agg[(agg.truth == "l4") & (agg.period_type == "ALL")]
    piv = p.pivot_table(index="horizon_d", columns="model", values="ss_mae")
    for m in MODELS:
        if m in piv and m != NAIVE:
            ax[1].plot(piv.index, 100 * piv[m], marker="o", ms=4, label=m,
                       color=f"C{MODELS.index(m)}")
    ax[1].axhline(0, color="k", lw=1)
    ax[1].set_xlabel("ορίζοντας (ημέρες)")
    ax[1].set_ylabel("SS = 1 − MAE/MAE_εμμονής (%)")
    ax[1].set_title("Πάνω από το 0 = καλύτερο από την εμμονή", fontsize=9)
    ax[1].legend(fontsize=6.5); ax[1].grid(alpha=.3)

    mo = agg[(agg.truth == "l4") & (agg.period_type == "month_of_year") & (agg.horizon_d == 7)]
    piv = mo.pivot_table(index="period", columns="model", values="mae")
    x = np.arange(len(piv))
    for m in ("persistence", "damped_anomaly_opt", "climatology"):
        if m in piv:
            ax[2].plot(x, piv[m], marker="o", ms=4, label=m, color=f"C{MODELS.index(m)}")
    n_mo = mo[mo.model == NAIVE].set_index("period").n.reindex(piv.index)
    ax2 = ax[2].twinx()
    ax2.bar(x, n_mo.to_numpy(), color="0.85", zorder=0)
    ax2.set_ylabel("ημέρες βαθμολογίας (L3S)", fontsize=8)
    ax[2].set_xticks(x); ax[2].set_xticklabels([MONTHS_GR[int(i) - 1] for i in piv.index], fontsize=7)
    ax[2].set_zorder(ax2.get_zorder() + 1); ax[2].patch.set_visible(False)
    ax[2].set_ylabel("MAE (°C), h = 7"); ax[2].legend(fontsize=6.5)
    ax[2].set_title("Γιατί χρειάζεται η ισοβαρής ανάγνωση:\nο χειμώνας έχει λίγες ημέρες και άλλο MAE",
                    fontsize=9)
    fig.suptitle("F1 — naive baselines στο pixel του μυχού r37c52 (409 m). Ιστορικό+αλήθεια: L4 1 km "
                 "= ΑΝΑΛΥΣΗ/παρεμβολή. Βαθμολογία μόνο σε ημέρες με ΠΑΡΑΤΗΡΗΣΗ L3S.", fontsize=8.5)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(FIG / "f1_baselines.png", dpi=130)
    plt.close(fig)


# ─────────────────────────────────────────────────────────── main
def main() -> int:
    s4, s3, aerr, meta = load_target()
    print(f"pixel {meta['grid']}/{meta['pixel_id']} ({meta['lat']:.4f} N, {meta['lon']:.4f} E), "
          f"{meta['dist_m']:.0f} m από τη Νέα Παραλία")
    print(f"L4 (ιστορικό+αλήθεια, ΑΝΑΛΥΣΗ): {meta['n_l4']} ημέρες, χωρίς κενά")
    print(f"L3S (ημέρες βαθμολογίας, ΠΑΡΑΤΗΡΗΣΗ): {meta['n_l3s']} ημέρες "
          f"= {100 * meta['n_l3s'] / meta['n_l4']:.1f} %")
    have = np.isfinite(s3.to_numpy())
    print(f"analysis_error του L4 (K): ημέρες ΜΕ L3S {aerr[have].mean():.3f} · "
          f"ημέρες ΧΩΡΙΣ {aerr[~have].mean():.3f}")

    long, diag = walk_forward(s4, s3)

    # ΑΥΤΟΕΛΕΓΧΟΣ ΕΥΘΥΓΡΑΜΜΙΣΗΣ (το λάθος που έδωσε ψεύτικο skill +52 % στο learn_sst): αν οι
    # ημέρες-στόχοι δεν είναι αυτές που νομίζουμε, η τέλεια γνώση του L4 δεν βγάζει σφάλμα 0.
    worst = long[(long.model == ORACLE) & (long.truth == "l4")].err.abs().max()
    if not (worst < 1e-9):
        raise AssertionError(f"ευθυγράμμιση σπασμένη: το {ORACLE} δίνει σφάλμα {worst:.6f} °C "
                             "απέναντι στο ίδιο του το L4 αντί για 0")
    floor = long[(long.model == ORACLE) & (long.truth == "l3s_skin")].err.abs().mean()
    print(f"ΔΑΠΕΔΟ αναπαράστασης (τέλεια γνώση L4 vs παρατήρηση L3S): MAE {floor:.3f} °C — "
          "καμία πρόγνωση με στόχο το L4 δεν πέφτει κάτω από αυτό")

    agg = aggregate(long)
    paired = paired_by_year(long)

    agg["target_pixel"] = meta["pixel_id"]
    agg["history_product"] = HIST_PRODUCT
    agg["scored_on"] = SCORE_PRODUCT
    cols = ["target_pixel", "history_product", "scored_on", "truth", "horizon_d",
            "period_type", "period", "model", "n", "months_used", "mae", "rmse", "bias",
            "crps", "coverage90", "ss_mae", "ss_rmse"]
    agg = agg.reindex(columns=[c for c in cols if c in agg.columns]).round(4)
    agg.to_csv(OUT / "f1_baselines.csv", index=False)
    diag.to_csv(OUT / "f1_baselines_diag.csv", index=False)
    paired.to_csv(OUT / "f1_baselines_paired.csv", index=False)
    figure(agg, long)

    a = agg[agg.truth == "l4"]
    for ptype in ("ALL", "ALL_month_equal"):
        print(f"\nMAE (°C) — truth = L4, {ptype}, έτη 2012–2025")
        print(a[a.period_type == ptype].pivot_table(index="horizon_d", columns="model",
                                                    values="mae").round(3).to_string())
    print("\nSS = 1 − MAE/MAE_εμμονής (%), ALL")
    print((100 * a[a.period_type == "ALL"].pivot_table(index="horizon_d", columns="model",
                                                       values="ss_mae")).round(1).to_string())
    print(f"\nCRPS / κάλυψη 90 % ({CRPS_MODEL}, truth = L4)")
    cr = a[(a.model == CRPS_MODEL) & (a.period_type.isin(["ALL", "ALL_month_equal"]))]
    print(cr[["period_type", "horizon_d", "crps", "coverage90"]].to_string(index=False))
    print("\nΖΕΥΓΑΡΩΤΗ σύγκριση ανά έτος (truth = L4, 2012–2025)")
    print(paired.to_string(index=False))
    print(f"\npurge gap {diag.purge_gap_d.min()}–{diag.purge_gap_d.max()} ημ. "
          f"(τ = {diag.tau_days.min():.1f}–{diag.tau_days.max():.1f}) · "
          f"ημέρες βαθμολογίας/έτος {diag.n_scored_days.min()}–{diag.n_scored_days.max()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
