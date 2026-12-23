/**
 * Η 39ετής σειρά του μοντέλου — Copernicus MEDSEA **reanalysis**, από τα `data/derived/patterns/a7_*.csv`.
 *
 * ΓΙΑΤΙ ΥΠΑΡΧΕΙ: η σελίδα `/climate` δείχνει το μόνο μακρύ ιστορικό που έχουμε για αυτό το νερό.
 * Δεν είναι μέτρηση. Είναι **μοντέλο** 4,2 km που αναπαράγει το παρελθόν αφομοιώνοντας
 * παρατηρήσεις, στο κοντινότερο **υγρό** κελί — 19,5 km ΝΔ από τη Νέα Παραλία, γιατί ο μυχός
 * είναι mask στεριάς στο πλέγμα (docs/70 §7.1, docs/24 §1.1 S1).
 *
 * ΚΑΘΕ ΑΡΙΘΜΟΣ ΕΧΕΙ ΓΡΑΜΜΗ ΣΤΟ `docs/24` §2 — αυτό το αρχείο δεν υπολογίζει καινούρια μετρική:
 *   §2.3  ημέρες ≥ 26 °C ανά έτος            → `a7_mhw_warm_season.csv`
 *   §2.4  ημέρες MHW (Hobday), βάση 1991–2020 → `a7_mhw_days_by_year.csv`,
 *                                               `a7_mhw_baseline_sensitivity.csv`,
 *                                               `a7_mhw_step_attribution.csv`,
 *                                               `a7_climatology_1991_2020.csv` (η ίδια η βάση)
 *   §2.5  τάση 1987–2025                      → `a7_trends_cells.csv`, `a7_trends_seasonal.csv`,
 *                                               `a7_annual_means.csv`, `a7_join_check.csv`,
 *                                               `a7_trend_split.csv`, `a7_field_dependence.csv`
 *   §3.5  κατάταξη ετών                       → `a7_year_ranks.csv`
 *   §2.11 εποχικός κύκλος (2019–2025)         → `a1_seasonal_cycle.csv`, `a1_seasonal_summary.csv`
 *
 * ΚΑΝΟΝΕΣ ΠΟΥ ΤΗΡΟΥΝΤΑΙ ΕΔΩ:
 *  - **Ποιο κελί, πάντα.** Το headline νούμερο είναι του `inner_nearest` (r04c07). Ό,τι είναι
 *    διάμεσος των 37 κελιών λέγεται «διάμεσος 37 κελιών» και δεν μπαίνει ποτέ στην ίδια στήλη με
 *    το κελί (docs/24 §2.5: JJA +0,596 και DJF +0,402 είναι διάμεσοι, όχι το r04c07).
 *  - **Τα 37 κελιά είναι ΕΝΑ δείγμα.** Το `a7_field_dependence.csv` δίνει pairwise r και N_eff·
 *    η σελίδα τα δείχνει δίπλα στη συμφωνία, όχι σε υποσημείωση (§2.5, σημείο 3).
 *  - **Μερικά έτη δεν εμφανίζονται.** Το φίλτρο είναι το `complete_year`/`complete` του CSV, όχι
 *    «year !== 2026»: αν ξανατρέξει το a7 με άλλο τέλος σειράς, το φίλτρο συνεχίζει να ισχύει και
 *    ο έλεγχος πλήθους παρακάτω σπάει το build αντί να σχεδιαστεί μισό έτος (§2.3 missing-data rule).
 *  - **Το 2025 φέρει † (interim, N13):** μένει μέσα στην τάση των 39 ετών (§2.5 λέει ρητά 39 έτη),
 *    αλλά **εξαιρείται από κάθε κατάταξη**. Τα δύο δεν είναι αντίφαση και γράφονται και τα δύο.
 *  - **Ό,τι δεν αναγνωρίζεται σπάει το build** με μήνυμα (docs/80 §6, κανόνας 2): στήλη που λείπει,
 *    μη αριθμητική τιμή, πλήθος κελιών ≠ 37, πλήθος πλήρων ετών ≠ 39.
 *
 * ΔΙΑΒΑΖΕΤΑΙ ΣΤΟ BUILD, όχι στον browser (static Astro, zero client JS). Το app διαβάζει ΜΟΝΟ από
 * `data/curated/` και `data/derived/` (docs/80 §2) — ποτέ `data/raw/` ή `data/external/`.
 */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const DIR = new URL('../../../../data/derived/patterns/', import.meta.url);

type Row = Record<string, string>;

