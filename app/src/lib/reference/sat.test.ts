/**
 * Έλεγχος του `sat.ts` πάνω στα ΠΡΑΓΜΑΤΙΚΑ `data/derived/patterns/s*.csv`, `f*.csv`, `m2_*.csv`.
 *
 * ΓΙΑΤΙ ΥΠΑΡΧΕΙ: το `docs/24` §0 λέει ότι κάθε αριθμός της οθόνης έχει γραμμή στο §2. Αυτά τα tests
 * είναι η μηχανική πλευρά του κανόνα — και για το δορυφορικό SST κάτι παραπάνω: το §5.6 ορίζει
 * **τέσσερις κανόνες σήμανσης** που δεν είναι διακοσμητικοί. Εδώ ελέγχονται ως **συμπεριφορά**:
 *
 *   1. skin ≠ 1 m  → η διαφορά φάσης (~4 ημέρες) διαβάζεται και δεν είναι σφάλμα του μοντέλου.
 *   2. L4 = ΠΑΡΕΜΒΟΛΗ → **καμία τιμή L4/REP δεν βγαίνει σημασμένη ως «παρατήρηση»**, και η
 *      `spatialContrast()` **ΣΠΑΕΙ** αν της ζητηθεί L4 ή REP.
 *   3. Η λιμενολεκάνη ΟΛΘ δεν καλύπτεται → και οι 4 σταθμοί mask στεριάς στο 1 km (846–1.444 m).
 *   4. Η θέση λέγεται πάντα → 409 m, `r37c52`.
 *
 * Τρέξιμο (από app/):  node --test src/lib/reference/*.test.ts   (ή `npm test`)
 *
 * ΟΙ ΤΙΜΕΣ ΕΔΩ ΕΙΝΑΙ ΟΙ ΩΜΕΣ ΤΙΜΕΣ ΤΩΝ CSV, όχι οι στρογγυλοποιημένες της οθόνης: 27,06 όχι 27,1.
 * Αν αλλάξει ένα analysis script, το test πέφτει ΠΡΙΝ βγει λάθος αριθμός σε σελίδα — και τότε
 * αλλάζουν ΜΑΖΙ το CSV, η γραμμή του `docs/24` §2 και αυτό το αρχείο.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import * as s from './sat.ts';
import { readPattern } from './patternsCsv.ts';

/** Ίδια στρογγυλοποίηση με την οθόνη — δεν συγκρίνουμε floats με ===. */
const close = (a: number, b: number, eps = 5e-4) => Math.abs(a - b) < eps;

// ───────────────────────────────────────────────────────────────────────────────
// §5.6 — ο τύπος, ως συμπεριφορά
// ───────────────────────────────────────────────────────────────────────────────

test('§5.6: το είδος ΠΑΡΑΓΕΤΑΙ από το προϊόν — L4 και REP είναι ΑΝΑΛΥΣΗ, μόνο το L3S ΠΑΡΑΤΗΡΗΣΗ', () => {
  assert.equal(s.obs(1, 'test').kind, 'observation');
  assert.equal(s.obs(1, 'test').product, 'l3s');
  assert.equal(s.analysis('l4', 1, 'test').kind, 'analysis');
  // Το REP είναι επανεπεξεργασμένο L4 σε 5 km — εξίσου παρεμβολή, ποτέ «παρατήρηση» (§2.19).
  assert.equal(s.analysis('rep', 1, 'test').kind, 'analysis');
  // Δεν υπάρχει τιμή L4/REP με kind='observation' σε ΚΑΝΕΝΑ export αυτού του module.
  for (const v of [s.cycleHead.range, s.thresholdsHead.t26.meanDaysPerYear, s.thresholdsRepCheck.maxSstEver]) {
    assert.equal(v.kind, 'analysis', `${v.from} πρέπει να είναι ΑΝΑΛΥΣΗ`);
  }
});

test('§2.19 #2: το analysis_error ταξιδεύει ΜΑΖΙ με κάθε τιμή L4 — και μένει σε KELVIN', () => {
  assert.ok(close(s.analysisErrorK.head, 0.1936), `head ${s.analysisErrorK.head}`);
  assert.ok(close(s.analysisErrorK.cell, 0.1793), `cell ${s.analysisErrorK.cell}`);
  // Το ίδιο νούμερο, από δεύτερο CSV — αν τα δύο scripts ξεσυγχρονιστούν, πέφτει εδώ.
  assert.ok(close(s.diagnostics.analysisErrorInnerK, s.analysisErrorK.head));
  assert.equal(s.cycleHead.range.errorK, s.analysisErrorK.head);
  assert.equal(s.cycleCell.range.errorK, s.analysisErrorK.cell);
  // Το L3S ΔΕΝ είναι ανάλυση: δεν έχει analysis_error, και το module δεν δέχεται να του δοθεί.
  assert.equal(s.diffTotal.mad.errorK, undefined);
  assert.throws(() => s.analysis('l4', 1, 'test', { errorK: -1 }), /analysis_error/);
});

test('§5.6: κάθε μετρητής ημερών πάνω από κατώφλι φέρει ΚΑΤΩ ΟΡΙΟ («τουλάχιστον»)', () => {
  for (const t of [s.thresholdsHead.t26, s.thresholdsHead.t28, s.thresholdsHead.t30]) {
    assert.equal(t.meanDaysPerYear.isLowerBound, true, `${t.thresholdC} °C χωρίς isLowerBound`);
    assert.equal(t.meanDaysPerYearRecent.isLowerBound, true);
  }
  // Η μέγιστη ΘΕΡΜΟΚΡΑΣΙΑ δεν είναι μετρητής ημερών — δεν φέρει κάτω όριο.
  assert.equal(s.thresholdsHead.t30.maxSst.isLowerBound, undefined);
});

