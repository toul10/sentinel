#!/usr/bin/env python3
"""
GHCNh — ο ΠΥΡΗΝΑΣ του αρχείου NOAA/NCEI: κατάλογος σταθμών, λήψη, κανονικοποίηση, μητρώο.

ΤΙ ΕΙΝΑΙ. Κοινή βιβλιοθήκη για τα `discover_stations.py` (Φάση 1), `backfill.py` (Φάση 2) και
`update.py` (Φάση 5). Δεν κατεβάζει τίποτα από μόνη της και δεν γράφει artefact: κάθε συνάρτηση
παίρνει ρητά μονοπάτια. Έτσι ο φύλακας τρέχει ΧΩΡΙΣ δίκτυο.

ΓΙΑΤΙ GHCNh ΚΑΙ ΟΧΙ ISD. Η NOAA
αντικατέστησε το ISD / «Global Hourly» με το GHCNh. Το μητρώο είχε ήδη candidate `noaa-isd-lgts`
— ΙΔΙΟ ΟΡΓΑΝΟ, παλιό κανάλι. Δεν προστίθεται δεύτερη εγγραφή (κανόνας διπλοεγγραφής, D-51/D-53).

ΤΟ ΑΝΑΓΝΩΡΙΣΤΙΚΟ ΔΕΝ ΓΡΑΦΕΤΑΙ ΣΤΟΝ ΚΩΔΙΚΑ. Ο σταθμός
του αεροδρομίου ΔΕΝ είναι `GRM00016622` (το μοτίβο WMO που θα μάντευε κανείς) αλλά `GRMU0016622`,
χωρίς WMO_ID στον κατάλογο, με ICAO `LGTS`. Ο μόνος τρόπος να βρεθεί είναι ο επίσημος κατάλογος.

ΟΙ ΠΑΓΙΔΕΣ ΠΟΥ ΜΕΤΡΗΘΗΚΑΝ 2026-09-16 (και γιατί κάθε μία έχει φύλακα):

  • ΤΟ 999 ΤΗΣ ΔΙΕΥΘΥΝΣΗΣ ΑΝΕΜΟΥ ΔΕΝ ΕΙΝΑΙ ΜΟΙΡΕΣ. Στο 2025 του `GRMU0016622`, 5.965 από 20.039
    τιμές `wind_direction` είναι **999** — δηλαδή **29,8 %**. Δεν είναι κενό και δεν είναι βορράς:
    το `wind_direction_Measurement_Code` λέει `V` (μεταβλητή διεύθυνση, 5.635) ή `C` (άπνοια, 330).
    Μέσος όρος πάνω στο ωμό πεδίο δίνει διεύθυνση ανέμου ~350° από το πουθενά. Εδώ το 999
    γίνεται `value=None` + `code_value='999'`, ώστε η τιμή να ΜΗΝ μπορεί να διαβαστεί ως μοίρες.
    Σημείωση: η τεκμηρίωση λέει «000 is given for calm winds» — τα ΔΕΔΟΜΕΝΑ λένε 999+C. Οι δύο
    διαφωνούν· κρατιέται ό,τι λένε τα δεδομένα, με τον κωδικό δίπλα.

  • ΤΕΣΣΕΡΑ ΡΕΥΜΑΤΑ ΑΝΑΦΟΡΑΣ ΣΤΟ ΙΔΙΟ ΑΡΧΕΙΟ. `FM15` (METAR), `FM12` (SYNOP), `FM16` (SPECI),
    `FM94_1` (WMO BUFR). Δεν δίνουν τα ίδια μεγέθη: η πίεση θάλασσας υπάρχει ΜΟΝΟ στο FM12
    (2.869 από 20.039 στιγμές του 2025, ~7,9/ημέρα). Όποιος μέσος όρος αναμειγνύει ρεύματα
    μετράει άλλο πράγμα κάθε εποχή — γι' αυτό το `report_type` είναι μέρος της ΤΑΥΤΟΤΗΤΑΣ της
    παρατήρησης, όχι σχόλιο.

  • ΤΟ ΠΕΔΙΟ `precipitation` ΕΙΝΑΙ ΚΕΝΟ ΣΕ ΑΥΤΟΝ ΤΟΝ ΣΤΑΘΜΟ. 0 τιμές στο 2025. Η βροχή έρχεται
    ΜΟΝΟ ως αθροίσματα 6/12/24 h (718/716/358 τιμές). Είναι ΤΟ ΙΔΙΟ όριο που μετρήθηκε στο
    MeteoGate E-SOH (D-53) — και δεν είναι σύμπτωση: ίδιο όργανο, ίδιο δελτίο SYNOP.

  • ΟΙ ΤΥΠΟΙ ΔΕΝ ΕΙΝΑΙ ΣΤΑΘΕΡΟΙ. Στο ίδιο parquet, `temperature` είναι float64 ενώ
    `relative_humidity`, `wind_direction`, `visibility`, `pressure_3hr_change` είναι **string**.
    Κάθε τιμή περνά από `_num()`· ό,τι δεν γίνεται αριθμός μένει ως `code_value`, δεν πετιέται.

  • ΤΟ ΑΡΧΕΙΟ ΑΠΟΓΡΑΦΗΣ ΕΙΝΑΙ ΠΑΛΙΟ. Το `ghcnh-inventory.txt` έλεγε 3.073 records για το 2026 του
    `GRMU0016622`· το ίδιο το αρχείο δεδομένων είχε **13.317**. Η απογραφή χρησιμεύει για
    περίοδο και ιστορικό βάθος, ΠΟΤΕ για φρεσκάδα.

  • ΤΟ QC ΔΕΝ ΕΙΝΑΙ ΕΝΑ ΛΕΞΙΛΟΓΙΟ. Η τεκμηρίωση (Table 3) δίνει γράμματα `a`…`z` για τους
    ελέγχους που ΑΠΕΤΥΧΑΝ, αλλά λέει ρητά «code varies by source» και ότι για τις υπόλοιπες
    μεταβλητές διατηρείται το QC της πηγής. Στην πράξη ο σταθμός δίνει `'1'` (κωδικός ISD).
    Εδώ ΔΕΝ ερμηνεύεται τίποτα: ο κωδικός γράφεται αυτούσιος.

ΧΡΟΝΟΣ. Η τεκμηρίωση §III: «Year, Month, Day, Hour and Minute in Coordinated Universal Time
(UTC)». Το `DATE` είναι ISO 8601 ΧΩΡΙΣ ζώνη και ΑΠΟΘΗΚΕΥΕΤΑΙ ΕΤΣΙ (`YYYY-MM-DDTHH:MM:SS`, naive):
η σημασία UTC δηλώνεται εδώ και στο μητρώο (`temporal.timestamp_semantics = UTC_INSTANT`), όχι
μέσα στη συμβολοσειρά. Κάθε στιγμή ΕΛΕΓΧΕΤΑΙ ότι διαβάζεται ως ISO 8601 και ότι δεν είναι στο
μέλλον (`validate_times`)· ό,τι αποτυγχάνει μετριέται και δεν μπαίνει. Καμία μετατροπή ώρας.

ΜΟΝΑΔΕΣ. Από την ίδια τεκμηρίωση (§IV, Table 1) — βλ. `UNITS`. Καμία μετατροπή· ό,τι δίνει η NOAA.

ΑΠΟΘΗΚΕΥΜΕΝΑ ΜΕΤΑΔΕΔΟΜΕΝΑ ΣΤΑΘΜΟΥ ΔΕΝ ΕΙΝΑΙ ΙΣΤΟΡΙΚΟ ΣΤΑΘΜΟΥ. Το GHCNh σφραγίζει σε ΚΑΘΕ γραμμή τις
ΤΡΕΧΟΥΣΕΣ συντεταγμένες και υψόμετρο: μετρήθηκε ότι κάθε σταθμός έχει ΜΙΑ τριάδα lat/lon/elev σε
όλα τα έτη (η Μίκρα 40,52/22,97/4,0 από το 1875 ως το 2026). Άρα μια μετακίνηση σταθμού ΔΕΝ
μπορεί να ανιχνευτεί από αυτά τα δεδομένα· κρατιούνται ανά γραμμή ώστε, αν η NOAA αρχίσει να τις
διαφοροποιεί, η αλλαγή να φανεί (`summarise.py` → `station_metadata`).
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
import json
import math
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# ── Η ΠΗΓΗ ──────────────────────────────────────────────────────────────────────────────────
# Ένα base, τίποτα άλλο γραμμένο στο χέρι. Τα μονοπάτια κάτω από αυτό ανακαλύφθηκαν με τον
# κατάλογο του ίδιου του bucket (`?list-type=2`), όχι από τη σελίδα HTML που τα κρύβει πίσω σε
# JavaScript. Το δημόσιο URL της NOAA («.../index.html#hourly/access/») δίνει 404 ως κλειδί.
BASE = "https://www.ncei.noaa.gov/oa/global-historical-climatology-network"
STATION_LIST_URL = f"{BASE}/hourly/doc/ghcnh-station-list.csv"
INVENTORY_URL = f"{BASE}/hourly/doc/ghcnh-inventory.txt"
DOCUMENTATION_URL = f"{BASE}/hourly/doc/ghcnh_DOCUMENTATION.pdf"
PRODUCT_PAGE = "https://www.ncei.noaa.gov/products/global-historical-climatology-network-hourly"
DATASET = "GHCNh"
DATASET_VERSION = "v1.1.0"  # από το `hourly/inventory/ghcn-hourly_v1.1.0_*` (2026-09-16)

# Η ΕΠΙΣΗΜΗ αναφορά, αυτολεξεί από το «Cite as» των μεταδεδομένων ISO της NCEI
# (gov.noaa.ncdc:C01688, ανακτήθηκε 2026-09-16). Προσοχή — ιστορικό λάθος: η πρώτη εκδοχή αυτού
# του αρχείου έγραφε «Menne, Durre, Korzeniewski», δηλαδή τους συγγραφείς του GHCN-DAILY. Γράφτηκε
# από μνήμη και ήταν λάθος· αντικαταστάθηκε από το κείμενο της ίδιας της NCEI.
DOI = "https://doi.org/10.25921/jp3d-3v19"
METADATA_ID = "gov.noaa.ncdc:C01688"
CITATION = (
    "Menne, Matthew J.; Noone, Simon; Casey, Nancy W.; Dunn, Robert H.; McNeill, Shelley; "
    "Kantor, Diana; Thorne, Peter W.; Orcutt, Karen; Cunningham, Sam; Risavi, Nicholas. 2023. "
    "Global Historical Climatology Network-Hourly (GHCNh). [subset: <subset>]. NOAA National "
    "Centers for Environmental Information. https://doi.org/10.25921/jp3d-3v19. "
    "[accessed <fetched_at>]"
)
CITATION_SUBSET = "GRMU0016622, GRM00016620, MKM00013597, GRM00016606, GRM00016618; by-year parquet"
# Η ΑΔΕΙΑ, αυτολεξεί από τα μεταδεδομένα ISO της NCEI (C01688, «Use Constraints», 2026-09-16): «NOAA waives
# any potential copyright and related rights in these data worldwide through the Creative Commons Zero 1.0
# Universal Public Domain Dedication (CC0-1.0)». Η πρώτη εκδοχή έγραφε «μόνο αποποίηση ευθύνης» — λάθος προς
# τα κάτω (βρέθηκε στον έλεγχο πριν το push). Περιορισμοί ανά πηγή (`Source_Code`) δεν αναφέρονται.
LICENCE = "CC0-1.0 (NOAA/NCEI, μεταδεδομένα C01688 «Use Constraints»)"

# ── ΤΟ ΣΗΜΕΙΟ ΑΝΑΦΟΡΑΣ ──────────────────────────────────────────────────────────────────────
# Ίδιο με το `tools/analysis/common.py:TARGETS["inner"]` και με το brief. Γράφεται εδώ ξανά ώστε
# ο φύλακας να μην χρειάζεται όλο το `common` (pandas/numpy) για να τρέξει.
REF_LAT, REF_LON = 40.616, 22.936
CORE_KM = 50.0       # brief: CORE ~50 km
REGIONAL_KM = 100.0  # brief: REGIONAL 50–100 km· «μην εισάγεις αυτόματα ό,τι είναι στα 100»

# ── ΟΙ ΜΕΤΑΒΛΗΤΕΣ ΠΟΥ ΚΡΑΤΑΜΕ ───────────────────────────────────────────────────────────────
# Το brief απαριθμεί τις «variables of interest». Δεν κρατάμε και τις 53: τα 4 στρώματα νεφών ×
# 4 σχήματα (sky_cover_layer/summation × baseht) είναι 32 στήλες που καμία ανάγκη του έργου δεν
# αγγίζει, και το `REM` είναι ελεύθερο κείμενο δελτίου. Ό,τι ΔΕΝ κρατιέται εδώ παραμένει στο RAW,
# που είναι αμετάβλητο — η επιλογή είναι αναστρέψιμη χωρίς νέα λήψη από τη NOAA.
UNITS = {
    "temperature": "degC",
    "dew_point_temperature": "degC",
    "wet_bulb_temperature": "degC",
    "relative_humidity": "percent",
    "station_level_pressure": "hPa",
    "sea_level_pressure": "hPa",
    "altimeter": "hPa",
    "pressure_3hr_change": "hPa",
    "wind_direction": "degrees_true",
    "wind_speed": "m s-1",
    "wind_gust": "m s-1",
    "visibility": "km",
    "snow_depth": "mm",
    "precipitation": "mm",
    "precipitation_3_hour": "mm",
    "precipitation_6_hour": "mm",
    "precipitation_9_hour": "mm",
    "precipitation_12_hour": "mm",
    "precipitation_15_hour": "mm",
    "precipitation_18_hour": "mm",
    "precipitation_21_hour": "mm",
    "precipitation_24_hour": "mm",
}
VARIABLES = tuple(UNITS)
ATTR_SUFFIXES = ("Measurement_Code", "Quality_Code", "Report_Type", "Source_Code",
                 "Source_Station_ID")

# Τιμές-φρουροί που ΔΕΝ είναι μετρήσεις.
#   999 — μεταβλητή (Measurement_Code V) ή άπνοια (C). Μετρήθηκε: 29,8 % του 2025 της Μίκρας.
#   0   — ΑΠΝΟΙΑ κατά την τεκμηρίωση: «A direction of "000" is given for calm winds», ενώ ο
#         βορράς είναι 360. Τα δεδομένα το επιβεβαιώνουν: 28.383 τιμές 360 στη Μίκρα έναντι 288
#         τιμών 0, και οι 1.849 τιμές 0 του αρχείου δεν έχουν ΚΑΝΕΝΑΝ Measurement_Code. Η πρώτη
#         εκδοχή τις αποθήκευε ως διεύθυνση 0° — δηλαδή ως βοριά. Διορθώθηκε 2026-09-16.
# Το -999.9 είναι το «missing» του καταλόγου σταθμών.
SENTINELS = {
    "wind_direction": (999.0, 0.0),
}
ELEVATION_MISSING = -999.9

# ── ΑΠΟΘΗΚΕΥΣΗ (D-55) ───────────────────────────────────────────────────────────────────────
# RAW = ό,τι ακριβώς παρέδωσε η NOAA, byte προς byte, με sha256. NORMALIZED = η δική μας μορφή.
# Και τα δύο ΕΚΤΟΣ git (`data/external/` είναι ήδη gitignored, `80` §2): μετρήθηκε ότι το
# period-of-record PSV του ενός σταθμού είναι **722 MB** και τα 9 υποψήφια ~1,07 GB. Σε git
# μπαίνουν ΜΟΝΟ το μητρώο (checksum + URL + ώρα), η απογραφή σταθμών, η υγεία και οι συνόψεις.
EXTERNAL = ROOT / "data" / "external" / "noaa" / "ghcnh"
RAW_DIR = EXTERNAL / "raw"
ARCHIVE_DIR = EXTERNAL / "archive"
MANIFEST = ROOT / "data" / "catalog" / "noaa_ghcnh_manifest.csv"
# ΙΣΤΟΡΙΚΟ ΛΗΨΕΩΝ, append-only, ΜΕΣΑ στο git. Το `MANIFEST` κρατά μία γραμμή ανά (σταθμός, έτος) —
# την ΤΕΛΕΥΤΑΙΑ λήψη. Στις 2026-09-16 η NOAA ξαναδημοσίευσε το 2026 δύο φορές μέσα σε μία ώρα, και
# η δεύτερη ήταν μικρότερη· το μητρώο έχασε το ETag/sha256/ώρα της πρώτης. Αυτό το αρχείο κρατά
# ΚΑΘΕ λήψη, ώστε η αλυσίδα προέλευσης να μη σπάει όταν η πηγή αλλάζει κάτω από τα πόδια μας.
MANIFEST_HISTORY = ROOT / "data" / "catalog" / "noaa_ghcnh_manifest_history.csv"
HISTORY_COLUMNS = ("fetched_at", "station_id", "year", "event", "etag", "last_modified",
                   "bytes", "sha256", "rows_upstream", "rows_archive", "rows_rejected",
                   "superseded_raw")
SUPERSEDED_DIR = EXTERNAL / "raw-superseded"
INVENTORY_OUT = ROOT / "data" / "source-audits" / "noaa_ghcnh_station_inventory.csv"
INVENTORY_JSON = ROOT / "data" / "source-audits" / "noaa_ghcnh_station_inventory.json"
HEALTH = ROOT / "data" / "derived" / "noaa_archive_health.json"
SUMMARY = ROOT / "data" / "derived" / "noaa_ghcnh_summary.json"

# `rows` = τι κρατά ΤΟ ΑΡΧΕΙΟ ΜΑΣ μετά το upsert. `rows_upstream` = τι είχε Η ΤΕΛΕΥΤΑΙΑ
# ΔΗΜΟΣΙΕΥΣΗ της NOAA. Είναι ΔΥΟ αριθμοί επίτηδες: μετρήθηκε 2026-09-16 ότι μια δεύτερη
# δημοσίευση της ίδιας ημέρας (09:00 UTC, μετά την 08:03) ήταν **μικρότερη** — το αρχείο του
# `GRMU0016622` έπεσε από 13.317 σε 10.736 στιγμές. Το `upsert` κράτησε και τις δύο εκδοχές
# (ένωση), γιατί μια μερική δημοσίευση δεν επιτρέπεται να καταστρέψει ιστορικό. Η απόκλιση
# ΠΡΕΠΕΙ να είναι ορατή, όχι σιωπηλή — γι' αυτό γράφονται και οι δύο.
MANIFEST_COLUMNS = ("station_id", "year", "path", "url", "bytes", "sha256", "etag",
                    "last_modified", "fetched_at", "dataset", "dataset_version", "rows",
                    "rows_upstream", "rows_rejected")

USER_AGENT = "open-data-platform/1.0"


# ─────────────────────────────────────────────────────────────────────── δίκτυο (χαμηλό επίπεδο)
def _request(url: str, *, method: str = "GET", byte_range: str | None = None):
    req = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT})
    if byte_range:
        req.add_header("Range", f"bytes={byte_range}")
    return urllib.request.urlopen(req, timeout=120)


def head(url: str) -> dict:
    """ETag / Last-Modified / μέγεθος, χωρίς να κατεβεί το σώμα.

    Είναι ο ΜΗΧΑΝΙΣΜΟΣ συμφιλίωσης του Φάσης 5. Μετρήθηκε 2026-09-16 ότι το bucket δίνει και τα
    δύο, και ότι ΜΟΝΟ το αρχείο του τρέχοντος έτους ξαναγράφεται καθημερινά (2026 → 08:03Z της
    ίδιας ημέρας) ενώ τα κλειστά έτη έχουν κοινή, παλιότερη ημερομηνία (2024 και 2025 →
    2026-07-11). Άρα: δεν χρειάζεται «παράθυρο 7/30 ημερών» στα ΔΕΔΟΜΕΝΑ — αρκεί να ρωτηθεί ο
    ίδιος ο πάροχος αν άλλαξε το αρχείο.
    """
    with _request(url, method="HEAD") as r:
        return {
            "etag": (r.headers.get("ETag") or "").strip('"') or None,
            "last_modified": r.headers.get("Last-Modified"),
            "bytes": int(r.headers.get("Content-Length") or 0),
        }


def fetch(url: str, dest: Path, validate=None) -> dict:
    """Κατεβάζει σε προσωρινό όνομα, ΕΠΙΚΥΡΩΝΕΙ, και μόνο τότε μετονομάζει. Επιστρέφει προέλευση.

    ΑΤΟΜΙΚΟ ΕΠΙΤΗΔΕΣ: μια διακοπή στη μέση δεν αφήνει μισό αρχείο με σωστό όνομα. Το brief το
    ζητά ρητά («Use atomic writes/transactions») και είναι ο ίδιος λόγος με το `fetch_efas.py`.

    ΕΠΙΚΥΡΩΣΗ ΠΡΙΝ ΤΗΝ ΠΡΟΑΓΩΓΗ. Η πρώτη εκδοχή έκανε `replace` ΠΡΙΝ ανοίξει το parquet: ένα HTTP 200
    με σπασμένο σώμα θα είχε ήδη σβήσει το καλό ωμό αντίγραφο. Τώρα το `validate(tmp)` τρέχει
    πάνω στο προσωρινό· αν αποτύχει, το προσωρινό σβήνεται και το υπάρχον μένει άθικτο.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    h = hashlib.sha256()
    n = 0
    meta: dict = {}
    with _request(url) as r, tmp.open("wb") as f:
        meta["etag"] = (r.headers.get("ETag") or "").strip('"') or None
        meta["last_modified"] = r.headers.get("Last-Modified")
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
            n += len(chunk)
            f.write(chunk)
    if validate is not None and not validate(tmp):
        tmp.unlink(missing_ok=True)
        raise ValueError(f"το σώμα από {url} δεν επικυρώθηκε — το υπάρχον αρχείο μένει άθικτο")
    tmp.replace(dest)
    meta.update(url=url, path=str(dest.relative_to(ROOT)), bytes=n, sha256=h.hexdigest(),
                fetched_at=utcnow_iso())
    return meta


