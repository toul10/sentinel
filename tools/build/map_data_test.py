#!/usr/bin/env python3
"""
ΦΥΛΑΚΑΣ ΤΟΥ ΧΑΡΤΗ — το `app/public/geo/thermaikos.json` απέναντι στις πηγές του.

ΤΟ ΣΦΑΛΜΑ ΠΟΥ ΤΟΝ ΓΕΝΝΗΣΕ (έλεγχος δημόσιων ισχυρισμών, 2026-09-13). Το 84a05f7 ξαναπαρήγαγε
το `zone_status.json` (7 → 8 ζώνες) και το inventory (43 → 45 τοξικά επεισόδια) αλλά **όχι** το
geo JSON. Αποτέλεσμα στο δημόσιο /map:
  • «Παλιομάνα — εκτός μητρώου» ενώ ο Θ11 ΠΑΛΙΟΜΑΝΑ είναι στα 6,344 km·
  • «41 από τα 45 επεισόδια» — 41 από το ΠΑΛΙΟ σύνολο, 45 από το νέο, σε μία πρόταση·
  • **41 από τους 43** συνδέσμους «καρτέλα» (#TOX-NN) άνοιγαν ΑΛΛΟ επεισόδιο, γιατί το
    event_id είναι θεσιακό και μετατοπίστηκε·
  • τα popup των ζωνών έδειχναν δεύτερο αντίγραφο του επίσημου καθεστώτος, χωρίς Παλιομάνα.
Κανένας από τους ~300 φύλακες δεν το είδε: ο `semantics.test.ts` διαβάζει μόνο το χτισμένο HTML,
και τα popup χτίζονται στον browser.

ΤΙ ΕΛΕΓΧΕΙ
  T0  Το geo JSON ξαναχτίζεται BYTE-IDENTICAL από τις σημερινές πηγές. Αυτός είναι ο έλεγχος
      που θα είχε πιάσει το 84a05f7: «άλλαξαν οι πηγές, δεν ξανάτρεξε ο generator».
  Z1  ζώνες geo == κλειδιά του zone_status.json (χωρίς διπλές)
  Z2  καμία ζώνη του geo δεν κουβαλά καθεστώς — το popup το παίρνει από το `official()`
  Z3  km ζώνης == zdm_zone_distance.csv · θέση == μέσος όρος των σταθμών της στο zdm_stations.csv
  E1  ids επεισοδίων geo == τοξικά ids του inventory (καμία βιοτοξίνη, κανένα χαμένο)
  E2  ίδια ημερομηνία απόφασης, ζώνες, γένη, μέγιστα κύτταρα, km, ημέρες, ΑΔΑ
  E3  επεισόδιο έχει θέση ⇔ μία τουλάχιστον ζώνη του είναι στο μητρώο θέσεων
  A   κάθε /data#… του χάρτη υπάρχει ως id στο /data (πηγή: EpisodeExplorer.astro και data.astro)
  S   το map.astro δίνει στα popup καθεστώς από `official()` (data-status), όχι από το geo
  P   τα πλήθη της σελίδας (ζώνες σχεδιασμένες, επεισόδια σχεδιασμένα/όχι) ίδια geo ↔ πηγές
  R   ο generator είναι αλυσοδεμένος στο regen_derived.sh
  M   ΜΕΤΑΛΛΑΞΕΙΣ: κάθε έλεγχος σπάει στο σφάλμα που γράφτηκε να πιάνει.

Τρέξιμο:  tools/copernicus/.venv/bin/python3 tools/build/map_data_test.py
"""
from __future__ import annotations

import contextlib
import copy
import csv
import importlib.util
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GEO = ROOT / "app" / "public" / "geo" / "thermaikos.json"
STATUS = ROOT / "data" / "derived" / "zone_status.json"
ZDIST = ROOT / "data" / "curated" / "zdm_zone_distance.csv"
STATIONS = ROOT / "data" / "curated" / "zdm_stations.csv"
INVENTORY = ROOT / "analysis" / "hab" / "03_event_inventory.csv"
MAP = ROOT / "app" / "src" / "pages" / "thermaikos" / "map.astro"
EPISODES = ROOT / "app" / "src" / "components" / "data" / "EpisodeExplorer.astro"
DATA_PAGE = ROOT / "app" / "src" / "pages" / "thermaikos" / "data.astro"
OFFICIAL = ROOT / "app" / "src" / "lib" / "reference" / "official.ts"
REGEN = ROOT / "tools" / "analysis" / "regen_derived.sh"
GEN = ROOT / "tools" / "build" / "build_map_data.py"

