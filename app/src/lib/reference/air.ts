/**
 * Τα δεδομένα του σταθμού PM10 του ΟΛΘ στη σελίδα `/weather` — από τα `data/derived/patterns/a6_*.csv`, στο build.
 *
 * ΤΙ ΕΙΝΑΙ (docs/24 §2.10): ημερήσιο PM10/PM2.5 από τον **ιδιόκτητο σταθμό του ΟΛΘ ΑΕ στην Πύλη
 * 10Α** — ίδιος φορέας, ίδια προκυμαία με τις εργαστηριακές μετρήσεις νερού του `/history`. Είναι
 * **ΜΕΤΡΗΣΗ**, και η πυκνότερη που έχει το έργο: 3.255 ημέρες αέρα έναντι 21 ημερών νερού.
 *
 * ΤΙ ΔΕΝ ΕΙΝΑΙ: **δεν είναι νερό**, δεν είναι σημείο του εθνικού δικτύου, δεν είναι δήλωση
 * συμμόρφωσης. Καμία σύγκριση με «όριο», καμία τάση 2014→2024 (δύο αλλαγές οργάνου χωρίς δηλωμένη
 * ισοδυναμία), καμία συμμετοχή σε δείκτη κόλπου ή alert.
 *
 * ΤΡΕΙΣ ΚΑΝΟΝΕΣ ΠΟΥ ΤΗΡΟΥΝΤΑΙ ΕΔΩ:
 *  - `SERVICE` = όργανο εκτός λειτουργίας, **ΟΧΙ μηδέν** — η ημέρα λείπει, δεν μηδενίζεται.
 *  - Έτος μη συγκρίσιμο (κάλυψη < 90 % ή μεικτή μέθοδος) σημαίνεται, ποτέ δεν κρύβεται και ποτέ
 *    δεν μπαίνει σε σύγκριση.
 *  - Όπου ο ανιχνευτής σκόνης **δεν ορίζεται** (2014, 2016 — παράγωγο PM2.5), η τιμή είναι `null`
 *    και γράφεται «δεν ορίζεται». Ποτέ 0.
 */
import { readPattern, reqNum, numOf, str, bool, median, type Row } from './patternsCsv.ts';

/** Ο σταθμός. Το `site` έρχεται από το CSV — δεν γράφεται εδώ (docs/24 §2.10, FINDINGS_a6 Ε1). */
export const STATION = {
  operator: 'ΟΛΘ Α.Ε.',
  label: 'Λιμάνι Θεσσαλονίκης, Πύλη 10Α',
  id: 'olth-pm-gate10a',
  /** Η πηγή δεν δίνει συντεταγμένες πουθενά και δεν εφευρίσκονται (docs/80 §6.3). */
  hasCoords: false,
} as const;

export const THRESHOLD = 50;

// ---------- §2.10 Ημέρες με PM10 > 50 µg/m³ ----------

export interface YearRow {
  year: number;
  daysWithValue: number;
  capturePct: number;
  exceedances: number;
  /** Ο δεύτερος ορισμός (μόνο ημέρες `Valid=yes`) — ταυτόσημος σε κάθε έτος, και το λέμε. */
  exceedancesValidOnly: number;
  /** null όπου ο ανιχνευτής σκόνης δεν ορίζεται. */
  dustDays: number | null;
  minusDust: number | null;
  dustAvailable: boolean;
  pm10Mean: number;
  pm10P95: number;
  pm10Max: number;
  eras: string;
  referenceMethod: boolean;
  comparable: boolean;
  /** Ημέρες που το όργανο ήταν εκτός λειτουργίας (`SERVICE`) — από το a6_coverage.csv. */
  serviceDays: number;
  suspectDays: number;
  /** qc=suspect ΚΑΙ έξω από κάθε άθροισμα (flag σε BAD_FLAGS του a6 — ο διπλότυπος μήνας). */
  suspectDaysExcluded: number;
  /** qc=suspect (Valid=no) που ΜΕΤΡΙΟΥΝΤΑΙ επίτηδες — ίδιος ορισμός σε όλα τα έτη (docs/24 §2.10). */
  suspectDaysCounted: number;
  /** Η κάλυψη ΧΩΡΙΣ τις μετρημένες Valid=no ημέρες — πού θα έπεφτε το έτος αν εξαιρούνταν. */
  captureExclValidNo: number;
  methodHomogeneous: boolean;
  site: string;
}

