/**
 * Το ΔΟΡΥΦΟΡΙΚΟ SST — η ΤΡΙΤΗ κατηγορία πηγής του έργου (`docs/24` §5.6).
 *
 * ΓΙΑΤΙ ΥΠΑΡΧΕΙ: ως σήμερα το site είχε δύο κατηγορίες, **ΜΕΤΡΗΣΗ** (ΟΛΘ) και **ΜΟΝΤΕΛΟ** (MEDSEA).
 * Το Copernicus SST δεν χωράει σε καμία από τις δύο: είναι μετρημένη ακτινοβολία από ραδιόμετρο σε
 * τροχιά — παρατήρηση, αλλά **skin ~10 µm**, όχι το 1 m του node και όχι in-situ. Αν συγχωνευθεί με
 * το ΜΟΝΤΕΛΟ χάνεται το μόνο που την κάνει πολύτιμη· αν συγχωνευθεί με τη ΜΕΤΡΗΣΗ, το site λέει
 * ψέματα. Αυτό το module είναι το στρώμα που **δεν αφήνει** να συμβεί ούτε το ένα ούτε το άλλο.
 *
 * ΤΙ ΕΠΙΒΑΛΛΕΙ Ο ΤΥΠΟΣ (`SatValue`) — δεν είναι σχόλιο, είναι κώδικας:
 *  - Κάθε τιμή κουβαλά το **προϊόν** της (`l3s` / `l4` / `rep`) και το **είδος** (`observation` /
 *    `analysis`). Το είδος **ΔΕΝ δίνεται από τον καλούντα**: παράγεται από το προϊόν (`KIND`), οπότε
 *    δεν υπάρχει τρόπος να βγει τιμή L4 ή REP σημασμένη ως «παρατήρηση» (§5.6 κανόνας 2).
 *  - Το `SatValue` φέρει **ιδιωτικό brand**. Κανένα άλλο module δεν μπορεί να φτιάξει object literal
 *    που να περνά ως `SatValue` — η μόνη πόρτα είναι οι factories εδώ.
 *  - Το `analysis_error` λέγεται `errorK` γιατί **μένει σε kelvin** (είναι διαφορά θερμοκρασίας,
 *    §2.19). Μια σελίδα δεν μπορεί να το τυπώσει «°C» κατά λάθος χωρίς να το δει.
 *  - Κάθε μετρητής ημερών πάνω από κατώφλι φέρει `isLowerBound: true` (§5.6: γράφεται
 *    «**τουλάχιστον**», ποτέ σκέτο).
 *
 * Ο ΣΚΛΗΡΟΣ ΚΑΝΟΝΑΣ (§5.6 κανόνας 2): **χωρική αντίθεση μόνο από L3S.** Ο μόνος δρόμος προς αριθμό
 * χωρικής αντίθεσης είναι η `spatialContrast()`, που **σπάει** αν της ζητηθεί L4 ή REP. Το L4 τη
 * σβήνει κατά ~35 % και το `l4ErasesContrast` υπάρχει για να το **αποδείξει**, όχι για να τη δώσει.
 *
 * ΣΠΑΕΙ ΔΥΝΑΤΑ, ΔΕΝ ΣΙΩΠΑ (docs/80 §6, κανόνας 2): αρχείο, γραμμή ή στήλη που λείπει ρίχνει το build
 * με μήνυμα που λέει ΠΟΙΟ CSV και ΠΟΙΑ γραμμή. Καμία τιμή δεν γράφεται με το χέρι εδώ.
 *
 * ΠΑΓΙΔΕΣ ΤΩΝ CSV που κωδικοποιούνται εδώ (§2.19 «ΠΑΓΙΔΕΣ ΤΟΥ CSV»):
 *  (α) Το `longest_gap_days` είναι αληθινό **μόνο** στη γραμμή `period_type = all` — στις γραμμές
 *      `year`/`month_of_year` είναι κομμένο στο όριο της περιόδου (ο Ιανουάριος δίνει 126). Γι' αυτό
 *      το `longestGapDays` εκτίθεται μόνο από το `coverageAll`, όχι από τις περιόδους.
 *  (β) Το `pct_days` του `r04c07` έχει **τρεις σωστές τιμές** ανάλογα με τον ορισμό (35,3 / 36,9 /
 *      37,7 %). Δεν μέσο-ποιούνται: κάθε accessor εδώ δηλώνει από ποιο CSV διαβάζει.
 *  (γ) Το `threshold_c` γράφεται `26.0000` — η σύγκριση είναι **αριθμητική**, ποτέ `=== '26'`.
 *  (δ) Τα ονόματα σειρών περιέχουν κόμματα και είναι σε εισαγωγικά μέσα στο CSV
 *      (`μυχός (1 km, pixel 409 m)`) — γράφονται εδώ αυτούσια, μία φορά, ως σταθερές.
 */
import { readPattern, numOf, reqNum, str, one, median, type Row } from './patternsCsv.ts';

// ───────────────────────────────────────────────────────────────────────────────
// 1. Ο τύπος που επιβάλλει το §5.6
// ───────────────────────────────────────────────────────────────────────────────

/** Τα τρία προϊόντα, με ρητά διαφορετικό ρόλο — **ποτέ αναμεμιγμένα** (§2.19). */
export type SatProduct = 'l3s' | 'l4' | 'rep';

/** `observation` = ωμή ανάκτηση ραδιομέτρου (μόνο L3S). `analysis` = optimal interpolation. */
export type SatKind = 'observation' | 'analysis';

/**
 * Το είδος **παράγεται από το προϊόν** — δεν το επιλέγει ο καλών. Το REP είναι L4, απλώς
 * επανεπεξεργασμένο και σε 5 km: εξίσου **ΑΝΑΛΥΣΗ** (§2.19 «L4 REP 5 km (ΑΝΑΛΥΣΗ, ...)»).
 */
const KIND: Readonly<Record<SatProduct, SatKind>> = {
  l3s: 'observation',
  l4: 'analysis',
  rep: 'analysis',
};

/** Πώς γράφεται το προϊόν σε οθόνη — μία φορά, εδώ, ώστε καμία σελίδα να μην το επινοήσει. */
export const PRODUCT_LABEL: Readonly<Record<SatProduct, string>> = {
  l3s: 'L3S 1 km (ΠΑΡΑΤΗΡΗΣΗ)',
  l4: 'L4 UHR 1 km (ΑΝΑΛΥΣΗ)',
  rep: 'L4 REP 5 km (ΑΝΑΛΥΣΗ)',
};

/** Το brand είναι module-private: κανένα literal απ' έξω δεν περνά ως `SatValue`. */
declare const SAT_BRAND: unique symbol;

/**
 * Μία δορυφορική τιμή **μαζί με την προέλευσή της**. Δεν υπάρχει τρόπος να ταξιδέψει σε σελίδα
 * σκέτος αριθμός χωρίς το προϊόν και το είδος του.
 */
export interface SatValue {
  readonly [SAT_BRAND]: true;
  readonly value: number;
  readonly product: SatProduct;
  /** Παράγωγο του `product` — ποτέ όρισμα. */
  readonly kind: SatKind;
  /** `analysis_error` **σε KELVIN**, όπου το προϊόν το δίνει. `undefined` για L3S. */
  readonly errorK?: number;
  /** Μετρητής ημερών πάνω από κατώφλι: η τιμή είναι **κάτω όριο** (§5.6). */
  readonly isLowerBound?: boolean;
  /** Πόσες ημέρες/έτη/pixel στηρίζουν την τιμή, όταν το CSV το δίνει. */
  readonly n?: number;
  /** Από ποιο CSV και ποια γραμμή ήρθε — για τον πίνακα «ελέγξτε το μόνοι σας». */
  readonly from: string;
}

interface SatOpts { errorK?: number; isLowerBound?: boolean; n?: number }

function make(product: SatProduct, value: number, from: string, o: SatOpts = {}): SatValue {
  if (!Number.isFinite(value)) throw new Error(`sat: μη πεπερασμένη τιμή από ${from}`);
  if (o.errorK !== undefined && !(o.errorK >= 0)) {
    throw new Error(`sat: αρνητικό ή άκυρο analysis_error (K) από ${from}`);
  }
  if (product === 'l3s' && o.errorK !== undefined) {
    // Το L3S ΔΕΝ είναι ανάλυση — δεν έχει analysis_error. Αν κάποιος του δώσει, κάτι μπερδεύτηκε.
    throw new Error(`sat: το L3S είναι ΠΑΡΑΤΗΡΗΣΗ και δεν έχει analysis_error (${from})`);
  }
  return {
    value, product, kind: KIND[product], from,
    ...(o.errorK !== undefined ? { errorK: o.errorK } : {}),
    ...(o.isLowerBound ? { isLowerBound: true as const } : {}),
    ...(o.n !== undefined ? { n: o.n } : {}),
  } as SatValue;
}

/** ΠΑΡΑΤΗΡΗΣΗ — μόνο L3S. Ό,τι λέγεται «παρατήρηση» ή «χωρική αντίθεση» βγαίνει από εδώ. */
export const obs = (value: number, from: string, o: Omit<SatOpts, 'errorK'> = {}): SatValue =>
  make('l3s', value, from, o);

/** ΑΝΑΛΥΣΗ — L4 UHR 1 km ή L4 REP 5 km. Πάει πάντα με το `analysis_error` του, όπου υπάρχει. */
export const analysis = (product: 'l4' | 'rep', value: number, from: string, o: SatOpts = {}): SatValue =>
  make(product, value, from, o);

/** Ένα διάστημα εμπιστοσύνης· το κεντρικό σημείο κουβαλά τη σήμανσή του. */

// ───────────────────────────────────────────────────────────────────────────────
// 2. Τα αρχεία — μία λίστα, για τον πίνακα προέλευσης των σελίδων
// ───────────────────────────────────────────────────────────────────────────────

