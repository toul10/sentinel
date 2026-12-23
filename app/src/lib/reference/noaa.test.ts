import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import {
  parseSstMatch, parseGhcnhHealth, parseIcoadsHealth, sstMatch, ghcnhHealth, icoadsHealth, headline, SEASON_EL,
} from './noaa.ts';

const raw = (name: string) =>
  JSON.parse(readFileSync(fileURLToPath(new URL(`../../../../data/derived/${name}`, import.meta.url)), 'utf8'));
const MATCH = raw('noaa_icoads_sst_match.json');
const clone = (x: unknown) => JSON.parse(JSON.stringify(x));

test('NOAA/SST πλοίων: το artefact στον δίσκο περνά — κελί r04c07, 4 ζώνες, ζώνη σελίδας υπαρκτή', () => {
  const m = sstMatch();
  assert.ok(m, 'λείπει το data/derived/noaa_icoads_sst_match.json');
  assert.equal(m.cellId, 'r04c07');
  assert.deepEqual(m.tiers.map((t) => t.km), [5, 10, 15, 20]);
  const h = headline(m);
  assert.equal(h.km, m.headlineKm);
  assert.ok(h.days >= 1 && h.years >= 1);
});

test('NOAA/SST πλοίων: μοντέλο στο 1,02 m, κλειστά έτη, διάστημα ανά ομάδα — αλλιώς σπάει', () => {
  const m = sstMatch()!;
  assert.ok(Math.abs(m.modelDepthM - 1.0182366) < 1e-3);
  assert.ok(m.modelLastDay <= '2025-07-31');
  const d = clone(MATCH); d.model.depth_m = 3.1657474;
  assert.throws(() => parseSstMatch(d), /βάθος/);
  const e = clone(MATCH); e.model.last_day = '2026-06-30';
  assert.throws(() => parseSstMatch(e), /κλειστά έτη/);
  const c = clone(MATCH); delete c.tiers['10km'].independent_ships.clusters;
  assert.throws(() => parseSstMatch(c), /clusters/);
});

test('NOAA/SST πλοίων: κανένα πεδίο τάσης δεν φτάνει στη σελίδα — και αν εμφανιστεί, σπάει το build', () => {
  assert.doesNotMatch(JSON.stringify(sstMatch()), /trend|slope/i);
  const bad = clone(MATCH);
  bad.tiers['10km'].independent_ships.slope_c_per_decade = 0.3;
  assert.throws(() => parseSstMatch(bad), /τάσης/);
});

test('NOAA/SST πλοίων: άλλο κελί από της σελίδας /climate σπάει', () => {
  const bad = clone(MATCH);
  bad.cell.id = 'r05c05';
  assert.throws(() => parseSstMatch(bad), /r04c07/);
});

test('NOAA/SST πλοίων: η ζώνη της σελίδας πρέπει να υπάρχει και οι αριθμοί να είναι αριθμοί', () => {
  const a = clone(MATCH); a.headline_tier = '12km';
  assert.throws(() => parseSstMatch(a), /12 km/);
  const b = clone(MATCH); b.tiers['10km'].independent_ships.median_diff_c = '−0,27';
  assert.throws(() => parseSstMatch(b), /median_diff_c/);
  const c = clone(MATCH); delete c.tiers['20km'];
  assert.throws(() => parseSstMatch(c), /4 ζώνες/);
});

test('NOAA/SST πλοίων: τα προφίλ (που αφομοιώνει το μοντέλο) μένουν ΕΚΤΟΣ του διαμέσου της σελίδας', () => {
  const m = sstMatch()!;
  const h = headline(m);
  const shipMedian = MATCH.tiers[`${h.km}km`].independent_ships.median_diff_c;
  assert.equal(h.medianDiff, shipMedian);
  assert.match(m.profileTypes, /XBT/);
  assert.match(m.assimilated, /προφίλ/);
});

test('NOAA/SST πλοίων: εποχές με πλήθος ημερών — ο διάμεσος δεν δείχνεται χωρίς αυτές', () => {
  const h = headline(sstMatch()!);
  const seasons = Object.keys(h.bySeason);
  assert.ok(seasons.length >= 2);
  for (const se of seasons) assert.ok(se in SEASON_EL);
  for (const v of Object.values(h.bySeason)) assert.ok(Number.isInteger(v!.days) && v!.days > 0);
});

test('NOAA/υγεία: μόνο οι δύο ονομασίες αρχείου — ποτέ «LIVE»', () => {
  for (const h of [ghcnhHealth(), icoadsHealth()]) {
    if (!h) continue;
    assert.match(h.mode, /^DAILY ARCHIVE (SOURCE CHECK|UPDATE)$/);
    assert.doesNotMatch(JSON.stringify(h), /\bLIVE\b/);
  }
  const g = clone(raw('noaa_archive_health.json')); g.mode = 'LIVE NOAA FEED';
  assert.throws(() => parseGhcnhHealth(g), /mode/);
  const i = clone(raw('noaa_icoads_health.json')); i.window_months = [];
  assert.throws(() => parseIcoadsHealth(i), /window_months/);
});

test('NOAA/υγεία: η τελευταία παρατήρηση GHCNh είναι ημερομηνία του αρχείου, όχι ώρα ελέγχου', () => {
  const h = ghcnhHealth();
  if (!h) return;
  assert.ok(h.latestObservation && h.latestObservation < h.lastCheck, 'η τελευταία παρατήρηση δεν μπορεί να είναι μετά τον έλεγχο');
});
