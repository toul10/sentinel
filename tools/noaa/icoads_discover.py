#!/usr/bin/env python3
"""
ΦΑΣΗ 3 — ICOADS: υπάρχουν ΠΡΑΓΜΑΤΙΚΕΣ θαλάσσιες παρατηρήσεις μέσα στον Θερμαϊκό;

ΤΙ ΕΙΝΑΙ. Discovery με ΜΕΤΡΗΣΗ, όχι με υπόθεση. Ρωτά το τεκμηριωμένο NOAA Access Data Service
(`/access/services/data/v1`, dataset `global-marine` = οι επαναμορφοποιημένες παρατηρήσεις
ICOADS) μέσα στο κουτί που ορίζει το brief (40,0–40,8 N / 22,5–23,4 E) και γράφει
`data/derived/noaa_icoads_discovery.json`: πόσες παρατηρήσεις, πότε, από τι πλατφόρμα, πόσο
κοντά στο σημείο αναφοράς, και ποια είναι η ταξινόμησή τους.

ΔΥΟ ΠΑΓΙΔΕΣ ΠΟΥ ΜΕΤΡΗΘΗΚΑΝ 2026-09-16:

  • ΧΩΡΙΣ `units`, ΟΙ ΤΙΜΕΣ ΕΙΝΑΙ ΑΚΛΙΜΑΚΩΤΟΙ ΑΚΕΡΑΙΟΙ. Η ΙΔΙΑ παρατήρηση (πλοίο `9HJD9`,
    2024-07-11T00:00Z) δίνει `AIR_TEMP: 310` και με `format=json` ΚΑΙ με `format=csv`, αλλά
    `AIR_TEMP: 31.0` μόλις προστεθεί `units=metric` — σε **αμφότερες** τις μορφές. Το ίδιο σε
    SST (260 → 26,0 °C), πίεση (10165 → 1016,50 hPa) και άνεμο (31 → 3,1 m/s).
    **Η κλιμάκωση την ελέγχει το `units`, ΟΧΙ το `format`** — επαληθεύτηκε και στους τέσσερις
    συνδυασμούς (2026-09-16). Δεν εφαρμόζεται ΚΑΝΕΝΑΣ συντελεστής στο χέρι: ζητιέται από τη
    NOAA να κλιμακώσει η ίδια. Ένας μαντεμένος ×10 θα ήταν σωστός εδώ και λάθος στην πρώτη
    μεταβλητή που δεν τον ακολουθεί.

  • ΤΟ ΟΡΙΟ ΕΙΝΑΙ ΕΝΑΣ ΜΗΝΑΣ ΑΝΑ ΑΙΤΗΜΑ. Μεγαλύτερο εύρος → HTTP 400 με ρητό μήνυμα
    «Maximum number of month(s): 1». Γι' αυτό η σάρωση είναι ανά μήνα και δηλώνει ΠΟΣΟΥΣ μήνες
    κοίταξε — καμία σιωπηλή περικοπή.

ΟΙ ΣΥΝΤΕΤΑΓΜΕΝΕΣ ΕΙΝΑΙ ΣΤΡΟΓΓΥΛΕΜΕΝΕΣ ΣΕ 0,1°. Αυτό είναι ~11 km: μια παρατήρηση «στα 40,00 N»
είναι κάπου σε μια λωρίδα 11 km, όχι σε σημείο. Η απόσταση από τον μυχό υπολογίζεται και
αναφέρεται, αλλά ΔΕΝ γίνεται ποτέ «μέτρηση στο σημείο αναφοράς» — το brief το απαγορεύει ρητά
(«Never relocate an observation to the Sentinel reference point»).

ΧΡΗΣΗ:
  icoads_discover.py --months 2024-01:2026-09
  icoads_discover.py --years 1970,1990,2010,2024     # δειγματοληψία δεκαετιών
  icoads_discover.py --from DIR                       # χωρίς δίκτυο, από DIR/<YYYY-MM>.csv
Έξοδος 3: το service δεν απάντησε σε κανέναν μήνα — το artefact ΔΕΝ αγγίζεται.
"""
from __future__ import annotations

