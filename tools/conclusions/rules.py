#!/usr/bin/env python3
"""
ΟΙ ΠΕΝΤΕ ΚΑΝΟΝΕΣ ΤΩΝ ΣΥΜΠΕΡΑΣΜΑΤΩΝ (D-62) — αριθμοί μέσα, πρόταση έξω. Μόνο stdlib, κανένα αρχείο, κανένα δίκτυο.

ΤΟ ΙΔΙΟ ΑΡΧΕΙΟ τρέχει κάθε μέρα (`build.py`) και στη δοκιμή στο ιστορικό (`backtest.py`): ό,τι δοκιμάστηκε είναι ό,τι
δημοσιεύεται. Καμία πρόταση δεν γράφεται από γλωσσικό μοντέλο.

ΤΙ ΕΠΙΣΤΡΕΦΕΙ ΚΑΘΕ ΚΑΝΟΝΑΣ
  λεξικό με `sentence` (η πρόταση), `lead` (η ουσία της, με την οποία η πρόταση ΑΡΧΙΖΕΙ: το site τη γράφει μεγάλη), `note` (τι ΔΕΝ λέει), `evidence` (με τι κρίθηκε), `base_time`, `valid_until`, `values`,
  ή `silent=True` με `reason`. Σιωπή δεν είναι σφάλμα: είναι η σωστή απάντηση όταν λείπουν φρέσκα στοιχεία.

ΔΥΟ ΑΡΧΕΣ (D-60)
  • Κρίση μόνο με σύγκριση: ιστορικό του ίδιου προϊόντος στο ίδιο σημείο, ή δημόσια κλίμακα (Beaufort, European AQI).
  • Καμία δήλωση για κολύμβηση ή υγεία, και το μοντέλο δεν λέγεται μέτρηση.

ΛΗΞΗ: από την ώρα του RUN του μοντέλου, όχι από τη λήψη. Αν η πηγή παγώσει, μια φρέσκια λήψη παλιού run λήγει μόνη της.

ΚΑΜΙΑ ΠΕΡΙΟΧΗ ΔΕΝ ΕΙΝΑΙ ΓΡΑΜΜΕΝΗ ΕΔΩ (D-64). Κάθε κανόνας παίρνει δύο λεξικά: `place`, τα λόγια της περιοχής από το `config/regions/<slug>.json`,
και `cal`, τους αριθμούς από τη ΔΙΚΗ ΤΗΣ δοκιμή στο ιστορικό. Θέμα που δεν δοκιμάστηκε εκεί, ή δεν πέρασε, σωπαίνει (`unproven`).
"""
from __future__ import annotations

import datetime as dt
import math
from zoneinfo import ZoneInfo

UTC = dt.timezone.utc
TZ = ZoneInfo("Europe/Athens")

# ── ΣΤΑΘΕΡΕΣ, ίδιες σε κάθε περιοχή. Ό,τι βγαίνει από το ιστορικό ενός τόπου ΔΕΝ γράφεται εδώ: έρχεται από το `cal`. ──────────
WINDOW_H = 48                                 # στόχος παραθύρου πρόγνωσης· τελειώνει στα κοντινότερα τοπικά μεσάνυχτα
EXPIRY_H = {"weather": 42, "wave": 60, "air": 60}   # ώρες από το run του μοντέλου
SAME_CELL_DEG = 0.02                          # τόσο μπορεί να απέχει το κελί της πρόγνωσης από το κελί της δοκιμής
WIND_OPEN_ENDED = 8                           # από εδώ και πάνω η δοκιμή έχει λίγες περιπτώσεις: «ή περισσότερο»
WIND_DIR_FROM = 6                             # η διεύθυνση λέγεται μόνο από τόσα μποφόρ και πάνω
RAIN_MM = (0.2, 1.0, 5.0)                     # όρια διημέρου: χωρίς / ίσως λίγη / πιθανή / βροχή
WAVE_MARGIN_M = 0.15                          # πάνω από την πρόγνωση, πριν στρογγυλέψει στο επόμενο μισό μέτρο
DUST_UGM3, DUST_SHARE = 10.0, 0.40            # σκόνη: ημερήσιος μέσος και μερίδιο στα PM10 του ίδιου μοντέλου
SEA_WINDOW_D, SEA_HALF_D, SEA_MIN_YEARS = 7, 3, 8
SEA_MAX_AGE_D = 5                             # ημέρες από την τελευταία ΚΑΘΑΡΗ λήψη· μετά, σιωπή
SEA_LOW, SEA_HIGH = 0.10, 0.90

