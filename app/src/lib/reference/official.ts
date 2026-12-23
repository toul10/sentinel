/**
 * ΕΠΙΣΗΜΟ ΚΑΘΕΣΤΩΣ των 7 ζωνών δίθυρων μαλακίων — από τη ΔΑΟΚ Θεσσαλονίκης μέσω Διαύγειας.
 *
 * ⚠ SAFETY-CRITICAL. Είναι το πρώτο πράγμα που βλέπει ο επισκέπτης. Ένα λάθος εδώ λέει
 * «δεν υπάρχει ενεργό μέτρο» ενώ ισχύει απαγόρευση.
 *
 * ΔΕΝ ΕΙΝΑΙ ΔΙΚΗ ΜΑΣ ΚΡΙΣΗ. Είναι πράξη τρίτου φορέα, με ΑΔΑ και σύνδεσμο. Η σελίδα το γράφει
 * ρητά: «ΕΠΙΣΗΜΟ · πηγή ΔΑΟΚ / Διαύγεια». Καμία επιστημονική εκτίμηση του Thermaikos Sentinel
 * δεν συμμετέχει σε αυτόν τον αριθμό.
 *
 * ΤΟ ΛΕΞΙΛΟΓΙΟ, ΚΑΙ ΓΙΑΤΙ ΔΕΝ ΛΕΕΙ «ΑΝΟΙΧΤΗ»:
 *   RESTRICTED  ισχύει λήψη υγειονομικών μέτρων — απόδειξη: το διατακτικό γράφει «απαγορεύουμε»
 *   NO_MEASURE  η τελευταία πράξη είναι άρση — «επιτρέπουμε». **ΔΕΝ σημαίνει «καθαρό» ή
 *               κατάλληλο**· σημαίνει ότι η αρχή δεν έχει ενεργό μέτρο. Γι' αυτό όχι «ΑΝΟΙΧΤΗ».
 *   UNKNOWN     δεν λύνεται από τα έγγραφα. Το ακίνδυνο λάθος είναι «δεν ξέρω».
 *
 * Ο κανόνας «η τελευταία πράξη ορίζει το καθεστώς» **αποδείχθηκε**, δεν υποτέθηκε: διαβάστηκε το
 * διατακτικό και των 359 εγγράφων — 162/162 άρσεις «επιτρέπουμε», 197/197 λήψεις «απαγορεύουμε».
 * Φύλακας: `tools/import/zone_status_test.py`.
 */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { officialZoneRecordOld } from '../freshness.ts';

const FILE = new URL('../../../../data/derived/zone_status.json', import.meta.url);

export type ZoneState = 'RESTRICTED' | 'NO_MEASURE' | 'UNKNOWN';

export type Zone = {
  zone: string;
  status: ZoneState;
  since: string;
  latest_decision_date: string;
  latest_decision_type: string;
  days_since_latest_decision: number;
  status_resolution_confidence: 'high' | 'medium' | 'low';
  source_document: string;
  source_url: string;
  reason: string;
  organism: string;
  stale_days: number;
  n_decisions: number;
};

export type Official = {
  asOf: string;
  syncedAt: string;
  staleThreshold: number;
  source: string;
  zones: Zone[];
  restricted: Zone[];
  noMeasure: Zone[];
  unknown: Zone[];
};

/** Ελληνικές ετικέτες αιτίας — ό,τι δεν αναγνωρίζεται μένει ως έχει, δεν σβήνεται. */
const REASON: Record<string, string> = {
  toxic_phytoplankton: 'τοξικό φυτοπλαγκτόν',
  biotoxin_flesh: 'βιοτοξίνη σε σάρκα',
  microbiological: 'μικροβιολογικό εύρημα',
  administrative_or_lab_failure: 'εκκρεμότητα εργαστηρίου',
  production_period_end: 'λήξη παραγωγικής περιόδου',
  // Λέει τι έπαθε Ο ΔΙΚΟΣ ΜΑΣ parser, όχι τι λείπει από το έγγραφο. Το «δεν προσδιορίζεται στο έγγραφο» ήταν ψευδές
  // για το Κλειδί (Ψ0Κ97ΛΛ-Ο3Γ, 17–23/12/2026): το έγγραφο έγραφε την αιτία, εμείς δεν την αναγνωρίζαμε.
  unclassified: 'η αιτία δεν διαβάστηκε αυτόματα',
};

