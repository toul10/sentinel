/**
 * Τα τεκμήρια της σελίδας `/method` — διαβασμένα από τα `data/derived/patterns/a4_*.csv` και
 * `a7_*.csv` στο build.
 *
 * ΓΙΑΤΙ ΥΠΑΡΧΕΙ: το `/method` είναι η σελίδα που κάνει το έργο **ελέγξιμο**. Κάθε αριθμός της
 * πρέπει να είναι ο ίδιος αριθμός που θα βρει κάποιος που ανοίγει το CSV — άρα κανένας δεν
 * γράφεται με το χέρι εδώ ή στη σελίδα. Όπου το `docs/24` δίνει «median 37 κελιών», η διάμεσος
 * **υπολογίζεται** από τις 37 γραμμές, δεν αντιγράφεται.
 *
 * ΟΡΟΛΟΓΙΑ ΠΟΥ ΔΕΝ ΑΛΛΑΖΕΙ (docs/24 §1.3 N7): η μετρική λέγεται **«ημέρες MHW (Hobday)»**. Η λέξη
 * «καύσωνας» δεν χρησιμοποιείται — 32,7 % των γεγονότων ξεκινούν Νοέ–Μάρ με διάμεση κορυφή 14,3 °C
 * και «καύσωνας» σε νερό 14 °C δεν επιβιώνει σε καμία σελίδα. Η ίδια η σελίδα το δείχνει.
 *
 * ΤΟ ΚΕΛΙ ΕΙΝΑΙ ΠΑΝΤΑ ΟΝΟΜΑΣΜΕΝΟ (docs/24 §2.5.2): `inner_nearest` = r04c07, το κοντινότερο υγρό
 * κελί, 19,5 km ΝΔ της Νέας Παραλίας. Ποτέ «η θάλασσα του Θερμαϊκού» σκέτο.
 */
import { readPattern, reqNum, str, bool, one, median, type Row } from './patternsCsv.ts';

/** Το κελί όλων των αριθμών αυτής της σελίδας. Γράφεται δίπλα σε κάθε πίνακα. */
export const CELL = { id: 'r04c07', name: 'inner_nearest', distanceKm: 19.5, depthM: 1.0182366 } as const;

/** Το τελευταίο έτος που μπαίνει σε πίνακα· το 2026 είναι μερικό (docs/24 §2.3 missing-data rule). */
export const LAST_YEAR = 2025;
/** Το 2025 φέρει † — πιθανό interim/NRT τμήμα (docs/24 §1.3 N13). */
export const INTERIM_YEAR = 2025;

const isGridCell = (r: Row) => !str(r, 'cell_id').includes('-');

// ---------- §2.5 Τάση θέρμανσης ----------

const trendRows = readPattern('a7_trends_cells.csv');

export interface Trend {
  cellId: string; yearFirst: number; yearLast: number; n: number;
  slope: number; se: number; ciLo: number; ciHi: number;
  r1: number; nEff: number; p: number;
  tsSlope: number; tsCiLo: number; tsCiHi: number; tau: number;
}

/** OLS σε ετήσιους μέσους, CI διορθωμένο για lag-1 autocorrelation (Weatherhead 1998). */
export const trend: Trend = ((r: Row) => ({
  cellId: str(r, 'cell_id'),
  yearFirst: reqNum(r, 'year_first'), yearLast: reqNum(r, 'year_last'), n: reqNum(r, 'n'),
  slope: reqNum(r, 'slope_dec'), se: reqNum(r, 'se_dec'),
  ciLo: reqNum(r, 'ci_lo_dec'), ciHi: reqNum(r, 'ci_hi_dec'),
  r1: reqNum(r, 'r1_resid'), nEff: reqNum(r, 'n_eff'), p: reqNum(r, 'p_ar1'),
  tsSlope: reqNum(r, 'ts_slope_dec'), tsCiLo: reqNum(r, 'ts_ci_lo_dec'), tsCiHi: reqNum(r, 'ts_ci_hi_dec'),
  tau: reqNum(r, 'kendall_tau'),
}))(one(trendRows, (r) => str(r, 'var') === 'thetao' && str(r, 'cell_id') === CELL.id && str(r, 'season') === 'ANN',
  `τάση thetao ${CELL.id} ANN`));