# ── ΠΟΤΕ ΜΙΛΑ ΕΝΑ ΘΕΜΑ ΣΕ ΜΙΑ ΠΕΡΙΟΧΗ (`unproven`). Τα όρια γράφτηκαν πριν τρέξει η δοκιμή της δεύτερης περιοχής. ──────────────
PROOF_HELD = 90                               # %: το «έως» και το «ή χειρότερη» κρατούν τουλάχιστον εννιά στις δέκα
PROOF_DRY, PROOF_WET, PROOF_RAIN_N = 10, 80, 20   # %: πόσο συχνά έβρεξε στο «χωρίς βροχή» (το πολύ) και στο «με βροχή» (τουλάχιστον)
PROOF_WAVES = 30                              # τόσες δικές μας παλιές προγνώσεις κύματος
PROOF_DUST_D = 10                             # τόσες ημέρες σκόνης, με ψηλότερα σωματίδια στους σταθμούς από τις υπόλοιπες ημέρες
PROOF_SEA_D, PROOF_SEA_OPPOSITE = 1000, 0.01  # ημέρες σύγκρισης, και πόσες από αυτές τα δύο προϊόντα έδειξαν αντίθετη πλευρά

# European Air Quality Index, ζώνες 2024: ETC HE Report 2024/17, πίνακας 5.2 (doi.org/10.5281/zenodo.15781195), ωριαίες τιμές
EAQI = {"pm2_5": (5, 15, 50, 90, 140), "pm10": (15, 45, 120, 195, 270), "no2": (10, 25, 60, 100, 150),
        "o3": (60, 100, 120, 160, 180), "so2": (20, 40, 125, 190, 275)}
# Τα πέντε πρώτα ονόματα είναι του ΕΟΠ στα ελληνικά· το έκτο («extremely poor») είναι δική μας μετάφραση.
EAQI_EL = ("καλή", "αρκετά καλή", "μέτρια", "κακή", "πολύ κακή", "εξαιρετικά κακή")
POLLUTANT_EL = {"pm2_5": "λεπτά σωματίδια (PM2,5)", "pm10": "σωματίδια (PM10)", "no2": "διοξείδιο του αζώτου (NO₂)",
                "o3": "όζον (O₃)", "so2": "διοξείδιο του θείου (SO₂)"}

BEAUFORT_MS = (0.3, 1.6, 3.4, 5.5, 8.0, 10.8, 13.9, 17.2, 20.8, 24.5, 28.5, 32.7)   # κλίμακα WMO, m/s
WINDS_EL = ("βόρειος", "βορειοανατολικός", "ανατολικός", "νοτιοανατολικός", "νότιος", "νοτιοδυτικός", "δυτικός", "βορειοδυτικός")
DAYS_EL = ("τη Δευτέρα", "την Τρίτη", "την Τετάρτη", "την Πέμπτη", "την Παρασκευή", "το Σάββατο", "την Κυριακή")


# ── ΚΟΙΝΑ ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def parse(t: str) -> dt.datetime:
    """ISO με «Z» ή offset → UTC. Χωρίς ζώνη ώρας ΔΕΝ μαντεύουμε."""
    d = dt.datetime.fromisoformat(t.replace("Z", "+00:00"))
    if d.tzinfo is None:
        raise ValueError(f"χρόνος χωρίς ζώνη ώρας: {t}")
    return d.astimezone(UTC)


def iso(d: dt.datetime) -> str:
    return d.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def num(v: float, digits: int = 1) -> str:
    """Ελληνικό δεκαδικό κόμμα, χωρίς περιττό «,0»."""
    s = f"{v:.{digits}f}"
    return (s.rstrip("0").rstrip(".") if "." in s else s).replace(".", ",").replace("-", "−")


NB = "\u00a0"                                 # αριθμός και μονάδα μένουν στην ίδια γραμμή


def deg(v: float) -> str:
    """Θερμοκρασία με ένα δεκαδικό πάντα: «15,0» δίπλα στο «13,6»."""
    return f"{v:.1f}".replace(".", ",").replace("-", "−")


def window_end(now: dt.datetime) -> dt.datetime:
    """Τα τοπικά μεσάνυχτα που πέφτουν πιο κοντά στις +48 ώρες: το παράθυρο κρατά 36 έως 60 ώρες."""
    target = (now + dt.timedelta(hours=WINDOW_H)).astimezone(TZ)
    day = target.date() + dt.timedelta(days=1 if target.hour >= 12 else 0)
    return dt.datetime.combine(day, dt.time(0), TZ).astimezone(UTC)


