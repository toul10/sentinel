/**
 * SENTINEL-2 — Η ΤΕΛΕΥΤΑΙΑ ΚΑΘΑΡΗ ΕΙΚΟΝΑ ΦΥΣΙΚΩΝ ΧΡΩΜΑΤΩΝ ΤΟΥ ΚΟΛΠΟΥ (live-data Phase 4, owner 2026-09-14).
 *
 * Διαβάζει ΜΟΝΟ ό,τι έγραψε το `tools/sentinel2/fetch_s2_latest.py`: `data/derived/sentinel2_latest.json` και τις
 * εικόνες του `app/public/sat/`. Καμία κλήση σε server στο build, καμία στον browser (CSP `img-src 'self'`).
 *
 * ΠΑΡΑΤΗΡΗΣΗ ΔΟΡΥΦΟΡΟΥ μιας στιγμής. Η εικόνα ΔΕΝ μετρά θολότητα, χλωροφύλλη, άνθιση ή ποιότητα νερού — και η
 * σελίδα δεν γράφει ποτέ ερμηνεία χρώματος («θολό», «πράσινο νερό»).
 *
 * Η ΠΡΟΒΟΛΗ ΤΗΣ ΕΙΚΟΝΑΣ ΕΙΝΑΙ Η ΙΔΙΑ ΜΕ ΤΟ `geo.ts` (`box()`/`xy()` πάνω στο κουτί `bbox`): οι σημάνσεις της σελίδας
 * μπαίνουν σε ποσοστά με τα υπάρχοντα μαθηματικά. Ένα `_meta` χωρίς τα αρχεία του σπάει το build — μισή εικόνα
 * δεν δημοσιεύεται σιωπηλά.
 */
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { imageryAvailability, type AvailabilityVerdict } from '../freshness.ts';

export type S2File = { path: string; width: number; height: number; bytes: number; sha256: string };
export type Sentinel2Latest = {
  platform: string | null; product: string; processing_baseline: string | null; datatake_id: string;
  acquired_at: string; fetched_at: string; catalogue: string;
  bbox: { west: number; east: number; south: number; north: number };
  pixel_size_m_approx: number;
  tiles: { tile: string | null; item_id: string; datetime: string; tile_eo_cloud_cover: number | null }[];
  scl_in_box: {
    nodata_pct: number; cloud_shadow_cirrus_pct_of_valid: number | null; water_pct_of_valid: number | null;
    scl_at_reference_point: { class: number; name: string } | null; nearest_water_pixel_m: number | null;
  };
  selection_rule: { lookback_days: number; max_nodata_pct: number; max_cloud_shadow_cirrus_pct: number; text: string };
  cdse_crosscheck: { id: string; tile: string; eo_cloud_cover: number | null }[] | null;
  evaluated: { datatake: string; acquired_at: string; accepted: boolean; reason: string | null }[];
  files: S2File[];
  /** Το κάδρο του χάρτη (D-57): ίδιο datatake, όλη η έκταση του basemap. `accepted: false` ⇒ ο χάρτης μένει με την εικόνα του κόλπου. */
  frame?: {
    accepted?: boolean; reason?: string;
    bbox: { west: number; east: number; south: number; north: number };
    files?: S2File[]; tiles?: string[]; pixel_size_m_approx?: number;
    scl_in_frame?: { nodata_pct: number; cloud_shadow_cirrus_pct_of_valid: number | null };
  };
  licence: string; attribution: string; not_measuring: string;
};

const firstExisting = (cands: string[]) =>
  cands.map((p) => fileURLToPath(new URL(p, import.meta.url))).find((p) => existsSync(p)) ?? null;

/* Δύο βάθη, όπως στο `waves.ts`: στο dev το module είναι στο `src/lib/reference/`, στο build ένα chunk του `dist/`. */
const META = firstExisting(['../../../../data/derived/sentinel2_latest.json', '../../../data/derived/sentinel2_latest.json']);
const inPublic = (webPath: string) =>
  firstExisting([`../../../public${webPath}`, `../../public${webPath}`]);

/** Η τελευταία δεκτή εικόνα — ή null αν δεν έχει κατέβει ποτέ (η σελίδα λέει «Μη διαθέσιμο», ποτέ κενό κόλπο). */
export function sentinel2Latest(): Sentinel2Latest | null {
  if (!META) return null;
  const m = (JSON.parse(readFileSync(META, 'utf8')) as { _meta?: Sentinel2Latest })._meta;
  if (!m?.acquired_at || !m.datatake_id || !Array.isArray(m.files) || m.files.length === 0 || !m.attribution || !m.bbox) {
    throw new Error('sentinel2_latest.json: λείπουν acquired_at/datatake_id/files/attribution/bbox — ξανατρέξε το fetch_s2_latest.py');
  }
  for (const f of m.files) {
    if (!/^\/sat\/s2-\d{8}-\d+\.webp$/.test(f.path)) throw new Error(`sentinel2_latest.json: απρόσμενο μονοπάτι εικόνας «${f.path}»`);
    if (!inPublic(f.path)) {
      throw new Error(`sentinel2: το ${f.path} λείπει από το app/public — το _meta και οι εικόνες δεν ταιριάζουν, ξανατρέξε το fetch`);
    }
  }
  for (const f of m.frame?.files ?? []) {
    if (!/^\/sat\/s2frame-\d{8}-\d+\.webp$/.test(f.path)) throw new Error(`sentinel2_latest.json: απρόσμενο μονοπάτι κάδρου «${f.path}»`);
    if (!inPublic(f.path)) throw new Error(`sentinel2: το ${f.path} λείπει από το app/public — ξανατρέξε το fetch`);
    if (!f.path.includes(m.acquired_at.slice(0, 10).replace(/-/g, ''))) {
      throw new Error(`sentinel2: το κάδρο ${f.path} δεν είναι της ίδιας λήψης (${m.acquired_at}) — ποτέ κάδρο άλλης στιγμής`);
    }
  }
  return m;
}

/**
 * Το κάδρο του χάρτη, αν έγινε δεκτό (D-57): όρια Leaflet και δύο πλάτη (κινητό / οθόνη υπολογιστή). Αλλιώς `null`.
 * Ίδια λήψη με την εικόνα του κόλπου — ο έλεγχος είναι στο `sentinel2Latest`.
 */
export function sentinel2Frame(m: Sentinel2Latest) {
  const f = m.frame;
  if (!f || f.accepted === false || !f.files || f.files.length === 0) return null;
  const fs = [...f.files].sort((a, b) => a.width - b.width);
  return {
    bounds: [[f.bbox.south, f.bbox.west], [f.bbox.north, f.bbox.east]] as [[number, number], [number, number]],
    small: fs[0].path, large: fs[fs.length - 1].path, smallWidth: fs[0].width,
  };
}

export const sentinel2Availability = (m: Sentinel2Latest | null, now: Date): AvailabilityVerdict =>
  imageryAvailability({ acquiredAt: m?.acquired_at ?? null }, now);

/** `src`/`srcset` για `<img>`: το μικρότερο πλάτος ως src, όλα στο srcset, διαστάσεις του μεγαλύτερου. */
export function sentinel2Img(m: Sentinel2Latest) {
  const fs = [...m.files].sort((a, b) => a.width - b.width);
  const big = fs[fs.length - 1];
  return { src: fs[0].path, srcset: fs.map((f) => `${f.path} ${f.width}w`).join(', '), width: big.width, height: big.height, large: big.path };
}
