#!/usr/bin/env python3
"""
ΦΥΛΑΚΑΣ ΤΟΥ ΦΥΛΑΚΑ — `publish_preflight.py`: noindex και «κανένα δικό μας όργανο» (D-60).

Τ1 Ο ΑΝΙΧΝΕΥΤΗΣ ΔΙΑΒΑΖΕΙ ΔΟΜΗ: `<meta name="robots" content="…noindex…">` στο `<head>`, με
   οποιαδήποτε σειρά attributes — όχι σε σχόλιο, όχι στο `<body>`, όχι `googlebot`.
Τ2 ΚΛΕΙΣΤΟΣ ΔΙΑΚΟΠΤΗΣ, MUTATION: αφαίρεση του meta από ΜΙΑ σελίδα ⇒ φραγή `noindex-missing` που ονομάζει τη
   σελίδα. Το ίδιο για το `X-Robots-Tag` του nginx, και για σήμα που δεν διαβάζεται.
Τ3 ΑΝΟΙΧΤΟΣ ΔΙΑΚΟΠΤΗΣ: ένα ξεχασμένο meta ή η κεφαλίδα ⇒ φραγή `noindex-switch`· κανένα από τα δύο ⇒ περνά.
Τ4 ΤΟ ΣΗΜΑ ΕΙΝΑΙ ΤΟΥ `config.ts`, ΚΑΙ ΚΛΕΙΝΕΙ ΑΥΣΤΗΡΑ: λείπει το αρχείο, λείπει το πεδίο, δεν είναι boolean.
Τ5 ΚΑΜΙΑ ΦΡΑΣΗ ΓΙΑ ΔΙΚΟ ΜΑΣ ΟΡΓΑΝΟ: κάθε μοτίβο πιάνει το παράδειγμά του σε κείμενο, attribute, JS και JSON,
   και όσα επιτρέπονται (ΟΛΘ, ΕΚΒΥ, Sentinel-2, το όνομα του site) δεν πιάνονται.
Τ6 ΠΑΝΩ ΣΤΟ ΠΡΑΓΜΑΤΙΚΟ `app/dist/` και από τη γραμμή εντολών, όπως στο CI.

Τρέξιμο:  tools/copernicus/.venv/bin/python3 tools/deploy/publish_preflight_test.py
          (χρειάζεται `node`· το Τ6 χρειάζεται `cd app && npm run build` πριν)
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import publish_preflight as pf  # noqa: E402

HERE = Path(__file__).resolve()
CLOSED = {"indexable": False, "noindex_required": True, "source": "test"}
OPEN = {"indexable": True, "noindex_required": False, "source": "test"}

META = '<meta name="robots" content="noindex" />'
PAGE = ('<!doctype html>\n<html lang="el">\n<head>\n  <meta charset="utf-8" />\n  {meta}\n'
        '  <title>t</title>\n</head>\n<body>\n  <p>{label}</p>\n'
        '  <main id="main">κείμενο</main>\n</body>\n</html>\n')
NGINX_OK = ('server {\n  location / {\n    add_header X-Content-Type-Options "nosniff" always;\n'
            '    add_header X-Robots-Tag "noindex, nofollow" always;\n  }\n}\n')

fails: list[str] = []
n = 0


def check(cond: bool, msg: str) -> None:
    global n
    n += 1
    if not cond:
        fails.append(msg)


def reset() -> None:
    pf.BLOCK.clear(); pf.WARN.clear(); pf.OK.clear()


def tags() -> list[str]:
    return [t for t, _ in pf.BLOCK]


def site(tmp: Path, *, meta_on=("index.html", "map/index.html", "404.html"),
         label="Τιμές από δημόσιες πηγές", nginx=NGINX_OK) -> tuple[Path, Path]:
    dist = tmp / "dist"
    for rel in ("index.html", "map/index.html", "404.html"):
        p = dist / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(PAGE.format(meta=META if rel in meta_on else "", label=label), encoding="utf-8")
    conf = tmp / "nginx.conf"
    conf.write_text(nginx, encoding="utf-8")
    return dist, conf


def t1_detector() -> None:
    h = lambda head, body="": f"<html><head>{head}</head><body>{body}</body></html>"  # noqa: E731
    check(pf.has_robots_noindex(h(META)), "Τ1: Astro-μορφή meta δεν αναγνωρίστηκε")
    check(pf.has_robots_noindex(h("<meta content='noindex, nofollow' name='robots'>")),
          "Τ1: αντίστροφη σειρά attributes δεν αναγνωρίστηκε")
    check(pf.has_robots_noindex(h('<META NAME="ROBOTS" CONTENT="NOINDEX">')), "Τ1: κεφαλαία")
    check(not pf.has_robots_noindex(h('<meta name="robots" content="index, follow">')),
          "Τ1: content χωρίς noindex πέρασε")
    check(not pf.has_robots_noindex(h('<meta name="googlebot" content="noindex">')),
          "Τ1: googlebot μετρήθηκε ως robots")
    check(not pf.has_robots_noindex(h('<meta name="robotsx" content="noindex">')),
          "Τ1: name=robotsx μετρήθηκε ως robots")
    check(not pf.has_robots_noindex(h(f"<!-- {META} -->")), "Τ1: meta μέσα σε σχόλιο HTML πέρασε")
    check(not pf.has_robots_noindex(h("", META)), "Τ1: meta στο <body> πέρασε")
    check(not pf.has_robots_noindex(f"<p>{META}</p>"), "Τ1: σελίδα χωρίς </head> πέρασε")
    check(pf.nginx_robots_header(NGINX_OK), "Τ1: X-Robots-Tag του nginx δεν αναγνωρίστηκε")
    check(not pf.nginx_robots_header('  # add_header X-Robots-Tag "noindex" always;\n'),
          "Τ1: σχολιασμένο X-Robots-Tag πέρασε")
    check(not pf.nginx_robots_header('  add_header X-Robots-Tag "all" always;\n'),
          "Τ1: X-Robots-Tag χωρίς noindex πέρασε")
    check(pf.nginx_robots_header(pf.NGINX.read_text(encoding="utf-8")),
          f"Τ1: το πραγματικό {pf.NGINX} δεν στέλνει X-Robots-Tag noindex")


def t2_closed(tmp: Path) -> None:
    dist, conf = site(tmp / "ok")
    reset(); pf.check_noindex_gate(dist, CLOSED, conf)
    check(tags() == [], f"Τ2: άθικτο fixture μπλοκαρίστηκε: {pf.BLOCK}")

    # MUTATION 1 — το meta φεύγει από ΜΙΑ σελίδα
    dist, conf = site(tmp / "m1", meta_on=("index.html", "404.html"))
    reset(); pf.check_noindex_gate(dist, CLOSED, conf)
    check(tags() == ["noindex-missing"], f"Τ2: meta αφαιρέθηκε από /map, φραγές={tags()}")
    check(any("map/index.html" in m for _, m in pf.BLOCK), "Τ2: η φραγή δεν ονομάζει τη σελίδα")

    # MUTATION 2 — ο 404 χωρίς meta (σελίδα εκτός `index.html`: ο παλιός έλεγχος δεν την έβλεπε)
    dist, conf = site(tmp / "m2", meta_on=("index.html", "map/index.html"))
    reset(); pf.check_noindex_gate(dist, CLOSED, conf)
    check(any("404.html" in m for _, m in pf.BLOCK), "Τ2: 404.html χωρίς meta δεν πιάστηκε")

    # Redirect stub παλιάς διεύθυνσης: δεν είναι σελίδα, δεν χρειάζεται meta. Μια ΜΕΓΑΛΗ σελίδα με refresh χρειάζεται.
    dist, conf = site(tmp / "stub")
    (dist / "air").mkdir()
    stub = '<!doctype html>\n<title>x</title>\n<meta http-equiv="refresh" content="0;url=/thermaikos/air/">\n<body></body>\n'
    (dist / "air" / "index.html").write_text(stub, encoding="utf-8")
    reset(); pf.check_noindex_gate(dist, CLOSED, conf)
    check(tags() == [], f"Τ2: redirect stub μπλοκαρίστηκε ως σελίδα: {pf.BLOCK}")
    (dist / "air" / "index.html").write_text(stub + "κείμενο " * 200, encoding="utf-8")
    reset(); pf.check_noindex_gate(dist, CLOSED, conf)
    check(tags() == ["noindex-missing"], f"Τ2: κανονική σελίδα με refresh γλίτωσε τον έλεγχο, φραγές={tags()}")

    # MUTATION 3 — το X-Robots-Tag φεύγει από το nginx
    dist, conf = site(tmp / "m3", nginx=NGINX_OK.replace("X-Robots-Tag", "X-Nothing"))
    reset(); pf.check_noindex_gate(dist, CLOSED, conf)
    check(tags() == ["noindex-missing"], f"Τ2: nginx χωρίς X-Robots-Tag, φραγές={tags()}")

    # σήμα που δεν διαβάστηκε, ή δεν δόθηκε καθόλου ⇒ ίδια συμπεριφορά με κλειστό διακόπτη
    dist, conf = site(tmp / "m4", meta_on=())
    for sig in ({**pf.FAIL_CLOSED, "source": "fail-closed"}, None):
        reset(); pf.check_noindex_gate(dist, sig, conf)
        check(tags() == ["noindex-missing"], f"Τ2: σήμα {sig} δεν απαίτησε noindex: {tags()}")


def t3_open(tmp: Path) -> None:
    # Ο owner γύρισε τον διακόπτη, αλλά έμεινε κάτι πίσω
    for name, kw in (("meta ΚΑΙ κεφαλίδα", {}), ("μόνο meta σε μία σελίδα", {"meta_on": ("404.html",), "nginx": "server {}\n"}),
                     ("μόνο κεφαλίδα", {"meta_on": ()})):
        dist, conf = site(tmp / f"open-{len(name)}", **kw)
        reset(); pf.check_noindex_gate(dist, OPEN, conf)
        check(tags() == ["noindex-switch"], f"Τ3: ανοιχτός διακόπτης με {name}, φραγές={tags()}")
    dist, conf = site(tmp / "open-clean", meta_on=(), nginx="server {}\n")
    reset(); pf.check_noindex_gate(dist, OPEN, conf)
    check(tags() == [] and not pf.WARN, f"Τ3: ανοιχτό και καθαρό μπλοκαρίστηκε: {pf.BLOCK} {pf.WARN}")
    # Κανένα build
    reset()
    check(pf.check_build(tmp / "nothing") is False and tags() == ["no-build"], f"Τ3: άδειο dist, φραγές={tags()}")


def t4_signal(tmp: Path) -> None:
    s = pf.build_signal()
    check(s.get("source") == "config" and s["noindex_required"] is (not s["indexable"]),
          f"Τ4: το σήμα δεν διαβάστηκε από το config.ts: {s}")

    def fake(name: str, body: str | None) -> dict:
        app = tmp / name
        (app / "src" / "lib").mkdir(parents=True)
        if body is not None:
            (app / "src" / "lib" / "config.ts").write_text(body, encoding="utf-8")
        return pf.build_signal(app=app)

    s = fake("on", "export const INDEXABLE: boolean = true;\n")
    check(s.get("source") == "config" and s["noindex_required"] is False, f"Τ4: INDEXABLE=true: {s}")
    s = fake("off", "export const INDEXABLE: boolean = false;\n")
    check(s.get("source") == "config" and s["noindex_required"] is True, f"Τ4: INDEXABLE=false: {s}")
    for name, body in (("no-file", None), ("no-field", "export const X = 1;\n"),
                       ("string", "export const INDEXABLE = 'true';\n"), ("syntax", "export const INDEXABLE = ;\n")):
        s = fake(name, body)
        check(s.get("source") == "fail-closed" and s["noindex_required"] is True and s.get("error"),
              f"Τ4: {name}: πρέπει να κλείνει αυστηρά και να λέει γιατί: {s}")


def t5_own_station(tmp: Path) -> None:
    def run(where: str, phrase: str) -> list[str]:
        dist, _ = site(tmp / "own")
        for extra in ("x.js", "geo/x.json"):
            (dist / extra).unlink(missing_ok=True)
        page = (dist / "map" / "index.html")
        if where == "κείμενο":
            page.write_text(PAGE.format(meta=META, label=phrase), encoding="utf-8")
        elif where == "attribute":
            attr = phrase.replace("&", "&amp;").replace('"', "&quot;")
            page.write_text(PAGE.format(meta=META, label=f'<span data-tip="{attr}">x</span>'), encoding="utf-8")
        elif where == "JS":
            (dist / "x.js").write_text(f"const a = `{phrase}`;", encoding="utf-8")
        else:                                     # JSON με \uXXXX, όπως το γράφει το json.dumps
            (dist / "geo").mkdir(exist_ok=True)
            (dist / "geo" / "x.json").write_text(json.dumps({"t": phrase}), encoding="utf-8")
        reset(); pf.check_own_station(dist)
        return tags()

    for pat, example in pf.OWN_STATION:
        for where in ("κείμενο", "attribute", "JS", "JSON"):
            if where == "JSON" and '"' in example:
                continue                          # το ίδιο το JSON κλειδί ελέγχεται αμέσως μετά, αυτούσιο
            check(run(where, example) == ["own-station"], f"Τ5: «{example}» σε {where} δεν πιάστηκε ({pat})")
    (tmp / "own" / "dist" / "geo").mkdir(parents=True, exist_ok=True)
    (tmp / "own" / "dist" / "geo" / "x.json").write_text('{"points":[{"kind": "node"}]}', encoding="utf-8")
    reset(); pf.check_own_station(tmp / "own" / "dist")
    check(tags() == ["own-station"], "Τ5: σημείο kind=node στο JSON του χάρτη δεν πιάστηκε")

    # Δοκιμαστική περιοχή (D-64): σελίδα της, ή σκέτη αναφορά της σε οποιοδήποτε αρχείο, είναι φραγή. Με published: true δεν είναι.
    cfg, rd = tmp / "regions", tmp / "rdist"
    cfg.mkdir(); (rd / "ena").mkdir(parents=True)
    (cfg / "ena.json").write_text('{"slug": "ena", "published": true}', encoding="utf-8")
    (cfg / "dyo.json").write_text('{"slug": "dyo", "published": false}', encoding="utf-8")
    (rd / "ena" / "index.html").write_text("<p>Ένα</p>", encoding="utf-8")
    reset(); pf.check_regions(rd, cfg)
    check(tags() == [], "Τ5: μόνο δημοσιευμένη περιοχή, κι όμως φραγή")
    (rd / "ena" / "index.html").write_text('<a href="/dyo/">Δύο</a>', encoding="utf-8")
    reset(); pf.check_regions(rd, cfg)
    check(tags() == ["draft-region"], "Τ5: σύνδεσμος προς δοκιμαστική περιοχή δεν πιάστηκε")
    (rd / "ena" / "index.html").write_text("<p>Ένα</p>", encoding="utf-8")
    (rd / "dyo").mkdir(); (rd / "dyo" / "index.html").write_text("<p>Δύο</p>", encoding="utf-8")
    reset(); pf.check_regions(rd, cfg)
    check(tags() == ["draft-region"], "Τ5: σελίδα δοκιμαστικής περιοχής δεν πιάστηκε")
    (cfg / "dyo.json").write_text('{"slug": "dyo", "published": true}', encoding="utf-8")
    reset(); pf.check_regions(rd, cfg)
    check(tags() == [], "Τ5: δημοσιευμένη περιοχή μπλοκάρεται")

    # Κεφαλαία, inline tags στη μέση, άλλη πτώση
    for phrase in ("Ο ΣΤΑΘΜΟΣ ΜΑΣ", "δική <b>μας</b> μέτρηση", "των δικών μας αισθητήρων", "ΔΟΚΙΜΑΣΤΙΚΕΣ ΤΙΜΕΣ",
                   "δικό μας μικρό όργανο", "πριν από την εγκατάσταση"):
        check(run("κείμενο", phrase) == ["own-station"], f"Τ5: παραλλαγή «{phrase}» δεν πιάστηκε")

    # Νόμιμες φράσεις του site — αν κάποια πιαστεί, ο φύλακας θα μπλόκαρε αληθινό κείμενο
    for phrase in ("Δεν είναι δικές μας μετρήσεις. Τις κάνει το λιμάνι.", "<b>όχι</b> δικές μας μετρήσεις",
                   "ο σταθμός του ΟΛΘ στην Πύλη 10Α", "τι ξέρουμε για τη θέση του σταθμού", "σταθμοί ΕΚΒΥ",
                   "Thermaikos Sentinel", "Sentinel-2", "VALIDATED SAME-DAY SPATIAL CONTEXT",
                   "μένει σε δοκιμαστική λειτουργία", "Δοκιμαστική λήψη", "τοποθετημένα στην ημερομηνία τους",
                   "όργανο τρίτου φορέα, όχι δικό μας", "ο δορυφόρος δεν είναι αισθητήρας", "σημείο αναφοράς"):
        check(run("κείμενο", phrase) == [], f"Τ5: νόμιμη φράση μπλοκαρίστηκε: «{phrase}» → {pf.BLOCK}")


def t6_real_dist(tmp: Path) -> None:
    if not pf.html_pages(pf.DIST):
        fails.append("Τ6: δεν υπάρχει app/dist — τρέξε `cd app && npm run build` (ο έλεγχος τυφλώθηκε)")
        return
    copy = tmp / "real"
    shutil.copytree(pf.DIST, copy)
    cli = [sys.executable, str(HERE.parent / "publish_preflight.py"), "--site", "--dist", str(copy)]
    run = lambda: subprocess.run(cli, capture_output=True, text=True)  # noqa: E731
    r = run()
    check(r.returncode == 0, f"Τ6: CLI όπως στο CI, άθικτο dist → exit {r.returncode}\n{r.stdout[-800:]}")

    victim = copy / "thermaikos" / "map" / "index.html"
    html = victim.read_text(encoding="utf-8")
    rel = victim.relative_to(copy).as_posix()

    # MUTATION — μία φράση για δικό μας σταθμό στο πραγματικό HTML
    victim.write_text(html.replace("</main>", "<p>Ο σταθμός μας μετρά εδώ.</p></main>", 1), encoding="utf-8")
    r = run()
    check(r.returncode == 1 and rel in r.stdout and "D-60" in r.stdout,
          f"Τ6: MUTATION «ο σταθμός μας» στο {rel} → exit {r.returncode}, έπρεπε 1\n{r.stdout[-600:]}")
    victim.write_text(html, encoding="utf-8")

    # MUTATION — ο διακόπτης και το dist διαφωνούν: αφαιρείται το meta (κλειστός) ή μπαίνει (ανοιχτός).
    # Με regex, όχι με αυτούσιο string: το Astro γράφει `<meta … content="noindex">` ΧΩΡΙΣ `/>`.
    if pf.build_signal()["noindex_required"]:
        changed = re.sub(r"""<meta\b[^>]*\bname=(["'])robots\1[^>]*>""", "", html, flags=re.I)
    else:
        changed = html.replace("</head>", META + "</head>", 1)
    check(pf.has_robots_noindex(changed) != pf.has_robots_noindex(html), f"Τ6: το mutation στο {rel} δεν έκανε τίποτα")
    victim.write_text(changed, encoding="utf-8")
    r = run()
    check(r.returncode == 1 and "noindex" in r.stdout,
          f"Τ6: MUTATION noindex στο {rel} → exit {r.returncode}, έπρεπε 1\n{r.stdout[-600:]}")

    r = subprocess.run([sys.executable, str(HERE.parent / "publish_preflight.py"), "--signal"],
                       capture_output=True, text=True)
    sig = json.loads(r.stdout) if r.returncode == 0 else {}
    check(isinstance(sig.get("noindex_required"), bool), f"Τ6: --signal: exit {r.returncode}, {r.stdout.strip()}")


def main() -> int:
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        t1_detector()
        t2_closed(tmp)
        t3_open(tmp)
        t4_signal(tmp)
        t5_own_station(tmp)
        t6_real_dist(tmp)
    reset()
    if fails:
        print(f"✖ {len(fails)} από {n} έλεγχοι απέτυχαν:")
        for f in fails:
            print("  • " + f)
        return 1
    print(f"✓ publish_preflight: {n} έλεγχοι, όλοι πέρασαν")
    return 0


if __name__ == "__main__":
    sys.exit(main())
