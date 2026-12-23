#!/usr/bin/env python3
"""
ΦΥΛΑΚΑΣ ΤΩΝ ΚΑΝΟΝΩΝ (D-62). Μόνο stdlib και αρχεία του repo: περνά και σε καθαρό clone.

T1  ο Θερμαϊκός μιλά μόνο για όσα δοκιμάστηκαν στο ιστορικό του, και οι κανόνες κερδίζουν την πρόταση που λέει πάντα το ίδιο
T2  παράθυρο: 36–60 ώρες, ως τα τοπικά μεσάνυχτα, και τις εβδομάδες που αλλάζει η ώρα
T3  δημόσιες κλίμακες: τα όρια του Beaufort και του European AQI πέφτουν στη σωστή πλευρά
T4  παλιά στοιχεία: σιωπή. Φρέσκια λήψη παλιού run ΔΕΝ περνά για φρέσκια πρόγνωση
T5  θάλασσα: «ασυνήθιστα» μόνο όταν συμφωνούν και τα δύο προϊόντα· 5 ημέρες σύννεφα = σιωπή
T6  τι λέει κάθε πρόταση, και τι δεν λέει ποτέ
T7  περιοχή χωρίς δοκιμή, ή με δοκιμή που δεν πέρασε: σιωπή (D-64)
T8  σε άλλη περιοχή καμία πρόταση δεν λέει τόπο ή αριθμό του Θερμαϊκού
"""
from __future__ import annotations

import ast
import copy
import datetime as dt
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent)]
import fetch_weather  # noqa: E402
import regions as G  # noqa: E402
import rules as R  # noqa: E402

ok = fail = 0


def check(cond, msg: str) -> None:
    global ok, fail
    if cond:
        ok += 1
    else:
        fail += 1
        print(f"  ✗ {msg}")


U = dt.timezone.utc
H = lambda n: dt.timedelta(hours=n)  # noqa: E731
said: list[dict] = []


def keep(r: dict) -> dict:
    """Κρατά την πρόταση για τους ελέγχους λέξεων (T6). Τα «σκληρά» κενά γίνονται απλά, για να διαβάζονται οι συγκρίσεις εδώ κάτω."""
    said.append(r)
    return {k: v.replace(R.NB, " ") if isinstance(v, str) else v for k, v in r.items()}


# ── T1 ──
HOME = G.load()
CAL = json.loads((HOME.derived / "conclusions_backtest.json").read_text(encoding="utf-8"))
PLACE = {t: HOME.topic(t) for t in HOME.topics}
for topic in HOME.topics:
    check(R.unproven(topic, CAL.get(topic)) is None, f"T1 {topic}: ο Θερμαϊκός σωπαίνει — {R.unproven(topic, CAL.get(topic))}")
check(CAL["_meta"]["weather_model"] == fetch_weather.MODEL, "T1 η δοκιμή έγινε με άλλο μοντέλο καιρού")
check(CAL["weather"]["wind"]["held"] > CAL["weather"]["wind"]["always_same"]["held"], "T1 το «έως» δεν κερδίζει την πρόταση που λέει πάντα το ίδιο")

# ── T2 ──
bad = []
t = dt.datetime(2026, 1, 1, tzinfo=U)
while t.year == 2026:
    e = R.window_end(t)
    h, loc = (e - t).total_seconds() / 3600, e.astimezone(R.TZ)
    if not 35.5 <= h <= 60 or (loc.hour, loc.minute) != (0, 0):          # μισή ώρα λιγότερο μόνο τη μέρα που αλλάζει η ώρα
        bad.append((t, h, loc))
    t += dt.timedelta(minutes=30)
check(not bad, f"T2 παράθυρο εκτός 36–60 h ή όχι μεσάνυχτα: {bad[:2]}")
phrase = lambda *a: R.until_phrase(R.window_end(dt.datetime(*a, tzinfo=U))).replace(R.NB, " ")  # noqa: E731
check(phrase(2026, 12, 22, 22, 57) == "ως και την Πέμπτη 24/12", "T2 «ως και την Πέμπτη 24/12»")
check(phrase(2026, 10, 23, 6) == "ως και το Σάββατο 24/10", "T2 πριν αλλάξει η ώρα")
try:
    R.parse("2026-12-23T06:00:00")
    check(False, "T2 χρόνος χωρίς ζώνη ώρας πέρασε")