/**
 * Ελάχιστος CSV reader: τα `a7_*` / `a1_*` γράφονται από pandas με απλά πεδία (χωρίς κόμμα μέσα σε
 * τιμή). Αν εμφανιστεί ποτέ εισαγωγικό, ο parser **σταματά** αντί να διαβάσει λάθος — δεν αντιγράφεται
 * εδώ ο RFC-4180 parser του `olth.ts`, γιατί εκείνο το module φορτώνει στο import του το
 * `observations.csv` και το `/climate` δεν έχει καμία σχέση με τα δεδομένα ΟΛΘ.
 */
function read(file: string): Row[] {
  const text = readFileSync(fileURLToPath(new URL(file, DIR)), 'utf8');
  const lines = text.split(/\r?\n/).filter((l) => l.trim() !== '');
  if (lines.length < 2) throw new Error(`${file}: κενό ή μόνο κεφαλίδα`);
  if (text.includes('"')) throw new Error(`${file}: περιέχει εισαγωγικά — χρειάζεται RFC-4180 parser`);
  const cols = lines[0].split(',');
  return lines.slice(1).map((l, i) => {
    const c = l.split(',');
    if (c.length !== cols.length) {
      throw new Error(`${file} γραμμή ${i + 2}: ${c.length} πεδία, ενώ η κεφαλίδα έχει ${cols.length}`);
    }
    return Object.fromEntries(cols.map((k, j) => [k, c[j]]));
  });
}

/** Αριθμός από στήλη — σπάει με το όνομα του αρχείου και της στήλης, ποτέ NaN προς τα πάνω. */
function num(file: string, r: Row, col: string): number {
  const raw = r[col];
  if (raw === undefined) throw new Error(`${file}: λείπει η στήλη «${col}»`);
  const v = Number(raw);
  if (!Number.isFinite(v)) throw new Error(`${file}: μη αριθμητική τιμή «${raw}» στη στήλη «${col}»`);
  return v;
}

/** `True`/`False` της pandas — οτιδήποτε άλλο είναι σφάλμα, όχι «false». */
function flag(file: string, r: Row, col: string): boolean {
  const raw = r[col];
  if (raw !== 'True' && raw !== 'False') {
    throw new Error(`${file}: η στήλη «${col}» δεν είναι True/False («${raw}»)`);
  }
  return raw === 'True';
}

function median(xs: number[]): number {
  const s = [...xs].sort((a, b) => a - b);
  const m = Math.floor(s.length / 2);
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}

/** Το συγκεντρωτικό ψευδο-κελί `r04c04-07` (clim_cell) ΔΕΝ είναι κελί του πλέγματος. */
const isGridCell = (id: string) => !id.includes('-');

// ---------------------------------------------------------------------------
// Το κελί και το πλέγμα — η θέση λέγεται πάντα (docs/24 §5.2, κανόνας 4)
// ---------------------------------------------------------------------------

const F_ANNUAL = 'a7_annual_means.csv';
const annualRows = read(F_ANNUAL);
const innerAnn = annualRows.filter(
  (r) => r.var === 'thetao' && r.cell_id === 'r04c07' && r.season === 'ANN',
);
if (innerAnn.length === 0) throw new Error(`${F_ANNUAL}: δεν βρέθηκε το κελί r04c07 (thetao, ANN)`);

/**
 * Το κελί που παράγει κάθε headline νούμερο αυτής της σελίδας. Το `depthM` και τα km είναι
 * σταθερές του προϊόντος και της γεωμετρίας (docs/24 §2.3 inputs, docs/70 §7.1) — δεν υπάρχουν
 * ως στήλη σε κανένα `a7_*.csv`, γι' αυτό γράφονται εδώ μία φορά με την πηγή τους.
 */
export const CELL = {
  key: 'inner_nearest',
  id: 'r04c07',
  lat: num(F_ANNUAL, innerAnn[0], 'lat'),
  lon: num(F_ANNUAL, innerAnn[0], 'lon'),
  depthM: 1.0182366,
  gridKm: 4.2,
  /** Απόσταση από τη Νέα Παραλία (docs/24 §1.1 S1, §5.2 κανόνας 4). */
  distanceKm: 19.5,
} as const;

/** Το απόλυτο κατώφλι του §2.3 — καμία περίοδος αναφοράς, κανένα percentile. */
export const THRESHOLD_C = 26;

/** Η βάση αναφοράς του δείκτη MHW (§2.4): WMO normal, όχι η κλιματολογία του προϊόντος. */
export const MHW_BASELINE = '1991–2020';

// ---------------------------------------------------------------------------
// §2.5 — Η τάση 1987–2025
// ---------------------------------------------------------------------------

const F_TRENDS = 'a7_trends_cells.csv';
const trendRows = read(F_TRENDS).filter((r) => r.var === 'thetao' && r.season === 'ANN');

