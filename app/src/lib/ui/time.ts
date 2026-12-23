/**
 * Χρονοσημάνσεις των components (design sprint 2026-09-14). ΙΔΙΑ μορφή με την αρχική: «12 Σεπ 2026,
 * 14:00 UTC» — ρητό UTC ΚΑΙ έτος, ώστε ένα screenshot να μη διαβάζεται ποτέ ως «σήμερα». Ο φύλακας
 * φρεσκάδας του `semantics.test.ts` και ο κανόνας «Τιμή:» του `numbers.test.ts` διαβάζουν ΑΥΤΗ τη μορφή.
 */
export const MON = ['Ιαν', 'Φεβ', 'Μαρ', 'Απρ', 'Μαΐ', 'Ιουν', 'Ιουλ', 'Αυγ', 'Σεπ', 'Οκτ', 'Νοε', 'Δεκ'];

export const fmtStamp = (iso: string) => {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) throw new Error(`time: άκυρη στιγμή «${iso}»`);
  return `${d.getUTCDate()} ${MON[d.getUTCMonth()]} ${d.getUTCFullYear()}, `
    + `${String(d.getUTCHours()).padStart(2, '0')}:${String(d.getUTCMinutes()).padStart(2, '0')} UTC`;
};

/** «31 Αυγ 2026» από ISO ημερομηνία (χωρίς ζώνη ώρας — η ημερομηνία πράξης δεν έχει ώρα). */
export const fmtDate = (iso: string) => {
  if (!/^\d{4}-\d{2}-\d{2}/.test(iso)) throw new Error(`time: άκυρη ημερομηνία «${iso}»`);
  return `${Number(iso.slice(8, 10))} ${MON[Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}`;
};

/** «31 Αυγ» — μόνο μέσα σε εύρος που γράφει το έτος στο άλλο άκρο. */
export const fmtDay = (iso: string) => `${Number(iso.slice(8, 10))} ${MON[Number(iso.slice(5, 7)) - 1]}`;

/** Μέρα και ώρα στην Ελλάδα, για τις σελίδες που διαβάζει ο κόσμος. Τα τεκμήρια κρατούν UTC (`fmtStamp`). */
const ATHENS = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Athens', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
export const athens = (iso: string): { date: string; hour: number; clock: string } => {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) throw new Error(`time: άκυρη στιγμή «${iso}»`);
  const p = Object.fromEntries(ATHENS.formatToParts(d).map((x) => [x.type, x.value]));
  return { date: `${p.year}-${p.month}-${p.day}`, hour: Number(p.hour), clock: `${p.hour}:${p.minute}` };
};
export const fmtLocal = (iso: string) => { const a = athens(iso); return `${fmtDate(a.date)}, ${a.clock} ώρα Ελλάδας`; };

export const dec = (v: number, d = 1) => v.toFixed(d).replace('.', ',').replace('-', '−');
