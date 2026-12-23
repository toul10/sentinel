/**
 * ΙΣΤΟΡΙΚΑ ΕΠΕΙΣΟΔΙΑ ΤΟΞΙΚΟΥ ΦΥΤΟΠΛΑΓΚΤΟΥ — από το `analysis/hab/03_event_inventory.csv`.
 *
 * ⚠ ΤΟΞΙΚΑ, ΟΧΙ ΤΟΞΙΚΑ + ΣΑΡΚΑ. Το αρχείο περιέχει **48 επεισόδια τοξικού φυτοπλαγκτού** και
 * **20 βιοτοξίνης σάρκας** (2026-09-13, `docs/24` §2.96). Η ένωσή τους σε «68 HAB events» είναι **απαγορευμένη** από το
 * `analysis/hab/02_event_definition.md`: είναι δύο φαινόμενα χωρισμένα από την κινητική
 * αποτοξίνωσης (ημέρες έως εβδομάδες), και η ένωση ανακατεύει τον ίδιο τον χρονικό άξονα που ο
 * εξερευνητής σχεδιάζει. Η βιοτοξίνη είναι **χωριστό, δηλωμένο στρώμα**.
 *
 * ΤΙ ΕΙΝΑΙ ΤΟ ΕΠΕΙΣΟΔΙΟ: συγχώνευση διοικητικών αποφάσεων σε βιολογικό γεγονός. 99 αποφάσεις
 * τοξικού φυτοπλαγκτού → 48 επεισόδια (κανόνας: συμβατό γένος, ≤14 ημέρες, διακολπικά). Το εύρος
 * **42–66** ανάλογα με τον κανόνα δημοσιεύεται μαζί — βλ. §02. Τα νούμερα αυτού του σχολίου είναι
 * στιγμιότυπο της 2026-09-13· οι σελίδες τα ΥΠΟΛΟΓΙΖΟΥΝ από το αρχείο.
 *
 * ⚠ ΤΑ `TOX-NN` ΕΙΝΑΙ ΘΕΣΙΑΚΑ και αριθμήθηκαν ξανά στο classification pass της 2026-09-13.
 * Παλιό → νέο, κατά σύνολο εγγράφων: `analysis/hab/03_event_id_crosswalk.csv`.
 *
 * ⚠ Η ΗΜΕΡΟΜΗΝΙΑ ΕΙΝΑΙ ΤΗΣ ΑΠΟΦΑΣΗΣ, ΟΧΙ ΤΗΣ ΔΕΙΓΜΑΤΟΛΗΨΙΑΣ. Η ημερομηνία δειγματοληψίας
 * **δεν υπάρχει σε κανένα από τα 419 έγγραφα** (§01: 0/359 με πλήρη έλεγχο· 0/419 με έλεγχο
 * μοτίβων ημερομηνίας δίπλα σε «δειγματοληψ…», 2026-09-13). Καμία οθόνη δεν την παρουσιάζει ως
 * «πότε συνέβη η άνθιση».
 */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const FILE = new URL('../../../../analysis/hab/03_event_inventory.csv', import.meta.url);

export type Episode = {
  id: string;
  targetClass: 'toxic_phytoplankton' | 'biotoxin_flesh';
  decisionStart: string;
  decisionLast: string;
  spanDays: number;
  nDecisions: number;
  zones: string[];
  minKmToNode: number | null;
  band: string;
  genera: string[];
  maxCells: number | null;
  liftingDate: string;
  closureDays: number | null;
  confidence: string;
  sources: string[];
};

function parseLine(l: string): string[] {
  const out: string[] = [];
  let cur = '', q = false;
  for (const ch of l) {
    if (ch === '"') q = !q;
    else if (ch === ',' && !q) { out.push(cur); cur = ''; }
    else cur += ch;
  }
  out.push(cur);
  return out;
}

let cache: Episode[] | null = null;

export function episodes(): Episode[] {
  if (cache) return cache;
  let text: string;
  try {
    text = readFileSync(fileURLToPath(FILE), 'utf8');
  } catch {
    throw new Error('hab: λείπει το analysis/hab/03_event_inventory.csv — τρέξε tools/hab/build_inventory.py');
  }
  const lines = text.split(/\r?\n/).filter((l) => l.trim() !== '');
  const cols = parseLine(lines[0]);
  const idx = (n: string) => {
    const i = cols.indexOf(n);
    if (i < 0) throw new Error(`hab: λείπει η στήλη ${n}`);
    return i;
  };
  const num = (v: string) => (v === '' ? null : Number(v));
  cache = lines.slice(1).map((l) => {
    const f = parseLine(l);
    return {
      id: f[idx('event_id')],
      targetClass: f[idx('target_class')] as Episode['targetClass'],
      decisionStart: f[idx('decision_start')],
      decisionLast: f[idx('decision_last')],
      spanDays: Number(f[idx('span_days')]),
      nDecisions: Number(f[idx('n_decisions')]),
      zones: f[idx('zones')].split('|').filter(Boolean),
      minKmToNode: num(f[idx('min_km_to_node')]),
      band: f[idx('distance_band')],
      genera: f[idx('genera')].split('|').filter(Boolean),
      maxCells: num(f[idx('max_cells_l')]),
      liftingDate: f[idx('lifting_date')],
      closureDays: num(f[idx('closure_days')]),
      confidence: f[idx('confidence')],
      sources: f[idx('source_documents')].split('|').filter(Boolean),
    };
  });
  return cache;
}

/** ΜΟΝΟ τοξικό φυτοπλαγκτόν. Ο τίτλος του προϊόντος. */
export const toxic = () => episodes().filter((e) => e.targetClass === 'toxic_phytoplankton');
/** Βιοτοξίνη σάρκας — ΧΩΡΙΣΤΟ στρώμα, ποτέ ενωμένο με το παραπάνω. */
export const biotoxin = () => episodes().filter((e) => e.targetClass === 'biotoxin_flesh');

export function byMonth(es: Episode[]): number[] {
  const m = new Array(12).fill(0);
  for (const e of es) m[Number(e.decisionStart.slice(5, 7)) - 1] += 1;
  return m;
}

export const GENUS_EL: Record<string, string> = {
  Dinophysis: 'Dinophysis', Alexandrium: 'Alexandrium',
  'Pseudo-nitzschia': 'Pseudo-nitzschia', Prorocentrum: 'Prorocentrum', Gonyaulax: 'Gonyaulax',
};