export interface CellTrend {
  cellId: string;
  slopeDec: number;
  ciLoDec: number;
  ciHiDec: number;
}

/** Τα 37 κελιά του πλέγματος, χωρίς το συγκεντρωτικό `clim_cell`. */
export const cellTrends: readonly CellTrend[] = trendRows
  .filter((r) => isGridCell(r.cell_id))
  .map((r) => ({
    cellId: r.cell_id,
    slopeDec: num(F_TRENDS, r, 'slope_dec'),
    ciLoDec: num(F_TRENDS, r, 'ci_lo_dec'),
    ciHiDec: num(F_TRENDS, r, 'ci_hi_dec'),
  }));

// Το πλήθος των υγρών κελιών είναι μέρος του ισχυρισμού («37 κελιά = ένα δείγμα»): αν αλλάξει το
// bbox ή το download, ο ισχυρισμός πρέπει να ξαναγραφτεί — άρα σπάει εδώ, όχι στην οθόνη.
if (cellTrends.length !== 37) {
  throw new Error(`${F_TRENDS}: βρέθηκαν ${cellTrends.length} κελιά πλέγματος, ενώ ο ισχυρισμός του docs/24 §2.5 είναι 37`);
}

const innerTrendRow = trendRows.find((r) => r.cell_id === CELL.id);
if (!innerTrendRow) throw new Error(`${F_TRENDS}: λείπει το κελί ${CELL.id}`);

const slopeDec = num(F_TRENDS, innerTrendRow, 'slope_dec');
const yearFirst = num(F_TRENDS, innerTrendRow, 'year_first');
const yearLast = num(F_TRENDS, innerTrendRow, 'year_last');
const pAr1 = num(F_TRENDS, innerTrendRow, 'p_ar1');

/**
 * Το p του §2.5 (**1,1e-12**). Η στήλη `p_ar1` του CSV στρογγυλοποιείται σε 0,0000 και δεν μπορεί να
 * τυπωθεί· η τιμή γράφεται εδώ **μία φορά** με την πηγή της, και ο έλεγχος από κάτω σπάει το build
 * αν ένα επόμενο τρέξιμο του a7 δώσει άλλη τάξη μεγέθους — ώστε να μη μείνει ποτέ σταθερά χωρίς
 * δεδομένο από πίσω.
 */
export const TREND_P_VALUE = 1.1e-12;
if (!(pAr1 < 1e-6)) {
  throw new Error(`${F_TRENDS}: p_ar1 = ${pAr1} — το «p = 1,1e-12» του docs/24 §2.5 δεν στηρίζεται πια`);
}

export const trend = {
  cellId: CELL.id,
  yearFirst,
  yearLast,
  n: num(F_TRENDS, innerTrendRow, 'n'),
  meanAll: num(F_TRENDS, innerTrendRow, 'mean_all'),
  slopeDec,
  seDec: num(F_TRENDS, innerTrendRow, 'se_dec'),
  ciLoDec: num(F_TRENDS, innerTrendRow, 'ci_lo_dec'),
  ciHiDec: num(F_TRENDS, innerTrendRow, 'ci_hi_dec'),
  /** Το «± 0,094» του §2.5 = **μισό 95 % CI**, όχι το se. Μία σημασία του ± σε όλη τη σελίδα. */
  halfCiDec: (num(F_TRENDS, innerTrendRow, 'ci_hi_dec') - num(F_TRENDS, innerTrendRow, 'ci_lo_dec')) / 2,
  r1: num(F_TRENDS, innerTrendRow, 'r1_resid'),
  nEff: num(F_TRENDS, innerTrendRow, 'n_eff'),
  r2: num(F_TRENDS, innerTrendRow, 'r2'),
  tsSlopeDec: num(F_TRENDS, innerTrendRow, 'ts_slope_dec'),
  tsCiLoDec: num(F_TRENDS, innerTrendRow, 'ts_ci_lo_dec'),
  tsCiHiDec: num(F_TRENDS, innerTrendRow, 'ts_ci_hi_dec'),
  kendallTau: num(F_TRENDS, innerTrendRow, 'kendall_tau'),
  /** Συνολική θέρμανση = κλίση × έτη ÷ 10 (§2.5: «+1,87 °C σε 38 χρόνια»). */
  totalC: (slopeDec * (yearLast - yearFirst)) / 10,
  totalYears: yearLast - yearFirst,
  spread: {
    lo: Math.min(...cellTrends.map((c) => c.slopeDec)),
    hi: Math.max(...cellTrends.map((c) => c.slopeDec)),
    median: median(cellTrends.map((c) => c.slopeDec)),
    n: cellTrends.length,
  },
};

