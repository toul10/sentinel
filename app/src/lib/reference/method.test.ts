/**
 * Έλεγχος των readers της σελίδας /method πάνω στα ΠΡΑΓΜΑΤΙΚΑ data/derived/patterns/*.csv.
 *
 * ΓΙΑΤΙ ΥΠΑΡΧΕΙ: το `docs/24` §0 λέει ότι κάθε αριθμός της οθόνης έχει γραμμή στο §2. Αυτά τα tests
 * είναι η μηχανική πλευρά του ίδιου κανόνα: αν ένα analysis script ξανατρέξει και αλλάξει τιμή, ή
 * αν μετονομαστεί στήλη, το test πέφτει ΠΡΙΝ βγει λάθος αριθμός σε σελίδα. Οι τιμές εδώ είναι
 * αυτές που γράφει το `docs/24` §2.2, §2.4, §2.5, §2.13, §2.14 — αν αλλάξουν, αλλάζουν ΜΑΖΙ.
 *
 * Τρέξιμο (από app/):  node --test src/lib/reference/*.test.ts
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as m from './method.ts';
import { readPattern, reqNum, numOf, bool, one, median } from './patternsCsv.ts';

/** Ίδια στρογγυλοποίηση με την οθόνη — δεν συγκρίνουμε floats με ===. */
const close = (a: number, b: number, eps = 5e-4) => Math.abs(a - b) < eps;

test('patternsCsv: σπάει δυνατά σε αρχείο, στήλη ή τιμή που λείπει', () => {
  assert.throws(() => readPattern('a7_δεν_υπάρχει.csv'), /λείπει το/);
  const r = readPattern('a7_field_dependence.csv')[0];
  assert.throws(() => reqNum(r, 'δεν_υπάρχει_στήλη'), /λείπει η στήλη/);
  assert.throws(() => bool(r, 'var'), /True\/False/);
  assert.throws(() => one([], () => true, 'τίποτα'), /ακριβώς 1 γραμμή/);
  assert.equal(numOf({ __file: 'x', __line: '2', a: '' }, 'a'), null);
  assert.equal(median([3, 1, 2]), 2);
});

test('§2.5 τάση: r04c07 = +0,492 °C/δεκαετία, CI +0,398…+0,586, 39 έτη', () => {
  assert.equal(m.trend.cellId, 'r04c07');
  assert.equal(m.trend.n, 39);
  assert.equal(m.trend.yearFirst, 1987);
  assert.equal(m.trend.yearLast, 2025);
  assert.ok(close(m.trend.slope, 0.4921), `slope ${m.trend.slope}`);
  assert.ok(close(m.trend.ciLo, 0.3982) && close(m.trend.ciHi, 0.5860));
  // Το «±0,094» του docs/24 §2.5 είναι το ΜΙΣΟ ΕΥΡΟΣ του CI, όχι το se — μην μπερδευτεί ξανά.
  assert.ok(close((m.trend.ciHi - m.trend.ciLo) / 2, 0.094, 1e-3));
  assert.equal(m.nCells, 37);
});

test('§2.5 join check: το ράψιμο δεν φτιάχνει την τάση', () => {
  assert.ok(close(m.join.step, 0.0710), `step ${m.join.step}`);
  assert.ok(m.join.stepT < 2, 'το βήμα πρέπει να είναι μέσα στον θόρυβο');
  assert.ok(close(m.join.histOnly, 0.4714));
  assert.ok(close(m.join.merged, 0.4921));
  assert.ok(close(m.join.histOnlyMedian, 0.4858), `median ${m.join.histOnlyMedian}`);
  assert.equal(m.join.nCells, 37);
  assert.equal(m.join.wetEqual, true);
  assert.equal(m.join.gaps, 0);
  assert.equal(m.join.dups, 0);
});

test('§2.5 placebo seams: 6 ψεύτικα + 1 πραγματικό ανά μεταβλητή', () => {
  const th = m.seams.filter((s) => s.varName === 'thetao');
  assert.equal(th.length, 7);
  assert.equal(th.filter((s) => s.real).length, 1);
  assert.equal(th.find((s) => s.real)!.year, 2019);
  // Το επιχείρημα: το τεστ βρίσκει «τίποτα» ΚΑΙ στα ψεύτικα → το «τίποτα» δεν είναι απόδειξη.
  assert.ok(th.every((s) => s.nSignificant === 0), 'thetao: κανένα κελί με |t|>2 πουθενά');
  const floor = m.seamFloorRange('thetao');
  assert.ok(floor.lo > 0.36 && floor.hi < 0.42, `floor ${floor.lo}–${floor.hi}`);
  // Και η αλατότητα: ψεύτικο seam στο 2013 πυροδοτεί σε 24/37 → N9, καμία δήλωση αλατότητας.
  const so2013 = m.seams.find((s) => s.varName === 'so' && s.year === 2013)!;
  assert.equal(so2013.real, false);
  assert.equal(so2013.nSignificant, 24);
});

