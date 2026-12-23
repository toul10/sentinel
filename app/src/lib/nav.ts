/**
 * ΟΝΟΜΑΤΑ ΣΕΛΙΔΩΝ — από τον έναν πίνακα (`routes.json`). Τα διαβάζουν το μενού, η διαδρομή, το υποσέλιδο
 * (`layouts/Base.astro`) και κάθε σύνδεσμος που γράφει όνομα σελίδας, ώστε η ίδια σελίδα να μη λέγεται αλλιώς σε
 * δύο σημεία. Καθαρό module, κανένα `node:*` import.
 */
import { PAGES } from './routes.mjs';
export { to, pageId, BASE, REGION, PAGES } from './routes.mjs';

export const LABEL: Record<string, string> = {
  ...Object.fromEntries(PAGES.map((p) => [p.path, p.label])),
  // Οι δύο ενότητες του /method που απαντούν «τι επιτρέπεται να χτιστεί» και «τι μάθαμε» — anchors,
  // όχι σελίδες (ia_plan 01 §3.2). Το nav και η διαδρομή δεν τα διαβάζουν.
  '/method#readiness': 'Ετοιμότητα δεδομένων', '/method#learned': 'Τι έχουμε μάθει',
};

/** Όνομα σελίδας — ΣΠΑΕΙ το build για διαδρομή που δεν έχει όνομα, αντί να τυπώσει «undefined». */
export function label(href: string): string {
  const l = LABEL[href];
  if (!l) throw new Error(`nav: η διαδρομή «${href}» δεν έχει όνομα στο routes.json`);
  return l;
}

/**
 * Στο κινητό το μενού δείχνει το σύντομο όνομα («Θάλασσα» αντί «Θάλασσα & νερά»): με τα πλήρη, η τελευταία από τις πέντε
 * κοβόταν στα 390 px. Το σύντομο είναι ΠΑΝΤΑ η αρχή του πλήρους, άρα η ίδια σελίδα δεν αποκτά δεύτερο όνομα.
 */
export function navLabel(href: string): [string, string] {
  const p = PAGES.find((x) => x.path === href);
  const full = label(href), short = p?.short ?? full;
  if (!full.startsWith(short)) throw new Error(`nav: το σύντομο όνομα «${short}» δεν είναι η αρχή του «${full}»`);
  return [short, full.slice(short.length)];
}

/** Το μενού, με τη σειρά του πίνακα, και ο γονέας κάθε υποσελίδας. */
export const NAV: string[] = PAGES.filter((p) => p.nav).map((p) => p.path);
export const PARENT: Record<string, string> = Object.fromEntries(
  PAGES.filter((p) => p.parent).map((p) => [p.path, p.parent!]));

/**
 * Η ΑΡΜΟΔΙΑ ΑΡΧΗ ΓΙΑ ΤΗΝ ΚΟΛΥΜΒΗΣΗ — ΕΞΩΤΕΡΙΚΟΣ ΠΡΟΟΡΙΣΜΟΣ (docs/24 §5.4, ia_plan 01 §3.2). Το υποσέλιδο
 * τον έχει σε κάθε σελίδα: όπου γράφουμε «Δεν αφορά κολύμβηση», ο αναγνώστης βρίσκει και πού να κοιτάξει.
 */
export const BATHING = { href: 'https://bathingwaterprofiles.gr/', site: 'bathingwaterprofiles.gr', body: 'ΥΠΕΝ' } as const;