const F = {
  points: 's1_sat_points.csv',
  coverage: 's1_sat_coverage.csv',
  satTrend: 's2_sat_trend.csv',
  diffStep: 's2_diff_step_or_trend.csv',
  independence: 's2_independence.csv',
  satVsModel: 's2_sat_vs_model.csv',
  phase: 's2_seasonal_phase.csv',
  repr: 's3_representativeness.csv',
  decorr: 's3_decorrelation.csv',
  skill: 's3_skill.csv',
  diag: 's3_diagnostics.csv',
  productDep: 's22_product_dependence.csv',
  clim: 's4_mychos_climatology.csv',
  cycle: 's4_mychos_cycle_contrast.csv',
  cover4: 's4_mychos_coverage.csv',
  thresh: 's4_mychos_thresholds.csv',
  threshRep: 's4_mychos_thresholds_rep_check.csv',
  trends4: 's4_mychos_trends.csv',
  pixels: 's4_mychos_pixels.csv',
  l3sCheck: 's4_mychos_l3s_check.csv',
  f1: 'f1_baselines.csv',
  f2: 'f2_forecast_skill.csv',
  f2abl: 'f2_ablation.csv',
  f3: 'f3_predictability.csv',
  m2: 'm2_learned_skill.csv',
} as const;

/** Κάθε CSV αυτού του module, με το script που το παράγει και τη γραμμή του §2 (docs/24 §7.4). */
export const sourceFiles: readonly { file: string; script: string; section: string; what: string }[] = [
  { file: F.points, script: 'tools/analysis/s1_sat_coverage.py', section: '2.19', what: 'κάθε σημείο ενδιαφέροντος → κοντινότερο υγρό pixel και η απόστασή του' },
  { file: F.coverage, script: 'tools/analysis/s1_sat_coverage.py', section: '2.19', what: 'πόσο συχνά υπάρχει πραγματική ανάκτηση L3S, ανά έτος/μήνα/εποχή' },
  { file: F.clim, script: 'tools/analysis/s4_mychos.py', section: '2.19', what: 'ο εποχικός κύκλος στον μυχό και στο κελί, ίδιο προϊόν ίδια περίοδος' },
  { file: F.cycle, script: 'tools/analysis/s4_mychos.py', section: '2.19', what: 'η διαφορά των δύο κύκλων, ημέρα προς ημέρα' },
  { file: F.cover4, script: 'tools/analysis/s4_mychos.py', section: '2.19', what: 'κάλυψη L3S και analysis_error του L4 ανά ομάδα pixel' },
  { file: F.thresh, script: 'tools/analysis/s4_mychos.py', section: '2.19', what: 'ημέρες ≥ 26 / 28 / 30 °C ανά έτος (L4 — ΚΑΤΩ ΟΡΙΟ)' },
  { file: F.threshRep, script: 'tools/analysis/s4_mychos.py', section: '2.19', what: 'διασταύρωση των κατωφλίων με το REP 5 km, 1982–2025' },
  { file: F.trends4, script: 'tools/analysis/s4_mychos.py', section: '2.19', what: 'τάση στον μυχό: UHR 18 έτη έναντι REP 18 και 44 ετών' },
  { file: F.pixels, script: 'tools/analysis/s4_mychos.py', section: '2.19', what: 'ποιο pixel είναι ο μυχός, πόσα pixel η περιοχή και το κελί' },
  { file: F.l3sCheck, script: 'tools/analysis/s4_mychos.py', section: '2.19', what: 'τι αλλάζει όταν κοιτάς μόνο τις ημέρες με πραγματική ανάκτηση' },
  { file: F.satTrend, script: 'tools/analysis/s2_sat_validation.py', section: '2.5', what: 'η τάση του μοντέλου απέναντι στην τάση του δορυφόρου, ίδια μέθοδος' },
  { file: F.diffStep, script: 'tools/analysis/s2_sat_validation.py', section: '2.5', what: 'η διαφορά των δύο: τάση ή μετατόπιση στάθμης;' },
  { file: F.independence, script: 'tools/analysis/s2_sat_validation.py', section: '2.5', what: 'πόσο εξαρτημένο είναι το μοντέλο από το δορυφορικό SST' },
  { file: F.satVsModel, script: 'tools/analysis/s2_sat_validation.py', section: '2.19', what: 'bias (μοντέλο − δορυφόρος), RMSE και r ανά μήνα και ανά έτος' },
  { file: F.phase, script: 'tools/analysis/s2_sat_validation.py', section: '2.19', what: 'πότε κορυφώνεται ο ετήσιος κύκλος του καθενός' },
  { file: F.repr, script: 'tools/analysis/s3_representativeness.py', section: '2.21', what: 'πόσο διαφέρει ο μυχός από το κελί — και σε τι οφείλεται' },
  { file: F.decorr, script: 'tools/analysis/s3_representativeness.py', section: '2.21', what: 'πόσο κοντά πρέπει να είναι μια μέτρηση για να λέει κάτι' },
  { file: F.skill, script: 'tools/analysis/s3_representativeness.py', section: '2.21', what: 'τι προβλέπει την ανωμαλία του μυχού και πόσο καλά' },
  { file: F.diag, script: 'tools/analysis/s3_representativeness.py', section: '2.21', what: 'θόρυβος ανάκτησης, analysis_error, αποστάσεις αποσυσχέτισης' },
  { file: F.productDep, script: 'tools/analysis/s22_product_dependence.py', section: '2.19', what: 'πόσο ανεξάρτητα είναι τα δύο δορυφορικά προϊόντα: συσχέτιση ωμών τιμών και ΑΝΩΜΑΛΙΩΝ' },
  { file: F.f1, script: 'tools/model/baselines.py', section: '2.20', what: 'ο πήχης: τι πετυχαίνουν τα naive baselines στον μυχό' },
  { file: F.f2, script: 'tools/model/forecast.py', section: '2.20', what: 'τι πετυχαίνουν τα fitted μοντέλα απέναντι στον πήχη' },
  { file: F.f2abl, script: 'tools/model/forecast.py', section: '2.20', what: 'ποιο feature κάνει τη δουλειά (ablation)' },
  { file: F.f3, script: 'tools/analysis/f3_predictability.py', section: '2.20', what: 'από πού και μετά ΔΕΝ προβλέπεται — ορίζοντες και επεισόδια' },
  { file: F.m2, script: 'tools/model/learn_sst.py', section: '2.20', what: 'τα learned μοντέλα στη σειρά του ΜΟΝΤΕΛΟΥ, όλα σε shadow' },
];

/** Τα scripts, χωρίς διπλότυπα, με τη σειρά που τρέχουν. */
export const SCRIPTS = [
  'tools/analysis/sat.py',
  'tools/analysis/s1_sat_coverage.py',
  'tools/analysis/s2_sat_common.py',
  'tools/analysis/s2_sat_validation.py',
  'tools/analysis/s3_representativeness.py',
  'tools/analysis/s4_mychos.py',
  'tools/model/baselines.py',
  'tools/model/forecast.py',
  'tools/analysis/f3_predictability.py',
  'tools/model/learn_sst.py',
] as const;

/**
 * Τα τρία product IDs του Copernicus. Η άδεια **απαιτεί αναφορά** και τα δεδομένα **δεν
 * αναδιανέμονται** — ζουν στο `external/`, εκτός git (`docs/70` §3.4).
 */
export const PRODUCTS = {
  attribution: 'Generated using E.U. Copernicus Marine Service Information',
  datasets: [
    // ΤΑ IDs ΕΙΝΑΙ ΑΥΤΟΥΣΙΑ ΑΠΟ ΤΟΝ ΠΙΝΑΚΑ ΤΟΥ `docs/70` §3.4: από αυτά τα τρία βγήκαν οι αναλύσεις. Το `OBSERVATIONS_` ΔΕΝ παραλείπεται: ένα
    // κομμένο product ID σε σελίδα attribution είναι λάθος αναφορά, όχι συντομογραφία.
    { id: 'SST_MED_SST_L3S_NRT_OBSERVATIONS_010_012_b', doi: '10.48670/moi-00171', role: 'L3S 1 km — ΠΑΡΑΤΗΡΗΣΗ (skin, με κενά)', span: '2008-01-01 → 2026-08-31' },
    { id: 'SST_MED_SST_L4_NRT_OBSERVATIONS_010_004_c_V2', doi: '10.48670/moi-00172', role: 'L4 UHR 1 km — ΑΝΑΛΥΣΗ (optimal interpolation)', span: '2008-01-01 → 2026-08-31' },
    { id: 'cmems_SST_MED_SST_L4_REP_OBSERVATIONS_010_021', doi: '10.48670/moi-00173', role: 'L4 REP 5 km — ΑΝΑΛΥΣΗ, επανεπεξεργασμένο', span: '1982-01-01 → 2026-08-09' },
  ],
  /**
   * Το προϊόν που διαβάζει ΣΗΜΕΡΑ η ημερήσια σειρά (`data/derived/sst_target_history.csv`, D-61). Το Copernicus
   * αποσύρει τα δύο του 1 km την ημέρα `retired`· μένουν στον πίνακα επειδή από αυτά βγήκαν οι αναλύσεις.
   * Το «ίδιες τιμές» που γράφουν οι «Άδειες» του /data το ελέγχει το `sat.test.ts` πάνω στη μέτρηση της αλλαγής.
   */
  current: { id: 'cmems_obs-sst_med_phy_nrt_l3s-0.01deg_P1D-m', retired: '2027-01-12' },
} as const;

/** Η αναφορά όπως τη ζητά η άδεια του Copernicus Marine: η φράση ΚΑΙ το DOI κάθε προϊόντος («insert DOIs links here»). */
export const CREDIT = [PRODUCTS.attribution, ...PRODUCTS.datasets.map((d) => `https://doi.org/${d.doi}`)].join('; ');

/**
 * Οι δύο περίοδοι, γραμμένες μία φορά. Το REP **τελειώνει 22 ημέρες νωρίτερα** και δεν
 * στρογγυλοποιείται σε «2026-08-31» (§2.19).
 */
export const SPAN = {
  uhr: { first: '2008-01-01', last: '2026-08-31', days: 6818 },
  rep: { first: '1982-01-01', last: '2026-08-09', days: 16292 },
} as const;

// ───────────────────────────────────────────────────────────────────────────────
// 3. §2.19(α) — το σημείο και η κάλυψή του
// ───────────────────────────────────────────────────────────────────────────────

