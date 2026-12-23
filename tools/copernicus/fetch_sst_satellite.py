#!/usr/bin/env python3
"""
Κατεβάζει ΔΟΡΥΦΟΡΙΚΟ SST για τον Θερμαϊκό — την πρώτη πηγή που βλέπει τον μυχό.

ΓΙΑΤΙ ΥΠΑΡΧΕΙ (2026-09-08). Μέχρι σήμερα κάθε αριθμός θερμοκρασίας του έργου ήταν είτε
**ΜΟΝΤΕΛΟ** (MEDSEA reanalysis 4,2 km, όπου ο μυχός είναι mask στεριάς και το κοντινότερο
υγρό κελί απέχει 19,5 km) είτε **ΟΛΘ** (21 δειγματοληψίες σε 10 χρόνια, μέσα στη λιμενολεκάνη).
Το docs/24 §2.5 δηλώνει ρητά δύο κενά: «καμία επικύρωση απέναντι σε ανεξάρτητο παρατηρησιακό
SST» και «ο μυχός δεν υπάρχει σε κανένα δεδομένο μας». Τα δορυφορικά προϊόντα του 1 km τα
κλείνουν και τα δύο — και είναι δημόσια, με τον ΙΔΙΟ λογαριασμό Copernicus Marine.

ΕΠΑΛΗΘΕΥΜΕΝΟ (2026-09-08, copernicusmarine 2.4.1, δοκιμαστικό κατέβασμα 3 ημερών):
  Στο πλέγμα του 1 km, το κοντινότερο **υγρό** pixel στη Νέα Παραλία (40,616 N / 22,936 E)
  είναι στα **40,613 N / 22,938 E — ~409 m** (SST 27,37 °C στις 8/7/2024). Το βορειότερο
  υγρό pixel του bbox είναι στους **40,629 N**, δηλαδή ~15 km βορειότερα από το βορειότερο
  κελί του μοντέλου (40,479 N). Οι 4 σταθμοί του ΟΛΘ ΜΕΣΑ στη λιμενολεκάνη παραμένουν
  mask στεριάς ακόμη και στο 1 km — το λιμάνι δεν το βλέπει ούτε ο δορυφόρος.

ΤΙ ΚΑΤΕΒΑΖΕΙ — τρία επίπεδα, επίτηδες:
  1. `sst-med-l3s-nrt`  L3S 1 km, 2008→  ΠΑΡΑΤΗΡΗΣΗ με κενά (σύννεφα) + `quality_level`.
                        Αυτή είναι η τιμή που πλησιάζει περισσότερο σε «μέτρηση»: ραδιόμετρο,
                        χωρίς παρεμβολή. Ό,τι λέγεται ως παρατήρηση, λέγεται από εδώ.
  2. `sst-med-l4-nrt`   L4 1 km, 2008→   ΑΝΑΛΥΣΗ χωρίς κενά (OI παρεμβολή των παραπάνω).
                        Χρήσιμη για συνέχεια (MHW, ημέρες πάνω από κατώφλι) — αλλά είναι
                        **προϊόν παρεμβολής**: δεν σημαίνεται ποτέ σκέτο «ΜΕΤΡΗΣΗ».
  3. `sst-l4-rep`       L4 REP 5 km, 1982→ Επανεπεξεργασμένο, μακρύ αρχείο.
                        Είναι ο ΑΝΕΞΑΡΤΗΤΟΣ έλεγχος της τάσης +0,49 °C/δεκαετία του μοντέλου
                        σε όλη την περίοδο — άλλο σύστημα, ίδια περίοδος.

ΑΛΛΑΓΗ ΠΡΟΪΟΝΤΟΣ (2026-12-22, docs/50 D-61). Το Copernicus αποσύρει στις **2027-01-12** τα δύο NRT
προϊόντα από τα οποία ξεκίνησε το έργο (`…L3S_NRT_OBSERVATIONS_010_012_b`, `…L4_NRT_OBSERVATIONS_010_004_c_V2`).
Τα #1 και #2 εδώ είναι οι διάδοχοί τους: ίδιο πλέγμα, ίδιες μεταβλητές, ίδια περίοδος — η διαφορά μετρήθηκε
(`tools/analysis/sst_product_switch.py`).
⚠ ΤΑ ΠΑΛΙΑ ΑΡΧΕΙΑ ΔΕΝ ΞΑΝΑΚΑΤΕΒΑΙΝΟΥΝ. Οι φάκελοι `sst-l3s-1km/` και `sst-l4-1km/` είναι η είσοδος των s1–s4/f3
και του `sst_shadow.py`. Κανένα job εδώ δεν γράφει πια σε αυτούς, και δεν σβήνονται.

ΠΡΟΣΟΧΗ ΣΤΗ ΣΗΜΑΝΣΗ (docs/80 αρχή A2): το δορυφορικό SST είναι θερμοκρασία **επιφάνειας
(skin/subskin, ~10 µm)**, όχι στο 1 m του node ούτε στο βάθος δειγματοληψίας του ΟΛΘ. Δεν
είναι in-situ. Είναι «ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ» — τρίτη κατηγορία, ούτε ΜΕΤΡΗΣΗ δική μας ούτε
ΜΟΝΤΕΛΟ. Κάθε σύγκριση με το μοντέλο ή με τον ΟΛΘ γράφει τι συγκρίνει.

ΧΡΗΣΗ:
  tools/copernicus/.venv/bin/python tools/copernicus/fetch_sst_satellite.py [--dry-run] [--only l3s|l4|rep]
  tools/copernicus/.venv/bin/python tools/copernicus/fetch_sst_satellite.py --recent 60   # παράθυρο NRT, μόνο L3S
  … --region <slug>   # άλλη περιοχή: μόνο τα δύο NRT, στο data/external/regions/<slug>/copernicus (D-64)

Έξοδος: data/external/copernicus/<φάκελος>/<φάκελος>.{nc,csv} (ΕΚΤΟΣ git, docs/80 §2).

ΤΟ ΠΑΡΑΘΥΡΟ NRT (`--recent ΗΜΕΡΕΣ`). ΜΟΝΟ το L3S: οι τελευταίες ΗΜΕΡΕΣ στο `sst-med-l3s-nrt/recent/recent.nc`,
ίδιο dataset, ίδιες μεταβλητές, ίδιο bbox. Κάθε αρχείο γράφεται πρώτα ως `part_…` και μετονομάζεται μόνο αν το
subset πέτυχε: αποτυχία δεν σβήνει το προηγούμενο. Καταναλωτής: `tools/model/sst_target_history.py` — η μόνη
γέφυρα προς τον predictor και το score του shadow.
"""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import copernicusmarine as cm

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import regions as G  # noqa: E402
from fetch_thermaikos import have_credentials  # noqa: E402

