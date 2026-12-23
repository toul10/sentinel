/**
 * ΔΙΕΥΘΥΝΣΕΙΣ — διαβάζει τον έναν πίνακα (`routes.json`) και φτιάχνει τις δημόσιες διευθύνσεις.
 *
 * Μέσα στον κώδικα μια σελίδα λέγεται με τη διαδρομή της ΜΕΣΑ στην περιοχή: `/map`, `/status`. Το `/thermaikos`
 * μπαίνει ΜΟΝΟ εδώ. Γι' αυτό τα tests, το docs/24 και το μητρώο ισχυρισμών γράφουν `/map`. Κάθε άλλη περιοχή παίρνει τον
 * δικό της σύνδεσμο από το ίδιο `linker` (`regions.ts`), με όσες από αυτές τις σελίδες έχει.
 *
 * `.mjs` και όχι `.ts`: το διαβάζουν και το `astro.config.mjs` και το `scripts/check_numbers.mjs`.
 */
import table from './routes.json' with { type: 'json' };

export const REGION = table.region;
export const BASE = `/${table.region.slug}`;
/** @typedef {{ path: string, label: string, short?: string, nav?: boolean, parent?: string }} Page */
/** @type {Page[]} */
export const PAGES = table.pages;
/** @type {{ from: string, to: string, status: number }[]} */
export const REDIRECTS = table.redirects;

/**
 * Δημόσια διεύθυνση: `to('/map#s2')` → `/thermaikos/map/#s2`. Πάντα με τελική κάθετο, ώστε κανένας εσωτερικός
 * σύνδεσμος να μην περνά από redirect. ΣΠΑΕΙ το build για σελίδα που δεν υπάρχει στον πίνακα.
 * @param {string} slug
 * @param {Page[]} pages
 * @returns {(href: string) => string}
 */
export function linker(slug, pages) {
  const known = new Set(pages.map((p) => p.path));
  return (href) => {
    const m = /^(\/[a-z0-9-]*)(\?[^#]*)?(#.*)?$/.exec(href);
    if (!m || !known.has(m[1])) throw new Error(`routes: δεν υπάρχει σελίδα για τον σύνδεσμο «${href}»`);
    return `/${slug}${m[1] === '/' ? '/' : `${m[1]}/`}${m[2] ?? ''}${m[3] ?? ''}`;
  };
}

/** Οι σύνδεσμοι του Θερμαϊκού. */
export const to = linker(table.region.slug, PAGES);

/**
 * Το αντίστροφο: `/thermaikos/map/` → `/map`. Ό,τι δεν ανήκει στην περιοχή γυρίζει όπως είναι (`/404.html`).
 * @param {string} url
 */
export function pageId(url) {
  const p = url.replace(/[?#].*$/, '').replace(/\/+$/, '') || '/';
  if (p === BASE) return '/';
  return p.startsWith(`${BASE}/`) ? p.slice(BASE.length) : p;
}
