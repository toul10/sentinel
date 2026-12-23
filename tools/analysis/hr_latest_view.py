#!/usr/bin/env python3
"""
ΧΡΩΜΑ ΝΕΡΟΥ 100 m — Η ΤΕΛΕΥΤΑΙΑ ΕΓΚΥΡΗ ΠΑΡΑΤΗΡΗΣΗ, ΩΣ ΣΤΡΩΜΑΤΑ ΧΑΡΤΗ (live-data Phase 5, owner 2026-09-14).

ΤΙ ΕΙΝΑΙ: **ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ** (Sentinel-2 MSI) όπως την παραδίδει το Copernicus Marine
`OCEANCOLOUR_MED_BGC_HR_L3_NRT_009_205` — θολότητα (TUR, FNU), αιωρούμενα σωματίδια (SPM, g m-3) και χλωροφύλλη-a
(CHL, mg m-3) σε πλέγμα ~100 m. Ημερήσιο L3: συγχώνευση των διελεύσεων της ημέρας· το προϊόν δεν δίνει ώρα.

ΚΑΝΕΝΑΣ ΝΕΟΣ ΑΓΩΓΟΣ: η λήψη είναι το `tools/copernicus/fetch_ocean_colour.py --recent` (ίδιο dataset, ίδιο bbox με
το μακρύ αρχείο), και η μάσκα νερού, η πύλη κάλυψης και το σημείο είναι του `hr_coastal_fields.py` (C-5).

ΚΑΝΟΝΑΣ ΕΠΙΛΟΓΗΣ — «Latest valid observation» (brief owner):
  • Η ΕΙΚΟΝΑ είναι η νεότερη ημέρα του παραθύρου με ΕΣΤΩ ΕΝΑ έγκυρο pixel. Η πύλη `valid_fraction ≥ 0,80` ΔΕΝ
    κόβει εικόνα: διορθώνει ένα artefact ΑΘΡΟΙΣΤΙΚΗΣ έκτασης (C-5), όχι τα pixel — κάθε έγκυρο pixel είναι έγκυρη
    ανάκτηση όσο σύννεφο κι αν είχε ο υπόλοιπος κόλπος. Η κάλυψη γράφεται πάντα δίπλα, και κάτω από την πύλη η
    εικόνα σημαίνεται ΜΕΡΙΚΗ.
  • Η πύλη εφαρμόζεται σε ΟΠΟΙΟΝΔΗΠΟΤΕ ΑΡΙΘΜΟ θα δημοσιευτεί (`latest_gated_day`). Σήμερα η σελίδα δεν δημοσιεύει
    τιμή νερού — ούτε στο σημείο: οι τιμές του pixel του σημείου ΔΕΝ γράφονται καν στο artefact.
  • Κανένα έγκυρο pixel στο παράθυρο ⇒ ΚΡΑΤΙΕΤΑΙ η προηγούμενη εικόνα με τη δική της ημερομηνία
    (`carried_over`) και ενημερώνεται μόνο το παράθυρο. Αποτυχία λήψης ⇒ τίποτα δεν γράφεται.

ΑΠΟΥΣΙΑ ≠ ΜΗΔΕΝ, ΚΑΙ ΣΤΗΝ ΕΙΚΟΝΑ: NaN (σύννεφο, σκιά, glint, μικτό pixel ακτής, πυθμένας — μάσκες του παραγωγού)
γίνεται alpha = 0. Ελέγχεται δύο φορές: πριν γραφτεί (πλήθος διαφανών == πλήθος NaN) και μετά, ξανανοίγοντας το
WebP. Χωρίς αυτό, κάθε σύννεφο θα ζωγραφιζόταν ως «καθαρό νερό», το κάτω άκρο της κλίμακας.

ΚΛΙΜΑΚΕΣ: σταθερές, λογαριθμικές, ίδιες κάθε ημέρα (ώστε δύο ημέρες να συγκρίνονται)· παλέτα viridis —
αντιληπτικά ομοιόμορφη, αναγνώσιμη με αχρωματοψία, και χωρίς «πράσινο = καλό / κόκκινο = κακό». Τιμές εκτός
κλίμακας παίρνουν το άκρο της και μετριούνται (`below_scale`/`above_scale`). FNU ΔΕΝ μετατρέπεται σε NTU.

Έξοδοι:
  data/derived/hr_ocean_colour_latest.json            — `_meta` (προέλευση, παράθυρο, επιλογή, κλίμακες, άδεια, αρχεία)
  data/derived/hr_water_mask.png                      — η μάσκα νερού του μακρού αρχείου, για να τρέχει και χωρίς αυτό
  app/public/sat/oc100-<tur|spm|chl>-<YYYYMMDD>.webp  — lossless, με διαφάνεια· τα παλιά `oc100-*.webp` σβήνονται

Τρέξιμο:  tools/copernicus/.venv/bin/python tools/analysis/hr_latest_view.py [--no-fetch] [--days 21]
Τα artefacts γίνονται commit· από 2026-11-02 καθημερινά από το `.github/workflows/live-refresh.yml`, όπως και το Sentinel-2.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import sys
import urllib.request
from pathlib import Path

import numpy as np
import xarray as xr
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from hr_coastal_fields import COVERAGE_GATE, NODE, long_file, water_mask  # noqa: E402

PRODUCT_ID = "OCEANCOLOUR_MED_BGC_HR_L3_NRT_009_205"
DATASET_ID = "cmems_obs_oc_med_bgc_tur-spm-chl_nrt_l3-hr-mosaic_P1D-m"
DOI = "10.48670/moi-00109"
WINDOW_DAYS = 21
META_OUT = ROOT / "data" / "derived" / "hr_ocean_colour_latest.json"
MASK_OUT = ROOT / "data" / "derived" / "hr_water_mask.png"
IMG_DIR = ROOT / "app" / "public" / "sat"
PREFIX = "oc100"
STAC_SEARCH = "https://earth-search.aws.element84.com/v1/search"

# Μονάδες ΑΥΤΟΥΣΙΕΣ από τα attrs του NetCDF (επαληθευμένα 2026-09-14). mg/L ≡ g m-3 και µg/L ≡ mg m-3 αριθμητικά —
# γράφεται η μονάδα του αρχείου, τίποτα δεν μετατρέπεται.
VARS = {
    "TUR": {"key": "tur", "units": "FNU", "lo": 0.2, "hi": 20.0, "ticks": [0.2, 0.5, 1, 2, 5, 10, 20]},
    "SPM": {"key": "spm", "units": "g m-3", "lo": 0.1, "hi": 10.0, "ticks": [0.1, 0.2, 0.5, 1, 2, 5, 10]},
    "CHL": {"key": "chl", "units": "mg m-3", "lo": 0.1, "hi": 20.0, "ticks": [0.1, 0.2, 0.5, 1, 2, 5, 10, 20]},
}
VALIDATION = {
    "TUR": "Δεν έχει επικυρωθεί τοπικά. FNU, όχι NTU — δεν μετατρέπεται. Ετοιμότητα θολότητας: DESCRIPTIVE ONLY.",
    "SPM": "Δεν έχει επικυρωθεί τοπικά.",
    "CHL": ("Δεν έχει επικυρωθεί τοπικά για τα 100 m. Η ετυμηγορία «VALIDATED SAME-DAY SPATIAL CONTEXT» αφορά το "
            "OLCI 300 m (GROUND-TRUTH-CLOSURE §2), όχι αυτό το προϊόν."),
}
# viridis (matplotlib), 9 στάσεις — γραμμική παρεμβολή σε 256
VIRIDIS = ["#440154", "#482878", "#3E4A89", "#31688E", "#26828E", "#1F9E89", "#35B779", "#6DCD59", "#FDE725"]


def lut() -> np.ndarray:
    stops = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in VIRIDIS], dtype=float)
    x = np.linspace(0.0, 1.0, len(stops))
    t = np.linspace(0.0, 1.0, 256)
    return np.stack([np.interp(t, x, stops[:, c]) for c in range(3)], axis=1).round().astype(np.uint8)


LUT = lut()


def rgba(field: np.ndarray, lo: float, hi: float) -> tuple[np.ndarray, dict]:
    """Πεδίο σε γεωγραφική σειρά (γραμμή 0 = νοτιότερο πλάτος) → RGBA με τον βορρά πάνω. NaN ⇒ alpha 0."""
    f = np.asarray(field, dtype=np.float64)
    ok = np.isfinite(f)
    t = np.zeros(f.shape)
    t[ok] = (np.log10(np.clip(f[ok], lo, hi)) - math.log10(lo)) / (math.log10(hi) - math.log10(lo))
    img = np.zeros(f.shape + (4,), dtype=np.uint8)
    img[ok, :3] = LUT[np.rint(t[ok] * 255).astype(int)]
    img[ok, 3] = 255
    img = img[::-1]
    transparent = int((img[..., 3] == 0).sum())
    nan = int((~ok).sum())
    if transparent != nan:
        raise AssertionError(f"διαφανή pixel {transparent} ≠ NaN {nan} — η απουσία θα ζωγραφιζόταν ως τιμή")
    return img, {"valid": int(ok.sum()), "transparent": transparent,
                 "below_scale": int((ok & (f < lo)).sum()), "above_scale": int((ok & (f > hi)).sum())}


def write_webp(img: np.ndarray, out: Path) -> None:
    """Lossless WebP· ξανανοίγεται και η διαφάνεια πρέπει να είναι ΑΚΡΙΒΩΣ η ίδια."""
    Image.fromarray(img, "RGBA").save(out, "WEBP", lossless=True, method=6)
    back = np.asarray(Image.open(out).convert("RGBA"))
    if back.shape != img.shape or not np.array_equal(back[..., 3] == 0, img[..., 3] == 0):
        raise AssertionError(f"{out.name}: το WebP άλλαξε τη διαφάνεια")


def day_rows(tur: np.ndarray, times: np.ndarray, mask: np.ndarray) -> list[dict]:
    """Ανά ημέρα: έγκυρα pixel και κλάσμα του υγρού (μάσκα του μακρού αρχείου) — ίδιος ορισμός με το C-5."""
    n_water = int(mask.sum())
    if n_water == 0:
        raise ValueError("κενή μάσκα νερού")
    rows = []
    for i, t in enumerate(times):
        ok = np.isfinite(tur[i])
        inside = int((ok & mask).sum())
        frac = inside / n_water
        rows.append({"date": str(np.datetime_as_string(t, unit="D")), "valid_pixels": int(ok.sum()),
                     "valid_fraction": round(frac, 4), "gate_passed": bool(frac >= COVERAGE_GATE),
                     "outside_water_mask": int(ok.sum()) - inside})
    return rows


def select(rows: list[dict]) -> tuple[dict | None, dict | None]:
    """(εικόνα, νεότερη ημέρα με πύλη). Εικόνα = νεότερη ημέρα με ≥1 έγκυρο pixel — ΟΧΙ νεότερη με πύλη."""
    dates = [r["date"] for r in rows]
    if dates != sorted(dates):
        raise ValueError("οι ημέρες δεν είναι σε χρονολογική σειρά")
    image = next((r for r in reversed(rows) if r["valid_pixels"] > 0), None)
    gated = next((r for r in reversed(rows) if r["gate_passed"]), None)
    return image, gated


def edges(c: np.ndarray) -> tuple[float, float]:
    d = np.diff(c)
    if not (np.all(d > 0) and np.allclose(d, d.mean(), rtol=1e-3)):
        raise ValueError("το πλέγμα δεν είναι αύξον και ομοιόμορφο")
    return float(c[0] - d.mean() / 2), float(c[-1] + d.mean() / 2)


def km_from(lat: np.ndarray, lon: np.ndarray, p: tuple[float, float]) -> np.ndarray:
    la, lo = np.meshgrid(lat, lon, indexing="ij")
    return 111.0 * np.hypot(la - p[0], (lo - p[1]) * math.cos(math.radians(float(np.mean(lat)))))


def build_mask(lat: np.ndarray, lon: np.ndarray) -> tuple[np.ndarray, dict]:
    """Από το μακρύ αρχείο αν υπάρχει (και ανανεώνει το PNG)· αλλιώς από το PNG του repo."""
    lf = long_file()
    grid_meta = {"nlat": int(lat.size), "nlon": int(lon.size), "lat0": round(float(lat[0]), 9), "lon0": round(float(lon[0]), 9)}
    if lf is not None:
        ds = xr.open_dataset(lf)
        if not (np.allclose(ds["latitude"].values, lat) and np.allclose(ds["longitude"].values, lon)):
            raise RuntimeError(f"{lf.name}: άλλο πλέγμα από το παράθυρο NRT — η μάσκα δεν μεταφέρεται")
        m = water_mask(ds["TUR"])
        meta = {"pixels": int(m.sum()), "source": lf.name, "days": int(ds.sizes["time"]),
                "first_day": str(np.datetime_as_string(ds["time"].values[0], unit="D")),
                "last_day": str(np.datetime_as_string(ds["time"].values[-1], unit="D")),
                "definition": "pixel με έστω μία έγκυρη TUR στο μακρύ αρχείο (hr_coastal_fields.water_mask)",
                "grid": grid_meta, "file": str(MASK_OUT.relative_to(ROOT))}
        png = Image.fromarray((m[::-1] * 255).astype(np.uint8), "L").convert("1")
        png.save(MASK_OUT, optimize=True)
        return m, meta
    if not META_OUT.exists() or not MASK_OUT.exists():
        raise RuntimeError("ούτε μακρύ αρχείο ούτε data/derived/hr_water_mask.png — δεν ορίζεται κάλυψη")
    meta = json.loads(META_OUT.read_text(encoding="utf-8"))["_meta"]["water_mask"]
    if meta["grid"] != grid_meta:
        raise RuntimeError("το PNG της μάσκας είναι άλλου πλέγματος")
    m = (np.asarray(Image.open(MASK_OUT).convert("L")) > 0)[::-1]
    if int(m.sum()) != meta["pixels"]:
        raise RuntimeError("το PNG της μάσκας δεν έχει τα pixel που γράφει το _meta")
    return m, meta


def s2_overpasses(start: str, end: str, bbox: list[float]) -> dict[str, list[str]] | None:
    """Διασταύρωση ταυτότητας/χρόνου: ποιες διελεύσεις Sentinel-2 L2A έγιναν πάνω από το bbox (Earth Search, χωρίς
    credentials). Αποτυχία ⇒ None — η διασταύρωση είναι έλεγχος, όχι προϋπόθεση."""
    body = {"collections": ["sentinel-2-l2a"], "bbox": bbox, "limit": 200,
            "datetime": f"{start}T00:00:00Z/{end}T23:59:59Z",
            "fields": {"include": ["properties.datetime", "properties.s2:datatake_id"]}}
    req = urllib.request.Request(STAC_SEARCH, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            feats = json.load(r).get("features", [])
    except Exception as exc:  # noqa: BLE001
        print(f"  ! διασταύρωση Sentinel-2 απέτυχε: {type(exc).__name__}", file=sys.stderr)
        return None
    if len(feats) >= 200:
        print("  ! διασταύρωση Sentinel-2: γέμισε το όριο — πιθανώς ελλιπής", file=sys.stderr)
    out: dict[str, set[str]] = {}
    for f in feats:
        p = f.get("properties", {})
        out.setdefault(p.get("datetime", "")[:10], set()).add(p.get("s2:datatake_id") or "")
    return {d: sorted(x for x in v if x) for d, v in sorted(out.items())}


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def node_block(tur: np.ndarray, i: int, lat: np.ndarray, lon: np.ndarray, rows: list[dict]) -> dict:
    iy, ix = int(np.abs(lat - NODE[0]).argmin()), int(np.abs(lon - NODE[1]).argmin())
    d = km_from(lat, lon, NODE)
    ok = np.isfinite(tur[i])
    last = next((rows[k]["date"] for k in range(len(rows) - 1, -1, -1) if np.isfinite(tur[k][iy, ix])), None)
    return {
        "lat": NODE[0], "lon": NODE[1], "from": "tools/analysis/hr_coastal_fields.py NODE",
        "pixel": {"lat": round(float(lat[iy]), 6), "lon": round(float(lon[ix]), 6), "distance_m": round(float(d[iy, ix]) * 1000)},
        "valid_on_image_day": bool(ok[iy, ix]),
        "nearest_valid_on_image_day_m": round(float(d[ok].min()) * 1000) if ok.any() else None,
        "last_valid_day_in_window": last,
        "values": "ΔΕΝ ΑΠΟΘΗΚΕΥΟΝΤΑΙ — καμία τοπική επικύρωση για TUR/SPM/CHL 100 m· μία τιμή pixel θα διαβαζόταν ως μέτρηση στο σημείο",
    }


def carry_over(prev: dict | None, public: Path) -> tuple[dict | None, dict, dict | None]:
    """Κανένα έγκυρο pixel στο παράθυρο ⇒ η προηγούμενη εικόνα, με ΤΗ ΔΙΚΗ ΤΗΣ ημερομηνία. Μόνο αν τα αρχεία της υπάρχουν
    ακόμα και είναι ακριβώς οι τρεις μεταβλητές: ένα `_meta` που δείχνει σε WebP που λείπει θα έσπαγε το build αργότερα,
    μακριά από την αιτία — εδώ σπάει αμέσως και τίποτα δεν γράφεται."""
    if not prev or not prev.get("image"):
        return None, {}, None
    variables = prev.get("variables") or {}
    missing = [v["file"]["path"] for v in variables.values() if not (public / v["file"]["path"].lstrip("/")).exists()]
    if set(variables) != set(VARS) or missing:
        raise RuntimeError(f"η προηγούμενη εικόνα δεν μεταφέρεται — μεταβλητές {sorted(variables)}, λείπουν {missing}")
    return {**prev["image"], "carried_over": True}, variables, prev.get("reference_point")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-fetch", action="store_true", help="χρησιμοποίησε το ήδη κατεβασμένο παράθυρο")
    ap.add_argument("--days", type=int, default=WINDOW_DAYS)
    a = ap.parse_args()

    sys.path.insert(0, str(ROOT / "tools" / "copernicus"))
    import fetch_ocean_colour as foc  # noqa: E402 — φέρνει το copernicusmarine· εδώ, όχι στο import του φύλακα

    if not a.no_fetch:
        if not foc.have_credentials():
            print("✖ λείπουν credentials Copernicus — `copernicusmarine login`", file=sys.stderr)
            return 2
        try:
            foc.fetch_recent(a.days)
        except Exception as exc:  # noqa: BLE001
            print(f"✖ λήψη απέτυχε ({type(exc).__name__}: {str(exc)[:160]}) — τίποτα δεν γράφτηκε", file=sys.stderr)
            return 3
    src = foc.RECENT_PATH
    if not src.exists():
        print(f"✖ λείπει το {src.relative_to(ROOT)} — τρέξε χωρίς --no-fetch", file=sys.stderr)
        return 3

    ds = xr.open_dataset(src)
    if ds.attrs.get("cmems_product_id") != PRODUCT_ID or DATASET_ID not in str(ds.attrs.get("cmems_dataset", "")):
        print(f"✖ άλλο προϊόν: {ds.attrs.get('cmems_product_id')} / {ds.attrs.get('cmems_dataset')}", file=sys.stderr)
        return 4
    for v, cfg in VARS.items():
        if ds[v].attrs.get("units") != cfg["units"]:
            print(f"✖ {v}: μονάδα «{ds[v].attrs.get('units')}» ≠ «{cfg['units']}» — ο παραγωγός άλλαξε κάτι", file=sys.stderr)
            return 4
    lat, lon, times = ds["latitude"].values, ds["longitude"].values, ds["time"].values
    if len(times) == 0:
        print("✖ άδειο παράθυρο", file=sys.stderr)
        return 4
    (south, north), (west, east) = edges(lat), edges(lon)
    mask, mask_meta = build_mask(lat, lon)
    tur = ds["TUR"].values
    rows = day_rows(tur, times, mask)
    over = s2_overpasses(rows[0]["date"], rows[-1]["date"], [west, south, east, north])
    if over is not None:
        for r in rows:
            r["sentinel2_datatakes"] = over.get(r["date"], [])
        odd = [r["date"] for r in rows if r["valid_pixels"] > 0 and not r["sentinel2_datatakes"]]
        if odd:
            print(f"  ! ημέρες με έγκυρα pixel χωρίς διέλευση Sentinel-2 στο STAC: {odd}", file=sys.stderr)
    image, gated = select(rows)
    prev = json.loads(META_OUT.read_text(encoding="utf-8"))["_meta"] if META_OUT.exists() else None
    for r in rows:
        print(f"  {r['date']}  έγκυρα {r['valid_pixels']:>6}  κάλυψη {r['valid_fraction']:.4f}"
              f"{'  πύλη' if r['gate_passed'] else ''}  S2 {r.get('sentinel2_datatakes')}")

    IMG_DIR.mkdir(parents=True, exist_ok=True)
    if image is not None:
        i = [r["date"] for r in rows].index(image["date"])
        ymd = image["date"].replace("-", "")
        variables, new = {}, set()
        for v, cfg in VARS.items():
            img, stats = rgba(ds[v].values[i], cfg["lo"], cfg["hi"])
            out = IMG_DIR / f"{PREFIX}-{cfg['key']}-{ymd}.webp"
            write_webp(img, out)
            new.add(out.name)
            variables[v] = {
                "key": cfg["key"], "units": cfg["units"], "long_name": ds[v].attrs.get("long_name"),
                "standard_name": ds[v].attrs.get("standard_name"),
                "scale": {"lo": cfg["lo"], "hi": cfg["hi"], "log10": True, "ticks": cfg["ticks"], "palette": "viridis",
                          "palette_stops": VIRIDIS},
                "stats": stats, "validation": VALIDATION[v],
                "file": {"path": f"/sat/{out.name}", "width": int(img.shape[1]), "height": int(img.shape[0]),
                         "bytes": out.stat().st_size, "sha256": sha256(out)},
            }
        for old in IMG_DIR.glob(f"{PREFIX}-*.webp"):
            if old.name not in new:
                old.unlink()
        image_block = {**image, "partial": not image["gate_passed"], "carried_over": False}
        node = node_block(tur, i, lat, lon, rows)
    else:
        try:
            image_block, variables, node = carry_over(prev, ROOT / "app" / "public")
        except RuntimeError as exc:
            print(f"✖ {exc} — τίποτα δεν γράφτηκε", file=sys.stderr)
            return 5
        if image_block:
            print("  ! κανένα έγκυρο pixel στο παράθυρο — κρατιέται η προηγούμενη εικόνα με την ημερομηνία της", file=sys.stderr)

    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    doc = {"_meta": {
        "generator": "tools/analysis/hr_latest_view.py",
        "fetcher": "tools/copernicus/fetch_ocean_colour.py --recent",
        "source_type": "satellite",
        "product_id": PRODUCT_ID, "dataset_id": DATASET_ID, "doi": DOI, "doi_url": f"https://doi.org/{DOI}",
        "producer": ds.attrs.get("institution"), "creator": ds.attrs.get("creator_name"),
        "platform": ds.attrs.get("platform"), "sensor": ds.attrs.get("sensor"), "source": ds.attrs.get("source"),
        "product_version": ds.attrs.get("product_version"), "processing_history": ds.attrs.get("history"),
        "spatial_resolution": ds.attrs.get("spatial_resolution"),
        "timestamp_semantics": "ΗΜΕΡΑ (UTC) — L3 συγχώνευση των διελεύσεων της ημέρας· το προϊόν δεν δίνει ώρα διέλευσης",
        "qc": "μάσκες του παραγωγού (IdePix: σύννεφο, σκιά, glint, μικτά pixel ακτής, πυθμένας κ.ά.) ⇒ NaN· καμία δική μας μάσκα",
        "latency": "«within 24 hours up to 3 days after end of the day» (περιγραφή προϊόντος, copernicusmarine describe)",
        "fetched_at": dt.datetime.fromtimestamp(src.stat().st_mtime, dt.timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "window": {"first_day": rows[0]["date"], "delivered_last_day": rows[-1]["date"], "days": rows,
                   "sentinel2_crosscheck": "Earth Search STAC sentinel-2-l2a" if over is not None else None},
        "grid": {"nlat": int(lat.size), "nlon": int(lon.size), "dlat": float(np.diff(lat).mean()), "dlon": float(np.diff(lon).mean()),
                 "bounds": {"south": round(south, 7), "north": round(north, 7), "west": round(west, 7), "east": round(east, 7)},
                 "projection": "ισορθογώνια lon/lat του προϊόντος· στο Leaflet απλώνεται ανάμεσα στα όρια"},
        "water_mask": mask_meta,
        "gate": {"threshold": COVERAGE_GATE, "source": "C-5 · tools/analysis/hr_coastal_fields.py COVERAGE_GATE",
                 "applies_to": "ΑΡΙΘΜΟΥΣ (στατιστικά πεδίου) — όχι την εικόνα· κάτω από την πύλη η εικόνα λέγεται ΜΕΡΙΚΗ"},
        "image": image_block,
        "latest_gated_day": gated["date"] if gated else (prev.get("latest_gated_day") if prev and image is None else None),
        "reference_point": node,
        "variables": variables,
        "licence": "Copernicus Marine Service — https://marine.copernicus.eu/user-corner/service-commitments-and-licence (παράγωγα έργα επιτρέπονται με αναφορά)",
        "attribution": f"Generated using E.U. Copernicus Marine Service Information; https://doi.org/{DOI}",
        "not_measuring": ("Δορυφορική εκτίμηση επιφάνειας μιας ημέρας, όχι μέτρηση του σταθμού και όχι «τώρα». "
                          "Δεν είναι δείκτης ποιότητας νερού και δεν προβλέπει πλούμιο (C-5)."),
    }}
    tmp = META_OUT.with_suffix(".json.part")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(META_OUT)
    im = doc["_meta"]["image"]
    print(f"→ {META_OUT.relative_to(ROOT)} · εικόνα {im and im['date']} (κάλυψη {im and im['valid_fraction']})"
          f" · νεότερη με πύλη {doc['_meta']['latest_gated_day']} · παραδόθηκε ως {rows[-1]['date']}")
    for v in variables.values():
        print(f"   {v['file']['path']} {v['file']['bytes']} B · διαφανή {v['stats']['transparent']} · εκτός κλίμακας ↓{v['stats']['below_scale']} ↑{v['stats']['above_scale']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
