#!/usr/bin/env python3
"""
ΦΑΣΗ 5 — η ΚΑΘΗΜΕΡΙΝΗ ΕΝΗΜΕΡΩΣΗ ΤΟΥ ΑΡΧΕΙΟΥ. Όχι «ζωντανή ροή NOAA».

Η ΔΙΑΦΟΡΑ ΕΙΝΑΙ ΜΕΤΡΗΜΕΝΗ, ΟΧΙ ΔΙΑΤΥΠΩΣΗ. Στις 2026-09-16 το αρχείο του 2026 για το
`GRMU0016622` είχε ξαναγραφτεί από τη NOAA στις **08:03Z της ίδιας ημέρας** — και η τελευταία
παρατήρηση μέσα του ήταν **2026-09-01T15:20Z**. Δηλαδή η NOAA δημοσιεύει καθημερινά, αλλά οι
παρατηρήσεις φτάνουν με **~15 ημέρες** καθυστέρηση. Το κενό δεν είναι βλάβη σταθμού: οι ημέρες
ως 01/09 έχουν πλήρη 55–56 παρατηρήσεις η καθεμία και μετά κόβονται απότομα. Άρα: ΑΡΧΕΙΟ, με
ημερήσιο έλεγχο. Για τρέχουσα κατάσταση υπάρχει άλλο κανάλι (E-SOH, D-53) στο ΙΔΙΟ όργανο.

Η ΣΥΜΦΙΛΙΩΣΗ ΔΕΝ ΕΙΝΑΙ ΠΑΡΑΘΥΡΟ ΗΜΕΡΩΝ — ΕΙΝΑΙ ETag. Το brief πρότεινε «ημερησίως οι 7
προηγούμενες ημέρες, εβδομαδιαίως οι 30» και άφησε ρητά ανοιχτό «if NOAA metadata/versioning
suggests a better policy, use that and explain why». Υπάρχει καλύτερη, και μετρήθηκε:

  • Το bucket δίνει `ETag` ΚΑΙ `Last-Modified` σε κάθε αρχείο (HEAD, χωρίς σώμα).
  • ΜΟΝΟ τα αρχεία του τρέχοντος έτους ξαναγράφονται καθημερινά — **4 από τα 153**.
  • Τα υπόλοιπα **149** ξαναγράφτηκαν σε ΔΥΟ ΜΑΖΙΚΕΣ ΣΑΡΩΣΕΙΣ, όπως δείχνει το ίδιο μας το
    μητρώο: **25/03 – 03/04/2026** (τα έτη 1875–1999) και **09 – 11/07/2026** (τα έτη
    2000–2025). Δηλαδή ΟΛΟΚΛΗΡΟ το προϊόν επανεπεξεργάζεται περιοδικά, ~3,5 μήνες απόσταση.

Ένα παράθυρο 7 ή 30 ημερών θα είχε ΧΑΣΕΙ και τις δύο σαρώσεις — δηλαδή **το 97 %** των
γεγονότων αλλαγής. Το HEAD τις πιάνει όλες, με κόστος ~305 HEAD την ημέρα (153 υπαρκτά + 152
έτη που η απογραφή δηλώνει αλλά το bucket δεν έχει) και μηδέν λήψη όταν τίποτα δεν άλλαξε.

ΓΙΑΤΙ ΚΑΙ ΤΑ ΤΡΙΑ ΠΕΔΙΑ ΚΑΙ ΟΧΙ ΜΟΝΟ ΤΟ ETag. Το ETag είναι MD5 του περιεχομένου: μια
επανεπεξεργασία που έβγαλε ΤΑΥΤΟΣΗΜΑ bytes θα άφηνε το ETag ίδιο και θα ήταν αόρατη. Το
`Last-Modified` έρχεται στο ΙΔΙΟ HEAD και την πιάνει. Συγκρίνονται ETag, μέγεθος και
Last-Modified.

ΤΙ ΔΕΝ ΚΑΝΕΙ ΠΟΤΕ (brief, «FAILURE SAFETY»):
  • Δεν σβήνει ιστορικό όταν η NOAA δεν απαντά. Γράφει `SOURCE CHECK FAILED — last successful
    sync: X` στην υγεία και αφήνει ΚΑΘΕ αρχείο άθικτο.
  • Δεν κάνει μηδέν ό,τι λείπει.
  • Δεν κάνει append: κάθε ανάκτηση περνά από `upsert` πάνω στην κανονική ταυτότητα, οπότε μια
    διορθωμένη παρατήρηση ΑΝΤΙΚΑΘΙΣΤΑ την παλιά και μια επανεκτέλεση δεν αλλάζει τίποτα.

ΔΥΟ ΤΡΟΠΟΙ, ΚΑΙ Η ΔΙΑΦΟΡΑ ΤΟΥΣ ΕΙΝΑΙ ΕΙΛΙΚΡΙΝΕΙΑ ΓΙΑ ΤΟ ΠΟΥ ΖΕΙ ΤΟ ΑΡΧΕΙΟ:

  --check-only  ΜΟΝΟ HEAD. Ρωτά αν άλλαξε κάτι, ενημερώνει την υγεία, ΔΕΝ κατεβάζει και ΔΕΝ
                αγγίζει το αρχείο. Είναι ο τρόπος που τρέχει στο GitHub Actions, και ο λόγος
                είναι δομικός: ο runner κάνει checkout ΜΟΝΟ ό,τι είναι σε git, και το αρχείο
                (77 MB) είναι εκτός git κατά D-55. Ένας runner που «ενημερώνει» ένα αρχείο που
                δεν έχει θα έγραφε ψέματα στην υγεία. Έτσι λέει ακριβώς αυτό που ξέρει: «η NOAA
                ξαναδημοσίευσε X αρχεία-έτους, το τοπικό αρχείο δεν τα έχει ακόμη».
  πλήρες        Κατεβάζει, κανονικοποιεί, κάνει upsert. Τρέχει ΤΟΠΙΚΑ, εκεί που ζει το αρχείο.

ΧΡΗΣΗ:
  update.py                    # πλήρης ενημέρωση (τοπικά)
  update.py --check-only       # μόνο έλεγχος πηγής (CI)
  update.py --recent-years 2   # μόνο τα 2 τελευταία έτη
  update.py --station X
Έξοδος 0 πάντα όταν το αρχείο έμεινε συνεπές — ακόμη και αν η NOAA έπεσε. Έξοδος 3 μόνο αν
ΤΙΠΟΤΑ δεν μπόρεσε να ελεγχθεί ΚΑΙ δεν υπάρχει προηγούμενη επιτυχία.
"""
from __future__ import annotations

