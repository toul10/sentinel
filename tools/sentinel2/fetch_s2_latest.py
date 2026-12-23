#!/usr/bin/env python3
"""
SENTINEL-2 — ΤΕΛΕΥΤΑΙΑ ΚΑΘΑΡΗ ΕΙΚΟΝΑ ΦΥΣΙΚΩΝ ΧΡΩΜΑΤΩΝ ΤΟΥ ΕΣΩΤΕΡΙΚΟΥ ΘΕΡΜΑΪΚΟΥ (live-data Phase 4, owner 2026-09-14).

ΤΙ ΕΙΝΑΙ: **ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ** μιας στιγμής — το `TCI` (true colour image) του προϊόντος Sentinel-2
Level-2A του ESA, όπως το αποδίδει το ίδιο το προϊόν. Όχι μέτρηση ποιότητας νερού: από την εικόνα ΔΕΝ βγαίνει
θολότητα, χλωροφύλλη ή άνθιση — αυτά είναι άλλο προϊόν, άλλη φάση.

ΚΑΝΑΛΙ: STAC του Earth Search (Element 84) πάνω στο AWS Open Data — τα ίδια προϊόντα L2A του ESA ως
Cloud-Optimized GeoTIFF, **χωρίς credentials**. Διαβάζεται μόνο το παράθυρο του κόλπου (HTTP range), όχι το tile.
Το CDSE (επίσημη διανομή) θέλει λογαριασμό για κατέβασμα — δεν υπάρχει· το STAC του CDSE ρωτιέται ΜΟΝΟ για
διασταύρωση ταυτότητας (ίδια λήψη, ίδιο tile) και γράφεται στο `_meta`.

ΚΑΝΟΝΑΣ ΕΠΙΛΟΓΗΣ (γραμμένος, ελέγξιμος):
  1. Λήψεις των τελευταίων LOOKBACK_DAYS ημερών που τέμνουν το κουτί GULF (`app/src/lib/ui/geo.ts`).
  2. Ομαδοποίηση ανά **datatake** (`s2:datatake_id`). Ένα mosaic γίνεται ΜΟΝΟ από tiles του ΙΔΙΟΥ datatake —
     ποτέ δύο διαφορετικές στιγμές σε μία εικόνα (θα ήταν σύνθεση που παρουσιάζεται ως παρατήρηση).
     Ο κόλπος πέφτει σε δύο tiles (34TFK ως ~40,65 Β, 34TFL από ~40,54 Β): datatake που δεν καλύπτει
     ΟΛΟ το κουτί απορρίπτεται.
  3. Από το νεότερο προς το παλαιότερο: η σκηνή ταξινόμησης (SCL, 20 m) ξαναπροβάλλεται στο κουτί και
     μετριέται ΜΕΣΑ ΣΤΟ ΚΟΥΤΙ — όχι το `eo:cloud_cover` του tile (110 km). Γίνεται δεκτή αν
     χωρίς δεδομένα ≤ MAX_NODATA_PCT % ΚΑΙ σύννεφο + σκιά σύννεφου + cirrus ≤ MAX_CLOUD_PCT % των έγκυρων pixels.
  4. Η πρώτη δεκτή γίνεται η εικόνα. Οι απορριφθείσες νεότερες γράφονται με τον λόγο τους.

ΠΡΟΒΟΛΗ: ισορθογώνια lon/lat με διόρθωση cos(φ) — Η ΙΔΙΑ με το `geo.ts` `box()`/`xy()`, ώστε οι σημάνσεις της
σελίδας να μπαίνουν πάνω στην εικόνα με τα υπάρχοντα μαθηματικά. Αναδειγματοληψία average από το overview 20 m.

Έξοδοι:
  data/derived/sentinel2_latest.json          — `_meta` (προέλευση, λήψη, κανόνας, μετρήσεις SCL, άδεια, αρχεία)
  app/public/sat/s2-<YYYYMMDD>-<πλάτος>.webp  — δύο πλάτη· τα παλιά `s2-*.webp` του φακέλου σβήνονται

ΔΙΚΟ ΤΟΥ VENV (το rasterio φέρνει GDAL, ~145 MB — όχι στο κοινό `tools/copernicus/.venv`):
  python3 -m venv tools/sentinel2/.venv && tools/sentinel2/.venv/bin/python3 -m pip install -r tools/sentinel2/requirements.txt
Φτιάχτηκε με Python 3.14 (macOS arm64). Το deploy χτίζει μόνο ό,τι είναι στο repo, άρα το `sentinel2_latest.json` και
οι εικόνες του `app/public/sat/` φαίνονται στο site ΜΟΝΟ αν γίνουν commit — αλλιώς η αρχική δείχνει «Μη διαθέσιμο».
Από 2026-11-02 το τρέχει καθημερινά το `.github/workflows/live-refresh.yml` (δικό του venv και εκεί), που κάνει το commit.

Τρέξιμο:
  tools/sentinel2/.venv/bin/python3 tools/sentinel2/fetch_s2_latest.py             # λήψη + αρχεία
  tools/sentinel2/.venv/bin/python3 tools/sentinel2/fetch_s2_latest.py --dry-run   # μόνο αναζήτηση + ομάδες
Exit: 2 καμία λήψη · 3 κανένα datatake που καλύπτει το κουτί · 4 κανένα δεκτό · 5 δεκτή εικόνα αλλά απορριφθέν κάδρο
(στα 4 και 5 τα προηγούμενα αρχεία μένουν όπως είναι).
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import requests
import rasterio
from PIL import Image
from rasterio.transform import from_bounds
from rasterio.warp import Resampling, reproject
from shapely.geometry import box as sbox
from shapely.geometry import shape
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[2]
META_OUT = ROOT / "data" / "derived" / "sentinel2_latest.json"
IMG_DIR = ROOT / "app" / "public" / "sat"

STAC = "https://earth-search.aws.element84.com/v1"
CDSE_STAC = "https://stac.dataspace.copernicus.eu/v1"
COLLECTION = "sentinel-2-l2a"
LOOKBACK_DAYS = 30
MAX_NODATA_PCT = 1.0
MAX_CLOUD_PCT = 10.0
MAX_EVALUATED = 8
WIDTHS = (1600, 800)
# Το ΚΑΔΡΟ του χάρτη (SATFRAME, D-57): ίδιο datatake με την εικόνα του κόλπου, ευρύτερη έκταση. 2800 px ≈ 29 m/px
# για οθόνες υπολογιστή, 1400 px για κινητό. Γίνεται δεκτό μόνο αν μέσα στο κάδρο τα «χωρίς δεδομένα» ≤ MAX_NODATA_PCT·
# αλλιώς ο χάρτης μένει με την εικόνα του κόλπου — ποτέ κάδρο με τρύπες.
FRAME_WIDTHS = (2800, 1400)
WEBP_QUALITY = 80

# Κλάσεις SCL του L2A (ESA Sen2Cor): 0 no data · 3 σκιά σύννεφου · 6 νερό · 8/9 σύννεφο μέτριας/υψηλής
# πιθανότητας · 10 λεπτό cirrus.
SCL_NODATA, SCL_WATER = 0, 6
SCL_CLOUD = (3, 8, 9, 10)
SCL_NAME = {0: "no data", 1: "saturated/defective", 2: "dark area", 3: "cloud shadow", 4: "vegetation",
            5: "not vegetated", 6: "water", 7: "unclassified", 8: "cloud medium", 9: "cloud high",
            10: "thin cirrus", 11: "snow/ice"}

GDAL_ENV = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", AWS_NO_SIGN_REQUEST="YES",
                CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", GDAL_HTTP_MAX_RETRY="3", GDAL_HTTP_RETRY_DELAY="2")


def read_ts_numbers(rel: str, pattern: str, n: int) -> list[float]:
    txt = (ROOT / rel).read_text(encoding="utf-8")
    m = re.search(pattern, txt)
    if not m:
        raise SystemExit(f"fetch_s2: δεν βρέθηκε `{pattern}` στο {rel}")
    vals = [float(x) for x in m.groups()]
    assert len(vals) == n
    return vals


def gulf_box() -> dict:
    """Το κουτί της σελίδας από το `geo.ts` — μία πηγή αλήθειας, όχι δεύτερο αντίγραφο."""
    w, e, s, n = read_ts_numbers("app/src/lib/ui/geo.ts",
                                 r"export const GULF = box\(\s*([0-9.]+),\s*([0-9.]+),\s*([0-9.]+),\s*([0-9.]+)\s*\)", 4)
    return {"west": w, "east": e, "south": s, "north": n}


def frame_box() -> dict:
    """Το κάδρο του χάρτη από το `geo.ts` (SATFRAME)."""
    w, e, s, n = read_ts_numbers("app/src/lib/ui/geo.ts",
                                 r"export const SATFRAME = box\(\s*([0-9.]+),\s*([0-9.]+),\s*([0-9.]+),\s*([0-9.]+)\s*\)", 4)
    return {"west": w, "east": e, "south": s, "north": n}


def site() -> tuple[float, float]:
    txt = (ROOT / "app" / "src" / "lib" / "config.ts").read_text(encoding="utf-8")
    lat, lon = re.search(r"\blat:\s*([0-9.]+)", txt), re.search(r"\blon:\s*([0-9.]+)", txt)
    if not lat or not lon:
        raise SystemExit("fetch_s2: δεν βρέθηκε SITE.lat/lon στο app/src/lib/config.ts")
    return float(lat.group(1)), float(lon.group(1))


def grid(b: dict, width: int) -> tuple[int, int]:
    """Ίδιος τύπος με το `box()` του geo.ts: ύψος από την αναλογία με διόρθωση cos(φ) στο μέσο πλάτος."""
    k = math.cos(math.radians((b["south"] + b["north"]) / 2))
    return width, round(width * (b["north"] - b["south"]) / ((b["east"] - b["west"]) * k))


def km(a_lat, a_lon, b_lat, b_lon) -> float:
    p1, p2 = math.radians(a_lat), math.radians(b_lat)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(b_lon - a_lon) / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(h))


def stac_search(b: dict, start: dt.datetime, end: dt.datetime) -> list[dict]:
    body = {"collections": [COLLECTION], "bbox": [b["west"], b["south"], b["east"], b["north"]],
            "datetime": f"{start:%Y-%m-%dT%H:%M:%SZ}/{end:%Y-%m-%dT%H:%M:%SZ}", "limit": 100,
            "sortby": [{"field": "properties.datetime", "direction": "desc"}]}
    r = requests.post(f"{STAC}/search", json=body, timeout=60)
    r.raise_for_status()
    j = r.json()
    # Το Earth Search δίνει `next` link ακόμη και στην τελευταία σελίδα — μετράει μόνο αν γέμισε το όριο.
    if len(j.get("features", [])) >= body["limit"] and any(l.get("rel") == "next" for l in j.get("links", [])):
        print("fetch_s2: ⚠ η αναζήτηση έχει κι άλλη σελίδα — κρατιούνται οι 100 νεότερες", file=sys.stderr)
    return j.get("features", [])


def datatakes(items: list[dict], b: dict) -> list[dict]:
    """Ομάδες ανά datatake, ένα item ανά tile (το νεότερο `created`), με έλεγχο κάλυψης του κουτιού."""
    target = sbox(b["west"], b["south"], b["east"], b["north"])
    groups: dict[str, dict[str, dict]] = {}
    for it in items:
        p = it["properties"]
        dtk, tile = p.get("s2:datatake_id"), p.get("s2:mgrs_tile") or p.get("grid:code")
        if not dtk or not tile:
            continue
        cur = groups.setdefault(dtk, {}).get(tile)
        if cur is None or p.get("created", "") > cur["properties"].get("created", ""):
            groups[dtk][tile] = it
    out = []
    for dtk, tiles in groups.items():
        its = list(tiles.values())
        union = unary_union([shape(i["geometry"]) for i in its])
        covered = union.buffer(1e-6).contains(target)
        out.append({"datatake": dtk, "items": sorted(its, key=lambda i: i["properties"]["datetime"]),
                    "datetime": min(i["properties"]["datetime"] for i in its), "covers_box": covered,
                    "tiles": sorted(tiles)})
    return sorted(out, key=lambda g: g["datetime"], reverse=True)


def warp_into(href: str, dst: np.ndarray, b: dict, *, bands, resampling, overview_level=None) -> None:
    """Ξαναπροβάλλει ένα COG στο πλέγμα του κουτιού ΜΟΝΟ όπου το `dst` είναι ακόμη κενό (0) — mosaic ίδιου datatake."""
    h, w = dst.shape[-2:]
    transform = from_bounds(b["west"], b["south"], b["east"], b["north"], w, h)
    tmp = np.zeros_like(dst)
    opts = {} if overview_level is None else {"overview_level": overview_level}
    with rasterio.open(href, **opts) as src:
        reproject(source=rasterio.band(src, bands), destination=tmp, src_nodata=0, dst_nodata=0,
                  dst_transform=transform, dst_crs="EPSG:4326", resampling=resampling)
    empty = (dst == 0).all(axis=0) if dst.ndim == 3 else (dst == 0)
    if dst.ndim == 3:
        dst[:, empty] = tmp[:, empty]
    else:
        dst[empty] = tmp[empty]


def scl_stats(group: dict, b: dict, width: int, s_lat: float, s_lon: float) -> dict:
    w, h = grid(b, width)
    scl = np.zeros((h, w), dtype=np.uint8)
    for it in group["items"]:
        warp_into(it["assets"]["scl"]["href"], scl, b, bands=1, resampling=Resampling.nearest)
    total = scl.size
    valid = scl != SCL_NODATA
    nvalid = int(valid.sum())
    cloud = int(np.isin(scl, SCL_CLOUD).sum())
    water = int((scl == SCL_WATER).sum())
    # Το pixel του σημείου αναφοράς και το κοντινότερο pixel νερού (κέντρα pixels, haversine).
    col = int((s_lon - b["west"]) / (b["east"] - b["west"]) * w)
    row = int((b["north"] - s_lat) / (b["north"] - b["south"]) * h)
    at_point = int(scl[row, col]) if 0 <= row < h and 0 <= col < w else None
    rr, cc = np.nonzero(scl == SCL_WATER)
    nearest_water_m = None
    if rr.size:
        lats = b["north"] - (rr + 0.5) / h * (b["north"] - b["south"])
        lons = b["west"] + (cc + 0.5) / w * (b["east"] - b["west"])
        d = np.hypot((lats - s_lat) * 111.195, (lons - s_lon) * 111.195 * math.cos(math.radians(s_lat)))
        i = int(d.argmin())
        nearest_water_m = round(km(s_lat, s_lon, float(lats[i]), float(lons[i])) * 1000)
    return {
        "grid_px": [w, h],
        "nodata_pct": round(100 * (total - nvalid) / total, 2),
        "cloud_shadow_cirrus_pct_of_valid": round(100 * cloud / nvalid, 2) if nvalid else None,
        "water_pct_of_valid": round(100 * water / nvalid, 2) if nvalid else None,
        "scl_at_reference_point": {"class": at_point, "name": SCL_NAME.get(at_point)} if at_point is not None else None,
        "nearest_water_pixel_m": nearest_water_m,
    }


def cdse_crosscheck(group: dict, b: dict) -> list[dict] | None:
    """Ίδια λήψη στο CDSE (επίσημη διανομή); Ταύτιση με την ώρα έναρξης του datatake και το tile."""
    m = re.search(r"_(\d{8}T\d{6})_", group["datatake"])
    if not m:
        return None
    t = dt.datetime.strptime(m.group(1), "%Y%m%dT%H%M%S")
    body = {"collections": [COLLECTION], "bbox": [b["west"], b["south"], b["east"], b["north"]],
            "datetime": f"{t - dt.timedelta(minutes=1):%Y-%m-%dT%H:%M:%SZ}/{t + dt.timedelta(minutes=30):%Y-%m-%dT%H:%M:%SZ}", "limit": 20}
    try:
        r = requests.post(f"{CDSE_STAC}/search", json=body, timeout=60)
        r.raise_for_status()
    except requests.RequestException as e:
        print(f"fetch_s2: διασταύρωση CDSE απέτυχε ({e}) — γράφεται null", file=sys.stderr)
        return None
    tiles = {x.replace("MGRS-", "") for x in group["tiles"]}
    out = []
    for f in r.json().get("features", []):
        tile = (f["properties"].get("grid:code") or "").replace("MGRS-", "")
        if m.group(1) in f["id"] and tile in tiles:
            out.append({"id": f["id"], "tile": tile, "eo_cloud_cover": f["properties"].get("eo:cloud_cover")})
    return sorted(out, key=lambda x: x["tile"])


def iso_z(s: str) -> str:
    """STAC δίνει μικροδευτερόλεπτα (…21.394000Z)· η σελίδα θέλει ISO που διαβάζει κάθε Date.parse."""
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    b = gulf_box()
    s_lat, s_lon = site()
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    items = stac_search(b, now - dt.timedelta(days=LOOKBACK_DAYS), now)
    print(f"{COLLECTION}: {len(items)} items σε {LOOKBACK_DAYS} ημέρες, κουτί {b}")
    if not items:
        print("fetch_s2: καμία λήψη στο παράθυρο", file=sys.stderr)
        return 2
    groups = datatakes(items, b)
    for g in groups[:12]:
        print(f"  {g['datetime'][:19]} {g['datatake']} tiles={','.join(g['tiles'])} καλύπτει κουτί={g['covers_box']}")
    full = [g for g in groups if g["covers_box"]]
    if not full:
        print("fetch_s2: κανένα datatake δεν καλύπτει όλο το κουτί", file=sys.stderr)
        return 3
    if args.dry_run:
        return 0

    evaluated, chosen = [], None
    with rasterio.Env(**GDAL_ENV):
        for g in full[:MAX_EVALUATED]:
            st = scl_stats(g, b, WIDTHS[0], s_lat, s_lon)
            ok = st["nodata_pct"] <= MAX_NODATA_PCT and (st["cloud_shadow_cirrus_pct_of_valid"] or 0) <= MAX_CLOUD_PCT \
                and st["cloud_shadow_cirrus_pct_of_valid"] is not None
            reason = None if ok else (
                f"χωρίς δεδομένα {st['nodata_pct']} % > {MAX_NODATA_PCT} %" if st["nodata_pct"] > MAX_NODATA_PCT
                else f"σύννεφο/σκιά/cirrus {st['cloud_shadow_cirrus_pct_of_valid']} % > {MAX_CLOUD_PCT} %")
            evaluated.append({"datatake": g["datatake"], "acquired_at": iso_z(g["datetime"]), "tiles": g["tiles"],
                              "accepted": ok, "reason": reason, **{k: st[k] for k in ("nodata_pct", "cloud_shadow_cirrus_pct_of_valid")}})
            print(f"  SCL {g['datetime'][:19]}: nodata {st['nodata_pct']} % · cloud {st['cloud_shadow_cirrus_pct_of_valid']} % → {'ΔΕΚΤΗ' if ok else 'απόρριψη: ' + reason}")
            if ok:
                chosen = (g, st)
                break
        if not chosen:
            print("fetch_s2: καμία δεκτή λήψη — τα προηγούμενα αρχεία μένουν όπως είναι", file=sys.stderr)
            return 4

        g, st = chosen
        w, h = grid(b, WIDTHS[0])
        rgb = np.zeros((3, h, w), dtype=np.uint8)
        for it in g["items"]:
            warp_into(it["assets"]["visual"]["href"], rgb, b, bands=[1, 2, 3], resampling=Resampling.average, overview_level=0)

        # ── ΚΑΔΡΟ ΧΑΡΤΗ: ίδιο datatake, ευρύτερη έκταση ────────────────────────────────────────────────────
        fb = frame_box()
        frame = None
        t0 = dt.datetime.fromisoformat(g["datetime"].replace("Z", "+00:00"))
        fitems = stac_search(fb, t0 - dt.timedelta(hours=2), t0 + dt.timedelta(hours=2))
        fgroup = next((x for x in datatakes(fitems, fb) if x["datatake"] == g["datatake"]), None)
        if fgroup is None or not fgroup["covers_box"]:
            frame = {"accepted": False, "reason": "το ίδιο datatake δεν καλύπτει όλο το κάδρο", "bbox": fb}
        else:
            fst = scl_stats(fgroup, fb, FRAME_WIDTHS[1], s_lat, s_lon)
            if fst["nodata_pct"] > MAX_NODATA_PCT:
                frame = {"accepted": False, "reason": f"χωρίς δεδομένα {fst['nodata_pct']} % > {MAX_NODATA_PCT} % στο κάδρο",
                         "bbox": fb, "scl_in_frame": fst}
            else:
                fw, fh = grid(fb, FRAME_WIDTHS[0])
                frgb = np.zeros((3, fh, fw), dtype=np.uint8)
                for it in fgroup["items"]:
                    warp_into(it["assets"]["visual"]["href"], frgb, fb, bands=[1, 2, 3],
                              resampling=Resampling.average, overview_level=0)
                frame = {"accepted": True, "bbox": fb, "scl_in_frame": fst, "rgb": frgb,
                         "tiles": fgroup["tiles"]}
        print(f"  κάδρο χάρτη {fb}: {'ΔΕΚΤΟ' if frame['accepted'] else 'απόρριψη: ' + frame['reason']}")
        if not frame["accepted"]:
            # ΕΙΚΟΝΑ ΚΑΙ ΚΑΔΡΟ ΑΛΛΑΖΟΥΝ ΜΑΖΙ Ή ΚΑΘΟΛΟΥ (D-57: ίδια λήψη). Μέχρι 2026-11-02 η νέα εικόνα γραφόταν και τα
            # παλιά `s2frame-*` σβήνονταν ΚΑΙ με απορριφθέν κάδρο: ο χάρτης έπεφτε σε «μπάλωμα» και το test του D-57 έσπαγε.
            print("fetch_s2: το κάδρο της δεκτής λήψης απορρίφθηκε — τα προηγούμενα αρχεία (εικόνα + κάδρο) μένουν",
                  file=sys.stderr)
            return 5

    day = g["datetime"][:10].replace("-", "")
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    img = Image.fromarray(np.transpose(rgb, (1, 2, 0)), "RGB")
    files = []
    new_names = set()
    for width in WIDTHS:
        ww, hh = grid(b, width)
        out = IMG_DIR / f"s2-{day}-{width}.webp"
        (img if width == WIDTHS[0] else img.resize((ww, hh), Image.Resampling.LANCZOS)).save(out, "WEBP", quality=WEBP_QUALITY, method=6)
        new_names.add(out.name)
        files.append({"path": f"/sat/{out.name}", "width": ww, "height": hh, "bytes": out.stat().st_size, "sha256": sha256(out)})
    frame_files = []
    if frame and frame["accepted"]:
        fimg = Image.fromarray(np.transpose(frame.pop("rgb"), (1, 2, 0)), "RGB")
        for width in FRAME_WIDTHS:
            ww, hh = grid(frame["bbox"], width)
            out = IMG_DIR / f"s2frame-{day}-{width}.webp"
            (fimg if width == FRAME_WIDTHS[0] else fimg.resize((ww, hh), Image.Resampling.LANCZOS)).save(
                out, "WEBP", quality=WEBP_QUALITY, method=6)
            new_names.add(out.name)
            frame_files.append({"path": f"/sat/{out.name}", "width": ww, "height": hh,
                                "bytes": out.stat().st_size, "sha256": sha256(out)})
    for old in list(IMG_DIR.glob("s2-*.webp")) + list(IMG_DIR.glob("s2frame-*.webp")):
        if old.name not in new_names:
            old.unlink()

    first = g["items"][0]["properties"]
    year = g["datetime"][:4]
    px_m = round((b["east"] - b["west"]) / w * 111195 * math.cos(math.radians((b["south"] + b["north"]) / 2)), 1)
    doc = {
        "_meta": {
            "generator": "tools/sentinel2/fetch_s2_latest.py",
            "source_type": "satellite",
            "mission": "Copernicus Sentinel-2",
            "platform": first.get("platform"),
            "instrument": "MSI",
            "product": "Sentinel-2 Level-2A (ESA), TCI — true colour image",
            "processing_baseline": first.get("s2:processing_baseline"),
            "datatake_id": g["datatake"],
            "acquired_at": iso_z(g["datetime"]),
            "tiles": [{"tile": (i["properties"].get("s2:mgrs_tile") or i["properties"].get("grid:code") or "").replace("MGRS-", "") or None,
                       "item_id": i["id"], "datetime": iso_z(i["properties"]["datetime"]),
                       "tile_eo_cloud_cover": i["properties"].get("eo:cloud_cover"),
                       "tci_href": i["assets"]["visual"]["href"], "scl_href": i["assets"]["scl"]["href"]} for i in g["items"]],
            "catalogue": f"{STAC} (Element 84 Earth Search, AWS Open Data — COG των προϊόντων ESA)",
            "cdse_crosscheck": cdse_crosscheck(g, b),
            "fetched_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "bbox": b,
            "bbox_from": "app/src/lib/ui/geo.ts GULF",
            "projection": "ισορθογώνια lon/lat με διόρθωση cos(φ) στο μέσο πλάτος — ίδια με geo.ts box()/xy()",
            "pixel_size_m_approx": px_m,
            "resampling": "average από το overview 20 m του TCI· καμία δική μας διόρθωση χρώματος",
            "reference_point": {"lat": s_lat, "lon": s_lon, "from": "app/src/lib/config.ts SITE"},
            "scl_in_box": st,
            "selection_rule": {
                "lookback_days": LOOKBACK_DAYS, "max_nodata_pct": MAX_NODATA_PCT, "max_cloud_shadow_cirrus_pct": MAX_CLOUD_PCT,
                "scl_cloud_classes": list(SCL_CLOUD),
                "text": "νεότερο datatake που καλύπτει όλο το κουτί με tiles του ίδιου datatake· σύννεφο μετρημένο από το SCL μέσα στο κουτί",
            },
            "evaluated": evaluated,
            "files": files,
            "frame": ({
                "bbox": frame["bbox"], "bbox_from": "app/src/lib/ui/geo.ts SATFRAME",
                "purpose": "δορυφορική βάση του /map (D-57) — ίδιο datatake με την εικόνα του κόλπου",
                "tiles": frame["tiles"], "scl_in_frame": frame["scl_in_frame"], "files": frame_files,
                "pixel_size_m_approx": round((frame["bbox"]["east"] - frame["bbox"]["west"]) / FRAME_WIDTHS[0] * 111195
                                             * math.cos(math.radians((frame["bbox"]["south"] + frame["bbox"]["north"]) / 2)), 1),
            } if frame and frame["accepted"] else {"accepted": False, "reason": (frame or {}).get("reason", "δεν υπολογίστηκε"),
                                                   "bbox": frame_box()}),
            "licence": "Copernicus Sentinel data — Sentinel Data Legal Notice (ελεύθερη, πλήρης και ανοιχτή πρόσβαση): https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice",
            "attribution": f"Contains modified Copernicus Sentinel data {year}",
            "not_measuring": "Εικόνα φυσικών χρωμάτων. Δεν μετρά θολότητα, χλωροφύλλη, άνθιση ή ποιότητα νερού.",
        }
    }
    META_OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"→ {META_OUT.relative_to(ROOT)} · {', '.join(f['path'] + ' ' + str(f['bytes']) + ' B' for f in files)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