test('§2.5 trend split: τα δύο μισά συμφωνούν, με δύο τομές', () => {
  assert.equal(m.splits.length, 4);
  const at = (cut: number, half: string) => m.splits.find((s) => s.cutYear === cut && s.half === half)!;
  assert.ok(close(at(2005, 'early').slope, 0.4937));
  assert.ok(close(at(2005, 'late').slope, 0.5552));
  assert.ok(close(at(2002, 'early').slope, 0.5289));
  assert.ok(close(at(2002, 'late').slope, 0.5312));
  // Το επιχείρημα είναι η ΕΠΙΚΑΛΥΨΗ των CI, όχι η ισότητα των κλίσεων.
  for (const cut of [2002, 2005]) {
    const e = at(cut, 'early'), l = at(cut, 'late');
    assert.ok(e.ciLo < l.ciHi && l.ciLo < e.ciHi, `τομή ${cut}: τα CI πρέπει να επικαλύπτονται`);
  }
});

test('§2.5 field dependence: 37 κελιά = ΕΝΑ δείγμα (N_eff ≈ 1)', () => {
  const ann = m.fieldDep.find((f) => f.varName === 'thetao' && f.quantity.includes('ετήσιος'))!;
  assert.equal(ann.nCells, 37);
  assert.ok(ann.rMean > 0.99, `r_mean ${ann.rMean}`);
  assert.ok(ann.nEff < 1.1, `N_eff ${ann.nEff}`);
  assert.ok(ann.pc1 > 0.99);
  assert.ok(m.fieldDep.find((f) => f.quantity.includes('MHW'))!.nEff < 1.1);
});

// SCI-09: ο έλεγχος που ζήτησε ο ανεξάρτητος ελεγκτής — χωρίς την κοινή τάση, τα κελιά μένουν
// ένα πεδίο. Το τεστ κρατά και τη ΦΟΡΑ (detrended ≥ raw): αν κάποτε αντιστραφεί, κάτι χάλασε.
test('§2.5 field dependence: το ίδιο ισχύει και σε detrended σειρές (SCI-09)', () => {
  for (const f of m.fieldDep) {
    assert.ok(f.nEffDet < 1.1, `${f.varName}/${f.quantity}: N_eff detrended ${f.nEffDet}`);
    assert.ok(f.rMeanDet > 0.95, `${f.varName}/${f.quantity}: r detrended ${f.rMeanDet}`);
    assert.ok(f.nEffDet >= f.nEff && f.rMeanDet <= f.rMean,
      `${f.varName}/${f.quantity}: η αφαίρεση τάσης πρέπει να ΧΑΛΑΡΩΝΕΙ τη συσχέτιση, όχι να τη σφίγγει`);
  }
});

test('§2.2 το climatology.json ΕΙΝΑΙ η κλιματολογία 1993–2020 του προϊόντος', () => {
  assert.equal(m.clim.nMonths, 12);
  assert.ok(Math.abs(m.clim.jsonMinusProductMean) < 1e-4);
  assert.ok(m.clim.jsonMinusProductMaxAbs <= 0.0005, `max |διαφορά| ${m.clim.jsonMinusProductMaxAbs}`);
  // Και η αποσύνθεση του +0,88: 91 % θέρμανση, 9 % offset προϊόντος (docs/24 §3.8).
  assert.ok(close(m.clim.total, 0.8788, 5e-3));
  assert.ok(close(m.clim.warming, 0.7987, 5e-3));
  assert.ok(close(m.clim.offset, 0.0801, 5e-3));
  assert.ok(Math.round(m.climWarmingPct) === 91, `warming pct ${m.climWarmingPct}`);
});

test('§2.4 MHW: 2024 = 218 (βάση 1991–2020) → 95 μετά από detrend· 1994 = 32 → 92', () => {
  const y2024 = m.mhwYear(2024);
  assert.equal(y2024.wmo, 218);
  assert.equal(y2024.alt, 263);
  assert.equal(y2024.detrended, 95);
  const y1994 = m.mhwYear(1994);
  assert.equal(y1994.wmo, 32);
  assert.equal(y1994.detrended, 92);
  // Το 2026 είναι μερικό και ΔΕΝ εμφανίζεται· το 2025 εμφανίζεται με †.
  assert.ok(!m.mhwYears.some((y) => y.year > m.LAST_YEAR), 'κανένα μερικό έτος στον πίνακα');
  assert.equal(m.mhwYears.filter((y) => y.interim).length, 1);
  assert.equal(m.mhwYears.length, 39);
});

