#!/usr/bin/env node
/**
 * ΟΙ ΑΚΙΝΗΤΕΣ ΕΙΚΟΝΕΣ ΤΗΣ ΣΚΗΝΗΣ (D-67, D-68) → `app/public/scene/<περιοχή>-still-{wide,tall}.webp` για την αρχική, `-at-<θέμα>.webp` με το
 * σημείο κάθε θέματος, `-view-<σελίδα>-{wide,tall}.webp` για την αρχή κάθε σελίδας (`scene.views` στο αρχείο της περιοχής), και
 * `-film-{wide,tall}.webp` για τη σκηνή του `/sea`: το ίδιο κάδρο με τη ζωντανή, ΧΩΡΙΣ θερμοκρασία, γιατί εκείνη αλλάζει κάθε ημέρα.
 * Στο `scene.json` γράφει ποιο σημείο δείχνει η καθεμιά (`shots`), πού πέφτει κάθε ζώνη οστράκων πάνω στην εικόνα, και τα αρχεία (`views`).
 *
 * Είναι ό,τι βλέπει όποιος δεν έχει JS ή WebGL2, και το πρώτο πράγμα που βλέπουν όλοι μέχρι να φορτώσει η σκηνή. Γι' αυτό βγαίνει από το ΙΔΙΟ
 * σχέδιο (`app/src/lib/scene/gulf.js`), την ίδια θέση (`OVERVIEW`) και μεσημέρι: το ζωντανό σχέδιο ξεκινά ακριβώς από εκεί. Χωρίς άνεμο, βροχή ή
 * σύννεφα, γιατί μια ακίνητη εικόνα δεν έχει ώρα. Ξανατρέχει με το χέρι, όταν αλλάξει το σχέδιο ή το `build_scene.py`.
 *
 * ΧΡΗΣΗ:  node tools/scene/poster.mjs [περιοχή] [--film]   (θέλει Chrome και `npm ci` στο tools/ui-audit· --film: μόνο οι εικόνες του /sea)
 */