const pixelRows = readPattern(F.pixels);
const px = (key: string) => reqNum(one(pixelRows, (r) => str(r, 'key') === key, `${F.pixels} key=${key}`), 'value');

/**
 * Το pixel του σταθμού. **409 μέτρα από τη Νέα Παραλία** — και εδώ η θέση είναι το **επιχείρημα**,
 * όχι η επιφύλαξη (§5.6 κανόνας 4), έναντι των 19,5 km του κελιού του μοντέλου.
 */
export const HEAD = {
  pixelId: 'r37c52',
  lat: px('head_lat'),
  lon: px('head_lon'),
  distanceM: px('head_dist_m'),
  /** Πόσα 1 km pixel έχει η «περιοχή μυχού ≤ 2 km» και πόσα το αποτύπωμα του κελιού r04c07. */
  areaPixels: px('area_n_px'),
  cellPixels: px('cell_n_px'),
} as const;

/** Το κελί του μοντέλου που δείχνει σήμερα το site — πάντα ονομασμένο (§5.2 κανόνας 4). */
export const MODEL_CELL = { id: 'r04c07', name: 'inner_nearest', distanceKm: 19.5 } as const;

const pointRows = readPattern(F.points);

export interface SatPoint {
  key: string;
  label: string;
  sourceClass: string;
  /** `true` όταν η ίδια η ΘΕΣΗ είναι εκτίμηση (σημαδούρα ΠΚΜ) — δεν κρύβεται. */
  positionIsEstimate: boolean;
  nearestWetPixelId: string;
  nearestWetLat: number;
  nearestWetLon: number;
  /** Απόσταση ως το κοντινότερο **υγρό** pixel. 0 σημαίνει «το ίδιο το pixel είναι υγρό». */
  nearestWetDistM: number;
}

const point = (key: string, product: SatProduct = 'l3s'): SatPoint => {
  const r = one(pointRows, (p) => str(p, 'point') === key && str(p, 'product') === product,
    `${F.points} point=${key} product=${product}`);
  const est = str(r, 'position_is_estimate');
  return {
    key,
    label: str(r, 'label'),
    sourceClass: str(r, 'source_class'),
    positionIsEstimate: est === 'True' || est === 'true' || est === '1',
    nearestWetPixelId: str(r, 'nearest_wet_pixel_id'),
    nearestWetLat: reqNum(r, 'nearest_wet_lat'),
    nearestWetLon: reqNum(r, 'nearest_wet_lon'),
    nearestWetDistM: reqNum(r, 'nearest_wet_dist_m'),
  };
};

/** Ο μυχός: το μόνο σημείο του χάρτη που ο δορυφόρος **το βλέπει** (409 m). */
export const headPoint = point('mychos');

/** Το pixel που κάθεται στο κελί r04c07 — για τη σύγκριση «ίδιο προϊόν, δύο σημεία». */

/**
 * §5.6 κανόνας 3: **και οι τέσσερις σταθμοί ΟΛΘ είναι mask στεριάς ακόμη και στο 1 km.**
 * Άρα καμία σύγκριση δορυφόρου–ΟΛΘ δεν είναι σύγκριση στο ίδιο σημείο.
 */
export const olthPoints: readonly SatPoint[] = pointRows
  .filter((r) => str(r, 'product') === 'l3s' && str(r, 'point').startsWith('olth_'))
  .map((r) => point(str(r, 'point')));

export const olthDistanceRangeM = (() => {
  if (olthPoints.length !== 4) {
    throw new Error(`${F.points}: περίμενα 4 σταθμούς ΟΛΘ, βρήκα ${olthPoints.length}`);
  }
  const d = olthPoints.map((p) => p.nearestWetDistM);
  return { min: Math.min(...d), max: Math.max(...d), n: d.length };
})();

/**
 * Η σημαδούρα ΠΚΜ: η **εκτιμώμενη** θέση της πέφτει σε pixel στεριάς — κοντινότερο νερό 1.800 m.
 * Η εκτίμηση χρειάζεται διόρθωση πριν χρησιμοποιηθεί (§5.6 κανόνας 3).
 */
export const buoyPoint = point('buoy_pkm');

const coverageRows = readPattern(F.coverage);

export interface Coverage {
  /** Πραγματικές ανακτήσεις L3S. **ΠΑΡΑΤΗΡΗΣΗ** — η μοναδική τιμή που δικαιούται τη λέξη. */
  nObs: number;
  nDaysPossible: number;
  /** % ημερών με πραγματική ανάκτηση. Οι υπόλοιπες είναι **παρεμβολή L4**, όχι μέτρηση. */
  pctDays: number;
  meanRunDays: number;
  maxRunDays: number;
  meanGapDays: number;
}

const coverageOf = (period_type: string, period: string, scope = 'mychos', product = 'l3s'): Coverage => {
  const r = one(coverageRows,
    (x) => str(x, 'product') === product && str(x, 'scope') === scope
      && str(x, 'period_type') === period_type && str(x, 'period') === period,
    `${F.coverage} ${product}/${scope} ${period_type}=${period}`);
  return {
    nObs: reqNum(r, 'n_obs'),
    nDaysPossible: reqNum(r, 'n_days_possible'),
    pctDays: reqNum(r, 'pct_days'),
    meanRunDays: reqNum(r, 'mean_run_days'),
    maxRunDays: reqNum(r, 'max_run_days'),
    meanGapDays: reqNum(r, 'mean_gap_days'),
  };
};

/**
 * Η κάλυψη του σημείου, συνολικά. **1.845 ανακτήσεις στις 6.818 ημέρες = 27,06 %.**
 *
 * ΠΑΓΙΔΑ α (§2.19): το `longestGapDays` εκτίθεται **μόνο εδώ**, γιατί μόνο στη γραμμή
 * `period_type = all` δεν είναι κομμένο στο όριο της περιόδου.
 */
export const coverageAll = {
  ...coverageOf('all', '2008-2026'),
  longestGapDays: reqNum(
    one(coverageRows, (x) => str(x, 'product') === 'l3s' && str(x, 'scope') === 'mychos' && str(x, 'period_type') === 'all',
      `${F.coverage} l3s/mychos all`),
    'longest_gap_days'),
};

/** Το άλμα του 2022 — **δεν εφευρίσκεται εξήγηση** (§2.19 «ΤΙ ΔΕΝ ΞΕΡΟΥΜΕ»). */
export const coverageEras = {
  early: { period: '2008-2021', ...coverageOf('era', '2008-2021') },
  late: { period: '2022-2026', ...coverageOf('era', '2022-2026') },
};

/** Κάλυψη ανά μήνα του έτους, 01…12. Ιανουάριος 10,7 % · Αύγουστος 51,1 %. */
export const coverageByMonth: readonly { month: number; pctDays: number; nObs: number }[] =
  Array.from({ length: 12 }, (_, i) => {
    const key = String(i + 1).padStart(2, '0');
    const c = coverageOf('month_of_year', key);
    return { month: i + 1, pctDays: c.pctDays, nObs: c.nObs };
  });

/** Κάλυψη ανά έτος — εδώ φαίνεται η βουτιά του 2020 και το άλμα του 2022. */
export const coverageByYear: readonly { year: number; pctDays: number; nObs: number }[] =
  coverageRows
    .filter((r) => str(r, 'product') === 'l3s' && str(r, 'scope') === 'mychos' && str(r, 'period_type') === 'year')
    .map((r) => ({ year: Number(str(r, 'period')), pctDays: reqNum(r, 'pct_days'), nObs: reqNum(r, 'n_obs') }))
    .sort((a, b) => a.year - b.year);

/**
 * Η υποχρεωτική πρόταση της κάλυψης (§5.6) — γράφεται **αυτούσια**, ούτε καλύτερη ούτε χειρότερη.
 */
export const COVERAGE_SENTENCE =
  'Σε αυτό το σημείο υπάρχει πραγματική δορυφορική παρατήρηση στο 27 % των ημερών από το 2008 — '
  + 'τις υπόλοιπες τον δορυφόρο τον κρύβουν τα σύννεφα και η τιμή είναι υπολογισμένη, όχι μετρημένη.';

/** Η πρόταση skin ζει στο `skin.ts`. */
export { SKIN_SENTENCE } from './skin.ts';

// ───────────────────────────────────────────────────────────────────────────────
// 4. §2.19(β) — ο εποχικός κύκλος στο σημείο
// ───────────────────────────────────────────────────────────────────────────────

/** Τα ονόματα σειρών, αυτούσια από τα CSV (έχουν κόμματα — γι' αυτό ζουν μόνο εδώ). */
const S = {
  climHead: 'μυχός (1 km, pixel 409 m)',
  climArea: 'περιοχή μυχού (≤2 km)',
  climCell: 'r04c07 δορυφορικά (1 km μέσα στο κελί)',
  climModel: 'r04c07 μοντέλο (4,2 km, 1 m)',
  trHead: 'μυχός',
  trCell: 'r04c07 δορυφορικά',
  trHeadRep: 'μυχός (REP pixel 40.60797_22.91268)',
  trCellRep: 'r04c07 (REP pixel 40.45749_22.81259)',
} as const;

const climRows = readPattern(F.clim);
const coverRows4 = readPattern(F.cover4);

/** `analysis_error` του L4, **σε KELVIN** — 0,194 K στον μυχό, 0,179 στο κελί (§2.19 #2). */
const errK = (group: 'head' | 'head_area' | 'r04c07'): number =>
  reqNum(one(coverRows4, (r) => str(r, 'group') === group && str(r, 'month') === '0',
    `${F.cover4} group=${group} month=0`), 'l4_err_mean');

export const analysisErrorK = { head: errK('head'), cell: errK('r04c07') } as const;

export interface Cycle {
  /** Όλα L4 → **ΑΝΑΛΥΣΗ**, όλα με το `errorK` τους. */
  mean: SatValue; min: SatValue; max: SatValue; range: SatValue;
  dateMax: string; dateMin: string;
  /** Το εξομαλυμένο (31 ημερών) πλάτος — **άλλο μέγεθος**, δεν αντικαθιστά το `range`. */
  rangeSmooth31: number;
}

