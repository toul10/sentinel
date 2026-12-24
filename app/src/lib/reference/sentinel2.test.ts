import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { sentinel2Latest, sentinel2Frame } from './sentinel2.ts';
import { to } from '../routes.mjs';

const here = (p: string) => fileURLToPath(new URL(p, import.meta.url));
const GEO = readFileSync(here('../ui/geo.ts'), 'utf8');
const SATFRAME = /export const SATFRAME = box\(\s*([0-9.]+),\s*([0-9.]+),\s*([0-9.]+),\s*([0-9.]+)\s*\)/.exec(GEO)!.slice(1).map(Number);

test('Sentinel-2 κάδρο (D-57): καλύπτει ΑΚΡΙΒΩΣ το SATFRAME του geo.ts, από την ΙΔΙΑ λήψη', () => {
  const m = sentinel2Latest();
  assert.ok(m, 'λείπει το sentinel2_latest.json');
  const f = sentinel2Frame(m);
  assert.ok(f, 'κανένα δεκτό κάδρο — ο χάρτης θα έπεφτε στο μπάλωμα του κόλπου');
  const [w, e, s, n] = SATFRAME;
  assert.deepEqual(f.bounds, [[s, w], [n, e]]);
  const day = m.acquired_at.slice(0, 10).replace(/-/g, '');
  assert.ok(f.small.includes(day) && f.large.includes(day), 'κάδρο άλλης ημέρας από την εικόνα του κόλπου');
  assert.ok(f.small !== f.large, 'χρειάζονται δύο πλάτη: κινητό και οθόνη');
});

test('Sentinel-2 κάδρο: το αρχείο που δηλώνει το artefact υπάρχει στο app/public', () => {
  const raw = JSON.parse(readFileSync(here('../../../../data/derived/sentinel2_latest.json'), 'utf8'));
  const f = raw._meta.frame.files[0];
  assert.ok(existsSync(here(`../../../public${f.path}`)));
});

test('dist/map: η δορυφορική βάση είναι ΑΝΟΙΧΤΗ από προεπιλογή και ο χάρτης ξέρει ότι είναι κάδρο', () => {
  const p = here(`../../../dist${to('/map')}index.html`);
  assert.ok(existsSync(p), 'χρειάζεται build στο dist/ — τρέξε npm run build');
  const html = readFileSync(p, 'utf8');
  assert.match(html, /<input type="checkbox" name="s2" id="s2" checked/);
  const s2 = /data-s2="([^"]+)"/.exec(html)?.[1].replace(/&quot;/g, '"');
  assert.ok(s2 && JSON.parse(s2).frame === true, 'data-s2 χωρίς frame:true');
  // Η λωρίδα λέει ποιος δορυφόρος και ποια ημέρα, και ότι δεν είναι ζωντανή εικόνα· η ίδια ημέρα γράφεται και πάνω στον χάρτη.
  assert.match(html, /Ο δορυφόρος Sentinel-2 στις \d{2}\/\d{2}\/20\d{2}\. Μία λήψη, όχι ζωντανή εικόνα\./);
});
