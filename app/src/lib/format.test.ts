import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fmtStamp, niceTicks, num } from './format.ts';

test('fmtStamp: ώρα Ελλάδας ΚΑΙ UTC, ΜΕ ΕΤΟΣ, με ημερομηνία UTC μόνο όταν αλλάζει η ημέρα', () => {
  // Σεπτέμβριος = EEST (UTC+3).
  assert.equal(fmtStamp('2026-09-13T11:05:00Z'), '13/09/2026, 14:05 ώρα Ελλάδας · 11:05 UTC');
  assert.equal(fmtStamp('2026-09-13T22:30:00Z'), '14/09/2026, 01:30 ώρα Ελλάδας · 13/09/2026, 22:30 UTC');
  // Μάρτιος πριν την αλλαγή ώρας = EET (UTC+2).
  assert.equal(fmtStamp('2026-03-14T07:15:00Z'), '14/03/2026, 09:15 ώρα Ελλάδας · 07:15 UTC');
  // Αλλαγή ΕΤΟΥΣ ανάμεσα στις δύο ζώνες: η ημερομηνία UTC γράφεται, με το δικό της έτος.
  assert.equal(fmtStamp('2026-12-31T22:30:00Z'), '01/01/2027, 00:30 ώρα Ελλάδας · 31/12/2026, 22:30 UTC');
});

test('num: κόμμα ως δεκαδικό διαχωριστικό (docs/30 §4.5)', () => {
  assert.equal(num(1.5, 1), '1,5');
  assert.equal(num(null), '—');
});

test('niceTicks: τα δεκαδικά βγαίνουν από το βήμα — 2,5 → 1, 0,25 → 2, 5 → 0', () => {
  const a = niceTicks(0, 10);            // rawStep 2 → step 2
  assert.deepEqual(a.ticks, [0, 2, 4, 6, 8, 10]);
  assert.equal(a.decimals, 0);
  const b = niceTicks(0, 11);            // rawStep 2,2 → step 2,5
  assert.deepEqual(b.ticks, [0, 2.5, 5, 7.5, 10]);
  assert.equal(b.decimals, 1);
  const c = niceTicks(7.0, 8.1);         // rawStep 0,22 → step 0,25
  assert.deepEqual(c.ticks, [7, 7.25, 7.5, 7.75, 8]);
  assert.equal(c.decimals, 2);
  const d = niceTicks(9.7, 27.65);       // rawStep 3,59 → step 5
  assert.deepEqual(d.ticks, [10, 15, 20, 25]);
  assert.equal(d.decimals, 0);
  const e = niceTicks(0, 120);           // rawStep 24 → step 25: ακέραιο, όχι «25,0»
  assert.equal(e.decimals, 0);
  assert.equal(num(b.ticks[1], b.decimals), '2,5');
});
