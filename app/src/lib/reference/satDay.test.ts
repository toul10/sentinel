/**
 * Η «νεότερη δορυφορική παρατήρηση κοντά στο σημείο» μετρά μόνο ημέρες που το pixel ήταν όντως κοντά (docs/50 D-61).
 * Ως 2026-12-22 μετρούσε και ημέρες που ο δορυφόρος είδε νερό στην άλλη άκρη του κόλπου.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { latestSatelliteDay, NEAR_PIXEL_KM } from './satDay.ts';

const [head, ...rows] = readFileSync(new URL('../../../../data/derived/sst_target_history.csv', import.meta.url), 'utf8').trimEnd().split('\n');
const col = (n: string) => head.split(',').indexOf(n);

test('η τελευταία ημέρα έχει pixel έως 2 km, και καμία νεότερη κοντινή δεν χάνεται', () => {
  const near = rows.map((l) => l.split(',')).filter((f) => Number(f[col('pixel_km')]) <= 2).map((f) => f[col('date')]);
  assert.equal(NEAR_PIXEL_KM, 2);
  assert.equal(latestSatelliteDay(), near.at(-1));
  assert.ok(near.length < rows.length, 'η σειρά έχει και μακρινά pixel — αν όχι, ο έλεγχος δεν ελέγχει τίποτα');
});
