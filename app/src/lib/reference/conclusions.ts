/**
 * ΤΑ ΣΥΜΠΕΡΑΣΜΑΤΑ ΜΙΑΣ ΠΕΡΙΟΧΗΣ (docs/50 D-62, D-64 · docs/24 §2.114). Στον Θερμαϊκό είναι πέντε.
 *
 * Διαβάζει ΜΟΝΟ το `conclusions.json` της (`tools/conclusions/build.py`). Η σελίδα δεν γράφει και δεν αλλάζει καμία
 * πρόταση, τη μεταφέρει. Η λήξη κρίνεται ΔΥΟ φορές: στο build εδώ, και στην ανάγνωση στο `/js/fresh.js`.
 */
// Με κατάληξη `.ts`, όπως τα υπόλοιπα reference: το φορτώνει και το `node --test`.
import { SOURCE_EL } from '../badge.ts';
import { derivedJson, TOPICS, type Region, type Topic } from '../regions.ts';
import { dec, athens, fmtDay, fmtLocal } from '../ui/time.ts';

export { TOPICS, type Topic };
export const TOPIC_EL: Record<Topic, string> = { sea: 'Θάλασσα', weather: 'Καιρός', air: 'Αέρας', wave: 'Κύμα', shellfish: 'Όστρακα' };
/** Πού ζει το τεκμήριο κάθε θέματος: η πρόταση της αρχικής είναι σύνδεσμος προς εκεί. */
export const TOPIC_PAGE: Record<Topic, string> = { sea: '/sea#temperature', weather: '/weather#wind', air: '/weather#air', wave: '/sea#wave', shellfish: '/sea#shellfish' };
/** Τι σημαίνει η ημερομηνία της πηγής: άλλο «ως», άλλο «πρόγνωση», άλλο «πότε το ελέγξαμε». */
const WHEN: Record<Topic, string> = { sea: 'ως', weather: 'πρόγνωση', air: 'πρόγνωση', wave: 'πρόγνωση', shellfish: 'έλεγχος' };
export const EXPIRED = 'Η προηγούμενη πρόταση έληξε. Περιμένουμε νεότερα στοιχεία.';
/** Το είδος της πηγής μπροστά από το όνομά της. Ρητά: το `SOURCE_EL` είναι για τα chips, και το toLowerCase δεν ξαναβάζει τόνους. */
export const KIND_EL: Record<string, string> = { satellite: 'Δορυφόρος', model: 'Μοντέλο', official: 'Επίσημη πηγή' };
const MAX_CHARS = 200;
const NB = '\u00a0';

export type Conclusion = {
  topic: Topic; label: string; speaks: boolean; text: string;
  /** Η αρχή της πρότασης που λέει ήδη το συμπέρασμα («Κύμα έως 1 m»): την ορίζει ο κανόνας που γράφει την πρόταση. Κενό: δεν ξεχωρίζει κάτι. */
  lead: string; note: string; why: string[]; verdict: string;
  source: { word: string; name: string; url: string; when: string | null };
  /** Η ημέρα ή το run πίσω από την πρόταση — υπάρχει και όταν το θέμα σωπαίνει. */
  base: string | null;
  validUntil: string | null;
  /** Μόνο στη θάλασσα: από ποια ημέρα ισχύει συνεχόμενα το «ασυνήθιστα». */
  since: string | null;
};

const read = (r: Region) => {
  const doc = derivedJson(r, 'conclusions.json');
  if (!doc) throw new Error(`conclusions.json: λείπει — τρέξε tools/conclusions/build.py --region ${r.slug}`);
  return doc;
};

