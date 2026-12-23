/** Το γράφημα της θάλασσας λέει ΑΚΡΙΒΩΣ ό,τι και η πρόταση: ίδιο παράθυρο, ίδια έτη, ίδια τεταρτημόρια (D-63). */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { back, loadL4, quantile, season } from './seaSeason.ts';
import { outside } from '../charts/season.ts';

const at = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
const l4 = loadL4(at('../../../../data/derived/sea_daily.csv'));
const sea = JSON.parse(at('../../../../data/derived/conclusions.json')).items.find((x: { topic: string }) => x.topic === 'sea');

test('το τελευταίο σημείο του γραφήματος είναι οι τιμές του conclusions.json', () => {
  const all = season(l4);
  assert.equal(all.length, 365, 'λείπουν ημέρες από το δωδεκάμηνο');
  if (sea.silent) return;                      // χωρίς πρόταση δεν υπάρχει με τι να συμφωνήσει
  const d = season(l4, 1, sea.values.last_day)[0];
  const r = (v: number) => Math.round(v * 100) / 100;
  assert.deepEqual([r(d.value), r(d.usual), r(d.low), r(d.high), d.years],
    [sea.values.l4_value, sea.values.l4_usual, sea.values.l4_low, sea.values.l4_high, sea.values.l4_years]);
});

test('τεταρτημόρια και ημερομηνίες όπως στην Python', () => {
  assert.equal(quantile([1, 2, 3, 4], 0.5), 2.5);
  assert.ok(Math.abs(quantile([1, 2, 3, 4, 5], 0.1) - 1.4) < 1e-12);
  assert.equal(back('2028-02-29', 1), '2027-02-28');
  assert.equal(back('2028-02-29', 4), '2024-02-29');
  assert.equal(back('2026-12-21', 18), '2008-12-21');
});

test('χρώμα μόνο όπου η γραμμή βγαίνει από τη ζώνη, με τις τομές στη σωστή θέση', () => {
  const xs = [0, 1, 2, 3, 4], low = [10, 10, 10, 10, 10];
  assert.deepEqual(outside(xs, [11, 11, 11, 11, 11], low, -1), []);
  const [p] = outside(xs, [11, 9, 9, 11, 11], low, -1);
  assert.deepEqual(p, [[0.5, 10], [1, 9], [2, 9], [2.5, 10], [2.5, 10], [2, 10], [1, 10], [0.5, 10]]);
  assert.equal(outside(xs, [9, 11, 9, 11, 9], low, -1).length, 3);
});