// ---------------------------------------------------------------------------
// §2.5 — Εποχικά: το κελί ΚΑΙ η διάμεσος των 37, ποτέ ανακατεμένα
// ---------------------------------------------------------------------------

const F_SEASONAL = 'a7_trends_seasonal.csv';
const seasonalRows = read(F_SEASONAL).filter((r) => r.var === 'thetao');

export interface SeasonTrend {
  season: 'DJF' | 'MAM' | 'JJA' | 'SON';
  label: string;
  /** Το κελί r04c07. */
  cellSlopeDec: number;
  cellCiLoDec: number;
  cellCiHiDec: number;
  /** Η διάμεσος των 37 κελιών — ΑΛΛΟ νούμερο, με άλλο όνομα (§2.5: JJA +0,596, DJF +0,402). */
  medianSlopeDec: number;
  /** Το DJF έχει n = 38, όχι 39: ο χειμώνας ξεκινά τον Δεκέμβριο του προηγούμενου έτους. */
  n: number;
  yearFirst: number;
  yearLast: number;
}

const SEASONS: { key: SeasonTrend['season']; label: string }[] = [
  { key: 'DJF', label: 'Χειμώνας (Δεκ–Φεβ)' },
  { key: 'MAM', label: 'Άνοιξη (Μάρ–Μάι)' },
  { key: 'JJA', label: 'Καλοκαίρι (Ιούν–Αύγ)' },
  { key: 'SON', label: 'Φθινόπωρο (Σεπ–Νοε)' },
];

export const seasonalTrends: readonly SeasonTrend[] = SEASONS.map(({ key, label }) => {
  const inSeason = seasonalRows.filter((r) => r.season === key);
  const cell = inSeason.find((r) => r.cell_id === CELL.id);
  if (!cell) throw new Error(`${F_SEASONAL}: λείπει η εποχή ${key} για το κελί ${CELL.id}`);
  const grid = inSeason.filter((r) => isGridCell(r.cell_id));
  if (grid.length !== 37) throw new Error(`${F_SEASONAL}: ${key} — ${grid.length} κελιά πλέγματος αντί για 37`);
  return {
    season: key,
    label,
    cellSlopeDec: num(F_SEASONAL, cell, 'slope_dec'),
    cellCiLoDec: num(F_SEASONAL, cell, 'ci_lo_dec'),
    cellCiHiDec: num(F_SEASONAL, cell, 'ci_hi_dec'),
    medianSlopeDec: median(grid.map((r) => num(F_SEASONAL, r, 'slope_dec'))),
    n: num(F_SEASONAL, cell, 'n'),
    yearFirst: num(F_SEASONAL, cell, 'year_first'),
    yearLast: num(F_SEASONAL, cell, 'year_last'),
  };
});

// ---------------------------------------------------------------------------
// §2.5 — Οι δύο έλεγχοι ενστάσεων, ως ορατό στοιχείο
// ---------------------------------------------------------------------------

const F_JOIN = 'a7_join_check.csv';
const joinRows = read(F_JOIN).filter((r) => r.var === 'thetao');
const joinInner = joinRows.find((r) => r.cell_id === CELL.id);
if (!joinInner) throw new Error(`${F_JOIN}: λείπει το κελί ${CELL.id}`);

/**
 * «Είναι το ράψιμο των δύο downloads;» — η τάση **μόνο** στο ιστορικό τμήμα 1987–2018, χωρίς καμία
 * γραμμή του δεύτερου download. Διάμεσος 37 κελιών ΚΑΙ το κελί, με ξεχωριστά ονόματα (§2.5).
 */
export const joinCheck = {
  n: joinRows.length,
  histMedian: median(joinRows.map((r) => num(F_JOIN, r, 'trend_dec_1987_2018'))),
  mergedMedian: median(joinRows.map((r) => num(F_JOIN, r, 'trend_dec_1987_2025'))),
  cellHist: num(F_JOIN, joinInner, 'trend_dec_1987_2018'),
  cellMerged: num(F_JOIN, joinInner, 'trend_dec_1987_2025'),
  cellStepC: num(F_JOIN, joinInner, 'step_2019'),
  cellStepT: num(F_JOIN, joinInner, 'step_t'),
  gaps: num(F_JOIN, joinInner, 'time_gaps'),
  dups: num(F_JOIN, joinInner, 'time_dups'),
};

const F_SPLIT = 'a7_trend_split.csv';
const splitRows = read(F_SPLIT).filter((r) => r.var === 'thetao' && r.cell_id === CELL.id);

export interface SplitHalf {
  cutYear: number;
  half: 'early' | 'late';
  yearFirst: number;
  yearLast: number;
  n: number;
  slopeDec: number;
  ciLoDec: number;
  ciHiDec: number;
}