test('§5.6 κανόνας 2: χωρική αντίθεση ΜΟΝΟ από L3S — L4 και REP ΣΠΑΝΕ', () => {
  // Η μοναδική πόρτα δουλεύει για το L3S…
  assert.equal(s.spatialContrast('l3s').product, 'l3s');
  assert.equal(s.spatialContrast('l3s').kind, 'observation');
  assert.ok(close(s.spatialContrast('l3s').value, 0.576));
  // …και ΣΠΑΕΙ για τα δύο προϊόντα ανάλυσης. Αυτό είναι το τεστ, όχι η σύγκριση τιμών.
  assert.throws(() => s.spatialContrast('l4'), /§5\.6|ΜΟΝΟ από L3S/);
  assert.throws(() => s.spatialContrast('rep'), /§5\.6|ΜΟΝΟ από L3S/);

  // Ο ΛΟΓΟΣ, ως δεδομένο: στις ΙΔΙΕΣ ημέρες το L4 σβήνει την αντίθεση κατά ~35 %.
  const e = s.l4ErasesContrast;
  assert.ok(close(e.l4Mad.value, 0.3719), `l4 ${e.l4Mad.value}`);
  assert.ok(close(e.l3sMad.value, 0.576), `l3s ${e.l3sMad.value}`);
  assert.ok(e.erasedFraction > 0.3 && e.erasedFraction < 0.4, `σβήσιμο ${e.erasedFraction}`);
  assert.ok(close(e.january.l4Mad.value, 0.6918) && close(e.january.l3sMad.value, 1.197));
  // §2.21 #2: το L3S βλέπει μόνο ξάστερες ημέρες, και ΔΕΝ είναι τυχαίες.
  assert.ok(close(e.januaryMeanAllDays.value, -0.0902), `Ιαν όλες ${e.januaryMeanAllDays.value}`);
  assert.ok(close(e.januaryMeanOnL3sDays.value, -0.6607), `Ιαν με L3S ${e.januaryMeanOnL3sDays.value}`);
  // ΚΑΘΕ τιμή L4 εδώ φέρει ΑΝΑΛΥΣΗ + analysis_error: καμία σελίδα δεν την τυπώνει ως παρατήρηση.
  for (const v of [e.l4Mad, e.january.l4Mad, e.januaryMeanAllDays, e.januaryMeanOnL3sDays]) {
    assert.equal(v.kind, 'analysis', v.from);
    assert.equal(v.product, 'l4');
    assert.equal(v.errorK, s.analysisErrorK.head);
  }
  assert.equal(e.l3sMad.kind, 'observation');
  assert.equal(e.january.l3sMad.kind, 'observation');
  // Η υπογραφή της παρεμβολής: γειτονικά pixel σχεδόν ταυτόσημα στο L4.
  assert.ok(close(e.adjacentSdL4, 0.0309) && close(e.adjacentSdL3s, 0.1663));
  assert.ok(e.adjacentSdL4 < e.adjacentSdL3s / 4);
});

// ───────────────────────────────────────────────────────────────────────────────
// §2.19(α) — το σημείο και η κάλυψη
// ───────────────────────────────────────────────────────────────────────────────

test('§2.19(α): 409 m, pixel r37c52 στο 40,6125 N / 22,9375 E', () => {
  assert.equal(s.HEAD.distanceM, 409);
  assert.equal(s.HEAD.pixelId, 'r37c52');
  assert.ok(close(s.HEAD.lat, 40.6125, 1e-4) && close(s.HEAD.lon, 22.9375, 1e-4));
  assert.equal(s.headPoint.nearestWetPixelId, 'r37c52');
  assert.equal(s.headPoint.nearestWetDistM, 409);
  assert.equal(s.HEAD.cellPixels, 27);
  assert.equal(s.HEAD.areaPixels, 8);
});

test('§2.19(α): 1.845 ανακτήσεις στις 6.818 ημέρες = 27,06 % — οι υπόλοιπες είναι παρεμβολή', () => {
  assert.equal(s.coverageAll.nObs, 1845);
  assert.equal(s.coverageAll.nDaysPossible, 6818);
  assert.equal(s.coverageAll.nDaysPossible, s.SPAN.uhr.days);
  assert.ok(close(s.coverageAll.pctDays, 27.06, 5e-3), `pct ${s.coverageAll.pctDays}`);
  // Το ίδιο νούμερο ως κλάσμα, από άλλο CSV (s3_diagnostics) — έλεγχος συνέπειας των scripts.
  assert.ok(close(s.diagnostics.availL3sInner, 0.2706, 1e-3));
  assert.ok(close(s.coverageAll.meanRunDays, 1.81));

  // ΠΑΓΙΔΑ α του §2.19: το ΑΛΗΘΙΝΟ μέγιστο κενό (100 ημέρες) υπάρχει ΜΟΝΟ στη γραμμή `all`.
  assert.equal(s.coverageAll.longestGapDays, 100);
  const jan = readPattern('s1_sat_coverage.csv').find(
    (r) => r.product === 'l3s' && r.scope === 'mychos' && r.period_type === 'month_of_year' && r.period === '01');
  assert.equal(jan?.longest_gap_days, '126.0',
    'ο Ιανουάριος δίνει ΑΛΛΟ νούμερο — γι΄ αυτό το longestGapDays εκτίθεται μόνο από το coverageAll');
});

test('§2.19(α): το άλμα του 2022 και η εποχή της κάλυψης — χωρίς εφευρεμένη εξήγηση', () => {
  assert.ok(close(s.coverageEras.early.pctDays, 20.02, 5e-3));
  assert.ok(close(s.coverageEras.late.pctDays, 48.18, 5e-3));
  assert.equal(s.coverageByMonth.length, 12);
  assert.ok(close(s.coverageByMonth[0].pctDays, 10.7, 5e-3), 'Ιανουάριος');
  assert.ok(close(s.coverageByMonth[7].pctDays, 51.1, 5e-3), 'Αύγουστος');
  // 2008–2026: 19 έτη, με το 2020 να βουτά (12,57 %).
  assert.equal(s.coverageByYear.length, 19);
  assert.ok(close(s.coverageByYear.find((y) => y.year === 2020)!.pctDays, 12.57, 5e-3));
});

test('§5.6 κανόνας 3: η λιμενολεκάνη ΟΛΘ ΔΕΝ φαίνεται ούτε από τον δορυφόρο (846–1.444 m)', () => {
  assert.equal(s.olthPoints.length, 4);
  assert.equal(s.olthDistanceRangeM.min, 846);
  assert.equal(s.olthDistanceRangeM.max, 1444);
  // Και οι τέσσερις είναι mask στεριάς: καμία απόσταση δεν είναι 0.
  for (const p of s.olthPoints) assert.ok(p.nearestWetDistM > 0, `${p.key} φαίνεται ως υγρό pixel;`);
  // Η σημαδούρα ΠΚΜ το ίδιο — και η ΘΕΣΗ της είναι εκτίμηση, δεν κρύβεται.
  assert.equal(s.buoyPoint.nearestWetDistM, 1800);
  assert.equal(s.buoyPoint.positionIsEstimate, true);
});

// ───────────────────────────────────────────────────────────────────────────────
// §2.19(β) — ο εποχικός κύκλος στο σημείο
// ───────────────────────────────────────────────────────────────────────────────

