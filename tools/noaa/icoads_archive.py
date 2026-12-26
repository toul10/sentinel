#!/usr/bin/env python3
"""
ΦΑΣΕΙΣ 4 + 5 (ICOADS) — το αρχείο παρατηρήσεων θάλασσας μέσα στον κόλπο, και η ενημέρωσή του.

ΓΙΑΤΙ ΥΠΑΡΧΕΙ. Το brief: «If useful ICOADS observations actually exist within or near Thermaikos:
archive all scientifically useful historical records ... preserve individual relevant marine
observations». Το discovery (`icoads_discover.py`, 921/921 μήνες) βρήκε 5.285 παρατηρήσεις 1952–2026,
3.774 τιμές SST, 1.268 από αυτές μέσα σε 5 km. Ο όρος ικανοποιείται. Η πρώτη εκδοχή του D-55 το
έγραψε «απόφαση του owner» — λάθος: το brief δεν βάζει πύλη εδώ, βάζει όρο γεγονότος.

ΤΙ ΚΡΑΤΑ:
  RAW        `data/external/noaa/icoads/raw/<ΕΕΕΕ>/<ΕΕΕΕ-ΜΜ>.csv` — τα bytes της απάντησης του service
             (`format=csv&units=metric`, κουτί του brief), ΟΛΕΣ οι 301 στήλες. Εκτός git.
  NORMALIZED `data/external/noaa/icoads/archive/<ΕΕΕΕ>.parquet` — μακριά μορφή, μία γραμμή ανά
             (παρατήρηση × μεταβλητή), με τη ΔΙΚΗ της θέση και ώρα και τις σημαίες της. Εκτός git.
  ΜΗΤΡΩΟ     `data/catalog/noaa_icoads_manifest.csv` — ένας μήνας ανά γραμμή, URL + sha256. Σε git.
  ΣΥΝΟΨΗ     `data/derived/noaa_icoads_summary.json` — ανά έτος, ανά απόσταση, κενά. Σε git.
  ΥΓΕΙΑ      `data/derived/noaa_icoads_health.json` — ο ημερήσιος έλεγχος πηγής. Σε git.

ΜΟΝΑΔΕΣ — ΑΠΟ ΤΗΝ ΤΕΚΜΗΡΙΩΣΗ, ΟΧΙ ΑΠΟ ΤΟ ΜΑΤΙ (`marinedoc.pdf` της NCEI, 2026-09-16):
  • Με `units=metric` κλιμακώνονται μόνο: θερμοκρασίες (°C), πίεση και τάση πίεσης (hPa), άνεμος (m/s).
  • ΔΕΝ κλιμακώνονται, και η πρώτη εκδοχή τα διάβασε λάθος:
      WAVE_HGT, SWELL_HGT — ΜΙΣΑ ΜΕΤΡΑ («1=0.5m, 2=1m»). Η τιμή 12 είναι 6,0 m, ΟΧΙ «12 m ύποπτο».
      VISIBILITY          — κωδικός WMO 4377 (97 = 10 km, 98 = 20 km), όχι km.
      WIND_DIR 361 / 362  — άπνοια / μεταβλητή (495 + 1 στο αρχείο, 16,8 % των διευθύνσεων).
      SWELL_DIR           — κωδικός WMO 0877, δεκάδες μοιρών.
  • Εδώ ΔΕΝ μετατρέπεται τίποτα: η μονάδα γράφεται όπως είναι («0.5 m»), οι κωδικοί πάνε στο
    `code_value` και η `value` μένει κενή.

ΤΑΥΤΟΤΗΤΑ ΠΑΡΑΤΗΡΗΣΗΣ = (πλατφόρμα, στιγμή, μεταβλητή, DECK, SOURCE_ID). Η θέση ΔΕΝ είναι μέσα:
μια διόρθωση θέσης από το ICOADS πρέπει να ΑΝΤΙΚΑΘΙΣΤΑ, όχι να διπλασιάζει. Το DECK/SOURCE είναι
μέσα επειδή το ICOADS κρατά την ίδια αναφορά από διαφορετικές ροές ως ξεχωριστές εγγραφές και τις
σημαδεύει με `DUP_STATUS` — αν τις ενώναμε εδώ, θα χάναμε ακριβώς αυτή την πληροφορία.

ΣΥΜΦΙΛΙΩΣΗ. Το Access Data Service δεν δίνει ETag. Ο κάθε μήνας ξαναζητιέται και συγκρίνεται με
sha256. Ο ημερήσιος έλεγχος κοιτά τους 3 τελευταίους μήνες. ΟΡΙΟ, ΔΗΛΩΜΕΝΟ: μια αναδρομική νέα
έκδοση ICOADS (release) που αγγίζει παλιότερους μήνες ΔΕΝ πιάνεται από το παράθυρο — χρειάζεται
`--update --months 1950-01:ΕΕΕΕ-ΜΜ` (921 αιτήματα, ~40 λεπτά).

ΧΡΗΣΗ:
  icoads_archive.py --ingest-from DIR --months 1950-01:2026-09   # backfill από cache της σάρωσης
  icoads_archive.py --update --months 3                          # ζωντανή λήψη, upsert (τοπικά)
  icoads_archive.py --check-only --months 3                      # μόνο έλεγχος πηγής (CI)
  icoads_archive.py --summarise
"""
from __future__ import annotations