const covRows = readPattern('a6_coverage.csv');
const cov = (year: number): Row => {
  const hit = covRows.filter((r) => reqNum(r, 'year') === year);
  if (hit.length !== 1) throw new Error(`a6_coverage.csv: ${hit.length} γραμμές για το έτος ${year}`);
  return hit[0];
};

export const years: YearRow[] = readPattern('a6_exceedances.csv')
  .map((r) => {
    const y = reqNum(r, 'year');
    const c = cov(y);
    return {
      year: y,
      daysWithValue: reqNum(r, 'days_with_value'),
      capturePct: reqNum(r, 'capture_pct'),
      exceedances: reqNum(r, 'days_pm10_gt50'),
      exceedancesValidOnly: reqNum(r, 'exceedances_valid_only'),
      dustDays: numOf(r, 'dust_flagged_days_among_them'),
      minusDust: numOf(r, 'exceedances_minus_dust_days'),
      dustAvailable: bool(r, 'dust_detection_available'),
      pm10Mean: reqNum(r, 'pm10_mean'),
      pm10P95: reqNum(r, 'pm10_p95'),
      pm10Max: reqNum(r, 'pm10_max'),
      eras: str(r, 'eras'),
      referenceMethod: bool(r, 'reference_method'),
      comparable: bool(r, 'comparable'),
      serviceDays: reqNum(c, 'service_days'),
      suspectDays: reqNum(c, 'suspect_days'),
      suspectDaysExcluded: reqNum(c, 'suspect_days_excluded'),
      suspectDaysCounted: reqNum(c, 'suspect_days_counted'),
      captureExclValidNo: reqNum(c, 'capture_pm10_pct_excluding_valid_no'),
      methodHomogeneous: bool(c, 'method_homogeneous'),
      site: str(r, 'site'),
    };
  })
  .sort((a, b) => a.year - b.year);

export const comparableYears = years.filter((y) => y.comparable);

/** Οι δύο ορισμοί υπέρβασης δίνουν τον ίδιο αριθμό σε ΚΑΘΕ έτος — ελέγχεται, δεν δηλώνεται. */
export const validOnlyIdentical = years.every((y) => y.exceedances === y.exceedancesValidOnly);

/** Το σύνολο των ημερών `SERVICE`: η απόδειξη ότι το «SERVICE» δεν έγινε ποτέ μηδέν. */
export const serviceDaysTotal = years.reduce((a, y) => a + y.serviceDays, 0);

/** Τα δύο είδη qc=suspect, χωριστά — δεν αθροίζονται σε ένα «77 έξω από κάθε άθροισμα» (N-01). */
export const suspectDaysExcludedTotal = years.reduce((a, y) => a + y.suspectDaysExcluded, 0);
export const suspectDaysCountedTotal = years.reduce((a, y) => a + y.suspectDaysCounted, 0);
if (years.some((y) => y.suspectDaysExcluded + y.suspectDaysCounted !== y.suspectDays)) {
  throw new Error('a6_coverage.csv: suspect_days ≠ suspect_days_excluded + suspect_days_counted σε κάποιο έτος');
}
/**
 * Το έτος που περνά το 90 % ΜΟΝΟ χάρη στις μετρημένες Valid=no ημέρες — λέγεται ρητά στη σελίδα.
 * `null` αν δεν υπάρχει τέτοιο έτος· ποτέ σιωπηλά «κανένα».
 */
export const marginalYear: YearRow | null =
  years.find((y) => y.comparable && y.capturePct >= 90 && y.captureExclValidNo < 90) ?? null;

/** Πόσες ημέρες με τιμή έχει όλο το αρχείο — το «3.255» του docs/24 §3.11, μετρημένο. */
export const daysWithValueTotal = years.reduce((a, y) => a + y.daysWithValue, 0);

export const span = {
  first: Math.min(...years.map((y) => y.year)),
  last: Math.max(...years.map((y) => y.year)),
  /** Το 2015 λείπει εντελώς από την πηγή — ούτε xlsx ούτε PDF (FINDINGS_a6 Ε3). */
  missing: Array.from({ length: Math.max(...years.map((y) => y.year)) - Math.min(...years.map((y) => y.year)) + 1 },
    (_, i) => Math.min(...years.map((y) => y.year)) + i).filter((y) => !years.some((x) => x.year === y)),
};

