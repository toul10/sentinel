#!/usr/bin/env python3
"""
EFAS v5 — ημερήσια παροχή ποταμού για το κουτί του Θερμαϊκού, έτος προς έτος.

ΓΙΑΤΙ ΕΤΟΣ ΠΡΟΣ ΕΤΟΣ ΚΑΙ ΟΧΙ ΜΕ ΤΗ ΜΙΑ. Το EWDS χρεώνει **ημέρες × ώρες × μεταβλητές ×
εκδόσεις** με όριο **1500 ανά αίτημα**. Μετρημένο, όχι υποτιθέμενο: 366 ημέρες × 4 ώρες = 1464
→ `accepted`· δύο έτη → **403**. Άρα ένα έτος είναι το μεγαλύτερο που χωράει, και χωράει οριακά.

ΤΡΕΙΣ ΠΑΓΙΔΕΣ ΠΟΥ ΗΔΗ ΠΛΗΡΩΘΗΚΑΝ, ΓΡΑΜΜΕΝΕΣ ΩΣΤΕ ΝΑ ΜΗΝ ΞΑΝΑΠΛΗΡΩΘΟΥΝ:
  1. Το `river_discharge_in_the_last_24_hours` **ΔΕΝ υπάρχει στην v5.0** — μόνο στις legacy
     2.0/3.0/3.5. Παίρνουμε 6ωρα και φτιάχνουμε το ημερήσιο μόνοι μας.
  2. Τα `hydrological_model` και `product_type` **δεν είναι πεδία της v5.0** — αν σταλούν, το
     MARS γυρίζει «undefined value : lisflood for parameter HDATE».
  3. Ο `hmonth` είναι **«01»…«12»**, όχι ονόματα μηνών. Με ονόματα, το αίτημα περνά και
     επιστρέφει **λάθος έτος** σιωπηλά.

ΤΟ `upstream_area` ΔΕΝ ΕΙΝΑΙ ΠΡΟΑΙΡΕΤΙΚΟ. Είναι το στατικό πεδίο με το οποίο επιλέγονται τα
κελιά ποταμού **κατά ανάντη λεκάνη** αντί για «πλησιέστερο pixel» — ο ρητός κανόνας του owner.
Χωρίς αυτό, η επιλογή κελιού είναι εικασία.

ΧΡΗΣΗ:
    tools/copernicus/.venv/bin/python tools/efas/fetch_efas.py            # ό,τι λείπει
    tools/copernicus/.venv/bin/python tools/efas/fetch_efas.py 2020 2024  # εύρος ετών
    tools/copernicus/.venv/bin/python tools/efas/fetch_efas.py --recent 45  # παράθυρο → recent/, ΟΧΙ ετήσια
Ιδεμποτενικό: ό,τι υπάρχει ήδη στον δίσκο με μη μηδενικό μέγεθος παραλείπεται. Το `--recent` ξαναγράφει μόνο
τον υποφάκελο `recent/` — τα ετήσια αρχεία είναι παγωμένα εισερχόμενα του River Response.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "external" / "efas"
RC = Path.home() / ".ecmwfdatastoresrc"

BASE = "https://ewds.climate.copernicus.eu/api"
PROC = f"{BASE}/retrieve/v1/processes/efas-historical/execution"
JOBS = f"{BASE}/retrieve/v1/jobs"

# Το κουτί του έργου: Θερμαϊκός + οι λεκάνες των τεσσάρων ποταμών όσο χρειάζεται για να
# πιαστούν οι εκβολές. Σειρά κατά EWDS: [North, West, South, East].
AREA = [41.2, 22.2, 40.3, 23.2]
VERSION = "version_5_0"
YEARS = [str(y) for y in range(1992, 2027)]      # ό,τι δηλώνει το constraints για την v5.0
MONTHS = [f"{m:02d}" for m in range(1, 13)]
DAYS = [f"{d:02d}" for d in range(1, 32)]
TIMES = ["00:00", "06:00", "12:00", "18:00"]
POLL_S = 8
MAX_WAIT_S = 1800


def creds() -> str:
    if not RC.exists():
        sys.exit(f"✗ λείπει το {RC} — χρειάζεται δωρεάν λογαριασμός ECMWF: https://ewds.climate.copernicus.eu/how-to-api")
    for line in RC.read_text().splitlines():
        if line.startswith("key:"):
            return line.split(":", 1)[1].strip()
    sys.exit(f"✗ το {RC} δεν έχει γραμμή `key:`")


def post(url: str, key: str, body: dict | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method="POST" if data else "GET",
                                 headers={"PRIVATE-TOKEN": key,
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return json.loads(e.read() or b"{}") | {"_http": e.code}


def run_job(key: str, inputs: dict, dest: Path) -> bool:
    r = post(PROC, key, {"inputs": inputs})
    job = r.get("jobID")
    if not job:
        print(f"    ✗ απορρίφθηκε: {r.get('title', r)} {str(r.get('detail', ''))[:120]}")
        return False
    t0 = time.time()
    status = "accepted"
    while time.time() - t0 < MAX_WAIT_S:
        status = post(f"{JOBS}/{job}", key).get("status", "?")
        if status in ("successful", "failed"):
            break
        time.sleep(POLL_S)
    if status != "successful":
        res = post(f"{JOBS}/{job}/results", key)
        print(f"    ✗ {status}: {str(res.get('traceback', ''))[:160]}")
        return False
    a = post(f"{JOBS}/{job}/results", key).get("asset", {}).get("value", {})
    href, size = a.get("href"), a.get("file:size")
    if not href:
        print("    ✗ δεν επιστράφηκε σύνδεσμος")
        return False
    tmp = dest.with_suffix(".part")
    urllib.request.urlretrieve(href, tmp)
    tmp.rename(dest)
    got = dest.stat().st_size
    if size and got != size:
        print(f"    ⚠ μέγεθος {got} ≠ δηλωμένο {size}")
    print(f"    ✓ {got / 1048576:.2f} MB  ({time.time() - t0:.0f}s)")
    return True


# ── ΤΟ ΠΑΡΑΘΥΡΟ ΤΩΝ ΤΕΛΕΥΤΑΙΩΝ ΗΜΕΡΩΝ (live-data Phase 7, owner 2026-09-14) ─────────────────────────────────────
# ΠΟΤΕ στα ετήσια αρχεία: τα `efas_v5_discharge6h_*.nc` είναι παγωμένα με sha256 στο manifest του River Response
# (`river_response.py` freeze, `rr_v2_series.py` series_manifest). Γι' αυτό ξεχωριστός υποφάκελος ΚΑΙ όνομα έξω από το
# μοτίβο `efas_v5_discharge6h_*` — ούτε ένα μελλοντικό αναδρομικό glob δεν τα μπερδεύει.
RECENT_DIR = OUT / "recent"


def recent_path(year: str) -> Path:
    return RECENT_DIR / f"efas_v5_recentwindow_{year}.nc"


def fetch_recent(days: int) -> list[Path]:
    """Οι τελευταίες `days` ημέρες ως ένα αίτημα ανά έτος (μήνες του παραθύρου × 31 ημέρες × 4 ώρες ≤ 1500). Ό,τι
    ζητηθεί πέρα από τη διαθεσιμότητα το EWDS το αγνοεί· το κόψιμο στο παράθυρο γίνεται στην επεξεργασία. Γράφει
    `.part` και μετονομάζει μόνο μετά από επιτυχία — αποτυχία δεν σβήνει το προηγούμενο παράθυρο."""
    import datetime as dt
    key = creds()
    RECENT_DIR.mkdir(parents=True, exist_ok=True)
    end = dt.datetime.now(dt.timezone.utc).date()
    span = [end - dt.timedelta(days=i) for i in range(days + 1)]
    by_year: dict[str, set[str]] = {}
    for d in span:
        by_year.setdefault(str(d.year), set()).add(f"{d.month:02d}")
    base = {"system_version": VERSION, "model_levels": "surface_level",
            "data_format": "netcdf", "download_format": "unarchived", "area": AREA}
    out = []
    for y, months in sorted(by_year.items()):
        dest = recent_path(y)
        print(f"· παράθυρο {y}: μήνες {sorted(months)}")
        tmp = dest.with_name(dest.stem + ".next.nc")
        if not run_job(key, base | {"variable": "river_discharge_in_the_last_6_hours", "hyear": [y],
                                    "hmonth": sorted(months), "hday": DAYS, "time": TIMES}, tmp):
            raise RuntimeError(f"το αίτημα του παραθύρου {y} απέτυχε")
        tmp.replace(dest)
        out.append(dest)
    for old in RECENT_DIR.glob("efas_v5_recentwindow_*.nc"):
        if old not in out:
            old.unlink()
    return out


def main() -> int:
    # Λάθος σημαία («--recent45», «-recent 45») ΔΕΝ πέφτει σιωπηλά στο εύρος ετών — εκεί θα γινόταν κενή λίστα.
    if len(sys.argv) > 1 and sys.argv[1].startswith("-") and not (len(sys.argv) == 3 and sys.argv[1] == "--recent"):
        print(f"✗ άγνωστη χρήση {sys.argv[1:]} — «--recent ΗΜΕΡΕΣ» ή «ΑΠΟ ΕΩΣ» (έτη)")
        return 2
    if len(sys.argv) == 3 and sys.argv[1] == "--recent":
        try:
            fetch_recent(int(sys.argv[2]))
        except (RuntimeError, ValueError) as exc:
            print(f"✗ {exc} — το προηγούμενο παράθυρο μένει")
            return 1
        return 0
    key = creds()
    OUT.mkdir(parents=True, exist_ok=True)
    years = YEARS
    if len(sys.argv) == 3:
        years = [y for y in YEARS if sys.argv[1] <= y <= sys.argv[2]]

    base = {"system_version": VERSION, "model_levels": "surface_level",
            "data_format": "netcdf", "download_format": "unarchived", "area": AREA}

    # ── το στατικό πεδίο πρώτα: χωρίς αυτό δεν επιλέγονται σωστά τα κελιά ─────────────
    ua = OUT / "efas_v5_upstream_area.nc"
    if ua.exists() and ua.stat().st_size:
        print(f"· upstream_area — υπάρχει ({ua.stat().st_size / 1024:.0f} KB)")
    else:
        print("· upstream_area")
        run_job(key, base | {"variable": "upstream_area", "hyear": ["2024"],
                             "hmonth": ["01"], "hday": ["01"], "time": ["00:00"]}, ua)

    ok = skip = fail = 0
    for y in years:
        dest = OUT / f"efas_v5_discharge6h_{y}.nc"
        if dest.exists() and dest.stat().st_size:
            skip += 1
            continue
        print(f"· {y}")
        if run_job(key, base | {"variable": "river_discharge_in_the_last_6_hours",
                                "hyear": [y], "hmonth": MONTHS, "hday": DAYS,
                                "time": TIMES}, dest):
            ok += 1
        else:
            fail += 1

    tot = sum(f.stat().st_size for f in OUT.glob("*.nc"))
    print(f"\n{ok} νέα · {skip} υπήρχαν · {fail} απέτυχαν · "
          f"σύνολο {tot / 1048576:.0f} MB σε {len(list(OUT.glob('*.nc')))} αρχεία")
    return 1 if fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