const cycle = (series: string, period: string, errorK: number): Cycle => {
  const r = one(climRows, (x) => str(x, 'series') === series && str(x, 'period') === period,
    `${F.clim} series=${series} period=${period}`);
  const of = (col: string) => analysis('l4', reqNum(r, col), `${F.clim}:${series}/${period}.${col}`, { errorK });
  return {
    mean: of('mean'), min: of('min'), max: of('max'), range: of('range'),
    dateMax: str(r, 'date_max'), dateMin: str(r, 'date_min'),
    rangeSmooth31: reqNum(r, 'range_smooth31'),
  };
};

/**
 * §2.19(β): ο μυχός έχει **μεγαλύτερο πλάτος** (16,18 °C έναντι 15,62) με **το ίδιο προϊόν και την
 * ίδια περίοδο** — αλλά ο ετήσιος μέσος είναι **πρακτικά ίδιος** (19,53 vs 19,54).
 * Η πρόταση που δεν αντιστρέφεται: **θερμότερος το καλοκαίρι, ψυχρότερος τον χειμώνα**, όχι
 * θερμότερος συνολικά.
 */
export const cycleHead = cycle(S.climHead, '2019-2025', analysisErrorK.head);
export const cycleCell = cycle(S.climCell, '2019-2025', analysisErrorK.cell);

const cycleRows = readPattern(F.cycle);
const PAIR_HEAD_MINUS_CELL = 'δορυφόρος μυχός 2019-2025 − δορυφόρος r04c07 2019-2025';

/**
 * Πόσο και **πότε** διαφέρουν οι δύο κύκλοι. Ίδιο προϊόν και στα δύο σημεία, άρα η διαφορά είναι
 * καθαρά η θέση: **+0,43 °C στις 24/07**, αρνητική στο τέλος του χρόνου.
 */
export const cycleContrast = (() => {
  const r = one(cycleRows, (x) => str(x, 'pair') === PAIR_HEAD_MINUS_CELL, `${F.cycle} ${PAIR_HEAD_MINUS_CELL}`);
  return {
    pair: PAIR_HEAD_MINUS_CELL,
    diffMean: reqNum(r, 'diff_mean'),
    diffMax: reqNum(r, 'diff_max'), diffMaxDate: str(r, 'diff_max_date'),
    diffMin: reqNum(r, 'diff_min'), diffMinDate: str(r, 'diff_min_date'),
    swing: reqNum(r, 'swing'),
    from: F.cycle,
  };
})();

const phaseRows = readPattern(F.phase);
const phase = (series: string) => one(phaseRows,
  (r) => str(r, 'cells') === 'inner_nearest_r04c07' && str(r, 'sample') === 'l4_days' && str(r, 'series') === series,
  `${F.phase} inner_nearest_r04c07/l4_days/${series}`);

/**
 * §5.6 κανόνας 1, το **μετρημένο** μέγεθος της διαφοράς skin ↔ 1 m: η ετήσια κορυφή του δορυφόρου
 * έρχεται **~4 ημέρες νωρίτερα** από του μοντέλου. **ΔΕΝ** παρουσιάζεται ως σφάλμα του μοντέλου.
 */
export const seasonalPhase = {
  satPeakDoy: reqNum(phase('l4_analysed'), 'peak_day_of_year'),
  modelPeakDoy: reqNum(phase('model_1.018m'), 'peak_day_of_year'),
  /** Αρνητικό = ο δορυφόρος **προηγείται**. */
  lagDays: reqNum(phase('l4_analysed'), 'peak_lag_vs_model_days'),
  from: F.phase,
};

const svmRows = readPattern(F.satVsModel);
const svm = (scope: string, key: string, product = 'l4') => one(svmRows,
  (r) => str(r, 'product') === product && str(r, 'cell_id') === MODEL_CELL.id
    && str(r, 'scope') === scope && str(r, 'key') === key,
  `${F.satVsModel} ${product}/${MODEL_CELL.id} ${scope}=${key}`);

/**
 * Το εποχικό bias που **παράγει μόνη της** η διαφορά φάσης: −0,81 °C τον Μάιο έως +0,83 °C τον
 * Σεπτέμβριο — **13×** τον ετήσιο μέσο (+0,129). Αναμενόμενο από τη διαφορά βάθους, **δεν αφαιρείται**.
 *
 * **ΠΡΟΣΗΜΟ, μία φορά:** `bias = ΜΟΝΤΕΛΟ − ΔΟΡΥΦΟΡΟΣ` (θετικό = το μοντέλο πιο ζεστό), όπως το
 * ορίζει το `tools/analysis/s2_sat_validation.py:127`.
 *
 * **ΔΥΟ ΔΙΑΦΟΡΕΤΙΚΑ r — να μη μπουν ποτέ στην ίδια πρόταση.** Το `rAnom` εδώ είναι η συσχέτιση των
 * **ανωμαλιών** μοντέλου↔L4 **στο ίδιο κελί, μέσα σε έναν μήνα** (`s2_sat_vs_model.csv`). Το
 * 0,82–0,87 έναντι 0,94–0,95 του `independence` βγαίνει από **άλλο αρχείο και άλλον ορισμό**
 * (`s2_independence.csv`) και είναι το επιχείρημα της **εξάρτησης** — δεν συγκρίνονται.
 */
export const skinBias = {
  annual: reqNum(svm('ALL', '0'), 'bias'),
  annualRmse: reqNum(svm('ALL', '0'), 'rmse'),
  annualRAnom: reqNum(svm('ALL', '0'), 'r_anom'),
  may: reqNum(svm('month', '5'), 'bias'),
  september: reqNum(svm('month', '9'), 'bias'),
  byMonth: Array.from({ length: 12 }, (_, i) => {
    const r = svm('month', String(i + 1));
    return {
      month: i + 1,
      bias: reqNum(r, 'bias'),
      /** Ολικό RMSE του μήνα. Όπου RMSE ≈ |bias|, το σφάλμα είναι **δομή**, όχι διασπορά. */
      rmse: reqNum(r, 'rmse'),
      /** Συσχέτιση **ανωμαλιών** μέσα στον μήνα — όχι το r του `independence` (δες παραπάνω). */
      rAnom: reqNum(r, 'r_anom'),
      n: reqNum(r, 'n'),
    };
  }),
  from: F.satVsModel,
};

// ───────────────────────────────────────────────────────────────────────────────
// 5. §2.19(γ) — κατώφλια. Όλα L4 = ΑΝΑΛΥΣΗ, όλα ΚΑΤΩ ΟΡΙΟ.
// ───────────────────────────────────────────────────────────────────────────────

const threshRows = readPattern(F.thresh);
const THRESH_YEARS = { first: 2008, last: 2025 } as const;
const RECENT_DECADE = { first: 2016, last: 2025 } as const;

export interface ThresholdSummary {
  series: string;
  thresholdC: number;
  /** Μέσες ημέρες/έτος 2008–2025. **ΚΑΤΩ ΟΡΙΟ** — μία ημερήσια τιμή, όχι η απογευματινή κορυφή. */
  meanDaysPerYear: SatValue;
  /** Το ίδιο, για τη δεκαετία 2016–2025. */
  meanDaysPerYearRecent: SatValue;
  maxDays: number;
  maxDaysYears: readonly number[];
  /** Η μέγιστη ημερήσια τιμή L4 σε όλη την περίοδο. */
  maxSst: SatValue;
  /** Τα έτη με **τουλάχιστον μία** ημέρα πάνω από το κατώφλι. */
  yearsExceeded: readonly number[];
  nYears: number;
}

/**
 * Το `analysis_error` της σειράς — **ρητά**, όχι με εικασία. Κάθε ομάδα pixel έχει δικό της
 * (μυχός 0,194 K · κελί 0,179 K · περιοχή ≤2 km 0,193 K): μια σιωπηλή προεπιλογή θα κολλούσε λάθος
 * αβεβαιότητα σε σωστό αριθμό, που είναι χειρότερο από build που σπάει (docs/80 §6 κανόνας 2).
 */
const seriesErrorK = (series: string): number => {
  if (series === S.trHead) return analysisErrorK.head;
  if (series === S.trCell) return analysisErrorK.cell;
  throw new Error(`sat: άγνωστη σειρά «${series}» — δεν ξέρω το analysis_error της (${F.cover4})`);
};

const thresholdSummary = (series: string, thresholdC: number): ThresholdSummary => {
  const errorK = seriesErrorK(series);
  const sel = threshRows.filter((r) => {
    const y = reqNum(r, 'year');
    return str(r, 'series') === series && reqNum(r, 'threshold_c') === thresholdC
      && y >= THRESH_YEARS.first && y <= THRESH_YEARS.last;
  });
  const want = THRESH_YEARS.last - THRESH_YEARS.first + 1;
  if (sel.length !== want) {
    throw new Error(`${F.thresh}: περίμενα ${want} έτη για «${series}» @ ${thresholdC} °C, βρήκα ${sel.length}`);
  }
  const days = sel.map((r) => reqNum(r, 'l4_days'));
  const recent = sel.filter((r) => reqNum(r, 'year') >= RECENT_DECADE.first).map((r) => reqNum(r, 'l4_days'));
  const maxDays = Math.max(...days);
  const src = `${F.thresh}:${series}@${thresholdC}`;
  const mean = (xs: number[]) => xs.reduce((a, b) => a + b, 0) / xs.length;
  return {
    series, thresholdC,
    meanDaysPerYear: analysis('l4', mean(days), `${src}.l4_days(${THRESH_YEARS.first}-${THRESH_YEARS.last})`,
      { isLowerBound: true, errorK, n: sel.length }),
    meanDaysPerYearRecent: analysis('l4', mean(recent), `${src}.l4_days(${RECENT_DECADE.first}-${RECENT_DECADE.last})`,
      { isLowerBound: true, errorK, n: recent.length }),
    maxDays,
    maxDaysYears: sel.filter((r) => reqNum(r, 'l4_days') === maxDays).map((r) => reqNum(r, 'year')),
    maxSst: analysis('l4', Math.max(...sel.map((r) => reqNum(r, 'l4_max'))), `${src}.l4_max`, { errorK }),
    yearsExceeded: sel.filter((r) => reqNum(r, 'l4_days') > 0).map((r) => reqNum(r, 'year')),
    nYears: sel.length,
  };
};

