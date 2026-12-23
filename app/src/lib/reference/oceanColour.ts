/**
 * ΧΡΩΜΑ ΝΕΡΟΥ 100 m — Η ΤΕΛΕΥΤΑΙΑ ΕΓΚΥΡΗ ΔΟΡΥΦΟΡΙΚΗ ΠΑΡΑΤΗΡΗΣΗ (live-data Phase 5, owner 2026-09-14).
 *
 * Διαβάζει ΜΟΝΟ ό,τι έγραψε το `tools/analysis/hr_latest_view.py`: `data/derived/hr_ocean_colour_latest.json` και τα
 * `app/public/sat/oc100-*.webp`. Καμία κλήση σε server στο build ή στον browser (CSP `img-src 'self'`).
 *
 * ΤΙ ΕΙΝΑΙ: εκτίμηση επιφάνειας από τον Sentinel-2 (Copernicus Marine, OCEANCOLOUR_MED_BGC_HR_L3_NRT_009_205) για
 * ΜΙΑ ημέρα. ΤΙ ΔΕΝ ΕΙΝΑΙ: μέτρηση του σταθμού, «τώρα», δείκτης ποιότητας νερού, πρόβλεψη πλουμίου (C-5).
 *   • Θολότητα σε FNU — ΠΟΤΕ μετατροπή σε NTU (ο αισθητήρας του σταθμού θα μετρά NTU· δύο σειρές, όχι μία).
 *   • Καμία από τις τρεις μεταβλητές δεν έχει τοπική επικύρωση στα 100 m. Η ετυμηγορία της χλωροφύλλης
 *     «VALIDATED SAME-DAY SPATIAL CONTEXT» (`badge.ts`) μετρήθηκε στο OLCI 300 m και ΔΕΝ δανείζεται εδώ.
 *   • Διαφανές pixel = καμία έγκυρη παρατήρηση (σύννεφο, μάσκα, καμία διέλευση) — ποτέ μηδέν.
 *
 * Ένα `_meta` που δεν ταιριάζει με τα αρχεία του, ή με άλλες μονάδες, ή χωρίς DOI στην αναφορά, σπάει το build.
 */
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
// Με κατάληξη `.ts`, όπως το `chl.ts`: το module το φορτώνει και το `node --test` (`oceanColour.test.ts`), που δεν μαντεύει κατάληξη.
import { oceanColourAvailability, type AvailabilityVerdict } from '../freshness.ts';

export type OcKey = 'tur' | 'spm' | 'chl';
type VarName = 'TUR' | 'SPM' | 'CHL';
export type OcDay = {
  date: string; valid_pixels: number; valid_fraction: number; gate_passed: boolean; sentinel2_datatakes?: string[];
};
export type OcVar = {
  key: OcKey; units: string; long_name: string | null;
  scale: { lo: number; hi: number; log10: boolean; ticks: number[]; palette: string; palette_stops: string[] };
  stats: { valid: number; transparent: number; below_scale: number; above_scale: number };
  validation: string;
  file: { path: string; width: number; height: number; bytes: number; sha256: string };
};
export type OceanColourLatest = {
  product_id: string; dataset_id: string; doi: string; doi_url: string; producer: string | null;
  platform: string | null; sensor: string | null; source: string | null; product_version: string | null;
  timestamp_semantics: string; qc: string; latency: string; fetched_at: string; generated_at: string;
  window: { first_day: string; delivered_last_day: string; days: OcDay[]; sentinel2_crosscheck: string | null };
  grid: { nlat: number; nlon: number; bounds: { south: number; north: number; west: number; east: number } };
  water_mask: { pixels: number; source: string };
  gate: { threshold: number; source: string; applies_to: string };
  image: (OcDay & { partial: boolean; carried_over: boolean }) | null;
  latest_gated_day: string | null;
  reference_point: {
    lat: number; lon: number; pixel: { lat: number; lon: number; distance_m: number };
    valid_on_image_day: boolean; nearest_valid_on_image_day_m: number | null; last_valid_day_in_window: string | null;
  } | null;
  variables: Partial<Record<VarName, OcVar>>;
  licence: string; attribution: string; not_measuring: string;
};

