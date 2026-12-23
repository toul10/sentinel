/**
 * Έλεγχος του reader του σταθμού PM10 (/weather) πάνω στα ΠΡΑΓΜΑΤΙΚΑ data/derived/patterns/a6_*.csv.
 * Οι αριθμοί είναι αυτοί του `docs/24` §2.10 και §2.15 (και του `FINDINGS_a6.md` Ε4–Ε7).
 *
 * Τα δύο tests που ΔΕΝ είναι για αριθμούς αλλά για κανόνες: (α) «SERVICE» δεν γίνεται ποτέ μηδέν·
 * (β) όπου ο ανιχνευτής σκόνης δεν ορίζεται, η τιμή είναι `null` και όχι 0 — ένα μηδέν εκεί λέει
 * «καμία από αυτές τις ημέρες δεν ήταν σκόνη», που δεν το ξέρουμε.
 *
 * Τρέξιμο (από app/):  node --test src/lib/reference/*.test.ts
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as air from './air.ts';

const close = (a: number, b: number, eps = 5e-4) => Math.abs(a - b) < eps;
const byYear = (y: number) => air.years.find((r) => r.year === y)!;

test('§2.10 τα πέντε συγκρίσιμα έτη και οι αριθμοί τους', () => {
  assert.deepEqual(air.comparableYears.map((y) => y.year), [2016, 2017, 2018, 2021, 2022]);
  assert.equal(byYear(2016).exceedances, 80);
  assert.equal(byYear(2017).exceedances, 60);
  assert.equal(byYear(2018).exceedances, 140);
  assert.equal(byYear(2021).exceedances, 68);
  assert.equal(byYear(2022).exceedances, 69);
  // Συγκρίσιμο = ομοιογενής μέθοδος ΚΑΙ κάλυψη ≥ 90 %.
  for (const y of air.comparableYears) {
    assert.ok(y.capturePct >= 90, `${y.year}: κάλυψη ${y.capturePct}`);
    assert.equal(y.methodHomogeneous, true, `${y.year}: μεικτή μέθοδος δεν είναι συγκρίσιμη`);
  }
});

test('§2.10 μείον ημέρες σκόνης: 2017→50, 2018→99, 2021→46, 2022→44', () => {
  assert.equal(byYear(2017).minusDust, 50);
  assert.equal(byYear(2018).minusDust, 99);
  assert.equal(byYear(2021).minusDust, 46);
  assert.equal(byYear(2022).minusDust, 44);
  assert.equal(byYear(2018).dustDays, 41);
});

test('όπου ο ανιχνευτής δεν ορίζεται, η τιμή είναι null — ΠΟΤΕ 0', () => {
  for (const y of [2014, 2016]) {
    assert.equal(byYear(y).dustAvailable, false, `${y}: PM2.5 παράγωγο → χωρίς ανιχνευτή`);
    assert.equal(byYear(y).dustDays, null);
    assert.equal(byYear(y).minusDust, null);
  }
  for (const y of air.years.filter((r) => r.dustAvailable)) {
    assert.equal(typeof y.dustDays, 'number', `${y.year}`);
    assert.equal(y.minusDust, y.exceedances - (y.dustDays as number));
  }
});

test('§2.10 reference method μόνο στα βαρυμετρικά έτη', () => {
  const ref = air.years.filter((y) => y.referenceMethod && y.comparable).map((y) => y.year);
  assert.deepEqual(ref, [2016, 2017, 2018]);
  assert.equal(byYear(2021).referenceMethod, false, 'GRIMM 180+ = οπτικό, χωρίς δήλωση ισοδυναμίας');
  assert.equal(byYear(2022).referenceMethod, false);
});

test('οι δύο ορισμοί υπέρβασης δίνουν τον ΙΔΙΟ αριθμό σε κάθε έτος', () => {
  assert.equal(air.validOnlyIdentical, true);
});

test('§2.10 «SERVICE» = όργανο εκτός λειτουργίας, όχι μηδέν', () => {
  assert.equal(air.serviceDaysTotal, 52, '104 γραμμές = 52 ημέρες × 2 παράμετροι');
  assert.deepEqual(
    air.years.filter((y) => y.serviceDays > 0).map((y) => [y.year, y.serviceDays]),
    [[2020, 19], [2022, 7], [2023, 8], [2024, 18]],
  );
  // Αν το SERVICE γινόταν 0, οι ημέρες με τιμή θα ήταν όσες και οι ημερολογιακές.
  assert.ok(byYear(2020).daysWithValue < 366 - byYear(2020).serviceDays + 1);
});

test('§2.10 το PM2.5 του 2014 και του 2016 είναι παράγωγο του PM10', () => {
  assert.deepEqual(air.pm25Derived.map((p) => p.year), [2014, 2016]);
  assert.ok(close(air.pm25.find((p) => p.year === 2014)!.r2, 0.9672, 1e-3));
  assert.ok(close(air.pm25.find((p) => p.year === 2016)!.r2, 0.9979, 1e-3));
  // Το διαγνωστικό δεν είναι μόνο το R²: ο λόγος είναι σχεδόν σταθερός, που φυσικά δεν γίνεται.
  assert.ok(air.pm25Derived.every((p) => p.ratioSd < 0.07));
  assert.ok(air.pm25Independent.every((p) => p.ratioSd > 0.14));
  assert.equal(air.pm25Independent.length, 8);
});

test('§2.15 ανιχνευτής σκόνης: 120 ημέρες, αιχμή Απρ–Ιούν', () => {
  assert.equal(air.dust.n, 120);
  assert.ok(close(air.dust.pm10Mean, 90.2, 0.05), `${air.dust.pm10Mean}`);
  assert.ok(close(air.dust.ratioMean, 0.302, 5e-3), `${air.dust.ratioMean}`);
  assert.equal(air.dust.byMonth.reduce((a, b) => a + b, 0), 120);
  // Η εποχικότητα είναι το μόνο επιχείρημα ότι πιάνει σκόνη: αιχμή Μάρ–Ιούλ, ελάχιστα Δεκ–Ιαν.
  const spring = air.dust.byMonth.slice(2, 7).reduce((a, b) => a + b, 0);
  const winter = air.dust.byMonth[11] + air.dust.byMonth[0];
  assert.ok(spring > 70, `Μάρ–Ιούλ ${spring}`);
  assert.ok(winter <= 5, `Δεκ+Ιαν ${winter}`);
  assert.equal(air.dustPeakMonths[0].month, 4);
  // Ο ανιχνευτής δεν τρέχει στα έτη με παράγωγο PM2.5 ούτε στην εποχή mixed2020.
  assert.ok(!air.dust.byEra.some((e) => e.era === 'mixed2020'));
});

test('η σειρά και τα κενά της: 2014–2024, χωρίς 2015', () => {
  assert.equal(air.span.first, 2014);
  assert.equal(air.span.last, 2024);
  assert.deepEqual(air.span.missing, [2015]);
  assert.equal(air.years.length, 10);
  assert.equal(air.daysWithValueTotal, 3081);
  // Η αντιπαραβολή που δικαιολογεί τη σελίδα: χιλιάδες ημέρες αέρα, 21 ημέρες νερού.
  assert.ok(air.daysWithValueTotal > 100 * 21);
});