/** Ο μυχός: 26 °C **τουλάχιστον** 65,5 ημ./έτος · 28 °C 13,1 · 30 °C **ποτέ πριν το 2021**. */
export const thresholdsHead = {
  t26: thresholdSummary(S.trHead, 26),
  t28: thresholdSummary(S.trHead, 28),
  t30: thresholdSummary(S.trHead, 30),
};

/** Το κελί με το ίδιο προϊόν: 8,9 ημέρες ≥ 28 °C και **ποτέ** 30 (μέγιστο 29,71). */
export const thresholdsCell = {
  t26: thresholdSummary(S.trCell, 26),
  t28: thresholdSummary(S.trCell, 28),
  t30: thresholdSummary(S.trCell, 30),
};

const threshRepRows = readPattern(F.threshRep);
const REP_DONOR = { donor: 'rep_2km', px: '40.60797_22.91268' } as const;

/**
 * Διασταύρωση με **δεύτερο, επανεπεξεργασμένο** προϊόν (REP 5 km, 39 έτη): ποτέ 30 °C πριν —
 * τους περνά **2021 (30,12)** και **2024 (30,19)**, δηλαδή 2 από τα 3 έτη του UHR.
 */
export const thresholdsRepCheck = (() => {
  const sel = threshRepRows.filter((r) => str(r, 'donor') === REP_DONOR.donor && str(r, 'px') === REP_DONOR.px);
  if (sel.length === 0) throw new Error(`${F.threshRep}: καμία γραμμή για ${REP_DONOR.donor}/${REP_DONOR.px}`);
  const over = sel.filter((r) => reqNum(r, 'days_ge_30') > 0);
  return {
    donor: REP_DONOR.donor, px: REP_DONOR.px, nYears: sel.length,
    yearFirst: Math.min(...sel.map((r) => reqNum(r, 'year'))),
    yearLast: Math.max(...sel.map((r) => reqNum(r, 'year'))),
    yearsOver30: over.map((r) => ({
      year: reqNum(r, 'year'),
      maxSst: analysis('rep', reqNum(r, 'max_sst'), `${F.threshRep}:${REP_DONOR.px}/${str(r, 'year')}.max_sst`),
      daysGe30: analysis('rep', reqNum(r, 'days_ge_30'), `${F.threshRep}:${REP_DONOR.px}/${str(r, 'year')}.days_ge_30`,
        { isLowerBound: true }),
    })),
    maxSstEver: analysis('rep', Math.max(...sel.map((r) => reqNum(r, 'max_sst'))), `${F.threshRep}:${REP_DONOR.px}.max_sst`),
  };
})();

// ───────────────────────────────────────────────────────────────────────────────
// 6. §2.19(δ) + §2.5 #4 — οι τάσεις. ΟΧΙ «ανεξάρτητη επικύρωση».
// ───────────────────────────────────────────────────────────────────────────────

const trendRows = readPattern(F.satTrend);

export interface SatTrend {
  series: string; kind: string; period: string; yearFirst: number; yearLast: number; n: number;
  /** °C ανά δεκαετία, ίδια μέθοδος με το §2.5 (OLS σε ετήσιους μέσους, CI με `n_eff`). */
  slopeDec: number; ciLoDec: number; ciHiDec: number; pAr1: number;
  tsSlopeDec: number; kendallTau: number;
  from: string;
}

const satTrend = (series: string, period: string): SatTrend => {
  const r = one(trendRows, (x) => str(x, 'series') === series && str(x, 'period') === period,
    `${F.satTrend} series=${series} period=${period}`);
  // Η στήλη `kind` του CSV γράφει το REP «L4 REP 5 km — ΠΑΡΕΜΒΟΛΗ»· το λεξιλόγιο του site το λέει
  // ΑΝΑΛΥΣΗ (`PRODUCT_LABEL.rep`, `badge.ts` PRODUCT_EL.REP). Το /method τύπωνε την ωμή στήλη — άλλη λέξη για
  // το ίδιο προϊόν (audit vocab 2026-09-13). Αντιστοίχιση ΕΔΩ, τα νούμερα του CSV δεν αγγίζονται.
  const rawKind = str(r, 'kind');
  const kind = rawKind === 'ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ (L4 REP 5 km — ΠΑΡΕΜΒΟΛΗ)'
    ? `ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ, ${PRODUCT_LABEL.rep}` : rawKind;
  if (/ΠΑΡΕΜΒΟΛΗ/.test(kind)) throw new Error(`${F.satTrend}: άγνωστη ετικέτα kind «${rawKind}» — πρόσθεσε αντιστοίχιση`);
  return {
    series, kind, period,
    yearFirst: reqNum(r, 'year_first'), yearLast: reqNum(r, 'year_last'), n: reqNum(r, 'n'),
    slopeDec: reqNum(r, 'slope_dec'), ciLoDec: reqNum(r, 'ci_lo_dec'), ciHiDec: reqNum(r, 'ci_hi_dec'),
    pAr1: reqNum(r, 'p_ar1'), tsSlopeDec: reqNum(r, 'ts_slope_dec'), kendallTau: reqNum(r, 'kendall_tau'),
    from: `${F.satTrend}:${series}/${period}`,
  };
};

/**
 * Το εύρος **+0,41 … +0,45 °C/δεκαετία** που γράφεται στο §2.5 και στο §1.2 είναι **αυτό**:
 * κάτω άκρο το κοντινότερο REP pixel, πάνω άκρο ο μέσος των REP pixel στο αποτύπωμα του μοντέλου.
 * Έναντι **+0,492** του μοντέλου, με **CI που επικαλύπτονται**.
 */

export const trends = {
  modelR04c07: satTrend('model_r04c07', '1987-2025'),
  repNearest44: satTrend('rep_nearest_to_r04c07', '1982-2025'),
  repNearest39: satTrend('rep_nearest_to_r04c07', '1987-2025'),
  repFootprint39: satTrend('rep_model_footprint_mean', '1987-2025'),
  repFootprint44: satTrend('rep_model_footprint_mean', '1982-2025'),
  repBbox44: satTrend('rep_all_bbox_mean', '1982-2025'),
  /** Το νερό **βόρεια** του μοντέλου — ο μυχός, που το MEDSEA δεν έχει — θερμαίνεται **λιγότερο**. */
  repNorthOfModel44: satTrend('rep_north_of_model_mean', '1982-2025'),
  /** Η υπολειπόμενη διαφορά μοντέλου − δορυφόρου. */
  diffNearest39: satTrend('diff_model_r04c07_minus_rep_nearest', '1987-2025'),
  /** …που **μηδενίζεται μετά το 2008** απέναντι στο L4 1 km. */
  diffL4After2008: satTrend('diff_model_r04c07_minus_l4_1km_same_cell', '2008-2025'),
};

/**
 * Το εύρος του δορυφόρου, υπολογισμένο — όχι γραμμένο. Κάτω άκρο / πάνω άκρο των τεσσάρων REP σειρών
 * που δίνει το §2.19(δ) ως «+0,41 … +0,45».
 */
export const satTrendRange = (() => {
  const xs = [trends.repNearest44, trends.repNearest39, trends.repFootprint39, trends.repFootprint44]
    .map((t) => t.slopeDec);
  return { lo: Math.min(...xs), hi: Math.max(...xs), n: xs.length };
})();

const stepRows = readPattern(F.diffStep);

/**
 * §2.5 #4: η διαφορά **+0,074 °C/δεκ.** περιγράφεται **εξίσου καλά** ως **μετατόπιση στάθμης** στο
 * πρώιμο δορυφορικό αρχείο — με seam 2002 ή 2007 η κλίση της διαφοράς πέφτει στο +0,036/+0,039 και
 * παύει να ξεχωρίζει από το μηδέν (p ≈ 0,42).
 *
 * **ΟΧΙ «το μοντέλο ζεσταίνεται 15 % γρηγορότερα».** Η διατύπωση αυτή δεν επιβιώνει αυτού του τεστ.
 */
export const diffStepOrTrend = (['2002', '2007'] as const).map((seam) => {
  const r = one(stepRows, (x) => str(x, 'series') === 'diff_model_r04c07_minus_rep_nearest' && str(x, 'seam') === seam,
    `${F.diffStep} seam=${seam}`);
  return {
    seam: Number(seam), n: reqNum(r, 'n'),
    slopeAfterStepDec: reqNum(r, 'b_dec'), pSlope: reqNum(r, 'p_b'),
    stepC: reqNum(r, 'step_c'), pStep: reqNum(r, 'p_c'),
    from: `${F.diffStep}:seam=${seam}`,
  };
});

const indepRows = readPattern(F.independence);
const indep = (cellId: string, pair: string) => reqNum(
  one(indepRows, (r) => str(r, 'cell_id') === cellId && str(r, 'pair') === pair,
    `${F.independence} ${cellId}/${pair}`), 'r_anom');

/**
 * **ΟΧΙ «ανεξάρτητη επικύρωση».** Το MEDSEA **δεν είναι free-running**: η επιφάνειά του περιορίζεται
 * από δορυφορικό L4 SST — είναι **μερικώς εξαρτημένο παρατηρησιακό προϊόν**.
 *
 * Το μετρήσαμε αντί να το υποθέσουμε: r ανωμαλιών μοντέλου↔δορυφόρου **0,82–0,87** έναντι
 * **0,94–0,95** του ζεύγους L3S↔L4. Το μοντέλο κρατά δική του ημερήσια διακύμανση — **αλλά αυτό δεν
 * αποκλείει relaxation με μεγάλη σταθερά χρόνου.** Πραγματικά ανεξάρτητος έλεγχος θέλει **in-situ**.
 */
export const independence = {
  cell: {
    modelVsL3s: indep(MODEL_CELL.id, 'model~l3s'),
    modelVsL4: indep(MODEL_CELL.id, 'model~l4'),
    l3sVsL4: indep(MODEL_CELL.id, 'l3s~l4'),
  },
  median37: {
    modelVsL3s: indep('MEDIAN37', 'model~l3s'),
    modelVsL4: indep('MEDIAN37', 'model~l4'),
    l3sVsL4: indep('MEDIAN37', 'l3s~l4'),
  },
  from: F.independence,
};