# (dataset_id, variables, φάκελος, start, end, μορφή). NetCDF όπου γίνεται: 9 MB αντί για 1 GB σε CSV.
JOBS: list[tuple[str, list[str], str, str, str | None, str]] = [
    # 1. L3S 1 km — παρατήρηση με κενά. `quality_level` 0–5 (5 = best)· κρατάμε ΚΑΙ το
    #    `sea_surface_temperature` (skin) ΚΑΙ το `adjusted_…` (προσαρμοσμένο σε bulk-like).
    (
        "cmems_obs-sst_med_phy_nrt_l3s-0.01deg_P1D-m",
        ["sea_surface_temperature", "adjusted_sea_surface_temperature", "quality_level"],
        "sst-med-l3s-nrt",
        "2008-01-01",
        None,                   # ως σήμερα
        "netcdf",
    ),
    # 2. L4 1 km — ανάλυση χωρίς κενά. `analysis_error` = η αβεβαιότητα της παρεμβολής,
    #    και είναι υποχρεωτική όπου η τιμή παρουσιάζεται.
    (
        "cmems_obs-sst_med_phy_nrt_l4-0.01deg_P1D-m",
        ["analysed_sst", "analysis_error", "mask"],
        "sst-med-l4-nrt",
        "2008-01-01",
        None,
        "netcdf",
    ),
    # 3. L4 REP 5 km — 1982→, ο μακρύς ανεξάρτητος έλεγχος της τάσης. CSV: το θέλουν έτσι τα s1–s3.
    (
        "cmems_SST_MED_SST_L4_REP_OBSERVATIONS_010_021",
        ["analysed_sst", "analysis_error", "mask"],
        "sst-l4-rep",
        "1982-01-01",
        "2026-08-31",
        "csv",
    ),
]


