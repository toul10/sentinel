/**
 * ΤΑ ΓΕΓΟΝΟΤΑ ΤΟΥ ΘΕΡΜΑΪΚΟΥ ΓΙΑ ΤΟ «ΤΙ ΑΛΛΑΞΕ» (Φάση 3, D-63· χωριστά από τη Φάση 4, για να μη τα φορτώνει άλλη περιοχή):
 *   • επίσημη πράξη της ΔΑΟΚ (λήψη/άρση υγειονομικών μέτρων), με ΑΔΑ — `data/curated/shellfish_closures.csv`
 *   • νέο επεισόδιο τοξικού φυτοπλαγκτού (πρώτη απόφαση) — `analysis/hab/03_event_inventory.csv`
 *   • ημέρες που η υδρολογική φόρτιση του Αξιού στο EFAS ήταν πάνω από τη βάση του ίδιου του EFAS (docs/24 §2.110). Μοντέλο,
 *     δυαδικό, χωρίς τιμή· καμία τέτοια ημέρα ⇒ καμία γραμμή, ποτέ «κανονική ροή».
 */
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { ROOT } from '../regions.ts';
import { changeWindow, type Change } from '../ui/changes.ts';
import { efasForcingLatest, runsOverlapping } from './efasForcing.ts';
import { toxic } from './hab.ts';

const splitCsv = (l: string) => {
  const out: string[] = []; let cur = '', q = false;
  for (const ch of l) { if (ch === '"') q = !q; else if (ch === ',' && !q) { out.push(cur); cur = ''; } else cur += ch; }
  out.push(cur); return out;
};

/** Μία γραμμή ανά απόφαση: η ίδια ΑΔΑ με την ίδια πράξη για δύο ζώνες είναι ΕΝΑ γεγονός. */
export function acts(csv: string, from: string, to: string): Extract<Change, { kind: 'act' }>[] {
  const lines = csv.trimEnd().split(/\r?\n/);
  const head = splitCsv(lines[0]);
  const col = (n: string) => { const i = head.indexOf(n); if (i < 0) throw new Error(`shellfish_closures.csv: λείπει η στήλη ${n}`); return i; };
  const [iA, iD, iZ, iT, iR, iU] = ['ada', 'issue_date', 'zone', 'act_type', 'reason_class', 'url'].map(col);
  const out = new Map<string, Extract<Change, { kind: 'act' }>>();
  for (const f of lines.slice(1).map(splitCsv)) {
    if (f[iD] < from || f[iD] > to || (f[iT] !== 'λήψη' && f[iT] !== 'άρση')) continue;
    const key = [f[iA], f[iT], f[iR]].join('|');
    const had = out.get(key);
    if (had) { if (!had.zones.includes(f[iZ])) had.zones.push(f[iZ]); continue; }
    out.set(key, { kind: 'act', date: f[iD], zones: [f[iZ]], act: f[iT], reason: f[iR], ada: f[iA], url: f[iU] });
  }
  return [...out.values()];
}

export function thermaikosEvents(buildIso: string): Change[] {
  const { from, to } = changeWindow(buildIso);
  const ef = efasForcingLatest();
  return [
    ...acts(readFileSync(join(ROOT, 'data', 'curated', 'shellfish_closures.csv'), 'utf8'), from, to),
    ...toxic().filter((e) => e.decisionStart >= from && e.decisionStart <= to)
      .map((e): Change => ({ kind: 'episode', date: e.decisionStart, id: e.id, zones: e.zones, genera: e.genera })),
    ...runsOverlapping(ef, from, to)
      .map((r): Change => ({ kind: 'efas', date: r.end, start: r.start, days: r.days, river: ef?.mouth.river ?? 'Αξιός' })),
  ];
}
