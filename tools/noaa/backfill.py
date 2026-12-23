#!/usr/bin/env python3
"""
ΦΑΣΗ 2 — κατεβάζει ΟΛΗ τη διαθέσιμη περίοδο των επιλεγμένων σταθμών και χτίζει το αρχείο μας.

ΔΥΟ ΕΠΙΠΕΔΑ, ΟΠΩΣ ΤΑ ΖΗΤΑ ΤΟ BRIEF:
  RAW        `data/external/noaa/ghcnh/raw/<σταθμός>/GHCNh_<σταθμός>_<έτος>.parquet`
             Ό,τι ακριβώς παρέδωσε η NOAA. Δεν ανοίγεται για να γραφτεί, ποτέ.
  NORMALIZED `data/external/noaa/ghcnh/archive/<σταθμός>/<έτος>.parquet`
             Η μακριά μορφή μας: μία γραμμή ανά (στιγμή × μεταβλητή), με τις πέντε σημαίες.
  ΜΗΤΡΩΟ     `data/catalog/noaa_ghcnh_manifest.csv` — ΜΕΣΑ στο git: URL, sha256, bytes, ETag,
             Last-Modified, ώρα λήψης, έκδοση, πλήθος γραμμών. Είναι η απόδειξη προέλευσης ΚΑΙ
             η εγγύηση αναπαραγωγής: με αυτό το αρχείο ξαναχτίζεται το πάντα από τη NOAA.

ΓΙΑΤΙ ΤΟ ΑΡΧΕΙΟ ΔΕΝ ΜΠΑΙΝΕΙ ΣΕ GIT (D-55). Μετρήθηκε: ένας σταθμός σε period-of-record PSV είναι
**722 MB**, οι εννέα υποψήφιοι ~1,07 GB. Το `docs/80` §2 και το `.gitignore` βάζουν ήδη το
`data/external/` εκτός. Το brief συμφωνεί: «Git should contain code, manifests, small derived
summaries — not decades of unnecessary raw observations».

ΕΠΑΝΕΚΤΕΛΕΣΗ. Ιδempotent: αν το μητρώο έχει ήδη ίδιο ETag, μέγεθος και Last-Modified και το αρχείο
υπάρχει, το έτος παραλείπεται. Με `--force` ξανακατεβαίνει. Μια αποτυχία σε ένα έτος ΔΕΝ ακυρώνει τα
άλλα και ΔΕΝ αγγίζει ό,τι έχει ήδη γραφτεί.

ΤΟ ΩΜΟ ΕΙΝΑΙ «ΑΜΕΤΑΒΛΗΤΟ» ΜΕ ΜΙΑ ΕΞΑΙΡΕΣΗ, ΚΑΙ ΕΙΝΑΙ ΡΗΤΗ. Το αρχείο του τρέχοντος έτους αλλάζει
καθημερινά· η κάθε εκδοχή ΑΝΤΙΚΑΘΙΣΤΑ την προηγούμενη στο ίδιο μονοπάτι, αφού πρώτα επικυρωθεί.
Αν όμως η νέα δημοσίευση ΧΑΝΕΙ παρατηρήσεις που είχε η παλιά (συνέβη 2026-09-16, 09:00 UTC: η
Μίκρα έπεσε από ουρά 01/09 σε ουρά 15/07), τότε τα bytes της παλιάς μεταφέρονται στο
`raw-superseded/` με το sha256 στο όνομα — γιατί εκείνες οι γραμμές μένουν στο αρχείο μας (ένωση)
και πρέπει να δείχνουν σε bytes που υπάρχουν. Κάθε λήψη γράφεται και στο append-only ιστορικό.

ΧΡΗΣΗ:
  backfill.py                          # όλους τους «recommended: yes» της Φάσης 1
  backfill.py --station GRMU0016622    # έναν σταθμό
  backfill.py --years 2024:2026        # περιορισμένο εύρος
  backfill.py --dry-run                # τι θα κατέβαινε, χωρίς λήψη
Έξοδος 3: δεν βρέθηκε η απογραφή της Φάσης 1 ή κανένα έτος δεν κατέβηκε.
"""
from __future__ import annotations

import argparse
import csv
import sys
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ghcnh as G  # noqa: E402


