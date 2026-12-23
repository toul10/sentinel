/**
 * ΟΙΚΟΓΕΝΕΙΕΣ = ΣΥΝΟΛΑ ΔΕΔΟΜΕΝΩΝ ΤΟΥ ΚΑΤΑΛΟΓΟΥ (`dataset`). Σειρά: κατηγορία πηγής με τη σειρά του λεξιλογίου, μετά
 * περισσότερες σειρές πρώτα. Κάθε ομάδα έχει ΜΙΑ κατηγορία πηγής και ΜΙΑ άδεια — αν ποτέ όχι, σπάει το build αντί να
 * τυπώσει λάθος badge σε μισή ομάδα. Τη διαβάζουν οι πηγές και ο πίνακας διαθεσιμότητας της `/data`.
 */
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { datasets, type Entry } from './catalog.ts';
import { SOURCE_CLASSES } from '../badge.ts';

const fmt = (iso: string) => `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}`;
const mon = (iso: string) => `${iso.slice(5, 7)}/${iso.slice(0, 4)}`;

/* ΜΗΝΑΣ ΟΠΟΥ Η ΠΗΓΗ ΔΙΝΕΙ ΜΗΝΑ. Τα μηνιαία αρχεία ΕΚΒΥ γράφουν «01» ως ετικέτα μήνα, όχι ημέρα (`docs/24` §2.93:
   2.126 σημεία `date_precision = month`). Η σημαία ζει ΑΝΑ ΣΗΜΕΙΟ στα `public/data/series/<id>.json` — όχι στον
   κατάλογο — και 47 σειρές ΕΚΒΥ είναι ΜΕΙΚΤΕΣ. Άρα η ακρίβεια του «Από» είναι του ΠΡΩΤΟΥ σημείου και του «Έως» του
   ΤΕΛΕΥΤΑΙΟΥ, όχι μία σημαία ανά σειρά. Οι μηνιαίοι μέσοι μοντέλου (`resolution` «μηνιαίος μέσος») έχουν
   ημερομηνία-αντιπρόσωπο (15 του μήνα) χωρίς σημαία: κι αυτοί γράφονται ως μήνας.
   `process.cwd()` = `app/` (npm scripts, CI `working-directory: app`), όπως στα semantics tests. */
const SERIES = join(process.cwd(), 'public', 'data', 'series');
const monthlyMean = (d: Entry) => /^μηνιαί/.test(d.resolution);
const all = datasets();
const precision = new Map<string, { start: boolean; end: boolean }>();
for (const d of all) {
  const pts = JSON.parse(readFileSync(join(SERIES, `${d.id}.json`), 'utf8')).points as { t: string; date_precision?: string }[];
  const isMonth = (iso: string) => monthlyMean(d) || pts.find((p) => p.t.slice(0, 10) === iso)?.date_precision === 'month';
  precision.set(d.id, { start: isMonth(d.start), end: isMonth(d.end) });
}

/** Αρχή ή τέλος μιας σειράς, με την ακρίβεια που δίνει η πηγή: ημέρα ή σκέτος μήνας. */
export const seriesDate = (d: Entry, k: 'start' | 'end'): string => (precision.get(d.id)![k] ? mon(d[k]) : fmt(d[k]));

/* ΜΕΤΡΗΣΗ ΤΡΙΤΟΥ (`docs/24` §2.22): η πλατφόρμα δεν έχει δικά της όργανα (D-60), άρα κάθε μέτρηση του καταλόγου είναι άλλου. */
export const thirdParty = (d: Entry): boolean => d.source === 'in_situ';

export type Family = { name: string; rows: Entry[]; source: Entry['source']; licence: string; head: Entry; from: string; to: string };

const list: Family[] = [...new Set(all.map((d) => d.dataset))]
  .map((name) => {
    const rows = all.filter((d) => d.dataset === name)
      .sort((a, b) => a.label.localeCompare(b.label, 'el') || b.n - a.n);
    for (const k of ['source', 'licence', 'provider'] as const) {
      if (new Set(rows.map((r) => String(r[k]))).size > 1) throw new Error(`data: το σύνολο «${name}» έχει πάνω από μία τιμή ${k}`);
    }
    const first = [...rows].sort((a, b) => a.start.localeCompare(b.start))[0];
    const last = [...rows].sort((a, b) => b.end.localeCompare(a.end))[0];
    return { name, rows, source: rows[0].source, licence: rows[0].licence, head: rows[0],
      from: seriesDate(first, 'start'), to: seriesDate(last, 'end') };
  })
  .sort((a, b) => SOURCE_CLASSES.indexOf(a.source) - SOURCE_CLASSES.indexOf(b.source) || b.rows.length - a.rows.length);

export const families = {
  all: list as readonly Family[],
  /** Μία οικογένεια με το όνομά της — σπάει αν ο κατάλογος δεν την έχει. */
  of(name: string): Family {
    const f = list.find((x) => x.name === name);
    if (!f) throw new Error(`data: η οικογένεια «${name}» της provenance.ts δεν υπάρχει στο catalog.json`);
    return f;
  },
};
