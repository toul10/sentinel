#!/usr/bin/env python3
"""
ΤΟ ΑΝΑΓΛΥΦΟ ΤΗΣ ΣΚΗΝΗΣ ΤΗΣ ΑΡΧΙΚΗΣ (D-67) → `app/public/scene/` και `data/derived/scene.json`. Τρέχει με το χέρι, όχι στην ανανέωση.

ΤΡΕΙΣ ΑΝΟΙΧΤΕΣ ΠΗΓΕΣ, ΚΑΜΙΑ ΔΙΚΗ ΜΑΣ ΜΕΤΡΗΣΗ
  • EMODnet Bathymetry DTM (`emodnet__mean`, 1/960°): βάθος ΚΑΙ στεριά από το ίδιο πλέγμα, άρα καμία ραφή στην ακτή. CC BY 4.0.
  • ESA WorldCover 2021 v200 (10 m): ποιο κελί είναι θάλασσα, και πού έχει κτίρια, για τα φώτα της νύχτας. CC BY 4.0.
  • Sentinel-2: η ΙΔΙΑ λήψη με το `sentinel2_latest.json` την ώρα που τρέχει, σε μεγαλύτερο κουτί. Η ημερομηνία της γράφεται και φαίνεται.
    Δεν ακολουθεί την ημερήσια εικόνα: ο έλεγχος σύννεφου εκείνης αφορά τον μέσα κόλπο, και ο Όλυμπος έχει συχνά σύννεφο.

ΤΙ ΕΙΝΑΙ ΣΧΕΔΙΟ ΚΑΙ ΟΧΙ ΣΤΟΙΧΕΙΟ (το λέει και η σελίδα)
  • Ύψη και βάθη μεγαλωμένα (`land_x`, `sea_x` του config)· τα φώτα είναι οι δομημένες περιοχές, όχι μέτρηση φωτεινότητας.
  • Η ακτή περνά μέσα από τα κελιά, εκεί που το ποσοστό νερού τους είναι μισό. Στεριά κάτω από 1 m (δέλτα, αλυκές) γράφεται 1 m, και
    θάλασσα ρηχότερη από 1 m γράφεται 1 m: αλλιώς η ακτή τρύπαγε.
  • ⚠ ΛΑΚΚΟΣ 160 m ΕΞΩ ΑΠΟ ΤΟ ΛΙΤΟΧΩΡΟ (40,08 Β 22,60 Α), με γύρω του 45–65 m. Υπάρχει ίδιος στις εκδόσεις 2020, 2022 και στην τωρινή του
    EMODnet, οπότε δεν τον κρίνουμε ούτε τον σβήνουμε. Το ΧΡΩΜΑ του νερού σταματά στα 45 m (`gulf.js`), άρα δεν ξεχωρίζει ως «βαθύ σημείο».

ΜΟΡΦΗ `relief`: Int16 little-endian, μονάδα 0,1 m, δύο φορές διαφορές (κατά στήλη, μετά κατά γραμμή). Έτσι το gzip του nginx τη
φέρνει στο ένα πέμπτο. Τη διαβάζει το `app/src/lib/scene/load.js` με δύο αθροίσματα.
ΜΟΡΦΗ `mask` (WebP): R δομημένες περιοχές · G πόσος ουρανός φαίνεται από το σημείο · B θάλασσα.

ΧΡΗΣΗ:  tools/scene/.venv/bin/python3 tools/scene/build_scene.py [--region thermaikos]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
import urllib.request
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image
from rasterio.enums import Resampling
from rasterio.transform import from_bounds
from rasterio.warp import reproject
from rasterio.windows import from_bounds as window
from scipy import ndimage as nd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import regions as G  # noqa: E402

UA = "open-data-platform/1.0"
os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", GDAL_HTTP_USERAGENT=UA, GDAL_NUM_THREADS="2")
EMODNET = ("https://ows.emodnet-bathymetry.eu/wcs?service=WCS&version=2.0.1&request=GetCoverage&CoverageId=emodnet__mean"
           "&subset=Lat({south},{north})&subset=Long({west},{east})&format=image/tiff")
WORLDCOVER = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{tile}_Map.tif"
WC_WATER, WC_BUILT = 80, 50
UNIT_M, EDGE_M = 0.1, 1.0            # βήμα του αρχείου · ύψος και βάθος που παίρνει η ακτή
SIZES = {"l": dict(relief=768, mask=1024, skin=2048), "s": dict(relief=512, mask=512, skin=1024)}
CRS = "EPSG:4326"
OUT = G.ROOT / "app" / "public" / "scene"


def frame(b: dict, w: int) -> tuple[int, int, object]:
    """Πλάτος → ύψος και γεωμετρία, ισορθογώνια με cos(φ): η ίδια προβολή με το `projection.ts`."""
    h = round(w * (b["north"] - b["south"]) / ((b["east"] - b["west"]) * math.cos(math.radians((b["south"] + b["north"]) / 2))))
    return w, h, from_bounds(b["west"], b["south"], b["east"], b["north"], w, h)


def warp(src, band, b: dict, w: int, how: Resampling, dtype: str, **kw) -> np.ndarray:
    w, h, t = frame(b, w)
    out = np.zeros((h, w) if isinstance(band, int) else (len(band), h, w), dtype)
    reproject(rasterio.band(src, band), out, dst_transform=t, dst_crs=CRS, resampling=how, **kw)
    return out


def emodnet(b: dict, folder: Path) -> Path:
    pad = {"west": b["west"] - 0.05, "east": b["east"] + 0.05, "south": b["south"] - 0.05, "north": b["north"] + 0.05}
    path = folder / "emodnet_mean.tif"
    if not path.exists():
        folder.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(urllib.request.Request(EMODNET.format(**{k: f"{v:.4f}" for k, v in pad.items()}), headers={"User-Agent": UA}), timeout=300) as r:
            body = r.read(60_000_000)
        if body[:2] not in (b"II", b"MM"):
            raise SystemExit(f"✗ EMODnet: δεν ήρθε GeoTIFF ({body[:80]!r})")
        path.write_bytes(body)
    return path


def classes(b: dict, folder: Path) -> np.ndarray:
    """Κατηγορίες εδάφους του κουτιού στα 40 m. Το tile του WorldCover είναι 3°×3° με όνομα τη νοτιοδυτική του γωνία."""
    lat, lon = math.floor(b["south"] / 3) * 3, math.floor(b["west"] / 3) * 3
    if b["north"] > lat + 3 or b["east"] > lon + 3:
        raise SystemExit("✗ το κουτί πιάνει δύο tiles του WorldCover: δεν υποστηρίζεται ακόμη")
    path = folder / f"worldcover_{b['west']}_{b['south']}_{b['east']}_{b['north']}.npy"
    if not path.exists():
        with rasterio.open("/vsicurl/" + WORLDCOVER.format(tile=f"N{lat:02d}E{lon:03d}"), overview_level=1) as r:
            np.save(path, r.read(1, window=window(b["west"], b["south"], b["east"], b["north"], r.transform)))
    return np.load(path)


def share(a: np.ndarray, cls: int, shape: tuple[int, int]) -> np.ndarray:
    """Ποσοστό μιας κατηγορίας ανά κελί, 0–1."""
    return np.asarray(Image.fromarray(((a == cls) * 255).astype("u1")).resize(shape[::-1], Image.BOX), "f4") / 255


def image(b: dict, s2: dict, folder: Path) -> np.ndarray:
    """Τα tiles της λήψης σε ένα κάδρο. Μένει στον δίσκο: η λήψη είναι μία, και κατεβαίνει σε λεπτά."""
    path = folder / f"s2_{s2['acquired_at'][:10]}_{b['west']}_{b['south']}_{b['east']}_{b['north']}.npy"
    if not path.exists():
        skin = np.zeros((3, *frame(b, SIZES["l"]["skin"])[1::-1]), "u1")
        for t in s2["tiles"]:
            with rasterio.open("/vsicurl/" + t["tci_href"], overview_level=1) as r:
                a = warp(r, [1, 2, 3], b, SIZES["l"]["skin"], Resampling.average, "u1", src_nodata=0, dst_nodata=0)
            skin = np.where(skin == 0, a, skin)
        np.save(path, skin)
    return np.load(path)


def sea_of(water: np.ndarray, z: np.ndarray, cell_km2: float) -> np.ndarray:
    """Θάλασσα = κάθε ενιαίο νερό πάνω από 1 km² που το EMODnet δίνει με βάθος. Λίμνες, αλυκές και ποτάμια μένουν στεριά: εκεί το
    πλέγμα έχει υψόμετρο. Όχι «το μεγαλύτερο νερό»: ο Τορωναίος πιάνει τη γωνία του κάδρου χωρίς να ενώνεται με τον Θερμαϊκό."""
    lab, n = nd.label(water > 0.5)
    size, deep = np.bincount(lab.ravel(), minlength=n + 1) * cell_km2, nd.median(z, lab, np.arange(1, n + 1))
    keep = [k for k in range(1, n + 1) if size[k] > 1 and deep[k - 1] < -2]
    if not keep:
        raise SystemExit("✗ καμία θάλασσα στο κάδρο")
    return np.isin(lab, keep)


def sky_view(height: np.ndarray, px_m: float, land_x: float) -> np.ndarray:
    """Πόσος ουρανός φαίνεται, 0–1: σκουραίνει τις χαράδρες. Δεκαέξι κατευθύνσεις, ως σαράντα κελιά μακριά."""
    y = np.maximum(height, 0) * land_x
    out = np.zeros_like(y)
    for a in np.linspace(0, 2 * np.pi, 16, endpoint=False):
        slope = np.zeros_like(y)
        for s in (1, 2, 4, 7, 11, 17, 26, 40):
            slope = np.maximum(slope, (nd.shift(y, (np.sin(a) * s, np.cos(a) * s), order=1, mode="nearest") - y) / (s * px_m))
        out += 1 - np.sin(np.arctan(slope))
    return out / 16


def shore(z: np.ndarray, water: np.ndarray, sea: np.ndarray) -> np.ndarray:
    """Η ακτή περνά ΜΕΣΑ από τα κελιά, εκεί που το ποσοστό νερού τους είναι μισό. Αλλιώς κάθε κελί είναι ολόκληρο στεριά ή ολόκληρο θάλασσα και
    η ακτή βγαίνει σκάλα των 126 m."""
    part = np.where(nd.binary_dilation(sea, np.ones((3, 3))), water, 0)
    depth = np.minimum(nd.gaussian_filter(np.minimum(z, 0), 0.8), -EDGE_M)
    return np.select([part >= 0.98, part <= 0.02], [depth, np.maximum(z, EDGE_M)], (0.5 - part) * 2 * EDGE_M)


def pack(height: np.ndarray) -> bytes:
    """Χοντρύτερα βήματα ψηλά (1 m κάτω από τα 100 m, 4 m πιο πάνω): καμία ορατή διαφορά, το μισό αρχείο. Στην ακτή το λεπτότερο βήμα."""
    step = np.select([np.abs(height) < EDGE_M, height < 0, height < 100], [UNIT_M, 0.3, 1.0], 4.0)
    q = np.round(np.round(height / step) * step / UNIT_M).astype("<i2")
    return np.diff(np.diff(q, axis=1, prepend=0).astype("<i2"), axis=0, prepend=0).astype("<i2").tobytes()


def unpack(raw: bytes, w: int, h: int) -> np.ndarray:
    d = np.frombuffer(raw, "<i2").reshape(h, w)
    return np.cumsum(np.cumsum(d, axis=0, dtype="i2"), axis=1, dtype="i2") * UNIT_M


def main() -> int:
    ap = argparse.ArgumentParser(description="Το ανάγλυφο της σκηνής")
    ap.add_argument("--region", **G.ARG)
    region = G.load(ap.parse_args().region)
    cfg = region.cfg.get("scene")
    if not cfg:
        print(f"✗ η περιοχή {region.slug} δεν έχει «scene» στο αρχείο της", file=sys.stderr)
        return 2
    b, s2 = cfg["box"], json.loads((G.ROOT / "data" / "derived" / "sentinel2_latest.json").read_text(encoding="utf-8"))["_meta"]
    km = (b["east"] - b["west"]) * 111.195 * math.cos(math.radians((b["south"] + b["north"]) / 2))
    source, land = emodnet(b, region.external("scene")), classes(b, region.external("scene"))
    OUT.mkdir(parents=True, exist_ok=True)
    files, stats = {}, {}

    def save(name: str, body: bytes, **more) -> None:
        (OUT / name).write_bytes(body)
        files[name] = {"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest(), **more}

    def webp(name: str, a: np.ndarray, quality: int) -> None:
        im = Image.fromarray(a.astype("u1"), "RGB")
        im.save(OUT / name, "WEBP", quality=quality, method=6)
        save(name, (OUT / name).read_bytes(), width=im.width, height=im.height)

    skin = image(b, s2, region.external("scene"))
    empty = float((skin.sum(0) == 0).mean() * 100)
    if empty > 0.05:
        print(f"✗ η λήψη Sentinel-2 αφήνει κενό {empty:.2f} % του κάδρου", file=sys.stderr)
        return 3
    for k, size in SIZES.items():
        with rasterio.open(source) as r:
            z = warp(r, 1, b, size["relief"], Resampling.average if size["relief"] < 800 else Resampling.bilinear, "f4")
        sea = sea_of(share(land, WC_WATER, z.shape), z, (km / size["relief"]) ** 2)
        z = shore(z, share(land, WC_WATER, z.shape), sea)
        h, w = z.shape
        body = pack(z)
        assert np.abs(unpack(body, w, h) - z).max() <= 2.01, "η συμπίεση χάλασε το ανάγλυφο"
        save(f"{region.slug}-relief-{k}.bin", body, width=w, height=h)
        stats = {"top_m": round(float(z.max())), "bottom_m": round(float(z.min())), "sea_share_pct": round(float(sea.mean()) * 100, 1)}
        shape = frame(b, size["mask"])[1::-1]
        built, wide = share(land, WC_BUILT, shape), np.asarray(Image.fromarray(z).resize(shape[::-1], Image.BILINEAR))
        sea = sea_of(share(land, WC_WATER, shape), wide, (km / size["mask"]) ** 2)
        built[sea] = 0
        webp(f"{region.slug}-mask-{k}.webp", np.dstack([built * 255, np.clip(sky_view(wide, km * 1000 / size["mask"], cfg["land_x"]), 0, 1) * 255, sea * 255.0]), 62)
        im = Image.fromarray(skin.transpose(1, 2, 0), "RGB")
        im = im if size["skin"] == im.width else im.resize((size["skin"], frame(b, size["skin"])[1]), Image.LANCZOS)
        webp(f"{region.slug}-skin-{k}.webp", np.asarray(im), 70)
    meta = {
        "generator": "tools/scene/build_scene.py", "region": region.slug, "box": b, "unit_m": UNIT_M, "land_x": cfg["land_x"], "sea_x": cfg["sea_x"],
        "image": {"acquired_at": s2["acquired_at"], "empty_pct": round(empty, 3), "tiles": [t["tile"] for t in s2["tiles"]]},
        "relief": stats, "files": files,
        "sources": [
            {"id": "emodnet-bathymetry-dtm", "what": "υψόμετρα και βάθη", "url": re.sub(r"&subset.*", "", EMODNET), "licence": "CC BY 4.0"},
            {"id": "esa-worldcover-2021", "what": "θάλασσα και δομημένες περιοχές", "url": WORLDCOVER.format(tile="…"), "licence": "CC BY 4.0"},
            {"id": "sentinel2-l2a-tci", "what": "εικόνα", "licence": "Copernicus Sentinel data"},
        ],
    }
    doc = region.derived / "scene.json"
    doc.write_text(json.dumps({"_meta": meta}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for name, f in files.items():
        print(f"{f['bytes'] / 1024:8.0f} KB  {name}  {f['width']}×{f['height']}")
    print(f"✓ {doc.relative_to(G.ROOT)}: εικόνα {s2['acquired_at'][:10]}, ανάγλυφο {stats['bottom_m']}…{stats['top_m']} m, θάλασσα {stats['sea_share_pct']} %")
    return 0


if __name__ == "__main__":
    sys.exit(main())