test('§2.4 όρος 3: το βήμα προϊόντος αξίζει 9 ημέρες στο 2024', () => {
  assert.equal(m.mhwStep.daysRaw, 218);
  assert.equal(m.mhwStep.daysCorrected, 209);
  assert.equal(m.mhwStep.daysAttributable, 9);
  assert.ok(close(m.mhwStep.stepC, 0.071));
});

test('§3.6 όρος 4: μετρητής θέρμανσης — η τάση εξαφανίζεται μετά από detrend', () => {
  assert.equal(m.mhwDaysTrend.nCells, 37);
  assert.equal(m.mhwDaysTrend.nSignificant, 37, 'πριν το detrend: σημαντική παντού');
  assert.equal(m.mhwDaysTrend.nSignificantDetr, 0, 'μετά το detrend: πουθενά');
  assert.ok(close(m.mhwDaysTrend.medianSlope, 22.0, 0.05));
  assert.ok(close(m.mhwDaysTrend.medianDetrSlope, -2.86, 0.01));
});

test('N7/N6: γιατί ο όρος δεν μεταφράζεται και γιατί δεν λέμε «48 γεγονότα»', () => {
  const all = m.coldSeason[0];
  assert.ok(all.pctColdStart > 32 && all.pctColdStart < 33, `${all.pctColdStart} %`);
  assert.ok(close(all.medianPeakCold, 14.301, 0.01));
  assert.ok(all.nBelow26 / all.nEvents > 0.5, 'πάνω από τα μισά γεγονότα κορυφώνονται κάτω από 26 °C');
  assert.equal(m.episodes2024.rows, 48);
  assert.equal(m.episodes2024.cells, 34);
  assert.equal(m.episodes2024.distinctStartEnd, 22);
});

test('§2.13 persistence: οι ορίζοντες βγαίνουν από τη στήλη skill_persistence', () => {
  assert.deepEqual(m.horizons, [1, 2, 3, 5, 7, 10, 14, 21, 30]);
  assert.equal(m.lastUsefulHorizon('thetao'), 7);
  assert.equal(m.lastUsefulHorizon('o2'), 7);
  assert.equal(m.lastUsefulHorizon('ph'), 7);
  assert.equal(m.lastUsefulHorizon('so'), 21, 'η αλατότητα κρατά ~30 ημέρες — μηδενίζεται μεταξύ 21 και 30');
  assert.equal(m.lastUsefulHorizon('chl'), 1);
  // Η στήλη ΕΧΕΙ σημασία: με damped η θερμοκρασία μένει θετική και στις 30 ημέρες.
  assert.ok(m.skillOf('thetao', 30).skillPers < 0);
  assert.ok(m.skillOf('thetao', 30).skillDamped > 0);
  assert.ok(m.skillOf('thetao', 1).rho1 > 0.96, 'ρ₁ ≈ 0,97 — δεν μεταφέρεται σε αισθητήρα 15΄');
});

test('§2.14 chl: ACF χτενάκι στα πολλαπλάσια του 7, και η συνέπεια σε MAE', () => {
  assert.equal(m.acfChl.length, 30);
  assert.ok(close(m.acfChl[6], 0.6433, 1e-3), `acf7 ${m.acfChl[6]}`);
  assert.ok(m.acfChl[2] < 0, `acf3 ${m.acfChl[2]} — πρέπει να έχει ήδη μηδενιστεί`);
  assert.ok(m.acfChl[6] > m.acfChl[5] && m.acfChl[6] > m.acfChl[7], 'κορυφή ΣΤΟ 7');
  assert.ok(m.acfChl[13] > m.acfChl[12] && m.acfChl[13] > m.acfChl[14], 'κορυφή ΣΤΟ 14');
  // Η θερμοκρασία, αντίθετα, φθίνει μονότονα — έτσι μοιάζει φυσικό πεδίο.
  for (let i = 1; i < 10; i++) assert.ok(m.acfThetao[i] < m.acfThetao[i - 1], `thetao lag ${i + 1}`);
  // N17: η πρόβλεψη «σε 7 ημέρες = σήμερα» είναι ΚΑΛΥΤΕΡΗ από «σε 3».
  assert.ok(m.skillOf('chl', 7).maePers < m.skillOf('chl', 3).maePers);
  assert.ok(close(m.skillOf('chl', 3).maePers, 0.440, 1e-3));
  assert.ok(close(m.skillOf('chl', 7).maePers, 0.250, 1e-3));
});

test('κάθε CSV του πίνακα προέλευσης υπάρχει και διαβάζεται', () => {
  for (const p of m.provenance) {
    assert.ok(readPattern(p.csv).length > 0, `${p.csv} κενό`);
    assert.match(p.script, /^a[0-9]_[a-z_]+\.py$/);
  }
});