export const PRODUCT_ID = 'OCEANCOLOUR_MED_BGC_HR_L3_NRT_009_205';
export const DATASET_ID = 'cmems_obs_oc_med_bgc_tur-spm-chl_nrt_l3-hr-mosaic_P1D-m';
/** Μονάδες ΑΥΤΟΥΣΙΕΣ του NetCDF → πώς γράφονται στην οθόνη. Ίδιο μέγεθος, καμία μετατροπή. */
const VARS: { name: VarName; key: OcKey; units: string; unitLabel: string; title: string }[] = [
  { name: 'TUR', key: 'tur', units: 'FNU', unitLabel: 'FNU', title: 'Θολότητα' },
  { name: 'SPM', key: 'spm', units: 'g m-3', unitLabel: 'g/m³', title: 'Αιωρούμενα σωματίδια' },
  { name: 'CHL', key: 'chl', units: 'mg m-3', unitLabel: 'mg/m³', title: 'Χλωροφύλλη-a' },
];
const ATTRIBUTION_HEAD = 'Generated using E.U. Copernicus Marine Service Information';

const firstExisting = (cands: string[]) =>
  cands.map((p) => fileURLToPath(new URL(p, import.meta.url))).find((p) => existsSync(p)) ?? null;
/* Δύο βάθη, όπως στο `sentinel2.ts`: dev/test στο `src/lib/reference/`, build σε chunk του `dist/`. */
const META = firstExisting(['../../../../data/derived/hr_ocean_colour_latest.json', '../../../data/derived/hr_ocean_colour_latest.json']);
const inPublic = (webPath: string) => firstExisting([`../../../public${webPath}`, `../../public${webPath}`]);
const ISO_DAY = /^\d{4}-\d{2}-\d{2}$/;

function fail(msg: string): never {
  throw new Error(`hr_ocean_colour_latest.json: ${msg} — ξανατρέξε το tools/analysis/hr_latest_view.py`);
}

/** Το τελευταίο artefact — ή null αν δεν έχει παραχθεί ποτέ (η σελίδα λέει «Μη διαθέσιμο», ποτέ κενό κόλπο). */
export function oceanColourLatest(): OceanColourLatest | null {
  if (!META) return null;
  const m = (JSON.parse(readFileSync(META, 'utf8')) as { _meta?: OceanColourLatest })._meta;
  if (!m) fail('λείπει το _meta');
  if (m.product_id !== PRODUCT_ID || m.dataset_id !== DATASET_ID) fail(`άλλο προϊόν «${m.product_id} / ${m.dataset_id}»`);
  if (!m.doi || m.attribution !== `${ATTRIBUTION_HEAD}; https://doi.org/${m.doi}`) fail('η αναφορά θέλει την πρόταση του Copernicus Marine ΚΑΙ το DOI');
  if (m.gate?.threshold !== 0.8) fail(`πύλη κάλυψης ${m.gate?.threshold} ≠ 0,80 (C-5)`);
  if (!ISO_DAY.test(m.window?.delivered_last_day ?? '')) fail('χωρίς delivered_last_day');
  const b = m.grid?.bounds;
  if (!b || !(b.south < b.north && b.west < b.east) || b.south < 40 || b.north > 41 || b.west < 22 || b.east > 24) fail('άκυρα όρια πλέγματος');
  if (m.image) {
    if (!ISO_DAY.test(m.image.date) || m.image.date > m.window.delivered_last_day) fail(`ημέρα εικόνας «${m.image.date}» μετά την τελευταία παράδοση`);
    if (m.image.partial !== m.image.valid_fraction < m.gate.threshold) fail('η σήμανση ΜΕΡΙΚΗΣ δεν ταιριάζει με την κάλυψη');
    const cells = m.grid.nlat * m.grid.nlon;
    const ymd = m.image.date.replaceAll('-', '');
    for (const v of VARS) {
      const x = m.variables[v.name];
      if (!x) fail(`λείπει η μεταβλητή ${v.name}`);
      if (x.units !== v.units) fail(`${v.name}: μονάδα «${x.units}» ≠ «${v.units}»`);
      if (x.file.path !== `/sat/oc100-${v.key}-${ymd}.webp`) fail(`${v.name}: μονοπάτι «${x.file.path}» ≠ ημέρα εικόνας`);
      if (!inPublic(x.file.path)) fail(`το ${x.file.path} λείπει από το app/public`);
      if (x.stats.valid + x.stats.transparent !== cells) fail(`${v.name}: έγκυρα + διαφανή ≠ πλέγμα`);
      if (!(x.scale.lo > 0 && x.scale.hi > x.scale.lo && x.scale.palette_stops.length >= 2)) fail(`${v.name}: άκυρη κλίμακα`);
    }
    if (Object.keys(m.variables).some((k) => !VARS.some((v) => v.name === k))) fail('μεταβλητή εκτός TUR/SPM/CHL');
  }
  return m;
}

