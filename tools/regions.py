#!/usr/bin/env python3
"""
ΠΕΡΙΟΧΕΣ (Φάση 4, D-64) — ο ένας αναγνώστης του `config/regions/<slug>.json`. Μόνο stdlib.

ΜΙΑ ΠΕΡΙΟΧΗ ΕΙΝΑΙ ΕΝΑ ΑΡΧΕΙΟ. Εκεί γράφεται μόνο ό,τι ΔΙΑΛΕΓΕΙ άνθρωπος: ονόματα, σημεία, κουτιά, σταθμοί. Ό,τι ΜΕΤΡΙΕΤΑΙ (διόρθωση του
ανέμου, τι είναι ψηλό κύμα, πόσο συχνά βγήκε σωστό) έρχεται από τη δοκιμή της ΙΔΙΑΣ περιοχής, στο δικό της `conclusions_backtest.json`:
έτσι αριθμός του Θερμαϊκού δεν μπορεί να βρεθεί κάτω από άλλον τίτλο.

ΠΟΥ ΖΟΥΝ ΤΑ ΑΡΧΕΙΑ. Κάθε περιοχή έχει δικό της φάκελο: `data/derived/<slug>/` και `data/external/regions/<slug>/`. Εξαίρεση ο Θερμαϊκός, που μένει
στη ρίζα: εκεί τον γράφει το `live-refresh.yml` και από εκεί τον διαβάζουν όλες οι αναλύσεις.

ΧΡΗΣΗ ΣΕ SCRIPT:  import regions; ap.add_argument("--region", **regions.ARG); r = regions.load(a.region)
Πώς προστίθεται περιοχή: `config/regions/README.md`. Τον ίδιο φάκελο διαβάζει το site (`app/src/lib/regions.ts`).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "regions"
HOME = "thermaikos"
TOPICS = ("sea", "weather", "air", "wave", "shellfish")      # με αυτή τη σειρά βγαίνουν παντού
GREECE = {"west": 19.0, "east": 30.0, "south": 34.0, "north": 42.0}

# Υποχρεωτικά και προαιρετικά κλειδιά. Κλειδί εκτός λίστας = σφάλμα: ένα «statoin» δεν περνά για «δεν έχει σταθμό».
NEEDS = {
    "": ({"slug", "published", "name", "gen", "acc", "point", "map"}, {*TOPICS, "scene"}),
    "point": ({"label", "lat", "lon"}, set()),
    "map": ({"box", "coast", "towns"}, set()),
    "sea": ({"near", "pixel", "box"}, {"in_situ"}),
    "sea.pixel": ({"lat", "lon"}, set()),
    "weather": ({"at", "of", "station"}, {"point"}),
    "weather.station": ({"id", "name"}, set()),
    "weather.point": ({"lat", "lon"}, set()),
    "air": ({"box", "city", "stations", "stations_of"}, {"street"}),
    "air.street": ({"id", "of"}, set()),
    "wave": ({"at", "note", "box", "area"}, set()),
    "shellfish": ({"authority"}, set()),
    # Η τρισδιάστατη σκηνή της αρχικής (D-67). Προαιρετική: περιοχή χωρίς αυτήν δείχνει τον στατικό χάρτη.
    "scene": ({"box", "land_x", "sea_x", "station", "pins", "places"}, {"views"}),
    "scene.station": ({"lat", "lon"}, set()),
}


class BadRegion(ValueError):
    pass


def inside(lat: float, lon: float, b: dict) -> bool:
    return b["south"] <= lat <= b["north"] and b["west"] <= lon <= b["east"]


def in_area(lat: float, lon: float, area: list) -> bool:
    """Σημείο μέσα σε πολύγωνο [[lon, lat], …] (ray casting)."""
    hit = False
    for (x1, y1), (x2, y2) in zip(area, area[1:] + area[:1]):
        if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def problems(cfg: dict, slug: str) -> list[str]:
    """Τι λείπει ή δεν στέκει, σε λόγια. Κενή λίστα = εντάξει."""
    out: list[str] = []
    for part, (must, may) in NEEDS.items():
        d = cfg
        for key in filter(None, part.split(".")):
            d = (d or {}).get(key)
        if d is None:
            continue
        out += [f"λείπει το «{part + '.' if part else ''}{k}»" for k in sorted(must - set(d))]
        out += [f"άγνωστο κλειδί «{part + '.' if part else ''}{k}»" for k in sorted(set(d) - must - may)]
    if out:
        return out
    if cfg["slug"] != slug or not re.fullmatch(r"[a-z][a-z0-9-]{2,30}", slug):
        out.append(f"το slug «{cfg['slug']}» δεν είναι το όνομα του αρχείου, ή δεν είναι πεζά λατινικά")
    if not isinstance(cfg["published"], bool):
        out.append("το «published» θέλει true ή false")
    if not any(t in cfg for t in TOPICS):
        out.append("κανένα θέμα")
    p = cfg["point"]
    if not inside(p["lat"], p["lon"], GREECE):
        out.append("το σημείο αναφοράς είναι έξω από την Ελλάδα (lat και lon ανάποδα;)")
    boxes = {"map.box": cfg["map"]["box"], "map.coast": cfg["map"]["coast"], **{f"{t}.box": cfg[t]["box"] for t in (*TOPICS, "scene") if "box" in cfg.get(t, {})}}
    for name, b in boxes.items():
        if set(b) != {"west", "east", "south", "north"} or not (b["west"] < b["east"] and b["south"] < b["north"]):
            out.append(f"{name}: θέλει west < east και south < north")
        elif not (inside(b["south"], b["west"], GREECE) and inside(b["north"], b["east"], GREECE)):
            out.append(f"{name}: έξω από την Ελλάδα")
    if out:
        return out
    b, c = cfg["map"]["box"], cfg["map"]["coast"]
    if not (inside(b["south"], b["west"], c) and inside(b["north"], b["east"], c)):
        out.append("το map.box βγαίνει έξω από το map.coast")
    for t in ("sea", "air"):
        if t in cfg and not inside(p["lat"], p["lon"], cfg[t]["box"]):
            out.append(f"το σημείο αναφοράς είναι έξω από το {t}.box")
    if "sea" in cfg and not inside(cfg["sea"]["pixel"]["lat"], cfg["sea"]["pixel"]["lon"], cfg["sea"]["box"]):
        out.append("το sea.pixel είναι έξω από το sea.box")
    if "air" in cfg and (s := cfg["air"].get("street")) and s["id"] not in cfg["air"]["stations"]:
        out.append(f"ο σταθμός δρόμου {s['id']} δεν είναι στα air.stations")
    if "scene" in cfg:
        s, b = cfg["scene"], cfg["scene"]["box"]
        if not (1 <= s["land_x"] <= 5 and 1 <= s["sea_x"] <= 60):
            out.append("scene: η υπερύψωση θέλει 1–5 στη στεριά και 1–60 στον βυθό")
        away = [x.get("name", "station") for x in (s["station"], *s["places"]) if not inside(x["lat"], x["lon"], b)]
        away += [t for t, q in (("sea.pixel", cfg.get("sea", {}).get("pixel")),) if q and not inside(q["lat"], q["lon"], b)]
        away += ["wave.area"] if "wave" in cfg and not all(inside(y, x, b) for x, y in cfg["wave"]["area"]) else []
        for page, v in s.get("views", {}).items():
            if not (page.startswith("/") and set(v) == {"label", "x", "z", "dist", "az", "el", "shift", "at"} and v["label"] and 1 <= v["dist"] <= 16 and 5 <= v["el"] <= 89 and len(v["shift"]) == 2):
                out.append(f"scene.views {page}: θέλει label, x, z, dist (1–16), az, el (5–89), shift [x, y] και at")
        if away:
            out.append(f"έξω από το scene.box: {', '.join(away)}")
        if missing := [t for t in TOPICS[:4] if t in cfg and not s["pins"].get(t)]:
            out.append(f"scene.pins: λείπει η ετικέτα για {', '.join(missing)}")
    if "wave" in cfg:
        a, b = cfg["wave"]["area"], cfg["wave"]["box"]
        if len(a) < 3 or not all(inside(y, x, b) for x, y in a):
            out.append("το wave.area θέλει τουλάχιστον 3 κορυφές [lon, lat] μέσα στο wave.box")
        if not all(inside(y, x, c) for x, y in a):
            out.append("το wave.area βγαίνει έξω από το map.coast: δεν ελέγχεται αν είναι στο ίδιο νερό")
    return out


@dataclass(frozen=True)
class Region:
    slug: str
    cfg: dict

    @property
    def published(self) -> bool:
        return self.cfg["published"]

    @property
    def point(self) -> tuple[float, float]:
        return self.cfg["point"]["lat"], self.cfg["point"]["lon"]

    @property
    def weather_point(self) -> tuple[float, float]:
        """Το σημείο της πρόγνωσης: δίπλα στο όργανο της δοκιμής, αν το αρχείο το ορίζει· αλλιώς το σημείο αναφοράς."""
        p = self.cfg["weather"].get("point", self.cfg["point"])
        return p["lat"], p["lon"]

    @property
    def topics(self) -> list[str]:
        return [t for t in TOPICS if t in self.cfg]

    def topic(self, name: str) -> dict:
        """Οι ρυθμίσεις ενός θέματος μαζί με το όνομα της περιοχής στις πτώσεις του: ό,τι χρειάζεται μια πρόταση."""
        return {"name": self.cfg["name"], "gen": self.cfg["gen"], "acc": self.cfg["acc"], **self.cfg[name]}

    @property
    def derived(self) -> Path:
        d = ROOT / "data" / "derived"
        return d if self.slug == HOME else d / self.slug

    def external(self, kind: str) -> Path:
        d = ROOT / "data" / "external"
        return d / kind if self.slug == HOME else d / "regions" / self.slug / kind


def slugs() -> list[str]:
    return sorted(p.stem for p in CONFIG.glob("*.json"))


def load(slug: str = HOME, folder: Path = CONFIG) -> Region:
    path = folder / f"{slug}.json"
    if not path.exists():
        raise BadRegion(f"δεν υπάρχει περιοχή «{slug}» — υπάρχουν: {', '.join(slugs())}")
    cfg = json.loads(path.read_text(encoding="utf-8"))
    bad = problems(cfg, slug)
    if bad:
        raise BadRegion(f"{path.name}: " + " · ".join(bad))
    return Region(slug, cfg)


def bounds(b: dict) -> dict:
    """Το κουτί όπως το ζητά η βιβλιοθήκη του Copernicus Marine."""
    return dict(minimum_longitude=b["west"], maximum_longitude=b["east"], minimum_latitude=b["south"], maximum_latitude=b["north"])


ARG = dict(default=HOME, choices=slugs(), help=f"περιοχή από το config/regions (προεπιλογή {HOME})")