# Πεδία του zone_status.json που ΔΕΝ επιτρέπεται να ξαναζήσουν μέσα στο geo JSON.
STATUS_KEYS = {"status", "since", "reason", "organism", "ada", "url", "source_url",
               "source_document", "stale_days", "latest_decision_date", "latest_decision_type",
               "days_since_latest_decision", "status_resolution_confidence"}

OK = [0]
FAIL: list[str] = []


def check(cond: bool, msg: str) -> None:
    if cond:
        OK[0] += 1
        print(f"  ✓ {msg}")
    else:
        FAIL.append(msg)
        print(f"  ✗ {msg}")


def km(v: str | None) -> float | None:
    return float(v) if v not in ("", None) else None


def split(v: str) -> list[str]:
    return [x for x in (v or "").split("|") if x]


def canon() -> dict:
    return dict(
        status=json.loads(STATUS.read_text(encoding="utf-8")),
        zdist={r["zone"]: r for r in csv.DictReader(ZDIST.open(encoding="utf-8"))},
        stations={r["station"]: r for r in csv.DictReader(STATIONS.open(encoding="utf-8"))},
        inv=list(csv.DictReader(INVENTORY.open(encoding="utf-8"))),
    )


def problems(geo: dict, c: dict) -> list[str]:
    """Κάθε απόκλιση geo ↔ πηγές, με κωδικό ελέγχου μπροστά. Κενή λίστα = συνεπές."""
    out: list[str] = []
    zs = c["status"]["zones"]
    zd = c["zdist"]

    # ── Z1 ── ονόματα ζωνών
    names = [z["zone"] for z in geo["zones"]]
    if len(names) != len(set(names)):
        out.append(f"Z1 διπλή ζώνη στο geo: {names}")
    if set(names) != set(zs):
        out.append(f"Z1 ζώνες geo ≠ zone_status.json — μόνο geo: {sorted(set(names) - set(zs))} · "
                   f"μόνο zone_status: {sorted(set(zs) - set(names))}")

    # ── Z2 ── κανένα δεύτερο αντίγραφο καθεστώτος
    for z in geo["zones"]:
        leaked = sorted(STATUS_KEYS & set(z))
        if leaked:
            out.append(f"Z2 {z['zone']}: αντίγραφο καθεστώτος μέσα στο geo {leaked} — "
                       "τα popup το παίρνουν από το official(), όχι από εδώ")
    if geo.get("meta", {}).get("as_of") != c["status"]["_meta"]["as_of"]:
        out.append(f"Z2 meta.as_of {geo.get('meta', {}).get('as_of')} ≠ "
                   f"zone_status {c['status']['_meta']['as_of']}")

    # ── Z3 ── απόσταση και θέση, ξαναϋπολογισμένες ανεξάρτητα
    for z in geo["zones"]:
        row = zd.get(z["zone"])
        if row is None:
            out.append(f"Z3 {z['zone']}: λείπει από το zdm_zone_distance.csv")
            continue
        want = km(row["km_min"])
        if z.get("km_to_ref") != want:
            out.append(f"Z3 {z['zone']}: km geo {z.get('km_to_ref')} ≠ zdm_zone_distance {want}")
        pts = [c["stations"][s] for s in (row["stations"] or "").split() if s in c["stations"]]
        if pts:
            lat = sum(float(p["lat"]) for p in pts) / len(pts)
            lon = sum(float(p["lon"]) for p in pts) / len(pts)
            if z["lat"] is None or abs(z["lat"] - lat) > 1e-9 or abs(z["lon"] - lon) > 1e-9:
                out.append(f"Z3 {z['zone']}: θέση geo ({z['lat']}, {z['lon']}) ≠ μέσος σταθμών ({lat}, {lon})")
        elif z["lat"] is not None or z["lon"] is not None:
            out.append(f"Z3 {z['zone']}: θέση χωρίς κανέναν σταθμό στο μητρώο — εφευρεμένη συντεταγμένη")
        if (z["lat"] is None) != (want is None):
            out.append(f"Z3 {z['zone']}: θέση και απόσταση διαφωνούν για το αν η ζώνη είναι στο μητρώο")

    # ── E1 ── σύνολο επεισοδίων
    tox = {r["event_id"]: r for r in c["inv"] if r["target_class"] == "toxic_phytoplankton"}
    other = {r["event_id"] for r in c["inv"] if r["target_class"] != "toxic_phytoplankton"}
    ids = [e["id"] for e in geo["episodes"]]
    if len(ids) != len(set(ids)):
        out.append("E1 διπλό id επεισοδίου στο geo")
    extra = sorted(set(ids) - set(tox))
    if extra:
        mixed = sorted(set(extra) & other)
        out.append(f"E1 ids στο geo που ΔΕΝ είναι τοξικά επεισόδια του inventory: {extra}"
                   + (f" (βιοτοξίνη στο ίδιο στρώμα: {mixed})" if mixed else ""))
    missing = sorted(set(tox) - set(ids))
    if missing:
        out.append(f"E1 τοξικά επεισόδια του inventory που λείπουν από τον χάρτη: {missing}")

    # ── E2/E3 ── πεδίο προς πεδίο, και ο κανόνας θέσης
    for e in geo["episodes"]:
        r = tox.get(e["id"])
        if r is None:
            continue
        want = dict(
            date=r["decision_start"], zones=split(r["zones"]), genera=split(r["genera"]),
            cells=int(float(r["max_cells_l"])) if r["max_cells_l"] else None,
            km=km(r["min_km_to_node"]),
            days=int(float(r["closure_days"])) if r["closure_days"] else None,
        )
        for k, v in want.items():
            if e.get(k) != v:
                out.append(f"E2 {e['id']}.{k}: geo {e.get(k)!r} ≠ inventory {v!r} — "
                           f"το «καρτέλα» θα άνοιγε άλλο επεισόδιο")
        if e.get("ada") not in split(r["source_documents"]):
            out.append(f"E2 {e['id']}: ΑΔΑ {e.get('ada')} δεν είναι έγγραφο του επεισοδίου")
        placed = any(z in zd and km(zd[z]["km_min"]) is not None for z in want["zones"])
        if (e["lat"] is not None) != placed:
            out.append(f"E3 {e['id']}: θέση {'υπάρχει' if e['lat'] is not None else 'λείπει'} ενώ "
                       f"{'κάποια' if placed else 'καμία'} ζώνη του ({want['zones']}) είναι στο μητρώο")
    return out


