#!/usr/bin/env python3
"""
Κατεβάζει ΔΟΡΥΦΟΡΙΚΟ OCEAN COLOUR για τον Θερμαϊκό — χλωροφύλλη, θολότητα, διαφάνεια.

ΓΙΑΤΙ ΥΠΑΡΧΕΙ (2026-09-12). Το `24` §2.28 κατέγραψε ότι **η χλωροφύλλη του μοντέλου πάει
ΑΝΤΙΘΕΤΑ από τη μετρημένη το καλοκαίρι**: διάμεσος οργάνου έναντι μοντέλου, Ιούνιος 2019
**5,90 / 0,56** (10,5×), Ιούλιος **3,61 / 0,30** (12,0×). Το μοντέλο βάζει το ελάχιστό του
ακριβώς τότε που το όργανο είναι στα υψηλότερά του. Και το §2.27 μέτρησε βαθμίδα χλωροφύλλης
**2,6× μέσα σε 7,3 km** — σε τέτοιο πεδίο, σύγκριση από κελί **19,5 km** μακριά δεν είναι
θορυβώδης, είναι **άλλο μέγεθος**.

Το §2.26 μέτρησε επίσης ότι ο **Bloom Risk ΔΕΝ ταξινομεί**. Δεν είχε ποτέ ground truth στη
σωστή κλίμακα. Τώρα μπορεί να έχει.

ΕΠΑΛΗΘΕΥΜΕΝΟ ΠΡΙΝ ΓΡΑΦΤΕΙ (2026-09-12, copernicusmarine 2.4.1, δοκιμαστικά ανοίγματα):
  • OLCI 300 m, Ιούνιος 2024, bbox μυχού: πλέγμα 122×125, ανάλυση **0,2998 km**.
    Στο pixel του σταθμού **10 ημέρες με τιμή από 30**· CHL 1,13–9,73 mg/m³, διάμεσος 2,16.
  • HR mosaic, Ιούλιος 2026, στενό bbox: πλέγμα 108×113, ανάλυση **103 m** (Sentinel-2).
    Τρεις μεταβλητές μαζί — TUR, SPM, CHL — με **17,0 %** ανάκτηση.

ΤΙ ΚΑΤΕΒΑΖΕΙ — τέσσερα επίπεδα, επίτηδες, από το χοντρό στο λεπτό:

  1. `oc-1km-plankton`  multi-sensor 1 km, **1997→**. Το ΜΑΚΡΥ αρχείο: η μόνη σειρά που
                        φτάνει πίσω αρκετά για κλιματολογία και τάση χλωροφύλλης.
  2. `oc-300m-plankton` OLCI 300 m. Η ΚΑΛΥΤΕΡΗ ΙΣΟΡΡΟΠΙΑ κάλυψης/ανάλυσης για τον μυχό.
  3. `oc-300m-transp`   OLCI 300 m, KD490 — διαφάνεια. **Ανεξάρτητος μάρτυρας** για τη
                        θολότητα, που είναι μία από τις τέσσερις παραμέτρους του σταθμού.
  4. `oc-hr-turspmchl`  HR mosaic **103 m**, NRT. TUR + SPM + CHL μαζί, στην κλίμακα που
                        βλέπει πραγματικά τον μυχό και τα πλούμια των ποταμών.

⚠ ΠΡΟΣΟΧΗ ΣΤΙΣ ΜΟΝΑΔΕΣ ΤΗΣ ΘΟΛΟΤΗΤΑΣ — ΚΑΙ ΜΗΝ ΤΟ «ΔΙΟΡΘΩΣΕΙ» ΚΑΝΕΙΣ ΜΕ ΣΥΝΤΕΛΕΣΤΗ.
Ο δορυφόρος δίνει **FNU**· ο αισθητήρας του σταθμού θα δίνει **NTU**. **ΔΕΝ είναι το ίδιο
μέγεθος:** το NTU μετριέται με λευκό φως στις 90° και το FNU με υπέρυθρο στις 90° (ISO 7027).
Και τα δύο βαθμονομούνται σε φορμαζίνη, αλλά σε θολό ή χρωματισμένο νερό — δηλαδή ακριβώς
στον μυχό, που δέχεται τρία ποτάμια — **αποκλίνουν**. Συγκρίνονται ως **δύο σειρές**, ποτέ ως
μία με μετατροπή. Ίδιος κανόνας με το «1 mg/m³ = 1 µg/L» του §2.28, αλλά **αντίστροφος**: εκεί
η ταυτότητα γράφτηκε για να μη διορθωθεί· εδώ η **διαφορά** γράφεται για να μη συγχωνευθεί.

ΣΗΜΑΝΣΗ (docs/80 αρχή A2): το ocean colour είναι **παρατήρηση επιφανείας με κενά** — σύννεφα,
γωνία ήλιου, γλάρος. Ό,τι λέγεται ως παρατήρηση λέγεται ανοιχτά· ό,τι είναι mosaic ή
παρεμβολή δεν σημαίνεται ποτέ σκέτο «ΜΕΤΡΗΣΗ».

ΤΟ ΠΑΡΑΘΥΡΟ NRT (`--recent ΗΜΕΡΕΣ`, live-data Phase 5, owner 2026-09-14). ΜΟΝΟ το `oc-hr-turspmchl` — η άρση
του κανόνα των οπτικών αρχείων αφορά αυτό το προϊόν και κανένα άλλο (το KD490 μένει εκτός). Οι τελευταίες ΗΜΕΡΕΣ
στο `oc-hr-turspmchl/recent/hr_recent.nc`, ίδιο bbox και ίδιο πλέγμα με το μακρύ αρχείο (επαληθευμένο 432×529).
Γράφεται πρώτα σε `.part.nc` και μετονομάζεται μόνο αν το subset πέτυχε: αποτυχία δεν σβήνει το προηγούμενο
παράθυρο. Επεξεργασία: `tools/analysis/hr_latest_view.py`.
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

import copernicusmarine as cm

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_thermaikos import BBOX, have_credentials  # noqa: E402 — ίδιο bbox, ίδιος έλεγχος

OUT = Path(__file__).resolve().parents[2] / "data" / "external" / "copernicus"

JOBS = [
    ("oc-1km-plankton",  "cmems_obs-oc_med_bgc-plankton_my_l3-multi-1km_P1D",
     ["CHL"], "1997-09-01", None),
    ("oc-300m-plankton", "cmems_obs-oc_med_bgc-plankton_my_l3-olci-300m_P1D",
     ["CHL"], "2016-04-01", None),
    ("oc-300m-transp",   "cmems_obs-oc_med_bgc-transp_my_l3-olci-300m_P1D",
     ["KD490"], "2016-04-01", None),
    ("oc-hr-turspmchl",  "cmems_obs_oc_med_bgc_tur-spm-chl_nrt_l3-hr-mosaic_P1D-m",
     ["TUR", "SPM", "CHL"], "2023-01-01", None),
    # ΔΙΑΦΑΝΕΙΑ 1 km ΑΠΟ ΤΟ 1997 — ΠΡΟΣΤΕΘΗΚΕ 2026-09-12. Είναι η **μακρύτερη οπτική σειρά** που
    # μπορεί να αποκτήσει το έργο: 29 έτη. Το KD490 ΔΕΝ είναι θολότητα — είναι **συντελεστής
    # εξασθένησης φωτός** (m⁻¹), και η μόνη οπτική μεταβλητή με **μετρημένη** επικύρωση απέναντι
    # σε δικό μας όργανο (Secchi ΕΚΒΥ, Spearman −0,472, n=113).
    # ΚΑΙ ΜΑΖΙ ΟΙ ΔΕΙΚΤΕΣ ΠΟΙΟΤΗΤΑΣ: μέχρι σήμερα κατεβάζαμε **μόνο τιμές**, άρα δεν είχαμε
    # per-pixel flagging regime για Case-2 νερά. Το `QI_KD490` το κλείνει.
    ("oc-1km-transp",    "cmems_obs-oc_med_bgc-transp_my_l3-multi-1km_P1D",
     ["KD490", "QI_KD490"], "1997-09-01", None),
]


def run(folder: str, dataset_id: str, variables: list[str], start: str,
        end: str | None, *, dry: bool) -> bool:
    out_dir = OUT / folder
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"→ {folder}: {dataset_id}  {start}→{end or 'σήμερα'}  vars={','.join(variables)}",
          flush=True)
    kw = dict(start_datetime=start)
    if end:
        kw["end_datetime"] = end
    try:
        cm.subset(
            dataset_id=dataset_id,
            variables=variables,
            output_directory=str(out_dir),
            overwrite=True,
            dry_run=dry,
            disable_progress_bar=True,
            **kw,
            **BBOX,
        )
        tot = sum(f.stat().st_size for f in out_dir.rglob("*") if f.is_file())
        print(f"   ✓ {tot / 1e6:.0f} MB", flush=True)
        return True
    except Exception as exc:  # noqa: BLE001 — να συνεχίσει στα υπόλοιπα
        print(f"   ✗ {type(exc).__name__}: {str(exc)[:160]}", flush=True)
        return False


HR_JOB = "oc-hr-turspmchl"
RECENT_PATH = OUT / HR_JOB / "recent" / "hr_recent.nc"


def fetch_recent(days: int, *, dry: bool = False) -> Path:
    """Οι τελευταίες `days` ημέρες του HR 100 m στο `RECENT_PATH`. Σηκώνει εξαίρεση σε αποτυχία — ο caller
    αποφασίζει· το προηγούμενο αρχείο μένει ανέγγιχτο γιατί η μετονομασία γίνεται μόνο μετά από επιτυχία."""
    _folder, dataset_id, variables, _start, _end = next(j for j in JOBS if j[0] == HR_JOB)
    end = dt.datetime.now(dt.timezone.utc).date()
    start = end - dt.timedelta(days=days)
    RECENT_PATH.parent.mkdir(parents=True, exist_ok=True)
    part = RECENT_PATH.with_name(RECENT_PATH.stem + ".part.nc")
    print(f"→ {HR_JOB}/recent: {dataset_id}  {start}→{end}  vars={','.join(variables)}", flush=True)
    cm.subset(dataset_id=dataset_id, variables=variables, start_datetime=start.isoformat(),
              end_datetime=end.isoformat(), output_directory=str(part.parent), output_filename=part.name,
              overwrite=True, dry_run=dry, disable_progress_bar=True, **BBOX)
    if dry:
        return RECENT_PATH
    if not part.exists() or part.stat().st_size == 0:
        raise RuntimeError(f"το subset δεν έγραψε το {part.name}")
    part.replace(RECENT_PATH)
    print(f"   ✓ {RECENT_PATH.stat().st_size / 1e6:.1f} MB", flush=True)
    return RECENT_PATH


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", help="κατέβασε μόνο έναν φάκελο")
    ap.add_argument("--recent", type=int, metavar="ΗΜΕΡΕΣ",
                    help=f"μόνο το {HR_JOB}: οι τελευταίες ΗΜΕΡΕΣ στο {HR_JOB}/recent/ (live-data Phase 5)")
    a = ap.parse_args()
    if a.recent is not None and (a.only or a.recent <= 0):
        # Χωρίς αυτό, `--only oc-1km-plankton --recent 21` κατέβαζε ΣΙΩΠΗΛΑ το HR αντί για ό,τι ονομάστηκε.
        ap.error(f"--recent αφορά ΜΟΝΟ το {HR_JOB}, με θετικό πλήθος ημερών — δεν συνδυάζεται με --only")
    if not a.dry_run and not have_credentials():
        print("Λείπουν credentials Copernicus — τρέξε `copernicusmarine login`.")
        return 2
    if a.recent:
        try:
            fetch_recent(a.recent, dry=a.dry_run)
        except Exception as exc:  # noqa: BLE001 — το μήνυμα, όχι traceback· το παλιό παράθυρο μένει
            print(f"   ✗ {type(exc).__name__}: {str(exc)[:160]}", flush=True)
            return 1
        return 0
    jobs = [j for j in JOBS if not a.only or j[0] == a.only]
    ok = sum(run(*j, dry=a.dry_run) for j in jobs)
    print(f"\n{ok}/{len(jobs)} επιτυχή. Έξοδος: {OUT}")
    return 0 if ok == len(jobs) else 1


if __name__ == "__main__":
    sys.exit(main())