def until_phrase(end: dt.datetime) -> str:
    """«ως και την Πέμπτη 24/12»: η τελευταία ολόκληρη ημέρα πριν από το τέλος του παραθύρου."""
    d = (end - dt.timedelta(minutes=1)).astimezone(TZ).date()
    return f"ως και {DAYS_EL[d.weekday()]}{NB}{d.day}/{d.month}"


def silent(topic: str, reason: str, base: dt.datetime | None = None) -> dict:
    return {"topic": topic, "silent": True, "reason": reason, "base_time": iso(base) if base else None, "valid_until": None}


def quantile(xs: list[float], q: float) -> float:
    """Γραμμική παρεμβολή, ίδια με το default του numpy."""
    s = sorted(xs)
    i = (len(s) - 1) * q
    lo = math.floor(i)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (i - lo)


def in_window(times: list[dt.datetime], now: dt.datetime, end: dt.datetime) -> list[int]:
    start = now.replace(minute=0, second=0, microsecond=0)
    return [i for i, t in enumerate(times) if start <= t < end]


def _at_least(part: int, whole: int, percent: int) -> bool:
    """Με τα πλήθη, ποτέ με το στρογγυλεμένο ποσοστό: 652 στα 725 γράφεται 90 %, και είναι κάτω από εννιά στις δέκα."""
    return whole > 0 and 100 * part >= percent * whole


def wind_proven(cal: dict) -> bool:
    w, same = cal["wind"], cal["wind"]["always_same"]
    better = w["held"] > same["held"] or w["spare_bft"] < same["spare_bft"]                  # αλλιώς αρκεί μια πρόταση που δεν αλλάζει ποτέ
    return _at_least(w["held"], w["test"], PROOF_HELD) and better


def rain_proven(cal: dict) -> bool:
    dry, wet = (cal["rain"]["same"]["by_class"].get(k) or {"n": 0, "rained": 0} for k in ("0", "3"))
    return (min(dry["n"], wet["n"]) >= PROOF_RAIN_N and 100 * dry["rained"] <= PROOF_DRY * dry["n"]
            and _at_least(wet["rained"], wet["n"], PROOF_WET))


PARTS = {"wind": wind_proven, "rain": rain_proven}      # τα δύο μισά του καιρού: το καθένα μιλά μόνο με τη δική του δοκιμή


def unproven(topic: str, cal: dict | None) -> str | None:
    """
    Γιατί ένα θέμα, ή ένα μισό του καιρού (`PARTS`), ΔΕΝ μιλά σε μια περιοχή, ή None αν μιλά. `cal`: το κομμάτι του θέματος από το
    `conclusions_backtest.json` της. Τα όστρακα δεν δοκιμάζονται: μεταφέρουν επίσημη πράξη, δεν κρίνουν.
    """
    if topic == "shellfish":
        return None
    if not cal:
        return "δεν έχει δοκιμαστεί ακόμη σε αυτή την περιοχή"
    if topic in ("sea", "wave") and not (cal.get("place") or {}).get("ok"):
        return "το κοντινότερο σημείο του προϊόντος δεν είναι στο ίδιο νερό, ή είναι μακριά"
    failed = "ο κανόνας δεν πέρασε τη δοκιμή σε αυτή την περιοχή"
    if topic == "sea":
        return None if cal["compared"] >= PROOF_SEA_D and cal["opposite"] <= PROOF_SEA_OPPOSITE * cal["compared"] else failed
    if topic == "weather" or topic in PARTS:
        return None if any(PARTS[p](cal) for p in ([topic] if topic in PARTS else PARTS)) else failed
    if topic == "air":
        st = cal["stations"].values()
        return None if st and all(_at_least(s["same_or_worse"], s["n"], PROOF_HELD) for s in st) else failed
    f = cal.get("forecasts_24h")
    if not f or f["n"] < PROOF_WAVES:
        return "δεν έχουμε ακόμη αρκετές παλιές προγνώσεις για να τη δοκιμάσουμε εδώ"
    return None if _at_least(f["held"], f["n"], PROOF_HELD) else failed


def _expiry(topic: str, base: dt.datetime, end: dt.datetime) -> dt.datetime:
    return min(base + dt.timedelta(hours=EXPIRY_H[topic]), end)


