/**
 * «ΤΙ ΑΛΛΑΞΕ» — ΓΕΓΟΝΟΤΑ ΜΕ ΗΜΕΡΟΜΗΝΙΑ, ΟΧΙ ΕΡΜΗΝΕΙΑ (Φάση 3, D-63).
 *
 * Μπαίνει μόνο ό,τι έγινε μέσα στο παράθυρο πριν από το build:
 *   • η θάλασσα βγήκε από τα συνηθισμένα — η πρώτη από τις συνεχόμενες ημέρες (`tools/conclusions/rules.py`, `sea_since`)
 *   • ό,τι φέρνει η ίδια η περιοχή (`events`)· του Θερμαϊκού είναι στο `reference/thermaikosEvents.ts`
 *
 * ΤΙ ΔΕΝ ΜΠΑΙΝΕΙ: διαφορές τιμών από μέρα σε μέρα. Χωρίς τεκμηριωμένο κατώφλι δεν ξέρουμε ποια είναι «σημαντική».
 */
import type { Conclusion } from '../reference/conclusions.ts';

/** Ένας ημερολογιακός μήνας: αρκετό για να πιάσει τον κύκλο λήψη→άρση ενός επεισοδίου. */
export const CHANGE_WINDOW_DAYS = 31;
/** Τόσα χωρά η αρχική· τα υπόλοιπα μετριούνται και βρίσκονται στη σελίδα της θάλασσας. */
export const MAX_CHANGES = 4;
/** Το «ασυνήθιστα» μιας ή δύο ημερών πάει κι έρχεται (29 από τις 90 φορές από το 2018): δεν είναι αλλαγή. */
export const SEA_MIN_DAYS = 3;

export type Change =
  | { kind: 'sea'; date: string; verdict: 'cold' | 'warm' }
  | { kind: 'act'; date: string; zones: string[]; act: 'λήψη' | 'άρση'; reason: string; ada: string; url: string }
  | { kind: 'episode'; date: string; id: string; zones: string[]; genera: string[] }
  | { kind: 'efas'; date: string; start: string; days: number; river: string };

const day = 86_400_000;
export function changeWindow(buildIso: string): { from: string; to: string } {
  const to = buildIso.slice(0, 10);
  return { from: new Date(Date.parse(`${to}T00:00:00Z`) - CHANGE_WINDOW_DAYS * day).toISOString().slice(0, 10), to };
}

export function changes(buildIso: string, sea?: Conclusion, events: Change[] = [], max = MAX_CHANGES): { items: Change[]; more: number; from: string; to: string } {
  const { from, to } = changeWindow(buildIso);
  const inWin = (d: string) => d >= from && d <= to;
  const out: Change[] = [];

  if (sea?.since && sea.base && (sea.verdict === 'cold' || sea.verdict === 'warm') && inWin(sea.since)
    && (Date.parse(sea.base.slice(0, 10)) - Date.parse(sea.since)) / day + 1 >= SEA_MIN_DAYS) {
    out.push({ kind: 'sea', date: sea.since, verdict: sea.verdict });
  }
  out.push(...events.filter((e) => inWin(e.date)));

  out.sort((a, b) => b.date.localeCompare(a.date));
  return { items: out.slice(0, max), more: Math.max(out.length - max, 0), from, to };
}