def bucket_list(prefix: str, *, delimiter: str = "") -> list[dict]:
    """Κατάλογος αντικειμένων του bucket. Ακολουθεί το continuation token μέχρι το τέλος."""
    out: list[dict] = []
    token = ""
    while True:
        q = f"?list-type=2&prefix={urllib.parse.quote(prefix)}"
        if delimiter:
            q += f"&delimiter={delimiter}"
        if token:
            q += f"&continuation-token={urllib.parse.quote(token)}"
        with _request(f"{BASE}/{q}") as r:
            body = r.read().decode("utf-8", "replace")
        for m in re.finditer(r"<Contents>(.*?)</Contents>", body, re.S):
            blk = m.group(1)
            key = re.search(r"<Key>(.*?)</Key>", blk)
            size = re.search(r"<Size>(\d+)</Size>", blk)
            lm = re.search(r"<LastModified>(.*?)</LastModified>", blk)
            et = re.search(r"<ETag>(.*?)</ETag>", blk)
            if key:
                out.append({"key": key.group(1),
                            "bytes": int(size.group(1)) if size else 0,
                            "last_modified": lm.group(1) if lm else None,
                            "etag": et.group(1).strip('&quot;"') if et else None})
        nxt = re.search(r"<NextContinuationToken>(.*?)</NextContinuationToken>", body)
        if not nxt:
            return out
        token = nxt.group(1)


