#!/usr/bin/env python3
"""
ΦΥΛΑΚΑΣ ΤΩΝ ΠΕΡΙΟΧΩΝ (D-64). Μόνο stdlib και αρχεία του repo.

Ρ1  κάθε αρχείο του config/regions διαβάζεται και στέκει
Ρ2  ο Θερμαϊκός: οι ίδιοι αριθμοί όπου υπάρχουν και αλλού (site, αναλύσεις, λήψεις). Τα παλιά σημεία τα διαβάζουν scripts και μένουν εκεί
Ρ3  ο έλεγχος πιάνει τα συνηθισμένα λάθη: κλειδί που λείπει, λάθος όνομα, lat και lon ανάποδα, σημείο έξω από το κουτί
Ρ4  δύο περιοχές δεν γράφουν ποτέ στον ίδιο φάκελο

ΔΕΝ ελέγχει αν τα στοιχεία μιας αδημοσίευτης περιοχής είναι φρέσκα ή υπάρχουν: ο φύλακας τρέχει πριν από κάθε ανανέωση του ζωντανού site,
και μια περιοχή που δεν δημοσιεύεται δεν πρέπει να μπορεί να τη σταματήσει.
"""
from __future__ import annotations

import ast
import copy
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import regions as G  # noqa: E402

ok = fail = 0


def check(cond, msg: str) -> None:
    global ok, fail
    if cond:
        ok += 1
    else:
        fail += 1
        print(f"  ✗ {msg}")


def text(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


# ── Ρ1 ──
all_ = {}
for slug in G.slugs():
    try:
        all_[slug] = G.load(slug)
        check(True, "")
    except (G.BadRegion, ValueError, KeyError, TypeError) as e:
        check(False, f"Ρ1 {slug}: {type(e).__name__}: {e}")
check(G.HOME in all_ and all_[G.HOME].published, "Ρ1 λείπει ο Θερμαϊκός, ή δεν είναι δημοσιευμένος")

# ── Ρ2 ──
home = G.load()
c = home.cfg
nums = lambda s: tuple(float(x) for x in re.findall(r"-?\d+\.?\d*", s))  # noqa: E731
sides = lambda b: (b["west"], b["east"], b["south"], b["north"])  # noqa: E731
site = re.search(r"REF_POINT = \{ label: '([^']+)', lat: ([\d.]+), lon: ([\d.]+)", text("app/src/lib/config.ts"))
check((site[1], float(site[2]), float(site[3])) == (c["point"]["label"], *home.point), "Ρ2 το REF_POINT του config.ts δεν είναι το σημείο του αρχείου")
geo = text("app/src/lib/ui/geo.ts")
for name, box in (("GULF", c["map"]["box"]), ("SATFRAME", c["map"]["coast"])):
    m = re.search(rf"export const {name} = box\(([^)]*)\)", geo)
    check(m and nums(m[1])[:4] == sides(box), f"Ρ2 το {name} του geo.ts δεν είναι το κουτί του αρχείου")
route = json.loads(text("app/src/lib/routes.json"))["region"]
check((route["slug"], route["name"]) == (home.slug, c["name"]), "Ρ2 το routes.json λέει άλλη περιοχή")
tree = ast.parse(text("tools/analysis/common.py"))
targets = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "TARGETS")
check(tuple(targets["inner"]) == home.point, "Ρ2 το TARGETS['inner'] των αναλύσεων δεν είναι το σημείο του αρχείου")
m = re.search(r"^BBOX = dict\((.*?)\)", text("tools/copernicus/fetch_thermaikos.py"), re.S | re.M)
check(m and nums(m[1]) == sides(c["sea"]["box"]), "Ρ2 το BBOX του fetch_thermaikos.py δεν είναι το sea.box: το ιστορικό SST έχει κατέβει με εκείνο")

# ── Ρ3 ──
def broken(change) -> list[str]:
    x = copy.deepcopy(c)
    change(x)
    return G.problems(x, home.slug)


check(broken(lambda x: None) == [], "Ρ3 το σωστό αρχείο βγήκε λάθος")
for what, change in {
    "χωρίς σταθμό": lambda x: x["weather"].pop("station"),
    "λάθος κλειδί": lambda x: x["sea"].update(pixle={}),
    "lat και lon ανάποδα": lambda x: x["point"].update(lat=22.936, lon=40.616),
    "άλλο slug": lambda x: x.update(slug="saronikos"),
    "published με κείμενο": lambda x: x.update(published="false"),
    "κουτί ανάποδα": lambda x: x["sea"].update(box={"west": 23.2, "east": 22.5, "south": 40.3, "north": 40.7}),
    "pixel έξω από το κουτί": lambda x: x["sea"]["pixel"].update(lat=39.0),
    "σταθμός δρόμου που δεν υπάρχει": lambda x: x["air"]["street"].update(id="GR9999A"),
    "έκταση κύματος με δύο κορυφές": lambda x: x["wave"].update(area=[[22.6, 40.3], [22.7, 40.3]]),
    "έκταση κύματος έξω από την ακτογραμμή": lambda x: x["map"].update(coast={"west": 22.62, "east": 23.08, "south": 40.36, "north": 40.69}),
    "θέση κάμερας χωρίς λεζάντα": lambda x: x["scene"]["views"]["/sea"].pop("label"),
    "κάμερα κάτω από τη θάλασσα": lambda x: x["scene"]["views"]["/sea"].update(el=-3),
    "κανένα θέμα": lambda x: [x.pop(t) for t in G.TOPICS],
}.items():
    check(broken(change), f"Ρ3 πέρασε: {what}")
square = [[0, 0], [2, 0], [2, 2], [0, 2]]
check([G.in_area(y, x, square) for x, y in ((1, 1), (3, 1), (1, 3), (-1, 1))] == [True, False, False, False], "Ρ3 σημείο σε πολύγωνο")

# ── Ρ4 ──
where = [p for r in all_.values() for p in (r.derived, r.external("copernicus"), r.external("cams"), r.external("conclusions"))]
check(len(where) == len(set(where)), "Ρ4 δύο περιοχές γράφουν στον ίδιο φάκελο")
check(home.derived == ROOT / "data/derived" and home.external("cams") == ROOT / "data/external/cams", "Ρ4 τα αρχεία του Θερμαϊκού μετακινήθηκαν: τα γράφει το live-refresh.yml")

print(f"regions: {ok} ✓ · {fail} ✗  ({', '.join(f'{s}' + ('' if r.published else ' (αδημοσίευτη)') for s, r in all_.items())})")
raise SystemExit(1 if fail else 0)