except ValueError:
    check(True, "")

# ── T3 ──
check([R.beaufort(x) for x in (0.0, 0.2, 0.3, 5.4, 5.5, 10.7, 10.8, 17.1, 17.2, 32.7)] == [0, 0, 1, 3, 4, 5, 6, 7, 8, 12], "T3 όρια Beaufort")
check([R.eaqi_band("no2", x) for x in (0, 10, 10.1, 25, 60, 60.1, 150, 151)] == [0, 0, 1, 1, 2, 3, 4, 5], "T3 όρια NO₂")
check([R.eaqi_band("pm2_5", x) for x in (5, 15, 50, 90, 140, 141)] == [0, 1, 2, 3, 4, 5], "T3 όρια PM2,5")
for p, edges in R.EAQI.items():
    check(list(edges) == sorted(set(edges)) and len(edges) == 5, f"T3 {p}: ζώνες όχι αύξουσες")
    check(all(int(min(R.eaqi_index(p, v), 5.999)) == R.eaqi_band(p, v) for v in (0.1, *(e - 0.01 for e in edges), *(e + 0.01 for e in edges))),
          f"T3 {p}: δείκτης και ζώνη διαφωνούν")
check(all(R.wave_upper(x / 100) >= x / 100 + R.WAVE_MARGIN_M - 1e-9 and R.wave_upper(x / 100) * 2 % 1 == 0 for x in range(0, 500)), "T3 κύμα: όριο κάτω από πρόγνωση + περιθώριο")

# ── T4 ──
NOW = dt.datetime(2026, 12, 23, 17, tzinfo=U)
CLEAN = dict(pm2_5=4.0, pm10=8.0, no2=8.0, o3=40.0, so2=2.0, dust=0.0)


def forecast(topic: str, run: dt.datetime, now: dt.datetime = NOW, *, first: dt.datetime | None = None, n: int = 96, place=PLACE, cal=CAL, **over) -> dict:
    """Η πρόγνωση καλύπτει ΠΑΝΤΑ το παράθυρο (`first`…): μόνο η ώρα του run την παλιώνει."""
    times = [(first or now.replace(hour=0)) + H(k) for k in range(n)]
    c = lambda v: v if isinstance(v, list) else [v] * n  # noqa: E731
    if topic == "weather":
        return R.weather(now, run, times, c(over.get("speed", 3.0)), c(over.get("direction", 0.0)), c(over.get("rain", 0.0)), over.get("cell", CAL["weather"]["cell"]), place["weather"], cal["weather"])
    if topic == "wave":
        return R.wave(now, run, times, c(over.get("wave", 0.4)), place["wave"], cal["wave"])
    return R.air(now, run, times, {k: c(v) for k, v in {**CLEAN, **{k: v for k, v in over.items() if k in CLEAN}}.items()}, place["air"], cal["air"])


for topic, hours in R.EXPIRY_H.items():
    fresh = keep(forecast(topic, NOW - H(12)))
    check(not fresh["silent"], f"T4 {topic}: φρέσκια πρόγνωση σωπαίνει — {fresh.get('reason')}")
    until = R.parse(fresh["valid_until"])
    check(until == min(NOW - H(12) + H(hours), R.window_end(NOW)), f"T4 {topic}: λήξη {until}")
    check(forecast(topic, NOW - H(hours) + H(1))["silent"] is False, f"T4 {topic}: σώπασε πριν από τις {hours} h")
    frozen = keep(forecast(topic, NOW - H(hours)))
    check(frozen["silent"] and "παλιά" in frozen["reason"], f"T4 {topic}: παγωμένη πηγή με φρέσκια λήψη πέρασε για φρέσκια")
    short = keep(forecast(topic, NOW - H(12), n=40))
    check(short["silent"] and "δεν καλύπτει" in short["reason"], f"T4 {topic}: πρόγνωση που τελειώνει πριν από το παράθυρο έβγαλε πρόταση")