const trend4Rows = readPattern(F.trends4);
const headTrend = (series: string, yearFirst: number) => {
  const r = one(trend4Rows, (x) => str(x, 'series') === series && reqNum(x, 'year_first') === yearFirst,
    `${F.trends4} series=${series} year_first=${yearFirst}`);
  return {
    series, product: str(r, 'product'),
    yearFirst: reqNum(r, 'year_first'), yearLast: reqNum(r, 'year_last'), n: reqNum(r, 'n'),
    slopeDec: reqNum(r, 'slope_dec'), ciLoDec: reqNum(r, 'ci_lo_dec'), ciHiDec: reqNum(r, 'ci_hi_dec'),
    pAr1: reqNum(r, 'p_ar1'),
    from: `${F.trends4}:${series}/${yearFirst}`,
  };
};

/**
 * **Η τάση ΣΤΟΝ ΜΥΧΟ από τα 18 έτη του 1 km ΔΕΝ κρίνεται:** UHR +0,448 (p = 0,0022) έναντι REP
 * +0,316 (p = 0,056) στο **ίδιο σημείο και ίδιο παράθυρο** — τα δύο προϊόντα διαφωνούν στο αν είναι
 * καν ανιχνεύσιμη. **Ο αριθμός που λέγεται είναι η 44ετία: +0,37 °C ανά δεκαετία.**
 */
export const headTrends = {
  uhr18: headTrend(S.trHead, 2008),
  rep18: headTrend(S.trHeadRep, 2008),
  /** ΑΥΤΟΣ λέγεται. */
  rep44: headTrend(S.trHeadRep, 1982),
  cellUhr18: headTrend(S.trCell, 2008),
  cellRep44: headTrend(S.trCellRep, 1982),
};

// ───────────────────────────────────────────────────────────────────────────────
// 7. §2.21 — πόσο διαφέρει ο μυχός από το κελί. Και ο ΣΚΛΗΡΟΣ ΚΑΝΟΝΑΣ του §5.6.2.
// ───────────────────────────────────────────────────────────────────────────────

const reprRows = readPattern(F.repr);

const reprRow = (pair: string, product: string, scope: string) => one(reprRows,
  (r) => str(r, 'pair') === pair && str(r, 'product') === product && str(r, 'scope') === scope,
  `${F.repr} ${pair}/${product}/${scope}`);

export interface Difference {
  pair: string;
  n: number;
  /** **Μέση ΑΠΟΛΥΤΗ** διαφορά. Ο σκέτος μέσος βγάζει ~μηδέν και θα έδειχνε το μοντέλο σωστό. */
  mad: SatValue;
  madCiLo: number | null; madCiHi: number | null;
  /** Ο **προσημασμένος** μέσος — μόνο αυτός κλείνει την ταυτότητα της αποσύνθεσης. */
  mean: number;
  rmse: number; min: number; max: number;
  /**
   * **Μπαίνει το ΜΟΝΤΕΛΟ μέσα σε αυτόν τον αριθμό;** Το §2.21 φέρει σήμανση
   * **ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ (+ ΜΟΝΤΕΛΟ)**, όχι σκέτο ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ — και δεν είναι το ίδιο
   * για όλες τις σειρές. Ο κανόνας διαβάζεται από το `pair` του CSV: δεξιά `model_cell` σημαίνει
   * `thetao` του μοντέλου· δεξιά `model_px` σημαίνει το **δορυφορικό pixel 1 km** μέσα στο κελί,
   * δηλαδή καθαρή απόσταση. Ο όρος ΜΕΘΟΔΟΥ (0,72 °C) **μπλέκει** skin/bulk με σφάλμα του μοντέλου
   * (§2.21 #1) — μια κάρτα που τον δείχνει με badge σκέτου δορυφόρου λέει λάθος πράγμα.
   */
  involvesModel: boolean;
}

/**
 * Μόνο L3S (ωμό ή `adjusted`): **το νούμερο του §2.21 δεν βγαίνει από L4** (§2.21 #4). Ό,τι
 * χρειάζεται τιμή L4 από αυτό το CSV το χτίζει ρητά το `l4ErasesContrast`, με τη σήμανση ΑΝΑΛΥΣΗ.
 */
const difference = (pair: string, product: 'L3S' | 'L3S_adj', scope: string): Difference => {
  const r = reprRow(pair, product, scope);
  const src = `${F.repr}:${pair}/${product}/${scope}`;
  return {
    pair, n: reqNum(r, 'n'),
    mad: obs(reqNum(r, 'mad'), `${src}.mad`),
    madCiLo: numOf(r, 'mad_ci_lo'), madCiHi: numOf(r, 'mad_ci_hi'),
    mean: reqNum(r, 'mean'), rmse: reqNum(r, 'rmse'),
    min: reqNum(r, 'min'), max: reqNum(r, 'max'),
    involvesModel: pair.includes('model_cell'),
  };
};

/**
 * **ΤΟ ΝΟΥΜΕΡΟ.** Το κελί του μοντέλου διαφέρει από το σημείο μας κατά **0,86 °C** κατά μέσο όρο
 * (L3S, 1.511 ημέρες, CI 0,78–0,96 με moving-block bootstrap 30 ημερών).
 *
 * **ΑΠΑΓΟΡΕΥΣΗ (§2.21):** δεν μετατρέπεται σε **διόρθωση**. Δεν προστίθεται 0,86 °C στη σειρά του
 * μοντέλου για να «γίνει» σειρά του μυχού. Είναι μέγεθος **σφάλματος αντιπροσωπευτικότητας** —
 * δηλαδή ο λόγος για τον οποίο χρειάζεται μέτρηση στη Νέα Παραλία, όχι υποκατάστατό της.
 */
export const diffTotal = difference('inner_px−model_cell@paired', 'L3S', 'all');

/** «Πόσο κοστίζουν τα 19,5 km»: ο **ΧΩΡΙΚΟΣ** όρος, 0,58 °C. Ίδιο προϊόν στα δύο σημεία. */
export const diffSpatial = difference('inner_px−model_px', 'L3S', 'all');

/** «Πόσο κοστίζει ο αγωγός»: ο όρος **ΜΕΘΟΔΟΥ**, 0,72 °C — skin-vs-1 m **συν** σφάλμα μοντέλου. */
export const diffMethod = difference('model_px−model_cell@paired', 'L3S', 'all');

/** Ισοσταθμισμένο ανά μήνα → **1,08 °C**. Γι' αυτό το 0,86 δίνεται ως **συντηρητικό**. */
export const diffTotalMonthBalanced = difference('inner_px−model_cell@paired', 'L3S', 'month_balanced');

/** Με `adjusted_sea_surface_temperature` ο ΧΩΡΙΚΟΣ πέφτει στο **0,46 °C** — αβεβαιότητα μεθόδου. */
export const diffSpatialAdjusted = difference('inner_px−model_px', 'L3S_adj', 'all');

/**
 * **Τα τρία MAD ΔΕΝ αθροίζονται** (0,58 + 0,72 = 1,30 > 0,86). Η αποσύνθεση κλείνει **μόνο** στους
 * προσημασμένους μέσους, στις ίδιες 1.511 ημέρες: ΣΥΝΟΛΟ −0,370 = ΧΩΡΙΚΟΣ +0,063 + ΜΕΘΟΔΟΥ −0,433.
 */
export const decomposition = (() => {
  const total = reqNum(reprRow('inner_px−model_cell@paired', 'L3S', 'all'), 'mean');
  const spatial = reqNum(reprRow('inner_px−model_px@paired', 'L3S', 'all'), 'mean');
  const method = reqNum(reprRow('model_px−model_cell@paired', 'L3S', 'all'), 'mean');
  const residual = total - (spatial + method);
  if (Math.abs(residual) > 1e-3) {
    throw new Error(`${F.repr}: η ταυτότητα της αποσύνθεσης δεν κλείνει (υπόλοιπο ${residual.toFixed(5)})`);
  }
  return { total, spatial, method, residual, n: reqNum(reprRow('inner_px−model_cell@paired', 'L3S', 'all'), 'n'), from: F.repr };
})();

/** Εποχή — **εδώ ζει το σφάλμα**: Δεκ −1,87 … Μάι +1,02 (προσημασμένος μέσος του ΣΥΝΟΛΟΥ). */
export const diffTotalByMonth: readonly { month: number; mean: number; mad: number; n: number }[] =
  Array.from({ length: 12 }, (_, i) => {
    const r = reprRow('inner_px−model_cell@paired', 'L3S', `m${String(i + 1).padStart(2, '0')}`);
    return { month: i + 1, mean: reqNum(r, 'mean'), mad: reqNum(r, 'mad'), n: reqNum(r, 'n') };
  });

const diagRows = readPattern(F.diag);

/** Μία μετρική του `s3_diagnostics.csv` — σχήμα `metric,value`, μία γραμμή ανά μετρική. */
function diagnostic(metric: string): number {
  return reqNum(one(diagRows, (r) => str(r, 'metric') === metric, `${F.diag} metric=${metric}`), 'value');
}
/** Το ίδιο, αλλά για μετρικές που το script αφήνει **κενές** όταν δεν ορίζονται. */
function diagnosticOrNull(metric: string): number | null {
  return numOf(one(diagRows, (r) => str(r, 'metric') === metric, `${F.diag} metric=${metric}`), 'value');
}

/**
 * **Ο ΣΚΛΗΡΟΣ ΚΑΝΟΝΑΣ (§5.6 κανόνας 2).** Χωρική αντίθεση μυχού ↔ μεσο-κόλπου βγαίνει **ΜΟΝΟ από
 * L3S**. Αυτή είναι η **μοναδική** πόρτα προς τέτοιον αριθμό, και **σπάει** για L4 και για REP.
 *
 * Δεν είναι σχόλιο: το `sat.test.ts` απαιτεί την εξαίρεση.
 */
export function spatialContrast(product: SatProduct): SatValue {
  if (product !== 'l3s') {
    throw new Error(
      `sat: χωρική αντίθεση ΜΟΝΟ από L3S (docs/24 §5.6 κανόνας 2) — ζητήθηκε «${product}» (${PRODUCT_LABEL[product]}). `
      + 'Η optimal interpolation του L4 σβήνει τον μυχό κατά ~35 %· δες το l4ErasesContrast για την απόδειξη.',
    );
  }
  return diffSpatial.mad;
}