test('§2.19(β): πλάτος 16,18 στον μυχό έναντι 15,62 στο κελί — ίδιο προϊόν, ίδια περίοδος', () => {
  assert.ok(close(s.cycleHead.range.value, 16.176), `head ${s.cycleHead.range.value}`);
  assert.ok(close(s.cycleCell.range.value, 15.622), `cell ${s.cycleCell.range.value}`);
  assert.ok(close(s.cycleHead.min.value, 11.95) && close(s.cycleHead.max.value, 28.127));
  // Ο ετήσιος μέσος είναι ΠΡΑΚΤΙΚΑ ΙΔΙΟΣ — ο μυχός δεν είναι «θερμότερος συνολικά».
  assert.ok(close(s.cycleHead.mean.value, 19.533) && close(s.cycleCell.mean.value, 19.535));
  assert.ok(Math.abs(s.cycleHead.mean.value - s.cycleCell.mean.value) < 0.01);
  // Το `range` και το `range_smooth31` είναι ΔΥΟ μεγέθη — δεν μπερδεύονται.
  assert.notEqual(s.cycleHead.range.value, s.cycleHead.rangeSmooth31);
  assert.ok(close(s.cycleHead.rangeSmooth31, 15.667));
});

test('§2.19(β): θερμότερος το καλοκαίρι (+0,43 °C στις 24/07), ψυχρότερος στο τέλος του χρόνου', () => {
  assert.ok(close(s.cycleContrast.diffMax, 0.4328));
  assert.equal(s.cycleContrast.diffMaxDate, '24/07');
  assert.ok(s.cycleContrast.diffMin < 0, 'η αντίθεση αντιστρέφεται τον χειμώνα');
  assert.ok(Math.abs(s.cycleContrast.diffMean) < 0.01, 'ο ετήσιος μέσος της διαφοράς είναι ~μηδέν');
});

test('§5.6 κανόνας 1: ο δορυφόρος κορυφώνεται ~4 ημέρες ΝΩΡΙΤΕΡΑ — ΟΧΙ σφάλμα του μοντέλου', () => {
  assert.ok(close(s.seasonalPhase.satPeakDoy, 222.7096, 5e-3));
  assert.ok(close(s.seasonalPhase.modelPeakDoy, 226.5064, 5e-3));
  assert.ok(close(s.seasonalPhase.lagDays, -3.7968, 5e-3));
  assert.ok(s.seasonalPhase.lagDays < 0, 'αρνητικό = ο δορυφόρος προηγείται');
  // …και μόνο αυτό παράγει εποχικό bias −0,81 έως +0,83 °C, 13× τον ετήσιο μέσο (+0,129).
  assert.ok(close(s.skinBias.may, -0.8087));
  assert.ok(close(s.skinBias.september, 0.8285));
  assert.ok(close(s.skinBias.annual, 0.129));
  assert.ok(Math.abs(s.skinBias.september / s.skinBias.annual) > 6, 'το εποχικό είναι πολλαπλάσιο του ετήσιου');
});

// ───────────────────────────────────────────────────────────────────────────────
// §2.19(γ) — κατώφλια
// ───────────────────────────────────────────────────────────────────────────────

test('§2.19(γ): 26 °C τουλάχιστον 65,5 ημ./έτος · 28 °C 13,1 · κορυφή 43 ημέρες το 2024', () => {
  assert.ok(close(s.thresholdsHead.t26.meanDaysPerYear.value, 65.5), `26 ${s.thresholdsHead.t26.meanDaysPerYear.value}`);
  assert.ok(close(s.thresholdsHead.t26.meanDaysPerYearRecent.value, 69.1));
  assert.ok(close(s.thresholdsHead.t28.meanDaysPerYear.value, 13.111, 1e-3));
  assert.ok(close(s.thresholdsHead.t28.meanDaysPerYearRecent.value, 15.1));
  assert.equal(s.thresholdsHead.t28.maxDays, 43);
  assert.deepEqual([...s.thresholdsHead.t28.maxDaysYears], [2024]);
  assert.equal(s.thresholdsHead.t26.nYears, 18, 'πλήρη έτη 2008–2025· το 2026 μένει έξω');
});

test('§2.19(γ): 30 °C ΠΟΤΕ πριν το 2021 — 2021 / 2023 / 2024, μέγιστο 30,59', () => {
  assert.deepEqual([...s.thresholdsHead.t30.yearsExceeded], [2021, 2023, 2024]);
  assert.ok(close(s.thresholdsHead.t30.maxSst.value, 30.59));
  assert.equal(s.thresholdsHead.t30.maxSst.product, 'l4');
  // Το κελί με το ΙΔΙΟ προϊόν δεν φτάνει ποτέ: 8,9 ημέρες ≥ 28 και μέγιστο 29,71.
  assert.deepEqual([...s.thresholdsCell.t30.yearsExceeded], []);
  assert.ok(close(s.thresholdsCell.t28.meanDaysPerYear.value, 8.889, 1e-3));
  assert.ok(close(s.thresholdsCell.t30.maxSst.value, 29.7118));
});

test('§2.19(γ): η διασταύρωση με REP 5 km — 39+ έτη, τους περνά 2021 (30,12) και 2024 (30,19)', () => {
  const rc = s.thresholdsRepCheck;
  assert.equal(rc.yearFirst, 1982);
  assert.equal(rc.yearLast, 2025);
  assert.deepEqual(rc.yearsOver30.map((y) => y.year), [2021, 2024]);
  assert.ok(close(rc.yearsOver30[0].maxSst.value, 30.12));
  assert.ok(close(rc.yearsOver30[1].maxSst.value, 30.19));
  // ΟΧΙ «μέτρηση»: το REP είναι επανεπεξεργασμένη ΑΝΑΛΥΣΗ.
  assert.equal(rc.maxSstEver.kind, 'analysis');
  assert.equal(rc.maxSstEver.product, 'rep');
});

// ───────────────────────────────────────────────────────────────────────────────
// §2.19(δ) + §2.5 #4 — οι τάσεις. ΟΧΙ «ανεξάρτητη επικύρωση».
// ───────────────────────────────────────────────────────────────────────────────