def subset(dataset_id: str, variables: list[str], target: Path, start: str, end: str, fmt: str, region: G.Region, *, dry: bool) -> None:
    """Ένα subset στο `target`, πρώτα ως `part_…`. Σηκώνει εξαίρεση σε αποτυχία· ό,τι υπήρχε στο `target` μένει."""
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name("part_" + target.name)
    kw = {"netcdf_compression_level": 4} if fmt == "netcdf" else {}
    cm.subset(dataset_id=dataset_id, variables=variables, file_format=fmt,
              output_directory=str(part.parent), output_filename=part.name, overwrite=True, dry_run=dry,
              start_datetime=start, end_datetime=end, disable_progress_bar=True, **kw, **G.bounds(region.cfg["sea"]["box"]))
    if dry:
        return
    if not part.exists() or part.stat().st_size == 0:
        raise RuntimeError(f"το subset δεν έγραψε το {part.name}")
    part.replace(target)
    print(f"   ✓ {target.stat().st_size / 1e6:.1f} MB", flush=True)


def run(dataset_id: str, variables: list[str], folder: str, start: str, end: str | None, fmt: str, region: G.Region, *, dry: bool) -> bool:
    end = end or dt.datetime.now(dt.timezone.utc).date().isoformat()
    print(f"→ {folder}: {dataset_id}  {start}→{end}  vars={','.join(variables)}", flush=True)
    try:
        subset(dataset_id, variables, region.external("copernicus") / folder / f"{folder}.{'nc' if fmt == 'netcdf' else fmt}", start, end, fmt, region, dry=dry)
        return True
    except Exception as exc:  # noqa: BLE001 — να συνεχίσει στα υπόλοιπα
        print(f"   ✗ {type(exc).__name__}: {exc}", flush=True)
        return False


RECENT_JOB = "sst-med-l3s-nrt"
RECENT_L4 = "sst-med-l4-nrt"                 # μόνο με `--recent N --l4`: το θέλει το συμπέρασμα της θάλασσας (D-62)


def fetch_recent(days: int, region: G.Region, *, job: str = RECENT_JOB, dry: bool = False) -> Path:
    """Οι τελευταίες `days` ημέρες ενός προϊόντος στο `<φάκελος>/recent/recent.nc` της περιοχής. Χωρίς `job`: το L3S."""
    dataset_id, variables, _folder, _start, _end, fmt = next(j for j in JOBS if j[2] == job)
    path = region.external("copernicus") / job / "recent" / "recent.nc"
    end = dt.datetime.now(dt.timezone.utc).date()
    start = end - dt.timedelta(days=days)
    print(f"→ {job}/recent: {dataset_id}  {start}→{end}  vars={','.join(variables)}", flush=True)
    subset(dataset_id, variables, path, start.isoformat(), end.isoformat(), fmt, region, dry=dry)
    return path


def main() -> int:
    dry = "--dry-run" in sys.argv
    region = G.load(sys.argv[sys.argv.index("--region") + 1] if "--region" in sys.argv else G.HOME)
    only = None
    if "--only" in sys.argv:
        only = sys.argv[sys.argv.index("--only") + 1]
    recent = None
    if "--recent" in sys.argv:
        arg = sys.argv[sys.argv.index("--recent") + 1:][:1]
        recent = int(arg[0]) if arg and arg[0].isdigit() else 0
        # Όπως στο χρώμα νερού: `--only l4 --recent 60` θα κατέβαζε σιωπηλά L3S αντί για ό,τι ονομάστηκε.
        if only or recent <= 0:
            print(f"✗ --recent θέλει θετικό πλήθος ημερών: {RECENT_JOB}, ή {RECENT_L4} με --l4 — δεν συνδυάζεται με --only",
                  file=sys.stderr)
            return 2
    if not have_credentials():
        print("✗ Λείπουν credentials — τρέξε: tools/copernicus/.venv/bin/copernicusmarine login",
              file=sys.stderr)
        return 2
    if recent:
        try:
            fetch_recent(recent, region, job=RECENT_L4 if "--l4" in sys.argv else RECENT_JOB, dry=dry)
        except Exception as exc:  # noqa: BLE001 — το μήνυμα, όχι traceback· το παλιό παράθυρο μένει
            print(f"   ✗ {type(exc).__name__}: {str(exc)[:160]}", flush=True)
            return 1
        return 0
    ok = total = 0
    for ds, vars_, folder, start, end, fmt in JOBS:
        if only and only not in folder or region.slug != G.HOME and folder not in (RECENT_JOB, RECENT_L4):
            continue                          # το μακρύ REP είναι ο έλεγχος τάσης του Θερμαϊκού
        total += 1
        ok += run(ds, vars_, folder, start, end, fmt, region, dry=dry)
    print(f"\n{ok}/{total} επιτυχή. Έξοδος: {region.external('copernicus')}")
    return 0 if ok == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