def _covered(ok: list[int], now: dt.datetime, end: dt.datetime) -> bool:
    """Ωριαίες τιμές για το 95 % του παραθύρου: με λιγότερες το «έως» δεν θα κάλυπτε τις ώρες που λείπουν."""
    return len(ok) >= 0.95 * (end - now).total_seconds() / 3600 - 1


def all_unproven(tested: dict) -> dict[str, str | None]:
    """Για κάθε θέμα που δοκιμάστηκε, και για τα μισά του καιρού: γιατί σωπαίνει, ή None. Το γράφει το backtest.py, το διαβάζει το site."""
    out = {}
    for t in ("sea", "weather", "air", "wave"):
        if t in tested:
            out[t] = unproven(t, tested[t])
            out.update({p: unproven(p, tested[t]) for p in PARTS} if t == "weather" else {})
    return out


# ── 1. ΘΑΛΑΣΣΑ ──────────────────────────────────────────────────────────────────────────────────────────────────────────────

def _back(d: dt.date, years: int) -> dt.date:
    try:
        return d.replace(year=d.year - years)
    except ValueError:                        # 29 Φεβρουαρίου
        return d.replace(year=d.year - years, day=28)


def _mean(series: dict[dt.date, float], last: dt.date, days: int) -> float | None:
    v = [series[d] for d in (last - dt.timedelta(days=k) for k in range(days)) if d in series]
    return sum(v) / len(v) if v else None


def sea_compare(series: dict[dt.date, float], last: dt.date, half: int, first_year: int) -> dict | None:
    """Μέσος των 7 ημερών ως `last`, έναντι του ίδιου παραθύρου (±half ημέρες) σε κάθε προηγούμενο έτος."""
    now = _mean(series, last, SEA_WINDOW_D)
    if now is None:
        return None
    past = []
    for k in range(1, last.year - first_year + 1):
        v = _mean(series, _back(last, k) + dt.timedelta(days=half), SEA_WINDOW_D + 2 * half)
        if v is not None:
            past.append(v)
    if len(past) < SEA_MIN_YEARS:
        return None
    lo, hi = quantile(past, SEA_LOW), quantile(past, SEA_HIGH)
    return {"value": now, "usual": quantile(past, 0.5), "low": lo, "high": hi, "years": len(past),
            "side": -1 if now < lo else 1 if now > hi else 0}


def sea_verdict(l4: dict[dt.date, float], l3: dict[dt.date, float], last: dt.date, first_year: int = 2008) -> dict:
    """
    Δύο προϊόντα του ίδιου δορυφορικού συστήματος: L4 (χωρίς κενά) στο pixel του σημείου, L3S (μόνο καθαρές λήψεις) ως 5 km.
    «Ασυνήθιστα» ΜΟΝΟ όταν βγαίνουν και τα δύο από το 10–90 % στην ίδια πλευρά. Χωρίς καθαρή λήψη 5 ημερών: σιωπή, γιατί μετά
    από τόσα σύννεφα το L4 συμφωνεί με την επόμενη καθαρή λήψη πολύ σπανιότερα (`after_cloudy_gap` στο backtest).
    """
    clear = max((d for d in l3 if d <= last), default=None)
    if clear is None or (last - clear).days > SEA_MAX_AGE_D:
        return {"verdict": "silent", "last_clear": clear}
    a, b = sea_compare(l4, last, 0, first_year), sea_compare(l3, last, SEA_HALF_D, first_year)
    if a is None or b is None:
        return {"verdict": "silent", "last_clear": clear}
    if a["side"] == b["side"] != 0:
        v = "cold" if a["side"] < 0 else "warm"
    elif a["side"] == b["side"] == 0:
        v = "usual"
    else:
        v = "unclear"
    return {"verdict": v, "last_clear": clear, "l4": a, "l3": b}


def sea_since(l4: dict[dt.date, float], l3: dict[dt.date, float], last: dt.date, verdict: str) -> dt.date:
    """Η πρώτη από τις συνεχόμενες ημέρες ως `last` με την ίδια κρίση — για το «Τι άλλαξε» της αρχικής."""
    d = last
    while sea_verdict(l4, l3, d - dt.timedelta(days=1))["verdict"] == verdict:
        d -= dt.timedelta(days=1)
    return d