/** Πόσα κελιά πλέγματος έχει η ανάλυση (τα «37» του docs/24) — μετρημένα, όχι γραμμένα. */
export const nCells = new Set(
  trendRows.filter((r) => str(r, 'var') === 'thetao' && str(r, 'season') === 'ANN' && isGridCell(r))
    .map((r) => str(r, 'cell_id')),
).size;

// ---------- §2.5 Άμυνα 1: «είναι το ράψιμο των δύο downloads;» ----------

const joinRows = readPattern('a7_join_check.csv').filter((r) => str(r, 'var') === 'thetao');
const joinCell = one(joinRows, (r) => str(r, 'cell_id') === CELL.id, `join check ${CELL.id}`);

export const join = {
  /** Το βήμα προϊόντος στο όριο 2018/2019, σε °C, και το t του. */
  step: reqNum(joinCell, 'step_2019'),
  stepSe: reqNum(joinCell, 'step_se'),
  stepT: reqNum(joinCell, 'step_t'),
  /** Τάση ΜΟΝΟ στο ιστορικό τμήμα, χωρίς το pilot download. */
  histOnly: reqNum(joinCell, 'trend_dec_1987_2018'),
  merged: reqNum(joinCell, 'trend_dec_1987_2025'),
  /** Οι διάμεσοι των κελιών — αυτό είναι το νούμερο που δίνει το docs/24 §2.5. */
  histOnlyMedian: median(joinRows.map((r) => reqNum(r, 'trend_dec_1987_2018'))),
  mergedMedian: median(joinRows.map((r) => reqNum(r, 'trend_dec_1987_2025'))),
  nCells: joinRows.length,
  /** Ο έλεγχος συνέχειας: ίδια υγρά κελιά, χωρίς κενά, χωρίς διπλές ημερομηνίες. */
  wetEqual: bool(joinCell, 'wet_sets_equal'),
  gaps: reqNum(joinCell, 'time_gaps'),
  dups: reqNum(joinCell, 'time_dups'),
};

// ---------- §2.5 Placebo seams ----------

export interface Seam {
  varName: string; year: number; real: boolean; nCells: number;
  stepMedian: number; absTMedian: number; nSignificant: number; floor: number;
}

/** Το ίδιο τεστ βήματος, σε 6 ΨΕΥΤΙΚΑ έτη ραψίματος + στο πραγματικό (2019). */
export const seams: Seam[] = readPattern('a7_placebo_seams.csv').map((r) => ({
  varName: str(r, 'var'),
  year: reqNum(r, 'seam_year'),
  real: bool(r, 'is_real_seam'),
  nCells: reqNum(r, 'n_cells'),
  stepMedian: reqNum(r, 'step_median'),
  absTMedian: reqNum(r, 'abs_t_median'),
  nSignificant: reqNum(r, 'n_cells_abs_t_gt2'),
  floor: reqNum(r, 'detection_floor_2se'),
}));

/** Το ταβάνι ευαισθησίας του τεστ ανά μεταβλητή: κάτω από αυτό, «δεν βρήκαμε βήμα» δεν λέει τίποτα. */
export function seamFloorRange(varName: string): { lo: number; hi: number } {
  const f = seams.filter((s) => s.varName === varName).map((s) => s.floor);
  return { lo: Math.min(...f), hi: Math.max(...f) };
}

// ---------- §2.5 Άμυνα 2: «είναι η πύκνωση του observing system;» ----------

export interface Half {
  cutYear: number; half: 'early' | 'late'; yearFirst: number; yearLast: number; n: number;
  slope: number; se: number; ciLo: number; ciHi: number;
}

export const splits: Half[] = readPattern('a7_trend_split.csv')
  .filter((r) => str(r, 'var') === 'thetao' && str(r, 'cell_id') === CELL.id)
  .map((r) => ({
    cutYear: reqNum(r, 'cut_year'),
    half: str(r, 'half') as 'early' | 'late',
    yearFirst: reqNum(r, 'year_first'), yearLast: reqNum(r, 'year_last'), n: reqNum(r, 'n'),
    slope: reqNum(r, 'slope_dec'), se: reqNum(r, 'se_dec'),
    ciLo: reqNum(r, 'ci_lo_dec'), ciHi: reqNum(r, 'ci_hi_dec'),
  }))
  .sort((a, b) => a.cutYear - b.cutYear || a.yearFirst - b.yearFirst);

// ---------- §2.5 Field dependence: γιατί τα 37 κελιά είναι ΕΝΑ δείγμα ----------