/**
 * Η **απόδειξη** του παραπάνω κανόνα — όχι πηγή χωρικής αντίθεσης, αλλά μέτρηση του πόσο τη σβήνει
 * το L4: στις **ίδιες** ημέρες που υπάρχει παρατήρηση, το L4 δείχνει 0,37 έναντι 0,58 °C του L3S
 * (Ιανουάριος 0,69 έναντι 1,20). Η υπογραφή είναι η διασπορά της διαφοράς δύο **γειτονικών** pixel.
 */
export const l4ErasesContrast = (() => {
  const l4All = reprRow('inner_px−model_px@L4_on_L3S_days', 'L4', 'all');
  const l4Jan = reprRow('inner_px−model_px@L4_on_L3S_days', 'L4', 'm01');
  const l3sJan = reprRow('inner_px−model_px', 'L3S', 'm01');
  const l4JanAllDays = reprRow('inner_px−model_px', 'L4', 'm01');
  const madL4 = reqNum(l4All, 'mad');
  const madL3s = diffSpatial.mad.value;
  const l4v = (v: number, what: string) =>
    analysis('l4', v, `${F.repr}:${what}`, { errorK: analysisErrorK.head });
  return {
    /**
     * Στις ίδιες ημέρες: MAD του L4 έναντι MAD του L3S. **Οι τιμές L4 εδώ είναι `SatValue` με
     * kind = ΑΝΑΛΥΣΗ** — καμία σελίδα δεν μπορεί να τις τυπώσει χωρίς να ξέρει ότι είναι παρεμβολή.
     */
    l4Mad: l4v(madL4, 'inner_px−model_px@L4_on_L3S_days/L4/all.mad'),
    l3sMad: diffSpatial.mad,
    erasedFraction: 1 - madL4 / madL3s,
    january: {
      l4Mad: l4v(reqNum(l4Jan, 'mad'), 'inner_px−model_px@L4_on_L3S_days/L4/m01.mad'),
      l3sMad: obs(reqNum(l3sJan, 'mad'), `${F.repr}:inner_px−model_px/L3S/m01.mad`),
    },
    /**
     * §2.21 #2: το L3S βλέπει **μόνο ξάστερες ημέρες, και δεν είναι τυχαίες**. Το ίδιο το L4 δείχνει
     * τον Ιανουάριο −0,09 °C σε **όλες** τις ημέρες αλλά −0,66 °C στις ημέρες **με** L3S.
     */
    januaryMeanAllDays: l4v(reqNum(l4JanAllDays, 'mean'), 'inner_px−model_px/L4/m01.mean'),
    januaryMeanOnL3sDays: l4v(reqNum(l4Jan, 'mean'), 'inner_px−model_px@L4_on_L3S_days/L4/m01.mean'),
    /** Η υπογραφή: διασπορά διαφοράς γειτονικών pixel — 0,031 στο L4 έναντι 0,166 στο L3S. */
    adjacentSdL4: diagnostic('L4_adjacent_pixel_diff_sd'),
    adjacentSdL3s: diagnostic('L3S_adjacent_pixel_diff_sd'),
    from: F.repr,
  };
})();

/** Θόρυβος ανάκτησης, analysis_error και οι αποστάσεις αποσυσχέτισης — όλα από το ίδιο CSV. */
export const diagnostics = {
  l3sPixelNoise: diagnostic('L3S_pixel_noise_est'),
  l4PixelNoise: diagnostic('L4_pixel_noise_est'),
  l3sAdjacentSd: diagnostic('L3S_adjacent_pixel_diff_sd'),
  l4AdjacentSd: diagnostic('L4_adjacent_pixel_diff_sd'),
  analysisErrorInnerK: diagnostic('l4_analysis_error_inner'),
  analysisErrorModelPxK: diagnostic('l4_analysis_error_model_px'),
  /** ΠΑΓΙΔΑ β: το `pct_days` του r04c07 έχει τρεις σωστές τιμές· αυτή είναι **η δική του**. */
  availL3sInner: diagnostic('avail_L3S_inner'),
  availL3sModelPx: diagnostic('avail_L3S_model_px'),
  /** r < 0,9 στα ~16 km (μέσος ανά ζώνη 2 km)· το πρώτο **μεμονωμένο** pixel στα 11,7 km. */
  rBinnedCross09Km: diagnostic('r_l3s_binned_cross_0.9_km'),
  rFirstBelow09Km: diagnostic('r_l3s_first_below_0.9_km'),
  /** Στο L4 το r **δεν πέφτει ποτέ** κάτω από 0,9 μέσα στο bbox (κενή τιμή = δεν ορίζεται). */
  rL4BinnedCross09Km: diagnosticOrNull('r_l4_binned_cross_0.9_km'),
  from: F.diag,
};

const decorrRows = readPattern(F.decorr);
const decorrPoint = (key: 'model_px' | 'buoy_px' | 'inner_px') => {
  const r = one(decorrRows, (x) => str(x, 'point') === key, `${F.decorr} point=${key}`);
  return { point: key, distKm: reqNum(r, 'dist_km'), rL3s: reqNum(r, 'r_l3s'), rL4: reqNum(r, 'r_l4'), nL3s: reqNum(r, 'n_l3s') };
};

/** Το όριο της λεκάνης: **βόρεια των 40,55 N** (§2.21). */
const BASIN_LAT = 40.55;

/**
 * Πόσο κοντά πρέπει να είναι μια μέτρηση. Στο r04c07 (19,5 km) **r = 0,87**, στη σημαδούρα ΠΚΜ
 * (41,2 km) **0,83**. Αλλά **ΟΛΗ η λεκάνη του μυχού** μένει πάνω από **0,894** (διάμεσος 0,935) —
 * δηλαδή οποιοδήποτε σημείο μέσα στη λεκάνη «λέει» κάτι για τη Νέα Παραλία.
 */
export const decorrelation = {
  modelPx: decorrPoint('model_px'),
  buoyPx: decorrPoint('buoy_px'),
  basin: (() => {
    const rs = decorrRows
      .filter((r) => numOf(r, 'r_l3s') !== null && reqNum(r, 'lat') > BASIN_LAT)
      .map((r) => reqNum(r, 'r_l3s'));
    if (rs.length === 0) throw new Error(`${F.decorr}: κανένα pixel βόρεια των ${BASIN_LAT} N`);
    return { latAbove: BASIN_LAT, nPixels: rs.length, min: Math.min(...rs), median: median(rs) };
  })(),
  /** Έξω από τη λεκάνη, στην **ίδια** ζώνη 15–25 km, η διάμεσος πέφτει στο 0,86. */
  outsideBasin15to25: (() => {
    const rs = decorrRows
      .filter((r) => numOf(r, 'r_l3s') !== null && reqNum(r, 'lat') <= BASIN_LAT
        && reqNum(r, 'dist_km') >= 15 && reqNum(r, 'dist_km') <= 25)
      .map((r) => reqNum(r, 'r_l3s'));
    if (rs.length === 0) throw new Error(`${F.decorr}: κανένα pixel στη ζώνη 15–25 km έξω από τη λεκάνη`);
    return { nPixels: rs.length, median: median(rs) };
  })(),
  from: F.decorr,
};

const skillRows = readPattern(F.skill);
const skillOf = (predictor: string, daySet = 'common_days', product = 'L3S') => {
  const r = one(skillRows, (x) => str(x, 'product') === product && str(x, 'day_set') === daySet && str(x, 'predictor') === predictor,
    `${F.skill} ${product}/${daySet}/${predictor}`);
  return {
    predictor, distKm: reqNum(r, 'dist_km'), n: reqNum(r, 'n'), r: reqNum(r, 'r'),
    rmseAnomPred: reqNum(r, 'rmse_anom_pred'), rmseNoSkill: reqNum(r, 'rmse_no_skill'),
    skillVsClimatology: reqNum(r, 'skill_vs_climatology'),
    from: `${F.skill}:${product}/${daySet}/${predictor}`,
  };
};

/**
 * Η σημαδούρα ΠΚΜ — **δύο απαντήσεις, όχι μία**. (α) Ως **υποκατάστατο** του μυχού δεν προσφέρει
 * τίποτα: στα 41 km δεν είναι καλύτερη από αυτό που ήδη έχουμε (RMSE 0,71 έναντι 0,68 του κελιού).
 * (β) Ως **in-situ αναφορά** είναι το μόνο πράγμα που μπορεί να σπάσει τον όρο ΜΕΘΟΔΟΥ (0,72 °C).
 */
export const buoySkill = {
  buoy: skillOf('buoy_px_sat'),
  modelCell: skillOf('model_cell_thetao'),
  modelPx: skillOf('model_px_sat'),
};

// ───────────────────────────────────────────────────────────────────────────────
// 8. §2.20 — Πρόβλεψη. ΣΕΛΙΔΑ ΜΕΘΟΔΟΥ ΜΟΝΟ: καμία τιμή σε δημόσια κάρτα.
// ───────────────────────────────────────────────────────────────────────────────

/**
 * **ΟΙ ΔΥΟ ΠΙΝΑΚΕΣ ΔΕΝ ΣΥΓΚΡΙΝΟΝΤΑΙ ΜΕΤΑΞΥ ΤΟΥΣ** (§2.20). Ο Α βαθμολογεί απέναντι στην **ΑΝΑΛΥΣΗ
 * L4**, ο Β απέναντι στην **ΠΑΡΑΤΗΡΗΣΗ L3S skin** — δύο διαφορετικές μετρικές, δύο διαφορετικά
 * παράθυρα ετών. Κάθε νικητής κρίνεται **μόνο μέσα στη στήλη του**.
 */
export const FORECAST_WARNING =
  'ΔΕΝ ΣΥΓΚΡΙΝΟΝΤΑΙ ΜΕΤΑΞΥ ΤΟΥΣ: ο Α βαθμολογείται απέναντι στην ανάλυση L4, ο Β απέναντι στην '
  + 'παρατήρηση L3S skin. Κάθε νικητής κρίνεται μόνο μέσα στη στήλη του, απέναντι στο δικό της δάπεδο.';