def sea(now: dt.datetime, l4: dict[dt.date, float], l3: dict[dt.date, float], place: dict) -> dict:
    today = now.astimezone(UTC).date()
    last = max((d for d in l4 if d < today), default=None)
    if last is None or (today - last).days > SEA_MAX_AGE_D:
        return silent("sea", "δεν έχουν έρθει νέες δορυφορικές θερμοκρασίες", _noon(last))
    r = sea_verdict(l4, l3, last)
    if r["verdict"] == "silent":
        c = r["last_clear"]
        return silent("sea", f"καμία καθαρή δορυφορική λήψη από τις {c.day}/{c.month}, τα σύννεφα κρύβουν τη θάλασσα" if c
                      else "καμία καθαρή δορυφορική λήψη", _noon(last))
    a, b = r["l4"], r["l3"]
    gaps = sorted({num(abs(x["value"] - x["usual"])) for x in (a, b)}, key=lambda s: float(s.replace(",", ".")))
    gap = " έως ".join(gaps)
    lead, rest = {
        "cold": ("Ασυνήθιστα κρύα", f"για την εποχή: {gap}{NB}°C κάτω από τα συνηθισμένα."),
        "warm": ("Ασυνήθιστα ζεστή", f"για την εποχή: {gap}{NB}°C πάνω από τα συνηθισμένα."),
        "usual": ("Κοντά στα συνηθισμένα", "για την εποχή."),
        "unclear": ("Χωρίς καθαρή απόκλιση", "από τα συνηθισμένα για την εποχή."),
    }[r["verdict"]]
    first = last - dt.timedelta(days=SEA_WINDOW_D - 1)
    span = f"{first.day}–{last.day}/{last.month}" if first.month == last.month else f"{first.day}/{first.month}–{last.day}/{last.month}"
    fresh = min(last, r["last_clear"])
    return {
        "topic": "sea", "silent": False, "verdict": r["verdict"], "lead": lead, "sentence": f"{lead} {rest}",
        "note": "",
        "evidence": f"Επιφάνεια {place['near']}, {span}, έναντι των ίδιων ημερών από το 2008. Χάρτης χωρίς κενά: "
                    f"{deg(a['value'])}{NB}°C, συνήθως {deg(a['usual'])}. Μόνο καθαρές λήψεις: {deg(b['value'])}{NB}°C, συνήθως {deg(b['usual'])}.",
        "base_time": iso(_noon(last)),
        "valid_until": iso(dt.datetime.combine(fresh + dt.timedelta(days=SEA_MAX_AGE_D + 1), dt.time(0), UTC)),
        "values": {"last_day": last.isoformat(), "last_clear_day": r["last_clear"].isoformat(),
                   **{f"{n}_{k}": round(x[k], 2) for n, x in (("l4", a), ("l3", b)) for k in ("value", "usual", "low", "high")},
                   "l4_years": a["years"], "l3_years": b["years"],
                   "since": sea_since(l4, l3, last, r["verdict"]).isoformat() if r["verdict"] in ("cold", "warm") else None},
    }


def _noon(d: dt.date | None) -> dt.datetime | None:
    return dt.datetime.combine(d, dt.time(12), UTC) if d else None


# ── 2. ΑΝΕΜΟΣ ΚΑΙ ΒΡΟΧΗ ─────────────────────────────────────────────────────────────────────────────────────────────────────

def beaufort(ms: float) -> int:
    return sum(1 for x in BEAUFORT_MS if round(ms, 1) >= x)


def wind_upper(max_forecast_ms: float, q80) -> int:
    """Το «έως»: μέγιστος άνεμος οργάνου = a + b · μέγιστο πρόγνωσης (m/s), με το (a, b) που κράτησε στο 80 % του έτους βαθμονόμησης."""
    a, b = q80
    return beaufort(a + b * max_forecast_ms)


def compass(deg: float) -> str:
    return WINDS_EL[round((deg % 360) / 45) % 8]


def rain_class(mm: float) -> int:
    return sum(1 for x in RAIN_MM if mm >= x)


RAIN_EL = ("χωρίς βροχή", "ίσως λίγη βροχή", "πιθανή βροχή", "με βροχή")


