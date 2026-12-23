#!/usr/bin/env python3
"""
ΦΥΛΑΚΑΣ ΤΗΣ ΠΥΛΗΣ ΔΙΑΥΓΕΙΑΣ (`diavgeia_ci_gate.py`) — τι βγαίνει στο site χωρίς ανάγνωση, και τι ΔΕΝ βγαίνει.

Το σφάλμα που φυλάσσεται είναι ένα: **κλειστή ζώνη που φαίνεται ανοιχτή επειδή ένας runner δημοσίευσε κάτι που κανείς δεν
διάβασε.** Οι μεταλλάξεις: άρση που περνά σιωπηλά, λήψη που κρατιέται (η αντίθετη κατεύθυνση του κανόνα), παλιά γραμμή που
αλλάζει χωρίς να σταματήσει η δημοσίευση, πράξη που χάνεται, στήλη που αλλάζει, και παράγωγο που αλλάζει σε ημέρα χωρίς
νέα πράξη ενώ ο μόνος θεμιτός διαφορισμός είναι το `synced_at`. Πάνω στις ΠΡΑΓΜΑΤΙΚΕΣ γραμμές του CSV, όχι σε κατασκευασμένες.

Τρέξιμο:  tools/copernicus/.venv/bin/python3 tools/import/diavgeia_ci_gate_test.py
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("gate", ROOT / "tools/import/diavgeia_ci_gate.py")
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)

fails: list[str] = []
n = 0


def ok(cond: bool, msg: str) -> None:
    global n
    n += 1
    if not cond:
        fails.append(msg)


def main() -> int:
    raw = (ROOT / G.CSV_REL).read_bytes().decode("utf-8")
    fields, rows = G.parse(raw)
    ok(G.render(fields, rows) == raw, "η σειριοποίηση της πύλης δεν βγάζει τα bytes του importer (CRLF/quoting)")

    # Δύο πραγματικές πράξεις, η τελευταία λήψη και η τελευταία άρση, «αφαιρούνται» από το HEAD ώστε να φανούν νέες.
    last_take = max((r for r in rows if r["act_type"] == "λήψη"), key=lambda r: (r["issue_date"], r["ada"]))
    last_lift = max((r for r in rows if r["act_type"] == "άρση"), key=lambda r: (r["issue_date"], r["ada"]))
    head = G.render(fields, [r for r in rows if r["ada"] not in (last_take["ada"], last_lift["ada"])])

    # 1. ίδια είσοδος ⇒ καμία αλλαγή, κανένα issue
    text, issues, rc = G.gate_import(raw, raw)
    ok(rc == 0 and text is None and not issues, f"ίδιο CSV: rc={rc}, issues={len(issues)}")

    # 2. νέα λήψη + νέα άρση ⇒ η λήψη μένει, η άρση φεύγει, δύο issues
    text, issues, rc = G.gate_import(head, raw)
    ok(rc == 0, f"νέες πράξεις: rc={rc}")
    kept = {r["ada"] for r in G.parse(text or raw)[1]}
    ok(last_take["ada"] in kept, "ΜΕΤΑΛΛΑΞΗ: η νέα λήψη κρατήθηκε — μια κλειστή ζώνη θα φαινόταν ανοιχτή")
    ok(last_lift["ada"] not in kept, "ΜΕΤΑΛΛΑΞΗ: η νέα άρση δημοσιεύτηκε χωρίς ανάγνωση")
    ok(text is not None and len(G.parse(text)[1]) == len(rows) - 1, "η κράτηση άγγιξε κι άλλες γραμμές")
    keys = {i["key"]: i["title"] for i in issues}
    ok(set(keys) == {last_take["ada"], last_lift["ada"]}, f"issues {sorted(keys)}")
    ok("περιμένει ανάγνωση" in keys.get(last_lift["ada"], ""), "το issue της άρσης δεν λέει ότι περιμένει")
    ok("δημοσιεύτηκε" in keys.get(last_take["ada"], ""), "το issue της λήψης δεν λέει ότι δημοσιεύτηκε")

    # 3. ΜΟΝΟ νέα άρση ⇒ το CSV ξαναβγαίνει ΙΔΙΟ με το HEAD, byte προς byte (άρα η φάση build απαιτεί ταυτότητα)
    head2 = G.render(fields, [r for r in rows if r["ada"] != last_lift["ada"]])
    text, issues, rc = G.gate_import(head2, raw)
    ok(rc == 0 and text == head2, "μόνο άρση: το CSV δεν γύρισε ακριβώς στο HEAD")

    # 4. άγνωστος τύπος πράξης ⇒ κρατιέται (λευκή λίστα, όχι μαύρη)
    odd = [dict(r) for r in rows]
    odd[-1]["act_type"] = "τροποποίηση"
    head3 = G.render(fields, odd[:-1])
    text, issues, rc = G.gate_import(head3, G.render(fields, odd))
    ok(rc == 0 and text == head3, "ΜΕΤΑΛΛΑΞΗ: άγνωστος τύπος πράξης δημοσιεύτηκε")

    # 5. drift: παλιά γραμμή άλλαξε · πράξη χάθηκε · στήλη άλλαξε ⇒ έξοδος 3, τίποτα δεν γράφεται
    mut = [dict(r) for r in rows]
    mut[10]["cells_per_l"] = (mut[10]["cells_per_l"] or "") + "1"
    text, issues, rc = G.gate_import(raw, G.render(fields, mut))
    ok(rc == 3 and text is None and issues and issues[0]["key"] == "drift-csv", "ΜΕΤΑΛΛΑΞΗ: αλλαγμένη παλιά γραμμή πέρασε")
    ok(mut[10]["ada"] in (issues[0]["body"] if issues else ""), "το issue του drift δεν ονομάζει την πράξη")
    text, issues, rc = G.gate_import(raw, G.render(fields, rows[1:]))
    ok(rc == 3 and text is None, "ΜΕΤΑΛΛΑΞΗ: χαμένη πράξη πέρασε")
    text, issues, rc = G.gate_import(raw, G.render(fields + ["extra"], [dict(r, extra="") for r in rows]))
    ok(rc == 3 and text is None, "ΜΕΤΑΛΛΑΞΗ: αλλαγμένες στήλες πέρασαν")

    # 6. φάση build: ημέρα χωρίς νέα πράξη ⇒ μόνο το synced_at επιτρέπεται να αλλάξει
    zone = json.loads((ROOT / G.ZONE_JSON_REL).read_text(encoding="utf-8"))
    z2 = json.loads(json.dumps(zone))
    z2["_meta"]["synced_at"] = "2099-01-01T00:00+00:00"
    same = {rel: (b"x", b"x") for rel in G.DERIVED_REL}
    issues, rc = G.gate_build(True, same, zone, z2)
    ok(rc == 0 and not issues, "νέο synced_at μόνο: σταμάτησε ενώ δεν έπρεπε")
    z3 = json.loads(json.dumps(z2))
    z3["_meta"]["n_intervals"] = z3["_meta"].get("n_intervals", 0) + 1
    issues, rc = G.gate_build(True, same, zone, z3)
    ok(rc == 3, "ΜΕΤΑΛΛΑΞΗ: το zone_status.json άλλαξε πέρα από το synced_at και πέρασε")
    moved = dict(same, **{G.DERIVED_REL[0]: (b"x", b"y")})
    issues, rc = G.gate_build(True, moved, zone, z2)
    ok(rc == 3 and G.DERIVED_REL[0] in issues[0]["body"], "ΜΕΤΑΛΛΑΞΗ: αλλαγμένα διαστήματα χωρίς νέα πράξη πέρασαν")
    issues, rc = G.gate_build(False, moved, zone, z3)
    ok(rc == 0, "με νέα πράξη τα παράγωγα αλλάζουν θεμιτά — η πύλη σταμάτησε")

    if fails:
        for f in fails:
            print(f"✗ {f}")
        print(f"ΑΠΕΤΥΧΕ: {len(fails)}/{n}")
        return 1
    print(f"✓ πύλη Διαύγειας: {n} έλεγχοι, 8 μεταλλάξεις — η άρση δεν περνά χωρίς ανάγνωση, η λήψη δεν κρατιέται")
    return 0


if __name__ == "__main__":
    sys.exit(main())