/**
 * ΕΝΑ ΛΕΞΙΛΟΓΙΟ ΚΑΘΕΣΤΩΤΟΣ ΓΙΑ `/` ΚΑΙ `/map` (2026-09-13, ia_plan 05 §v.10). Ο χάρτης έγραφε «χωρίς
 * ενεργό μέτρο», η αρχική «Δεν βρέθηκε ενεργός περιορισμός» — δύο διατυπώσεις για το ίδιο γεγονός.
 * Κρατιέται η διατύπωση της αρχικής: λέει τι ΞΕΡΟΥΜΕ (δεν βρέθηκε στο αρχείο μας), όχι ότι η αρχή
 * βεβαίωσε απουσία μέτρου. Την απαιτεί το `semantics.test.ts`.
 */
export const STATE_EL: Record<ZoneState, string> = {
  RESTRICTED: 'Ενεργός περιορισμός',
  NO_MEASURE: 'Δεν βρέθηκε ενεργός περιορισμός',
  UNKNOWN: 'Δεν προσδιορίζεται',
};

export function reasonLabel(r: string): string {
  return REASON[r] ?? r;
}

let cache: Official | null = null;

export function official(): Official {
  if (cache) return cache;
  let raw: string;
  try {
    raw = readFileSync(fileURLToPath(FILE), 'utf8');
  } catch {
    // ΣΠΑΕΙ ΔΥΝΑΤΑ (docs/80 §6): σελίδα που τυπώνει σιωπηλά «—» για το επίσημο καθεστώς
    // είναι χειρότερη από build που σπάει.
    throw new Error(
      'official: λείπει το data/derived/zone_status.json — τρέξε tools/import/build_zone_status.py',
    );
  }
  const j = JSON.parse(raw) as {
    _meta: { as_of: string; source: string; synced_at: string; stale_threshold_days: number };
    zones: Record<string, Omit<Zone, 'zone'>>;
  };
  const zones = Object.entries(j.zones)
    .map(([zone, v]) => ({ zone, ...v }))
    .sort((a, b) => a.zone.localeCompare(b.zone, 'el'));
  cache = {
    asOf: j._meta.as_of,
    syncedAt: j._meta.synced_at,
    staleThreshold: j._meta.stale_threshold_days,
    source: j._meta.source,
    zones,
    restricted: zones.filter((z) => z.status === 'RESTRICTED'),
    noMeasure: zones.filter((z) => z.status === 'NO_MEASURE'),
    unknown: zones.filter((z) => z.status === 'UNKNOWN'),
  };
  return cache;
}

/** «πριν 3 ημέρες» / «πριν 4 μήνες» — χωρίς ψεύτικη ακρίβεια σε παλιές ημερομηνίες. */
export function ago(days: number): string {
  if (days <= 0) return 'σήμερα';
  if (days === 1) return 'χθες';
  if (days < 30) return `πριν ${days} ημέρες`;
  if (days < 365) return `πριν ${Math.round(days / 30)} μήνες`;
  const y = days / 365;
  return y < 2 ? 'πριν πάνω από έναν χρόνο' : `πριν ${Math.floor(y)} χρόνια`;
}

/**
 * Είναι το διοικητικό αρχείο ΠΑΛΙΟ για αυτή τη ζώνη; Κατώφλι από το ίδιο το JSON, όχι εδώ.
 *
 * ΔΥΟ ΡΟΛΟΓΙΑ, ΑΝΕΞΑΡΤΗΤΑ (owner 2026-09-13 production closure · `freshness.ts` κλάση 5). Ο κανόνας
 * ζει στο `freshness.ts` (`officialZoneRecordOld`) και ΔΕΝ δέχεται `syncedAt`: ένας παλιός
 * συγχρονισμός με τη Διαύγεια είναι ειδοποίηση υγείας εισαγωγής και δεν κάνει καμία ζώνη «ΠΑΛΙΟ»
 * ούτε UNKNOWN. Το `status` της ζώνης δεν αγγίζεται ποτέ από τη φρεσκάδα.
 */
export function isStale(z: Zone, threshold: number): boolean {
  return officialZoneRecordOld(z, threshold);
}

/**
 * ΤΟ ΣΗΜΑΔΙ ΜΙΑΣ ΖΩΝΗΣ, το ίδιο στον χάρτη της αρχικής και στον μεγάλο (`.mk-ring.zs-*` στο app.css). Ως τις 2026-12-23 το κεχριμπαρί
 * σήμαινε «χωρίς πρόσφατη απόφαση» στον έναν και «ενεργός περιορισμός» στον άλλον. Ο περιορισμός νικά πάντα την ηλικία του.
 */
export type ZoneMark = ZoneState | 'OLD';
export const MARK_EL: Record<ZoneMark, string> = { ...STATE_EL, OLD: 'Χωρίς πρόσφατη απόφαση' };
export const zoneMark = (z: Zone, threshold: number): ZoneMark => (z.status === 'NO_MEASURE' && isStale(z, threshold) ? 'OLD' : z.status);