def weather(now: dt.datetime, run: dt.datetime, times: list[dt.datetime], speed: list, direction: list, rain: list,
            cell: tuple[float, float], place: dict, cal: dict) -> dict:
    if max(abs(a - b) for a, b in zip(cell, cal["cell"])) > SAME_CELL_DEG:
        return silent("weather", "η πηγή άλλαξε κελί πλέγματος και η βαθμονόμηση δεν ισχύει πια", run)
    end = window_end(now)
    until = _expiry("weather", run, end)
    if until <= now:
        return silent("weather", "η πρόγνωση που έχουμε είναι παλιά", run)
    ok = [i for i in in_window(times, now, end) if None not in (speed[i], direction[i], rain[i])]
    if not _covered(ok, now, end):
        return silent("weather", "η πρόγνωση δεν καλύπτει τις επόμενες ημέρες", run)
    top = max(ok, key=lambda i: speed[i])
    mm = math.fsum(rain[i] for i in ok)
    b, r = wind_upper(speed[top], cal["wind"]["fit_q80"]), rain_class(mm)
    who = f"{compass(direction[top])} άνεμος" if b >= WIND_DIR_FROM else "άνεμος"
    upto = f"{WIND_OPEN_ENDED}{NB}μποφόρ ή περισσότερο" if b >= WIND_OPEN_ENDED else f"έως {b}{NB}μποφόρ"
    says = {p: unproven(p, cal) is None for p in PARTS}
    parts = [text for part, text in (("wind", f"{who} {upto}"), ("rain", RAIN_EL[r])) if says[part]]
    lead = ", ".join(parts)
    lead = lead[0].upper() + lead[1:]
    s = f"{lead}{',' if len(parts) > 1 else ''} {place['at']}, {until_phrase(end)}."
    why = ["Πρόγνωση ICON-EU.",
           f"Ο άνεμος διορθώνεται με τις μετρήσεις {place['of']}." if says["wind"] else "Για τον άνεμο δεν κρίνουμε: ο κανόνας του δεν πέρασε εδώ τη δοκιμή.",
           "" if says["rain"] else "Για τη βροχή δεν κρίνουμε: ο κανόνας της δεν πέρασε εδώ τη δοκιμή."]
    return {
        "topic": "weather", "silent": False, "lead": lead, "sentence": s,
        "verdict": "-".join([f"{min(b, WIND_OPEN_ENDED)}bft"] * says["wind"] + [f"rain{r}"] * says["rain"]),
        "note": "Στην ανοιχτή θάλασσα ο άνεμος μπορεί να είναι ισχυρότερος." if says["wind"] else "",
        "evidence": " ".join(filter(None, why)),
        "base_time": iso(run), "valid_until": iso(until),
        # Ό,τι δεν πέρασε τη δοκιμή του δεν αφήνει αριθμό πίσω του: το None λέει στη σελίδα να μη σχεδιάσει ούτε το γράφημά του.
        "values": {"window_end": iso(end), "max_forecast_ms": round(speed[top], 1), "at": iso(times[top]), "direction_deg": round(direction[top]),
                   "beaufort_upto": b if says["wind"] else None, "rain_mm": round(mm, 1) if says["rain"] else None, "hours": len(ok)},
    }


# ── 3. ΑΕΡΑΣ ────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def eaqi_index(pollutant: str, v: float) -> float:
    """Συνεχής θέση στην κλίμακα: 0–1 η πρώτη ζώνη, 1–2 η δεύτερη … ως 6. Για να διαλέγεται ο κύριος ρύπος μέσα στην ίδια ζώνη."""
    edges = (0.0, *EAQI[pollutant], EAQI[pollutant][-1] * 2.0)
    for k in range(6):
        if v <= edges[k + 1]:
            return k + (max(v, 0.0) - edges[k]) / (edges[k + 1] - edges[k])
    return 6.0


def eaqi_band(pollutant: str, v: float) -> int:
    """0 = καλή … 5 = εξαιρετικά κακή. Το άνω όριο κάθε ζώνης ανήκει στη ζώνη (0–5, 6–15 …)."""
    return sum(1 for x in EAQI[pollutant] if v > x)


def air_worst(series: dict[str, list], idx: list[int]) -> tuple[int, str]:
    """(χειρότερη ζώνη, κύριος ρύπος) στις ώρες `idx`. Ο δείκτης της ώρας είναι ο χειρότερος ρύπος της, όπως στον ΕΟΠ."""
    peak = {p: max(series[p][i] for i in idx if series[p][i] is not None) for p in EAQI}
    main = max(peak, key=lambda p: eaqi_index(p, peak[p]))
    return eaqi_band(main, peak[main]), main