import argparse
import calendar
import csv
import datetime as dt
import hashlib
import io
import json
import shutil
import sys
import urllib.error
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ghcnh as G  # noqa: E402
import icoads_discover as D  # noqa: E402

EXTERNAL = G.ROOT / "data" / "external" / "noaa" / "icoads"
RAW_DIR = EXTERNAL / "raw"
SUPERSEDED_DIR = EXTERNAL / "raw-superseded"
ARCHIVE_DIR = EXTERNAL / "archive"
MANIFEST = G.ROOT / "data" / "catalog" / "noaa_icoads_manifest.csv"
SUMMARY = G.ROOT / "data" / "derived" / "noaa_icoads_summary.json"
HEALTH = G.ROOT / "data" / "derived" / "noaa_icoads_health.json"
DATASET = "ICOADS global-marine (NCEI Access Data Service)"

MANIFEST_COLUMNS = ("month", "path", "url", "bytes", "sha256", "fetched_at", "fetched_at_basis",
                    "rows_raw", "rows_kept", "rejected_no_coordinates", "rejected_outside_bbox",
                    "rejected_time", "observations_archived")

# μεταβλητή → (μονάδα, είναι_κωδικός, στήλες QC της ίδιας μεταβλητής κατά τα ονόματα της NOAA)
VARIABLES = {
    "SEA_SURF_TEMP": ("degC", False, ("SF-TRIM_FLAG", "SNC-NCDC_QC_FLAGS", "SQA-ADAPTIVE_QC_FLAGS",
                                      "SQZ-ADAPTIVE_QC_FLAGS", "QI10-QC_IND_FOR_FIELDS")),
    "AIR_TEMP": ("degC", False, ("AF-TRIM_FLAG", "ANC-NCDC_QC_FLAGS", "AQA-ADAPTIVE_QC_FLAGS",
                                 "AQZ-ADAPTIVE_QC_FLAGS", "QI6-QC_IND_FOR_FIELDS")),
    "DEW_PT_TEMP": ("degC", False, ("DNC-NCDC_QC_FLAGS", "DQA-ADAPTIVE_QC_FLAGS",
                                    "DQZ-ADAPTIVE_QC_FLAGS", "QI7-QC_IND_FOR_FIELDS")),
    "WET_BULB_TEMP": ("degC", False, ("GNC-NCDC_QC_FLAGS", "QI19-QC_IND_FOR_FIELDS")),
    "SEA_LVL_PRES": ("hPa", False, ("PF-TRIM_FLAG", "PNC-NCDC_QC_FLAGS", "PQA-ADAPTIVE_QC_FLAGS",
                                    "PQZ-ADAPTIVE_QC_FLAGS", "QI8-QC_IND_FOR_FIELDS")),
    "AMT_PRES_TEND": ("hPa", False, ("QI16-QC_IND_FOR_FIELDS",)),
    "WIND_SPEED": ("m s-1", False, ("WNC-NCDC_QC_FLAGS", "QI5-QC_IND_FOR_FIELDS", "UF-TRIM_FLAG",
                                    "VF-TRIM_FLAG", "UQA-ADAPTIVE_QC_FLAGS", "VQA-ADAPTIVE_QC_FLAGS")),
    "WIND_DIR": ("degrees_true", False, ("WNC-NCDC_QC_FLAGS", "QI4-QC_IND_FOR_FIELDS",
                                         "UF-TRIM_FLAG", "VF-TRIM_FLAG")),
    "RH": ("percent", False, ("RF-TRIM_FLAG",)),
    "VISIBILITY": ("WMO code table 4377", True, ("BNC-NCDC_QC_FLAGS", "QI2-QC_IND_FOR_FIELDS")),
    "WAVE_HGT": ("0.5 m", False, ("ENC-NCDC_QC_FLAGS", "QI12-QC_IND_FOR_FIELDS")),
    "WAVE_PERIOD": ("s", False, ("ENC-NCDC_QC_FLAGS", "QI11-QC_IND_FOR_FIELDS")),
    "SWELL_HGT": ("0.5 m", False, ("FNC-NCDC_QC_FLAGS", "QI13-QC_IND_FOR_FIELDS")),
    "SWELL_PERIOD": ("s", False, ("FNC-NCDC_QC_FLAGS", "QI13-QC_IND_FOR_FIELDS")),
    "SWELL_DIR": ("WMO code table 0877 (tens of degrees)", True, ("FNC-NCDC_QC_FLAGS",
                                                                  "QI13-QC_IND_FOR_FIELDS")),
}
SENTINELS = {"WIND_DIR": (361.0, 362.0)}
# Σημαίες ΕΓΓΡΑΦΗΣ (όχι μεταβλητής). `PLATFORM_ID` είναι ΤΥΠΟΣ πλατφόρμας («Platform Type
# Indicator»), όχι αναγνωριστικό — το αναγνωριστικό (κωδικός κλήσης) είναι το `STATION`.
RECORD_FLAGS = ("DUP_STATUS", "DUP_CHK", "TRIM_FLAG", "NCDC_QC_FLAGS", "ADAPTIVE_QC_FLAGS",
                "QC_IND", "SOURCE_ID", "DECK", "PLATFORM_ID", "ID_IND", "QI20-QC_IND_FOR_FIELDS")
