import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import {
  parseEfasForcing, efasForcingLatest, forcingState, runsOf, runsOverlapping, monthsSvg, STATE_EL, LABEL,
  type EfasDay,
} from './efasForcing.ts';

const RAW = JSON.parse(readFileSync(fileURLToPath(new URL('../../../../data/derived/efas_forcing_latest.json', import.meta.url)), 'utf8'));
const clone = () => JSON.parse(JSON.stringify(RAW));

test('EFAS: το artefact στον δίσκο περνά, και ΚΑΜΙΑ παροχή δεν φτάνει στη σελίδα', () => {
  const m = efasForcingLatest();
  assert.ok(m, 'λείπει το data/derived/efas_forcing_latest.json');
  assert.equal(m.label, LABEL);
  const flat = JSON.stringify(m);
  assert.doesNotMatch(flat, /threshold|m3s|m³/, 'κατώφλι ή παροχή σε m³/s διέρρευσε στο αντικείμενο της σελίδας');
  assert.equal(forcingState(m), m.latest?.state ?? 'NO_COMPLETE_DAY');
});

test('EFAS: αντιφατικό artefact σπάει — κατάσταση, ημέρα, βάση, διασταύρωση, αναφορά', () => {
  const flip = clone();
  flip._meta.latest.state = flip._meta.latest.state === 'ELEVATED' ? 'NOT_ELEVATED' : 'ELEVATED';
  assert.throws(() => parseEfasForcing(flip), /κατάσταση/);
  const day = clone();
  day._meta.window.last_complete_day = '2026-01-01';
  assert.throws(() => parseEfasForcing(day), /last_complete_day/);
  const base = clone();
  base._meta.baseline.quantile = 0.75;
  assert.throws(() => parseEfasForcing(base), /βάσης/);
  const xc = clone();
  xc._meta.crosscheck.max_abs_diff_m3s = 1;
  assert.throws(() => parseEfasForcing(xc), /διασταύρωση/);
  const attr = clone();
  attr._meta.attribution = 'EFAS';
  assert.throws(() => parseEfasForcing(attr), /αναφορά CEMS/);
  const live = clone();
  live._meta.label = 'LIVE EFAS';
  assert.throws(() => parseEfasForcing(live), /ετικέτα/);
});

test('EFAS: χωρίς πλήρη ημέρα η κατάσταση είναι ΑΓΝΩΣΤΗ — ποτέ «όχι αυξημένη»', () => {
  const empty = clone();
  empty._meta.window.days = [];
  empty._meta.window.last_complete_day = null;
  empty._meta.latest = null;
  const m = parseEfasForcing(empty);
  assert.equal(forcingState(m), 'NO_COMPLETE_DAY');
  assert.equal(forcingState(null), 'NO_COMPLETE_DAY');
  assert.doesNotMatch(STATE_EL.NO_COMPLETE_DAY, /^όχι αυξημένη/);
});

test('EFAS: σειρές ημερών και επικάλυψη με το παράθυρο «Τι άλλαξε;»', () => {
  const d = (date: string, on: boolean): EfasDay => ({ date, mouth_elevated: on, trunk_elevated: on });
  const days = [d('2026-02-01', true), d('2026-02-02', true), d('2026-02-03', false), d('2026-02-04', true), d('2026-02-06', true)];
  assert.deepEqual(runsOf(days), [
    { start: '2026-02-01', end: '2026-02-02', days: 2 }, { start: '2026-02-04', end: '2026-02-04', days: 1 },
    { start: '2026-02-06', end: '2026-02-06', days: 1 }]);
  const m = parseEfasForcing(clone());
  const fake = { ...m, window: { ...m.window, runs: runsOf(days) } };
  assert.deepEqual(runsOverlapping(fake, '2026-02-02', '2026-02-05').map((r) => r.start), ['2026-02-01', '2026-02-04']);
  assert.deepEqual(runsOverlapping(fake, '2026-03-01', '2026-03-31'), []);
  assert.deepEqual(runsOverlapping(null, '2026-02-01', '2026-02-28'), []);
});

test('EFAS: η κατανομή μηνών — <title> πρώτο παιδί, κανένα ψηφίο στο aria-label, δώδεκα στήλες', () => {
  const svg = monthsSvg(parseEfasForcing(clone()));
  assert.match(svg, /^<svg[^>]*role="img"[^>]*><title>/);
  assert.doesNotMatch(/aria-label="([^"]*)"/.exec(svg)?.[1] ?? '', /\d/);
  assert.equal((svg.match(/<rect /g) ?? []).length, 12);
});
