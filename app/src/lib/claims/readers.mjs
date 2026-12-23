/**
 * Αναγνώστες των ΠΑΡΑΓΟΜΕΝΩΝ αρχείων για το μητρώο ισχυρισμών (owner 2026-09-13 production closure).
 *
 * ΣΚΟΠΙΜΑ ΔΕΝ ξαναχρησιμοποιούνται οι readers των σελίδων (`reference/*.ts`): αν ο αναγνώστης της
 * σελίδας έχει σφάλμα, ο ίδιος αναγνώστης στον έλεγχο θα έδινε την ίδια λάθος τιμή και ο έλεγχος θα
 * περνούσε. Εδώ διαβάζεται απευθείας το CSV/JSON, με δικό του parser (RFC 4180, εισαγωγικά και
 * αλλαγές γραμμής μέσα σε πεδίο), και κάθε στήλη/γραμμή που λείπει ΣΠΑΕΙ — ποτέ σιωπηλό μηδέν.
 */
import { readFileSync, existsSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

/** Ρίζα του repo: app/src/lib/claims → τέσσερα επίπεδα πάνω. */
export const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..', '..');

/** RFC 4180: «"» μέσα σε πεδίο γράφεται «""»· κόμμα και αλλαγή γραμμής μέσα σε εισαγωγικά ανήκουν στο πεδίο. */
export function parseCsv(text) {
  const rows = [];
  let row = [];
  let cur = '';
  let q = false;
  const s = String(text).replace(/^﻿/, '');
  for (let i = 0; i < s.length; i++) {
    const ch = s[i];
    if (q) {
      if (ch === '"') {
        if (s[i + 1] === '"') { cur += '"'; i++; } else q = false;
      } else cur += ch;
    } else if (ch === '"') q = true;
    else if (ch === ',') { row.push(cur); cur = ''; }
    else if (ch === '\n' || ch === '\r') {
      if (ch === '\r' && s[i + 1] === '\n') i++;
      row.push(cur); cur = '';
      if (row.length > 1 || row[0] !== '') rows.push(row);
      row = [];
    } else cur += ch;
  }
  if (q) throw new Error('CSV: ανοιχτά εισαγωγικά ως το τέλος του αρχείου');
  if (cur !== '' || row.length) { row.push(cur); rows.push(row); }
  if (rows.length === 0) throw new Error('CSV: κενό αρχείο');
  const [head, ...body] = rows;
  return body.map((r, n) => {
    if (r.length !== head.length) throw new Error(`CSV: η γραμμή ${n + 2} έχει ${r.length} πεδία, η κεφαλίδα ${head.length}`);
    return Object.fromEntries(head.map((k, i) => [k, r[i]]));
  });
}

const cache = new Map();
const load = (rel, parse) => {
  if (!cache.has(rel)) {
    const p = join(ROOT, rel);
    if (!existsSync(p)) throw new Error(`λείπει το παραγόμενο αρχείο ${rel}`);
    cache.set(rel, parse(readFileSync(p, 'utf8'), rel));
  }
  return cache.get(rel);
};

export const csv = (rel) => load(rel, (t, r) => {
  try { return parseCsv(t); } catch (e) { throw new Error(`${r}: ${e.message}`); }
});
export const json = (rel) => load(rel, (t) => JSON.parse(t));

/** Η στήλη υπάρχει; Αλλιώς σπάει με όνομα αρχείου και στήλης. */
export function col(rows, name, rel) {
  if (!rows.length || !(name in rows[0])) throw new Error(`${rel}: λείπει η στήλη «${name}»`);
  return name;
}

/** Ακριβώς μία γραμμή. */
export function one(rows, pred, what) {
  const hit = rows.filter(pred);
  if (hit.length !== 1) throw new Error(`${what}: ${hit.length} γραμμές αντί για μία`);
  return hit[0];
}

/** Πεπερασμένος αριθμός από πεδίο — κενό ή μη αριθμός σπάει. */
export function num(row, name, what) {
  const v = row?.[name];
  if (v === undefined) throw new Error(`${what}: λείπει το πεδίο «${name}»`);
  if (String(v).trim() === '') throw new Error(`${what}: κενό πεδίο «${name}»`);
  const n = Number(v);
  if (!Number.isFinite(n)) throw new Error(`${what}: το «${name}» δεν είναι αριθμός («${v}»)`);
  return n;
}

/** Η ΤΙΜΗ ενός κλειδιού του `s9_summary.csv` (key,value,unit). */
export function s9(key) {
  const rel = 'data/derived/patterns/s9_summary.csv';
  return num(one(csv(rel), (r) => r.key === key, `${rel} κλειδί ${key}`), 'value', `${rel} ${key}`);
}

/**
 * Η ΣΑΡΩΣΗ ΣΥΓΧΩΝΕΥΣΗΣ ΔΕΝ ΕΙΝΑΙ ΑΡΧΕΙΟ: είναι έξοδος του `tools/hab/consolidate_events.py --sweep`
 * (μόνο stdlib, διαβάζει το `data/curated/shellfish_closures.csv`, ~0,1 s). Τρέχει εδώ, ώστε το εύρος
 * της οθόνης να συγκρίνεται με τον ΥΠΟΛΟΓΙΣΜΟ και όχι με σταθερά. Αν δεν υπάρχει python, ο έλεγχος
 * σπάει με μήνυμα — δεν παραλείπεται.
 */
let sweepCache = null;
export function mergeSweep() {
  if (sweepCache) return sweepCache;
  const venv = join(ROOT, 'tools', 'copernicus', '.venv', 'bin', 'python3');
  const py = existsSync(venv) ? venv : 'python3';
  let out;
  try {
    out = execFileSync(py, [join(ROOT, 'tools', 'hab', 'consolidate_events.py'), '--sweep'], { encoding: 'utf8', cwd: ROOT });
  } catch (e) {
    throw new Error(`consolidate_events.py --sweep δεν έτρεξε (${py}): ${e.message}`);
  }
  const rows = [...out.matchAll(/^\s*(\d+)\s+(\d+)\s+(\d+)\s*$/gm)]
    .map((m) => ({ gap: Number(m[1]), zone: Number(m[2]), gulf: Number(m[3]) }));
  if (rows.length < 2) throw new Error(`consolidate_events.py --sweep: ${rows.length} γραμμές σάρωσης στην έξοδο`);
  sweepCache = { rows, gulfMin: Math.min(...rows.map((r) => r.gulf)), gulfMax: Math.max(...rows.map((r) => r.gulf)) };
  return sweepCache;
}