gaps = [None if k % 4 == 0 else 0.4 for k in range(96)]
check(forecast("wave", NOW - H(12), wave=gaps)["silent"], "T4 κύμα: λείπει μία στις τέσσερις ώρες και βγήκε πρόταση")
moved = keep(forecast("weather", NOW - H(5), cell=(40.5625, 23.0)))
check(moved["silent"] and "κελί" in moved["reason"], "T4 καιρός: άλλο κελί, ίδια βαθμονόμηση")

# ── T5 ──
D = dt.date(2026, 12, 21)


def sea(l4_now: float, l3_now: float, clear_days_ago: int = 0, today: dt.date = D + dt.timedelta(days=1), place=PLACE) -> dict:
    l4, l3 = {}, {}
    for y in range(2008, 2027):
        for k in range(-12, 13):
            d = dt.date(y, D.month, D.day) + dt.timedelta(days=k)
            if d <= D:
                wiggle = ((y * 7) % 10) / 10 - 0.45                    # κάθε έτος λίγο διαφορετικό, εύρος ±0,45
                l4[d] = l4_now if y == 2026 else 15.0 + wiggle
                if y < 2026 or (D - d).days >= clear_days_ago:
                    l3[d] = l3_now if y == 2026 else 13.5 + wiggle
    return R.sea(dt.datetime.combine(today, dt.time(6), U), l4, l3, place["sea"])


check(keep(sea(13.5, 11.4))["verdict"] == "cold", "T5 και τα δύο κάτω ⇒ κρύα")
check(keep(sea(16.5, 15.4))["verdict"] == "warm", "T5 και τα δύο πάνω ⇒ ζεστή")
check(keep(sea(15.0, 13.5))["verdict"] == "usual", "T5 και τα δύο μέσα ⇒ συνηθισμένα")
check(keep(sea(13.5, 13.5))["verdict"] == "unclear", "T5 μόνο το L4 κάτω ⇒ ΟΧΙ «ασυνήθιστα»")
check(keep(sea(13.5, 15.4))["verdict"] == "unclear", "T5 αντίθετες πλευρές ⇒ ΟΧΙ «ασυνήθιστα»")
check(not sea(13.5, 11.4, 5)["silent"] and keep(sea(13.5, 11.4, 6))["silent"], "T5 σύννεφα: μιλά ως 5 ημέρες, σωπαίνει στις 6")
check(not sea(13.5, 11.4, today=D + dt.timedelta(days=5))["silent"] and keep(sea(13.5, 11.4, today=D + dt.timedelta(days=6)))["silent"],
      "T5 παγωμένο προϊόν: σωπαίνει μετά τις 5 ημέρες")
cold = sea(13.5, 11.4, 3)
check(cold["valid_until"] == "2026-12-24T00:00:00Z", f"T5 λήξη από την τελευταία ΚΑΘΑΡΗ λήψη, όχι από το L4: {cold['valid_until']}")
check(R.sea_compare({D: 13.0}, D, 0, 2008) is None, "T5 σύγκριση χωρίς ιστορικό")
check(R._back(dt.date(2028, 2, 29), 1) == dt.date(2027, 2, 28), "T5 29 Φεβρουαρίου")
check(sea(15.0, 13.5)["values"]["since"] is None and sea(13.5, 13.5)["values"]["since"] is None, "T5 «από πότε» γράφεται μόνο για το ασυνήθιστο")
check(D - dt.timedelta(days=12) <= dt.date.fromisoformat(cold["values"]["since"]) < D, f"T5 «από πότε»: {cold['values']['since']}")
real = R.sea_verdict
R.sea_verdict = lambda l4, l3, d, *_: {"verdict": "cold" if (D - d).days in (0, 1, 2, 3, 6) else "unclear"}
check(R.sea_since({}, {}, D, "cold") == D - dt.timedelta(days=3), "T5 «από πότε»: σταματά στην πρώτη διακοπή, δεν την πηδά")
R.sea_verdict = real