import argparse
import calendar
import csv
import io
import json
import sys
import urllib.error
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ghcnh as G  # noqa: E402

SERVICE = "https://www.ncei.noaa.gov/access/services/data/v1"
DATASET = "global-marine"
PRODUCT_PAGE = ("https://www.ncei.noaa.gov/products/"
                "international-comprehensive-ocean-atmosphere-data-set")
SERVICE_DOC = "https://www.ncei.noaa.gov/access/search/documentation/data-service/"
# Το κουτί του brief: «suggested initial discovery region 40.0–40.8 N, 22.5–23.4 E».
BBOX = (40.8, 22.5, 40.0, 23.4)  # north, west, south, east — η σειρά που θέλει το service
OUT = G.ROOT / "data" / "derived" / "noaa_icoads_discovery.json"
EMODNET_DISCOVERY = G.ROOT / "data" / "derived" / "emodnet_platform_discovery.json"
# Η ΕΠΙΣΗΜΗ αναφορά, αυτολεξεί από το «Cite as» των μεταδεδομένων ISO (gov.noaa.ncdc:C00606,
# ανακτήθηκε 2026-09-16). Το dataset ΔΕΝ έχει DOI — το πεδίο `doiLink` του Search Service δείχνει
# μόνο στη σελίδα μεταδεδομένων.
METADATA_ID = "gov.noaa.ncdc:C00606"
CITATION = ("NOAA National Centers for Environmental Information (2009): Global Marine Observations "
            "in 10-degree Bins derived from the International Comprehensive Ocean-Atmosphere Data "
            "Set (ICOADS). NOAA National Centers for Environmental Information. NCEI DSI 1173, "
            "NCEI DSI 1178. Accessed <fetched_at>.")
FORMAT_DOC = "https://www.ncei.noaa.gov/data/global-marine/doc/marinedoc.pdf"
# Η NCEI (C00606) ΔΕΝ δηλώνει άδεια: μόνο «Distribution liability» / «Use liability» και τρόπο αναφοράς.
# Διαφορετικό από το GHCNh (CC0-1.0) — δεν γράφονται μαζί. Περιορισμοί ανά DECK/SOURCE_ID δεν ελέγχθηκαν.
LICENCE = ("καμία δηλωμένη άδεια· η NCEI (C00606) δίνει μόνο αποποίηση ευθύνης και τρόπο αναφοράς· "
           "περιορισμοί ανά DECK/SOURCE_ID δεν ελέγχθηκαν")

# Οι μεταβλητές που το brief ονομάζει «genuinely useful surface marine variables».
FIELDS = ("SEA_SURF_TEMP", "AIR_TEMP", "DEW_PT_TEMP", "SEA_LVL_PRES", "WIND_SPEED",
          "WIND_DIR", "VISIBILITY", "WAVE_HGT", "WAVE_PERIOD", "SWELL_HGT", "RH")
# Σημαίες που ΔΕΝ πετιούνται: είναι ο μόνος τρόπος να ξεχωρίσει διπλότυπο από παρατήρηση.
FLAGS = ("DUP_STATUS", "DUP_CHK", "TRIM_FLAG", "NCDC_QC_FLAGS", "SOURCE_ID", "DECK",
         "PLATFORM_ID", "ID_IND")


def month_range(a: str, b: str) -> list[str]:
    ya, ma = int(a[:4]), int(a[5:7])
    yb, mb = int(b[:4]), int(b[5:7])
    out = []
    while (ya, ma) <= (yb, mb):
        out.append(f"{ya:04d}-{ma:02d}")
        ma += 1
        if ma == 13:
            ma, ya = 1, ya + 1
    return out


