/**
 * Κοινός reader για τα `data/derived/patterns/*.csv` — τα διαγνωστικά των αναλύσεων a1…a7.
 *
 * ΓΙΑΤΙ ΥΠΑΡΧΕΙ: το `/history` δείχνει πέντε στοιχεία (όρια ανίχνευσης, same-day spread, MDT, οι δύο
 * αναγνώσεις του κορεσμού O₂, οι suspect τιμές) που ΔΕΝ είναι η ίδια η σειρά ΟΛΘ αλλά υπολογισμοί
 * πάνω της (`tools/analysis/a5_olth_deep.py`). Οι σελίδες `/climate`, `/method` και `/weather`
 * διαβάζουν τα a6_ και a7_ από τον ίδιο φάκελο. Ένας reader, ένας έλεγχος, ένα test.
 *
 * ΔΙΑΒΑΖΕΤΑΙ ΣΤΟ BUILD, όχι στον browser: το app είναι static και τα CSV ψήνονται στο HTML.
 * Το app διαβάζει ΜΟΝΟ από `data/curated/` και `data/derived/` (docs/80 §2) — ποτέ raw/ ή external/.
 *
 * ΚΑΝΟΝΕΣ ΠΟΥ ΤΗΡΟΥΝΤΑΙ ΕΔΩ — ίδιοι με τον `olth.ts`, ποτέ σιωπηλό default:
 *  - Στήλη που δεν υπάρχει στο CSV ⇒ σφάλμα με το όνομα του αρχείου και της στήλης.
 *  - Μη αριθμητική τιμή σε αριθμητική στήλη ⇒ σφάλμα με τον αριθμό γραμμής. Ποτέ `NaN`, ποτέ 0.
 *  - Κενό κελί: `num()` σπάει, `numOrNull()` επιστρέφει `null` — αλλά **και τα δύο** σπάνε σε
 *    μη αριθμητικό περιεχόμενο. Τα a5_* έχουν πολλά νόμιμα κενά (π.χ. `p_BH` όπου το test δεν
 *    τρέχει)· το κενό είναι πληροφορία, το «abc» είναι σφάλμα.
 *  - Γραμμή με λάθος πλήθος πεδίων ⇒ σφάλμα. Χωρίς αυτό, μια κομμένη γραμμή δίνει `undefined` και
 *    το μήνυμα σφάλματος δεν λέει πού.
 *  - `one()` σπάει σε 0 ή σε >1 ταιριάσματα. Ποτέ «η πρώτη που βρέθηκε».
 *
 * Ο parser γραμμής είναι ΣΚΟΠΙΜΑ αντίγραφο του `olth.ts` και δεν γίνεται import από εκεί: ο
 * `olth.ts` διαβάζει και επικυρώνει το `observations.csv` σε module scope, οπότε ένα import θα
 * έσπαγε το `/climate` όταν αλλάξει το CSV του ΟΛΘ — δύο σελίδες χωρίς κοινό δεδομένο δεν πρέπει
 * να μοιράζονται μοίρα. Το ίδιο ζεύγος περιπτώσεων ελέγχεται και στα δύο test αρχεία.
 */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

// app/src/lib/reference → ../../../../ = ρίζα του repo.
const DIR = fileURLToPath(new URL('../../../../data/derived/patterns/', import.meta.url));

/** Επιτρεπτό όνομα πίνακα: `a5_stations`, ποτέ διαδρομή. Χωρίς κατάληξη — τη βάζει ο reader. */
const NAME_RE = /^[a-z0-9]+(?:_[a-z0-9]+)*$/;

/** RFC-4180 γραμμή: εισαγωγικά γύρω από πεδία με κόμμα, «""» = ένα εισαγωγικό. */
export function parseCsvLine(line: string): string[] {
  const out: string[] = [];
  let cur = '';
  let quoted = false;
  for (let i = 0; i < line.length; i++) {
    const c = line[i];
    if (quoted) {
      if (c === '"') {
        if (line[i + 1] === '"') { cur += '"'; i++; } else quoted = false;
      } else cur += c;
    } else if (c === '"') quoted = true;
    else if (c === ',') { out.push(cur); cur = ''; }
    else cur += c;
  }
  out.push(cur);
  return out;
}

/**
 * Μία γραμμή. Οι τιμές ΔΕΝ εκτίθενται ως raw record: κάθε ανάγνωση περνά από accessor που ξέρει
 * τι περίμενε ο καλών (κείμενο / αριθμός / boolean) και σπάει όταν δεν το βρίσκει.
 */
export interface PatternRow {
  /** Κείμενο, trimmed. Σπάει αν λείπει η στήλη. */
  str(col: string): string;
  /** Αριθμός. Σπάει αν λείπει η στήλη, αν το κελί είναι κενό, ή αν δεν είναι αριθμός. */
  num(col: string): number;
  /** Αριθμός ή `null` για κενό κελί. Σε μη αριθμητικό περιεχόμενο σπάει κανονικά. */
  numOrNull(col: string): number | null;
  /** `True`/`False` του pandas. Σπάει σε κενό ή σε οτιδήποτε άλλο. */
  bool(col: string): boolean;
  /** `True`/`False` ή `null` για κενό κελί. */
  boolOrNull(col: string): boolean | null;
}

export interface PatternTable {
  columns: readonly string[];
  rows: readonly PatternRow[];
}

/** Ένα read ανά αρχείο ανά build — η ίδια σελίδα ζητά τον ίδιο πίνακα πολλές φορές. */
const CACHE = new Map<string, PatternTable>();