# ── T6 ──
w = keep(forecast("weather", NOW - H(5), speed=[3.0] * 40 + [13.0] + [3.0] * 55, direction=350.0, rain=[0.0] * 30 + [6.0] + [0.0] * 65))
check(w["sentence"] == "Βόρειος άνεμος 8 μποφόρ ή περισσότερο, με βροχή, στο αεροδρόμιο, ως και την Παρασκευή 25/12.", f"T6 {w['sentence']}")
w = keep(forecast("weather", NOW - H(5)))
check(w["sentence"] == "Άνεμος έως 4 μποφόρ, χωρίς βροχή, στο αεροδρόμιο, ως και την Παρασκευή 25/12.", f"T6 {w['sentence']}")
past = keep(forecast("weather", NOW - H(5), speed=[20.0] * 16 + [3.0] * 80))
check(past["values"]["beaufort_upto"] == 4, "T6 ώρες που πέρασαν μπήκαν στο «έως»")
a = keep(forecast("air", NOW - H(17), no2=61.0))
check(a["sentence"].startswith("«Κακή» ποιότητα ή χειρότερη στη χειρότερη ώρα, κυρίως από διοξείδιο του αζώτου (NO₂), ως και"), f"T6 {a['sentence']}")
a = keep(forecast("air", NOW - H(17), pm10=50.0, dust=30.0))
check("σωματίδια (PM10), και το μοντέλο δείχνει σκόνη από την έρημο" in a["sentence"], f"T6 {a['sentence']}")
check("σκόνη" not in keep(forecast("air", NOW - H(17), pm10=50.0, dust=19.0))["sentence"], "T6 σκόνη κάτω από το 40 % των PM10")
check("ή χειρότερη" not in keep(forecast("air", NOW - H(17), no2=151.0))["sentence"], "T6 «εξαιρετικά κακή ή χειρότερη»: δεν υπάρχει χειρότερη")
check(keep(forecast("air", NOW - H(17)))["lead"] == "«Καλή» ποιότητα κατά το μοντέλο", "T6 η καλή ζώνη δεν λέει ποιος την κρίνει, ούτε στα μεγάλα γράμματα")
v = keep(forecast("wave", NOW - H(17), wave=[0.36] * 95 + [9.0]))
check(v["sentence"] == "Κύμα έως 1 m στον έξω κόλπο, ως και την Παρασκευή 25/12.", f"T6 {v['sentence']}")
check("ψηλό" in keep(forecast("wave", NOW - H(17), wave=1.3))["sentence"], "T6 ψηλό κύμα χωρίς σήμανση")
Z = {"Α": {"status": "NO_MEASURE"}, "Β": {"status": "RESTRICTED"}, "Γ": {"status": "UNKNOWN"}}
z = keep(R.shellfish(Z, "2026-12-17", "2026-12-21T20:08+00:00", PLACE["shellfish"]))
check(z["sentence"] == "Ενεργός περιορισμός διάθεσης: Β. Το καθεστώς δεν προσδιορίζεται για: Γ." and z["valid_until"] is None, f"T6 {z['sentence']}")
z = keep(R.shellfish({"Α": Z["Α"]}, "2026-12-17", "2026-12-21T20:08+00:00", PLACE["shellfish"]))
owner = "Δεν εντοπίστηκε ενεργός περιορισμός στις πιο πρόσφατες διαθέσιμες επίσημες αποφάσεις."
check(z["sentence"] == owner and owner in (ROOT / "app/src/pages/thermaikos/sea.astro").read_text(encoding="utf-8"), "T6 η διατύπωση του owner άλλαξε")