def fetch_month(ym: str) -> str:
    """Ένας μήνας σε CSV με ΜΕΤΡΙΚΕΣ μονάδες.

    Το `units=metric` είναι το ΚΡΙΣΙΜΟ: χωρίς αυτό οι τιμές είναι ακλιμάκωτοι ακέραιοι, σε κάθε
    μορφή. Το CSV επιλέγεται για μέγεθος και για σταθερές επικεφαλίδες, όχι για την κλιμάκωση.
    """
    y, m = int(ym[:4]), int(ym[5:7])
    last = calendar.monthrange(y, m)[1]
    q = urllib.parse.urlencode({
        "dataset": DATASET,
        "startDate": f"{ym}-01",
        "endDate": f"{ym}-{last:02d}",
        "boundingBox": ",".join(str(x) for x in BBOX),
        "format": "csv",
        "units": "metric",
    })
    with G._request(f"{SERVICE}?{q}") as r:
        return r.read().decode("utf-8", "replace")


def in_bbox(lat: float, lon: float, bbox=BBOX) -> bool:
    north, west, south, east = bbox
    return south <= lat <= north and west <= lon <= east


def parse_month(text: str, stats: dict | None = None) -> list[dict]:
    """Γραμμές CSV → εγγραφές. Απορρίπτει ΚΑΙ χωρίς συντεταγμένες ΚΑΙ εκτός κουτιού.

    ΤΟ ΚΟΥΤΙ ΕΛΕΓΧΕΤΑΙ ΚΑΙ ΕΔΩ, όχι μόνο στο service. Η πρώτη εκδοχή εμπιστευόταν το
    `boundingBox` του αιτήματος· ένας έλεγχος έδωσε γραμμή στα 35,0 N / 25,0 E (650 km) και έγινε
    δεκτή. Αν το service αλλάξει σημασιολογία ή το cache ανακατευτεί, το κουτί φυλάει.
    """
    if stats is None:
        stats = {}
    if not text.strip():
        return []
    rows = []
    for r in csv.DictReader(io.StringIO(text)):
        lat, lon = G._num(r.get("LATITUDE")), G._num(r.get("LONGITUDE"))
        if lat is None or lon is None:
            stats["no_coordinates"] = stats.get("no_coordinates", 0) + 1
            continue
        if not in_bbox(lat, lon):
            stats["outside_bbox"] = stats.get("outside_bbox", 0) + 1
            continue
        rec = {"station": G._txt(r.get("STATION")), "observed_at": G._txt(r.get("DATE")),
               "latitude": lat, "longitude": lon,
               "distance_km": round(G.dist_km(G.REF_LAT, G.REF_LON, lat, lon), 1)}
        for f in FIELDS:
            v = G._num(r.get(f))
            if v is not None:
                rec[f] = v
        for f in FLAGS:
            v = G._txt(r.get(f))
            if v is not None:
                rec[f] = v
        rows.append(rec)
    return rows


def known_platform_ids() -> dict:
    """Αναγνωριστικά που το έργο ΗΔΗ ξέρει από άλλο κανάλι — για σύγκριση, όχι για υπόθεση.

    Πηγές: οι 17 κωδικοί πλατφορμών του discovery EMODnet (D-51, περιλαμβάνει POSEIDON/HCMR,
    Argo, μαρεγράφους, πλοία όπως `NBMC`/`NJQM`) και οι σταθμοί ξηράς του GHCNh/E-SOH.
    """
    known = {}
    if EMODNET_DISCOVERY.exists():
        for p in json.loads(EMODNET_DISCOVERY.read_text(encoding="utf-8")).get("platforms", []):
            known[str(p.get("code", "")).strip().upper()] = f"EMODnet {p.get('code')} ({p.get('type')})"
    for w in ("16622", "16620", "13597", "16606", "16618", "LGTS", "0-20000-0-16622"):
        known[w] = f"GHCNh/E-SOH {w}"
    known.pop("", None)
    return known


