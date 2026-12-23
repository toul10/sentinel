/**
 * Η νεότερη ημέρα που ο δορυφόρος είδε νερό κοντά στο σημείο αναφοράς — για τη σελίδα «Κατάσταση πηγών». Μόνο η ημερομηνία, όχι η τιμή.
 *
 * Το `data/derived/sst_target_history.csv` κρατά κάθε ημέρα το κοντινότερο ΚΑΘΑΡΟ pixel, που με σύννεφα μπορεί να είναι στην άλλη
 * άκρη του κόλπου: αυτές οι ημέρες δεν μετρούν (docs/50 D-61).
 */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

/** «Κοντά στο σημείο» = pixel έως 2 km, ο ορισμός «περιοχή μυχού» του `s4_mychos.py`. */
export const NEAR_PIXEL_KM = 2;

export function latestSatelliteDay(): string | null {
  const lines = readFileSync(fileURLToPath(new URL('../../../../data/derived/sst_target_history.csv', import.meta.url)), 'utf8').trimEnd().split(/\r?\n/);
  const head = lines[0].split(',');
  const iD = head.indexOf('date'), iV = head.indexOf('sst_c'), iK = head.indexOf('pixel_km');
  if (iD < 0 || iV < 0 || iK < 0) throw new Error('sst_target_history.csv: λείπουν οι στήλες date/sst_c/pixel_km');
  for (let i = lines.length - 1; i > 0; i--) {
    const f = lines[i].split(',');
    if (f[iV] && Number.isFinite(Number(f[iV])) && f[iK] && Number(f[iK]) <= NEAR_PIXEL_KM) return f[iD].slice(0, 10);
  }
  return null;
}