def page_counts(geo: dict, c: dict) -> dict:
    """Τα πλήθη που τυπώνει το /map, υπολογισμένα ΑΠΟ ΤΙΣ ΠΗΓΕΣ (όπως το map.astro)."""
    zd = c["zdist"]
    has = lambda z: z in zd and km(zd[z]["km_min"]) is not None  # noqa: E731
    tox = [r for r in c["inv"] if r["target_class"] == "toxic_phytoplankton"]
    unm = [r for r in tox if not any(has(z) for z in split(r["zones"]))]
    ranked = sorted((km(zd[z]["km_min"]), z) for z in c["status"]["zones"] if has(z))
    return dict(
        zones=len(c["status"]["zones"]),
        zones_drawn=sum(1 for z in c["status"]["zones"] if has(z)),
        zones_no_pos=sorted(z for z in c["status"]["zones"] if not has(z)),
        episodes=len(tox), mapped=len(tox) - len(unm),
        unmapped=[r["event_id"] for r in unm],
        unmapped_zones=sorted({z for r in unm for z in split(r["zones"])}),
        nearest=ranked[0] if ranked else None,
        geo_zones_drawn=sum(1 for z in geo["zones"] if z["lat"] is not None),
        geo_mapped=sum(1 for e in geo["episodes"] if e["lat"] is not None),
    )