function makeRow(name: string, lineNo: number, columns: readonly string[], cells: readonly string[]): PatternRow {
  const at = (col: string): string => {
    const i = columns.indexOf(col);
    if (i < 0) {
      throw new Error(`${name}.csv: λείπει η στήλη «${col}» (υπάρχουν: ${columns.join(', ')})`);
    }
    return cells[i].trim();
  };
  const numOrNull = (col: string): number | null => {
    const s = at(col);
    if (s === '') return null;
    const v = Number(s);
    if (!Number.isFinite(v)) {
      throw new Error(`${name}.csv γραμμή ${lineNo}: μη αριθμητική τιμή «${s}» στη στήλη «${col}»`);
    }
    return v;
  };
  const boolOrNull = (col: string): boolean | null => {
    const s = at(col);
    if (s === '') return null;
    if (s === 'True') return true;
    if (s === 'False') return false;
    throw new Error(`${name}.csv γραμμή ${lineNo}: η στήλη «${col}» δεν είναι True/False αλλά «${s}»`);
  };
  return {
    str: at,
    numOrNull,
    bool(col) {
      const v = boolOrNull(col);
      if (v === null) throw new Error(`${name}.csv γραμμή ${lineNo}: κενή τιμή στη στήλη «${col}»`);
      return v;
    },
    boolOrNull,
    num(col) {
      const v = numOrNull(col);
      if (v === null) throw new Error(`${name}.csv γραμμή ${lineNo}: κενή αριθμητική τιμή στη στήλη «${col}»`);
      return v;
    },
  };
}

/**
 * Το parsing χωριστά από το I/O, ώστε κάθε διαδρομή σφάλματος (λάθος πλήθος πεδίων, διπλή στήλη,
 * κενή κεφαλίδα) να ελέγχεται από test χωρίς fixture αρχεία στον φάκελο δεδομένων.
 */
export function parseTable(name: string, text: string): PatternTable {
  const lines = text.split(/\r?\n/).filter((l) => l.trim() !== '');
  if (lines.length < 2) throw new Error(`${name}.csv: κεφαλίδα χωρίς γραμμές δεδομένων`);
  const columns = parseCsvLine(lines[0]).map((c) => c.trim());
  if (columns.some((c) => c === '')) throw new Error(`${name}.csv: κενό όνομα στήλης στην κεφαλίδα`);
  const dup = columns.find((c, i) => columns.indexOf(c) !== i);
  if (dup) throw new Error(`${name}.csv: διπλή στήλη «${dup}»`);

  const rows: PatternRow[] = [];
  for (let n = 1; n < lines.length; n++) {
    const cells = parseCsvLine(lines[n]);
    if (cells.length !== columns.length) {
      throw new Error(`${name}.csv γραμμή ${n + 1}: ${cells.length} πεδία αντί για ${columns.length}`);
    }
    rows.push(makeRow(name, n + 1, columns, cells));
  }
  return { columns, rows };
}

function read(name: string): PatternTable {
  const cached = CACHE.get(name);
  if (cached) return cached;
  if (!NAME_RE.test(name)) {
    throw new Error(`patterns: άκυρο όνομα πίνακα «${name}» — περιμένω π.χ. «a5_stations», χωρίς διαδρομή ή κατάληξη`);
  }
  // Αν λείπει το CSV, η σελίδα που το ζήτησε δεν έχει νόημα και το build πρέπει να σπάσει — αλλά
  // το μήνυμα λέει πού έψαξε, αλλιώς ένα σκέτο ENOENT δεν οδηγεί πουθενά.
  let text: string;
  try {
    text = readFileSync(`${DIR}${name}.csv`, 'utf8');
  } catch (e) {
    throw new Error(`patterns: δεν διαβάστηκε το ${DIR}${name}.csv — ${(e as Error).message}`);
  }
  const table = parseTable(name, text);
  CACHE.set(name, table);
  return table;
}

/** Οι γραμμές ενός πίνακα, με τη σειρά του CSV. */
export function load(name: string): readonly PatternRow[] {
  return read(name).rows;
}

/** Τα ονόματα στηλών, με τη σειρά της κεφαλίδας. Για tests και για μηνύματα σφάλματος. */
export function columns(name: string): readonly string[] {
  return read(name).columns;
}

/** Οι γραμμές που ταιριάζουν σε ΟΛΑ τα ζεύγη στήλη→τιμή (σύγκριση κειμένου). */
export function where(rows: readonly PatternRow[], match: Record<string, string>): PatternRow[] {
  const pairs = Object.entries(match);
  return rows.filter((r) => pairs.every(([col, v]) => r.str(col) === v));
}

/** Ακριβώς μία γραμμή — σπάει σε 0 ή σε περισσότερες. Ποτέ «η πρώτη που βρέθηκε». */
export function one(rows: readonly PatternRow[], match: Record<string, string>): PatternRow {
  const hits = where(rows, match);
  const q = Object.entries(match).map(([k, v]) => `${k}=${v}`).join(', ');
  if (hits.length !== 1) throw new Error(`patterns: ${hits.length} γραμμές για ${q} — περίμενα ακριβώς 1`);
  return hits[0];
}

/**
 * Το πλήθος γραμμών που περίμενε ο καλών. Χρησιμοποιείται στις σελίδες αμέσως μετά από κάθε
 * φίλτρο: αν αλλάξει το CSV και βγουν 5 παράμετροι αντί για 4, το build σπάει αντί να αλλάξει
 * σιωπηλά η οθόνη (docs/24 §0: κάθε αριθμός έχει γραμμή στο §2 — άρα το πλήθος τους δεν αλλάζει μόνο του).
 */
export function expectCount<T>(rows: readonly T[], n: number, what: string): readonly T[] {
  if (rows.length !== n) throw new Error(`patterns: ${rows.length} ${what} αντί για ${n}`);
  return rows;
}
