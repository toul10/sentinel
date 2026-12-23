#!/usr/bin/env python3
"""ΕΛΕΓΧΟΣ ΠΡΙΝ ΤΗ ΔΗΜΟΣΙΕΥΣΗ — ό,τι βγαίνει δημόσια δεν ξαναμπαίνει μέσα.

    tools/copernicus/.venv/bin/python3 tools/deploy/publish_preflight.py --site
    tools/copernicus/.venv/bin/python3 tools/deploy/publish_preflight.py --signal   # μόνο το σήμα, JSON

ΓΙΑΤΙ ΥΠΑΡΧΕΙ. Ένα δημόσιο site αντιγράφεται και γίνεται screenshot: ό,τι βγει, δεν μαζεύεται. Ο έλεγχος **μετράει** τι θα
έφευγε, δεν το υποθέτει. Τρεις κίνδυνοι στο χτισμένο `app/dist/`: **φράσεις για δικό μας όργανο** (D-60), **δοκιμαστική
περιοχή** (D-64) και **ευρετηρίαση**.

Ο έλεγχος **δεν αποφασίζει**. Τυπώνει τι θα φύγει και γιατί μπλοκάρει, και γυρίζει exit 1 ώστε να μην μπορεί να προσπεραστεί
από script. Κάθε φραγή αίρεται ρητά.

Tests: `python3 tools/deploy/publish_preflight_test.py` (περιλαμβάνει mutation: αφαίρεση του
`<meta name="robots">` από μία σελίδα, ή μία φράση για δικό μας σταθμό ⇒ ο έλεγχος σκάει).
"""
from __future__ import annotations

import argparse
import html as html_lib
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "app"
DIST = APP / "dist"
NGINX = ROOT / "tools" / "deploy" / "site" / "nginx.conf"
BLOCK: list[tuple[str, str]] = []
WARN: list[str] = []
OK: list[str] = []


def block(msg: str, tag: str = "") -> None:
    """Κάθε φραγή κουβαλά ΤΑΥΤΟΤΗΤΑ (`tag`), όχι μόνο κείμενο: τα tests διαλέγουν φραγή από
    το πεδίο, ποτέ ψάχνοντας λέξεις μέσα στο μήνυμα."""
    BLOCK.append((tag, msg))
def warn(msg: str) -> None: WARN.append(msg)
def ok(msg: str) -> None: OK.append(msg)


# ── ΤΟ ΣΗΜΑ ΤΟΥ BUILD: Ο ΔΙΑΚΟΠΤΗΣ ΤΟΥ OWNER ────────────────────────────────────────────────
# D-60, κανόνας 5: το αν το site μπαίνει στις μηχανές αναζήτησης το αποφασίζει ο owner, με ΕΝΑ πεδίο:
# `INDEXABLE` στο `app/src/lib/config.ts`. Διαβάζεται από τον ΙΔΙΟ κώδικα που χρησιμοποιεί το build, ποτέ από
# το κείμενο των σελίδων. Ως 2026-12-22 το έβγαζε η φάση του σταθμού (O-69).
SIGNAL_JS = r"""
const { INDEXABLE } = await import('./src/lib/config.ts');
console.log(JSON.stringify({ indexable: INDEXABLE, noindex_required: INDEXABLE !== true }));
"""

# FAIL-CLOSED: αν το σήμα δεν διαβάζεται (λείπει node, σπάει import, το πεδίο δεν είναι boolean), ισχύει η
# ΑΥΣΤΗΡΟΤΕΡΗ κατάσταση — noindex υποχρεωτικό. Για να φύγει το noindex χρειάζεται ΘΕΤΙΚΟ σήμα.
FAIL_CLOSED = {"indexable": False, "noindex_required": True}