IDENTITY = ("platform", "observed_at", "variable", "deck", "source_id")
LONG_COLUMNS = ("platform", "observed_at", "latitude", "longitude", "distance_km", "variable",
                "value", "unit", "code_value", "field_qc", "dup_status", "dup_chk", "trim_flag",
                "ncdc_qc_flags", "adaptive_qc_flags", "qc_ind", "source_id", "deck",
                "platform_type", "id_ind", "position_qc", "dataset", "raw_ref", "raw_sha256")


# ──────────────────────────────────────────────────────────────────────────── κανονικοποίηση
def normalize_month(text: str, *, raw_ref: str, raw_sha256: str, stats: dict | None = None):
    """CSV ενός μήνα → μακριά μορφή. Κουτί, χρόνος και φρουροί ελέγχονται εδώ."""
    import pandas as pd

    stats = stats if stats is not None else {}
    rows = list(csv.DictReader(io.StringIO(text))) if text.strip() else []
    stats["rows_raw"] = len(rows)
    kept = []
    for r in rows:
        lat, lon = G._num(r.get("LATITUDE")), G._num(r.get("LONGITUDE"))
        if lat is None or lon is None:
            stats["rejected_no_coordinates"] = stats.get("rejected_no_coordinates", 0) + 1
            continue
        if not D.in_bbox(lat, lon):
            stats["rejected_outside_bbox"] = stats.get("rejected_outside_bbox", 0) + 1
            continue
        kept.append((r, lat, lon))
    ok, why = G.validate_times([r.get("DATE") for r, _, _ in kept])
    stats["rejected_time"] = sum(why.values())
    kept = [k for k, good in zip(kept, ok) if good]
    stats["rows_kept"] = len(kept)

    out = []
    for r, lat, lon in kept:
        base = {
            "platform": G._txt(r.get("STATION")), "observed_at": G._txt(r.get("DATE")),
            "latitude": lat, "longitude": lon,
            "distance_km": round(G.dist_km(G.REF_LAT, G.REF_LON, lat, lon), 2),
            "dup_status": G._txt(r.get("DUP_STATUS")), "dup_chk": G._txt(r.get("DUP_CHK")),
            "trim_flag": G._txt(r.get("TRIM_FLAG")), "ncdc_qc_flags": G._txt(r.get("NCDC_QC_FLAGS")),
            "adaptive_qc_flags": G._txt(r.get("ADAPTIVE_QC_FLAGS")), "qc_ind": G._txt(r.get("QC_IND")),
            "source_id": G._txt(r.get("SOURCE_ID")), "deck": G._txt(r.get("DECK")),
            "platform_type": G._txt(r.get("PLATFORM_ID")), "id_ind": G._txt(r.get("ID_IND")),
            "position_qc": G._txt(r.get("QI20-QC_IND_FOR_FIELDS")),
            "dataset": DATASET, "raw_ref": raw_ref, "raw_sha256": raw_sha256,
        }
        for var, (unit, is_code, qcols) in VARIABLES.items():
            raw_v = G._txt(r.get(var))
            if raw_v is None:
                continue
            num = None if is_code else G._num(raw_v)
            if num is not None and num in SENTINELS.get(var, ()):
                num = None
            code = raw_v if num is None else None
            qc = ";".join(f"{c}={G._txt(r.get(c))}" for c in qcols if G._txt(r.get(c)) is not None)
            out.append({**base, "variable": var, "value": num, "unit": unit, "code_value": code,
                        "field_qc": qc or None})
    df = pd.DataFrame(out, columns=list(LONG_COLUMNS))
    if len(df):
        df = (df.drop_duplicates(subset=list(IDENTITY), keep="last")
                .sort_values(list(IDENTITY), kind="stable").reset_index(drop=True))
    stats["observations"] = len(df)
    return df