z = keep(R.shellfish({k: {"status": "UNKNOWN"} for k in Z}, "2026-12-17", "2026-12-21T20:08+00:00", PLACE["shellfish"]))
check("Δεν εντοπίστηκε" not in z["sentence"] and z["verdict"] == "unknown", f"T6 όλες οι ζώνες άγνωστες, κι όμως: {z['sentence']}")
z = keep(R.shellfish({"Α": Z["Α"], "Β": {"status": "OPEN"}}, "2026-12-17", "2026-12-21T20:08+00:00", PLACE["shellfish"]))
check(z["sentence"].endswith("δεν προσδιορίζεται για: Β."), f"T6 τιμή εκτός λεξιλογίου πέρασε για «κανένα μέτρο»: {z['sentence']}")
check(keep(R.shellfish({}, "2026-12-17", "2026-12-21T20:08+00:00", PLACE["shellfish"]))["silent"], "T6 κενό αρχείο ζωνών έβγαλε πρόταση")

# Η μεγαλύτερη δυνατή πρόταση κάθε θέματος χωρά στο όριο που σπάει το build: τη χειρότερη ημέρα το site πρέπει να βγει.
LIMIT = int(re.search(r"MAX_CHARS = (\d+)", (ROOT / "app/src/lib/reference/conclusions.ts").read_text(encoding="utf-8"))[1])
names = list(json.loads((ROOT / "data/derived/zone_status.json").read_text(encoding="utf-8"))["zones"])
long = [R.shellfish({n: {"status": s if i < k else e} for i, n in enumerate(sorted(names, key=len, reverse=True))}, "2026-12-17", "2026-12-21T20:08+00:00", PLACE["shellfish"])
        for k in range(len(names) + 1) for s in ("RESTRICTED", "UNKNOWN") for e in ("UNKNOWN", "NO_MEASURE", "RESTRICTED")]
long += [forecast("weather", NOW - H(5), speed=v, direction=45.0, rain=0.012) for v in (6.0, 30.0)]
long += [forecast("air", NOW - H(17), dust=60.0, **{"pm10": 100.0, p: v}) for p in R.EAQI for v in (60.0, 130.0, 170.0)]
long += [forecast("wave", NOW - H(17), wave=v) for v in (1.3, 7.8)]
top = max((x for x in long if not x["silent"]), key=lambda x: len(x["sentence"]))
check(len(long) > 60 and len(top["sentence"]) <= LIMIT, f"T6 {top['topic']}: {len(top['sentence'])} χαρακτήρες, το build σπάει πάνω από {LIMIT}")

# ── T7 ── ό,τι δεν δοκιμάστηκε σε μια περιοχή δεν λέγεται, και μια δοκιμή που δεν πέρασε δεν είναι άδεια
def spoil(topic: str, *path, value) -> str | None:
    c = copy.deepcopy(CAL[topic])
    d = c
    for k in path[:-1]:
        d = d[k]
    d[path[-1]] = value
    return R.unproven(topic, c)


for topic in ("sea", "weather", "air", "wave"):
    check(R.unproven(topic, None) and R.unproven(topic, {}), f"T7 {topic}: μιλά χωρίς δοκιμή")
check(R.unproven("shellfish", None) is None, "T7 η επίσημη πράξη δεν χρειάζεται δοκιμή")
check(spoil("sea", "place", value={"ok": False}) and spoil("wave", "place", value={"ok": False}) and spoil("sea", "place", value=None), "T7 άλλο νερό: μιλά")
check(spoil("sea", "opposite", value=200) and spoil("sea", "compared", value=300), "T7 θάλασσα: τα δύο προϊόντα διαφωνούν ή το ιστορικό είναι μικρό, κι όμως μιλά")
# Άνεμος και βροχή κρίνονται χωριστά, με τα πλήθη: 652 στα 725 γράφεται «90 %» και δεν είναι εννιά στις δέκα (Σαρωνικός, 2026-12-23).
BAD_WIND, BAD_RAIN = ("wind", {**CAL["weather"]["wind"], "test": 725, "held": 652, "held_pct": 90}), ("rain", {"same": {"by_class": {}}})


def half(*bad) -> dict:
    return {**CAL["weather"], **dict(bad)}