/** «Είναι η πύκνωση του observing system;» — η σειρά κομμένη στα δύο, σε δύο σημεία τομής. */
export const trendSplit: readonly SplitHalf[] = splitRows.map((r) => {
  const half = r.half;
  if (half !== 'early' && half !== 'late') throw new Error(`${F_SPLIT}: άγνωστο half «${half}»`);
  return {
    cutYear: num(F_SPLIT, r, 'cut_year'),
    half,
    yearFirst: num(F_SPLIT, r, 'year_first'),
    yearLast: num(F_SPLIT, r, 'year_last'),
    n: num(F_SPLIT, r, 'n'),
    slopeDec: num(F_SPLIT, r, 'slope_dec'),
    ciLoDec: num(F_SPLIT, r, 'ci_lo_dec'),
    ciHiDec: num(F_SPLIT, r, 'ci_hi_dec'),
  };
});
if (trendSplit.length === 0) throw new Error(`${F_SPLIT}: καμία γραμμή για το κελί ${CELL.id}`);

const F_FIELD = 'a7_field_dependence.csv';
const fieldRow = read(F_FIELD).find((r) => r.var === 'thetao' && r.quantity.includes('ετήσιος'));
if (!fieldRow) throw new Error(`${F_FIELD}: λείπει η γραμμή thetao / ετήσιος μέσος`);

/** «Ένα πεδίο, όχι 37 δείγματα» — Bretherton 1999 (§2.5, σημείο 3). */
export const fieldDependence = {
  nCells: num(F_FIELD, fieldRow, 'n_cells'),
  nYears: num(F_FIELD, fieldRow, 'n_years'),
  rMean: num(F_FIELD, fieldRow, 'r_mean'),
  rMin: num(F_FIELD, fieldRow, 'r_min'),
  nEff: num(F_FIELD, fieldRow, 'n_eff_bretherton'),
  varPc1: num(F_FIELD, fieldRow, 'var_explained_pc1'),
};

// ---------------------------------------------------------------------------
// §2.5 / §3.5 — Ετήσιοι μέσοι και κατάταξη
// ---------------------------------------------------------------------------

export interface YearMean {
  year: number;
  mean: number;
  nDays: number;
}

/** Μόνο πλήρη έτη (`complete`) — το 2026 σταματά 31/7 και δεν σχεδιάζεται (§2.5 missing-data rule). */
export const annualMeans: readonly YearMean[] = innerAnn
  .filter((r) => flag(F_ANNUAL, r, 'complete'))
  .map((r) => ({
    year: num(F_ANNUAL, r, 'period_year'),
    mean: num(F_ANNUAL, r, 'mean'),
    nDays: num(F_ANNUAL, r, 'n'),
  }))
  .sort((a, b) => a.year - b.year);

if (annualMeans.length !== trend.n) {
  throw new Error(`${F_ANNUAL}: ${annualMeans.length} πλήρη έτη, ενώ η τάση του ${F_TRENDS} λέει n = ${trend.n}`);
}

const F_RANKS = 'a7_year_ranks.csv';
const rankRows = read(F_RANKS).filter((r) => r.cell === CELL.key);

export interface YearRank {
  year: number;
  value: number;
  rank: number;
  nYears: number;
  /** Απόκλιση από τον μέσο **των 39 ετών του κελιού** — όχι από WMO normal (στήλη `anom_vs_period`). */
  anomVsPeriod: number;
  /** N13: πιθανό interim/NRT τμήμα — φέρει † και μένει εκτός κατάταξης. */
  interim: boolean;
}

function ranks(metric: string): YearRank[] {
  const rows = rankRows.filter((r) => r.metric === metric);
  if (rows.length === 0) throw new Error(`${F_RANKS}: λείπει η μετρική «${metric}» για το ${CELL.key}`);
  return rows
    .map((r) => ({
      year: num(F_RANKS, r, 'year'),
      value: num(F_RANKS, r, 'value'),
      rank: num(F_RANKS, r, 'rank_desc'),
      nYears: num(F_RANKS, r, 'n_years'),
      anomVsPeriod: num(F_RANKS, r, 'anom_vs_period'),
      interim: flag(F_RANKS, r, 'possible_interim'),
    }))
    .sort((a, b) => a.rank - b.rank);
}

const annRanks = ranks('thetao_ANN');
const jjaRanks = ranks('thetao_JJA');

/** Η κατάταξη **χωρίς** τα interim έτη (N13): το 2025 εξαιρείται, δεν «κερδίζει» και δεν χάνει. */
const rankedComplete = annRanks.filter((r) => !r.interim);
const jjaComplete = jjaRanks.filter((r) => !r.interim);

