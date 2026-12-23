#!/usr/bin/env python3
"""
Οι τέσσερις πρωτογενείς πράξεις του residual pipeline, σε δικό τους module.

ΓΙΑΤΙ ΞΕΧΩΡΙΣΤΑ (2026-09-09). Ζούσαν μέσα στο `a4_thresholds.py`, που είναι **script**: κάθε
`import a4_thresholds` έτρεχε ολόκληρη την ανάλυση, τύπωνε 100 γραμμές και ξανάγραφε 11 CSV.
Όταν το `tools/model/harness.py` (J5) χρειάστηκε τις ίδιες συναρτήσεις, η επιλογή ήταν είτε να
τις **αντιγράψει** — δηλαδή δύο υλοποιήσεις του ίδιου baseline που θα αποκλίνουν — είτε να τις
βγάλει εδώ. Βγήκαν εδώ. Το `a4` τις εισάγει και η συμπεριφορά του μένει **byte-identical**.

Ο ορισμός είναι του `docs/21` §0.9: Huber με 2 ετήσιες αρμονικές (χωρίς ημερήσιο όρο — τα
δεδομένα είναι ημερήσια), και rolling MAD **χωρίς το τρέχον σημείο** (αλλιώς ένα spike κρύβει
τον εαυτό του ανεβάζοντας το σ).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import HuberRegressor

import common as C


def harmonic_fit(s: pd.Series, years=C.FULL_YEARS, k: int = 2,
                 exclude_year: int | None = None) -> pd.Series:
    """Αρμονικό baseline όπως docs/21 §0.9 (Huber, 2 ετήσιες αρμονικές, χωρίς ημερήσιο όρο — ημερήσια
    δεδομένα). exclude_year: το έτος μένει έξω από το fit (για leave-one-year-out)."""
    doy = s.index.dayofyear.to_numpy()
    X = np.column_stack([np.ones_like(doy, dtype=float)] +
                        [f(2 * np.pi * j * doy / 365.25) for j in range(1, k + 1) for f in (np.sin, np.cos)])
    fit = (s.index.year >= years[0]) & (s.index.year <= years[1])
    if exclude_year is not None:
        fit &= s.index.year != exclude_year
    m = HuberRegressor(epsilon=1.35, fit_intercept=False, max_iter=500).fit(X[fit], s.to_numpy()[fit])
    return pd.Series(m.predict(X), index=s.index)


def harmonic_loyo(s: pd.Series) -> pd.Series:
    """Αρμονική κλιματολογία leave-one-year-out: κάθε πλήρες έτος προβλέπεται από fit στα άλλα έτη·
    το 2026 από όλα τα 2019–2025."""
    out = pd.Series(index=s.index, dtype=float)
    for y in s.index.year.unique():
        ex = int(y) if C.FULL_YEARS[0] <= y <= C.FULL_YEARS[1] else None
        pred = harmonic_fit(s, exclude_year=ex)
        sel = s.index.year == y
        out[sel] = pred[sel]
    return out


def mad_sigma(x: np.ndarray) -> float:
    x = x[np.isfinite(x)]
    return 1.4826 * np.median(np.abs(x - np.median(x))) if x.size else np.nan


def rolling_sigma(r: pd.Series, window: int) -> pd.Series:
    """1.4826·MAD στο trailing παράθυρο, ΧΩΡΙΣ το τρέχον σημείο (docs/21 robust_z)."""
    return r.shift(1).rolling(window, min_periods=window).apply(mad_sigma, raw=True)
