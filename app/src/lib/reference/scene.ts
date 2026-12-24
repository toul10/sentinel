/**
 * Η ΣΚΗΝΗ ΤΗΣ ΑΡΧΙΚΗΣ, ΟΠΩΣ ΤΗ ΔΙΝΕΙ ΤΟ BUILD ΣΤΟ `lib/scene/page.js` (docs/50 D-67 · docs/24 §2.118).
 *
 * ΤΡΕΙΣ ΚΑΝΟΝΕΣ
 *  1. Η σκηνή της αρχικής δείχνει ΠΟΥ ισχύει κάθε πρόταση, ποτέ τιμή. Τιμή πάνω στο νερό έχει μόνο το `/sea` (`film.ts`). Το πού βγαίνει από τα
 *     ίδια αρχεία που έκριναν την πρόταση: το pixel του δορυφόρου, ο σταθμός του αεροδρομίου, το κελί του CAMS, η περιοχή του κύματος.
 *  2. Άνεμος και βροχή ΜΟΝΟ όσο μιλά η πρόταση του καιρού και το πεδίο είναι από το ΙΔΙΟ run. Αλλιώς η οθόνη θα έδειχνε άλλη πρόγνωση από αυτή που
 *     γράφει. Πεδίο από άλλο run δεν σπάει το build: η ανανέωση μπορεί να πετύχει τη μία λήψη και όχι την άλλη.
 *  3. Θέμα που σωπαίνει ή έληξε δεν έχει ούτε σημείο.
 */
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { derivedJson, ROOT, type MapBox, type Region, type Topic } from '../regions.ts';
import { conclusions, behind } from './conclusions.ts';

export type Rect = [west: number, south: number, east: number, north: number];
export type Spot = { rect: Rect; pin: string; sea?: true; marks?: true };
type File = { url: string; w: number; h: number; unit: number };
export type SceneClient = {
  box: MapBox; km: [number, number]; at: [number, number]; land_x: number; sea_x: number;
  files: Record<'l' | 's', { relief: File; mask: string; skin: string }>;
  spots: Partial<Record<Topic, Spot>>;
  field: { url: string; until: string; end: string } | null;
};
export type Scene = { client: SceneClient; shotAt: string; still: { wide: string; tall: string } };

const PUBLIC = join(ROOT, 'app', 'public');
/** Γύρω από ένα σημείο: μισό πλάτος σε μοίρες μήκους, ύψος στο ίδιο μήκος εδάφους. */
const around = (lat: number, lon: number, d: number): Rect => { const k = Math.cos((lat * Math.PI) / 180); return [lon - d, lat - d * k, lon + d, lat + d * k]; };
const hull = (pts: [number, number][], pad = 0): Rect => [Math.min(...pts.map((p) => p[0])) - pad, Math.min(...pts.map((p) => p[1])) - pad, Math.max(...pts.map((p) => p[0])) + pad, Math.max(...pts.map((p) => p[1])) + pad];

/** Πού ισχύει η πρόταση ενός θέματος. Τα ζωντανά σημεία και οι ακίνητες εικόνες των σελίδων βγαίνουν από εδώ. */
export function spotOf(t: Topic, r: Region, zones: { lat: number; lon: number }[] = []): Spot | null {
  const cfg = r.scene!, pin = cfg.pins[t] ?? '';
  if (t === 'sea') return { rect: around(r.sea!.pixel.lat, r.sea!.pixel.lon, 0.006), pin };
  if (t === 'weather') return { rect: around(cfg.station.lat, cfg.station.lon, 0.012), pin };
  if (t === 'air') { const c = derivedJson(r, 'cams_air_forecast.json')._meta.cell; return { rect: [c.lon - 0.05, c.lat - 0.05, c.lon + 0.05, c.lat + 0.05], pin }; }
  if (t === 'wave') return { rect: hull(r.wave!.area), pin, sea: true };
  return zones.length > 0 ? { rect: hull(zones.map((z) => [z.lon, z.lat]), 0.01), pin: '', marks: true } : null;
}

export type Shot = { src: string; pin: string; left: number; top: number; shotAt: string };
/** Η ακίνητη εικόνα του σημείου ενός θέματος (`tools/scene/poster.mjs`), με τη θέση της ετικέτας σε ποσοστά. Null αν δείχνει άλλο σημείο
 * από το σημερινό: μια πηγή που άλλαξε κελί δεν πρέπει να σταματήσει την ανανέωση, μόνο να χάσει την εικόνα της. */
export function shot(t: Topic, r: Region): Shot | null {
  if (!r.scene || t === 'shellfish') return null;
  const spot = spotOf(t, r)!, m = derivedJson(r, 'scene.json')._meta.shots?.[t];
  if (!m || JSON.stringify(m.rect) !== JSON.stringify(spot.rect)) return null;
  return { src: `/scene/${r.slug}-at-${t}.webp?v=${m.sha256.slice(0, 8)}`, pin: spot.pin, left: m.left, top: m.top, shotAt: derivedJson(r, 'scene.json')._meta.image.acquired_at };
}