def duplicate_check(recs: list[dict]) -> dict:
    """ΜΕΤΡΗΜΕΝΗ σύγκριση αναγνωριστικών. Η πρώτη εκδοχή έγραφε το συμπέρασμα ως σταθερή πρόταση
    χωρίς κώδικα από πίσω — ακριβώς το ελάττωμα του D-51."""
    known = known_platform_ids()
    hits = Counter()
    for r in recs:
        sid = (r.get("station") or "").strip().upper()
        if sid in known:
            hits[sid] += 1
    return {
        "compared_against": len(known),
        "sources": "data/derived/emodnet_platform_discovery.json (17 κωδικοί) + σταθμοί GHCNh/E-SOH",
        "matches": {k: {"observations": v, "known_as": known[k]} for k, v in hits.items()},
        "result": ("καμία ταύτιση αναγνωριστικού" if not hits
                   else f"{len(hits)} αναγνωριστικά ταυτίζονται — ΠΙΘΑΝΑ ΔΙΠΛΟΤΥΠΑ"),
        "limit": ("Σύγκριση ΜΟΝΟ κατά αναγνωριστικό. Πλατφόρμα που δηλώνεται με άλλο κωδικό (ή "
                  "ανωνυμοποιημένο κωδικό πλοίου) δεν πιάνεται. Το DUP_STATUS του ICOADS (IMMA D8: 0 μοναδική, 1 καλύτερη διπλότυπη, 2 με υποκατάσταση) "
                  "κρατιέται ανά γραμμή αλλά δεν αξιολογήθηκε."),
    }


def classify(n: int, nearest_km: float | None, last_year: int | None,
             this_year: int) -> tuple[str, str]:
    """Η ταξινόμηση που ζητά το brief: PRIMARY / HISTORICAL ARCHIVE / DUPLICATE / REGIONAL."""
    if n == 0:
        return "NO DATA", "καμία παρατήρηση στο κουτί στους μήνες που σαρώθηκαν"
    if last_year is None or last_year < this_year - 2:
        return "HISTORICAL ARCHIVE SOURCE", (
            f"{n} παρατηρήσεις, τελευταία το {last_year} — ιστορικό βάθος, όχι τρέχουσα κατάσταση")
    if nearest_km is not None and nearest_km <= 15.0:
        return "HISTORICAL ARCHIVE SOURCE", (
            f"{n} παρατηρήσεις ως {last_year}, κοντινότερη στα {nearest_km} km — αλλά πλοία εν "
            f"πλω, όχι σταθερός σταθμός: δεν γίνεται σειρά σε σημείο")
    return "REGIONAL CONTEXT", (
        f"{n} παρατηρήσεις ως {last_year}, κοντινότερη στα {nearest_km} km — πλαίσιο, όχι τοπική "
        f"μέτρηση")