import { createHash } from 'node:crypto';
import { createServer } from 'node:http';
import { readFile, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { extname, join, normalize } from 'node:path';
import { spotOf } from '../../app/src/lib/reference/scene.ts';
import { VIEW } from '../../app/src/lib/scene/sea.js';
import { REGIONS } from '../../app/src/lib/regions.ts';
import { zones as allZones } from '../../app/src/lib/ui/geo.ts';

const ROOT = join(fileURLToPath(import.meta.url), '..', '..', '..'), args = process.argv.slice(2), slug = args.find((a) => !a.startsWith('--')) ?? 'thermaikos', onlyFilm = args.includes('--film');
const { chromium } = createRequire(join(ROOT, 'tools/ui-audit/package.json'))('playwright-core');
const cfg = JSON.parse(await readFile(join(ROOT, `config/regions/${slug}.json`), 'utf8')).scene;
const doc = join(ROOT, slug === 'thermaikos' ? 'data/derived/scene.json' : `data/derived/${slug}/scene.json`), made = JSON.parse(await readFile(doc, 'utf8')), meta = made._meta;
const region = REGIONS.find((r) => r.slug === slug);
const file = (n) => ({ url: `/app/public/scene/${slug}-${n}`, w: meta.files[`${slug}-${n}`].width, h: meta.files[`${slug}-${n}`].height, unit: meta.unit_m });
const b = cfg.box, mid = (b.south + b.north) / 2, noon = new Date(meta.image.acquired_at); noon.setUTCHours(10, 0, 0, 0);
const job = { box: b, km: [(b.east - b.west) * 111.195 * Math.cos((mid * Math.PI) / 180), (b.north - b.south) * 111.195], land_x: cfg.land_x, sea_x: cfg.sea_x, noon: +noon,
  files: { relief: file('relief-l.bin'), mask: file('mask-l.webp').url, skin: file('skin-l.webp').url } };
const page = `<!doctype html><body style="margin:0"><canvas style="display:block"></canvas><script type="module">
import { Gulf, OVERVIEW } from '/app/src/lib/scene/gulf.js'; import { ground, QUALITY } from '/app/src/lib/scene/load.js';
const job = ${JSON.stringify(job)}, land = await ground(job.files);
window.shoot = (view, w, h, q, spot, marks = []) => { const old = document.querySelector('canvas'), cv = document.createElement('canvas'); old.replaceWith(cv); cv.style.cssText = 'display:block;width:' + w + 'px;height:' + h + 'px';
  const g = new Gulf(cv.getContext('webgl2', { alpha: false, antialias: true, preserveDrawingBuffer: true }), { ...job, ...land }, { ...QUALITY.l, wind: 0, rain: 0 });
  const v = OVERVIEW[view] ?? view; Object.assign(g.cam, v); g.shift = v.shift; let to;
  if (spot) { to = g.aim(spot); Object.assign(g.cam, to.cam); g.shift = [0, 0]; g.rect = to.rect; g.seaOnly = !!spot.sea; g.focus = spot.marks ? 0 : 1; }
  g.setTime(v.at ? Date.parse(v.at) : job.noon); g.draw(0); const pct = (p) => [p[0] / w * 100, p[1] / h * 100];
  return { url: cv.toDataURL('image/webp', q), at: to && pct(g.project(to.pin)), marks: marks.map((m) => [m.name, ...pct(g.project(g.place(...g.uv(m.lon, m.lat), 0.01)))]) }; };
window.ready = true;</script>`;
const TYPE = { '.js': 'text/javascript', '.webp': 'image/webp', '.bin': 'application/octet-stream' };
const server = createServer(async (q, r) => {
  const p = normalize(decodeURIComponent(q.url.split('?')[0]));
  if (p === '/') return r.writeHead(200, { 'content-type': 'text/html' }).end(page);
  if (!/^\/app\/(public\/scene|src\/lib\/scene)\/[\w.-]+$/.test(p)) return r.writeHead(404).end();
  try { const body = await readFile(join(ROOT, p)); r.writeHead(200, { 'content-type': TYPE[extname(p)] ?? 'text/plain' }).end(body); } catch { r.writeHead(404).end(); }
}).listen(0, '127.0.0.1');
await new Promise((ok) => server.once('listening', ok));
const browser = await chromium.launch({ channel: 'chrome', args: ['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist'] });
try {
  const tab = await browser.newPage({ deviceScaleFactor: 2, viewport: { width: 1000, height: 700 } });
  tab.on('pageerror', (e) => { console.error('✗', e.message); process.exitCode = 1; });
  await tab.goto(`http://127.0.0.1:${server.address().port}/`); await tab.waitForFunction('window.ready', null, { timeout: 30000 });
  const CAP = 104 * 1024; // το όριο του scene.test.ts είναι 110 KB
  const save = async (name, args) => {
    const out = `app/public/scene/${slug}-${name}.webp`; let url, at, marks, body;
    for (let q = args[3]; ; q -= 0.06) {
      ({ url, at, marks } = await tab.evaluate((a) => window.shoot(...a), [...args.slice(0, 3), q, ...args.slice(4)])); body = Buffer.from(url.split(',')[1], 'base64');
      if (body.length <= CAP || q < 0.3) break;
    }
    if (!url.startsWith('data:image/webp') || body.length < 8000) throw new Error(`${out}: άδεια εικόνα (${body.length} bytes)`);
    await writeFile(join(ROOT, out), body); console.log(`✓ ${out}: ${args[1] * 2}×${args[2] * 2}, ${(body.length / 1024).toFixed(0)} KB`); return { body, at, marks };
  };
  const round = (x) => Math.round(x * 10) / 10, sha = (body) => createHash('sha256').update(body).digest('hex');
  meta.film = {}; for (const [k, w, h] of [['wide', 700, 400], ['tall', 450, 420]]) meta.film[k] = sha((await save(`film-${k}`, [{ ...VIEW[k], at: VIEW.at }, w, h, 0.62])).body);
  if (!onlyFilm) {
  await save('still-wide', ['wide', 960, 320, 0.62]); await save('still-tall', ['tall', 450, 380, 0.55]);
  const inside = (z) => z.lon >= b.west && z.lon <= b.east && z.lat >= b.south && z.lat <= b.north, zones = region.home ? allZones.filter((z) => z.lat !== null && inside(z)).map((z) => ({ name: z.zone, lat: z.lat, lon: z.lon })) : [];
  meta.shots = {}; meta.views = {};
  for (const t of region.topics) {
    const spot = spotOf(t, region, zones); if (!spot) continue;
    /* Το κύμα και οι ζώνες είναι το τεκμήριο της ενότητάς τους, άρα μεγάλες. Τα άλλα κάθονται κάτω από την πρότασή τους. */
    const { body, at, marks } = await save(`at-${t}`, ['wide', ...(t === 'shellfish' ? [640, 400, 0.6] : t === 'wave' ? [640, 340, 0.68] : [480, 270, 0.66]), spot, spot.marks ? zones : []]);
    meta.shots[t] = { rect: spot.rect, ...(spot.marks ? { zones: Object.fromEntries(marks.map(([n, x, y]) => [n, [round(x), round(y)]])) } : { left: round(at[0]), top: round(at[1]) }), sha256: sha(body) };
  }
  for (const [path, v] of Object.entries(cfg.views ?? {})) {
    const name = `view-${path.slice(1)}`, wide = await save(`${name}-wide`, [v, 960, 310, 0.6]), tall = await save(`${name}-tall`, [{ ...v, shift: [0, v.shift[1]] }, 450, 250, 0.55]);
    meta.views[path] = { wide: sha(wide.body), tall: sha(tall.body) };
  }
  }
  await writeFile(doc, `${JSON.stringify(made, null, 1)}\n`);
} finally { await browser.close(); server.close(); }