def upsert(old, new):
    import pandas as pd

    frames = [f for f in (old, new) if f is not None and len(f)]
    if not frames:
        return new
    both = pd.concat(frames, ignore_index=True)
    return (both.drop_duplicates(subset=list(IDENTITY), keep="last")
                .sort_values(list(IDENTITY), kind="stable").reset_index(drop=True))


# ──────────────────────────────────────────────────────────────────────────────────── μητρώο
def load_manifest() -> dict:
    if not MANIFEST.exists():
        return {}
    with MANIFEST.open(newline="", encoding="utf-8") as f:
        return {r["month"]: r for r in csv.DictReader(f)}


def save_manifest(rows: dict) -> None:
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    tmp = MANIFEST.with_suffix(".csv.part")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(MANIFEST_COLUMNS))
        w.writeheader()
        for k in sorted(rows):
            w.writerow({c: rows[k].get(c, "") for c in MANIFEST_COLUMNS})
    tmp.replace(MANIFEST)


def month_url(ym: str) -> str:
    y, m = int(ym[:4]), int(ym[5:7])
    q = urllib.parse.urlencode({
        "dataset": D.DATASET, "startDate": f"{ym}-01",
        "endDate": f"{ym}-{calendar.monthrange(y, m)[1]:02d}",
        "boundingBox": ",".join(str(x) for x in D.BBOX), "format": "csv", "units": "metric"})
    return f"{D.SERVICE}?{q}"


def raw_path(ym: str) -> Path:
    return RAW_DIR / ym[:4] / f"{ym}.csv"


def archive_path(year: int | str) -> Path:
    return ARCHIVE_DIR / f"{year}.parquet"


def ingest(ym: str, data: bytes, manifest: dict, *, fetched_at: str, basis: str) -> str:
    """Ένας μήνας στο αρχείο. 'new' | 'updated' | 'unchanged'."""
    sha = hashlib.sha256(data).hexdigest()
    prev = manifest.get(ym)
    rp = raw_path(ym)
    if prev and prev.get("sha256") == sha and rp.exists():
        return "unchanged"
    rp.parent.mkdir(parents=True, exist_ok=True)
    if rp.exists() and prev and prev.get("sha256") != sha:
        # Ο μήνας άλλαξε στην πηγή: τα παλιά bytes κρατιούνται (είναι μικρά, ~10 KB), γιατί οι
        # γραμμές τους μένουν στο αρχείο με την ένωση και πρέπει να δείχνουν σε bytes που υπάρχουν.
        keep = SUPERSEDED_DIR / ym[:4] / f"{ym}.{prev['sha256'][:12]}.csv"
        keep.parent.mkdir(parents=True, exist_ok=True)
        if not keep.exists():
            shutil.move(str(rp), keep)
    tmp = rp.with_suffix(".csv.part")
    tmp.write_bytes(data)
    tmp.replace(rp)

    stats: dict = {}
    df = normalize_month(data.decode("utf-8", "replace"), raw_ref=str(rp.relative_to(G.ROOT)),
                         raw_sha256=sha, stats=stats)
    year = ym[:4]
    merged = upsert(G.read_parquet(archive_path(year)), df)
    if merged is not None and len(merged):
        G.write_parquet(merged, archive_path(year))
    manifest[ym] = {
        "month": ym, "path": str(rp.relative_to(G.ROOT)), "url": month_url(ym),
        "bytes": len(data), "sha256": sha, "fetched_at": fetched_at, "fetched_at_basis": basis,
        "rows_raw": stats.get("rows_raw", 0), "rows_kept": stats.get("rows_kept", 0),
        "rejected_no_coordinates": stats.get("rejected_no_coordinates", 0),
        "rejected_outside_bbox": stats.get("rejected_outside_bbox", 0),
        "rejected_time": stats.get("rejected_time", 0),
        "observations_archived": stats.get("observations", 0),
    }
    return "updated" if prev else "new"