test('§2.5 #4: δορυφόρος +0,41 … +0,45 έναντι +0,492 του μοντέλου, με CI που ΕΠΙΚΑΛΥΠΤΟΝΤΑΙ', () => {
  assert.ok(close(s.trends.modelR04c07.slopeDec, 0.4921));
  assert.ok(close(s.trends.repNearest39.slopeDec, 0.4176), 'το +0,418 του §2.19(δ)');
  assert.ok(close(s.trends.repNearest44.slopeDec, 0.4099), 'κάτω άκρο: κοντινότερο REP pixel, 44 έτη');
  assert.ok(close(s.trends.repFootprint39.slopeDec, 0.4483), 'πάνω άκρο: μέσος 30 REP pixel του αποτυπώματος');
  assert.ok(close(s.satTrendRange.lo, 0.4099) && close(s.satTrendRange.hi, 0.4483));
  // Η επικάλυψη των CI είναι ΤΟ επιχείρημα — αν πάψει να ισχύει, η σελίδα πρέπει να ξαναγραφτεί.
  assert.ok(s.trends.repNearest39.ciHiDec > s.trends.modelR04c07.ciLoDec, 'τα CI πρέπει να επικαλύπτονται');
});

test('§2.5 #4: η διαφορά +0,074 περιγράφεται ΕΞΙΣΟΥ ΚΑΛΑ ως μετατόπιση στάθμης — και μηδενίζεται μετά το 2008', () => {
  assert.ok(close(s.trends.diffNearest39.slopeDec, 0.0744));
  // Με seam 2002 ή 2007 η κλίση της διαφοράς πέφτει και παύει να ξεχωρίζει από το μηδέν.
  const [y2002, y2007] = s.diffStepOrTrend;
  assert.equal(y2002.seam, 2002);
  assert.ok(close(y2002.slopeAfterStepDec, 0.0363) && close(y2007.slopeAfterStepDec, 0.0386));
  assert.ok(y2002.pSlope > 0.4 && y2007.pSlope > 0.4, 'p ≈ 0,42 και στα δύο seam');
  // Απέναντι στο L4 1 km μετά το 2008 η διαφορά είναι ΑΡΝΗΤΙΚΗ και μέσα στον θόρυβο.
  assert.ok(close(s.trends.diffL4After2008.slopeDec, -0.0189));
  assert.ok(s.trends.diffL4After2008.ciLoDec < 0 && s.trends.diffL4After2008.ciHiDec > 0);
});

test('§2.5 #4: ΟΧΙ ανεξάρτητη επικύρωση — η εξάρτηση είναι ΜΕΤΡΗΜΕΝΗ, όχι υποτεθειμένη', () => {
  const i = s.independence;
  assert.ok(close(i.cell.modelVsL3s, 0.8254) && close(i.cell.modelVsL4, 0.8209));
  assert.ok(close(i.median37.modelVsL3s, 0.8717) && close(i.median37.modelVsL4, 0.8741));
  assert.ok(close(i.cell.l3sVsL4, 0.9412) && close(i.median37.l3sVsL4, 0.9518));
  // Το ζεύγος L3S↔L4 είναι ΣΑΦΩΣ πιο δεμένο από το ζεύγος μοντέλο↔δορυφόρος: το μοντέλο κρατά
  // δική του ημερήσια διακύμανση — αλλά αυτό ΔΕΝ αποκλείει relaxation με μεγάλη σταθερά χρόνου.
  assert.ok(i.cell.l3sVsL4 > i.cell.modelVsL3s + 0.05);
  assert.ok(i.median37.l3sVsL4 > i.median37.modelVsL4 + 0.05);
});

test('§2.19(δ): η 18ετής τάση ΣΤΟΝ ΜΥΧΟ δεν κρίνεται — λέγεται η 44ετία, +0,37 °C/δεκαετία', () => {
  assert.ok(close(s.headTrends.uhr18.slopeDec, 0.4481));
  assert.ok(close(s.headTrends.uhr18.pAr1, 0.0022, 1e-4));
  assert.ok(close(s.headTrends.rep18.slopeDec, 0.3164));
  assert.ok(close(s.headTrends.rep18.pAr1, 0.0555, 1e-3), 'p = 0,056 — δεν περνά το κατώφλι');
  assert.ok(s.headTrends.rep18.ciLoDec < 0, 'το CI του REP περιλαμβάνει το μηδέν: διαφωνούν');
  // ΑΥΤΟΣ είναι ο αριθμός που λέγεται.
  assert.ok(close(s.headTrends.rep44.slopeDec, 0.3744));
  assert.ok(s.headTrends.rep44.ciLoDec > 0, 'η 44ετία, αντίθετα, ξεχωρίζει από το μηδέν');
  // Και το νερό ΒΟΡΕΙΑ του μοντέλου θερμαίνεται ΛΙΓΟΤΕΡΟ από το ίδιο το μοντέλο.
  assert.ok(close(s.trends.repNorthOfModel44.slopeDec, 0.3982));
  assert.ok(s.trends.repNorthOfModel44.slopeDec < s.trends.repBbox44.slopeDec);
});

// ───────────────────────────────────────────────────────────────────────────────
// §2.21 — πόσο διαφέρει ο μυχός από το κελί
// ───────────────────────────────────────────────────────────────────────────────

test('§2.21: ΤΟ ΝΟΥΜΕΡΟ — 0,86 °C (CI 0,78–0,96, RMSE 1,08) σε 1.511 ημέρες', () => {
  assert.ok(close(s.diffTotal.mad.value, 0.8644), `mad ${s.diffTotal.mad.value}`);
  assert.equal(s.diffTotal.n, 1511);
  assert.ok(close(s.diffTotal.madCiLo!, 0.7798) && close(s.diffTotal.madCiHi!, 0.9637));
  assert.ok(close(s.diffTotal.rmse, 1.0833));
  // ΠΑΡΑΤΗΡΗΣΗ, όχι μέτρηση — και το ΝΟΥΜΕΡΟ έρχεται από L3S, ποτέ από L4.
  assert.equal(s.diffTotal.mad.product, 'l3s');
});

test('§2.21: η σήμανση είναι ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ (+ ΜΟΝΤΕΛΟ) — και ΔΕΝ ισχύει για όλες τις σειρές', () => {
  // Δεξιά `model_cell` = μέσα μπαίνει το `thetao` του μοντέλου → η κάρτα ΠΡΕΠΕΙ να το λέει.
  assert.equal(s.diffTotal.involvesModel, true, 'ΣΥΝΟΛΟ: μυχός − thetao(r04c07)');
  assert.equal(s.diffMethod.involvesModel, true, 'ΜΕΘΟΔΟΥ: μπλέκει skin/bulk με σφάλμα μοντέλου (§2.21 #1)');
  assert.equal(s.diffTotalMonthBalanced.involvesModel, true);
  // Δεξιά `model_px` = δορυφορικό pixel 1 km μέσα στο κελί → καθαρή ΑΠΟΣΤΑΣΗ, κανένα μοντέλο.
  assert.equal(s.diffSpatial.involvesModel, false, 'ΧΩΡΙΚΟΣ: ίδιο προϊόν στα δύο σημεία');
  assert.equal(s.diffSpatialAdjusted.involvesModel, false);
  // Η μόνη πόρτα χωρικής αντίθεσης επιστρέφει τον ΜΟΝΟ πραγματικά model-free αριθμό.
  assert.equal(s.spatialContrast('l3s').value, s.diffSpatial.mad.value);
});