/**
 * `rMeanDet`/`nEffDet`: το ίδιο μέγεθος πάνω σε detrended σειρές — αφού αφαιρεθεί από κάθε κελί
 * η δική του γραμμική τάση (SCI-09, audit «scientist» 2026-09-07). Χωρίς αυτό, ο ενστάσιμος
 * ρωτάει «το r σας δεν είναι απλώς η κοινή τάση;» — και έχει δίκιο να ρωτάει.
 */
export interface FieldDep {
  varName: string; quantity: string; nCells: number; nYears: number;
  rMean: number; rMin: number; rMax: number; nEff: number; pc1: number;
  rMeanDet: number; nEffDet: number;
}

export const fieldDep: FieldDep[] = readPattern('a7_field_dependence.csv').map((r) => ({
  varName: str(r, 'var'),
  quantity: str(r, 'quantity'),
  nCells: reqNum(r, 'n_cells'), nYears: reqNum(r, 'n_years'),
  rMean: reqNum(r, 'r_mean'), rMin: reqNum(r, 'r_min'), rMax: reqNum(r, 'r_max'),
  nEff: reqNum(r, 'n_eff_bretherton'), pc1: reqNum(r, 'var_explained_pc1'),
  rMeanDet: reqNum(r, 'r_mean_detrended'), nEffDet: reqNum(r, 'n_eff_bretherton_detrended'),
}));

// ---------- §2.2 / §3.8 Οι δύο baselines ----------

const decompRows = readPattern('a7_clim_decomposition.csv').filter((r) => str(r, 'var') === 'thetao');
const mean = (xs: number[]) => xs.reduce((a, b) => a + b, 0) / xs.length;
const maxAbs = (xs: number[]) => Math.max(...xs.map(Math.abs));

/** Η ταυτοποίηση του `climatology.json` και η αποσύνθεση του +0,88 °C (docs/24 §2.2, §3.8). */
export const clim = {
  nMonths: decompRows.length,
  /** json − προϊόν 1993–2020: μηδέν σε κάθε μήνα. Αυτό ΕΙΝΑΙ η ταυτοποίηση. */
  jsonMinusProductMean: mean(decompRows.map((r) => reqNum(r, 'json_minus_product_1993_2020'))),
  jsonMinusProductMaxAbs: maxAbs(decompRows.map((r) => reqNum(r, 'json_minus_product_1993_2020'))),
  /** Πόσο πάνω από τη ζώνη είναι ο κόλπος σήμερα, και από τι αποτελείται. */
  total: mean(decompRows.map((r) => reqNum(r, 'total_now_minus_product'))),
  warming: mean(decompRows.map((r) => reqNum(r, 'warming_1993_2020_to_2019_2025'))),
  offset: mean(decompRows.map((r) => reqNum(r, 'product_offset_ours_minus_product'))),
};
export const climWarmingPct = (clim.warming / clim.total) * 100;

// ---------- §2.4 Ημέρες MHW (Hobday) — οι πέντε όροι ----------

export interface MhwYear {
  year: number; wmo: number; alt: number; detrended: number; interim: boolean;
}

/** Ένα έτος ανά γραμμή: βάση WMO 1991–2020, εναλλακτική βάση 1987–2016, και detrended. */
export const mhwYears: MhwYear[] = readPattern('a7_mhw_baseline_sensitivity.csv')
  .filter((r) => str(r, 'cell') === CELL.name && bool(r, 'complete_year') && reqNum(r, 'year') <= LAST_YEAR)
  .map((r) => ({
    year: reqNum(r, 'year'),
    wmo: reqNum(r, 'days_wmo'),
    alt: reqNum(r, 'days_alt'),
    detrended: reqNum(r, 'days_detrended'),
    interim: reqNum(r, 'year') === INTERIM_YEAR,
  }))
  .sort((a, b) => a.year - b.year);