# ────────────────────────────────────────────────────────────────────────────── URL ανά αρχείο
def year_url(station_id: str, year: int, *, fmt: str = "parquet") -> str:
    """Το αρχείο ενός σταθμού για ΕΝΑ έτος.

    ΓΙΑΤΙ by-year ΚΑΙ ΟΧΙ by-station. Το brief προτείνει το period-of-record του
    `access/by-station/`. Μετρήθηκε: `GHCNh_GRMU0016622_por.psv` = **722.532.566 B**. Το ίδιο
    περιεχόμενο ως parquet ανά έτος είναι 40.480.567 B για 68 έτη — **17,8× λιγότερο**, με τους τύπους διατηρημένους και με ΑΝΑ ΕΤΟΣ ETag, που είναι ακριβώς αυτό που
    χρειάζεται η συμφιλίωση της Φάσης 5. Το by-station δεν δίνει parquet (μόνο `_por.psv`).
    Τεκμηριωμένη απόκλιση από το brief, με αριθμό.
    """
    return f"{BASE}/hourly/access/by-year/{year}/{fmt}/GHCNh_{station_id}_{year}.{fmt}"


def raw_path(station_id: str, year: int) -> Path:
    return RAW_DIR / station_id / f"GHCNh_{station_id}_{year}.parquet"