test('§2.21: ΧΩΡΙΚΟΣ 0,58 vs ΜΕΘΟΔΟΥ 0,72 — το μεγαλύτερο μισό ΔΕΝ είναι η απόσταση', () => {
  assert.ok(close(s.diffSpatial.mad.value, 0.576), `χωρικός ${s.diffSpatial.mad.value}`);
  assert.equal(s.diffSpatial.n, 1538);
  assert.ok(close(s.diffSpatial.madCiLo!, 0.5387) && close(s.diffSpatial.madCiHi!, 0.6163));
  assert.ok(close(s.diffMethod.mad.value, 0.7169), `μεθόδου ${s.diffMethod.mad.value}`);
  assert.ok(s.diffMethod.mad.value > s.diffSpatial.mad.value, 'ο όρος ΜΕΘΟΔΟΥ είναι ο μεγαλύτερος');
  // Ακραία ημερήσια χωρική διαφορά.
  assert.ok(close(s.diffSpatial.min, -2.64) && close(s.diffSpatial.max, 2.47));
  // Με `adjusted` ο χωρικός πέφτει στο 0,46: το εύρος 0,46–0,58 είναι η αβεβαιότητα μεθόδου.
  assert.ok(close(s.diffSpatialAdjusted.mad.value, 0.4584));
});

test('§2.21: τα τρία MAD ΔΕΝ αθροίζονται — η ταυτότητα κλείνει στους ΠΡΟΣΗΜΑΣΜΕΝΟΥΣ μέσους', () => {
  const d = s.decomposition;
  assert.ok(close(d.total, -0.3704) && close(d.spatial, 0.0626) && close(d.method, -0.433));
  assert.ok(Math.abs(d.residual) < 1e-3, `η ταυτότητα δεν κλείνει: ${d.residual}`);
  assert.equal(d.n, 1511);
  // Και η ρητή απόδειξη ότι τα MAD ΔΕΝ αθροίζονται: 0,58 + 0,72 = 1,30 > 0,86.
  const sumOfMads = s.diffSpatial.mad.value + s.diffMethod.mad.value;
  assert.ok(sumOfMads > s.diffTotal.mad.value + 0.4, `${sumOfMads} έναντι ${s.diffTotal.mad.value}`);
});

test('§2.21: εποχή — Δεκ −1,87 … Μάι +1,02· ισοσταθμισμένο 1,08 ⇒ το 0,86 είναι ΣΥΝΤΗΡΗΤΙΚΟ', () => {
  assert.equal(s.diffTotalByMonth.length, 12);
  assert.ok(close(s.diffTotalByMonth[11].mean, -1.8658), 'Δεκέμβριος');
  assert.ok(close(s.diffTotalByMonth[4].mean, 1.0195), 'Μάιος');
  assert.ok(close(s.diffTotalMonthBalanced.mad.value, 1.0821));
  assert.ok(s.diffTotalMonthBalanced.mad.value > s.diffTotal.mad.value,
    'το ισοσταθμισμένο πρέπει να είναι ΜΕΓΑΛΥΤΕΡΟ — αλλιώς το «συντηρητικό» παύει να ισχύει');
});

test('§2.21: decorrelation — r 0,87 στα 19,5 km, αλλά ΟΛΗ η λεκάνη πάνω από 0,894', () => {
  assert.ok(close(s.decorrelation.modelPx.rL3s, 0.8732));
  assert.ok(close(s.decorrelation.modelPx.distKm, 19.5051, 1e-3));
  assert.ok(close(s.decorrelation.buoyPx.rL3s, 0.8339));
  assert.ok(close(s.decorrelation.buoyPx.distKm, 41.1814, 1e-3));
  assert.equal(s.decorrelation.basin.nPixels, 118);
  assert.ok(close(s.decorrelation.basin.min, 0.8941));
  assert.ok(close(s.decorrelation.basin.median, 0.93535));
  // Έξω από τη λεκάνη, ΙΔΙΑ ζώνη απόστασης: πέφτει. Το «μέσα ή έξω» μετράει, όχι η κατεύθυνση.
  assert.ok(close(s.decorrelation.outsideBasin15to25.median, 0.8592));
  assert.ok(s.decorrelation.basin.median > s.decorrelation.outsideBasin15to25.median + 0.05);
  // r < 0,9 στα ~16 km (ζώνες 2 km)· το πρώτο μεμονωμένο pixel στα 11,7 km.
  assert.ok(close(s.diagnostics.rBinnedCross09Km, 15.9387, 5e-3));
  assert.ok(close(s.diagnostics.rFirstBelow09Km, 11.6633, 5e-3));
  // Ο θόρυβος ανάκτησης (0,118) είναι πολύ μικρός για να εξηγήσει την πτώση.
  assert.ok(close(s.diagnostics.l3sPixelNoise, 0.1176));
  // Στο L4 το r ΔΕΝ πέφτει ποτέ κάτω από 0,9 μέσα στο bbox → η μετρική είναι κενή, όχι μηδέν.
  assert.equal(s.diagnostics.rL4BinnedCross09Km, null);
});

test('§2.21: η σημαδούρα ΠΚΜ δεν υποκαθιστά τον μυχό — αξίζει ως in-situ αναφορά', () => {
  assert.ok(close(s.buoySkill.buoy.r, 0.8327));
  assert.equal(s.buoySkill.buoy.n, 832);
  assert.ok(close(s.buoySkill.buoy.rmseAnomPred, 0.7138));
  assert.ok(close(s.buoySkill.buoy.rmseNoSkill, 1.2899));
  assert.ok(close(s.buoySkill.modelCell.rmseAnomPred, 0.6758));
  // (α) Στα 41 km ΔΕΝ είναι καλύτερη από αυτό που ήδη έχουμε στα 19,5 km.
  assert.ok(s.buoySkill.buoy.rmseAnomPred > s.buoySkill.modelCell.rmseAnomPred,
    'αν η σημαδούρα γίνει καλύτερη από το κελί, η πρόταση (α) του §2.21 πρέπει να ξαναγραφτεί');
});