def dust_day(dust: list, pm10: list, times: list[dt.datetime], idx: list[int]) -> bool:
    """Σκόνη από την έρημο: κάποια ημέρα (UTC) του παραθύρου με μέσο ≥ 10 µg/m³ και μερίδιο ≥ 40 % στα PM10."""
    by: dict[dt.date, list[int]] = {}
    for i in idx:
        by.setdefault(times[i].date(), []).append(i)
    for ii in by.values():
        if len(ii) < 12:
            continue
        d, p = (math.fsum(x[i] for i in ii) / len(ii) for x in (dust, pm10))
        if d >= DUST_UGM3 and p > 0 and d / p >= DUST_SHARE:
            return True
    return False


def dust_proven(cal: dict) -> bool:
    """Η σκόνη λέγεται μόνο όπου φάνηκε και στα όργανα: τις ημέρες που την έδειχνε το μοντέλο, τα σωματίδια στους σταθμούς ήταν ψηλότερα."""
    d = cal.get("dust")
    return bool(d) and d["days"] >= PROOF_DUST_D and d["over_45_pct"] > d["other_days_over_45_pct"]


def street_note(place: dict, cal: dict, main: str) -> str:
    """Πόσο συχνά βγήκε χειρότερα στον σταθμό κυκλοφορίας της περιοχής. Χωρίς τέτοιο σταθμό, τίποτα."""
    if "street" not in place:
        return ""
    st = cal["stations"][place["street"]["id"]]
    by = st["main_is_no2_when_model_says_pct"].values()
    no2 = sum(x["n"] * x["pct"] for x in by) > 50 * sum(x["n"] for x in by)
    return (f" Σε κεντρικό δρόμο (σταθμός {place['street']['of']}) βγήκε χειρότερα σε {round(st['worse_pct'] / 10)} στα 10 διήμερα"
            + (", συνήθως από διοξείδιο του αζώτου (NO₂)." if no2 and main != "no2" else "."))


def air(now: dt.datetime, base: dt.datetime, times: list[dt.datetime], series: dict[str, list], place: dict, cal: dict) -> dict:
    """
    Η ζώνη του μοντέλου είναι ΚΑΤΩ ΟΡΙΟ της ρύπανσης: οι σταθμοί βγαίνουν ίδιοι ή χειρότεροι σχεδόν πάντα, καλύτεροι σπάνια. Γι'
    αυτό «μέτρια ή χειρότερη», ποτέ σκέτο «μέτρια». (Όχι «τουλάχιστον μέτρια»: στα ελληνικά διαβάζεται «μέτρια ή καλύτερη».)
    """
    end = window_end(now)
    idx = in_window(times, now, end)
    need = (*EAQI, "dust")
    if any(p not in series for p in need):
        return silent("air", "λείπουν ρύποι από την πρόγνωση", base)
    until = _expiry("air", base, end)
    if until <= now:
        return silent("air", "η πρόγνωση που έχουμε είναι παλιά", base)
    ok = [i for i in idx if all(series[p][i] is not None for p in need)]
    if not _covered(ok, now, end):
        return silent("air", "η πρόγνωση δεν καλύπτει τις επόμενες ημέρες", base)
    band, main = air_worst(series, ok)
    dusty = dust_proven(cal) and dust_day(series["dust"], series["pm10"], times, ok)
    word = f"«{EAQI_EL[band][0].upper()}{EAQI_EL[band][1:]}» ποιότητα"
    # Οι δύο πρώτες βαθμίδες βγαίνουν από μοντέλο που δείχνει συνήθως καθαρότερο αέρα από τους σταθμούς: το «κατά το μοντέλο» μένει στην ουσία.
    lead = word if band >= 5 else f"{word} ή χειρότερη" if band >= 2 else f"{word} κατά το μοντέλο"
    s = f"{lead} στη χειρότερη ώρα, κυρίως από {POLLUTANT_EL[main]}" if band >= 2 else f"{lead}, ακόμη και στη χειρότερη ώρα"
    s += ", και το μοντέλο δείχνει σκόνη από την έρημο" if dusty else ""
    return {
        "topic": "air", "silent": False, "verdict": f"band{band}" + ("-dust" if dusty else ""), "lead": lead, "sentence": f"{s}, {until_phrase(end)}.",
        "note": f"Μοντέλο για κελί 10{NB}km." + street_note(place, cal, main),
        "evidence": "Πρόγνωση CAMS, με τις βαθμίδες του European Air Quality Index.",
        "base_time": iso(base), "valid_until": iso(until),
        "values": {"window_end": iso(end), "band": band, "main": main, "hours": len(ok),
                   "peak": {p: round(max(series[p][i] for i in ok), 1) for p in need}},
    }


