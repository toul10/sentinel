/**
 * ΤΟ ΑΡΧΕΙΟ ΠΡΟΓΝΩΣΗΣ ΚΥΜΑΤΟΣ, Copernicus MEDWAM4 (`tools/copernicus/fetch_waves.py`).
 *
 * Η πρόταση για το κύμα δεν βγαίνει εδώ, βγαίνει στο `tools/conclusions/rules.py`. Από εδώ η σελίδα της κατάστασης παίρνει μόνο πότε
 * κατέβηκε και πόσο μακριά είναι το κοντινότερο κελί: ο μυχός είναι εκτός πλέγματος, και καμία τιμή δεν γράφεται γι' αυτόν (D-44).
 */
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

type Cell = { lat: number; lon: number; km: number; VHM0: (number | null)[]; VMDR: (number | null)[]; VTM10: (number | null)[]; VTPK: (number | null)[] };
export type CopernicusWaves = {
  _meta: {
    product_id: string; dataset_id: string; model: string | null; institution: string | null; fetched_at: string;
    nearest_valid_cell: { lat: number; lon: number; km: number }; northmost_valid_lat: number; mask_note: string;
    licence: string; attribution: string; spatial_resolution: string; window: { from: string; to: string };
  };
  times: string[];
  cells: Cell[];
};

const FILE = ['../../../../data/derived/waves_copernicus.json', '../../../data/derived/waves_copernicus.json']
  .map((p) => fileURLToPath(new URL(p, import.meta.url))).find((p) => existsSync(p)) ?? null;

/** Το αρχείο Copernicus — ή null αν δεν έχει κατέβει ποτέ (η σελίδα λέει «Μη διαθέσιμο», ποτέ 0). */
export function copernicusWaves(): CopernicusWaves | null {
  if (!FILE) return null;
  const d = JSON.parse(readFileSync(FILE, 'utf8')) as CopernicusWaves;
  if (!Array.isArray(d.times) || !Array.isArray(d.cells) || !d._meta?.fetched_at) {
    throw new Error('waves_copernicus.json: λείπουν times/cells/_meta.fetched_at — ξανατρέξε το fetch_waves.py');
  }
  return d;
}
