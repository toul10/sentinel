"""
Φύλακας του χρώματος νερού 100 m (live-data Phase 5 — `tools/analysis/hr_latest_view.py`).

T1  απουσία ≠ μηδέν ΣΤΗΝ ΕΙΚΟΝΑ: NaN ⇒ alpha 0, έγκυρο 0 ⇒ αδιαφανές· βορράς πάνω
T2  λογαριθμική κλίμακα: άκρα, αποκοπή, μετρητές εκτός κλίμακας
T3  WebP lossless: η διαφάνεια επιβιώνει την εγγραφή
T4  κάλυψη και πύλη: ίδιος ορισμός με το C-5, η πύλη περνά ΑΚΡΙΒΩΣ στο 0,80
T5  επιλογή: εικόνα = νεότερη ημέρα με έγκυρο pixel, ΟΧΙ νεότερη με πύλη· καμία ⇒ None
T6  το commit-αρισμένο artefact: αρχεία υπαρκτά και ίδια (sha), μονάδες του αρχείου, DOI στην αναφορά,
    διαφανή + έγκυρα = πλέγμα, ημέρα εικόνας ≤ τελευταία παραδομένη, καμία τιμή pixel του σημείου
"""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/analysis"))
import hr_latest_view as H  # noqa: E402

ok = fail = 0


def check(cond: bool, msg: str) -> None:
    global ok, fail
    if cond:
        ok += 1
    else:
        fail += 1
        print(f"  ✗ {msg}")


# T1
f = np.array([[np.nan, 0.0, 1.0], [5.0, np.nan, 50.0]])      # γραμμή 0 = νότος
img, st = H.rgba(f, 0.2, 20.0)
check(img.shape == (2, 3, 4), "T1 σχήμα RGBA")
check(img[1, 0, 3] == 0 and img[0, 1, 3] == 0, "T1 NaN πρέπει να είναι διαφανές (και ο νότος κάτω)")
check(img[1, 1, 3] == 255, "T1 έγκυρο 0 πρέπει να είναι αδιαφανές — μηδέν ≠ απουσία")
check(st["transparent"] == 2 and st["valid"] == 4, f"T1 μετρητές {st}")
check((img[..., 3] == 0).sum() == np.isnan(f).sum(), "T1 διαφανή ≠ NaN")

# T2
check(np.array_equal(img[1, 1, :3], H.LUT[0]), "T2 τιμή κάτω από την κλίμακα ⇒ κάτω άκρο")
check(np.array_equal(img[0, 2, :3], H.LUT[255]), "T2 τιμή πάνω από την κλίμακα ⇒ πάνω άκρο")
check(st["below_scale"] == 1 and st["above_scale"] == 1, f"T2 εκτός κλίμακας {st}")
mid, _ = H.rgba(np.array([[2.0]]), 0.2, 20.0)                  # γεωμετρικό μέσο ⇒ μέση του LUT
check(np.array_equal(mid[0, 0, :3], H.LUT[128]), "T2 λογαριθμικό μέσο ≠ μέση παλέτας")
check(H.LUT[0].tolist() == [0x44, 0x01, 0x54] and H.LUT[255].tolist() == [0xFD, 0xE7, 0x25], "T2 άκρα viridis")

# T3
with tempfile.TemporaryDirectory() as d:
    p = Path(d) / "x.webp"
    big = np.full((40, 50), np.nan)
    big[5:30, 10:45] = np.linspace(0.1, 30, 25 * 35).reshape(25, 35)
    im, _ = H.rgba(big, 0.2, 20.0)
    H.write_webp(im, p)
    from PIL import Image
    back = np.asarray(Image.open(p).convert("RGBA"))
    check(np.array_equal(back[..., 3] == 0, np.isnan(big)[::-1]), "T3 η διαφάνεια άλλαξε στο WebP")