# ─────────────────────────────────────────────────────────────────────────────────── σύνοψη
def summarise() -> dict:
    import pyarrow.parquet as pq

    by_year: dict = {}
    by_band: Counter = Counter()
    nearest = None
    grand = 0
    sst_5km: dict = defaultdict(int)
    for p in sorted(ARCHIVE_DIR.glob("*.parquet")):
        df = pq.read_table(p).to_pandas()
        y = p.stem
        obs = df.drop_duplicates(subset=["platform", "observed_at", "deck", "source_id"])
        by_year[y] = {
            "observations": len(df), "reports": len(obs),
            "platforms": int(obs["platform"].nunique()),
            "variables": {k: int(v) for k, v in df["variable"].value_counts().items()},
        }
        grand += len(df)
        for d in obs["distance_km"]:
            by_band["≤5 km" if d <= 5 else "5–20 km" if d <= 20 else "20–50 km" if d <= 50
                    else ">50 km"] += 1
        s = df[(df["variable"] == "SEA_SURF_TEMP") & df["value"].notna() & (df["distance_km"] <= 5)]
        if len(s):
            sst_5km[y] = len(s)
        i = obs["distance_km"].idxmin() if len(obs) else None
        if i is not None and (nearest is None or obs.loc[i, "distance_km"] < nearest["distance_km"]):
            nearest = {k: (None if str(obs.loc[i, k]) == "nan" else obs.loc[i, k])
                       for k in ("platform", "observed_at", "latitude", "longitude", "distance_km")}
    years = sorted(int(y) for y in by_year)
    gaps = [y for y in range(years[0], years[-1] + 1) if str(y) not in by_year] if years else []
    out = {
        "generated": G.utcnow_iso(),
        "dataset": DATASET, "metadata_id": D.METADATA_ID, "doi": None,
        "citation": D.CITATION.replace("<fetched_at>", G.utcnow_iso()[:10]),
        "format_documentation": D.FORMAT_DOC,
        "bbox_north_west_south_east": list(D.BBOX),
        "totals": {"observations": grand, "years_with_data": len(by_year),
                   "first_year": years[0] if years else None,
                   "last_year": years[-1] if years else None},
        "reports_by_distance_band": dict(by_band),
        "sst_values_within_5km_by_year": dict(sorted(sst_5km.items())),
        "nearest_report": nearest,
        "years_without_any_report": gaps,
        "by_year": by_year,
        "not_inferred": ("Καμία τάση, κανένας μέσος όρος. Brief: «This phase is ingestion, not "
                         "research.»"),
        "units_note": D.summarise([], [], [], 0)["units_note"],
        "scientific_rule": ("Κάθε παρατήρηση κρατά ΤΗ ΔΙΚΗ ΤΗΣ θέση και ώρα. Καμία δεν μεταφέρεται "
                            "στο σημείο αναφοράς. Οι συντεταγμένες είναι σε 0,1° (~11 km)."),
    }
    G.write_json(out, SUMMARY)
    return out


