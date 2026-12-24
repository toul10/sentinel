/**
 * Ο ΚΑΤΑΛΟΓΟΣ του Data Explorer — τι σύνολα υπάρχουν, με τι κάλυψη.
 *
 * ΠΗΓΗ: `app/public/data/catalog.json`, από το `tools/build/build_data_catalog.py`.
 * Διαβάζεται στο **build**, ώστε ο πίνακας διαθεσιμότητας να υπάρχει ως HTML — τον βλέπει ο
 * φύλακας των αριθμών οθόνης, και ο αναγνώστης χωρίς JavaScript.
 *
 * ΓΙΑΤΙ ΜΟΝΟ ΑΥΤΑ ΤΑ ΣΥΝΟΛΑ: το build τρέχει σε CI, όπου υπάρχει μόνο ό,τι είναι σε git. Τα
 * 7,4 GB του `data/external/` (Copernicus, EMODnet, SeaDataNet, Open-Meteo) είναι gitignored.
 * Από το D-65 οι σειρές του καταλόγου βγαίνουν και στο ανοιχτό repository, η καθεμία με την άδεια της πηγής της. Τα ωμά αρχεία όχι.
 */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const FILE = new URL('../../../public/data/catalog.json', import.meta.url);

export type SourceClass = 'in_situ' | 'satellite' | 'model' | 'meteorology' | 'official' | 'derived';

export type Entry = {
  key: string; id: string; variable: string; label: string; unit: string; location: string;
  dataset: string; source: SourceClass; render: 'points' | 'line'; resolution: string;
  provider: string; licence: string;
  n: number; start: string; end: string; anomaly?: boolean; baseline?: string; censored?: number; censored_no_limit?: number;
};

export const SOURCE_EL: Record<SourceClass, string> = {
  in_situ: 'Μέτρηση', satellite: 'Δορυφόρος', model: 'Μοντέλο',
  meteorology: 'Μετεωρολογία', official: 'Επίσημη πηγή', derived: 'Παράγωγο',
};

let cache: { meta: Record<string, string>; datasets: Entry[] } | null = null;

export function catalog() {
  if (!cache) {
    cache = JSON.parse(readFileSync(fileURLToPath(FILE), 'utf8'));
  }
  return cache!;
}

export const datasets = () => catalog().datasets;

/** Μοναδικές τιμές μιας διάστασης, ταξινομημένες ελληνικά. */
export function distinct<K extends keyof Entry>(k: K): Entry[K][] {
  return [...new Set(datasets().map((d) => d[k]))].sort((a, b) =>
    String(a).localeCompare(String(b), 'el'));
}
