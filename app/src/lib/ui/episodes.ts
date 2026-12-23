/**
 * Ο ΚΟΛΠΟΣ ΣΤΟΝ ΧΡΟΝΟ — heat strip επεισοδίων τοξικού φυτοπλαγκτού (design sprint 2026-09-14).
 *
 * ⚠ Ο ΑΞΟΝΑΣ ΕΙΝΑΙ Η ΗΜΕΡΟΜΗΝΙΑ ΤΗΣ ΠΡΩΤΗΣ ΑΠΟΦΑΣΗΣ, ΟΧΙ ΤΗΣ ΔΕΙΓΜΑΤΟΛΗΨΙΑΣ (`hab.ts`, `analysis/hab/01`).
 * Ένα κελί «Ιούλ 2021» σημαίνει «εκδόθηκε απόφαση που άνοιξε επεισόδιο τον Ιούλιο του 2021» — η
 * άνθιση μπορεί να προηγήθηκε κατά ημέρες ή εβδομάδες. Η σελίδα το γράφει δίπλα στο strip.
 * ΜΟΝΟ τοξικό φυτοπλαγκτόν: η βιοτοξίνη σάρκας είναι χωριστό φαινόμενο και δεν μπαίνει εδώ.
 */
import { toxic, type Episode } from '../reference/hab.ts';

export type Cell = { year: number; month: number; key: string; episodes: Episode[] };

export function heat() {
  const eps = toxic();
  if (!eps.length) throw new Error('heat strip: κανένα επεισόδιο τοξικού φυτοπλαγκτού');
  const years = eps.map((e) => Number(e.decisionStart.slice(0, 4)));
  if (years.some((y) => !Number.isFinite(y))) throw new Error('heat strip: επεισόδιο χωρίς αναγνώσιμο έτος απόφασης');
  const first = Math.min(...years), last = Math.max(...years);
  const rows: { year: number; cells: Cell[]; total: number }[] = [];
  for (let y = first; y <= last; y++) {
    const cells: Cell[] = [];
    for (let m = 1; m <= 12; m++) {
      const here = eps.filter((e) => Number(e.decisionStart.slice(0, 4)) === y && Number(e.decisionStart.slice(5, 7)) === m);
      cells.push({ year: y, month: m, key: `ep-${y}-${String(m).padStart(2, '0')}`, episodes: here });
    }
    rows.push({ year: y, cells, total: cells.reduce((a, c) => a + c.episodes.length, 0) });
  }
  const maxCell = Math.max(...rows.flatMap((r) => r.cells.map((c) => c.episodes.length)));
  const byMonth = Array.from({ length: 12 }, (_, i) => eps.filter((e) => Number(e.decisionStart.slice(5, 7)) === i + 1).length);
  return { rows, first, last, maxCell, total: eps.length, byMonth };
}