def build_signal(app: Path = APP) -> dict:
    try:
        r = subprocess.run(["node", "--input-type=module", "-e", SIGNAL_JS], cwd=app,
                           capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        return {**FAIL_CLOSED, "source": "fail-closed", "error": f"{type(e).__name__}: {e}"}
    lines = r.stdout.strip().splitlines()
    sig = None
    if r.returncode == 0 and lines:
        try:
            sig = json.loads(lines[-1])
        except json.JSONDecodeError:
            sig = None
    if not isinstance(sig, dict) or any(not isinstance(sig.get(k), bool) for k in FAIL_CLOSED):
        err = r.stderr.strip().splitlines()
        why = next((l.strip() for l in err if "Error" in l), err[-1] if err else
                   f"το INDEXABLE δεν είναι boolean ({lines[-1][:80]})" if lines else f"exit {r.returncode}")
        return {**FAIL_CLOSED, "source": "fail-closed", "error": why[:300]}
    # Η Python εδώ μπορεί μόνο να ΣΦΙΞΕΙ, ποτέ να χαλαρώσει.
    sig["noindex_required"] = bool(sig["noindex_required"] or not sig["indexable"])
    return {**sig, "source": "config"}


def describe(signal: dict) -> str:
    s = (f"INDEXABLE={str(signal['indexable']).lower()} · "
         f"noindex_required={str(signal['noindex_required']).lower()}")
    if signal.get("source") == "fail-closed":
        s += f" · FAIL-CLOSED ({signal.get('error')})"
    return s


def is_redirect_stub(html: str) -> bool:
    """Στατικό redirect του Astro για παλιά διεύθυνση (`app/src/lib/routes.json`). Μια γραμμή χωρίς περιεχόμενο.

    Το όριο μεγέθους είναι ο κανόνας: μια ΚΑΝΟΝΙΚΗ σελίδα με `http-equiv="refresh"` δεν γλιτώνει τον έλεγχο.
    """
    return len(html) < 1000 and '<meta http-equiv="refresh"' in html


def html_pages(dist: Path) -> list[Path]:
    """Οι σελίδες του build, χωρίς τα redirect stubs: εκεί απαντά πρώτα το nginx, με την κεφαλίδα του."""
    if not dist.is_dir():
        return []
    return sorted(p for p in dist.rglob("*.html")
                  if not is_redirect_stub(p.read_text(encoding="utf-8", errors="ignore")))


_COMMENT = re.compile(r"<!--.*?-->", re.S)
_META = re.compile(r"<meta\b[^>]*>", re.I)
_HEAD_END = re.compile(r"</head\s*>", re.I)


def has_robots_noindex(html: str) -> bool:
    """`<meta name="robots" content="…noindex…">` ΜΕΣΑ στο `<head>` — μηχανικά αναγνώσιμο.

    Όχι μέσα σε σχόλιο HTML, όχι στο `<body>` (οι crawlers το αγνοούν εκεί), όχι `googlebot`.
    Σελίδα χωρίς `</head>` δεν φέρει meta — fail-closed.
    """
    m = _HEAD_END.search(html)
    if not m:
        return False
    head = _COMMENT.sub("", html[:m.start()])
    for tag in _META.findall(head):
        name = re.search(r"""\bname\s*=\s*(["']?)robots\1(?=[\s/>])""", tag, re.I)
        content = re.search(r"""\bcontent\s*=\s*(["'])(.*?)\1""", tag, re.I | re.S)
        if name and content and "noindex" in content.group(2).lower():
            return True
    return False


def nginx_robots_header(conf: str) -> bool:
    """`add_header X-Robots-Tag "…noindex…"` σε γραμμή που ΔΕΝ είναι σχόλιο."""
    for line in conf.splitlines():
        code = line.split("#", 1)[0]
        if re.search(r"""^\s*add_header\s+X-Robots-Tag\s+(["'])[^"']*noindex""", code, re.I):
            return True
    return False


def check_build(dist: Path = DIST) -> bool:
    if html_pages(dist):
        return True
    block("δεν υπάρχει χτισμένο `app/dist/` (ή δεν έχει ούτε ένα `.html`) — τρέξε `npm run build` πριν τον "
          "έλεγχο, αλλιώς ο έλεγχος δεν ξέρει τι πρόκειται να ανέβει", tag="no-build")
    return False


# ── ΦΡΑΓΗ 1: φράσεις που υπονοούν ΔΙΚΟ ΜΑΣ ΟΡΓΑΝΟ (D-60) ─────────────────────────────────────
# Από τις 2026-12-22 το site δεν έχει δικό του εξοπλισμό: κάθε τιμή είναι τρίτου. Μια φράση που ξαναγράφει
# «ο σταθμός μας» ή «δική μας μέτρηση» — σε σελίδα, σε attribute, σε JS ή σε JSON — θα έλεγε ψέματα για το
# από πού έρχεται ο αριθμός. Μπλοκάρει, δεν προειδοποιεί.
#
# Τα μοτίβα γράφονται ΚΑΝΟΝΙΚΟΠΟΙΗΜΕΝΑ (`norm()`: πεζά, χωρίς τόνους, τελικό «ς» → «σ»), ώστε να πιάνουν και
# κεφαλαία. Κάθε μοτίβο φέρει ένα παράδειγμα· το test απαιτεί το μοτίβο να το πιάνει ΣΕ ΚΑΘΕ κανάλι.
OWN_STATION: list[tuple[str, str]] = [
    (r"\bσταθμ(?:οσ|ου|ο|ε)\s+μασ\b", "ο σταθμός μας"),
    (r"\bδικ\w+\s+μασ\s+(?:\w+\s+)?(?:σταθμ|μετρησ|οργαν|αισθητηρ|κομβ|σημαδουρ)\w*", "δική μας μέτρηση"),
    (r"\b(?:αισθητηρ|οργαν|κομβ)\w*\s+μασ\b", "ο αισθητήρας μας"),
    (r"\bσταθμ\w*\s+(?:μετρησησ\s+)?του\s+εργου\b", "ο σταθμός του έργου"),
    (r"\b(?:προσωριν\w*\s+σημειο|σημειο\s+του\s+σταθμου)\b", "το σημείο του σταθμού"),
    (r"\bτοποθετηθ(?:ει|ηκε|ουν)\b", "δεν έχει τοποθετηθεί"),
    (r"\b(?:πριν|μετα|μεχρι)\s+(?:απο\s+)?την\s+(?:τοποθετηση|εγκατασταση)\b", "πριν την τοποθέτηση"),
    (r"\bδοκιμαστικ\w*\s+(?:τιμ|ροη)\w*", "δοκιμαστικές τιμές"),
    (r"\bγεννητρια\w*", "τιμή γεννήτριας"),
    (r"\bcold[\s_-]?start\b", "cold start"),
    (r"\b(?:demo_mode|demo-banner|trial-card|pre_deployment|km_to_node|thermaikos-pilot)\b", "PRE_DEPLOYMENT"),
    (r"""["']kind["']\s*:\s*["'](?:node|planned)["']""", '{"kind": "node"}'),
]
# Οι ΜΟΝΕΣ επιτρεπτές φράσεις που μοιάζουν: η ρητή άρνηση του /history για τα δείγματα του ΟΛΘ. Αυτολεξεί, όχι
# μοτίβο — μια νέα άρνηση μπαίνει εδώ με όνομα.
OWN_STATION_ALLOWED = ("Δεν είναι δικές μας μετρήσεις", "όχι δικές μας μετρήσεις")
SCANNED_SUFFIXES = {".html", ".js", ".json", ".svg", ".txt", ".xml", ".webmanifest"}


def norm(s: str) -> str:
    """Πεζά, χωρίς τόνους/διαλυτικά, «ς» → «σ», ένα κενό. «ΔΙΚΗ ΜΑΣ», «δική  μας» και «δικής μας» συγκρίνονται ίδια."""
    s = "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s.lower().replace("ς", "σ"))


_UNICODE_ESCAPE = re.compile(r"\\u([0-9a-fA-F]{4})")
_TAG = re.compile(r"<[^>]*>")
_INLINE_TAG = re.compile(r"</?(?:b|i|em|strong|span|a|code|abbr|small|sup|sub|mark|u|time|q|wbr)\b[^>]*>", re.I)


def scan_text(raw: str, suffix: str) -> str:
    """Ό,τι μπορεί να διαβαστεί από το αρχείο. HTML: το κείμενο χωρίς τα inline tags (ώστε το «δική <b>μας</b>
    μέτρηση» να μη σπάει στα δύο) και, χωριστά, τα ίδια τα tags — δηλαδή κάθε attribute και `data-*`."""
    if suffix == ".html":
        raw = _COMMENT.sub(" ", raw)
        text = _TAG.sub(" ¦ ", _INLINE_TAG.sub("", raw))
        return html_lib.unescape(text + " ¦ " + " ¦ ".join(_TAG.findall(raw)))
    return _UNICODE_ESCAPE.sub(lambda m: chr(int(m.group(1), 16)), raw)


def own_station_hits(text: str) -> list[str]:
    """Αποσπάσματα (κανονικοποιημένα) όπου το κείμενο μιλά για δικό μας όργανο."""
    t = norm(text)
    for phrase in OWN_STATION_ALLOWED:
        t = t.replace(norm(phrase), " ¦ ")
    return [t[max(0, m.start() - 40):m.end() + 40].strip()
            for pat, _ in OWN_STATION for m in re.finditer(pat, t)]


def check_own_station(dist: Path = DIST) -> None:
    files = sorted(p for p in dist.rglob("*") if p.is_file() and p.suffix in SCANNED_SUFFIXES)
    bad = []
    for p in files:
        hits = own_station_hits(scan_text(p.read_text(encoding="utf-8", errors="ignore"), p.suffix))
        bad += [f"{p.relative_to(dist).as_posix()}: «…{h}…»" for h in dict.fromkeys(hits)]
    if bad:
        block(f"D-60: το site δεν έχει δικό του εξοπλισμό, αλλά {len(bad)} φράσεις το υπονοούν: "
              + " | ".join(bad[:6]) + (" …" if len(bad) > 6 else ""), tag="own-station")
    else:
        ok(f"D-60: καμία φράση για δικό μας όργανο σε {len(files)} αρχεία (HTML, JS, JSON)")


# ── ΦΡΑΓΗ 1γ: ΜΟΝΟ ΔΗΜΟΣΙΕΥΜΕΝΕΣ ΠΕΡΙΟΧΕΣ ──────────────────────────────────────────────────────
def check_regions(dist: Path = DIST, config: Path = ROOT / "config" / "regions") -> None:
    """D-64: περιοχή με `"published": false` χτίζεται μόνο στο `app/dist-regions`. Ο owner τη δημοσιεύει γυρίζοντας το πεδίο, όχι ένα build."""
    regions = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(config.glob("*.json"))]
    drafts = [r["slug"] for r in regions if r.get("published") is not True]
    leaked = sorted({s for s in drafts for p in dist.rglob("*") if p.is_file() and p.suffix in SCANNED_SUFFIXES
                     and (s in p.relative_to(dist).parts or s in p.read_text(encoding="utf-8", errors="ignore"))})
    if leaked:
        block(f"D-64: το build έχει μέσα του περιοχή που δεν έχει δημοσιευτεί: {', '.join(leaked)}", tag="draft-region")
    else:
        ok(f"D-64: μόνο δημοσιευμένες περιοχές στο build ({', '.join(r['slug'] for r in regions if r['slug'] not in drafts)})")