check(R.unproven("wind", half(BAD_WIND)) and R.unproven("wind", half(("wind", {**BAD_WIND[1], "held": 653}))) is None, "T7 άνεμος: το όριο κρίνεται με το στρογγυλεμένο ποσοστό")
same = {"upto_bft": 5, "held": 700, "held_pct": 97, "spare_bft": 0.5}
check(R.unproven("wind", half(("wind", {**CAL["weather"]["wind"], "always_same": same}))), "T7 μια πρόταση που δεν αλλάζει ποτέ είναι καλύτερη, κι όμως μιλά")
rain_by = CAL["weather"]["rain"]["same"]["by_class"]
for k, v in (("0", {"n": 400, "rained": 41}), ("3", {"n": 9, "rained": 9}), ("3", {"n": 100, "rained": 79}), ("3", None)):
    check(R.unproven("rain", half(("rain", {"same": {"by_class": {**rain_by, k: v}}}))), f"T7 βροχή χωρίς απόδειξη: {k} {v}")
check(R.unproven("weather", half(BAD_WIND)) is None and R.unproven("weather", half(BAD_RAIN)) is None and R.unproven("weather", half(BAD_WIND, BAD_RAIN)),
      "T7 καιρός: σωπαίνει μόνο όταν δεν πέρασε ούτε ο άνεμος ούτε η βροχή")
only = {k: keep(forecast("weather", NOW - H(5), cal={**CAL, "weather": half(*bad)})) for k, bad in (("rain", [BAD_WIND]), ("wind", [BAD_RAIN]))}
check(only["rain"]["sentence"] == "Χωρίς βροχή στο αεροδρόμιο, ως και την Παρασκευή 25/12." and only["rain"]["verdict"] == "rain0", f"T7 μόνο βροχή: {only['rain']['sentence']}")
check(only["wind"]["sentence"] == "Άνεμος έως 4 μποφόρ στο αεροδρόμιο, ως και την Παρασκευή 25/12." and only["wind"]["verdict"] == "4bft", f"T7 μόνο άνεμος: {only['wind']['sentence']}")
check(only["rain"]["values"]["beaufort_upto"] is None and "άνεμο δεν κρίνουμε" in only["rain"]["evidence"] and not only["rain"]["note"], "T7 μόνο βροχή: έμεινε κάτι από τον άνεμο")
check(only["wind"]["values"]["rain_mm"] is None and "βροχή δεν κρίνουμε" in only["wind"]["evidence"], "T7 μόνο άνεμος: έμεινε κάτι από τη βροχή")
air_n = CAL["air"]["stations"]["GR0019A"]
check(spoil("air", "stations", "GR0019A", value={**air_n, "n": 725, "same_or_worse": 652, "same_or_worse_pct": 90}) and spoil("air", "stations", value={}), "T7 αέρας: το «ή χειρότερη» δεν στέκει σε έναν σταθμό")
for d in (None, {**CAL["air"]["dust"], "days": 9}, {**CAL["air"]["dust"], "over_45_pct": 1, "other_days_over_45_pct": 2}):
    check(not R.dust_proven({**CAL["air"], "dust": d}), f"T7 σκόνη χωρίς απόδειξη στους σταθμούς: {d}")
check(R.dust_proven(CAL["air"]), "T7 ο Θερμαϊκός έχασε τη φράση για τη σκόνη")
check(spoil("wave", "forecasts_24h", value=None) and spoil("wave", "forecasts_24h", "n", value=29) and spoil("wave", "forecasts_24h", "held", value=44), "T7 κύμα χωρίς αρκετές δικές μας προγνώσεις")

# ── T8 ── φανταστική περιοχή: άλλα λόγια, άλλοι αριθμοί, χωρίς σταθμό δρόμου
AWAY = {"name": "Δοκιμαστικός", "gen": "του Δοκιμαστικού", "acc": "τον Δοκιμαστικό"}
P8 = {"sea": {**AWAY, "near": "στον όρμο Χ"}, "weather": {**AWAY, "at": "στο Ψ", "of": "του σταθμού Ψ"}, "air": {**AWAY, "stations": {}},
      "wave": {**AWAY, "at": "ανοιχτά του Ω", "note": "Ως το ακρωτήρι Ω."}}