// ───────────────────────────────────────────────────────────────────────────────
// §2.20 — πρόβλεψη (ΣΕΛΙΔΑ ΜΕΘΟΔΟΥ ΜΟΝΟ)
// ───────────────────────────────────────────────────────────────────────────────

test('§2.20 Πίνακας Α: ο πήχης (truth = L4 ΑΝΑΛΥΣΗ) — 0,346 / 0,573 / 0,731 / 0,807', () => {
  assert.deepEqual(s.baselineTable.damped.map((x) => x.horizonD), [1, 3, 7, 14]);
  const mae = s.baselineTable.damped.map((x) => x.mae);
  assert.ok(close(mae[0], 0.346) && close(mae[1], 0.5725) && close(mae[2], 0.7306) && close(mae[3], 0.8067));
  assert.deepEqual(s.baselineTable.persistence.map((x) => x.mae), [0.3643, 0.6713, 1, 1.523]);
  assert.ok(close(s.baselineTable.climatology[0].mae, 0.8881));
  assert.equal(s.baselineTable.damped[0].n, 1393);
  assert.equal(s.baselineTable.damped[0].period, '2012-2025');
  assert.equal(s.baselineTable.truth, 'l4');
});

test('§2.20 Πίνακας Β: ridge 0,490 … και το ΔΑΠΕΔΟ 0,465 — και τα δύο σε ΑΛΛΗ μετρική από τον Α', () => {
  const ridge = s.forecastTable.ridge;
  assert.ok(close(ridge[0].mae, 0.4895) && close(ridge[1].mae, 0.6948));
  assert.ok(close(ridge[2].mae, 0.9177) && close(ridge[3].mae, 0.9902));
  assert.equal(ridge[0].yearsWon, 12);
  assert.equal(ridge[0].yearsTested, 14);
  assert.ok(close(ridge[0].medianGainPct!, 11.4466, 5e-3));
  assert.ok(close(s.forecastTable.nowcastFloor[0].mae, 0.4654), 'το δάπεδο 0,465');
  assert.equal(s.forecastTable.truth, 'l3s');
  assert.notEqual(s.baselineTable.truth, s.forecastTable.truth,
    'οι δύο πίνακες ΔΕΝ συγκρίνονται μεταξύ τους — διαφορετικό truth');
  assert.match(s.FORECAST_WARNING, /ΔΕΝ ΣΥΓΚΡΙΝΟΝΤΑΙ/);
});

test('§2.20: ΚΑΝΕΝΑ learned μοντέλο δεν βγαίνει από το shadow (23 §8.4, M-01)', () => {
  assert.equal(s.shadowModels.n, 4);
  assert.deepEqual([...s.shadowModels.names], ['ar_l4', 'hgb', 'hgb_l4tgt', 'ridge']);
  for (const g of s.shadowModels.gates) assert.match(g, /^shadow/);
  for (const r of s.forecastTable.ridge) assert.match(r.gateStatus, /^shadow/);
  // Το ίδιο και στη σειρά του ΜΟΝΤΕΛΟΥ (m2) — άλλος στόχος, ίδιος κανόνας.
  assert.ok(s.learnedOnModelSeries.length > 0);
  for (const r of s.learnedOnModelSeries) assert.match(r.gateStatus, /^shadow/, `${r.model} h=${r.horizonD}`);
});

test('§2.20 ablation: βγάλε το ΜΟΝΤΕΛΟ και το κέρδος πέφτει +11,45 % → +2,90 %', () => {
  assert.ok(close(s.ablationH1.full.medianGainPct, 11.4466, 5e-3));
  assert.ok(close(s.ablationH1.noModel.medianGainPct, 2.898, 5e-3));
  assert.equal(s.ablationH1.full.nFeatures, 25);
  assert.equal(s.ablationH1.noModel.nFeatures, 23);
  assert.ok(s.ablationH1.noModel.mae > s.ablationH1.full.mae);
});

test('§2.20: Ο ΜΥΧΟΣ ΕΙΝΑΙ ΔΥΣΚΟΛΟΤΕΡΟΣ — ορίζοντες 18/10/3 έναντι 30/18/5 του μοντέλου', () => {
  assert.equal(s.horizons.head.dampedSs10, 18);
  assert.equal(s.horizons.head.dampedSs10Ci, 10);
  assert.equal(s.horizons.head.persistence, 3);
  assert.equal(s.horizons.modelCell.dampedSs10, 30);
  assert.equal(s.horizons.modelCell.dampedSs10Ci, 18);
  assert.equal(s.horizons.modelCell.persistence, 5);
  // Κάθε ορίζοντας του μυχού είναι ΜΙΚΡΟΤΕΡΟΣ — αυτό είναι το εύρημα, όχι σύμπτωση.
  assert.ok(s.horizons.head.dampedSs10Ci < s.horizons.modelCell.dampedSs10Ci);
  assert.ok(s.horizons.head.persistence < s.horizons.modelCell.persistence);
  // Και τα MAE: ο μυχός χειρότερος σε κάθε ορίζοντα.
  for (const row of s.horizonMaeTable) {
    assert.ok(row.head > row.modelCell, `h=${row.horizonD}: ${row.head} vs ${row.modelCell}`);
  }
  assert.ok(close(s.horizonMaeTable[0].head, 0.298206, 1e-4));
  assert.ok(close(s.horizonMaeTable[0].modelCell, 0.182066, 1e-4));
});

test('§2.20: πόσα γεγονότα υπάρχουν καν για να μάθει κανείς — 3 ημέρες ≥ 30 °C σε 18 έτη', () => {
  const by = Object.fromEntries(s.eventLabels.map((e) => [e.scope, e]));
  assert.equal(by.mhw_onsets_head.count, 69);
  assert.equal(by.mhw_onsets_head.yearsWithGe3, 11);
  assert.equal(by.cold_intrusions_head.count, 67);
  assert.equal(by.cold_intrusions_head.yearsWithGe3, 13);
  assert.equal(by.exceed_30C_head.count, 3);
  assert.equal(by.exceed_30C_head.yearsWithGe3, 0);
});

// ───────────────────────────────────────────────────────────────────────────────
// Schema lock — μετονομασία στήλης πέφτει ΕΔΩ, όχι σε σελίδα
// ───────────────────────────────────────────────────────────────────────────────