# ── 4. ΚΥΜΑ ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def wave_upper(max_forecast_m: float) -> float:
    """Το «έως»: το επόμενο μισό μέτρο πάνω από την πρόγνωση και το περιθώριο που κράτησε στις δικές μας προγνώσεις."""
    return math.ceil((max_forecast_m + WAVE_MARGIN_M) * 2 - 1e-9) / 2


def wave(now: dt.datetime, base: dt.datetime, times: list[dt.datetime], highest: list, place: dict, cal: dict) -> dict:
    """`highest`: ανά ώρα, η ψηλότερη τιμή στα κελιά της περιοχής που ονομάζει η πρόταση (`wave.area`), ποτέ πέρα από αυτήν (D-44)."""
    end = window_end(now)
    until = _expiry("wave", base, end)
    if until <= now:
        return silent("wave", "η πρόγνωση που έχουμε είναι παλιά", base)
    ok = [i for i in in_window(times, now, end) if highest[i] is not None]
    if not _covered(ok, now, end):
        return silent("wave", "η πρόγνωση δεν καλύπτει τις επόμενες ημέρες", base)
    top = max(highest[i] for i in ok)
    up = wave_upper(top)
    high = top >= cal["windows"]["p90_m"]     # το ξεπερνά ένα διήμερο στα δέκα στο αρχείο του ίδιου μοντέλου
    lead = f"Κύμα έως {num(up)}{NB}m"
    s = f"{lead} {place['at']}, {until_phrase(end)}."
    if high:
        s += f" Είναι ψηλό για {place['acc']}."
    return {
        "topic": "wave", "silent": False, "verdict": f"upto{up}" + ("-high" if high else ""), "lead": lead, "sentence": s,
        "note": place["note"],
        "evidence": "Πρόγνωση ΕΛΚΕΘΕ μέσω Copernicus, το ψηλότερο σημείο της περιοχής.",
        "base_time": iso(base), "valid_until": iso(until),
        "values": {"window_end": iso(end), "max_forecast_m": round(top, 2), "upto_m": up, "hours": len(ok)},
    }


# ── 5. ΟΣΤΡΑΚΑ ──────────────────────────────────────────────────────────────────────────────────────────────────────────────

def shellfish(zones: dict[str, dict], as_of: str, synced_at: str, place: dict) -> dict:
    """ΔΕΝ είναι δική μας κρίση: μεταφέρει την επίσημη πράξη. Η διατύπωση του «κανένας» είναι απόφαση owner (`index.astro`)."""
    if not zones:                             # κενό αρχείο δεν σημαίνει «κανένας περιορισμός»
        return silent("shellfish", "δεν βρέθηκαν οι ζώνες στις επίσημες αποφάσεις", parse(synced_at))
    on = sorted(z for z, v in zones.items() if v["status"] == "RESTRICTED")
    # Κάθε τιμή εκτός λεξιλογίου είναι «δεν ξέρω», ποτέ «κανένας περιορισμός».
    unknown = sorted(z for z, v in zones.items() if v["status"] not in ("RESTRICTED", "NO_MEASURE"))
    if on:
        lead = "Ενεργός περιορισμός διάθεσης"
        s = f"{lead}: {', '.join(on)}."
    elif len(unknown) < len(zones):
        lead = "Δεν εντοπίστηκε ενεργός περιορισμός"
        s = f"{lead} στις πιο πρόσφατες διαθέσιμες επίσημες αποφάσεις."
    else:
        lead, s = "", "Οι διαθέσιμες επίσημες αποφάσεις δεν δείχνουν το καθεστώς καμίας ζώνης."
    if unknown and len(unknown) < len(zones):
        s += f" Το καθεστώς δεν προσδιορίζεται για {len(unknown)} ζώνες." if len(unknown) > 3 else f" Το καθεστώς δεν προσδιορίζεται για: {', '.join(unknown)}."
    d = dt.date.fromisoformat(as_of)
    return {
        "topic": "shellfish", "silent": False, "verdict": "restricted" if on else "none" if len(unknown) < len(zones) else "unknown", "lead": lead, "sentence": s,
        "note": "Αφορά διάθεση οστράκων. Δεν αφορά κολύμβηση.",
        "evidence": f"Αποφάσεις της {place['authority']} στη Διαύγεια, η πιο πρόσφατη στις {d.day}/{d.month}/{d.year}.",
        "base_time": iso(parse(synced_at)), "valid_until": None,
        "values": {"restricted": on, "unknown": unknown, "zones": len(zones), "as_of": as_of},
    }