def summarise(recs: list[dict], months: list[str], failed: list[str],
              this_year: int, rejected: dict | None = None) -> dict:
    by_year: dict[int, int] = defaultdict(int)
    by_station: Counter = Counter()
    var_counts: Counter = Counter()
    dup = Counter()
    nearest = None
    for r in recs:
        yr = int(r["observed_at"][:4]) if r.get("observed_at") else None
        if yr:
            by_year[yr] += 1
        by_station[r.get("station") or "(χωρίς κωδικό)"] += 1
        for f in FIELDS:
            if f in r:
                var_counts[f] += 1
        if r.get("DUP_STATUS"):
            dup[r["DUP_STATUS"]] += 1
        if nearest is None or r["distance_km"] < nearest["distance_km"]:
            nearest = r
    last_year = max(by_year) if by_year else None
    cls, why = classify(len(recs), nearest["distance_km"] if nearest else None,
                        last_year, this_year)
    return {
        "generated": G.utcnow_iso(),
        "source": {"dataset": DATASET, "service": SERVICE, "documentation": SERVICE_DOC,
                   "format_documentation": FORMAT_DOC, "product": PRODUCT_PAGE,
                   "metadata_id": METADATA_ID, "doi": None,
                   "citation": CITATION.replace("<fetched_at>", G.utcnow_iso()[:10]),
                   "licence": LICENCE},
        "rejected_rows": rejected or {},
        "bbox_north_west_south_east": list(BBOX),
        "reference_point": {"lat": G.REF_LAT, "lon": G.REF_LON},
        "scan": {"months_requested": len(months), "months_ok": len(months) - len(failed),
                 "months_failed": failed,
                 "first": months[0] if months else None, "last": months[-1] if months else None},
        "limits": {"max_months_per_request": 1,
                   "coordinate_resolution_deg": 0.1,
                   "note": ("Χωρίς units οι τιμές είναι ΑΚΛΙΜΑΚΩΤΟΙ ακέραιοι (AIR_TEMP 310), σε "
                            "κάθε format· η κλιμάκωση την ελέγχει το units=metric, όχι το "
                            "format. Συντεταγμένες στρογγυλεμένες σε 0,1° (~11 km).")},
        "observations": len(recs),
        "by_year": dict(sorted(by_year.items())),
        "platforms": by_station.most_common(25),
        "distinct_platforms": len(by_station),
        "variables_present": dict(var_counts.most_common()),
        "duplicate_status_counts": dict(dup),
        "nearest_observation": nearest,
        "classification": cls,
        "classification_reason": why,
        "duplicate_check": duplicate_check(recs),
        "units_note": (
            "Με units=metric κλιμακώνονται μόνο θερμοκρασίες, πίεση, τάση πίεσης και ταχύτητα ανέμου "
            "(δέκατα → μονάδες). ΔΕΝ κλιμακώνονται: WAVE_HGT και SWELL_HGT είναι ΜΙΣΑ ΜΕΤΡΑ "
            "(12 = 6,0 m), VISIBILITY είναι κωδικός WMO 4377 (97 = 10 km), WIND_DIR 361 = άπνοια "
            "και 362 = μεταβλητή. Πηγή: marinedoc.pdf της NCEI."),
        "scientific_rule": (
            "Παρατήρηση πλοίου έχει τη ΔΙΚΗ ΤΗΣ θέση και ώρα. Δεν μεταφέρεται στο σημείο "
            "αναφοράς και δεν γίνεται χρονοσειρά σημείου."),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--months", default=None, help="π.χ. 2024-01:2026-09")
    ap.add_argument("--years", default=None, help="π.χ. 1970,1990,2010 (όλοι οι μήνες τους)")
    ap.add_argument("--from", dest="src", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--cache", type=Path, default=None)
    a = ap.parse_args()

    if a.months:
        lo, hi = a.months.split(":")
        months = month_range(lo, hi)
    elif a.years:
        months = [f"{int(y):04d}-{m:02d}" for y in a.years.split(",") for m in range(1, 13)]
    else:
        months = month_range("2024-01", "2026-09")

    recs: list[dict] = []
    failed: list[str] = []
    rejected: dict = {}
    for ym in months:
        try:
            if a.src:
                p = a.src / f"{ym}.csv"
                text = p.read_text(encoding="utf-8") if p.exists() else ""
            else:
                text = fetch_month(ym)
                if a.cache:
                    a.cache.mkdir(parents=True, exist_ok=True)
                    (a.cache / f"{ym}.csv").write_text(text, encoding="utf-8")
        except (urllib.error.URLError, OSError) as e:
            print(f"  ✗ {ym}: {e}", file=sys.stderr)
            failed.append(ym)
            continue
        got = parse_month(text, rejected)
        recs.extend(got)
        if got:
            print(f"  {ym}: {len(got):>4} παρατηρήσεις")

    if len(failed) == len(months):
        print("✗ κανένας μήνας δεν απάντησε — το artefact μένει ΑΘΙΚΤΟ", file=sys.stderr)
        return 3

    out = summarise(recs, months, failed, int(G.utcnow_iso()[:4]), rejected)
    G.write_json(out, a.out)
    print(f"\n{out['observations']} παρατηρήσεις σε {out['scan']['months_ok']} μήνες · "
          f"{out['distinct_platforms']} πλατφόρμες · {out['classification']}")
    if out["nearest_observation"]:
        n = out["nearest_observation"]
        print(f"κοντινότερη: {n['distance_km']} km, {n['observed_at']}, {n['station']}")
    print(f"→ {G.rel(a.out)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
