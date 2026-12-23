/**
 * Build-time reader για τα `data/derived/patterns/*.csv` — τα παράγωγα των analysis scripts.
 *
 * ΓΙΑΤΙ ΥΠΑΡΧΕΙ: οι σελίδες `/method` και `/weather` δείχνουν **μόνο** νούμερα που έχουν γραμμή στο
 * `docs/24` §2, και κάθε ένα από αυτά ζει σε ένα CSV με όνομα. Ο αναγνώστης πρέπει να μπορεί να
 * ανοίξει το ίδιο αρχείο και να δει την ίδια τιμή — άρα η σελίδα **δεν** αντιγράφει νούμερα από
 * τα docs, τα **διαβάζει από το CSV** στο build.
 *
 * ΤΙ ΔΕΝ ΚΑΝΕΙ (docs/80 §2): δεν διαβάζει από `data/raw/` ούτε από `data/external/`. Μόνο
 * `data/curated/` και `data/derived/` — ό,τι έχει περάσει από import και έχει MANIFEST.
 *
 * ΣΠΑΕΙ ΔΥΝΑΤΑ, ΔΕΝ ΣΙΩΠΑ (docs/80 §6, κανόνας 2): αρχείο που λείπει, στήλη που λείπει ή μη
 * αριθμητική τιμή σε αριθμητική στήλη ρίχνουν το build με μήνυμα. Μια σελίδα τεκμηρίων που
 * τυπώνει σιωπηλά «—» επειδή μετονομάστηκε μια στήλη είναι χειρότερη από build που σπάει.
 */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
// Ο parser γραμμής έρχεται από το `patterns.ts`, ΟΧΙ από το `olth.ts`: ο `olth.ts` διαβάζει και
// επικυρώνει το `observations.csv` σε **module scope**, οπότε ένα import από εκεί έδενε τη μοίρα
// του `/method` σε ένα CSV που δεν δείχνει — μια αλλαγή στη σειρά ΟΛΘ έσπαγε τη σελίδα μεθόδου.
// Το `patterns.ts` δεν κάνει I/O στο module scope, άρα το import είναι ακίνδυνο.
import { parseCsvLine } from './patterns.ts';

/** app/src/lib/reference → ../../../../ = ρίζα του repo. Ίδιο pattern με το olth.ts. */
const DIR = new URL('../../../../data/derived/patterns/', import.meta.url);

export type Row = Record<string, string>;

/** Ένα CSV των patterns ως πίνακας από αντικείμενα. Το `file` είναι σκέτο όνομα, π.χ. `a6_coverage.csv`. */
export function readPattern(file: string): Row[] {
  const path = fileURLToPath(new URL(file, DIR));
  let text: string;
  try {
    text = readFileSync(path, 'utf8');
  } catch {
    throw new Error(`patterns: λείπει το ${file} — τρέξε το analysis script που το παράγει (docs/24 §2)`);
  }
  const lines = text.split(/\r?\n/).filter((l) => l.trim() !== '');
  if (lines.length < 2) throw new Error(`patterns: ${file} χωρίς γραμμές δεδομένων`);
  const cols = parseCsvLine(lines[0]);
  const out: Row[] = [];
  for (let n = 1; n < lines.length; n++) {
    const cells = parseCsvLine(lines[n]);
    const row: Row = {};
    cols.forEach((c, i) => { row[c] = (cells[i] ?? '').trim(); });
    row.__file = file;
    row.__line = String(n + 1);
    out.push(row);
  }
  return out;
}

/** Αριθμητική στήλη. Κενό → `null` (π.χ. «ο ανιχνευτής δεν ορίζεται»), σκουπίδια → σπάει το build. */
export function numOf(row: Row, col: string): number | null {
  if (!(col in row)) throw new Error(`${row.__file}: λείπει η στήλη «${col}»`);
  const raw = row[col];
  if (raw === '') return null;
  const v = Number(raw);
  if (Number.isNaN(v)) throw new Error(`${row.__file} γραμμή ${row.__line}: μη αριθμητικό «${raw}» στη στήλη «${col}»`);
  return v;
}

/** Αριθμητική στήλη που ΔΕΝ επιτρέπεται να λείπει (π.χ. `days_wmo`). */
export function reqNum(row: Row, col: string): number {
  const v = numOf(row, col);
  if (v === null) throw new Error(`${row.__file} γραμμή ${row.__line}: κενή τιμή στη στήλη «${col}»`);
  return v;
}

/** Στήλη κειμένου που πρέπει να υπάρχει. */
export function str(row: Row, col: string): string {
  if (!(col in row)) throw new Error(`${row.__file}: λείπει η στήλη «${col}»`);
  return row[col];
}

/** Οι στήλες `True`/`False` της pandas. Ό,τι άλλο σπάει — «» δεν είναι «όχι». */
export function bool(row: Row, col: string): boolean {
  const v = str(row, col);
  if (v === 'True') return true;
  if (v === 'False') return false;
  throw new Error(`${row.__file} γραμμή ${row.__line}: «${v}» δεν είναι True/False στη στήλη «${col}»`);
}

/** Ακριβώς μία γραμμή που ταιριάζει — αν είναι 0 ή >1, το CSV άλλαξε σχήμα και το build σπάει. */
export function one(rows: Row[], pred: (r: Row) => boolean, what: string): Row {
  const hit = rows.filter(pred);
  if (hit.length !== 1) throw new Error(`patterns: περίμενα ακριβώς 1 γραμμή για «${what}», βρήκα ${hit.length}`);
  return hit[0];
}

/** Διάμεσος — για τα «median 37 κελιών» του docs/24 §2.5. Άδειο input σπάει. */
export function median(xs: number[]): number {
  if (xs.length === 0) throw new Error('median: κενό δείγμα');
  const s = [...xs].sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}
