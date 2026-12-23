#!/usr/bin/env python3
"""
ΠΟΙΟ ΚΑΝΑΛΙ ΕΙΝΑΙ ΣΠΑΣΜΕΝΟ ΣΤΑ CASTS ΤΗΣ 20/7/2021;
(`24` §2.36)

ΤΟ ΕΡΩΤΗΜΑ ΚΑΙ ΓΙΑΤΙ ΕΧΕΙ ΣΗΜΑΣΙΑ. Τα προφίλ που τεκμηριώνουν το **μοναδικό μετρημένο επεισόδιο
υποξίας** του έργου (1,04 mg/L) έχουν αντιστροφές πυκνότητας. Η προηγούμενη διάγνωση ήταν
«αγωγιμόμετρο φραγμένο με ίζημα». Μια εναλλακτική είναι «**upcast** κολλημένο στο downcast με
πλασματικές ετικέτες βάθους» — και **αυτή θα κατέστρεφε το βάθος του ευρήματος**.

Ο ΔΙΑΧΩΡΙΣΤΙΚΟΣ ΕΛΕΓΧΟΣ, ΣΕ ΜΙΑ ΠΡΟΤΑΣΗ: **ένα upcast κατοπτρίζει ΚΑΘΕ κανάλι.** Αν κατοπτρίζει
μόνο το ένα, το όργανο κατέβαινε κανονικά και το κανάλι είναι χαλασμένο. Αν κατοπτρίζουν όλα, οι
ετικέτες βάθους είναι πλασματικές.

ΠΩΣ ΜΕΤΡΙΕΤΑΙ ΤΟ «ΚΑΤΟΠΤΡΟ», ΚΑΙ ΓΙΑΤΙ ΟΧΙ ΜΕ ΑΚΡΟΤΑΤΟ. Η πρώτη εκδοχή αυτού του script έψαχνε
απλώς ένα εσωτερικό ακρότατο — και σήμανε «κάτοπτρο» στην αγωγιμότητα του SP5 για **κυματισμό
0,001 S/m** σε συνολικό εύρος 0,71. Κάθε πραγματική σειρά έχει τέτοιους κυματισμούς. Ο σωστός
δείκτης είναι το **πλάτος της αναστροφής**, όχι η ύπαρξή της:

    backtrack = max απόσταση που το κανάλι ΓΥΡΙΖΕΙ ΠΙΣΩ ενάντια στην κυρίαρχη κατεύθυνση
    δείκτης   = backtrack / (συνολικό εύρος του καναλιού στο cast)

Είναι το ίδιο μέγεθος με το «maximum drawdown». Κατώφλι **0,20**: μια αναστροφή που καλύπτει το
20 % του εύρους του καναλιού δεν είναι θόρυβος.

ΧΡΗΣΗ:  tools/copernicus/.venv/bin/python tools/analysis/s21_cast_mirror.py
Έξοδος: data/derived/patterns/s21_mirror_check.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

OUT = C.ROOT / "data" / "derived" / "patterns"
MEAS = C.ROOT / "data" / "curated" / "ekby_measurements.csv"
DATE = "2021-07-20"
CHANNELS = ["temp_c", "cond_s_m", "do_mg_l", "salinity_psu"]


BACKTRACK_THR = 0.20


def backtrack_ratio(v: np.ndarray) -> tuple[float, int]:
    """(πλάτος αναστροφής / εύρος, δείκτης του ακρότατου από το οποίο γυρίζει πίσω).

    ΠΡΟΣΟΧΗ — ΛΑΘΟΣ ΠΟΥ ΕΓΙΝΕ ΚΑΙ ΔΙΟΡΘΩΘΗΚΕ: μια ενδιάμεση εκδοχή δοκίμαζε **και τις δύο**
    κυρίαρχες κατευθύνσεις και κρατούσε τη μεγαλύτερη. Αυτό δίνει backtrack = 1,000 σε **κάθε**
    κανάλι, γιατί μια μονότονα φθίνουσα σειρά «γυρίζει πίσω» κατά όλο το εύρος της αν την
    κοιτάξεις ως αύξουσα. Η κατεύθυνση **ορίζεται** από τα άκρα του cast, δεν αναζητείται.
    """
    rng = float(v.max() - v.min())
    if rng == 0 or len(v) < 3:
        return 0.0, -1
    down = (v[-1] - v[0]) < 0 if v[-1] != v[0] else (v[len(v) // 2:].mean() < v[:len(v) // 2].mean())
    best, at = 0.0, -1
    ext, ext_i = v[0], 0
    for i in range(1, len(v)):
        if (v[i] < ext) if down else (v[i] > ext):
            ext, ext_i = v[i], i
        back = (v[i] - ext) if down else (ext - v[i])
        if back > best:
            best, at = back, ext_i
    return best / rng, at


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    d = pd.read_csv(MEAS)
    w = d[(d.date == DATE) & (d.parameter.isin(CHANNELS))]
    piv = w.pivot_table(index=["station", "depth_m"], columns="parameter", values="value")
    rows = []
    for stn, g in piv.groupby(level="station"):
        g = g.droplevel("station").sort_index()
        if len(g) < 8:
            continue
        for ch in CHANNELS:
            if ch not in g.columns or g[ch].isna().any():
                continue
            v = g[ch].values
            ratio, at = backtrack_ratio(v)
            rows.append(dict(station=stn, channel=ch, n_levels=len(v),
                             value_range=round(float(v.max() - v.min()), 4),
                             backtrack_ratio=round(float(ratio), 3),
                             turning_depth_m=round(float(g.index[at]), 3) if at >= 0 else np.nan,
                             mirrors=bool(ratio >= BACKTRACK_THR)))
    res = pd.DataFrame(rows)
    res.to_csv(OUT / "s21_mirror_check.csv", index=False)

    print(f"CASTS ΤΗΣ {DATE} — ΠΟΙΟ ΚΑΝΑΛΙ ΚΑΤΟΠΤΡΙΖΕΙ;")
    print("  (ένα upcast με πλασματικά βάθη θα κατοπτρίζε ΚΑΘΕ κανάλι)")
    for stn, g in res.groupby("station"):
        if len(g) < 2:
            continue
        print(f"\n  {stn}:")
        for x in g.itertuples():
            tag = (f"**ΚΑΤΟΠΤΡΟ** στα {x.turning_depth_m:.2f} m" if x.mirrors
                   else "ουσιαστικά μονότονο")
            print(f"    {x.channel:14s} backtrack {x.backtrack_ratio:5.3f} "
                  f"(εύρος {x.value_range:7.3f})  {tag}")
    mir = res[res.mirrors].channel.value_counts()
    print(f"\n  Κανάλια που κατοπτρίζουν, ανά πλήθος σταθμών: {dict(mir)}")
    t_only = set(res[res.mirrors].channel) <= {"temp_c", "salinity_psu"}
    print(f"  Κατοπτρίζουν ΜΟΝΟ το T (και η παράγωγη αλατότητά του): "
          f"**{'ΝΑΙ' if t_only else 'ΟΧΙ'}**")
    if t_only:
        print("  ⇒ Το όργανο ΟΝΤΩΣ συνέχισε να κατεβαίνει. Οι ετικέτες βάθους είναι ΣΩΣΤΕΣ,")
        print("    και το ελαττωματικό κανάλι είναι η ΘΕΡΜΟΚΡΑΣΙΑ.")
        print("  ⇒ Το 1,04 mg/L στα 15,0 m ΕΠΙΒΙΩΝΕΙ. Η αλατότητα/πυκνότητα σε βάθος ΟΧΙ.")
    print(f"CSV → {OUT}/s21_mirror_check.csv")


if __name__ == "__main__":
    main()