/**
 * Οι ΑΚΡΙΒΕΙΣ κεφαλίδες κάθε CSV που αγγίζει το `sat.ts`. Ένα analysis script που μετονομάζει ή
 * αναδιατάσσει στήλη το σπάει εδώ — ακόμη κι όταν καμία τιμή δεν αλλάξει (η αστοχία που ένα τεστ
 * τιμών ΔΕΝ πιάνει).
 */
const HEADERS: readonly (readonly [string, readonly string[]])[] = [
  ['s1_sat_points.csv', ['product', 'grid', 'point', 'label', 'source_class', 'position_is_estimate', 'target_lat', 'target_lon', 'own_pixel_id', 'in_pixel_wet', 'own_mask', 'nearest_wet_pixel_id', 'nearest_wet_lat', 'nearest_wet_lon', 'nearest_wet_dist_m', 'dist_land_km', 'n_days_possible', 'n_obs', 'pct_days', 'first_obs', 'last_obs', 'note']],
  ['s1_sat_coverage.csv', ['product', 'scope', 'pixel_id', 'period_type', 'period', 'n_days_possible', 'n_obs', 'pct_days', 'longest_gap_days', 'mean_gap_days', 'mean_run_days', 'max_run_days', 'n_wet_pixels', 'north_wet_lat', 'north_bbox_lat']],
  ['s2_sat_trend.csv', ['series', 'kind', 'period', 'year_first', 'year_last', 'mean_all', 'note', 'n', 'slope_dec', 'se_dec', 'ci_lo_dec', 'ci_hi_dec', 'r1_resid', 'n_eff', 'p_ar1', 'r2', 'ts_slope_dec', 'ts_ci_lo_dec', 'ts_ci_hi_dec', 'kendall_tau', 'kendall_p']],
  ['s2_diff_step_or_trend.csv', ['series', 'model', 'kind', 'seam', 'n', 'r2', 'b_dec', 'se_b_dec', 'ci_b_lo_dec', 'ci_b_hi_dec', 't_b', 'p_b', 'step_c', 'se_c', 't_c', 'p_c']],
  ['s2_independence.csv', ['cell_id', 'cell', 'pair', 'n', 'r_anom', 'rmsd_anom', 'sd_x', 'sd_y']],
  ['s2_sat_vs_model.csv', ['product', 'product_name', 'sat_depth', 'model_depth', 'cell_id', 'cell', 'scope', 'key', 'n', 'bias', 'sd', 'rmse', 'mae', 'p05', 'p95', 'r', 'r_anom', 'rmse_anom', 'model_mean', 'sat_mean']],
  ['s2_seasonal_phase.csv', ['cells', 'sample', 'series', 'n', 'mean', 'amplitude_annual', 'peak_day_of_year', 'amplitude_semiannual', 'peak_lag_vs_model_days']],
  ['s3_representativeness.csv', ['pair', 'product', 'scope', 'n', 'mean', 'median', 'mad', 'rmse', 'sd', 'p5', 'p95', 'min', 'max', 'mad_ci_lo', 'mad_ci_hi']],
  ['s3_decorrelation.csv', ['lat', 'lon', 'dist_km', 'n_l3s', 'r_l3s', 'r_l3s_local', 'n_l4', 'r_l4', 'r_l4_local', 'point']],
  ['s3_skill.csv', ['product', 'day_set', 'predictor', 'dist_km', 'n', 'r', 'r2', 'slope', 'rmse_anom_pred', 'rmse_no_skill', 'skill_vs_climatology', 'rmse_raw_1to1']],
  ['s3_diagnostics.csv', ['metric', 'value']],
  ['s22_product_dependence.csv', ['pair', 'n_common_days', 'r_raw', 'r_anomaly', 'rmsd_c', 'bias_c']],
  ['s4_mychos_climatology.csv', ['series', 'source', 'period', 'mean', 'min', 'max', 'range', 'doy_max', 'date_max', 'doy_min', 'date_min', 'range_smooth31', 'doy_max_smooth31', 'date_max_smooth31', 'doy_min_smooth31', 'date_min_smooth31', 'n_min', 'n_max']],
  ['s4_mychos_cycle_contrast.csv', ['pair', 'shift_days_b_vs_a', 'corr_at_shift', 'diff_mean', 'diff_min', 'diff_min_doy', 'diff_min_date', 'diff_max', 'diff_max_doy', 'diff_max_date', 'swing']],
  ['s4_mychos_coverage.csv', ['group', 'n_px', 'month', 'l3s_valid_frac', 'l4_err_mean', 'l4_sst_mean', 'n_days']],
  ['s4_mychos_thresholds.csv', ['series', 'year', 'threshold_c', 'l4_days', 'l4_n_days', 'l4_frac', 'l4_max', 'l3s_valid_days', 'l3s_days_of_valid', 'l3s_frac_of_valid', 'l4_frac_on_l3s_days', 'l3s_max']],
  ['s4_mychos_thresholds_rep_check.csv', ['donor', 'px', 'year', 'n_days', 'max_sst', 'days_ge_26', 'days_ge_28', 'days_ge_30']],
  ['s4_mychos_trends.csv', ['series', 'product', 'year_first', 'year_last', 'mean_all', 'n', 'slope_dec', 'se_dec', 'ci_lo_dec', 'ci_hi_dec', 'r1_resid', 'n_eff', 'p_ar1', 'r2', 'ts_slope_dec', 'ts_ci_lo_dec', 'ts_ci_hi_dec', 'kendall_tau', 'kendall_p']],
  ['s4_mychos_pixels.csv', ['key', 'value']],
  ['s4_mychos_l3s_check.csv', ['month', 'n_head_l3s', 'n_both_l3s', 'l4_minus_l3s_head', 'l4_minus_l3s_cell', 'l4_minus_l3s_head_sd', 'contrast_l4', 'contrast_l3s', 'contrast_l4_all_days']],
  ['f1_baselines.csv', ['target_pixel', 'history_product', 'scored_on', 'truth', 'horizon_d', 'period_type', 'period', 'model', 'n', 'months_used', 'mae', 'rmse', 'bias', 'crps', 'coverage90', 'ss_mae', 'ss_rmse']],
  ['f2_forecast_skill.csv', ['horizon_d', 'model', 'kind', 'tier', 'n', 'years', 'mae', 'mae_month_equal', 'rmse', 'bias', 'mae_worst_year', 'skill_vs_anom_pers_l3s', 'skill_vs_best_baseline', 'best_baseline', 'best_baseline_t1_mae', 'best_baseline_t2_mae', 'years_won', 'years_tested', 'median_gain_pct', 'gain_ci_lo_pct', 'gain_ci_hi_pct', 'sign_test_p', 'median_gain_pct_month_equal', 'median_gain_pre2022', 'median_gain_post2022', 'mae_gain_c', 'gate_status']],
  ['f2_ablation.csv', ['feature_set', 'horizon_d', 'model', 'kind', 'tier', 'n', 'years', 'mae', 'mae_month_equal', 'rmse', 'bias', 'mae_worst_year', 'skill_vs_anom_pers_l3s', 'skill_vs_best_baseline', 'best_baseline', 'best_baseline_t1_mae', 'best_baseline_t2_mae', 'years_won', 'years_tested', 'median_gain_pct', 'gain_ci_lo_pct', 'gain_ci_hi_pct', 'sign_test_p', 'median_gain_pct_month_equal', 'median_gain_pre2022', 'median_gain_post2022', 'mae_gain_c', 'gate_status', 'n_features']],
  ['f3_predictability.csv', ['metric', 'scope', 'baseline', 'product', 'horizon_d', 'value', 'ci_lo', 'ci_hi', 'n', 'n_eff', 'source_class', 'note']],
  ['m2_learned_skill.csv', ['horizon_d', 'model', 'kind', 'n', 'years', 'mae', 'rmse', 'bias', 'mae_worst_year', 'skill_vs_persistence', 'skill_vs_best_baseline', 'best_baseline', 'years_won', 'years_tested', 'median_gain_pct', 'gain_ci_lo_pct', 'gain_ci_hi_pct', 'sign_test_p', 'mae_gain_c', 'gate_status']],
];