def selected(inventory_csv: Path, only: str | None) -> list[dict]:
    if not inventory_csv.exists():
        return []
    out = []
    with inventory_csv.open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if only and r["station_id"] != only:
                continue
            if not only and r.get("recommended") != "yes":
                continue
            out.append(r)
    return out


def years_of(row: dict, lo: int | None, hi: int | None, *, this_year: int | None = None
             ) -> list[int]:
    """Τα έτη από το πρώτο της απογραφής ως το τελευταίο — ή ως ΦΕΤΟΣ για ενεργό σταθμό.

    ΤΟ ΟΡΙΟ ΤΟΥ ΕΤΟΥΣ. Η απογραφή γράφτηκε το 2026, άρα λέει `last_year = 2026`. Την 1η Ιανουαρίου
    2027 η NOAA ανοίγει νέο αρχείο-έτους που η απογραφή δεν ξέρει — και η πρώτη εκδοχή δεν θα το
    ζητούσε ΠΟΤΕ. Για σταθμό που ήταν ενεργός (τελευταίο έτος ≥ πέρσι) το εύρος φτάνει ως το τρέχον
    έτος UTC. Νεκρός σταθμός (ο Σέδες, 1970) δεν επεκτείνεται.

    Τα έτη χωρίς αρχείο δίνουν 404 και καταγράφονται ως `absent` — το `GRMU0016622` έχει 84.
    """
    a = int(row["first_year"]) if row.get("first_year") else None
    b = int(row["last_year"]) if row.get("last_year") else None
    if a is None or b is None:
        return []
    now_y = this_year or int(G.utcnow_iso()[:4])
    if b >= now_y - 1:
        b = max(b, now_y)
    return list(range(max(a, lo or a), min(b, hi or b) + 1))


def _valid_parquet(path: Path) -> bool:
    try:
        import pyarrow.parquet as pq
        t = pq.read_table(path, columns=["DATE"])
        return t.num_rows >= 0
    except Exception:
        return False


def _identities(path: Path, station: str, year: int) -> set | None:
    """Οι ταυτότητες που περιέχει ένα ωμό αρχείο — για να φανεί αν μια νέα δημοσίευση ΧΑΝΕΙ γραμμές."""
    t = _read(path)
    if t is None:
        return None
    df = G.normalize(t, station_id=station, year=year, raw_ref="")
    return set(map(tuple, df[list(G.IDENTITY)].astype(str).itertuples(index=False, name=None)))


