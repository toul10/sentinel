/**
 * Η ΘΕΡΜΟΚΡΑΣΙΑ ΔΙΠΛΑ ΣΤΑ ΣΥΝΗΘΙΣΜΕΝΑ, ΗΜΕΡΑ ΜΕ ΤΗΝ ΗΜΕΡΑ (Φάση 3, D-63 · docs/24 §2.115).
 *
 * Ο ΙΔΙΟΣ ΚΑΝΟΝΑΣ με την πρόταση της θάλασσας (`tools/conclusions/rules.py`, `sea_compare`): μέσος 7 ημερών, έναντι του ίδιου
 * παραθύρου σε κάθε προηγούμενο έτος από το 2008, 10–90 % με γραμμική παρεμβολή. Μόνο το L4 (χωρίς κενά)· το L3S δεν μπαίνει στο
 * γράφημα, γιατί τα δύο δορυφορικά προϊόντα δεν ανακατεύονται ποτέ (D-61). Το `seaSeason.test.ts` απαιτεί το τελευταίο σημείο να
 * είναι ακριβώς οι τιμές του `conclusions.json`: αν αλλάξει ο κανόνας στην Python, σπάει εδώ.
 */
import { derived, type Region } from '../regions.ts';

export const FIRST_YEAR = 2008;
export const WINDOW_D = 7;
export const MIN_YEARS = 8;
const DAY = 86_400_000;

export type SeaDay = { date: string; value: number; usual: number; low: number; high: number; years: number };

const iso = (ms: number) => new Date(ms).toISOString().slice(0, 10);
const ms = (d: string) => Date.parse(`${d}T00:00:00Z`);

/** Ίδια με το `quantile` της Python (και το default του numpy). */
export function quantile(xs: number[], q: number): number {
  const s = [...xs].sort((a, b) => a - b);
  const i = (s.length - 1) * q, lo = Math.floor(i), hi = Math.min(lo + 1, s.length - 1);
  return s[lo] + (s[hi] - s[lo]) * (i - lo);
}

/** Η ίδια ημερομηνία `k` έτη πριν· 29 Φεβρουαρίου → 28. */
export function back(d: string, k: number): string {
  const y = Number(d.slice(0, 4)) - k, md = d.slice(4);
  const leap = new Date(Date.UTC(y, 1, 29)).getUTCMonth() === 1;
  return `${y}${md === '-02-29' && !leap ? '-02-28' : md}`;
}

export function loadL4(csv: string): Map<string, number> {
  const [head, ...rows] = csv.trimEnd().split(/\r?\n/);
  const c = head.split(','), iD = c.indexOf('date'), iV = c.indexOf('l4_c');
  if (iD < 0 || iV < 0) throw new Error('sea_daily.csv: λείπουν οι στήλες date/l4_c');
  return new Map(rows.map((l) => l.split(',')).filter((f) => f[iV] !== '').map((f) => [f[iD], Number(f[iV])]));
}

/** Οι `days` τελευταίες ημέρες ως το `last` (ή ως το τέλος της σειράς). */
export function season(l4: Map<string, number>, days = 365, last = [...l4.keys()].reduce((a, b) => (a > b ? a : b))): SeaDay[] {
  const mean = (d: string): number | null => {
    const end = ms(d), v: number[] = [];
    for (let k = 0; k < WINDOW_D; k++) { const x = l4.get(iso(end - k * DAY)); if (x !== undefined) v.push(x); }
    return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null;
  };
  const out: SeaDay[] = [];
  for (let k = days - 1; k >= 0; k--) {
    const date = iso(ms(last) - k * DAY), value = mean(date);
    if (value === null) continue;
    const past: number[] = [];
    for (let y = 1; y <= Number(date.slice(0, 4)) - FIRST_YEAR; y++) { const v = mean(back(date, y)); if (v !== null) past.push(v); }
    if (past.length < MIN_YEARS) continue;
    out.push({ date, value, usual: quantile(past, 0.5), low: quantile(past, 0.1), high: quantile(past, 0.9), years: past.length });
  }
  return out;
}

/** Κενό όταν η περιοχή δεν έχει ακόμη ιστορικό (`tools/conclusions/sea_history.py --region … --rebuild`). */
export function seaSeason(r: Region, days?: number): SeaDay[] {
  const csv = derived(r, 'sea_daily.csv');
  return csv ? season(loadL4(csv), days) : [];
}