test('schema lock: κάθε CSV έχει ΑΚΡΙΒΩΣ τις στήλες που περιμένει το sat.ts', () => {
  for (const [file, cols] of HEADERS) {
    assert.deepEqual(s.csvHeader(file), cols, `άλλαξε το σχήμα του ${file}`);
  }
  // Κανένα CSV του module χωρίς κλειδωμένη κεφαλίδα, και κανένα κλείδωμα σε άχρηστο αρχείο.
  assert.deepEqual([...s.FILES].sort(), HEADERS.map(([f]) => f).sort());
});

test('ΠΑΓΙΔΑ γ: το threshold_c γράφεται «26.0000» — η σύγκριση είναι αριθμητική, ποτέ κειμένου', () => {
  const raw = readPattern('s4_mychos_thresholds.csv');
  assert.ok(raw.some((r) => r.threshold_c === '26.0000'),
    'αν το script αρχίσει να γράφει «26», ο κώδικας παραμένει σωστός — αλλά αυτό το test τεκμηριώνει γιατί');
  assert.equal(raw.filter((r) => r.threshold_c === '26').length, 0);
});

test('σπάει δυνατά και λέει ΠΟΙΟ CSV: αρχείο, γραμμή ή στήλη που λείπει', () => {
  assert.throws(() => s.csvHeader('s9_δεν_υπάρχει.csv'), /λείπει το/);
  // Το `one()` του patternsCsv είναι ο μηχανισμός: 0 ή >1 γραμμές → σφάλμα με το «τι» μέσα.
  assert.throws(() => s.spatialContrast('l4'), /l4|L4/);
  assert.equal(s.sourceFiles.length, s.FILES.length);
  for (const f of s.sourceFiles) {
    assert.ok(s.FILES.includes(f.file), `το ${f.file} δεν διαβάζεται από το module`);
    assert.match(f.section, /^2\.(5|19|20|21)$/);
    assert.ok(f.script.startsWith('tools/'), f.script);
  }
});

test('η προέλευση ταξιδεύει με ΚΑΘΕ τιμή — καμία δεν φτάνει σε σελίδα ανώνυμη', () => {
  const values = [
    s.cycleHead.range, s.cycleCell.mean, s.thresholdsHead.t26.meanDaysPerYear,
    s.thresholdsHead.t30.maxSst, s.thresholdsRepCheck.maxSstEver,
    s.diffTotal.mad, s.diffSpatial.mad, s.diffMethod.mad, s.spatialContrast('l3s'),
  ];
  for (const v of values) {
    assert.ok(v.from.endsWith('.csv') || v.from.includes('.csv:'), `κενή προέλευση: ${v.from}`);
    assert.ok(['l3s', 'l4', 'rep'].includes(v.product));
    assert.equal(v.kind, v.product === 'l3s' ? 'observation' : 'analysis');
  }
  // Οι υποχρεωτικές προτάσεις του §5.6 υπάρχουν και γράφονται ΑΥΤΟΥΣΙΕΣ.
  // 2026-09-13: ήταν /πάνω δέκατο του χιλιοστού/ — 100 µm, λάθος κατά 10× (PUBLIC-CLAIM-AUDIT γρ. 63).
  // Ο κανόνας γίνεται ΑΥΣΤΗΡΟΤΕΡΟΣ: το μέγεθος του `24` §5.6 (~10 µm) ΚΑΙ καμία επιστροφή στο «δέκατο».
  assert.match(s.SKIN_SENTENCE, /τα πρώτα ~10 μικρόμετρα \(εκατοστό του χιλιοστού\)/);
  assert.doesNotMatch(s.SKIN_SENTENCE, /δέκατο του χιλιοστού/);
  assert.match(s.COVERAGE_SENTENCE, /υπολογισμένη, όχι μετρημένη/);
  // Η άδεια Copernicus απαιτεί αναφορά — τα τρία product IDs είναι εδώ, όχι στη σελίδα.
  assert.equal(s.PRODUCTS.datasets.length, 3);
  assert.match(s.PRODUCTS.attribution, /Copernicus Marine Service/);
  // D-61: το /open-data λέει ότι οι διάδοχοι δίνουν τις ίδιες τιμές σε όλη την περίοδο του πίνακα.
  const sw = JSON.parse(readFileSync(join(process.cwd(), '..', 'data/derived/research/sst_product_switch.json'), 'utf8'));
  assert.equal(sw.retired, s.PRODUCTS.current.retired);
  assert.equal(sw.l3s.new.dataset_id, s.PRODUCTS.current.id);
  for (const k of ['l3s', 'l4']) {
    assert.ok(s.PRODUCTS.datasets.some((d) => d.id === sw[k].old.dataset_id), `${k}: το παλιό id λείπει από τον πίνακα`);
    assert.ok(sw[k].days_with_any_difference.every((d: string) => d > s.SPAN.uhr.last), `${k}: διαφορά μέσα στην περίοδο του πίνακα`);
  }
});
