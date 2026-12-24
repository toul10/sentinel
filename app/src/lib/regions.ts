/**
 * ΠΕΡΙΟΧΕΣ (Φάση 4, D-64) — διαβάζει το `config/regions/<slug>.json`, το ίδιο αρχείο με τα εργαλεία (`tools/regions.py`).
 *
 * ΜΙΑ ΝΕΑ ΠΕΡΙΟΧΗ ΔΕΝ ΧΡΕΙΑΖΕΤΑΙ ΚΩΔΙΚΑ: οι σελίδες `pages/[region]/` βγαίνουν από το αρχείο της και από τον φάκελό της στο
 * `data/derived/<slug>/`. Ο Θερμαϊκός (`home`) έχει τις δικές του σελίδες στο `pages/thermaikos/`, με τα ίδια κοινά κομμάτια από κάτω.
 *
 * Η ΠΕΡΙΟΧΗ ΔΙΝΕΤΑΙ ΠΑΝΤΑ ΡΗΤΑ: κανένας αναγνώστης δεν έχει προεπιλογή, ώστε μια σελίδα που την ξεχνά να σπάει και όχι να δείχνει
 * σιωπηλά τον Θερμαϊκό. Αδημοσίευτη περιοχή χτίζεται ΜΟΝΟ με `REGIONS=all` (`npm run build:regions`), σε άλλον φάκελο από το `dist`.
 */
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { PAGES, REGION as HOME_ROUTE, linker, type Page } from './routes.mjs';

export const TOPICS = ['sea', 'weather', 'air', 'wave', 'shellfish'] as const;
export type Topic = (typeof TOPICS)[number];
export type MapBox = { west: number; east: number; south: number; north: number };
type LatLon = { lat: number; lon: number };

type Config = {
  slug: string; published: boolean; name: string; gen: string; acc: string;
  point: LatLon & { label: string };
  map: { box: MapBox; coast: MapBox; towns: string[] };
  sea?: { near: string; pixel: LatLon; box: MapBox; in_situ?: string };
  weather?: { at: string; of: string; station: { id: string; name: string }; point?: LatLon };
  air?: { box: MapBox; city: string; stations: Record<string, string>; stations_of: string; street?: { id: string; of: string } };
  wave?: { at: string; note: string; box: MapBox; area: [number, number][] };
  shellfish?: { authority: string };
  /** Η τρισδιάστατη σκηνή της αρχικής (D-67). Περιοχή χωρίς αυτήν δείχνει τον στατικό χάρτη. */
  scene?: { box: MapBox; land_x: number; sea_x: number; station: LatLon; pins: Partial<Record<Topic, string>>; places: (LatLon & { name: string; big: boolean })[]; views?: Record<string, SceneView> };
};
/** Από πού ανοίγει μια σελίδα (D-68): θέση και στροφή της κάμερας, και η ώρα που δίνει το φως. */
export type SceneView = { label: string; x: number; z: number; dist: number; az: number; el: number; shift: [number, number]; at: string };
export type Region = Config & {
  home: boolean; topics: Topic[]; pages: Page[];
  /** Σελίδα ΤΗΣ ΠΕΡΙΟΧΗΣ → δημόσια διεύθυνση. Σπάει για σελίδα που η περιοχή δεν έχει. */
  to: (href: string) => string;
  /** Πού γράφονται οι κανόνες και η δοκιμή τους. */
  rules: string;
};

/* Ο φάκελος του repo, από όποιο βάθος κι αν τρέχει το module: `src/lib/` στα tests, chunk του build αλλιώς. */
export const ROOT = (() => {
  for (let d = dirname(fileURLToPath(import.meta.url)); d !== dirname(d); d = dirname(d)) if (existsSync(join(d, 'config', 'regions'))) return d;
  throw new Error('regions: δεν βρέθηκε το config/regions');
})();

/** Όσες σελίδες χτίζονται για κάθε περιοχή. Οι υπόλοιπες του πίνακα είναι του Θερμαϊκού. */
const COMMON: Record<string, readonly Topic[] | null> = { '/': null, '/sea': ['sea', 'wave', 'shellfish'], '/weather': ['weather', 'air'], '/data': null };

export function toRegion(cfg: Config): Region {
  const home = cfg.slug === HOME_ROUTE.slug;
  const topics = TOPICS.filter((t) => cfg[t]);
  const pages = home ? PAGES : PAGES.filter((p) => p.path in COMMON && (!COMMON[p.path] || COMMON[p.path]!.some((t) => topics.includes(t))));
  return { ...cfg, home, topics, pages, to: linker(cfg.slug, pages), rules: home ? '/method#conclusions' : '/data#rules' };
}

export const REGIONS: Region[] = readdirSync(join(ROOT, 'config', 'regions')).filter((f) => f.endsWith('.json')).sort()
  .map((f) => toRegion(JSON.parse(readFileSync(join(ROOT, 'config', 'regions', f), 'utf8'))));

export function region(slug: string): Region {
  const r = REGIONS.find((x) => x.slug === slug);
  if (!r) throw new Error(`regions: δεν υπάρχει το config/regions/${slug}.json`);
  return r;
}

export const HOME: Region = region(HOME_ROUTE.slug);
/** Όσες χτίζονται τώρα. */
export const BUILT: Region[] = REGIONS.filter((r) => r.published || process.env.REGIONS === 'all');

/**
 * Ένα παραγόμενο αρχείο της περιοχής. Λείπει από δημοσιευμένη = σφάλμα, εκτός αν είναι `optional`. Λείπει από δοκιμαστική = null, και η
 * σελίδα το λέει: μια νέα περιοχή χτίζεται από την πρώτη ημέρα, πριν έρθουν όλα τα στοιχεία της.
 */
export function derived(r: Region, name: string, optional = !r.published): string | null {
  const p = join(ROOT, 'data', 'derived', r.home ? '' : r.slug, name);
  if (existsSync(p)) return readFileSync(p, 'utf8');
  if (!optional) throw new Error(`${name}: λείπει για την περιοχή ${r.slug}`);
  return null;
}

/** Το ίδιο, για JSON με `_meta`. Αρχείο άλλης περιοχής σπάει το build: ένα λάθος copy θα έδειχνε ξένους αριθμούς με τον δικό της τίτλο. */
/* eslint-disable-next-line @typescript-eslint/no-explicit-any */
export function derivedJson(r: Region, name: string, optional?: boolean): any {
  const text = derived(r, name, optional);
  if (text === null) return null;
  const doc = JSON.parse(text);
  const whose = doc._meta?.region ?? HOME_ROUTE.slug;
  if (whose !== r.slug) throw new Error(`${name}: είναι της περιοχής ${whose}, όχι της ${r.slug}`);
  return doc;
}

const COUNT_EL = ['', 'έναν', 'δύο', 'τρεις', 'τέσσερις', 'πέντε', 'έξι'];
/** «τρεις σταθμούς της πόλης»: πόσοι και ποιοι, από το αρχείο της περιοχής. */
export const stationsEl = (r: Region): string => {
  const n = Object.keys(r.air!.stations).length;
  return `${COUNT_EL[n] ?? n} ${n === 1 ? 'σταθμό' : 'σταθμούς'} ${r.air!.stations_of}`;
};