def archive_path(station_id: str, year: int) -> Path:
    return ARCHIVE_DIR / station_id / f"{year}.parquet"


# ────────────────────────────────────────────────────────────────────────────────── βοηθητικά
def rel(p: Path) -> str:
    """Μονοπάτι ως προς το repo — και όταν δόθηκε ΣΧΕΤΙΚΟ στη γραμμή εντολών.

    Το `Path.relative_to` πετά ValueError σε σχετικό μονοπάτι· χωρίς αυτό, ένα `--out data/...`
    έριχνε το script ΜΕΤΑ την εγγραφή του artefact — δηλαδή έδειχνε αποτυχία σε πετυχημένη
    εκτέλεση. Μετρήθηκε σε σάρωση 921 μηνών ICOADS (2026-09-16).
    """
    try:
        return str(p.resolve().relative_to(ROOT))
    except ValueError:
        return str(p)


def utcnow_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def dist_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Haversine. Ίδιος τύπος με το `common.dist_km`, χωρίς numpy."""
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _num(v):
    """Αριθμός ή None. ΠΟΤΕ σφάλμα, ποτέ σιωπηλό 0."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return None if (isinstance(v, float) and math.isnan(v)) else float(v)
    s = str(v).strip()
    if not s or s.lower() in ("nan", "none", "null"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _txt(v):
    """Κωδικός ως κείμενο ή None — τα κενά string δεν διατηρούνται ως κενά."""
    if v is None:
        return None
    if isinstance(v, float) and math.isnan(v):
        return None
    s = str(v).strip()
    return s or None


# ──────────────────────────────────────────────────────────────────────── κατάλογος σταθμών
def parse_station_list(text: str) -> list[dict]:
    """Ο επίσημος κατάλογος → λίστα λεξικών. Δεν φιλτράρει."""
    out = []
    for r in csv.DictReader(io.StringIO(text)):
        lat, lon = _num(r.get("LATITUDE")), _num(r.get("LONGITUDE"))
        if lat is None or lon is None:
            continue
        el = _num(r.get("ELEVATION"))
        out.append({
            "station_id": (r.get("GHCN_ID") or "").strip(),
            "station_name": (r.get("NAME") or "").strip(),
            "latitude": lat,
            "longitude": lon,
            "elevation_m": None if el is None or el == ELEVATION_MISSING else el,
            "wmo_id": _txt(r.get("WMO_ID")),
            "icao": _txt(r.get("ICAO")),
            "iso_code": _txt(r.get("ISO_CODE")),
        })
    return out


def near(stations: list[dict], km: float, *, lat: float = REF_LAT, lon: float = REF_LON
         ) -> list[dict]:
    """Σταθμοί εντός ακτίνας, με `distance_km`, ταξινομημένοι."""
    out = []
    for s in stations:
        d = dist_km(lat, lon, s["latitude"], s["longitude"])
        if d <= km:
            out.append({**s, "distance_km": round(d, 2),
                        "tier": "CORE" if d <= CORE_KM else "REGIONAL"})
    return sorted(out, key=lambda x: x["distance_km"])


def parse_inventory(lines, wanted: set[str] | None = None) -> dict:
    """`ghcnh-inventory.txt` → {station_id: {year: records}}.

    ΠΡΟΣΟΧΗ: μετρήθηκε ΠΑΛΙΟ (βλ. docstring αρχείου). Χρησιμεύει για περίοδο και βάθος, ΟΧΙ για
    φρεσκάδα και ΟΧΙ ως έλεγχος πληρότητας του τρέχοντος έτους.
    """
    out: dict[str, dict[int, int]] = {}
    for ln in lines:
        p = ln.split()
        if len(p) < 14 or p[0] == "GHCNh_ID":
            continue
        sid = p[0]
        if wanted is not None and sid not in wanted:
            continue
        try:
            yr = int(p[1])
            months = [int(x) for x in p[2:14]]
        except ValueError:
            continue
        out.setdefault(sid, {})[yr] = sum(months)
    return out


def span(years: dict) -> dict:
    """Περίοδος, συνεχή μπλοκ και κενά — η «period of record» που ζητά το brief."""
    if not years:
        return {"first_year": None, "last_year": None, "years_present": 0,
                "records": 0, "blocks": [], "missing_years": 0}
    ys = sorted(years)
    blocks, s, p = [], ys[0], ys[0]
    for y in ys[1:]:
        if y == p + 1:
            p = y
        else:
            blocks.append([s, p])
            s = p = y
    blocks.append([s, p])
    return {"first_year": ys[0], "last_year": ys[-1], "years_present": len(ys),
            "records": sum(years.values()), "blocks": blocks,
            "missing_years": (ys[-1] - ys[0] + 1) - len(ys)}


# ──────────────────────────────────────────────────────────────────────────── έλεγχος χρόνου
FUTURE_TOLERANCE = dt.timedelta(days=1)


def validate_times(values, *, now: dt.datetime | None = None) -> tuple[list[bool], dict]:
    """Ποιες στιγμές ΓΙΝΟΝΤΑΙ ΔΕΚΤΕΣ, και γιατί απορρίφθηκαν οι υπόλοιπες.

    Δύο λόγοι απόρριψης, και οι δύο ΜΕΤΡΙΟΥΝΤΑΙ (δεν πετιούνται σιωπηλά):
      • `unparseable` — δεν διαβάζεται ως ISO 8601.
      • `future`      — περισσότερο από 1 ημέρα μετά το τώρα (UTC). Το brief: «no future timestamp
                        accepted unexpectedly». Το αρχείο ελέγχθηκε 2026-09-16: 0 τέτοιες γραμμές
                        — ο φύλακας υπάρχει για την ημέρα που θα εμφανιστούν.
    """
    now = now or dt.datetime.now(dt.timezone.utc)
    horizon = (now + FUTURE_TOLERANCE).replace(tzinfo=None)
    ok, why = [], {"unparseable": 0, "future": 0}
    for v in values:
        try:
            t = dt.datetime.fromisoformat(str(v))
        except ValueError:
            ok.append(False)
            why["unparseable"] += 1
            continue
        if t.tzinfo is not None:
            t = t.astimezone(dt.timezone.utc).replace(tzinfo=None)
        if t > horizon:
            ok.append(False)
            why["future"] += 1
        else:
            ok.append(True)
    return ok, why


def apply_sentinels(df):
    """Φρουροί πάνω σε ΗΔΗ κανονικοποιημένο πλαίσιο — ιδempotent.

    Υπάρχει για τη μετανάστευση του αρχείου όταν ένας φρουρός προστίθεται ΜΕΤΑ τη λήψη (το 0 της
    διεύθυνσης, 2026-09-16). Δεν ξανακανονικοποιούμε από το ωμό, γιατί το ωμό του τρέχοντος έτους
    είναι πλέον η ΜΙΚΡΟΤΕΡΗ δημοσίευση των 09:00 UTC και θα χάναμε τις 24.928 γραμμές που κρατήθηκαν.
    """
    for var, sent in SENTINELS.items():
        m = (df["variable"] == var) & df["value"].isin(list(sent))
        if m.any():
            df.loc[m, "code_value"] = df.loc[m, "value"].map(lambda x: str(float(x)))
            df.loc[m, "value"] = None
    return df


# ──────────────────────────────────────────────────────────────────── κανονικοποίηση (RAW → μας)
def normalize(table, *, station_id: str, year: int, raw_ref: str):
    """Ωμό parquet της NOAA (πλατύ, 329 στήλες) → η δική μας ΜΑΚΡΙΑ μορφή, μία γραμμή ανά
    (στιγμή × μεταβλητή).

    ΤΙ ΔΙΑΤΗΡΕΙΤΑΙ ΑΚΕΡΑΙΟ: η πραγματική στιγμή (χωρίς πλέγμα, χωρίς forward-fill), οι πέντε
    σημαίες κάθε τιμής, ο σταθμός με τις ΔΙΚΕΣ ΤΟΥ συντεταγμένες, η μονάδα, και η αναφορά στο
    ωμό artefact. Καμία απουσία δεν γίνεται 0: αν λείπει, η γραμμή ΔΕΝ υπάρχει.

    ΤΙ ΔΕΝ ΚΑΝΕΙ: δεν κρίνει QC, δεν πετάει «ύποπτες» τιμές, δεν μετατρέπει μονάδες.
    """
    import pandas as pd

    df = table.to_pandas() if hasattr(table, "to_pandas") else table
    if len(df) == 0:
        out = pd.DataFrame(columns=_LONG_COLUMNS)
        out.attrs["rejected"] = {"unparseable": 0, "future": 0}
        return out
    keep_t, rejected = validate_times(df["DATE"].astype(str).tolist())
    df = df[keep_t].reset_index(drop=True)

    date = df["DATE"].astype(str)
    lat = df["LATITUDE"] if "LATITUDE" in df else None
    lon = df["LONGITUDE"] if "LONGITUDE" in df else None
    elev = df["ELEVATION"] if "ELEVATION" in df else None
    name = df["Station_name"].astype(str) if "Station_name" in df else None

    frames = []
    for var in VARIABLES:
        if var not in df.columns:
            continue
        raw = df[var]
        values = [_num(v) for v in raw]
        codes = [_txt(v) for v in raw]
        keep = [i for i, (v, c) in enumerate(zip(values, codes)) if v is not None or c is not None]
        if not keep:
            continue
        sent = SENTINELS.get(var, ())
        vals, cvals = [], []
        for i in keep:
            v = values[i]
            if v is not None and v in sent:
                # Φρουρός: ΔΕΝ είναι μέτρηση. Η τιμή φεύγει, ο κωδικός μένει ορατός.
                vals.append(None)
                cvals.append(codes[i])
            else:
                vals.append(v)
                cvals.append(codes[i] if v is None else None)
        idx = df.index[keep]
        block = {
            "station_id": station_id,
            "station_name": (name.iloc[keep].to_numpy() if name is not None else None),
            "latitude": (lat.iloc[keep].to_numpy() if lat is not None else None),
            "longitude": (lon.iloc[keep].to_numpy() if lon is not None else None),
            "elevation_m": (elev.iloc[keep].to_numpy() if elev is not None else None),
            "observed_at": date.iloc[keep].to_numpy(),
            "variable": var,
            "value": vals,
            "unit": UNITS[var],
            "code_value": cvals,
        }
        for suf in ATTR_SUFFIXES:
            col = f"{var}_{suf}"
            block[suf.lower()] = ([_txt(v) for v in df.loc[idx, col]] if col in df.columns
                                  else None)
        frames.append(pd.DataFrame(block, index=range(len(keep))))

    if not frames:
        out = pd.DataFrame(columns=_LONG_COLUMNS)
        out.attrs["rejected"] = rejected
        return out
    long = pd.concat(frames, ignore_index=True)
    long["dataset"] = DATASET
    long["dataset_version"] = DATASET_VERSION
    long["raw_ref"] = raw_ref
    long["year"] = year
    long = long[_LONG_COLUMNS]
    # Ταξινόμηση κατά την ΤΑΥΤΟΤΗΤΑ — κάνει το αρχείο ντετερμινιστικό και το upsert φθηνό.
    # Και ΑΠΟΔΙΠΛΑΣΙΑΣΜΟΣ ήδη εδώ: δύο ίδιες γραμμές στο ωμό δεν γίνονται δύο παρατηρήσεις ούτε
    # στην πρώτη εγγραφή (η πρώτη εκδοχή αποδιπλασίαζε μόνο όταν υπήρχε ήδη αρχείο).
    long = (long.drop_duplicates(subset=list(IDENTITY), keep="last")
                .sort_values(list(IDENTITY), kind="stable").reset_index(drop=True))
    long.attrs["rejected"] = rejected
    return long


# Η ΤΑΥΤΟΤΗΤΑ μιας παρατήρησης. Το brief: «Upsert based on a stable canonical identity such as:
# dataset, station, observation timestamp, variable, source identity». Το `report_type` ΠΡΕΠΕΙ να
# είναι μέσα: μετρήθηκε ότι στην ΙΔΙΑ στιγμή (π.χ. 2026-09-01T15:00) υπάρχουν ταυτόχρονα FM15 και
# FM94_1 με διαφορετική προέλευση. Χωρίς αυτό, το ένα δελτίο θα έσβηνε σιωπηλά το άλλο.
IDENTITY = ("station_id", "observed_at", "variable", "report_type", "source_code")

_LONG_COLUMNS = ["station_id", "station_name", "latitude", "longitude", "elevation_m",
                 "observed_at", "variable", "value", "unit", "code_value",
                 "measurement_code", "quality_code", "report_type", "source_code",
                 "source_station_id", "dataset", "dataset_version", "raw_ref", "year"]
LONG_COLUMNS = tuple(_LONG_COLUMNS)


def upsert(old, new):
    """Συγχώνευση παλιού αρχείου με νέα ανάκτηση, πάνω στην `IDENTITY`.

    ΓΙΑΤΙ ΔΕΝ ΕΙΝΑΙ append. Το brief: «NOAA archives can receive delayed/corrected observations».
    Μια διορθωμένη τιμή ΠΡΕΠΕΙ να αντικαταστήσει την παλιά, όχι να προστεθεί δίπλα της. Και μια
    επανεκτέλεση ΠΡΕΠΕΙ να αφήνει το αρχείο ίδιο (idempotent) — γι' αυτό `keep="last"` πάνω σε
    ταξινομημένη ένωση: το ΝΕΟ κερδίζει, μία φορά.
    """
    import pandas as pd

    def _clean(df):
        return (df.drop_duplicates(subset=list(IDENTITY), keep="last")
                  .sort_values(list(IDENTITY), kind="stable").reset_index(drop=True))

    if old is None or len(old) == 0:
        return _clean(new)
    if new is None or len(new) == 0:
        return _clean(old)
    both = pd.concat([old, new], ignore_index=True)
    both = both.drop_duplicates(subset=list(IDENTITY), keep="last")
    return both.sort_values(list(IDENTITY), kind="stable").reset_index(drop=True)


def write_parquet(df, dest: Path) -> int:
    """Ατομική εγγραφή parquet (zstd). Επιστρέφει bytes."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".parquet.part")
    pq.write_table(pa.Table.from_pandas(df, preserve_index=False), tmp, compression="zstd")
    tmp.replace(dest)
    return dest.stat().st_size


def read_parquet(path: Path):
    """Το αρχείο ή None.

    Ο ΕΛΕΓΧΟΣ ΥΠΑΡΞΗΣ ΠΡΩΤΑ, ΤΑ IMPORTS ΜΕΤΑ — και δεν είναι στιλ. Το `update.py --check-only`
    τρέχει στο GitHub Actions ΧΩΡΙΣ pandas/pyarrow (δεν χρειάζεται: κάνει μόνο HEAD). Εκεί το
    αρχείο ΔΕΝ υπάρχει, γιατί είναι gitignored. Με τα imports πάνω, ένα ImportError θα έριχνε
    τον ημερήσιο έλεγχο πριν καν ρωτήσει τη NOAA.
    """
    if not path.exists():
        return None
    try:
        import pyarrow.parquet as pq
    except ImportError:
        return None
    try:
        return pq.read_table(path).to_pandas()
    except Exception:
        return None


# ──────────────────────────────────────────────────────────────────────────────────── μητρώο
def load_manifest(path: Path = MANIFEST) -> dict:
    """{(station_id, year): row} — το μητρώο προέλευσης, ΜΕΣΑ στο git."""
    if not path.exists():
        return {}
    out = {}
    with path.open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out[(r["station_id"], int(r["year"]))] = r
    return out


def save_manifest(rows: dict, path: Path = MANIFEST) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".csv.part")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(MANIFEST_COLUMNS))
        w.writeheader()
        for k in sorted(rows, key=lambda t: (t[0], t[1])):
            r = rows[k]
            w.writerow({c: r.get(c, "") for c in MANIFEST_COLUMNS})
    tmp.replace(path)


def append_history(row: dict, path: Path | None = None) -> None:
    """Μία γραμμή στο append-only ιστορικό λήψεων. Ποτέ επανεγγραφή."""
    path = path or MANIFEST_HISTORY
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(HISTORY_COLUMNS))
        if new:
            w.writeheader()
        w.writerow({c: ("" if row.get(c) is None else row.get(c)) for c in HISTORY_COLUMNS})


def write_json(obj, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(dest)
