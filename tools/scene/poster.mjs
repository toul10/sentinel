#!/usr/bin/env node
/**
 * ΟΙ ΑΚΙΝΗΤΕΣ ΕΙΚΟΝΕΣ ΤΗΣ ΣΚΗΝΗΣ (D-67) → `app/public/scene/<περιοχή>-still-{wide,tall}.webp` για την αρχική, και `-at-<θέμα>.webp` με το
 * σημείο κάθε θέματος για τις σελίδες του. Μαζί με αυτές γράφει στο `scene.json` ποιο σημείο δείχνει η καθεμιά (`shots`): αν αλλάξει, το build σπάει.
 *
 * Είναι ό,τι βλέπει όποιος δεν έχει JS ή WebGL2, και το πρώτο πράγμα που βλέπουν όλοι μέχρι να φορτώσει η σκηνή. Γι' αυτό βγαίνει από το ΙΔΙΟ
 * σχέδιο (`app/src/lib/scene/gulf.js`), την ίδια θέση (`OVERVIEW`) και μεσημέρι: το ζωντανό σχέδιο ξεκινά ακριβώς από εκεί. Χωρίς άνεμο, βροχή ή
 * σύννεφα, γιατί μια ακίνητη εικόνα δεν έχει ώρα. Ξανατρέχει με το χέρι, όταν αλλάξει το σχέδιο ή το `build_scene.py`.
 *
 * ΧΡΗΣΗ:  node tools/scene/poster.mjs [περιοχή]          (θέλει Chrome και `npm ci` στο tools/ui-audit)
 */
import { createHash } from 'node:crypto';
import { createServer } from 'node:http';
import { readFile, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { extname, join, normalize } from 'node:path';
import { spotOf } from '../../app/src/lib/reference/scene.ts';
import { REGIONS } from '../../app/src/lib/regions.ts';

const ROOT = join(fileURLToPath(import.meta.url), '..', '..', '..'), slug = process.argv[2] ?? 'thermaikos';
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
window.shoot = (view, w, h, q, spot) => { const old = document.querySelector('canvas'), cv = document.createElement('canvas'); old.replaceWith(cv); cv.style.cssText = 'display:block;width:' + w + 'px;height:' + h + 'px';
  const g = new Gulf(cv.getContext('webgl2', { alpha: false, antialias: true, preserveDrawingBuffer: true }), { ...job, ...land }, { ...QUALITY.l, wind: 0, rain: 0 });
  Object.assign(g.cam, OVERVIEW[view]); g.shift = OVERVIEW[view].shift; let to;
  if (spot) { to = g.aim(spot); Object.assign(g.cam, to.cam); g.shift = [0, 0]; g.rect = to.rect; g.seaOnly = !!spot.sea; g.focus = 1; }
  g.setTime(job.noon); g.draw(0); const p = to && g.project(to.pin);
  return { url: cv.toDataURL('image/webp', q), at: p && [p[0] / w * 100, p[1] / h * 100] }; };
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
  const save = async (name, args) => {
    const { url, at } = await tab.evaluate((a) => window.shoot(...a), args), body = Buffer.from(url.split(',')[1], 'base64'), out = `app/public/scene/${slug}-${name}.webp`;
    if (!url.startsWith('data:image/webp') || body.length < 20000) throw new Error(`${out}: άδεια εικόνα (${body.length} bytes)`);
    await writeFile(join(ROOT, out), body); console.log(`✓ ${out}: ${args[1] * 2}×${args[2] * 2}, ${(body.length / 1024).toFixed(0)} KB`); return { body, at };
  };
  await save('still-wide', ['wide', 960, 320, 0.62]); await save('still-tall', ['tall', 450, 380, 0.55]);
  meta.shots = {};
  for (const t of region.topics) {
    const spot = t === 'shellfish' ? null : spotOf(t, region); if (!spot) continue;
    const { body, at } = await save(`at-${t}`, ['wide', 480, 270, 0.68, spot]), round = (x) => Math.round(x * 10) / 10;
    meta.shots[t] = { rect: spot.rect, left: round(at[0]), top: round(at[1]), sha256: createHash('sha256').update(body).digest('hex') };
  }
  await writeFile(doc, `${JSON.stringify(made, null, 1)}\n`);
} finally { await browser.close(); server.close(); }