import argparse
import sys
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import backfill as B  # noqa: E402
import ghcnh as G  # noqa: E402


def check_year(station: str, year: int, manifest: dict) -> str:
    """ΜΟΝΟ HEAD: 'unchanged' | 'stale' | 'absent' | 'fail'.

    'stale' = η NOAA έχει νεότερο αρχείο από αυτό που καταγράφει το μητρώο μας. Δεν λέει ότι
    το κατεβάσαμε — λέει ότι ΥΠΑΡΧΕΙ και μας λείπει. Η διαφορά είναι όλη η αξία του τρόπου.
    """
    prev = manifest.get((station, year))
    try:
        h = G.head(G.year_url(station, year))
    except urllib.error.HTTPError as e:
        # 404 σε αρχείο που ΞΕΡΑΜΕ = η πηγή μετακινήθηκε ή κόπηκε: αποτυχία, όχι «απουσία».
        return ("fail" if prev else "absent") if e.code == 404 else "fail"
    except (urllib.error.URLError, OSError):
        return "fail"
    if not prev:
        return "stale"
    # Ίδιος κανόνας με το `backfill.do_year`: ETag ΚΑΙ μέγεθος ΚΑΙ Last-Modified. Το ETag μόνο
    # του δεν πιάνει επανεπεξεργασία που έβγαλε ταυτόσημα bytes.
    if (h.get("etag") and prev.get("etag") == h["etag"]
            and str(prev.get("bytes")) == str(h["bytes"])
            and (prev.get("last_modified") or "") == (h.get("last_modified") or "")):
        return "unchanged"
    return "stale"


