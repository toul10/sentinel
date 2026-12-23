#!/usr/bin/env python3
"""
Φύλακας του `noaa_icoads_sst_match.py` — χωρίς δίκτυο και χωρίς το αρχείο NOAA.

  M1 πολλές αναφορές την ίδια ημέρα μετρούν ως ΜΙΑ ημέρα (στατιστικά ανά ημέρα, όχι ανά αναφορά)
  M2 τα ΠΡΟΦΙΛ (PT 10/11/12/17), που αφομοιώνει το μοντέλο, δεν μπαίνουν στο αποτέλεσμα πλοίων
  M3 η ζώνη απόστασης κόβει σωστά
  M4 ημέρα χωρίς τιμή μοντέλου δεν γίνεται σύγκριση
  M5 εποχές με πλήθος· κανένα πεδίο τάσης
  M6 το πραγματικό artefact (αν υπάρχει): ζώνη σελίδας 10 km, 4 ζώνες, διάστημα που περιέχει τον διάμεσο, κανένα «trend»
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import noaa_icoads_sst_match as M  # noqa: E402

fails: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(("  ✓ " if cond else "  ✗ ") + name + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        fails.append(name)


model = pd.Series({"2020-07-01": 25.0, "2020-07-02": 25.0, "2020-10-01": 20.0, "2021-01-10": 12.0})
rows = [
    # ίδια ημέρα, τρεις αναφορές πλοίου → μία ημέρα, διάμεσος 26
    ("A", "2020-07-01", 3.0, "5", 25.0), ("A", "2020-07-01", 3.0, "5", 26.0), ("B", "2020-07-01", 4.0, "1", 27.0),
    ("C", "2020-10-01", 6.0, "0", 19.0),                         # φθινόπωρο, −1
    ("P", "2020-07-02", 2.0, "12", 30.0),                        # XBT: προφίλ — ΕΞΑΙΡΕΙΤΑΙ
    ("D", "2021-01-10", 18.0, "5", 11.0),                        # εκτός 10 km
    ("E", "2019-05-05", 1.0, "5", 15.0),                         # χωρίς τιμή μοντέλου
]
rep = pd.DataFrame(rows, columns=["platform", "day", "d_cell_km", "pt", "value"])
rep["group"] = rep["pt"].map(lambda p: "ship" if p in M.SHIP_PT else "profile" if p in M.PROFILE_PT else "other")
rep["dup_status"] = "0"

print("M0 αποκλεισμός ημερών με προφίλ")
excl = M.profile_days(rep)
check("το XBT της 2020-07-02 αποκλείει 07-01, 07-02, 07-03", {"2020-07-01", "2020-07-02", "2020-07-03"} <= excl)
rx = M.match(rep, model, 10, "ship", "tx", exclude_days=excl)
check("…και η ημέρα 07-01 του πλοίου ΦΕΥΓΕΙ, μετρημένη", rx["removed_profile_coincident"]["days"] == 1
      and rx["days"] == 1, str(rx.get("removed_profile_coincident")))

print("M1–M5 συνθετικά")
r = M.match(rep, model, 10, "ship", "t")
check("τρεις αναφορές της ίδιας ημέρας = μία ημέρα", r["days"] == 2 and r["reports"] == 4, str(r))
check("διάμεσος ανά ημέρα: +1 (καλοκαίρι) και −1 (φθινόπωρο) ⇒ 0", r["median_diff_c"] == 0.0, str(r["median_diff_c"]))
check("το XBT (προφίλ) δεν μπήκε στα πλοία", r["platforms"] == 3)
p = M.match(rep, model, 10, "profile", "tp")
check("τα προφίλ υπολογίζονται ΧΩΡΙΣΤΑ", p["days"] == 1 and p["median_diff_c"] == 5.0, str(p))
check("η ζώνη 10 km κόβει τα 18 km", M.match(rep, model, 20, "ship", "t20")["days"] == 3)
check("ημέρα χωρίς μοντέλο δεν γίνεται σύγκριση", "2019-05-05" not in (r["first_day"], r["last_day"]))
check("εποχές με πλήθος ημερών", r["by_season"] == {"JJA": {"days": 1, "median_diff_c": 1.0},
                                                    "SON": {"days": 1, "median_diff_c": -1.0}}, str(r["by_season"]))
check("κανένα πεδίο τάσης", not any("trend" in k or "slope" in k for k in r))
check("τα σύνολα τύπων πλατφόρμας είναι του IMMA", M.SHIP_PT == {"0", "1", "5"}
      and M.PROFILE_PT == {"10", "11", "12", "17"})

print("M6 πραγματικό artefact")
if M.OUT.exists():
    a = json.loads(M.OUT.read_text(encoding="utf-8"))
    check("η ζώνη της σελίδας είναι 10 km (ορίστηκε πριν τον υπολογισμό)", a["headline_tier"] == "10km")
    check("τέσσερις ζώνες", sorted(a["tiers"]) == ["10km", "15km", "20km", "5km"])
    check("κανένα «trend»/«slope» πουθενά στο artefact",
          "trend" not in json.dumps(a["tiers"]).lower() and "slope" not in json.dumps(a["tiers"]).lower())
    for k, t in a["tiers"].items():
        s = t["independent_ships"]
        ci = s.get("median_diff_ci95_c")
        check(f"{k}: το διάστημα περιέχει τον διάμεσο", ci is None or ci[0] <= s["median_diff_c"] <= ci[1], str(ci))
    check("η τεκμηρίωση ανεξαρτησίας αναφέρει το PUM", "PUM-006-004" in a["independence"]["source"])
    check("μοντέλο στο 1,02 m — ΟΧΙ τα 3,17 m του history CSV", abs(a["model"]["depth_m"] - 1.0182366) < 1e-3)
    check("μοντέλο ως 2025-07-31 (κλειστά έτη, πριν το interim)", a["model"]["last_day"] <= "2025-07-31")
    h = a["tiers"]["10km"]["independent_ships"]
    check("διάστημα ανά ομάδα πλοίο×μήνας", "ομάδων" in h.get("ci_method", "") and h.get("clusters", 0) > 0)
    rob = a.get("robustness_headline", {})
    check("πέντε προκαθορισμένες παραλλαγές", sorted(rob.get("variants", {})) == sorted(
        ["main", "without_profile_exclusion", "research_vessels_dropped", "through_2025_12_31", "day_bootstrap"]))
    check("η κύρια παραλλαγή ΤΑΥΤΙΖΕΤΑΙ με τη ζώνη της σελίδας (ίδιο διάστημα)",
          rob.get("variants", {}).get("main", {}).get("median_diff_ci95_c") == h.get("median_diff_ci95_c"))
    check("το εύρος διαμέσων καλύπτει κάθε παραλλαγή",
          all(rob["median_range_c"][0] <= v["median_diff_c"] <= rob["median_range_c"][1]
              for v in rob["variants"].values() if v.get("days")))
else:
    print("  · (το artefact δεν υπάρχει εδώ — παραλείπεται)")

print()
if fails:
    print(f"✗ {len(fails)} αποτυχίες: " + "; ".join(fails))
    raise SystemExit(1)
print("✓ όλοι οι έλεγχοι πέρασαν")
