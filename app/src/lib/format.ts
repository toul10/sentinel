import { TZ_DISPLAY } from './config.ts';

/**
 * Απόλυτη χρονοσφραγίδα ΜΕ ΕΤΟΣ ΚΑΙ σε UTC: «14/03/2026, 09:15 ώρα Ελλάδας · 07:15 UTC». Όταν η
 * ημέρα UTC διαφέρει, γράφεται και αυτή («… · 13/03/2026, 23:30 UTC»). Χρησιμοποιείται όπου η σελίδα
 * είναι στατική και μια σχετική ηλικία («πριν 1 ώρα») θα πάγωνε τη στιγμή του build (`/status`).
 * ΤΟ ΕΤΟΣ ΜΠΗΚΕ 2026-09-13: μια χρονοσφραγίδα χωρίς έτος σε σελίδα που φωτογραφίζεται και μοιράζεται
 * δεν λέει πότε — η αρχική σελίδα ήδη γράφει «13 Σεπ 2026, 14:03 UTC» για το ίδιο είδος χρόνου.
 */
export function fmtStamp(iso: string): string {
  const fmt = (timeZone: string) => new Intl.DateTimeFormat('el-GR', {
    timeZone, day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit',
    hourCycle: 'h23',
  }).format(new Date(iso));
  const utc = fmt('UTC');
  const local = fmt(TZ_DISPLAY);
  const cut = (s: string) => s.slice(0, s.indexOf(','));
  const sameDay = cut(utc) === cut(local);
  return `${local} ώρα Ελλάδας · ${sameDay ? utc.slice(utc.indexOf(',') + 2) : utc} UTC`;
}

export const num = (v: number | null | undefined, d = 2) =>
  v === null || v === undefined || Number.isNaN(v) ? '—' : v.toFixed(d).replace('.', ',');

/**
 * «Στρογγυλά» ticks για άξονα y: βήμα 1/2/2,5/5/10 × δύναμη του 10, ~n γραμμές. Τα δεκαδικά
 * βγαίνουν από το ΒΗΜΑ (2,5 → 1 δεκαδικό, 0,25 → 2), όχι από το «< 1» — αλλιώς το 2,5 τυπώνεται «3».
 */
export function niceTicks(lo: number, hi: number, n = 5): { ticks: number[]; decimals: number } {
  const span = hi - lo || 1;
  const k = Math.floor(Math.log10(span / n));
  const mag = 10 ** k;
  const step = [1, 2, 2.5, 5, 10].map((s) => s * mag).find((s) => s >= span / n)!;
  const ticks: number[] = [];
  for (let t = Math.ceil(lo / step) * step; t <= hi + 1e-9; t += step) ticks.push(Number(t.toFixed(12)));
  const decimals = Math.max(0, -k + (step === 2.5 * mag ? 1 : 0));
  return { ticks, decimals };
}