export type View = { label: string; wide: string; tall: string; shotAt: string };
/** Η ίδια σκηνή από άλλη πλευρά, στην αρχή μιας σελίδας (D-68). Null όπου η περιοχή δεν έχει σκηνή ή κάδρο γι' αυτήν. */
export function view(path: string, r: Region): View | null {
  const cfg = r.scene?.views?.[path];
  if (!cfg) return null;
  const m = derivedJson(r, 'scene.json')._meta, v = m.views?.[path] as Record<'wide' | 'tall', string> | undefined;
  const url = (k: 'wide' | 'tall') => `/scene/${r.slug}-view-${path.slice(1)}-${k}.webp?v=${v![k].slice(0, 8)}`;
  return v ? { label: cfg.label, wide: url('wide'), tall: url('tall'), shotAt: m.image.acquired_at } : null;
}

/** Η εικόνα των ζωνών οστράκων ΧΩΡΙΣ σημάδια, με τη θέση κάθε ζώνης σε ποσοστά. Τα σημάδια τα βάζει η σελίδα: η κατάσταση αλλάζει, η εικόνα όχι. */
export function zoneShot(r: Region, zones: { lat: number; lon: number }[]): { src: string; at: Record<string, [number, number]> } | null {
  const m = r.scene && derivedJson(r, 'scene.json')._meta.shots?.shellfish, spot = m && spotOf('shellfish', r, zones);
  return spot && JSON.stringify(m.rect) === JSON.stringify(spot.rect) ? { src: `/scene/${r.slug}-at-shellfish.webp?v=${m.sha256.slice(0, 8)}`, at: m.zones } : null;
}

/** Η αναφορά που ζητούν οι τρεις πηγές της σκηνής. Γράφεται όπου φαίνεται η σκηνή ή ένα καρέ της. */
export const sceneCredit = (shotAt: string) => `Contains modified Copernicus Sentinel data ${shotAt.slice(0, 4)}. EMODnet Bathymetry DTM και ESA WorldCover 2021, CC BY 4.0.`;

/** Ό,τι χρειάζεται η μηχανή για να ζωγραφίσει τον κόλπο, σε όποια σελίδα κι αν είναι: κουτί, υπερύψωση, αρχεία. */
export function ground(r: Region): Pick<SceneClient, 'box' | 'km' | 'land_x' | 'sea_x' | 'files'> {
  const cfg = r.scene!, meta = derivedJson(r, 'scene.json')._meta, b = cfg.box;
  if (JSON.stringify(meta.box) !== JSON.stringify(b) || meta.land_x !== cfg.land_x || meta.sea_x !== cfg.sea_x) throw new Error('scene.json: άλλο κουτί ή υπερύψωση από το αρχείο της περιοχής — ξανατρέξε το tools/scene/build_scene.py');
  const file = (name: string) => {
    const f = meta.files[name];
    if (!f || !existsSync(join(PUBLIC, 'scene', name))) throw new Error(`σκηνή: λείπει το app/public/scene/${name}`);
    return { url: `/scene/${name}?v=${f.sha256.slice(0, 8)}`, w: f.width, h: f.height, unit: meta.unit_m };
  };
  return {
    box: b, km: [(b.east - b.west) * 111.195 * Math.cos((((b.south + b.north) / 2) * Math.PI) / 180), (b.north - b.south) * 111.195], land_x: cfg.land_x, sea_x: cfg.sea_x,
    files: Object.fromEntries((['l', 's'] as const).map((k) => [k, { relief: file(`${r.slug}-relief-${k}.bin`), mask: file(`${r.slug}-mask-${k}.webp`).url, skin: file(`${r.slug}-skin-${k}.webp`).url }])) as SceneClient['files'],
  };
}

export function scene(now: Date, r: Region, zones: { lat: number; lon: number }[] = []): Scene | null {
  if (!r.scene) return null;
  const g = ground(r), b = g.box;
  const spots: SceneClient['spots'] = {};
  for (const c of conclusions(now, r)) { const s = c.speaks && spotOf(c.topic, r, zones); if (s) spots[c.topic] = s; }
  return {
    client: { ...g, at: [(b.south + b.north) / 2, (b.west + b.east) / 2], spots, field: field(now, r) },
    shotAt: derivedJson(r, 'scene.json')._meta.image.acquired_at,
    still: { wide: `/scene/${r.slug}-still-wide.webp`, tall: `/scene/${r.slug}-still-tall.webp` },
  };
}

/** Το πεδίο ανέμου και βροχής, ή null αν δεν είναι του ίδιου run με την πρόταση ή δεν φτάνει ως το τέλος της. */
export function field(now: Date, r: Region, load = (): any => { const p = join(PUBLIC, 'scene', `${r.slug}-field.json`); return existsSync(p) ? JSON.parse(readFileSync(p, 'utf8')) : null; }): SceneClient['field'] { // eslint-disable-line @typescript-eslint/no-explicit-any
  const b = r.topics.includes('weather') ? behind('weather', now, r) : null, m = b && load()?._meta;
  if (!b || !m || m.region !== r.slug || m.run_at !== b.said.base || JSON.stringify(m.box) !== JSON.stringify(r.scene?.box)) return null;
  const last = Date.parse(m.from) + (m.hours - 1) * 3_600_000, end = b.values.window_end as string;
  if (last < Math.min(Date.parse(end), Date.parse(b.said.validUntil!))) return null;
  return { url: `/scene/${r.slug}-field.json?v=${m.fetched_at.replace(/\D/g, '')}`, until: b.said.validUntil!, end };
}