# ── ΦΡΑΓΗ 1β: noindex ΣΕ ΚΑΘΕ ΣΕΛΙΔΑ, ή ΣΕ ΚΑΜΙΑ — ό,τι λέει ο διακόπτης ─────────────────────
def check_noindex_gate(dist: Path = DIST, signal: dict | None = None, nginx: Path = NGINX) -> None:
    """D-60, κανόνας 5, ως μηχανή και στις δύο κατευθύνσεις.

    `INDEXABLE=false` (ή σήμα που δεν διαβάζεται): ΚΑΘΕ `.html` του `dist/` — και το `404.html` — φέρει
    `<meta name="robots" content="noindex">` στο `<head>`, ΚΑΙ το `nginx.conf` στέλνει `X-Robots-Tag: noindex`.
    Μία σελίδα χωρίς meta ⇒ φραγή `noindex-missing`, που δεν αίρεται από κανένα flag.

    `INDEXABLE=true`: κανένα από τα δύο. Ένα ξεχασμένο meta ή η κεφαλίδα ⇒ φραγή `noindex-switch`: ο owner
    γύρισε τον διακόπτη και το site θα έμενε σιωπηλά έξω από τις μηχανές αναζήτησης.

    ΓΙΑΤΙ ΣΕ ΚΑΘΕ ΣΕΛΙΔΑ ΚΑΙ ΟΧΙ ΣΤΟ `Base.astro`: μια σελίδα που δεν περνά από το layout θα ανέβαινε χωρίς
    meta και ένας έλεγχος της πηγής θα έλεγε «παρόν».
    """
    signal = signal or FAIL_CLOSED
    pages = html_pages(dist)
    if not pages:
        return                                   # το `no-build` το μπλοκάρει ήδη το check_build
    missing = [p.relative_to(dist).as_posix() for p in pages
               if not has_robots_noindex(p.read_text(encoding="utf-8", errors="ignore"))]
    with_meta = len(pages) - len(missing)
    header = nginx.exists() and nginx_robots_header(nginx.read_text(encoding="utf-8"))
    conf = nginx.relative_to(ROOT) if nginx.is_relative_to(ROOT) else nginx

    if signal["noindex_required"]:
        why = f"({describe(signal)})"
        if missing:
            block(f"noindex: το site δεν μπαίνει στις μηχανές αναζήτησης {why}, αλλά {len(missing)} από "
                  f"{len(pages)} σελίδες HTML **δεν** φέρουν `<meta name=\"robots\" "
                  f"content=\"noindex\">` στο `<head>`: {', '.join(missing[:8])}"
                  + (" …" if len(missing) > 8 else ""), tag="noindex-missing")
        else:
            ok(f"noindex: και οι {len(pages)} σελίδες HTML φέρουν robots noindex — συνεπές με {why}")
        if not header:
            block(f"noindex: το `{conf}` δεν στέλνει `X-Robots-Tag: noindex` — λείπει το δεύτερο δίχτυ πέρα "
                  f"από το `<meta>` {why}.", tag="noindex-missing")
        else:
            ok("noindex: το nginx στέλνει `X-Robots-Tag` με noindex")
        warn("το site φέρει `noindex`: ανοίγει με link αλλά **δεν θα ευρετηριαστεί** από μηχανές αναζήτησης. "
             "Ο διακόπτης είναι του owner: `INDEXABLE` στο `app/src/lib/config.ts` μαζί με την κεφαλίδα του nginx.")
        return

    if with_meta or header:
        block(f"noindex: ο owner άνοιξε το site στις μηχανές αναζήτησης ({describe(signal)}), αλλά το `noindex` "
              f"είναι ακόμη εκεί: {with_meta}/{len(pages)} σελίδες με meta"
              + (f", και `X-Robots-Tag` στο `{conf}`" if header else "")
              + ". Ο διακόπτης και η κεφαλίδα αλλάζουν ΜΑΖΙ.", tag="noindex-switch")
    else:
        ok("noindex: ανοιχτό στις μηχανές αναζήτησης, χωρίς meta και χωρίς κεφαλίδα — συνεπές")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", action="store_true", help="δημοσίευση του app/dist/")
    ap.add_argument("--signal", action="store_true",
                    help="τύπωσε μόνο το σήμα του build (JSON) και βγες με 0 — για το smoke test")
    ap.add_argument("--dist", type=Path, default=DIST, help="χτισμένο site (προεπιλογή app/dist)")
    a = ap.parse_args(argv)
    if a.signal:
        print(json.dumps(build_signal(), ensure_ascii=False))
        return 0
    if not a.site:
        ap.error("διάλεξε --site ή --signal")

    print("═══ ΕΛΕΓΧΟΣ ΠΡΙΝ ΤΗ ΔΗΜΟΣΙΕΥΣΗ ═══\n")
    signal = build_signal()
    print(f"  σήμα build: {describe(signal)}\n")
    if signal.get("source") == "fail-closed":
        warn(f"ο διακόπτης INDEXABLE ΔΕΝ διαβάστηκε ({signal.get('error')}). Ισχύει η αυστηρότερη "
             f"κατάσταση: noindex υποχρεωτικό.")
    if check_build(a.dist):
        check_own_station(a.dist)
        check_regions(a.dist)
        check_noindex_gate(a.dist, signal)

    for m in OK:
        print(f"  ✓ {m}")
    for m in WARN:
        print(f"\n  ⚠ {m}")
    for _tag, m in BLOCK:
        print(f"\n  ✗ ΦΡΑΓΗ: {m}")

    print()
    if BLOCK:
        print(f"ΔΕΝ ΔΗΜΟΣΙΕΥΕΤΑΙ — {len(BLOCK)} φραγές, {len(WARN)} προειδοποιήσεις.")
        print("Κάθε φραγή αίρεται ΜΟΝΟ με ρητή απόφαση owner, γραμμένη στο `docs/50`.")
        return 1
    print(f"Καμία φραγή. {len(WARN)} προειδοποιήσεις προς ανάγνωση.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