/* eslint-disable @typescript-eslint/no-explicit-any */
export function parseConclusions(raw: unknown, now: Date, topics: readonly Topic[] = TOPICS): Conclusion[] {
  const items = (raw as any)?.items;
  const fail = (m: string): never => { throw new Error(`conclusions.json: ${m} — ξανατρέξε το tools/conclusions/build.py`); };
  if (!Array.isArray(items) || items.map((x) => x.topic).join() !== topics.join()) fail(`δεν έχει τα θέματα ${topics.join(', ')} με τη σειρά τους`);
  return items.map((x: any): Conclusion => {
    const topic = x.topic as Topic;
    const time = (t: unknown, name: string): string | null => {
      if (t === null) return null;
      if (typeof t !== 'string' || !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(t)) return fail(`${topic}: ${name} «${t}»`);
      return t;
    };
    const base = time(x.base_time, 'base_time'), until = time(x.valid_until, 'valid_until');
    const s = x.source;
    if (!(s?.kind in SOURCE_EL) || !(s.kind in KIND_EL) || !s.name || !/^https:\/\//.test(s.url)) fail(`${topic}: πηγή χωρίς είδος, όνομα ή σύνδεσμο`);
    const source = { word: KIND_EL[s.kind], name: s.name, url: s.url, when: base && `${WHEN[topic]} ${fmtDay(athens(base).date).replace(' ', NB)}` };
    const out = (speaks: boolean, text: string, why: string[]): Conclusion =>
      ({ topic, label: TOPIC_EL[topic], speaks, text, lead: speaks ? x.lead : '', note: speaks ? x.note : '', why, verdict: speaks ? x.verdict : 'silent', source, base, validUntil: until,
        since: speaks && /^\d{4}-\d\d-\d\d$/.test(x.values?.since ?? '') ? x.values.since : null });
    if (x.silent) {
      if (!x.reason) fail(`${topic}: σιωπή χωρίς αιτία`);
      return out(false, `Χωρίς πρόταση: ${x.reason}.`, []);
    }
    if (!x.sentence || x.sentence.length > MAX_CHARS || !x.evidence || !base) fail(`${topic}: πρόταση χωρίς τεκμήριο ή πολύ μεγάλη`);
    // Η σελίδα δείχνει την αρχή μεγάλη και τη συνέχεια από κάτω: αν δεν είναι κομμάτι της ίδιας πρότασης, κάτι θα χανόταν ή θα γραφόταν δύο φορές.
    if (typeof x.lead !== 'string' || !x.sentence.startsWith(x.lead)) fail(`${topic}: το lead «${x.lead}» δεν είναι η αρχή της πρότασης`);
    // Μόνο το επίσημο καθεστώς δεν λήγει: ισχύει ως την επόμενη πράξη. Κάθε άλλη πρόταση χωρίς ώρα λήξης σπάει το build.
    if (until === null && topic !== 'shellfish') fail(`${topic}: πρόταση χωρίς ώρα λήξης`);
    if (until !== null && Date.parse(until) <= now.getTime()) return out(false, EXPIRED, []);
    return out(true, x.sentence, [x.evidence, x.note, until ? `Ισχύει ως ${fmtLocal(until)}.` : 'Ισχύει ως την επόμενη απόφαση.'].filter(Boolean));
  });
}

/** Η πρόταση σε τρία κομμάτια που ξαναδίνουν ακριβώς την πρόταση: αρχή, στίξη ανάμεσα, συνέχεια. */
export function parts(c: Pick<Conclusion, 'text' | 'lead'>): [lead: string, joint: string, rest: string] {
  const tail = c.text.slice(c.lead.length), joint = c.lead ? /^[,:]?\s*/.exec(tail)![0] : '';
  return [c.lead, joint, tail.slice(joint.length)];
}

export const conclusions = (now: Date, r: Region): Conclusion[] => parseConclusions(read(r), now, r.topics);

/** Τα στοιχεία πίσω από μια πρόταση, ΜΟΝΟ όσο η πρόταση μιλά: ό,τι σώπασε ή έληξε δεν αφήνει πίσω του ούτε γράφημα. */
export function behind(topic: Topic, now: Date, r: Region): { said: Conclusion; values: any; from: string } | null {
  const raw = read(r);
  const said = parseConclusions(raw, now, r.topics).find((c) => c.topic === topic)!;
  return said.speaks ? { said, values: raw.items.find((x: any) => x.topic === topic).values, from: raw._meta.generated_at } : null;
}

/** Το id της πηγής ενός θέματος στο `data/catalog/sources.json`. */
export const sourceId = (r: Region, topic: Topic): string => read(r).items.find((x: any) => x.topic === topic).source.catalog;

/** Η δοκιμή στο ιστορικό της ΙΔΙΑΣ περιοχής, ή null αν δεν έγινε. Κάθε αριθμός των κανόνων έρχεται από εδώ. */
export const backtest = (r: Region): any => derivedJson(r, 'conclusions_backtest.json');

/** Γιατί ένα θέμα, ή ένα μισό του καιρού, δεν μιλά σε αυτή την περιοχή· null αν πέρασε τη δοκιμή του. Το κρίνει το `rules.py`, εδώ μόνο διαβάζεται. */
export const unproven = (r: Region, topic: Topic | 'wind' | 'rain'): string | null => {
  const b = backtest(r);
  return b ? b._meta.unproven[topic] : 'δεν έχει δοκιμαστεί ακόμη σε αυτή την περιοχή';
};
/**
 * Ποσοστό δοκιμής για την οθόνη: ακέραιο, όπως το έγραψε το `backtest.py`. Μόνο όταν η στρογγύλευση θα έδειχνε ότι πέρασε ένα όριο που δεν
 * πέρασε παίρνει ένα δεκαδικό: 652 στα 725 είναι 89,9 %, όχι «90 %».
 */
export const share = (pct: number, part: number, whole: number, need: number): string =>
  (100 * part < need * whole && pct >= need ? dec(Math.floor((1000 * part) / whole) / 10) : String(pct));
/* eslint-enable @typescript-eslint/no-explicit-any */