const f1Rows = readPattern(F.f1);
const F1_KEY = { target_pixel: 'r37c52', history_product: 'l4', scored_on: 'l3s', truth: 'l4', period_type: 'ALL' } as const;
const HORIZONS = [1, 3, 7, 14] as const;

export interface BaselineScore {
  model: string; horizonD: number; n: number; period: string;
  mae: number; rmse: number; ssMae: number;
  crps: number | null; coverage90: number | null;
}

const f1Score = (model: string, horizonD: number): BaselineScore => {
  const r = one(f1Rows, (x) => Object.entries(F1_KEY).every(([k, v]) => str(x, k) === v)
    && str(x, 'model') === model && reqNum(x, 'horizon_d') === horizonD,
    `${F.f1} model=${model} h=${horizonD}`);
  return {
    model, horizonD, n: reqNum(r, 'n'), period: str(r, 'period'),
    mae: reqNum(r, 'mae'), rmse: reqNum(r, 'rmse'), ssMae: reqNum(r, 'ss_mae'),
    crps: numOf(r, 'crps'), coverage90: numOf(r, 'coverage90'),
  };
};

/** Πίνακας Α — ο πήχης. **truth = L4 (ΑΝΑΛΥΣΗ)**, test years 2012–2025. */
export const baselineTable = {
  truth: 'l4' as const,
  scoredOn: 'l3s' as const,
  damped: HORIZONS.map((h) => f1Score('damped_anomaly_trend', h)),
  persistence: HORIZONS.map((h) => f1Score('persistence', h)),
  climatology: HORIZONS.map((h) => f1Score('climatology', h)),
  from: F.f1,
};

const f2Rows = readPattern(F.f2);

export interface ForecastScore {
  model: string; kind: string; tier: number; horizonD: number; n: number; years: string;
  mae: number; bestBaselineMae: number; bestBaseline: string;
  yearsWon: number | null; yearsTested: number | null;
  medianGainPct: number | null; signTestP: number | null; maeGainC: number | null;
  /** `shadow_*` = **δεν βγαίνει σε κοινό**. Το `23` §8.4 (M-01) το απαιτεί. */
  gateStatus: string;
}

const f2Score = (model: string, horizonD: number): ForecastScore => {
  const r = one(f2Rows, (x) => str(x, 'model') === model && reqNum(x, 'horizon_d') === horizonD,
    `${F.f2} model=${model} h=${horizonD}`);
  return {
    model, kind: str(r, 'kind'), tier: reqNum(r, 'tier'), horizonD, n: reqNum(r, 'n'), years: str(r, 'years'),
    mae: reqNum(r, 'mae'), bestBaselineMae: reqNum(r, 'best_baseline_t2_mae'), bestBaseline: str(r, 'best_baseline'),
    yearsWon: numOf(r, 'years_won'), yearsTested: numOf(r, 'years_tested'),
    medianGainPct: numOf(r, 'median_gain_pct'), signTestP: numOf(r, 'sign_test_p'), maeGainC: numOf(r, 'mae_gain_c'),
    gateStatus: str(r, 'gate_status'),
  };
};

/** Πίνακας Β — τα fitted. **truth = L3S (ΠΑΡΑΤΗΡΗΣΗ skin)**, test years 2013–2026. */
export const forecastTable = {
  truth: 'l3s' as const,
  ridge: HORIZONS.map((h) => f2Score('ridge', h)),
  /** Το **δάπεδο**: το nowcast της ανάλυσης L4 στην ίδια ημέρα. Δεν είναι πρόβλεψη — είναι όριο. */
  nowcastFloor: HORIZONS.map((h) => f2Score('nowcast_l4', h)),
  from: F.f2,
};

/** **Τέσσερα** learned μοντέλα, και **και τα τέσσερα** είναι `shadow`. Κανένα δεν βγαίνει σε κοινό. */
export const shadowModels = (() => {
  const names = [...new Set(f2Rows.filter((r) => str(r, 'kind') === 'learned').map((r) => str(r, 'model')))].sort();
  const gates = [...new Set(f2Rows.filter((r) => str(r, 'kind') === 'learned').map((r) => str(r, 'gate_status')))];
  const leaked = gates.filter((g) => !g.startsWith('shadow'));
  if (leaked.length > 0) {
    throw new Error(`${F.f2}: learned μοντέλο εκτός shadow (${leaked.join(', ')}) — το 23 §8.4 M-01 δεν το επιτρέπει`);
  }
  return { names, gates, n: names.length, from: F.f2 };
})();

const ablRows = readPattern(F.f2abl);
const ablation = (featureSet: string, horizonD: number) => {
  const r = one(ablRows, (x) => str(x, 'feature_set') === featureSet && reqNum(x, 'horizon_d') === horizonD,
    `${F.f2abl} ${featureSet} h=${horizonD}`);
  return {
    featureSet, horizonD, nFeatures: reqNum(r, 'n_features'), mae: reqNum(r, 'mae'),
    medianGainPct: reqNum(r, 'median_gain_pct'), gateStatus: str(r, 'gate_status'),
    from: `${F.f2abl}:${featureSet}/${horizonD}`,
  };
};

/** Ablation: βγάλε το ΜΟΝΤΕΛΟ από τα features και το κέρδος πέφτει **+11,45 % → +2,90 %**. */
export const ablationH1 = {
  full: ablation('full', 1),
  noModel: ablation('no_model', 1),
  noL4: ablation('no_l4', 1),
  l3sSeasonOnly: ablation('l3s_season_only', 1),
};

const f3Rows = readPattern(F.f3);
const f3 = (metric: string, scope: string, baseline?: string) => reqNum(
  one(f3Rows, (r) => str(r, 'metric') === metric && str(r, 'scope') === scope
    && (baseline === undefined || str(r, 'baseline') === baseline),
  `${F.f3} ${metric}/${scope}${baseline ? `/${baseline}` : ''}`), 'value');

/**
 * **Ο μυχός είναι δυσκολότερος, όχι ευκολότερος.** Στο pixel των 409 m οι ορίζοντες είναι
 * **μικρότεροι** από ό,τι στη σειρά του μοντέλου: με το δεσμευτικό κριτήριο (CI_lo ≥ 0,10) μόλις
 * **10 ημέρες**, έναντι 18 στο κελί. Το «~7 ημέρες» των υπαρχουσών σελίδων είναι νούμερο **ΜΟΝΤΕΛΟΥ**.
 */
export const horizons = {
  head: {
    scope: 'head_l4',
    persistence: f3('horizon_h_ss10', 'head_l4', 'persistence'),
    dampedSs10: f3('horizon_h_ss10', 'head_l4', 'damped_rho1'),
    /** Το δεσμευτικό: SS ≥ 0,10 **με το κάτω άκρο του CI**. */
    dampedSs10Ci: f3('horizon_h_ss10_ci', 'head_l4', 'damped_rho1'),
  },
  modelCell: {
    scope: 'model_r04c07',
    persistence: f3('horizon_h_ss10', 'model_r04c07', 'persistence'),
    dampedSs10: f3('horizon_h_ss10', 'model_r04c07', 'damped_rho1'),
    dampedSs10Ci: f3('horizon_h_ss10_ci', 'model_r04c07', 'damped_rho1'),
  },
  from: F.f3,
};

/** MAE ανά ορίζοντα, μυχός έναντι σειράς μοντέλου — **ίδιο baseline**, δύο σειρές. */
export const horizonMaeTable = [1, 3, 7].map((h) => {
  const pick = (scope: string) => reqNum(one(f3Rows,
    (r) => str(r, 'metric') === 'mae' && str(r, 'scope') === scope && str(r, 'baseline') === 'damped_rho1'
      && reqNum(r, 'horizon_d') === h, `${F.f3} mae/${scope}/damped_rho1/h=${h}`), 'value');
  return { horizonD: h, head: pick('head_l4'), modelCell: pick('model_r04c07') };
});

/** Πόσα «γεγονότα» υπάρχουν καν για να μάθει κανείς — και σε πόσα από τα 18 έτη. */
export const eventLabels = (['mhw_onsets_head', 'exceed_26C_head', 'exceed_28C_head', 'exceed_30C_head', 'cold_intrusions_head'] as const)
  .map((scope) => ({
    scope,
    count: f3('event_count', scope),
    yearsWithGe3: f3('events_years_with_ge3', scope),
    perYearMedian: f3('events_per_year_median', scope),
  }));

const m2Rows = readPattern(F.m2);

/**
 * Τα learned μοντέλα στη **σειρά του ΜΟΝΤΕΛΟΥ** (m2) — άλλος στόχος, άλλο δάπεδο, και **επίσης όλα
 * σε shadow**. Μπαίνει εδώ ώστε καμία σελίδα να μην τα μπερδέψει με τον Πίνακα Β.
 */
export const learnedOnModelSeries = m2Rows
  .filter((r) => str(r, 'kind') === 'learned')
  .map((r) => ({
    model: str(r, 'model'), horizonD: reqNum(r, 'horizon_d'),
    mae: reqNum(r, 'mae'), bestBaseline: str(r, 'best_baseline'),
    yearsWon: numOf(r, 'years_won'), yearsTested: numOf(r, 'years_tested'),
    signTestP: numOf(r, 'sign_test_p'), gateStatus: str(r, 'gate_status'),
    from: `${F.m2}:${str(r, 'model')}/${str(r, 'horizon_d')}`,
  }));

// ───────────────────────────────────────────────────────────────────────────────
// 9. Ο έλεγχος σχήματος — μία λίστα, ώστε το test να μπορεί να την κλειδώσει
// ───────────────────────────────────────────────────────────────────────────────

/** Οι κεφαλίδες που περιμένει αυτό το module. Μετονομασία στήλης σπάει εδώ, όχι σε σελίδα. */
export function csvHeader(file: string): readonly string[] {
  const rows = readPattern(file);
  const first = rows[0] as Row;
  return Object.keys(first).filter((k) => k !== '__file' && k !== '__line');
}

/** Κάθε CSV που αγγίζει το module — για το schema-lock test και τον πίνακα προέλευσης. */
export const FILES: readonly string[] = Object.freeze(Object.values(F));