export const yearRanks = {
  /** Τα δέκα θερμότερα πλήρη έτη, χωρίς τα interim. */
  top: rankedComplete.slice(0, 10),
  nYears: annRanks[0].nYears,
  first: rankedComplete[0],
  jjaFirst: jjaComplete[0],
  /** Τα έτη που φέρουν † — γράφονται ονομαστικά, δεν εξαφανίζονται σιωπηλά. */
  interimYears: annRanks.filter((r) => r.interim).map((r) => r.year).sort((a, b) => a - b),
  /** Το παλαιότερο από τα δέκα θερμότερα — το ανθεκτικό μέρος του ισχυρισμού (§3.5). */
  oldestInTop: Math.min(...rankedComplete.slice(0, 10).map((r) => r.year)),
};

// ---------------------------------------------------------------------------
// §2.3 — Ημέρες ≥ 26 °C ανά έτος (απόλυτο κατώφλι, καμία περίοδος αναφοράς)
// ---------------------------------------------------------------------------

const F_WARM = 'a7_mhw_warm_season.csv';
const warmRows = read(F_WARM).filter((r) => r.cell === CELL.key);

export interface WarmYear {
  year: number;
  days: number;
  maxC: number;
  interim: boolean;
}

export const warmDays: readonly WarmYear[] = warmRows
  .map((r) => ({
    year: num(F_WARM, r, 'year'),
    days: num(F_WARM, r, 'days_above_26C'),
    maxC: num(F_WARM, r, 'max_thetao'),
    interim: yearRanks.interimYears.includes(num(F_WARM, r, 'year')),
  }))
  .sort((a, b) => a.year - b.year);

if (warmDays.length !== trend.n) {
  throw new Error(`${F_WARM}: ${warmDays.length} έτη, ενώ τα πλήρη έτη της σειράς είναι ${trend.n}`);
}

/** Η σύγκριση του §2.3: δύο περίοδοι, γραμμένες όπως ακριβώς τις ορίζει το doc. */
function periodMean(y0: number, y1: number) {
  const ys = warmDays.filter((w) => w.year >= y0 && w.year <= y1);
  if (ys.length === 0) throw new Error(`${F_WARM}: καμία χρονιά στο διάστημα ${y0}–${y1}`);
  return { y0, y1, n: ys.length, mean: ys.reduce((s, w) => s + w.days, 0) / ys.length };
}

const warmEarly = periodMean(1987, 2016);
const warmLate = periodMean(2019, 2025);

export const warmPeriods = {
  early: warmEarly,
  late: warmLate,
  ratio: warmLate.mean / warmEarly.mean,
  maxYear: warmDays.reduce((a, b) => (b.days > a.days ? b : a)),
  hottestDayC: Math.max(...warmDays.map((w) => w.maxC)),
  hottestDayYear: warmDays.reduce((a, b) => (b.maxC > a.maxC ? b : a)).year,
};

// ---------------------------------------------------------------------------
// §2.4 — Ημέρες MHW (Hobday), βάση 1991–2020. ΜΟΝΟ με τους πέντε όρους.
// ---------------------------------------------------------------------------

const F_MHW = 'a7_mhw_days_by_year.csv';
const mhwRows = read(F_MHW).filter((r) => r.cell === CELL.key);
const baselines = new Set(mhwRows.map((r) => r.baseline));
if (baselines.size !== 1) throw new Error(`${F_MHW}: περισσότερες από μία βάσεις (${[...baselines].join(', ')})`);
const baselineLabel = [...baselines][0];
if (baselineLabel !== '1991-2020') {
  throw new Error(`${F_MHW}: η βάση είναι «${baselineLabel}», ενώ το docs/24 §2.4 λέει 1991–2020`);
}

const F_SENS = 'a7_mhw_baseline_sensitivity.csv';
const sensRows = read(F_SENS).filter((r) => r.cell === CELL.key);
const sensByYear = new Map(sensRows.map((r) => [num(F_SENS, r, 'year'), r]));

export interface MhwYear {
  year: number;
  /** Βάση 1991–2020 (WMO normal) — ο αριθμός που δεν μπαίνει ποτέ γυμνός (N4). */
  daysWmo: number;
  /** Εναλλακτική 30ετία 1987–2016 — η ευαισθησία στην επιλογή βάσης. */
  daysAlt: number;
  /** Μετά από γραμμικό detrend: ο ίδιος υπολογισμός σε σειρά χωρίς την τάση. */
  daysDetrended: number;
  events: number;
  interim: boolean;
}