C8 = {"weather": {**CAL["weather"], "cell": [37.0, 25.0], "wind": {**CAL["weather"]["wind"], "fit_q80": [0.0, 1.0]}}, "air": {"stations": {}}, "wave": {"windows": {"p90_m": 3.0}}}
away = [keep(sea(13.5, 11.4, place=P8))] + [keep(forecast(t, NOW - H(5), place=P8, cal=C8, cell=(37.0, 25.0), wave=1.3, pm10=50.0)) for t in ("weather", "air", "wave")]
OURS = re.compile(r"Θερμαϊκ|Θεσσαλονίκ|Νέα Παραλία|αεροδρ|Αγία|Έμβολο|Κατερίν|κόλπο|ΔΑΟΚ")
for r in away:
    text = " ".join(str(r.get(k) or "") for k in ("sentence", "note", "evidence", "reason"))
    check(not r["silent"] and not OURS.search(text), f"T8 {r['topic']}: {OURS.search(text)} στο «{text[:110]}»")
check(away[1]["sentence"].startswith("Άνεμος έως 2 μποφόρ, χωρίς βροχή, στο Ψ"), f"T8 η διόρθωση του Θερμαϊκού μπήκε σε άλλη περιοχή: {away[1]['sentence']}")
check("ψηλό" not in away[3]["sentence"], f"T8 «ψηλό» με το όριο του Θερμαϊκού: {away[3]['sentence']}")
check(away[2]["note"] == "Μοντέλο για κελί 10 km.", f"T8 σταθμός δρόμου που δεν υπάρχει: {away[2]['note']}")
check(forecast("weather", NOW - H(5), place=P8, cal=C8)["silent"], "T8 κελί του Θερμαϊκού με τη διόρθωση άλλης περιοχής")
tree = ast.parse((HERE / "rules.py").read_text(encoding="utf-8"))
docs = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef)) and n.body and isinstance(n.body[0], ast.Expr)}
lits = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs]
check(len(lits) > 100 and not [x for x in lits if OURS.search(x)], f"T8 τόπος γραμμένος μέσα στους κανόνες: {[x[:60] for x in lits if OURS.search(x)][:3]}")

NEVER = re.compile(r"ασφαλ|κατάλληλ|ακίνδυν|μολυσμέν|ρύπανση|προβλέπουμε|καθαρ[όά] νερ|υγε[ίι]α|LIVE", re.I)
for r in said:
    text = " ".join(str(r.get(k) or "") for k in ("sentence", "note", "evidence", "reason"))
    m = NEVER.search(text)
    check(m is None, f"T6 {r['topic']}: απαγορευμένη λέξη «{m and m[0]}» — {text[:90]}")
    check("κολύμβ" not in text.replace("Δεν αφορά κολύμβηση.", ""), f"T6 {r['topic']}: μιλά για κολύμβηση")
    if not r["silent"]:
        check(r["evidence"] and r["base_time"] and len(r["sentence"]) <= 150 and "  " not in r["sentence"], f"T6 {r['topic']}: πρόταση {len(r['sentence'])} χαρακτήρων ή χωρίς τεκμήριο")
        # Η ουσία (D-67) είναι ΑΡΧΗ της πρότασης, ποτέ δεύτερο κείμενο: ό,τι γράφεται μεγάλο δεν λέει κάτι που δεν λέει η πρόταση.
        check(r["sentence"].startswith(r["lead"]) and len(r["lead"]) <= 60 and not r["lead"].endswith((",", ":", " ")), f"T6 {r['topic']}: ουσία «{r['lead']}»")
        check(bool(r["lead"]) or r["verdict"] == "unknown", f"T6 {r['topic']}: πρόταση χωρίς ουσία")
        check(not re.search(r"\d\.\d", text), f"T6 {r['topic']}: τελεία αντί για κόμμα — {text[:90]}")
        check(not re.search(r"\d (°C|m|km|μποφόρ)\b", text), f"T6 {r['topic']}: η μονάδα μπορεί να κοπεί σε άλλη γραμμή — {text[:90]}")

print(f"conclusions/rules: {ok} ✓ · {fail} ✗")
raise SystemExit(1 if fail else 0)