def latest_observation(station: str, manifest: dict, prev: dict | None = None) -> str | None:
    """Η τελευταία ΠΑΡΑΤΗΡΗΣΗ (όχι η τελευταία λήψη) που κρατά το αρχείο μας.

    ΑΝ ΤΟ ΑΡΧΕΙΟ ΔΕΝ ΦΑΙΝΕΤΑΙ, ΚΡΑΤΙΕΤΑΙ Η ΤΕΛΕΥΤΑΙΑ ΓΝΩΣΤΗ ΤΙΜΗ. Στο GitHub Actions το αρχείο
    είναι gitignored, άρα αόρατο. Αν επιστρέφαμε `null`, ο ημερήσιος έλεγχος θα έσβηνε με κάθε
    commit την πληροφορία που έγραψε η τοπική ενημέρωση — δηλαδή ο φύλακας θα κατέστρεφε το
    αρχείο υγείας που υποτίθεται ότι συντηρεί. Η τιμή λέει «τι κρατά το αρχείο», και ο έλεγχος
    πηγής δεν έμαθε τίποτα νέο γι' αυτό.
    """
    years = sorted((y for (s, y) in manifest if s == station), reverse=True)
    for y in years[:3]:
        df = G.read_parquet(G.archive_path(station, y))
        if df is not None and len(df):
            return str(df["observed_at"].max())
    return ((prev or {}).get("stations", {}).get(station, {}) or {}).get(
        "latest_source_observation")


# Τα αποτελέσματα που σημαίνουν «η πηγή ΑΠΑΝΤΗΣΕ με αρχείο» (HTTP 200).
REACHED = {"unchanged", "stale", "new", "updated", "skip"}


def source_ok(total: dict) -> bool:
    """Επιτυχής έλεγχος = τουλάχιστον ΕΝΑ αρχείο απάντησε 200 ΚΑΙ καμία αποτυχία.

    Το `absent` (404 σε έτος που δεν είχαμε ποτέ) ΔΕΝ μετρά ως επαφή με την πηγή. Η πρώτη εκδοχή
    το μετρούσε: ένα bucket που μετακινήθηκε θα έδινε 305 × 404 και υγεία `ok`, με `last_success`
    ΤΩΡΑ — δηλαδή ακριβώς το «make old values appear current» που απαγορεύει το brief.
    """
    reached = sum(v for k, v in total.items() if k in REACHED)
    return reached > 0 and total.get("fail", 0) == 0