# ────────────────────────────────────────────────────────────────────────────────────── main
def months_arg(spec: str) -> list[str]:
    if ":" in spec:
        a, b = spec.split(":")
        return D.month_range(a, b)
    n = int(spec)
    today = dt.datetime.now(dt.timezone.utc)
    y, m = today.year, today.month
    out = []
    for _ in range(n):
        out.append(f"{y:04d}-{m:02d}")
        m -= 1
        if m == 0:
            m, y = 12, y - 1
    return sorted(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--ingest-from", type=Path)
    g.add_argument("--update", action="store_true")
    g.add_argument("--check-only", action="store_true")
    g.add_argument("--summarise", action="store_true")
    ap.add_argument("--months", default="3", help="πλήθος τελευταίων μηνών ή ΕΕΕΕ-ΜΜ:ΕΕΕΕ-ΜΜ")
    a = ap.parse_args()

    if a.summarise:
        s = summarise()
        print(f"{s['totals']['observations']:,} παρατηρήσεις · {s['totals']['years_with_data']} έτη "
              f"· → {G.rel(SUMMARY)}")
        return 0

    manifest = load_manifest()
    if a.check_only and not manifest:      # χωρίς μητρώο ο έλεγχος δεν συγκρίνει τίποτα, και θα έβγαινε πράσινος
        print(f"✗ λείπει το μητρώο {MANIFEST}", file=sys.stderr)
        return 3
    months = months_arg(a.months)
    tally: Counter = Counter()

    if a.ingest_from:
        for ym in months:
            p = a.ingest_from / f"{ym}.csv"
            if not p.exists():
                tally["missing_in_cache"] += 1
                continue
            fetched = dt.datetime.fromtimestamp(p.stat().st_mtime, dt.timezone.utc)
            res = ingest(ym, p.read_bytes(), manifest,
                         fetched_at=fetched.replace(microsecond=0).isoformat(),
                         basis="mtime του αρχείου cache της σάρωσης (ίδια λήψη, format=csv&units=metric)")
            tally[res] += 1
        save_manifest(manifest)
        s = summarise()
        print("ingest: " + "  ".join(f"{k}={v}" for k, v in tally.items()))
        print(f"{s['totals']['observations']:,} παρατηρήσεις στο αρχείο · → {G.rel(MANIFEST)}")
        return 0 if tally["new"] + tally["updated"] + tally["unchanged"] else 3

    # --update / --check-only: ζωντανή λήψη των μηνών του παραθύρου
    changed = []
    for ym in months:
        try:
            with G._request(month_url(ym)) as r:
                data = r.read()
        except (urllib.error.URLError, OSError):
            tally["fail"] += 1
            continue
        sha = hashlib.sha256(data).hexdigest()
        prev = manifest.get(ym)
        if a.check_only:
            if prev and prev.get("sha256") == sha:
                tally["unchanged"] += 1
            else:
                tally["stale"] += 1
                changed.append(ym)
            continue
        res = ingest(ym, data, manifest, fetched_at=G.utcnow_iso(), basis="ζωντανή λήψη")
        tally[res] += 1
        if res != "unchanged":
            changed.append(ym)

    reached = tally["unchanged"] + tally["stale"] + tally["new"] + tally["updated"]
    ok = reached > 0 and tally["fail"] == 0
    prev_h = json.loads(HEALTH.read_text(encoding="utf-8")) if HEALTH.exists() else {}
    now = G.utcnow_iso()
    last_success = now if ok else prev_h.get("last_success")
    if not a.check_only:
        save_manifest(manifest)
        summarise()
    G.write_json({
        "source": DATASET,
        "mode": "DAILY ARCHIVE SOURCE CHECK" if a.check_only else "DAILY ARCHIVE UPDATE",
        "last_check": now,
        "last_success": last_success,
        "last_success_means": "τελευταίος κύκλος όπου όλοι οι μήνες του παραθύρου απάντησαν",
        "source_status": "ok" if ok else
                         f"SOURCE CHECK FAILED — last successful sync: {last_success or 'ποτέ'}",
        "window_months": months,
        "changed_months": changed,
        "new_records": tally["new"], "updated_records": tally["updated"],
        "unchanged": tally["unchanged"], "upstream_changed_not_yet_local": tally["stale"],
        "failed_records": tally["fail"],
        "reconciliation": ("sha256 ανά μήνα σε κυλιόμενο παράθυρο· το service δεν δίνει ETag. "
                           "Αναδρομική νέα έκδοση ICOADS εκτός παραθύρου ΔΕΝ πιάνεται."),
        "note": ("Όταν δεν υπάρχει νέα παρατήρηση, αυτό είναι έγκυρο αποτέλεσμα («0 new relevant "
                 "observations»), όχι σφάλμα."),
    }, HEALTH)
    print("  ".join(f"{k}={v}" for k, v in tally.items()) or "τίποτα")
    print(f"→ {G.rel(HEALTH)}  ({'ok' if ok else 'SOURCE CHECK FAILED'})")
    return 0 if ok or last_success else 3


if __name__ == "__main__":
    raise SystemExit(main())