def do_year(station: str, year: int, manifest: dict, *, force: bool, dry: bool) -> str:
    """'skip' | 'new' | 'updated' | 'absent' | 'fail'.

    404 σε έτος που ΤΟ ΜΗΤΡΩΟ ΗΞΕΡΕ είναι `fail`, όχι `absent`: ένα αρχείο που κατεβάσαμε και
    τώρα λείπει σημαίνει ότι η πηγή μετακινήθηκε ή κόπηκε. Αν μετρούσε ως «απουσία», μια NOAA που
    γύριζε 404 παντού θα έβγαζε υγεία `ok` (εύρημα ελέγχου, 2026-09-16).
    """
    url = G.year_url(station, year)
    key = (station, year)
    prev = manifest.get(key)
    raw = G.raw_path(station, year)

    try:
        h = G.head(url)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return "fail" if prev else "absent"
        return "fail"
    except (urllib.error.URLError, OSError):
        return "fail"

    # ΤΡΙΑ ΠΕΔΙΑ, ΟΧΙ ΕΝΑ. Το ETag του bucket είναι MD5 του περιεχομένου: μια επανεπεξεργασία που
    # έβγαλε ΤΑΥΤΟΣΗΜΑ bytes θα άφηνε το ETag ίδιο και θα ήταν αόρατη. Το `Last-Modified`, που
    # έρχεται στο ΙΔΙΟ HEAD, την πιάνει. Κρατιούνται και τα τρία ώστε καμία δημοσίευση να μην
    # περνά απαρατήρητη.
    unchanged = (prev and raw.exists() and h.get("etag")
                 and prev.get("etag") == h["etag"]
                 and str(prev.get("bytes")) == str(h["bytes"])
                 and (prev.get("last_modified") or "") == (h.get("last_modified") or ""))
    if unchanged and not force:
        return "skip"
    if dry:
        return "new" if not prev else "updated"

    # Το υπάρχον ωμό, πριν αντικατασταθεί: οι ταυτότητές του και το sha256 του.
    old_ids = _identities(raw, station, year) if raw.exists() else None
    old_sha = prev.get("sha256") if prev else None

    staging = raw.with_suffix(".incoming.parquet")
    try:
        meta = G.fetch(url, staging, validate=_valid_parquet)
    except (urllib.error.URLError, OSError, ValueError):
        # ΤΟ ΑΡΧΕΙΟ ΜΕΝΕΙ ΟΠΩΣ ΗΤΑΝ. Καμία διαγραφή, κανένα μηδέν — brief, «FAILURE SAFETY».
        staging.unlink(missing_ok=True)
        return "fail"

    new_ids = _identities(staging, station, year)
    if new_ids is None:
        staging.unlink(missing_ok=True)
        return "fail"

    superseded = ""
    if old_ids is not None and (old_ids - new_ids):
        # Η νέα δημοσίευση ΧΑΝΕΙ γραμμές που θα κρατήσουμε (ένωση). Τα bytes τους φυλάγονται.
        sha8 = (old_sha or "nohash")[:12]
        keep = G.SUPERSEDED_DIR / station / f"GHCNh_{station}_{year}.{sha8}.parquet"
        keep.parent.mkdir(parents=True, exist_ok=True)
        if not keep.exists():
            raw.replace(keep)
        superseded = str(keep.relative_to(G.ROOT))
    staging.replace(raw)
    meta["path"] = str(raw.relative_to(G.ROOT))

    table = _read(raw)
    long = G.normalize(table, station_id=station, year=year,
                       raw_ref=str(raw.relative_to(G.ROOT)))
    rejected = sum(long.attrs.get("rejected", {}).values())
    dest = G.archive_path(station, year)
    merged = G.upsert(G.read_parquet(dest), long)
    G.write_parquet(merged, dest)

    manifest[key] = {"station_id": station, "year": year, **meta,
                     "etag": h.get("etag") or meta.get("etag"),
                     "last_modified": h.get("last_modified") or meta.get("last_modified"),
                     "dataset": G.DATASET, "dataset_version": G.DATASET_VERSION,
                     "rows": len(merged), "rows_upstream": len(long),
                     "rows_rejected": rejected}
    G.append_history({"fetched_at": meta["fetched_at"], "station_id": station, "year": year,
                      "event": "updated" if prev else "new",
                      "etag": manifest[key]["etag"], "last_modified": manifest[key]["last_modified"],
                      "bytes": meta["bytes"], "sha256": meta["sha256"],
                      "rows_upstream": len(long), "rows_archive": len(merged),
                      "rows_rejected": rejected, "superseded_raw": superseded})
    return "updated" if prev else "new"


def _read(path: Path):
    try:
        import pyarrow.parquet as pq
        return pq.read_table(path)
    except Exception:
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--station", default=None)
    ap.add_argument("--years", default=None, help="π.χ. 2020:2026")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--inventory", type=Path, default=G.INVENTORY_OUT)
    a = ap.parse_args()

    lo = hi = None
    if a.years:
        p = a.years.split(":")
        lo = int(p[0]) if p[0] else None
        hi = int(p[1]) if len(p) > 1 and p[1] else None

    rows = selected(a.inventory, a.station)
    if not rows:
        print(f"✗ καμία επιλογή στο {a.inventory} — τρέξε πρώτα discover_stations.py",
              file=sys.stderr)
        return 3

    manifest = G.load_manifest()
    tally = {"new": 0, "updated": 0, "skip": 0, "absent": 0, "fail": 0}
    for r in rows:
        ys = years_of(r, lo, hi)
        per = {"new": 0, "updated": 0, "skip": 0, "absent": 0, "fail": 0}
        for y in ys:
            res = do_year(r["station_id"], y, manifest, force=a.force, dry=a.dry_run)
            per[res] += 1
            tally[res] += 1
        print(f"  {r['station_id']:<13} {len(ys):>3} έτη → " +
              "  ".join(f"{k}={v}" for k, v in per.items() if v))

    if not a.dry_run:
        G.save_manifest(manifest)
        print(f"→ {G.MANIFEST.relative_to(G.ROOT)}  ({len(manifest)} γραμμές)")
    print("σύνολο: " + "  ".join(f"{k}={v}" for k, v in tally.items()))
    if tally["fail"] and not (tally["new"] or tally["updated"] or tally["skip"]):
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
