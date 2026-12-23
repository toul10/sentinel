/**
 * ΣΤΑΤΙΚΟΙ ΧΑΡΤΕΣ SVG ΣΤΟ BUILD — HeroMap, MiniMap (design sprint 2026-09-14).
 *
 * Ο διαδραστικός χάρτης (`/map`, Leaflet) μένει ο μόνος που ζητά JS. Οι υπόλοιπες σελίδες δείχνουν
 * τον κόλπο ως ΕΙΚΟΝΑ που χτίζεται στο build από τα ΙΔΙΑ αρχεία: `public/geo/basemap.json`
 * (ακτογραμμή OpenStreetMap, ODbL) και `public/geo/thermaikos.json` (ζώνες, σταθμοί, επεισόδια,
 * σημεία αναφοράς). Κανένα δεύτερο αντίγραφο γεωμετρίας, καμία συντεταγμένη γραμμένη με το χέρι.
 *
 * Η προβολή και το σχέδιο της στεριάς είναι κοινά για κάθε περιοχή (`projection.ts`). Εδώ μένουν τα κουτιά του Θερμαϊκού, που τα
 * διαβάζουν και τα εργαλεία του δορυφόρου.
 */
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { HOME, ROOT } from '../regions.ts';
import { basemapOf, boxIn, landIn, type Box } from './projection.ts';
export { inBox, xy, type Box } from './projection.ts';

export type MapZone = { zone: string; lat: number | null; lon: number | null; km_to_ref: number | null };
export type MapStation = { code: string; place: string; lat: number; lon: number; km: number };
type MapData = { zones: MapZone[]; stations: MapStation[] };

const BASE = basemapOf(HOME)!;
const DATA = JSON.parse(readFileSync(join(ROOT, 'app', 'public', 'geo', 'thermaikos.json'), 'utf8')) as MapData;

export const ATTRIBUTION = BASE.meta.attribution;
export const zones = DATA.zones;
export const stations = DATA.stations;

export const box = (west: number, east: number, south: number, north: number, w?: number): Box => boxIn(BASE, west, east, south, north, w);
export const landPath = (b: Box, minStep?: number): string => landIn(BASE, b, minStep);

/** Ο εσωτερικός κόλπος — ζώνες, σταθμοί, σημείο αναφοράς, Θεσσαλονίκη. */
export const GULF = box(22.62, 23.08, 40.36, 40.69);
/** Ο κόλπος ως το άνοιγμά του — για μικρογραφίες. */
export const WIDE = box(22.5, 23.2, 40.2, 40.75, 600);
/**
 * ΤΟ ΚΑΔΡΟ ΤΗΣ ΔΟΡΥΦΟΡΙΚΗΣ ΒΑΣΗΣ ΤΟΥ ΧΑΡΤΗ (owner 2026-09-16, D-57): ολόκληρη η έκταση του basemap. Ο χάρτης
 * δεν βγαίνει έξω από αυτό όταν η βάση είναι δορυφορική, άρα δεν φαίνεται ποτέ «μπάλωμα» εικόνας πάνω σε
 * χάρτινο φόντο. Το `tools/sentinel2/fetch_s2_latest.py` το διαβάζει από εδώ — μία πηγή αλήθειας.
 */
export const SATFRAME = box(22.35, 23.3, 40.1, 40.9);