export const mhwYears: readonly MhwYear[] = mhwRows
  .filter((r) => flag(F_MHW, r, 'complete_year'))
  .map((r) => {
    const year = num(F_MHW, r, 'year');
    const s = sensByYear.get(year);
    if (!s) throw new Error(`${F_SENS}: λείπει το έτος ${year} για το ${CELL.key}`);
    return {
      year,
      daysWmo: num(F_MHW, r, 'mhw_days'),
      daysAlt: num(F_SENS, s, 'days_alt'),
      daysDetrended: num(F_SENS, s, 'days_detrended'),
      events: num(F_MHW, r, 'n_events'),
      interim: yearRanks.interimYears.includes(year),
    };
  })
  .sort((a, b) => a.year - b.year);

if (mhwYears.length !== trend.n) {
  throw new Error(`${F_MHW}: ${mhwYears.length} πλήρη έτη, ενώ η σειρά έχει ${trend.n}`);
}

// Ο έλεγχος συνέπειας των δύο αρχείων: το `days_wmo` του sensitivity πρέπει να είναι το ίδιο
// νούμερο με το `mhw_days` του by_year. Αν αποκλίνουν, τα δύο CSV ήρθαν από διαφορετικό τρέξιμο.
for (const y of mhwYears) {
  const s = sensByYear.get(y.year)!;
  if (num(F_SENS, s, 'days_wmo') !== y.daysWmo) {
    throw new Error(`${F_SENS} vs ${F_MHW}: το ${y.year} δίνει ${num(F_SENS, s, 'days_wmo')} και ${y.daysWmo} ημέρες`);
  }
}

const peakMhw = mhwYears.reduce((a, b) => (b.daysWmo > a.daysWmo ? b : a));

const F_STEP = 'a7_mhw_step_attribution.csv';
const stepRows = read(F_STEP).filter((r) => r.cell === CELL.key);
const stepPeak = stepRows.find((r) => num(F_STEP, r, 'year') === peakMhw.year);
if (!stepPeak) throw new Error(`${F_STEP}: λείπει η απόδοση βήματος για το ${peakMhw.year} (έτος κορυφής)`);
if (num(F_STEP, stepPeak, 'days_raw') !== peakMhw.daysWmo) {
  throw new Error(`${F_STEP} vs ${F_MHW}: το ${peakMhw.year} δίνει ${num(F_STEP, stepPeak, 'days_raw')} και ${peakMhw.daysWmo} ημέρες`);
}

/** Η τρίτη πηγή αβεβαιότητας του §2.4: το βήμα προϊόντος +0,07 °C στο όριο 2018/2019. */
export const stepAttribution = {
  year: num(F_STEP, stepPeak, 'year'),
  stepC: num(F_STEP, stepPeak, 'step_2019_C'),
  daysRaw: num(F_STEP, stepPeak, 'days_raw'),
  daysCorrected: num(F_STEP, stepPeak, 'days_step_corrected'),
  daysAttributable: num(F_STEP, stepPeak, 'days_attributable_to_step'),
  histFraction: num(F_STEP, stepPeak, 'baseline_hist_fraction'),
};

/** Η χρονιά που μετά το detrend **ανεβαίνει** — το αντίστροφο παράδειγμα του §3.6. */
const flipMhw = mhwYears.reduce((a, b) =>
  b.daysDetrended - b.daysWmo > a.daysDetrended - a.daysWmo ? b : a);

export const mhwHighlights = { peak: peakMhw, flip: flipMhw, baseline: MHW_BASELINE };

// ---------------------------------------------------------------------------
// §2.4 — Η ίδια η βάση 1991–2020, ανά ημέρα του έτους
// ---------------------------------------------------------------------------

const F_CLIM = 'a7_climatology_1991_2020.csv';
const climRows = read(F_CLIM).filter((r) => r.var === 'thetao' && r.cell === CELL.key);

export interface ClimDay {
  doy: number;
  mean: number;
  p90: number;
  p10: number;
}

/**
 * Η κλιματολογία και το p90 ανά ημέρα-του-έτους (παράθυρο 11 ημερών, smoothing 31 ημερών) — αυτό
 * ΕΙΝΑΙ το κατώφλι του δείκτη MHW, σχεδιασμένο. Δεν παρουσιάζεται ως «εποχικός κύκλος»: ο εποχικός
 * κύκλος της σελίδας είναι άλλη μετρική, άλλης περιόδου (§2.11).
 */
export const mhwBaselineCurve: readonly ClimDay[] = climRows
  .map((r) => ({
    doy: num(F_CLIM, r, 'doy'),
    mean: num(F_CLIM, r, 'clim_mean'),
    p90: num(F_CLIM, r, 'p90'),
    p10: num(F_CLIM, r, 'p10'),
  }))
  .sort((a, b) => a.doy - b.doy);

if (mhwBaselineCurve.length !== 366) {
  throw new Error(`${F_CLIM}: ${mhwBaselineCurve.length} ημέρες αντί για 366`);
}

