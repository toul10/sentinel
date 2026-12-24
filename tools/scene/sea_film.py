#!/usr/bin/env python3
"""
Η ΘΕΡΜΟΚΡΑΣΙΑ ΤΗΣ ΕΠΙΦΑΝΕΙΑΣ ΣΕ ΟΛΟΝ ΤΟΝ ΚΟΛΠΟ, ΗΜΕΡΑ ΜΕ ΤΗΝ ΗΜΕΡΑ (D-68) → `app/public/scene/<περιοχή>-sea.json`, για τη σκηνή του `/sea`.

ΚΑΜΙΑ ΝΕΑ ΛΗΨΗ: διαβάζει το ίδιο `recent/recent.nc` του L4 που κατέβασε ήδη η πρόταση της θάλασσας (`sea_history.py`), στο κουτί `sea.box`.
Μόνο L4: είναι το προϊόν χωρίς κενά. Το L3S ΔΕΝ μπαίνει πουθενά εδώ, τα δύο δεν ανακατεύονται ποτέ (D-62).

ΔΕΝ ΒΓΑΖΕΙ ΚΑΜΙΑ ΚΡΙΣΗ: απόλυτοι βαθμοί, όχι «ασυνήθιστο». Και καμία συμπλήρωση: κελί που το προϊόν δεν το έχει για θάλασσα μένει χωρίς τιμή,
και έξω από το κουτί δεν υπάρχει τίποτα.

ΜΟΡΦΗ: base64. `mask`: ένα bit ανά κελί, γραμμές από βορρά, στήλες από δύση. `t`: uint8, ημέρα → υγρό κελί με τη σειρά της μάσκας, σε βήματα
`step_c` πάνω από το `base_c`. Κάθε ημέρα μετά την πρώτη είναι η ΔΙΑΦΟΡΑ από την προηγούμενη (mod 256): μικροί αριθμοί, που συμπιέζονται.

ΧΡΗΣΗ:  python tools/scene/sea_film.py [--region thermaikos]
ΕΞΟΔΟΙ: 0 εντάξει · 2 η περιοχή δεν έχει σκηνή ή θάλασσα · 3 λείπει το αρχείο · 4 στοιχεία που δεν στέκουν. Σε αποτυχία το αρχείο δεν αλλάζει.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "conclusions"))
import regions as G  # noqa: E402
import sea_history as S  # noqa: E402

STEP_C, BASE_C = 0.1, 4.0          # 4,0–29,5 °C: ό,τι χωρά σε ένα byte
SANE = (BASE_C, BASE_C + 255 * STEP_C)


def pack(t, lat, lon, days: list[dt.date], closed: dt.date, slug: str, fetched: dt.datetime) -> dict:
    """`t` [ημέρα, γραμμή, στήλη] σε °C, με NaN στη στεριά. Μένουν οι κλειστές ημέρες, στη σειρά και χωρίς κενό."""
    import numpy as np
    lat, lon = np.asarray(lat, float), np.asarray(lon, float)
    if lat[0] < lat[-1]:
        lat, t = lat[::-1], t[:, ::-1, :]
    if lon[0] > lon[-1]:
        raise S.Bad("τα μήκη δεν πάνε από δύση προς ανατολή")
    dy, dx = -float(np.diff(lat).mean()), float(np.diff(lon).mean())
    if np.abs(np.diff(lat) + dy).max() > dy * 0.02 or np.abs(np.diff(lon) - dx).max() > dx * 0.02:
        raise S.Bad("το πλέγμα δεν έχει σταθερό βήμα")
    keep = [i for i, d in enumerate(days) if d < closed]          # η ημέρα της λήψης δεν έχει κλείσει
    if len(keep) < 2:
        raise S.Bad(f"{len(keep)} κλειστές ημέρες")
    days, t = [days[i] for i in keep], np.asarray(t, float)[keep]
    if any(b - a != dt.timedelta(days=1) for a, b in zip(days, days[1:])):
        raise S.Bad("λείπει ημέρα μέσα στη σειρά")
    wet = np.isfinite(t[-1])
    if not wet.any() or (np.isfinite(t) != wet).any():
        raise S.Bad("η μάσκα της θάλασσας αλλάζει από ημέρα σε ημέρα")
    v = t[:, wet]
    if v.min() < SANE[0] or v.max() > SANE[1]:
        raise S.Bad(f"τιμές {v.min():.1f}…{v.max():.1f} °C, εκτός {SANE}")
    q = np.rint((v - BASE_C) / STEP_C).astype(np.int16)
    q[1:] = np.diff(q, axis=0)
    b64 = lambda a: base64.b64encode(a.tobytes()).decode()  # noqa: E731
    return {"_meta": {"generator": "tools/scene/sea_film.py", "region": slug, "provider": "Copernicus Marine Service", "product": "SST_MED_SST_L4_NRT_OBSERVATIONS_010_004",
                      "variable": "analysed_sst", "source_type": "satellite", "level": "L4", "licence": "Copernicus Marine Service licence: Generated using E.U. Copernicus Marine Service Information",
                      "fetched_at": fetched.strftime("%Y-%m-%dT%H:%M:%SZ"), "from": days[0].isoformat(), "days": len(days), "wet": int(wet.sum()), "nx": len(lon), "ny": len(lat),
                      "box": {"west": round(float(lon[0]) - dx / 2, 5), "east": round(float(lon[-1]) + dx / 2, 5), "south": round(float(lat[-1]) - dy / 2, 5), "north": round(float(lat[0]) + dy / 2, 5)},
                      "base_c": BASE_C, "step_c": STEP_C},
            "mask": b64(np.packbits(wet)), "t": b64((q & 0xFF).astype(np.uint8))}


def main() -> int:
    ap = argparse.ArgumentParser(description="Η θερμοκρασία του κόλπου για τη σκηνή της θάλασσας")
    ap.add_argument("--region", **G.ARG)
    region = G.load(ap.parse_args().region)
    if "scene" not in region.cfg or "sea" not in region.cfg:
        print(f"✗ η περιοχή {region.slug} δεν έχει σκηνή ή θάλασσα", file=sys.stderr)
        return 2
    src, out = region.external("copernicus") / S.L4 / "recent" / "recent.nc", G.ROOT / "app" / "public" / "scene" / f"{region.slug}-sea.json"
    try:
        if not src.exists():
            raise FileNotFoundError(src)
        import xarray as xr
        fetched = dt.datetime.fromtimestamp(src.stat().st_mtime, dt.timezone.utc)
        with xr.open_dataset(src) as ds:
            doc = pack(S._celsius(ds["analysed_sst"].values.astype(float)), ds["latitude"].values, ds["longitude"].values, S._days(ds), fetched.date(), region.slug, fetched)
    except FileNotFoundError as e:
        print(f"✗ λείπει το {e}", file=sys.stderr)
        return 3
    except (S.Bad, KeyError) as e:
        print(f"✗ {type(e).__name__}: {e} — το προηγούμενο αρχείο μένει", file=sys.stderr)
        return 4
    part = out.with_name(out.name + ".part")
    part.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    part.replace(out)
    m = doc["_meta"]
    print(f"✓ {out.relative_to(G.ROOT)}: {m['days']} ημέρες από {m['from']}, {m['wet']} κελιά θάλασσας, {out.stat().st_size / 1024:.0f} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
