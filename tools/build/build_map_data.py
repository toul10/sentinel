#!/usr/bin/env python3
"""
Παράγει το `app/public/geo/thermaikos.json` — ό,τι χρειάζεται ο χάρτης, σε ένα αρχείο.

ΤΡΙΑ ΕΙΔΗ ΑΝΤΙΚΕΙΜΕΝΩΝ, ΠΟΤΕ ΑΝΑΜΕΙΓΜΕΝΑ (απαίτηση προϊόντος):
  • `zones`    — περιοχές αλιείας δίθυρων: **μόνο γεωμετρία** (θέση = μέσος όρος των σταθμών ΖΔΜ
                 τους, km). ΚΑΝΕΝΑ καθεστώς: αυτό το δίνει το map.astro από το `official()`,
                 την ίδια κλήση με τον πίνακα — ώστε να μην υπάρχει δεύτερο αντίγραφο που γερνά.
  • `stations` — σημεία δειγματοληψίας με συντεταγμένες. Σχεδιάζονται ως **δείκτης**.
  • `episodes` — ιστορικά επεισόδια. Δείκτης στη ζώνη, με χρόνο.

ΤΑ «ΣΗΜΕΙΑ ΑΝΑΦΟΡΑΣ» ΕΦΥΓΑΝ 2026-12-23 (Φάση 3, D-63): η θέση όπου θα έμπαινε ο δικός μας σταθμός και τέσσερα σημεία
τρίτων γύρω της. Κανένα δεν είχε δημοσιευμένη σειρά — το popup έγραφε ακριβώς αυτό.

ΔΕΝ ΠΑΡΑΓΕΤΑΙ ΣΥΝΕΧΗΣ ΕΠΙΦΑΝΕΙΑ. Καμία παρεμβολή σημείων σε raster: το έργο μέτρησε βαθμίδα
χλωροφύλλης **2,6× μέσα σε 7,3 km** (`docs/24` §2.27), άρα η παρεμβολή ενός σημείου σε επιφάνεια
είναι ισχυρισμός που τα ίδια μας τα δεδομένα διαψεύδουν. Ένας δείκτης είναι δείκτης.
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "app" / "public" / "geo" / "thermaikos.json"


def main() -> int:
    cur = ROOT / "data" / "curated"
    stations = list(csv.DictReader((cur / "zdm_stations.csv").open(encoding="utf-8")))
    zdist = {x["zone"]: x for x in csv.DictReader((cur / "zdm_zone_distance.csv").open(encoding="utf-8"))}
    status = json.loads((ROOT / "data" / "derived" / "zone_status.json").read_text(encoding="utf-8"))
    eps = list(csv.DictReader((ROOT / "analysis" / "hab" / "03_event_inventory.csv").open(encoding="utf-8")))

    # σταθμοί ανά ζώνη: το `station` του CSV είναι Θ1…Θ18· η ζώνη προκύπτει από το zone_distance
    st_by_zone = defaultdict(list)
    for z, row in zdist.items():
        for code in (row["stations"] or "").split():
            m = next((s for s in stations if s["station"] == code), None)
            if m:
                st_by_zone[z].append(m)

    # ⚠ ΚΑΜΙΑ ΔΕΥΤΕΡΗ ΑΝΤΙΓΡΑΦΗ ΤΟΥ ΕΠΙΣΗΜΟΥ ΚΑΘΕΣΤΩΤΟΣ. Ως 2026-09-13 κάθε ζώνη εδώ κουβαλούσε
    # status/since/reason/url — αντίγραφο του zone_status.json που **δεν ξαναπαράχθηκε** μετά το
    # 84a05f7: τα popup έδειχναν 7 ζώνες χωρίς Παλιομάνα ενώ ο πίνακας δίπλα έδειχνε 8. Το
    # καθεστώς των popup το δίνει πλέον το map.astro από το ΙΔΙΟ `official()` με τον πίνακα
    # (`data-status`)· εδώ μένει μόνο γεωμετρία. Φύλακας: `tools/build/map_data_test.py`.
    zones = []
    for z in status["zones"]:
        if z not in zdist:
            # Σιωπηλό `None` θα τύπωνε «εκτός μητρώου» για ζώνη που απλώς δεν μπήκε στο μητρώο.
            raise SystemExit(f"η ζώνη «{z}» του zone_status.json λείπει από το zdm_zone_distance.csv")
        pts = st_by_zone.get(z, [])
        if pts:
            lat = sum(float(p["lat"]) for p in pts) / len(pts)
            lon = sum(float(p["lon"]) for p in pts) / len(pts)
        else:
            lat = lon = None
        zones.append(dict(
            zone=z, lat=lat, lon=lon,
            km_to_ref=float(zdist[z]["km_min"]) if zdist[z]["km_min"] else None,
            n_stations=len(pts),
        ))

    eplist = []
    for e in eps:
        if e["target_class"] != "toxic_phytoplankton":
            continue          # ⚠ η βιοτοξίνη ΔΕΝ μπαίνει στο ίδιο στρώμα
        zs = [z for z in e["zones"].split("|") if z]
        pts = [z for z in zs if st_by_zone.get(z)]
        if not pts:
            lat = lon = None
        else:
            all_p = [p for z in pts for p in st_by_zone[z]]
            lat = sum(float(p["lat"]) for p in all_p) / len(all_p)
            lon = sum(float(p["lon"]) for p in all_p) / len(all_p)
        eplist.append(dict(
            id=e["event_id"], date=e["decision_start"], zones=zs,
            genera=[g for g in e["genera"].split("|") if g],
            cells=int(float(e["max_cells_l"])) if e["max_cells_l"] else None,
            km=float(e["min_km_to_node"]) if e["min_km_to_node"] else None,
            days=int(float(e["closure_days"])) if e["closure_days"] else None,
            ada=e["source_documents"].split("|")[0], lat=lat, lon=lon,
        ))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(dict(
        meta=dict(
            generator="tools/build/build_map_data.py",
            as_of=status["_meta"]["as_of"],
            official_source="ΔΑΟΚ Θεσσαλονίκης μέσω Διαύγειας",
            episodes_note="ΜΟΝΟ τοξικό φυτοπλαγκτόν. Η βιοτοξίνη σάρκας είναι χωριστό φαινόμενο.",
            date_note="Οι ημερομηνίες είναι ΤΗΣ ΑΠΟΦΑΣΗΣ, όχι της δειγματοληψίας.",
        ),
        zones=zones, stations=[dict(
            code=s["station"], place=s["place"], lat=float(s["lat"]), lon=float(s["lon"]),
            km=float(s["km_from_site"]),
        ) for s in stations], episodes=eplist,
    ), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    print(f"✓ {OUT.relative_to(ROOT)} — {OUT.stat().st_size:,} bytes")
    print(f"  ζώνες {len(zones)} ({sum(1 for z in zones if z['lat'])} με θέση) · "
          f"σταθμοί {len(stations)} · επεισόδια {len(eplist)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
