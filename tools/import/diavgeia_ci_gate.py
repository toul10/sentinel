#!/usr/bin/env python3
"""
ΠΥΛΗ ΤΗΣ ΔΙΑΥΓΕΙΑΣ ΣΤΗΝ ΚΑΘΗΜΕΡΙΝΗ ΑΝΑΝΕΩΣΗ (`.github/workflows/live-refresh.yml`) — τι δημοσιεύεται χωρίς ανθρώπινο μάτι.

ΓΙΑΤΙ ΥΠΑΡΧΕΙ. Ως 2026-11-02 κάθε νέα πράξη περνούσε από ανάγνωση του διατακτικού πριν το commit (safety-critical). Ο
runner δεν διαβάζει. Στη θέση της ανάγνωσης μπαίνει ένας ΑΣΥΜΜΕΤΡΟΣ κανόνας, με μέτρο το κόστος του λάθους:
  • ΝΕΑ ΛΗΨΗ ΜΕΤΡΩΝ → δημοσιεύεται αμέσως. Αν ο parser έσφαλε, μια ανοιχτή ζώνη φαίνεται κλειστή — κανείς δεν βλάπτεται,
    ενώ μια λήψη που περιμένει ανάγνωση αφήνει μια κλειστή ζώνη να φαίνεται ανοιχτή.
  • ΝΕΑ ΑΡΣΗ (ή οποιοσδήποτε άλλος τύπος) → ΔΕΝ δημοσιεύεται: βγαίνει από το CSV και περιμένει ανάγνωση. Λάθος εδώ σημαίνει
    κλειστή ζώνη που φαίνεται ανοιχτή. Τη δημοσιεύει η τοπική διαδικασία, αφού διαβαστεί το διατακτικό.
  • ΠΑΛΙΑ ΓΡΑΜΜΗ ΑΛΛΑΞΕ ή ΧΑΘΗΚΕ → drift: άλλος poppler στον runner (τοπικά 26.04, Ubuntu 24.04: 24.02), αλλαγή του parser
    ή αλλαγή στην πηγή. Τίποτα της Διαύγειας δεν δημοσιεύεται εκείνη την ημέρα.
Για κάθε νέα πράξη και για κάθε drift γράφεται μία γραμμή JSON στο `--issues`· από εκεί το workflow ανοίγει issue.

ΔΥΟ ΦΑΣΕΙΣ:
  --after-import  πριν από τους builders: drift στο `shellfish_closures.csv` και κράτηση των νέων μη-λήψεων.
  --after-build   μετά τους builders: αν το CSV έμεινε ίδιο με το HEAD (καμία νέα πράξη δημοσιεύεται), ΚΑΘΕ παράγωγο πρέπει
                  να είναι ίδιο με το HEAD, εκτός από το `_meta.synced_at` του `zone_status.json` — αυτό ΠΡΕΠΕΙ να αλλάζει:
                  είναι το «πότε διαβάσαμε τη Διαύγεια», και πάνω του κρίνεται η ειδοποίηση συγχρονισμού του site.

ΕΞΟΔΟΙ: 0 εντάξει (τα νέα και τα κρατημένα είναι στο `--issues`) · 2 χρήση · 3 drift: τα αρχεία της Διαύγειας γυρίζουν στο
HEAD από το `tools/live/step.sh`.

Φύλακας: `tools/import/diavgeia_ci_gate_test.py`.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CSV_REL = "data/curated/shellfish_closures.csv"
ZONE_JSON_REL = "data/derived/zone_status.json"
# Ό,τι γράφουν οι builders από το CSV (build_closure_events, build_zone_status, hab/build_inventory, build_map_data).
DERIVED_REL = (
    "data/curated/zone_status_intervals.csv",
    "data/curated/event_ledger_closures.csv",
    "analysis/hab/03_event_inventory.csv",
    "analysis/hab/03_event_inventory.parquet",
    "app/public/geo/thermaikos.json",
)
PUBLISH_UNREAD = {"λήψη"}            # οι ΜΟΝΟΙ τύποι πράξης που βγαίνουν χωρίς ανάγνωση


def parse(text: str) -> tuple[list[str], list[dict]]:
    rd = csv.DictReader(io.StringIO(text, newline=""))
    return list(rd.fieldnames or []), list(rd)


def render(fields: list[str], rows: list[dict]) -> str:
    """Ίδια σειριοποίηση με το `import_diavgeia_shellfish.py` (DictWriter, CRLF): ίδιες γραμμές ⇒ ίδια bytes."""
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=fields)
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def issue(key: str, title: str, body: str) -> dict:
    return {"key": key, "title": title, "body": body}


def act_line(r: dict) -> str:
    extra = " · ".join(x for x in (r.get("reason_class"), r.get("reason_basis"), r.get("species")) if x)
    return f"{r['issue_date']} · {r['zone']} · {r['act_type']}" + (f" · {extra}" if extra else "")


def gate_import(old_text: str, new_text: str) -> tuple[str | None, list[dict], int]:
    """→ (νέο κείμενο CSV ή None αν δεν αλλάζει, issues, έξοδος). Καθαρή συνάρτηση: όλη η κρίση είναι εδώ."""
    old_fields, old_rows = parse(old_text)
    new_fields, new_rows = parse(new_text)
    old = {r["ada"]: r for r in old_rows}
    new = {r["ada"]: r for r in new_rows}
    lost = sorted(set(old) - set(new))
    changed = {a: sorted(k for k in old_fields if old[a].get(k) != new[a].get(k)) for a in old if a in new}
    changed = {a: ks for a, ks in changed.items() if ks}
    if old_fields != new_fields or lost or changed:
        lines = []
        if old_fields != new_fields:
            lines.append(f"- στήλες: HEAD {old_fields} → τώρα {new_fields}")
        lines += [f"- χάθηκε: [{a}](https://diavgeia.gov.gr/doc/{a}) ({act_line(old[a])})" for a in lost]
        lines += [f"- άλλαξε: [{a}](https://diavgeia.gov.gr/doc/{a}) — πεδία {', '.join(ks)}" for a, ks in changed.items()]
        body = ("Η αυτόματη ανανέωση ξαναδιάβασε τη Διαύγεια και **παλιές γραμμές του `shellfish_closures.csv` δεν βγήκαν ίδιες** "
                "με το HEAD. Τίποτα της Διαύγειας δεν δημοσιεύτηκε.\n\nΠιθανές αιτίες: άλλη έκδοση `pdftotext` στον runner, "
                "αλλαγή του parser χωρίς τοπική εκτέλεση, ή αλλαγή/ανάκληση πράξης στην πηγή.\n\n" + "\n".join(lines[:60]) +
                "\n\nΔιόρθωση: τοπική εκτέλεση της διαδικασίας της Διαύγειας, έλεγχος της διαφοράς, commit.")
        return None, [issue("drift-csv", "Διαύγεια: οι παλιές γραμμές άλλαξαν — η δημοσίευση σταμάτησε", body)], 3
    added = [r for r in new_rows if r["ada"] not in old]
    held = {r["ada"] for r in added if r["act_type"] not in PUBLISH_UNREAD}
    out: list[dict] = []
    for r in added:
        a, url = r["ada"], f"https://diavgeia.gov.gr/doc/{r['ada']}"
        if a in held:
            body = (f"Νέα πράξη **{r['act_type']}** για τη ζώνη **{r['zone']}** ({r['issue_date']}): [{a}]({url})\n\n"
                    f"Ανάγνωση του parser: {act_line(r)}\nΘέμα: {r.get('subject_raw', '')}\n\n"
                    "**ΔΕΝ δημοσιεύτηκε.** Μια λανθασμένη άρση θα έδειχνε ανοιχτή μια κλειστή ζώνη. Μετά την ανάγνωση του "
                    "διατακτικού δημοσιεύεται με τοπική εκτέλεση της διαδικασίας της Διαύγειας.")
            out.append(issue(a, f"Διαύγεια: {a} — {r['act_type']} {r['zone']} {r['issue_date']} (περιμένει ανάγνωση)", body))
        else:
            body = (f"Νέα πράξη **{r['act_type']}** για τη ζώνη **{r['zone']}** ({r['issue_date']}): [{a}]({url})\n\n"
                    f"Ανάγνωση του parser: {act_line(r)}\nΘέμα: {r.get('subject_raw', '')}\n\n"
                    "**Δημοσιεύτηκε αυτόματα** — η λήψη μέτρων είναι η ασφαλής κατεύθυνση. Θέλει ανάγνωση του διατακτικού για "
                    "την αιτία και τα κύτταρα· αν ο parser έσφαλε, διόρθωση με τοπική εκτέλεση.")
            out.append(issue(a, f"Διαύγεια: {a} — {r['act_type']} {r['zone']} {r['issue_date']} (δημοσιεύτηκε)", body))
    text = render(new_fields, [r for r in new_rows if r["ada"] not in held]) if held else None
    return text, out, 0


def strip_synced(doc: dict) -> dict:
    d = json.loads(json.dumps(doc))
    d.get("_meta", {}).pop("synced_at", None)
    return d


def gate_build(csv_unchanged: bool, pairs: dict[str, tuple[bytes | None, bytes | None]],
               zone_old: dict | None, zone_new: dict | None) -> tuple[list[dict], int]:
    """Μόνο όταν το CSV είναι ίδιο με το HEAD: κάθε παράγωγο ίδιο, το zone_status.json ίδιο εκτός `synced_at`."""
    if not csv_unchanged:
        return [], 0
    diff = [rel for rel, (old, new) in pairs.items() if old != new]
    if zone_old is None or zone_new is None or strip_synced(zone_old) != strip_synced(zone_new):
        diff.append(ZONE_JSON_REL)
    if not diff:
        return [], 0
    body = ("Καμία νέα πράξη δεν δημοσιεύτηκε, κι όμως οι builders έβγαλαν άλλα αρχεία από το HEAD:\n\n" +
            "\n".join(f"- `{d}`" for d in diff) +
            "\n\nΣυνήθως σημαίνει άλλη ανάγνωση των PDF στον runner (`pdftotext`, ημερομηνίες άρσης) ή αλλαγή builder χωρίς "
            "τοπική εκτέλεση. Τίποτα της Διαύγειας δεν δημοσιεύτηκε.")
    return [issue("drift-derived", "Διαύγεια: τα παράγωγα άλλαξαν χωρίς νέα πράξη — η δημοσίευση σταμάτησε", body)], 3


def head(rel: str, root: Path) -> bytes | None:
    r = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=root, capture_output=True)
    return r.stdout if r.returncode == 0 else None


def emit(issues: list[dict], path: Path | None) -> None:
    for i in issues:
        print(f"  • {i['title']}")
    if path and issues:
        with path.open("a", encoding="utf-8") as fh:
            for i in issues:
                fh.write(json.dumps(i, ensure_ascii=False) + "\n")


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--after-import", action="store_true")
    g.add_argument("--after-build", action="store_true")
    ap.add_argument("--issues", type=Path, help="γραμμές JSON {key, title, body} για τα issues του workflow")
    a = ap.parse_args(argv)
    old = head(CSV_REL, root)
    if old is None:
        print(f"✗ το HEAD δεν έχει {CSV_REL}", file=sys.stderr)
        return 2
    path = root / CSV_REL
    if a.after_import:
        text, issues, rc = gate_import(old.decode("utf-8"), path.read_bytes().decode("utf-8"))
        if text is not None:
            path.write_bytes(text.encode("utf-8"))
        n_new = sum(1 for i in issues if i["key"] not in ("drift-csv",))
        n_held = sum(1 for i in issues if "περιμένει ανάγνωση" in i["title"])
        print(f"{'✗ drift' if rc else '✓'} Διαύγεια μετά την εισαγωγή: νέες {n_new} · κρατήθηκαν {n_held}")
    else:
        unchanged = path.read_bytes() == old
        pairs = {rel: (head(rel, root), (root / rel).read_bytes() if (root / rel).exists() else None) for rel in DERIVED_REL}
        zo, zn = head(ZONE_JSON_REL, root), root / ZONE_JSON_REL
        issues, rc = gate_build(unchanged, pairs, json.loads(zo) if zo else None,
                                json.loads(zn.read_text(encoding="utf-8")) if zn.exists() else None)
        print(f"{'✗ drift' if rc else '✓'} Διαύγεια μετά τους builders: "
              f"{'ίδια με το HEAD εκτός synced_at' if unchanged and not rc else 'νέες πράξεις — τα παράγωγα αλλάζουν θεμιτά' if not unchanged else 'διαφορές'}")
    emit(issues, a.issues)
    return rc


if __name__ == "__main__":
    sys.exit(main())