# T4
mask = np.ones((10, 10), dtype=bool)
tur = np.full((3, 10, 10), np.nan)
tur[1].flat[:80] = 1.0                                          # 0,80 ακριβώς
tur[2].flat[:79] = 1.0
times = np.array(["2026-09-09", "2026-09-10", "2026-09-11"], dtype="datetime64[D]")
rows = H.day_rows(tur, times, mask)
check([r["valid_pixels"] for r in rows] == [0, 80, 79], "T4 έγκυρα pixel")
check([r["gate_passed"] for r in rows] == [False, True, False], "T4 η πύλη πρέπει να περνά στο 0,80 και όχι στο 0,79")
check(rows[0]["valid_fraction"] == 0.0, "T4 κενή ημέρα = κλάσμα 0, όχι λείπει")

# T5
image, gated = H.select(rows)
check(image and image["date"] == "2026-09-11", "T5 εικόνα = νεότερη ημέρα με έγκυρα pixel, όχι με πύλη")
check(gated and gated["date"] == "2026-09-10", "T5 νεότερη με πύλη")
check(H.select(H.day_rows(np.full((2, 10, 10), np.nan), times[:2], mask)) == (None, None), "T5 κανένα pixel ⇒ καμία εικόνα")
try:
    H.select(list(reversed(rows)))
    check(False, "T5 ανάποδη σειρά ημερών πρέπει να σπάει")
except ValueError:
    ok += 1

# T6
META = ROOT / "data/derived/hr_ocean_colour_latest.json"
if META.exists():
    m = json.loads(META.read_text(encoding="utf-8"))["_meta"]
    check(m["product_id"] == H.PRODUCT_ID and m["dataset_id"] == H.DATASET_ID, "T6 ταυτότητα προϊόντος")
    check(H.DOI in m["attribution"] and m["attribution"].startswith("Generated using E.U. Copernicus Marine Service Information"),
          "T6 η αναφορά θέλει το «Generated using E.U. Copernicus Marine Service Information» ΚΑΙ το DOI")
    check(m["gate"]["threshold"] == 0.80, "T6 πύλη C-5")
    days = m["window"]["days"]
    check(m["window"]["delivered_last_day"] == days[-1]["date"], "T6 τελευταία παραδομένη = τελευταία ημέρα παραθύρου")
    img_meta = m["image"]
    if img_meta:
        check(img_meta["date"] <= m["window"]["delivered_last_day"], "T6 εικόνα μετά την τελευταία παράδοση")
        check(img_meta["partial"] == (img_meta["valid_fraction"] < 0.80), "T6 σήμανση ΜΕΡΙΚΗΣ")
        cells = m["grid"]["nlat"] * m["grid"]["nlon"]
        check(set(m["variables"]) == {"TUR", "SPM", "CHL"}, "T6 ακριβώς τρεις μεταβλητές (όχι KD490)")
        for v, units in (("TUR", "FNU"), ("SPM", "g m-3"), ("CHL", "mg m-3")):
            x = m["variables"][v]
            check(x["units"] == units, f"T6 {v} μονάδα {x['units']}")
            fp = ROOT / "app/public" / x["file"]["path"].lstrip("/")
            check(fp.exists(), f"T6 λείπει {fp}")
            if fp.exists():
                check(hashlib.sha256(fp.read_bytes()).hexdigest() == x["file"]["sha256"], f"T6 {fp.name}: sha διαφέρει από το _meta")
                from PIL import Image
                a = np.asarray(Image.open(fp).convert("RGBA"))[..., 3]
                check(int((a == 0).sum()) == x["stats"]["transparent"], f"T6 {fp.name}: διαφανή ≠ _meta")
            check(x["stats"]["transparent"] + x["stats"]["valid"] == cells, f"T6 {v}: διαφανή + έγκυρα ≠ πλέγμα")
            check(x["file"]["path"].startswith(f"/sat/{H.PREFIX}-{x['key']}-{img_meta['date'].replace('-', '')}"), f"T6 {v}: όνομα αρχείου ≠ ημέρα")
        rp = m["reference_point"]
        check(isinstance(rp.get("values"), str) and not any(k in rp for k in ("TUR", "SPM", "CHL", "value")),
              "T6 οι τιμές του pixel του σημείου δεν αποθηκεύονται")
    stray = sorted(p.name for p in (ROOT / "app/public/sat").glob(f"{H.PREFIX}-*.webp"))
    want = sorted(Path(x["file"]["path"]).name for x in m["variables"].values())
    check(stray == want, f"T6 ορφανά αρχεία στο app/public/sat: {stray} ≠ {want}")

