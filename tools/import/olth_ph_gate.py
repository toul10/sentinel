#!/usr/bin/env python3
"""
pH ΟΛΘ ανά δειγματοληψία έναντι του QC gate G2 7,6–8,5 (docs/24 §2.106), σε markdown — από το
data/curated/observations.csv (source='olth', parameter='ph').

Γιατί υπάρχει: τεκμήριο για την ανοιχτή απόφαση DA-4 (docs/80 §8): το gate μας θα σήμαινε ως
`bad` τιμές που υπάρχουν στο επίσημο αρχείο του ΟΛΘ. Ο πίνακας μπαίνει στο docs/70 §8.2 και
ΑΝΑΓΕΝΝΑΤΑΙ από το CSV — δεν διορθώνεται με το χέρι. Ίδια λογική με το olth_summary.py.

Χρήση:  python3 tools/import/olth_ph_gate.py            # markdown στο stdout
Κανόνες: εμφανίζονται ΟΛΕΣ οι δειγματοληψίες, και όσες δεν έχουν pH (n=0) — η απουσία είναι
         πληροφορία, όχι λάθος. «Εκτός gate» = αυστηρά > 8,5 ή < 7,6 (το gate είναι κλειστό διάστημα).
         Δεν βγαίνει συμπέρασμα για το gate ούτε για τα δεδομένα: μόνο μέτρημα.
"""
import csv
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "data" / "curated" / "observations.csv"

GATE_LO, GATE_HI = 7.6, 8.5


def fmt(x: float) -> str:
    s = f"{x:,.2f}".rstrip("0").rstrip(".")
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def main() -> None:
    rows = [r for r in csv.DictReader(SRC.open(encoding="utf-8")) if r["source"] == "olth"]
    campaigns = sorted({r["time"] for r in rows})
    ph: dict[str, list] = defaultdict(list)
    methods: dict[str, set] = defaultdict(set)
    for r in rows:
        if r["parameter"] != "ph":
            continue
        # Το pH δεν έχει censored/suspect γραμμές σήμερα· αν αποκτήσει, ΔΕΝ μπαίνουν στο μέτρημα.
        if r["censor"].strip() or r["qc"].strip() == "suspect" or not r["value"].strip():
            continue
        ph[r["time"]].append((r["station_id"], float(r["value"])))
        if r["method"].strip():
            methods[r["time"]].add(r["method"].strip())

    print("#### pH ανά δειγματοληψία vs gate 7,6–8,5")
    print()
    print(f"Πίνακας από `tools/import/olth_ph_gate.py` — μην τον διορθώσεις με το χέρι. "
          f"Gate G2: **{fmt(GATE_LO)}–{fmt(GATE_HI)}** (`24` §2.106)· "
          f"«εκτός» = αυστηρά πάνω/κάτω από τα άκρα.")
    print()
    print("| Δειγματοληψία | n | εκτός gate | Τιμές εκτός (σταθμός: pH) | Εύρος | Μέθοδος |")
    print("|---|---:|---:|---|---|---|")
    total_n = total_out = above = below = 0
    with_ph = campaigns_out = 0
    for t in campaigns:
        vals = sorted(ph.get(t, []))
        n = len(vals)
        out = [(s, v) for s, v in vals if v > GATE_HI or v < GATE_LO]
        total_n += n
        total_out += len(out)
        above += sum(1 for _, v in out if v > GATE_HI)
        below += sum(1 for _, v in out if v < GATE_LO)
        with_ph += 1 if n else 0
        campaigns_out += 1 if out else 0
        listed = ", ".join(f"{s}: {fmt(v)}" for s, v in out) if out else "—"
        rng = f"{fmt(min(v for _, v in vals))} – {fmt(max(v for _, v in vals))}" if vals else "—"
        meth = " · ".join(sorted(methods.get(t, ()))) or "—"
        n_txt = str(n) if n else "0 — χωρίς pH στο CSV"
        print(f"| {t} | {n_txt} | {len(out)} | {listed} | {rng} | {meth} |")
    print()
    print(f"**Σύνολο:** {total_out} από {total_n} τιμές εκτός gate "
          f"({above} πάνω από {fmt(GATE_HI)} · {below} κάτω από {fmt(GATE_LO)}), "
          f"σε {campaigns_out} από {with_ph} δειγματοληψίες με pH "
          f"({len(campaigns) - with_ph} από {len(campaigns)} δειγματοληψίες δεν έχουν pH).")


if __name__ == "__main__":
    main()