/** Πόσα έτη μπαίνουν σε κάθε ημέρα της βάσης (στήλη `n_pool`: 30 έτη × παράθυρο 11 ημερών). */
export const mhwBaselinePool = num(F_CLIM, climRows[0], 'n_pool');

// ---------------------------------------------------------------------------
// §2.11 — Εποχικός κύκλος του μοντέλου (μηνιαίοι μέσοι, πλήρη έτη 2019–2025)
// ---------------------------------------------------------------------------

const F_CYCLE = 'a1_seasonal_cycle.csv';
const cycleRows = read(F_CYCLE).filter((r) => r.var === 'thetao' && r.cell === CELL.key);

export interface CycleMonth {
  month: number;
  mean: number;
  stdInterannual: number;
  minYearMean: number;
  maxYearMean: number;
  yearOfMin: number;
  yearOfMax: number;
}

export const seasonalCycle: readonly CycleMonth[] = cycleRows
  .map((r) => ({
    month: num(F_CYCLE, r, 'month'),
    mean: num(F_CYCLE, r, 'mean'),
    stdInterannual: num(F_CYCLE, r, 'std_interannual'),
    minYearMean: num(F_CYCLE, r, 'min_year_mean'),
    maxYearMean: num(F_CYCLE, r, 'max_year_mean'),
    yearOfMin: num(F_CYCLE, r, 'year_of_min'),
    yearOfMax: num(F_CYCLE, r, 'year_of_max'),
  }))
  .sort((a, b) => a.month - b.month);

if (seasonalCycle.length !== 12) throw new Error(`${F_CYCLE}: ${seasonalCycle.length} μήνες αντί για 12`);

const F_SUM = 'a1_seasonal_summary.csv';
const sumRow = read(F_SUM).find((r) => r.var === 'thetao' && r.cell === CELL.key);
if (!sumRow) throw new Error(`${F_SUM}: λείπει η γραμμή thetao / ${CELL.key}`);

export const seasonalSummary = {
  unit: sumRow.unit,
  annualMean: num(F_SUM, sumRow, 'annual_mean'),
  amplitude: num(F_SUM, sumRow, 'amplitude'),
  monthMax: num(F_SUM, sumRow, 'month_max'),
  meanMax: num(F_SUM, sumRow, 'mean_max'),
  monthMin: num(F_SUM, sumRow, 'month_min'),
  meanMin: num(F_SUM, sumRow, 'mean_min'),
  /** Πόσο ξεχωρίζει η εποχή από τον θόρυβο: πλάτος ÷ διετήσια std (§2.11). */
  amplitudeOverInterannual: num(F_SUM, sumRow, 'amplitude_over_interannual'),
  nYears: num(F_CYCLE, cycleRows[0], 'n_years'),
};

// ---------------------------------------------------------------------------
// Προέλευση — τι διαβάστηκε, για να το γράψει η σελίδα ονομαστικά
// ---------------------------------------------------------------------------

/** Τα CSV που τροφοδοτούν τη σελίδα, με τη γραμμή του `docs/24` §2 που τα καλύπτει. */
export const sourceFiles: readonly { file: string; section: string }[] = [
  { file: F_TRENDS, section: '2.5' },
  { file: F_SEASONAL, section: '2.5' },
  { file: F_ANNUAL, section: '2.5' },
  { file: F_JOIN, section: '2.5' },
  { file: F_SPLIT, section: '2.5' },
  { file: F_FIELD, section: '2.5' },
  { file: F_RANKS, section: '3.5' },
  { file: F_WARM, section: '2.3' },
  { file: F_MHW, section: '2.4' },
  { file: F_SENS, section: '2.4' },
  { file: F_STEP, section: '2.4' },
  { file: F_CLIM, section: '2.4' },
  { file: F_CYCLE, section: '2.11' },
  { file: F_SUM, section: '2.11' },
];

/** Το script που παράγει τα a7_* (η εντολή είναι στο docs/24 §2, πριν από το §2.1). */
export const SCRIPTS = ['tools/analysis/a7_longterm.py', 'tools/analysis/a1_seasonal.py'] as const;

export const PRODUCT = {
  name: 'Copernicus Marine Service — MEDSEA reanalysis',
  datasets: ['cmems_mod_med_phy-temp_my_4.2km_P1D-m'],
  /** Όρος χρήσης — απαιτείται σε κάθε χρήση, με το DOI του προϊόντος, όπως και στο /history. */
  attribution: 'Generated using E.U. Copernicus Marine Service Information; https://doi.org/10.25423/CMCC/MEDSEA_MULTIYEAR_PHY_006_004_E3R1',
} as const;
