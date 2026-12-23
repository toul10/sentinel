/**
 * Χρώμα νερού 100 m (live-data Phase 5, owner 2026-09-14) — το artefact όπως το διαβάζει το site.
 * Ο φύλακας των pixel (NaN ⇒ διαφανές) είναι στο `tools/analysis/hr_latest_view_test.py`· εδώ οι κανόνες της σελίδας.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { oceanColourLatest, oceanColourAvailabilityOf, ocLayers, colourBarSvg, coveragePct } from './oceanColour.ts';

test('oceanColour: το artefact διαβάζεται, με DOI στην αναφορά και πύλη C-5', () => {
  const m = oceanColourLatest();
  assert.ok(m, 'λείπει το data/derived/hr_ocean_colour_latest.json');
  assert.equal(m.attribution, 'Generated using E.U. Copernicus Marine Service Information; https://doi.org/10.48670/moi-00109');
  assert.equal(m.gate.threshold, 0.8);
  assert.ok(m.image, 'καμία εικόνα');
  assert.ok(m.image.date <= m.window.delivered_last_day);
});

test('oceanColour: τρία στρώματα, μονάδες του αρχείου, FNU ποτέ NTU, καμία επικύρωση δανεική', () => {
  const m = oceanColourLatest()!;
  const L = ocLayers(m);
  assert.deepEqual(L.map((l) => l.key), ['tur', 'spm', 'chl']);
  assert.deepEqual(L.map((l) => l.units), ['FNU', 'g m-3', 'mg m-3']);
  assert.ok(L.every((l) => !/NTU/.test(l.unitLabel)));
  assert.ok(L.every((l) => /Δεν έχει επικυρωθεί τοπικά/.test(l.validation)));
  assert.doesNotMatch(L[2].validation, /^VALIDATED/, 'η ετυμηγορία του OLCI 300 m δεν γίνεται ετικέτα του 100 m');
});

test('oceanColour: η κλίμακα κρατά τους αριθμούς μέσα στο SVG text και σημαίνει την αποκοπή', () => {
  const [tur] = ocLayers(oceanColourLatest()!);
  const svg = colourBarSvg(tur);
  const aria = /aria-label="([^"]*)"/.exec(svg)?.[1] ?? '';
  assert.doesNotMatch(aria, /\d/, 'αριθμός στο aria-label θα τον σάρωνε ο φύλακας αριθμών ως τιμή');
  assert.match(svg, /≤ 0,2<\/text>/);
  assert.match(svg, />≥ 20<\/text>/);
});

test('oceanColour: διαθεσιμότητα από τα δύο ρολόγια του artefact', () => {
  const m = oceanColourLatest()!;
  const day = (iso: string, h = 12) => new Date(Date.parse(iso) + h * 3_600_000);
  assert.equal(oceanColourAvailabilityOf(m, day(m.image!.date, 36)).value, 'CURRENT');
  assert.equal(oceanColourAvailabilityOf(null, new Date()).value, 'UNAVAILABLE');
  assert.equal(coveragePct(0.9715), 97);
});