/**
 * ΠΟΣΕΣ ΦΟΡΕΣ ΠΕΡΙΣΣΟΤΕΡΕΣ ΗΜΕΡΕΣ MHW ΔΙΝΕΙ Η ΣΤΑΘΕΡΗ ΒΑΣΗ 1991–2020 ΕΝΑΝΤΙ ΜΙΑΣ 7ΕΤΟΥΣ
 * IN-SAMPLE ΒΑΣΗΣ (`24` §2.55). Η σελίδα το έγραφε «4,5×» καρφωμένο.
 *
 * ΚΑΙ Ο ΑΡΙΘΜΟΣ ΕΚΡΥΒΕ ΜΕΘΟΔΟΛΟΓΙΑ: το CSV έχει **οκτώ** έτη (2019–2026) και με όλα βγαίνει
 * **4,9** — όχι 4,5. Το 2026 είναι **μισό έτος** (το προϊόν λήγει 31/8) και ένας ετήσιος λόγος
 * πάνω σε μισή χρονιά με ζεστό καλοκαίρι φουσκώνει τον αριθμητή. Το «4,5» ίσχυε σιωπηλά για
 * **2019–2025** — χωρίς αυτό να λέγεται πουθενά.
 *
 * Το φίλτρο εδώ ΔΕΝ είναι σταθερά: είναι τα **πλήρη έτη του ίδιου του έργου** (`mhwYears`, που
 * φιλτράρει ήδη με `complete_year`). Αν έρθει batch που ολοκληρώνει το 2026, ο αριθμός
 * ενημερώνεται μόνος του αντί να μείνει σιωπηλά λάθος. Και η περίοδος **γράφεται στην οθόνη**.
 */
export const mhwFixedVs7yr = (() => {
  const complete = new Set(mhwYears.map((y) => y.year));
  const rows = readPattern('a7_mhw_vs_7yr_baseline.csv').filter((r) => complete.has(reqNum(r, 'year')));
  if (rows.length === 0) throw new Error('a7_mhw_vs_7yr_baseline.csv: κανένα πλήρες έτος');
  const fixed = rows.reduce((a, r) => a + reqNum(r, 'days_30yr_1991_2020'), 0);
  const inSample = rows.reduce((a, r) => a + reqNum(r, 'days_7yr_insample'), 0);
  if (inSample === 0) throw new Error('a7_mhw_vs_7yr_baseline.csv: μηδέν ημέρες in-sample');
  // Η ΠΕΡΙΟΔΟΣ ΒΓΑΙΝΕΙ ΑΠΟ ΤΙΣ ΓΡΑΜΜΕΣ ΠΟΥ ΜΕΤΡΗΘΗΚΑΝ, όχι από το σύνολο των πλήρων ετών.
  // Η πρώτη μορφή έπαιρνε το `complete` (1987–2025) και τύπωνε «1987–2025» ενώ το CSV καλύπτει
  // μόνο 2019–2026 — σωστός λόγος, λάθος ετικέτα. Το έπιασε ο έλεγχος του `dist/`.
  const years = [...new Set(rows.map((r) => reqNum(r, 'year')))].sort((a, b) => a - b);
  return { ratio: fixed / inSample, yearFirst: years[0], yearLast: years[years.length - 1], rows: rows.length };
})();

/** Η μετατόπιση κατωφλιού μεταξύ των δύο βάσεων, σε °C (ίδια σε όλα τα έτη του κελιού). */
export const mhwThresholdShift = reqNum(
  one(readPattern('a7_mhw_baseline_sensitivity.csv'),
    (r) => str(r, 'cell') === CELL.name && reqNum(r, 'year') === 2024, 'mhw sensitivity 2024'),
  'thr_shift_alt_minus_wmo',
);

export const mhwYear = (y: number): MhwYear => {
  const hit = mhwYears.find((m) => m.year === y);
  if (!hit) throw new Error(`a7_mhw_baseline_sensitivity.csv: λείπει το έτος ${y} για ${CELL.name}`);
  return hit;
};

/** §2.4 πηγή αβεβαιότητας 3: το βήμα προϊόντος +0,07 °C → ±9 ημέρες στο 2024. */
const stepRow = one(readPattern('a7_mhw_step_attribution.csv'),
  (r) => str(r, 'cell') === CELL.name && reqNum(r, 'year') === 2024, 'mhw step attribution 2024');
export const mhwStep = {
  year: 2024,
  stepC: reqNum(stepRow, 'step_2019_C'),
  daysRaw: reqNum(stepRow, 'days_raw'),
  daysCorrected: reqNum(stepRow, 'days_step_corrected'),
  daysAttributable: reqNum(stepRow, 'days_attributable_to_step'),
  daysPer0p1C: reqNum(stepRow, 'days_per_0p1C_from_alt_baseline'),
};

