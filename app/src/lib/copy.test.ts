/**
 * Grep test πάνω στον πηγαίο κώδικα του UI (docs/24 §5): strings που ΔΕΝ επιτρέπεται
 * να φτάσουν ποτέ σε σελίδα. Διαβάζει τα .astro / .ts / .css του src/ (όχι tests) και σπάει λέγοντας
 * ΠΟΙΟ αρχείο και ΠΟΙΑ λέξη — όχι «κάτι βρέθηκε».
 *
 * Τρέξιμο (από app/):  node --test src/lib/copy.test.ts
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, dirname, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const SRC = join(dirname(fileURLToPath(import.meta.url)), '..');

function walk(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const p = join(dir, name);
    return statSync(p).isDirectory() ? walk(p) : [p];
  });
}

const files = walk(SRC)
  .filter((f) => /\.(astro|ts|css)$/.test(f) && !f.endsWith('.test.ts') && !f.endsWith('.json'))
  .map((f) => ({ path: relative(SRC, f), text: readFileSync(f, 'utf8') }));

/** docs/21 §5.3 «ΠΟΤΕ» + docs/30 §7.3 (μόνο `salinity_psu`) + docs/30 §3.5 (ποτέ «LIVE»). */
const FORBIDDEN: { why: string; re: RegExp }[] = [
  { why: 'docs/30 §7.3: το πεδίο λέγεται salinity_psu', re: /salinity_(relative|absolute)/ },
  { why: 'docs/30 §3.5: λέμε «ΕΝΕΡΓΟ», ποτέ «LIVE»', re: /\bLIVE\b/ },
  { why: 'docs/21 §5.3', re: /καθαρό νερό/ },
  { why: 'docs/21 §5.3', re: /ασφαλές/ },
  { why: 'docs/21 §5.3', re: /μολυσμένο/ },
  { why: 'docs/21 §5.3', re: /ρύπανση εντοπίστηκε/ },
  { why: 'docs/21 §5.3', re: /κατάλληλο για κολύμβηση/ },
  { why: 'docs/21 §5.3', re: /bloom εντοπίστηκε/ },
  { why: 'docs/21 §5.3', re: /προβλέπουμε/ },
];

test('ο πηγαίος κώδικας του UI διαβάζεται (υπάρχουν σελίδες και lib)', () => {
  assert.ok(files.some((f) => f.path.startsWith('pages/')), 'δεν βρέθηκαν .astro σελίδες');
  assert.ok(files.length > 10);
});

for (const { why, re } of FORBIDDEN) {
  test(`καμία εμφάνιση του ${re} στο src/ — ${why}`, () => {
    const hits = files.filter((f) => re.test(f.text)).map((f) => f.path);
    assert.deepEqual(hits, [], `βρέθηκε ${re} σε: ${hits.join(', ')}`);
  });
}
