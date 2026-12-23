/**
 * Ο ΧΑΡΤΗΣ ΜΙΑΣ ΠΕΡΙΟΧΗΣ ΩΣ SVG ΣΤΟ BUILD (Φάση 4, D-64): η ακτογραμμή του OpenStreetMap από το `basemap.json` της, σε ένα κουτί.
 *
 * Προβολή: ισορθογώνια με διόρθωση cos(φ) στο μέσο γεωγραφικό πλάτος. Σε κουτί ως 1° το σφάλμα σχήματος είναι κάτω από 1 %: αρκεί για
 * εικόνα προσανατολισμού, όχι για μέτρηση απόστασης (οι αποστάσεις της σελίδας έρχονται πάντα από τα αρχεία, ποτέ από pixel).
 */
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { derived, ROOT, type Region } from '../regions.ts';

type Ring = [number, number][];
export type Basemap = {
  meta: { attribution: string; licence: string; bbox: [number, number, number, number] };
  land: { geometry: { type: 'Polygon' | 'MultiPolygon'; coordinates: Ring[] | Ring[][] } };
  places: { name: string; rank: number; lat: number; lon: number }[];
};
export type Box = { west: number; east: number; south: number; north: number; w: number; h: number };

/** Το σχέδιο ακτής της περιοχής. Του Θερμαϊκού ζει στο `public/geo/`, γιατί το διαβάζει και ο διαδραστικός χάρτης. */
export function basemapOf(r: Region): Basemap | null {
  const text = r.home ? readFileSync(join(ROOT, 'app', 'public', 'geo', 'basemap.json'), 'utf8') : derived(r, 'basemap.json');
  return text ? JSON.parse(text) : null;
}

/** Κουτί προβολής: πλάτος σε μονάδες SVG, ύψος από την αναλογία με διόρθωση cos(φ). */
export function boxIn(base: Basemap, west: number, east: number, south: number, north: number, w = 1000): Box {
  const [bw, bs, be, bn] = base.meta.bbox;
  if (west < bw || east > be || south < bs || north > bn) {
    throw new Error(`geo: κουτί εκτός της ακτογραμμής του basemap (${base.meta.bbox.join(', ')})`);
  }
  const k = Math.cos((((south + north) / 2) * Math.PI) / 180);
  return { west, east, south, north, w, h: Math.round((w * (north - south)) / ((east - west) * k)) };
}

export const xy = (b: Box, lon: number, lat: number): [number, number] => [
  Number((((lon - b.west) / (b.east - b.west)) * b.w).toFixed(1)),
  Number((((b.north - lat) / (b.north - b.south)) * b.h).toFixed(1)),
];

export const inBox = (b: Box, lon: number, lat: number, pad = 0) =>
  lon >= b.west - pad && lon <= b.east + pad && lat >= b.south - pad && lat <= b.north + pad;

/**
 * Η στεριά ως ένα `d` SVG. Σημεία πιο κοντά από `minStep` μονάδες στο προηγούμενο πέφτουν: σε
 * μικρογραφία 600 μονάδων ένα τμήμα 0,3 μονάδων δεν φαίνεται, αλλά βαραίνει το HTML.
 */
export function landIn(base: Basemap, b: Box, minStep = 0.8): string {
  const g = base.land.geometry;
  const polys = (g.type === 'MultiPolygon' ? g.coordinates : [g.coordinates]) as Ring[][];
  const pad = 0.08;
  const out: string[] = [];
  for (const poly of polys) {
    for (const ring of poly) {
      if (!ring.some(([lon, lat]) => inBox(b, lon, lat, pad))) continue;
      let prev: [number, number] | null = null;
      const pts: string[] = [];
      for (const [lon, lat] of ring) {
        const p = xy(b, lon, lat);
        if (prev && Math.hypot(p[0] - prev[0], p[1] - prev[1]) < minStep) continue;
        pts.push(`${p[0]} ${p[1]}`);
        prev = p;
      }
      if (pts.length >= 3) out.push(`M${pts.join('L')}Z`);
    }
  }
  if (!out.length) throw new Error('geo: καμία στεριά μέσα στο κουτί — λάθος κουτί ή basemap');
  return out.join('');
}

/** Οι οικισμοί που ζητά το αρχείο της περιοχής, στη θέση τους. Όνομα που δεν υπάρχει στο σχέδιο σπάει το build. */
export function townsIn(base: Basemap, b: Box, names: string[]) {
  return names.map((name) => {
    const p = base.places.find((x) => x.name === name && inBox(b, x.lon, x.lat));
    if (!p) throw new Error(`geo: ο οικισμός «${name}» δεν υπάρχει μέσα στο κουτί του χάρτη`);
    return { name, at: xy(b, p.lon, p.lat) };
  });
}

/** Σε χάρτη πλάτους `px`: πέφτει η ετικέτα του οικισμού (στο κέντρο του) πάνω στην κουκκίδα ή στην ετικέτα ενός σημείου (δίπλα της); */
export function covers(b: Box, px: number, town: { name: string; at: [number, number] }, point: { name: string; lon: number; lat: number }): boolean {
  const k = px / b.w, w = (s: string) => 6.6 * s.length + 8;                       // 11px έντονα, με το περιθώριο της ετικέτας
  const [tx, ty] = town.at.map((v) => v * k), [x, y] = xy(b, point.lon, point.lat).map((v) => v * k);
  const flip = x / px > 0.62, left = x - (flip ? w(point.name) + 12 : 8), right = x + (flip ? 8 : w(point.name) + 12);
  return Math.abs(ty - y) < 16 && tx + w(town.name) / 2 > left && tx - w(town.name) / 2 < right;
}
