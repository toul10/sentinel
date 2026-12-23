import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { parseCamsAir, camsAirLatest, forecastChart, niceTop, pathD } from './camsAir.ts';
import { HOME } from '../regions.ts';

const RAW = JSON.parse(readFileSync(fileURLToPath(new URL('../../../../data/derived/cams_air_forecast.json', import.meta.url)), 'utf8'));
const clone = () => JSON.parse(JSON.stringify(RAW));

test('CAMS: το artefact περνά· το PM10 ΔΕΝ φτάνει στη σελίδα, και η πρόγνωση λέγεται πειραματική', () => {
  const m = camsAirLatest(HOME);
  assert.ok(m, 'λείπει το data/derived/cams_air_forecast.json');
  assert.equal(m.validation, 'EXPERIMENTAL');
  assert.equal(m.times.length, 97);
  assert.doesNotMatch(JSON.stringify(m), /pm10/i, 'το PM10 διέρρευσε στο αντικείμενο της σελίδας');
});

test('CAMS: αντιφατικό artefact σπάει — επικύρωση, δημοσίευση, χρόνοι, τιμές, citation', () => {
  const v = clone(); v._meta.validation.status = 'VALIDATED';
  assert.throws(() => parseCamsAir(v), /ΠΕΙΡΑΜΑΤΙΚΑ/);
  const p = clone(); p._meta.published = ['dust', 'smoke', 'pm10'];
  assert.throws(() => parseCamsAir(p), /μόνο σκόνη και καπνός/);
  const t = clone(); t.times[5] = t.times[6];
  assert.throws(() => parseCamsAir(t), /βήμα 5/);
  const b = clone(); b._meta.base_time = '2026-09-14T06:00:00Z';
  assert.throws(() => parseCamsAir(b), /00:00 UTC/);
  const neg = clone(); neg.series.dust[3] = -0.1;
  assert.throws(() => parseCamsAir(neg), /άκυρη τιμή/);
  const c = clone(); c._meta.citation = 'CAMS';
  assert.throws(() => parseCamsAir(c), /citation/);
});

test('CAMS: απουσία ≠ μηδέν — null διακόπτει τη γραμμή, κλίμακα χωρίς τιμές δεν εφευρίσκει συγκέντρωση', () => {
  const d = pathD([1, null, 2, 3], (i) => String(i), (v) => String(v));
  assert.equal(d, 'M0 1 M2 2 L3 3');
  assert.equal(niceTop(0), 1);
  assert.equal(niceTop(0.749), 1);
  assert.equal(niceTop(0.336), 0.5);
  assert.equal(niceTop(137), 200);
  const nulls = clone(); nulls.series.dust = nulls.series.dust.map(() => null);
  assert.equal(parseCamsAir(nulls).dust.every((x) => x === null), true);
});

test('CAMS: γράφημα στο κοινό πλαίσιο — <title> πρώτο παιδί, κανένα ψηφίο στον τίτλο, δύο γραμμές', () => {
  const svg = forecastChart(parseCamsAir(clone()), 'cams-d');
  assert.match(svg, /^<div class="ch"/);
  assert.match(svg, /<svg class="ch-svg" role="img" aria-labelledby="cams-t" aria-describedby="cams-d"><title id="cams-t">/);
  assert.doesNotMatch(/<title id="cams-t">([^<]*)<\/title>/.exec(svg)?.[1] ?? '', /\d/);
  assert.equal((svg.match(/<path /g) ?? []).length, 2);
});
