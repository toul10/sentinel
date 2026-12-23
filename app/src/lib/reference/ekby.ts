/**
 * Build-time reader για τις in-situ μετρήσεις ΕΚΒΥ — `docs/24` §2.22 και §2.23.
 *
 * ΓΙΑΤΙ ΞΕΧΩΡΙΣΤΟ MODULE: αυτή είναι η **πρώτη πηγή του έργου που είναι όργανο στο νερό**. Δεν
 * είναι δική μας μέτρηση (άλλος φορέας), δεν είναι μοντέλο, δεν είναι δορυφόρος. Η σήμανση
 * **ΜΕΤΡΗΣΗ ΤΡΙΤΟΥ** πρέπει να ταξιδεύει με κάθε τιμή, και το `sourceLabel` εδώ υπάρχει ακριβώς
 * γι' αυτό: καμία σελίδα δεν γράφει μόνη της από πού ήρθε ο αριθμός.
 *
 * ΤΡΕΙΣ ΚΑΝΟΝΕΣ ΤΟΥ §2.22, ΚΩΔΙΚΟΠΟΙΗΜΕΝΟΙ ΕΔΩ ΩΣΤΕ ΝΑ ΜΗΝ ΞΕΧΑΣΤΟΥΝ:
 *   1. **Καμία τιμή pH.** Το 2016 δίνει 50 % εκτός 7,0–9,0. Η `phQuality()` επιστρέφει **μόνο**
 *      τα ποσοστά ποιότητας — δεν υπάρχει accessor που να δίνει τιμή pH. Επίτηδες.
 *   2. **Καμία τιμή «στο σημείο».** Ο κοντινότερος σταθμός είναι 1,294 km μακριά· το
 *      `nearestKm()` το εκθέτει ώστε η σελίδα να το γράφει, όχι να το κρύψει.
 *   3. **Η σειρά σταματά το 2019.** Το `period()` δίνει πρώτη/τελευταία ημερομηνία, και η σελίδα
 *      υποχρεούται να τις δείξει: μια τιμή του 2019 δεν λέει τίποτα για σήμερα.
 *
 * ΣΠΑΕΙ ΔΥΝΑΤΑ (docs/80 §6): κλειδί που λείπει από το `s9_summary.csv` ρίχνει το build.
 */
import { readPattern, type Row } from './patternsCsv.ts';

const SUMMARY = 's9_summary.csv';
const STATIONS = 's9_stations.csv';
const STRAT = 's9_stratification_by_month.csv';
const CHL_MONTH = 's9_chlorophyll_by_month.csv';
const PH = 's9_ph_quality.csv';

/** Η σήμανση που ταξιδεύει με κάθε τιμή αυτού του module (§2.22). */
export const sourceLabel = 'ΜΕΤΡΗΣΗ ΤΡΙΤΟΥ · ΕΚΒΥ / Δήμος Θεσσαλονίκης';

let cache: Map<string, string> | null = null;
function summary(): Map<string, string> {
  if (cache) return cache;
  cache = new Map(readPattern(SUMMARY).map((r) => [r.key, r.value]));
  return cache;
}

function get(key: string): string {
  const v = summary().get(key);
  if (v === undefined || v === '') {
    throw new Error(
      `${SUMMARY}: λείπει το κλειδί «${key}». Τρέξε tools/analysis/s9_ekby.py.`,
    );
  }
  return v;
}

function num(key: string): number {
  const v = Number(get(key));
  if (!Number.isFinite(v)) throw new Error(`${SUMMARY}: το «${key}» δεν είναι αριθμός (${get(key)})`);
  return v;
}

/** Πόσο κοντά φτάνει το κοντινότερο όργανο — και ποιο είναι. §2.22: γράφεται ΠΑΝΤΑ. */
export function nearest(): { station: string; km: number; farthestKm: number } {
  return {
    station: get('nearest_station'),
    km: num('nearest_station_km'),
    farthestKm: num('farthest_station_km'),
  };
}

/** Η περίοδος. §2.22 κανόνας 3: η σελίδα ΥΠΟΧΡΕΟΥΤΑΙ να τη δείξει. */
export function period(): { ctdFirst: string; ctdLast: string; chlFirst: string; chlLast: string } {
  return {
    ctdFirst: get('ctd_first'),
    ctdLast: get('ctd_last'),
    chlFirst: get('chl_first'),
    chlLast: get('chl_last'),
  };
}

/** Τι υπάρχει: πλήθη, σταθμοί, βάθη. */
export function coverage(): {
  rows: number; stations: number; profiles: number;
  depthMedianM: number; depthMaxM: number; chlN: number;
} {
  return {
    rows: num('n_rows_total'),
    stations: num('n_stations_with_coords'),
    profiles: num('n_bottom_profiles'),
    depthMedianM: num('bottom_depth_median_m'),
    depthMaxM: num('bottom_depth_max_m'),
    chlN: num('chl_n'),
  };
}