/** §3.6 «μετρητής θέρμανσης, όχι μετρητής μεταβλητότητας»: η τάση εξαφανίζεται μετά από detrend. */
const daysTrendRows = readPattern('a7_mhw_days_trend.csv');
const daysTrendCell = one(daysTrendRows, (r) => str(r, 'cell_id') === CELL.id, `mhw days trend ${CELL.id}`);
export const mhwDaysTrend = {
  nCells: daysTrendRows.length,
  cellSlope: reqNum(daysTrendCell, 'ts_slope_dec'),
  cellCiLo: reqNum(daysTrendCell, 'ts_ci_lo_dec'),
  cellCiHi: reqNum(daysTrendCell, 'ts_ci_hi_dec'),
  cellTau: reqNum(daysTrendCell, 'kendall_tau'),
  cellP: reqNum(daysTrendCell, 'kendall_p'),
  cellDetrSlope: reqNum(daysTrendCell, 'detr_ts_slope_dec'),
  cellDetrCiLo: reqNum(daysTrendCell, 'detr_ts_ci_lo_dec'),
  cellDetrCiHi: reqNum(daysTrendCell, 'detr_ts_ci_hi_dec'),
  cellDetrP: reqNum(daysTrendCell, 'detr_kendall_p'),
  medianSlope: median(daysTrendRows.map((r) => reqNum(r, 'ts_slope_dec'))),
  medianDetrSlope: median(daysTrendRows.map((r) => reqNum(r, 'detr_ts_slope_dec'))),
  nSignificant: daysTrendRows.filter((r) => reqNum(r, 'kendall_p') < 0.05).length,
  nSignificantDetr: daysTrendRows.filter((r) => reqNum(r, 'detr_kendall_p') < 0.05).length,
};

/** §1.3 N7: γιατί η λέξη «καύσωνας» δεν χρησιμοποιείται. */
export interface ColdSeason {
  scope: string; nEvents: number; nColdStart: number; pctColdStart: number;
  medianPeakCold: number; medianPeakWarm: number; nBelow26: number;
}
export const coldSeason: ColdSeason[] = readPattern('a7_mhw_cold_season.csv').map((r) => ({
  scope: str(r, 'scope'),
  nEvents: reqNum(r, 'n_events'), nColdStart: reqNum(r, 'n_cold_start'),
  pctColdStart: reqNum(r, 'pct_cold_start'),
  medianPeakCold: reqNum(r, 'median_peak_thetao_cold'), medianPeakWarm: reqNum(r, 'median_peak_thetao_warm'),
  nBelow26: reqNum(r, 'n_peak_below_26C'),
}));

/** §1.3 N6: τα «48 γεγονότα» είναι 48 ΓΡΑΜΜΕΣ γεγονότων σε γειτονικά κελιά. */
const epi = one(readPattern('a7_mhw_distinct_episodes.csv'),
  (r) => reqNum(r, 'year') === 2024 && str(r, 'category_group') === 'cat III/IV', 'distinct episodes 2024 cat III/IV');
export const episodes2024 = {
  rows: reqNum(epi, 'n_event_rows'),
  cells: reqNum(epi, 'n_cells'),
  distinctStartEnd: reqNum(epi, 'n_distinct_start_end'),
  distinctStart: reqNum(epi, 'n_distinct_start'),
};

// ---------- §2.13 Persistence skill ----------

export interface Skill {
  varName: string; unit: string; horizon: number; rho1: number;
  maeClim: number; maePers: number; maeDamped: number;
  skillPers: number; skillAnom: number; skillDamped: number;
}

const persRows = readPattern('a4_persistence.csv').filter((r) => str(r, 'cell') === CELL.name);
export const persistence: Skill[] = persRows.map((r) => ({
  varName: str(r, 'var'), unit: str(r, 'unit'),
  horizon: reqNum(r, 'horizon_d'), rho1: reqNum(r, 'rho1'),
  maeClim: reqNum(r, 'mae_climatology'), maePers: reqNum(r, 'mae_persistence'),
  maeDamped: reqNum(r, 'mae_damped_anomaly'),
  skillPers: reqNum(r, 'skill_persistence'), skillAnom: reqNum(r, 'skill_anomaly_persistence'),
  skillDamped: reqNum(r, 'skill_damped'),
}));

export const horizons = Array.from(new Set(persistence.map((s) => s.horizon))).sort((a, b) => a - b);
export const persistenceVars = Array.from(new Set(persistence.map((s) => s.varName)));

export const skillOf = (varName: string, horizon: number): Skill => {
  const hit = persistence.find((s) => s.varName === varName && s.horizon === horizon);
  if (!hit) throw new Error(`a4_persistence.csv: λείπει ${varName} @ ${horizon} d για ${CELL.name}`);
  return hit;
};