export const oceanColourAvailabilityOf = (m: OceanColourLatest | null, now: Date): AvailabilityVerdict =>
  oceanColourAvailability({ imageDay: m?.image?.date ?? null, deliveredLastDay: m?.window.delivered_last_day ?? null }, now);

/** Κάλυψη του νερού του κόλπου σε ακέραιο ποσοστό — ο αριθμός που γράφεται δίπλα στην ημέρα. */
export const coveragePct = (fraction: number) => Math.round(fraction * 100);

export type OcLayer = {
  key: OcKey; title: string; units: string; unitLabel: string; src: string; validation: string; scale: OcVar['scale'];
  aboveScale: number; belowScale: number;
};
/** Τα τρία στρώματα, με τη σειρά του brief (θολότητα, αιωρούμενα, χλωροφύλλη). */
export function ocLayers(m: OceanColourLatest): OcLayer[] {
  if (!m.image) return [];
  return VARS.map((v) => {
    const x = m.variables[v.name] as OcVar;
    return { key: v.key, title: v.title, units: x.units, unitLabel: v.unitLabel, src: x.file.path, validation: x.validation,
      scale: x.scale, aboveScale: x.stats.above_scale, belowScale: x.stats.below_scale };
  });
}

const dec = (n: number) => String(n).replace('.', ',');

/**
 * Χρωματική κλίμακα ως inline SVG (server-rendered). Οι τιμές ζουν ΜΟΝΟ σε `<text>` του SVG — το `aria-label` λέει
 * τι είναι η κλίμακα χωρίς αριθμούς (ο φύλακας αριθμών διαβάζει το aria-label). Τα άκρα γράφονται «≤»/«≥»: οι τιμές
 * έξω από την κλίμακα παίρνουν το χρώμα του άκρου.
 */
export function colourBarSvg(l: OcLayer): string {
  const W = 320, PAD = 14, BAR_Y = 4, BAR_H = 14;
  const span = Math.log10(l.scale.hi) - Math.log10(l.scale.lo);
  const x = (t: number) => PAD + ((Math.log10(t) - Math.log10(l.scale.lo)) / span) * (W - 2 * PAD);
  const id = `ocg-${l.key}`;
  const stops = l.scale.palette_stops
    .map((c, i, a) => `<stop offset="${((i / (a.length - 1)) * 100).toFixed(1)}%" stop-color="${c}"/>`).join('');
  const ticks = l.scale.ticks.map((t, i, a) => {
    const label = i === 0 ? `≤ ${dec(t)}` : i === a.length - 1 ? `≥ ${dec(t)}` : dec(t);
    const anchor = i === 0 ? 'start' : i === a.length - 1 ? 'end' : 'middle';
    const tx = i === 0 ? PAD - 2 : i === a.length - 1 ? W - PAD + 2 : x(t);
    return `<line x1="${x(t).toFixed(1)}" x2="${x(t).toFixed(1)}" y1="${BAR_Y + BAR_H}" y2="${BAR_Y + BAR_H + 4}" stroke="currentColor"/>`
      + `<text x="${tx.toFixed(1)}" y="${BAR_Y + BAR_H + 16}" text-anchor="${anchor}">${label}</text>`;
  }).join('');
  const name = `Χρωματική κλίμακα: ${l.title}, σε ${l.unitLabel}, λογαριθμική`;
  return `<svg class="ocbar" viewBox="0 0 ${W} 40" role="img" aria-label="${name}"><title>${name}</title>`
    + `<defs><linearGradient id="${id}">${stops}</linearGradient></defs>`
    + `<rect x="${PAD}" y="${BAR_Y}" width="${W - 2 * PAD}" height="${BAR_H}" fill="url(#${id})"/>${ticks}</svg>`;
}