def health_record(prev: dict, results: dict, *, ok: bool, error: str | None) -> dict:
    now = G.utcnow_iso()
    last_success = now if ok else (prev.get("last_success") if prev else None)
    return {
        "source": f"NOAA/NCEI {G.DATASET} {G.DATASET_VERSION}",
        "mode": "DAILY ARCHIVE UPDATE",
        "note": ("ΑΡΧΕΙΟ, όχι ζωντανή ροή. Μετρημένη καθυστέρηση παρατηρήσεων ~15 ημέρες "
                 "(2026-09-16)."),
        "last_check": now,
        "last_success": last_success,
        "source_status": "ok" if ok else
                         f"SOURCE CHECK FAILED — last successful sync: {last_success or 'ποτέ'}",
        "error": error,
        "last_success_means": ("τελευταίος κύκλος όπου η πηγή απάντησε 200 χωρίς καμία αποτυχία· "
                               "στον έλεγχο πηγής ΔΕΝ σημαίνει ότι το τοπικό αρχείο ενημερώθηκε"),
        "reconciliation": ("HTTP HEAD ανά αρχείο-έτους: ETag + μέγεθος + Last-Modified "
                           "(ΟΧΙ παράθυρο ημερών — βλ. update.py για τη μέτρηση)"),
        "citation_doi": G.DOI,
        "stations": results,
        "citation": G.CITATION.replace("<fetched_at>", now[:10]).replace("<subset>", G.CITATION_SUBSET),
        "licence": G.LICENCE,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--station", default=None)
    ap.add_argument("--check-only", action="store_true",
                    help="μόνο HEAD· δεν κατεβάζει και δεν αγγίζει το αρχείο (CI)")
    ap.add_argument("--recent-years", type=int, default=0,
                    help="0 = όλα τα έτη του μητρώου (πιάνει αναδρομική επανεπεξεργασία)")
    ap.add_argument("--inventory", type=Path, default=G.INVENTORY_OUT)
    ap.add_argument("--health", type=Path, default=G.HEALTH)
    a = ap.parse_args()

    prev = {}
    if a.health.exists():
        import json
        try:
            prev = json.loads(a.health.read_text(encoding="utf-8"))
        except ValueError:
            prev = {}

    rows = B.selected(a.inventory, a.station)
    if not rows:
        print(f"✗ καμία επιλογή στο {a.inventory}", file=sys.stderr)
        return 3

    manifest = G.load_manifest()
    if a.check_only and not manifest:      # χωρίς μητρώο ο έλεγχος δεν συγκρίνει τίποτα, και θα έβγαινε πράσινος
        print(f"✗ λείπει το μητρώο {G.MANIFEST}", file=sys.stderr)
        return 3
    results: dict = {}
    keys = (("unchanged", "stale", "absent", "fail") if a.check_only
            else ("new", "updated", "skip", "absent", "fail"))
    total = {k: 0 for k in keys}

    for r in rows:
        sid = r["station_id"]
        ys = B.years_of(r, None, None)
        if a.recent_years:
            ys = ys[-a.recent_years:]
        per = {k: 0 for k in keys}
        for y in ys:
            res = (check_year(sid, y, manifest) if a.check_only
                   else B.do_year(sid, y, manifest, force=False, dry=False))
            per[res] += 1
            total[res] += 1
        results[sid] = ({
            "checked_years": len(ys),
            # Σχήμα ίδιο με την πλήρη ενημέρωση (brief: new_records / updated_records). Στον
            # έλεγχο πηγής τίποτα δεν εισάγεται, άρα 0 — και το `upstream_changed_not_yet_local`
            # λέει πόσα ΘΑ εισάγονταν.
            "new_records": 0,
            "updated_records": 0,
            "upstream_changed_not_yet_local": per["stale"],
            "unchanged": per["unchanged"],
            # Έτη που η ΑΠΟΓΡΑΦΗ της NOAA δηλώνει αλλά το bucket δεν έχει αρχείο (404). Δεν είναι
            # σφάλμα και δεν κρύβεται: αν κάποτε η NOAA τα γεμίσει, θα γίνουν `stale` και θα
            # φανούν. Γι' αυτό ελέγχονται κάθε φορά αντί να αγνοηθούν μια για πάντα.
            "absent_upstream": per["absent"],
            "failed_records": per["fail"],
            "latest_source_observation": latest_observation(sid, manifest, prev),
        } if a.check_only else {
            "checked_years": len(ys),
            "new_records": per["new"],
            "updated_records": per["updated"],
            "unchanged": per["skip"],
            "failed_records": per["fail"],
            "latest_source_observation": latest_observation(sid, manifest),
        })
        print(f"  {sid:<13} " + "  ".join(f"{k}={v}" for k, v in per.items() if v))

    ok = source_ok(total)
    err = None if ok else (f"{total['fail']} αρχεία-έτους απέτυχαν (σφάλμα ή 404 σε γνωστό αρχείο)"
                           if total["fail"] else "κανένα αρχείο δεν απάντησε 200")

    # Στο --check-only το μητρώο ΔΕΝ αλλάζει: τίποτα δεν κατέβηκε, άρα καμία νέα προέλευση.
    if not a.check_only:
        G.save_manifest(manifest)
    h = health_record(prev, results, ok=ok, error=err)
    # ΤΟ ΠΑΡΑΘΥΡΟ ΔΗΛΩΝΕΤΑΙ. Ένα `ok` πάνω σε 2 έτη ανά σταθμό δεν είναι το ίδιο με `ok` πάνω σε 305
    # αρχεία-έτους· χωρίς αυτό το πεδίο η υγεία θα έλεγε το ίδιο και για τα δύο.
    h["window"] = (f"μερικό: τα τελευταία {a.recent_years} έτη ανά σταθμό" if a.recent_years
                   else "πλήρες: κάθε έτος από το πρώτο της απογραφής ως το τρέχον")
    h["year_files_checked"] = sum(v for k, v in total.items())
    h["mode"] = "DAILY ARCHIVE SOURCE CHECK" if a.check_only else "DAILY ARCHIVE UPDATE"
    if a.check_only:
        h["note"] += (" Αυτός ο κύκλος ήταν ΜΟΝΟ έλεγχος πηγής (HEAD): το τοπικό αρχείο δεν "
                      "άλλαξε και δεν ελέγχθηκε η ύπαρξή του.")
    G.write_json(h, a.health)

    print("σύνολο: " + "  ".join(f"{k}={v}" for k, v in total.items() if v))
    print(f"→ {G.rel(a.health)}  ({'ok' if ok else 'SOURCE CHECK FAILED'})")
    if not ok and not (prev.get("last_success") if prev else None):
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