/**
 * Ο τελευταίος ορίζοντας όπου το ωμό «αύριο = σήμερα» νικά ακόμη την κλιματολογία
 * (docs/24 §2.13 — στήλη `skill_persistence`). Υπολογισμένος, όχι γραμμένος.
 * Μεταβλητή που δεν νικά ποτέ επιστρέφει `null` → η σελίδα γράφει «κανένας».
 */
export function lastUsefulHorizon(varName: string): number | null {
  const s = persistence.filter((x) => x.varName === varName).sort((a, b) => a.horizon - b.horizon);
  let last: number | null = null;
  for (const x of s) {
    if (x.skillPers > 0) last = x.horizon; else break;
  }
  return last;
}

// ---------- §2.14 Το εβδομαδιαίο artefact της chl ----------

const acfRow = (varName: string) => one(readPattern('a4_acf.csv'),
  (r) => str(r, 'var') === varName && str(r, 'cell') === CELL.name && str(r, 'baseline') === 'harm',
  `acf ${varName} ${CELL.name} harm`);

/** ACF των residuals ως προς τον αρμονικό εποχικό κύκλο, lags 1–30. */
export function acf(varName: string): number[] {
  const r = acfRow(varName);
  return Array.from({ length: 30 }, (_, i) => reqNum(r, `acf_${i + 1}`));
}

export const acfChl = acf('chl');
export const acfThetao = acf('thetao');
/** Ο ρυθμός φθοράς της chl στη μία ημέρα — για να φανεί ότι η κορυφή του 7 δεν είναι «μνήμη». */
export const chlRho1 = reqNum(acfRow('chl'), 'rho1');

// ---------- Πώς το ελέγχει κανείς μόνος του ----------

/** Η εντολή που τρέχει κάθε script, από τη ρίζα του repo (docs/24 §2). */
export const VENV = 'tools/copernicus/.venv/bin/python';

export interface Provenance { csv: string; script: string; what: string }

/** Κάθε CSV αυτής της σελίδας, με το script που το παράγει. Ο πίνακας «ελέγξτε το μόνοι σας». */
export const provenance: Provenance[] = [
  { csv: 'a7_trends_cells.csv', script: 'a7_longterm.py', what: 'τάση ανά κελί, με CI και δεύτερη μέθοδο (Theil–Sen)' },
  { csv: 'a7_join_check.csv', script: 'a7_longterm.py', what: 'το βήμα στο όριο των δύο downloads και η τάση χωρίς το pilot' },
  { csv: 'a7_placebo_seams.csv', script: 'a7_longterm.py', what: 'το ίδιο τεστ βήματος σε έξι ψεύτικα έτη ραψίματος' },
  { csv: 'a7_trend_split.csv', script: 'a7_longterm.py', what: 'η τάση σε δύο μισά, με δύο διαφορετικές τομές' },
  { csv: 'a7_field_dependence.csv', script: 'a7_longterm.py', what: 'πόσα ανεξάρτητα δείγματα είναι τα 37 κελιά' },
  { csv: 'a7_clim_decomposition.csv', script: 'a7_longterm.py', what: 'η ταυτοποίηση του climatology.json και η αποσύνθεση του +0,88 °C' },
  { csv: 'a7_mhw_baseline_sensitivity.csv', script: 'a7_longterm.py', what: 'ημέρες MHW ανά έτος: δύο βάσεις και το detrended' },
  { csv: 'a7_mhw_step_attribution.csv', script: 'a7_longterm.py', what: 'πόσες ημέρες MHW οφείλονται στο βήμα προϊόντος' },
  { csv: 'a7_mhw_days_trend.csv', script: 'a7_longterm.py', what: 'η τάση των ημερών MHW πριν και μετά το detrend' },
  { csv: 'a7_mhw_cold_season.csv', script: 'a7_longterm.py', what: 'πόσα γεγονότα ξεκινούν σε κρύο νερό και με τι κορυφή' },
  { csv: 'a7_mhw_distinct_episodes.csv', script: 'a7_longterm.py', what: 'γραμμές γεγονότων → διακριτά επεισόδια' },
  { csv: 'a4_persistence.csv', script: 'a4_thresholds.py', what: 'skill και MAE ανά ορίζοντα πρόβλεψης' },
  { csv: 'a4_acf.csv', script: 'a4_thresholds.py', what: 'autocorrelation των residuals, lags 1–30' },
];
