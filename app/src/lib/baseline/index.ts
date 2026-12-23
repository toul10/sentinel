/**
 * Εποχικό baseline από την κλιματολογία του Copernicus Marine.
 *
 * ΓΙΑΤΙ ΥΠΑΡΧΕΙ: το pilot έχει το node στο νερό ~120 ημέρες. Εποχικό baseline δεν χτίζεται
 * σε 120 ημέρες (docs/21 cold-start). Αυτό το κατεβάζουμε έτοιμο, με μέσο όρο ΚΑΙ τυπική
 * απόκλιση ανά μήνα, από την κλιματολογία **1993–2020** του προϊόντος (βλ. REFERENCE_PERIOD).
 *
 * ΟΡΙΟ ΠΟΥ ΠΡΕΠΕΙ ΝΑ ΔΗΛΩΝΕΤΑΙ: το πλέγμα είναι 4,2 km και ο εσωτερικός μυχός του κόλπου
 * (~40,6 N, όπου πάει το node) είναι **mask στεριάς**. Το κοντινότερο κελί με νερό είναι
 * στο 40,479 N, δηλαδή μεσο-κόλπος. Η σύγκριση είναι **ενδεικτική περιφερειακή**, όχι
 * σημείο-προς-σημείο. Ειδικά η αλατότητα του μυχού είναι αισθητά χαμηλότερη λόγω ποταμών.
 */
// Το import attribute είναι υποχρεωτικό για να φορτώνει το αρχείο και κάτω από `node --test`
// (type-stripping loader), όχι μόνο μέσα από το Vite — αλλιώς τα reference/climatology.ts δεν τεστάρονται.
import data from './climatology.json' with { type: 'json' };

export type ClimVar = 'thetao' | 'so' | 'mlotst' | 'chl' | 'no3' | 'o2';

/**
 * Η ΠΕΡΙΟΔΟΣ ΑΝΑΦΟΡΑΣ ΤΗΣ ΖΩΝΗΣ — docs/24 §2.2, §7.1 A5/A10.
 *
 * Χωρίς αυτή, η ζώνη διαβάζεται ως «το κανονικό». Είναι κλιματολογία **1993–2020** του ίδιου
 * προϊόντος Copernicus: `climatology.json − προϊόν 1993–2020 = +0,0000 °C`, με max |διαφορά|
 * 0,0004 °C σε 12/12 μήνες. ΟΧΙ «1987–2026» (κάλυψη της ημερήσιας σειράς, άλλο πράγμα) και ΟΧΙ
 * «WMO normal 1991–2020» (η εγγύτητα −0,016 °C είναι σύμπτωση αλληλοαναίρεσης).
 *
 * ΓΙΑΤΙ ΕΙΝΑΙ ΕΔΩ ΚΑΙ ΟΧΙ ΣΤΟ JSON: το `climatology.json` του app είναι **παράγωγο** — το
 * `prebuild` (`npm run sync:baseline`) το ξαναγράφει από το `data/derived/climatology.json`, οπότε
 * πεδίο γραμμένο στο αντίγραφο του app εξαφανίζεται στο επόμενο build. Ο owner του `data/derived/`
 * προσθέτει τα πεδία εκεί· ο `??` παρακάτω τα παίρνει αυτόματα μόλις εμφανιστούν, χωρίς αλλαγή
 * κώδικα, και μέχρι τότε η περίοδος εμφανίζεται από εδώ.
 */
export const REFERENCE_PERIOD = '1993-2020';
export const REFERENCE_PERIOD_SOURCE =
  'Copernicus product climatology (*_avg), ταυτοποιημένο στο a7_clim_decomposition.csv';
/** Τα 4 κελιά του μεσο-κόλπου που μέσοι τους δίνουν τη ζώνη (docs/24 §2.2). */
export const CELL_IDS = ['r04c04', 'r04c05', 'r04c06', 'r04c07'] as const;

const json = data as typeof data & {
  reference_period?: string;
  reference_period_source?: string;
  cell_ids?: string[];
};

export const meta = {
  source: data.source,
  retrievedAt: data.retrieved_at,
  cellLat: data.cell_lat,
  depthM: data.depth_level_m,
  note: data.note,
  /** «1993-2020» — ποτέ undefined: αν λείπει από το json, ισχύει η σταθερά. */
  referencePeriod: json.reference_period ?? REFERENCE_PERIOD,
  referencePeriodSource: json.reference_period_source ?? REFERENCE_PERIOD_SOURCE,
  cellIds: json.cell_ids ?? [...CELL_IDS],
};

/** «1993–2020» με ελληνική παύλα, έτοιμο για κείμενο σελίδας. */
export const referencePeriodEl = meta.referencePeriod.replace('-', '–');

export interface Expected { avg: number; std: number }

/** @param month 1–12 */
export function expected(v: ClimVar, month: number): Expected | null {
  const e = (data.vars as Record<string, { avg: number[]; std: number[] }>)[v];
  if (!e) return null;
  return { avg: e.avg[month - 1], std: e.std[month - 1] };
}

/** Πόσες τυπικές αποκλίσεις μακριά από τον εποχικό μέσο. */
export function zScore(v: ClimVar, month: number, value: number): number | null {
  const e = expected(v, month);
  if (!e || !e.std) return null;
  return (value - e.avg) / e.std;
}

export function verdict(z: number | null): { label: string; tone: 'ok' | 'watch' | 'out' } {
  if (z === null) return { label: 'χωρίς baseline', tone: 'watch' };
  const a = Math.abs(z);
  if (a <= 1) return { label: 'μέσα στο εποχικό εύρος', tone: 'ok' };
  if (a <= 2) return { label: 'στο άκρο του εποχικού εύρους', tone: 'watch' };
  return { label: 'εκτός εποχικού εύρους', tone: 'out' };
}

export const monthsEl = [
  'Ιαν', 'Φεβ', 'Μαρ', 'Απρ', 'Μάι', 'Ιουν', 'Ιουλ', 'Αυγ', 'Σεπ', 'Οκτ', 'Νοε', 'Δεκ',
];