# T7 — μεταφορά της προηγούμενης εικόνας όταν το παράθυρο δεν έχει έγκυρο pixel
with tempfile.TemporaryDirectory() as d:
    pub = Path(d)
    (pub / "sat").mkdir()
    prev = {"image": {"date": "2026-09-01", "valid_pixels": 5, "valid_fraction": 0.5, "gate_passed": False,
                      "partial": True, "carried_over": False},
            "variables": {v: {"file": {"path": f"/sat/{H.PREFIX}-{c['key']}-20260901.webp"}} for v, c in H.VARS.items()},
            "reference_point": {"values": "ΔΕΝ ΑΠΟΘΗΚΕΥΟΝΤΑΙ"}}
    try:
        H.carry_over(prev, pub)
        check(False, "T7 μεταφορά με WebP που λείπουν πρέπει να σπάει")
    except RuntimeError:
        ok += 1
    for c in H.VARS.values():
        (pub / "sat" / f"{H.PREFIX}-{c['key']}-20260901.webp").write_bytes(b"x")
    im, var, node = H.carry_over(prev, pub)
    check(im["carried_over"] is True and im["date"] == "2026-09-01", "T7 η μεταφερμένη εικόνα κρατά τη δική της ημέρα και σημαίνεται")
    check(var == prev["variables"] and node == prev["reference_point"], "T7 ίδιες μεταβλητές και σημείο")
    two = {**prev, "variables": {k: v for k, v in prev["variables"].items() if k != "CHL"}}
    try:
        H.carry_over(two, pub)
        check(False, "T7 μεταφορά με λιγότερες από τρεις μεταβλητές πρέπει να σπάει")
    except RuntimeError:
        ok += 1
check(H.carry_over(None, Path("/nonexistent")) == (None, {}, None), "T7 χωρίς προηγούμενη ⇒ καμία εικόνα, όχι σφάλμα")

# T8 — η μάσκα του repo ΕΙΝΑΙ η έξοδος του hr_coastal_fields.water_mask (αλλιώς αλλάζει σιωπηλά κάθε κάλυψη)
MASK = ROOT / "data/derived/hr_water_mask.png"
if META.exists():
    from PIL import Image
    mm = json.loads(META.read_text(encoding="utf-8"))["_meta"]["water_mask"]
    check(MASK.exists(), "T8 λείπει το data/derived/hr_water_mask.png")
    if MASK.exists():
        png = (np.asarray(Image.open(MASK).convert("L")) > 0)[::-1]
        check(png.shape == (mm["grid"]["nlat"], mm["grid"]["nlon"]) and int(png.sum()) == mm["pixels"], "T8 PNG μάσκας ≠ _meta")
        lf = H.long_file()
        if lf is not None:                     # μόνο όπου υπάρχει το μακρύ αρχείο (τοπικά, όχι στο CI)
            import xarray as xr
            fresh = H.water_mask(xr.open_dataset(lf)["TUR"])
            check(np.array_equal(fresh, png), "T8 η μάσκα του repo διαφέρει από τη νέα έξοδο του water_mask")

print(f"{ok} έλεγχοι πέρασαν, {fail} απέτυχαν")
sys.exit(1 if fail else 0)