// ---------- §2.10 missing-data rule: το PM2.5 δύο ετών είναι παράγωγο ----------

export interface Pm25Row { year: number; n: number; r2: number; ratioMedian: number; ratioSd: number; derived: boolean }

export const pm25: Pm25Row[] = readPattern('a6_pm25_independence.csv').map((r) => ({
  year: reqNum(r, 'year'),
  n: reqNum(r, 'n'),
  r2: reqNum(r, 'r2'),
  ratioMedian: reqNum(r, 'ratio_median'),
  ratioSd: reqNum(r, 'ratio_sd'),
  derived: str(r, 'verdict') === 'derived_from_pm10',
})).sort((a, b) => a.year - b.year);

export const pm25Derived = pm25.filter((p) => p.derived);
export const pm25Independent = pm25.filter((p) => !p.derived);

// ---------- §2.15 Ανιχνευτής επεισοδίων σαχάρειας σκόνης ----------

const dustRows = readPattern('a6_dust_events.csv');
const dustPm10 = dustRows.map((r) => reqNum(r, 'pm10'));
const dustRatio = dustRows.map((r) => reqNum(r, 'ratio'));
const avg = (xs: number[]) => xs.reduce((a, b) => a + b, 0) / xs.length;

export const MONTHS_EL = ['Ιαν', 'Φεβ', 'Μάρ', 'Απρ', 'Μάι', 'Ιούν', 'Ιούλ', 'Αύγ', 'Σεπ', 'Οκτ', 'Νοέ', 'Δεκ'];

export const dust = {
  n: dustRows.length,
  first: dustRows.map((r) => str(r, 'date')).sort()[0],
  last: dustRows.map((r) => str(r, 'date')).sort()[dustRows.length - 1],
  pm10Mean: avg(dustPm10),
  ratioMean: avg(dustRatio),
  ratioMedian: median(dustRatio),
  /** Πόσα επεισόδια ανά μήνα — η εποχικότητα είναι το ΜΟΝΟ επιχείρημα ότι ο ανιχνευτής πιάνει σκόνη. */
  byMonth: MONTHS_EL.map((_, i) => dustRows.filter((r) => Number(str(r, 'date').slice(5, 7)) === i + 1).length),
  /** Ανά εποχή μεθόδου: τα κατώφλια υπολογίζονται ΜΕΣΑ σε κάθε εποχή, όχι στο σύνολο. */
  byEra: Array.from(new Set(dustRows.map((r) => str(r, 'era'))))
    .map((era) => ({ era, n: dustRows.filter((r) => str(r, 'era') === era).length }))
    .sort((a, b) => b.n - a.n),
};

export const dustPeakMonths = dust.byMonth
  .map((n, i) => ({ month: i + 1, n }))
  .sort((a, b) => b.n - a.n)
  .slice(0, 3);

// ---------- Πώς το ελέγχει κανείς μόνος του ----------

export const VENV = 'tools/copernicus/.venv/bin/python';

export interface Provenance { csv: string; script: string; what: string }

export const provenance: Provenance[] = [
  { csv: 'a6_exceedances.csv', script: 'a6_air.py', what: 'ημέρες > 50 ανά έτος, ημέρες σκόνης, μέθοδος, συγκρισιμότητα' },
  { csv: 'a6_coverage.csv', script: 'a6_air.py', what: 'κάλυψη ανά έτος, ημέρες SERVICE, ημέρες qc=suspect' },
  { csv: 'a6_pm25_independence.csv', script: 'a6_air.py', what: 'ποια έτη έχουν PM2.5 παράγωγο του PM10' },
  { csv: 'a6_dust_events.csv', script: 'a6_air.py', what: 'οι ημέρες συμβατές με μεταφορά σκόνης, με τον λόγο τους' },
  { csv: 'a6_dust_chl_lag.csv', script: 'a6_air.py', what: 'η δοκιμή σκόνη → χλωροφύλλη που ΔΕΝ τεκμηριώθηκε' },
  { csv: 'a6_olth_pm.csv', script: 'a6_air.py', what: 'η δεύτερη δοκιμή, n = 13 κοινές ημέρες — χωρίς ισχύ' },
];