def main() -> int:
    c = canon()

    print("T0 — το geo JSON ξαναχτίζεται ίδιο από τις σημερινές πηγές")
    before = GEO.read_bytes()
    spec = importlib.util.spec_from_file_location("build_map_data", GEN)
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    with contextlib.redirect_stdout(io.StringIO()):
        rc = gen.main()
    after = GEO.read_bytes()
    if after != before:
        GEO.write_bytes(before)   # ο φύλακας ΔΕΝ γράφει· επαναφέρει και σπάει
    check(rc == 0 and after == before,
          "app/public/geo/thermaikos.json == έξοδος του build_map_data.py "
          "(αν όχι: οι πηγές άλλαξαν και ο generator δεν ξανάτρεξε — τρέξ' τον)")

    geo = json.loads(GEO.read_text(encoding="utf-8"))
    found = problems(geo, c)
    for code in ("Z1", "Z2", "Z3", "E1", "E2", "E3"):
        mine = [p for p in found if p.startswith(code)]
        check(not mine, f"{code} " + ({"Z1": "ζώνες geo == zone_status.json",
                                       "Z2": "κανένα αντίγραφο καθεστώτος στο geo",
                                       "Z3": "km == zdm_zone_distance.csv, θέση == μέσος σταθμών",
                                       "E1": "ids επεισοδίων == τοξικά του inventory",
                                       "E2": "ημερομηνία/ζώνες/γένη/κύτταρα/km/ημέρες/ΑΔΑ ίδια",
                                       "E3": "θέση ⇔ ζώνη στο μητρώο"}[code])
              + ("" if not mine else "\n      " + "\n      ".join(mine[:6])))

    print("A — τα deep links του χάρτη οδηγούν σε καρτέλα που υπάρχει")
    ex = EPISODES.read_text(encoding="utf-8")
    mp = MAP.read_text(encoding="utf-8")
    # 2026-09-13 (ia_plan 05, ομάδες ανά έτος): οι καρτέλες δεν αποδίδονται πια με ένα
    # `sorted.map`, αλλά `groups` (ΚΑΘΕ έτος του tox) × `sorted.filter(έτος)` × `list.map`. Η αλυσίδα
    # ελέγχεται κρίκο-κρίκο: έτη από ΟΛΑ τα tox, ομάδες από ΟΛΑ τα έτη, και η καρτέλα μέσα στο list.map.
    check(bool(re.search(r"const tox = toxic\(\);", ex))
          and bool(re.search(r"const sorted = \[\.\.\.tox\]", ex))
          and bool(re.search(r"const years = \[\.\.\.new Set\(tox\.map\(\(e\) => e\.decisionStart\.slice\(0, 4\)\)\)\]", ex))
          and bool(re.search(r"const groups = \[\.\.\.years\]\.reverse\(\)\.map\(\(y\) => \(\{ y, list: sorted\.filter\(\(e\) => e\.decisionStart\.startsWith\(y\)\) \}\)\)", ex))
          and bool(re.search(r"groups\.map\([\s\S]{0,400}list\.map\(\(e, i\) => \{[\s\S]{0,600}<details id=\{e\.id\}>", ex)),
          "το EpisodeExplorer.astro αποδίδει <details id={e.id}> για ΚΑΘΕ τοξικό επεισόδιο του inventory")
    check("data-explore={to('/data')}" in mp and "${explore}#${esc(e.id)}" in mp,
          "το popup επεισοδίου στοχεύει /data#<id του geo> — άρα E1 ⇒ η καρτέλα υπάρχει")
    anchors = sorted(set(re.findall(r"to\('/data#([A-Za-z][A-Za-z0-9_-]*)'\)|\$\{explore\}#([A-Za-z][A-Za-z0-9_-]*)\"", mp)))
    check(bool(anchors), "ο έλεγχος βρήκε τους συνδέσμους του χάρτη προς το /data")
    for a, b in anchors:
        check(f'id="{a or b}"' in ex + DATA_PAGE.read_text(encoding="utf-8"), f"/data#{a or b} του map.astro υπάρχει ως id στη σελίδα")

    print("S — τα popup παίρνουν καθεστώς από την ίδια πηγή με τον πίνακα")
    check("data/derived/zone_status.json" in OFFICIAL.read_text(encoding="utf-8"),
          "το official() διαβάζει το data/derived/zone_status.json")
    check(bool(re.search(r"const o = official\(\);", mp))
          and bool(re.search(r"const popupStatus = \{[\s\S]*?o\.zones\.map", mp))
          and "data-status={JSON.stringify(popupStatus)}" in mp,
          "map.astro: popupStatus χτίζεται από official().zones και περνά ως data-status")
    check("el.dataset.status" in mp and "Object.entries(st.zones)" in mp,
          "map.astro: οι δείκτες ζωνών σχεδιάζονται από το data-status, όχι από geo.zones")
    check(not re.search(r"type Z = \{[^}]*\bstatus\b", mp),
          "map.astro: ο τύπος ζώνης του geo δεν έχει πεδίο status")
    check("Δεν αφορά κολύμβηση" in mp and "Αφορά διάθεση οστράκων" in mp,
          "map.astro: «Αφορά διάθεση οστράκων — Δεν αφορά κολύμβηση» υπάρχει (πίνακας και popup)")

    print("P — τα πλήθη της σελίδας")
    pc = page_counts(geo, c)
    check(pc["zones_drawn"] == pc["geo_zones_drawn"],
          f"ζώνες σχεδιασμένες: πηγές {pc['zones_drawn']} == geo {pc['geo_zones_drawn']} "
          f"(από {pc['zones']}· χωρίς θέση: {pc['zones_no_pos']})")
    check(pc["mapped"] == pc["geo_mapped"],
          f"επεισόδια σχεδιασμένα: πηγές {pc['mapped']} == geo {pc['geo_mapped']} (από {pc['episodes']})")
    check(set(pc["unmapped_zones"]) <= set(pc["zones_no_pos"]),
          f"τα μη σχεδιασμένα {pc['unmapped']} αφορούν μόνο ζώνες χωρίς θέση {pc['unmapped_zones']}")
    check(pc["zones"] == len(c["status"]["zones"]) and "Παλιομάνα" not in pc["zones_no_pos"],
          f"η Παλιομάνα έχει θέση· πλησιέστερη ζώνη με αποφάσεις: {pc['nearest']}")

    print("R — αλυσίδα αναγέννησης")
    if REGEN.exists() or (ROOT / "tools" / "publish").exists():      # λείπει μόνο από το ανοιχτό repo, που δεν έχει tools/publish
        calls = [l for l in REGEN.read_text(encoding="utf-8").splitlines() if l.startswith("$VENV ")]
        check("$VENV tools/build/build_map_data.py" in calls
              and calls.index("$VENV tools/build/build_map_data.py") > calls.index("$VENV tools/build/build_provenance.py"),
              "το regen_derived.sh καλεί το build_map_data.py στο πάντα-εκτελούμενο τέλος του")
    else:
        print("  · το regen_derived.sh δεν υπάρχει εδώ — παραλείπεται")

    print("M — μεταλλάξεις: κάθε έλεγχος σπάει στο σφάλμα του")
    tox_ids = [e["id"] for e in geo["episodes"]]
    bio = next(r["event_id"] for r in c["inv"] if r["target_class"] != "toxic_phytoplankton")

    def mut(name: str, code: str, f) -> None:
        g = copy.deepcopy(geo)
        f(g)
        hit = [p for p in problems(g, c) if p.startswith(code)]
        check(bool(hit), f"{name} → πιάνεται από {code}")

    mut("λείπει η Παλιομάνα", "Z1", lambda g: g.update(zones=[z for z in g["zones"] if z["zone"] != "Παλιομάνα"]))
    mut("επιστρέφει status στις ζώνες", "Z2", lambda g: g["zones"][0].update(status="NO_MEASURE"))
    mut("Παλιομάνα «εκτός μητρώου» (km=None)", "Z3",
        lambda g: next(z for z in g["zones"] if z["zone"] == "Παλιομάνα").update(km_to_ref=None))
    mut("ζώνη χωρίς σταθμούς αποκτά θέση", "Z3",
        lambda g: next(z for z in g["zones"] if z["lat"] is None).update(lat=40.5, lon=22.8))

    def shift(g):   # ΤΟ ΠΡΑΓΜΑΤΙΚΟ ΣΦΑΛΜΑ: θεσιακά ids μετατοπισμένα κατά ένα
        for e, new in zip(g["episodes"], tox_ids[1:] + tox_ids[:1]):
            e["id"] = new
    mut("ids μετατοπισμένα κατά ένα", "E2", shift)
    mut("βιοτοξίνη στο στρώμα τοξικού", "E1", lambda g: g["episodes"][0].update(id=bio))
    mut("ένα επεισόδιο λείπει", "E1", lambda g: g["episodes"].pop())
    mut("κύτταρα αλλαγμένα", "E2", lambda g: next(e for e in g["episodes"] if e["cells"]).update(cells=1))
    mut("επεισόδιο μόνο-Κλειδί αποκτά θέση", "E3",
        lambda g: next(e for e in g["episodes"] if e["lat"] is None).update(lat=40.5, lon=22.8))

    print(f"\nΠλήθη /map από τις πηγές: ζώνες {pc['zones_drawn']}/{pc['zones']} σχεδιασμένες · "
          f"επεισόδια {pc['mapped']}/{pc['episodes']} · μη σχεδιασμένα {pc['unmapped']} "
          f"({', '.join(pc['unmapped_zones'])}) · πλησιέστερη {pc['nearest'][1]} {pc['nearest'][0]} km")
    print(f"{OK[0]} πέρασαν · {len(FAIL)} απέτυχαν")
    for m in FAIL:
        print("  ΑΠΕΤΥΧΕ:", m.split("\n")[0])
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
