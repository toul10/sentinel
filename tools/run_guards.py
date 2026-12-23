#!/usr/bin/env python3
"""
Τρέχει ΚΑΘΕ φύλακα του έργου. Ένας κατάλογος, ανακαλυπτόμενος, όχι γραμμένος στο χέρι.

ΓΙΑΤΙ ΥΠΑΡΧΕΙ. Το έργο έχει ήδη πληρώσει αυτό το λάθος δύο φορές: «εννέα έλεγχοι που περνούσαν
πάντα» και «σφιγκτήρας που δεν έτρεξε ποτέ σε πραγματικά δεδομένα». Ένας φύλακας που δεν τρέχει
δεν είναι φύλακας — είναι αρχείο. Μέχρι τώρα η μπαταρία ήταν **χειρόγραφη λίστα σε εντολή
shell**, άρα κάθε νέος φύλακας ξεχνιόταν μέχρι κάποιος να θυμηθεί να τον προσθέσει.

Η ανακάλυψη είναι `tools/**/*_test.py`, **εκτός** των virtualenv. Δεν υπάρχει allowlist: αν
γράψεις φύλακα, τρέχει. Αυτό είναι το όλο νόημα.

ΧΡΗΣΗ:
    tools/copernicus/.venv/bin/python tools/run_guards.py           # όλοι
    tools/copernicus/.venv/bin/python tools/run_guards.py catalog   # όσοι ταιριάζουν
    python tools/run_guards.py --skip a_test.py,b_test.py           # όλοι ΕΚΤΟΣ από αυτούς (runner χωρίς data/external)

ΤΟ `--skip` ΕΙΝΑΙ DENYLIST, ΟΧΙ ALLOWLIST (2026-11-02, `live-refresh.yml`): ο runner δεν έχει τα gitignored αρχεία, άρα
όσοι φύλακες τα χρειάζονται ονομάζονται ρητά εκεί. Κάθε ΝΕΟΣ φύλακας τρέχει και στον runner χωρίς να τον προσθέσει
κανείς — αν θέλει τοπικό αρχείο, το run θα σπάσει και η εξαίρεση θα γραφτεί συνειδητά. Οι παραλειπόμενοι τυπώνονται.
"""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable


def guards(pattern: str = "") -> list[Path]:
    out = []
    for p in sorted((ROOT / "tools").rglob("*_test.py")):
        rel = p.relative_to(ROOT)
        if any(part in (".venv", "site-packages", "node_modules") for part in rel.parts):
            continue
        if pattern and pattern not in str(rel):
            continue
        out.append(p)
    return out


def main() -> int:
    args = sys.argv[1:]
    skip: list[str] = []
    if "--skip" in args:
        i = args.index("--skip")
        skip = [x for x in (args[i + 1] if i + 1 < len(args) else "").split(",") if x]
        args = args[:i] + args[i + 2:]
        if not skip:
            print("✗ --skip χωρίς ονόματα")
            return 2
    pattern = args[0] if args else ""
    found = guards(pattern)
    if skip:
        unknown = [x for x in skip if not any(x in str(p.relative_to(ROOT)) for p in found)]
        if unknown:
            # Εξαίρεση που δεν ταιριάζει σε τίποτα = φύλακας που μετονομάστηκε ή σβήστηκε· η λίστα σάπισε.
            print(f"✗ --skip χωρίς αντίστοιχο φύλακα: {unknown}")
            return 2
        skipped = [p for p in found if any(x in str(p.relative_to(ROOT)) for x in skip)]
        found = [p for p in found if p not in skipped]
        for p in skipped:
            print(f"· {p.relative_to(ROOT)}  παραλείφθηκε (--skip)")
    if not found:
        print(f"✗ κανένας φύλακας δεν ταιριάζει με «{pattern}»")
        return 1

    width = max(len(str(p.relative_to(ROOT))) for p in found)
    failed: list[tuple[Path, str]] = []
    t0 = time.time()
    for p in found:
        rel = str(p.relative_to(ROOT))
        r = subprocess.run([PY, str(p)], capture_output=True, text=True, cwd=ROOT)
        tail = [l for l in (r.stdout + r.stderr).splitlines() if l.strip()]
        last = tail[-1][:90] if tail else ""
        print(f"{'✓' if r.returncode == 0 else '✗'} {rel:<{width}}  {last}")
        if r.returncode != 0:
            failed.append((p, "\n".join(tail[-25:])))

    print(f"\n{len(found) - len(failed)}/{len(found)} φύλακες πέρασαν σε {time.time() - t0:.0f}s")
    for p, log in failed:
        print(f"\n─── {p.relative_to(ROOT)} ───\n{log}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