/** Οξυγόνο πυθμένα. Το `hypoxic` είναι 0 και ΠΡΕΠΕΙ να φαίνεται ως 0 — δεν κρύβεται (N10). */
export function bottomOxygen(): {
  minMgL: number; minPct: number; medianMgL: number; hypoxic: number; below5: number;
} {
  return {
    minMgL: num('bottom_do_min_mgl'),
    minPct: num('bottom_do_min_pct'),
    medianMgL: num('bottom_do_median_mgl'),
    hypoxic: num('n_hypoxic_profiles'),
    below5: num('n_below_5_mgl'),
  };
}

/** Στρωμάτωση (§2.23). Θετική = επιφάνεια πλουσιότερη. */
export function stratification(): {
  meanMgL: number; maxMgL: number; monthsPositive: number; monthsTotal: number;
  byMonth: { month: number; mean: number; n: number }[];
} {
  const rows = readPattern(STRAT);
  return {
    meanMgL: num('strat_mean_mgl'),
    maxMgL: num('strat_max_mgl'),
    monthsPositive: num('strat_months_positive'),
    monthsTotal: rows.length,
    byMonth: rows.map((r: Row) => ({
      month: Number(r.month), mean: Number(r.mean), n: Number(r.count),
    })),
  };
}

/** Χλωροφύλλη: εύρη και μηνιαίος κύκλος. Καμία σύγκριση με κατώφλι — δεν υπάρχει εγκεκριμένο. */
export function chlorophyll(): {
  minUgL: number; maxUgL: number; medianUgL: number;
  surfaceMedian: number; bottomMedian: number;
  byMonth: { month: number; median: number; max: number; n: number }[];
} {
  return {
    minUgL: num('chl_min_ug_l'),
    maxUgL: num('chl_max_ug_l'),
    medianUgL: num('chl_median_ug_l'),
    surfaceMedian: num('chl_surface_median_ug_l'),
    bottomMedian: num('chl_bottom_median_ug_l'),
    byMonth: readPattern(CHL_MONTH).map((r: Row) => ({
      month: Number(r.month), median: Number(r.median), max: Number(r.max), n: Number(r.count),
    })),
  };
}

/**
 * §2.22 κανόνας 1: **δεν υπάρχει accessor τιμής pH**. Μόνο η ποιότητα, ώστε η σελίδα να μπορεί
 * να πει «υπάρχει pH αλλά δεν το χρησιμοποιούμε, να γιατί».
 */
export function phQuality(): { year: string; n: number; pctImplausible: number }[] {
  return readPattern(PH).map((r: Row) => ({
    year: r.year, n: Number(r.n), pctImplausible: Number(r.pct_out),
  }));
}

/**
 * §2.23 — η ΙΔΙΑ ποσότητα από το **μοντέλο**, για να μπουν δίπλα-δίπλα. Διαβάζεται από το
 * `s5_bottom_seasonal.csv` (μοντέλο) και όχι από το `s9_*` (όργανα): οι δύο σειρές δεν
 * ενώνονται ποτέ σε έναν πίνακα χωρίς να λέει ποια είναι ποια.
 *
 * ΠΡΟΣΟΧΗ ΣΤΟ ΠΡΟΣΗΜΟ: το `s5` γράφει `strat_mean` ως **επιφάνεια − πυθμένας**, ίδια σύμβαση με
 * το `s9`. Θετικό = επιφάνεια πλουσιότερη. Αν κάποτε αλλάξει η σύμβαση σε ένα από τα δύο, ο
 * πίνακας θα δείχνει συμφωνία εκεί που υπάρχει διαφωνία — γι' αυτό το test το κλειδώνει.
 */
export function modelStratification(): {
  byMonth: { month: number; mean: number }[];
  meanMgL: number; negativeMonths: number;
} {
  const rows = readPattern('s5_bottom_seasonal.csv').map((r: Row) => ({
    month: Number(r.month), mean: Number(r.strat_mean),
  }));
  if (rows.length !== 12) {
    throw new Error(`s5_bottom_seasonal.csv: περίμενα 12 μήνες, βρήκα ${rows.length}`);
  }
  return {
    byMonth: rows,
    meanMgL: rows.reduce((a, r) => a + r.mean, 0) / rows.length,
    negativeMonths: rows.filter((r) => r.mean < 0).length,
  };
}

/** Οι σταθμοί με συντεταγμένες, ταξινομημένοι κατά απόσταση. */
export function stations(): { station: string; group: string; km: number }[] {
  return readPattern(STATIONS).map((r: Row) => ({
    station: r.station, group: r.station_group, km: Number(r.km_from_site),
  }));
}
