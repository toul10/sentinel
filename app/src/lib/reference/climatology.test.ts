/**
 * Έλεγχος της μετατροπής μονάδων της κλιματολογίας που τρέφει το /history με ΠΡΑΓΜΑΤΙΚΟΥΣ αριθμούς.
 * Οι τιμές είναι αυτές του climatology.json (Copernicus, κελί 40,479 N) — αν αλλάξει το JSON,
 * αλλάζουν κι εδώ, μαζί.
 *
 * Τρέξιμο (από app/):  node --test src/lib/reference/*.test.ts
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { band, BAND_UNIT, O2_MMOL_M3_TO_MG_L } from './climatology.ts';
import { expected } from '../baseline/index.ts';

test('band(o2): mmol/m³ × 0,032 = mg/L — ο Φεβρουάριος του JSON (260,524) γίνεται ~8,34 mg/L', () => {
  const feb = band('o2')[1];
  assert.equal(feb.month, 2);
  assert.equal(O2_MMOL_M3_TO_MG_L, 0.032);
  assert.ok(Math.abs(feb.avg - 260.524 * 0.032) < 1e-9);
  assert.ok(Math.abs(feb.std - (expected('o2', 2)!.std * 0.032)) < 1e-9);
  assert.equal(BAND_UNIT.o2, 'mg/L');
});

test('band(thetao): καμία μετατροπή — ίδιες τιμές με το baseline', () => {
  const b = band('thetao');
  assert.equal(b.length, 12);
  assert.deepEqual(b.map((m) => m.month), [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]);
  assert.equal(b[7].avg, expected('thetao', 8)!.avg);
});

test('band(): σπάει με μήνυμα αν λείπει η μεταβλητή — δεν σιωπά', () => {
  assert.throws(() => band('ph' as unknown as 'o2'), /λείπει η μεταβλητή «ph»/);
});
