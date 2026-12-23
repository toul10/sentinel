/**
 * ΔΙΕΥΘΥΝΣΕΙΣ (Φάση 3, D-63): κάθε παλιά διεύθυνση οδηγεί κάπου, και κανένας σύνδεσμος του site δεν είναι παλιός.
 *
 * Ο πίνακας είναι ένας (`routes.json`). Οι redirects όμως ζουν σε ΤΡΙΑ μέρη: στον πίνακα, στο nginx της παραγωγής και
 * στα στατικά stubs του dist. Αν διαφωνήσουν, κάποιος με παλιό σύνδεσμο βλέπει 404 και δεν το μαθαίνουμε ποτέ. Το ίδιο
 * το nginx δεν τρέχει εδώ· εδώ διαβάζεται το conf του, και το smoke test του `deploy.yml` ρωτά το ζωντανό.
 *
 * Τρέξιμο (από app/):  npm test        (το `pretest` χτίζει πρώτα)
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { join, dirname, relative, extname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { DIST, distPages, isRedirectStub } from '../../scripts/check_numbers.mjs';
import { BASE, PAGES, REDIRECTS, REGION, pageId, to } from './routes.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const read = (f: string) => readFileSync(f, 'utf8');
const walk = (d: string): string[] => readdirSync(d).flatMap((n) => {
  const p = join(d, n);
  return statSync(p).isDirectory() ? walk(p) : [p];
});
const pages = () => {
  const p = distPages();
  assert.ok(p && p.length > 0, 'χρειάζεται build στο dist/ — τρέξε npm run build');
  return p!;
};

/** Οι διευθύνσεις που είχε το site ως τις 2026-12-23. Παγωμένη λίστα: δεν αλλάζει ποτέ, ό,τι κι αν γίνει στον πίνακα. */
const OLD = ['/', '/map', '/explore', '/data', '/method', '/history', '/point', '/climate', '/air', '/open-data', '/status'];

/**
 * Κάθε `#τμήμα` στο οποίο έδειχνε ΣΥΝΔΕΣΜΟΣ του site ως τις 2026-12-23 (μετρημένο στο dist εκείνης της ημέρας). Ο
 * browser κρατά το τμήμα μετά το redirect, άρα το ίδιο id πρέπει να υπάρχει στη σελίδα όπου καταλήγει η παλιά διεύθυνση.
 */
const OLD_ANCHORS: Record<string, string[]> = {
  '/': ['s2'],
  '/map': ['status', 's2', 'efas', 'oc-tur'],
  '/explore': ['episodes', 'all', 'datasets', 'check'],
  '/data': ['k-in_situ', 'k-satellite', 'k-model', 'k-meteorology', 'k-official', 'archive-only', 'series', 'avail', 'explorer'],
  '/method': ['conclusions', 'learned', 'learned-chl', 'learned-oxygen', 'learned-hab', 'learned-river', 'learned-sst',
    'learned-phyto', 'learned-bgc', 'readiness', 'baselines', 'mhw', 'oros', 'placebo', 'trend-split', 'field-dep',
    'persistence', 'chl-artefact', 'limits', 'sat-check', 'forecast', 'oxygen', 'files'],
  '/history': ['where', 'stations', 'series', 'saturation', 'ph', 'mdt', 'spread', 'limits', 'provenance'],
  '/point': ['insitu'],
  '/climate': ['checked'],
  '/air': ['forecast', 'sea', 'import'],
  '/status': ['s2', 'efas', 'cams'],
};

test('μονάδες τεστ: to() βάζει περιοχή και τελική κάθετο, pageId() τη βγάζει, άγνωστη σελίδα ΣΠΑΕΙ', () => {
  assert.equal(to('/'), `${BASE}/`);
  assert.equal(to('/map'), `${BASE}/map/`);
  assert.equal(to('/map#s2'), `${BASE}/map/#s2`);
  assert.equal(to('/?x=1#y'), `${BASE}/?x=1#y`);
  for (const p of PAGES) assert.equal(pageId(to(p.path)), p.path);
  assert.equal(pageId(BASE), '/');
  assert.equal(pageId('/404.html'), '/404.html');
  assert.equal(pageId(`${BASE}x/map/`), `${BASE}x/map`, 'μια περιοχή με κοινό πρόθεμα δεν είναι η ίδια περιοχή');
  for (const bad of ['/nope', 'map', '/map/', 'https://x.gr/map', '/js/fresh.js']) assert.throws(() => to(bad), /δεν υπάρχει σελίδα/, bad);
});

test('πίνακας ↔ build: ίδιες σελίδες, και κάθε μία κάτω από το όνομα της περιοχής', () => {
  const built = pages().filter((p) => p.page !== '/404.html');
  assert.deepEqual(built.map((p) => p.page).sort(), PAGES.map((p) => p.path).sort());
  for (const p of built) assert.ok(relative(DIST, p.file).startsWith(`${REGION.slug}/`), `${p.file}: έξω από την περιοχή`);
  assert.equal(PAGES.filter((p) => p.nav).length, 5, 'το μενού μένει πέντε (owner)');
  for (const p of PAGES) {
    assert.ok(Boolean(p.nav) !== Boolean(p.parent), `${p.path}: ή στο μενού ή κάτω από γονέα`);
    if (p.parent) assert.ok(PAGES.find((x) => x.path === p.parent)?.nav, `${p.path}: ο γονέας ${p.parent} δεν είναι στο μενού`);
  }
});

test('κάθε παλιά διεύθυνση έχει redirect σε σελίδα που υπάρχει, με ένα άλμα', () => {
  assert.deepEqual(REDIRECTS.map((r) => r.from).sort(), [...OLD].sort());
  const known = new Set(PAGES.map((p) => p.path));
  for (const r of REDIRECTS) {
    assert.ok(known.has(r.to), `${r.from} → ${r.to}: η σελίδα δεν υπάρχει`);
    assert.equal(r.status, r.from === '/' ? 302 : 301, `${r.from}: μόνο η ρίζα είναι προσωρινή`);
    const stub = join(DIST, r.from, 'index.html');
    assert.ok(existsSync(stub), `${r.from}: λείπει το στατικό redirect από το dist`);
    assert.ok(isRedirectStub(read(stub)), `${r.from}: στο dist υπάρχει σελίδα, όχι redirect`);
    assert.ok(read(stub).includes(`url=${to(r.to)}"`), `${r.from}: το στατικό redirect δείχνει αλλού`);
  }
});

test('κάθε παλιό #τμήμα υπάρχει στη σελίδα όπου καταλήγει η διεύθυνσή του', () => {
  const html = Object.fromEntries(pages().map((p) => [p.page, read(p.file)]));
  const bad: string[] = [];
  const inventory = read(join(HERE, '../../../analysis/hab/03_event_inventory.csv')).match(/^TOX-\d+/gm) ?? [];
  assert.ok(inventory.length >= 40, `βρέθηκαν ${inventory.length} επεισόδια — ο έλεγχος τυφλώθηκε`);
  const want = { ...OLD_ANCHORS, '/explore': [...OLD_ANCHORS['/explore'], ...inventory] };
  for (const [from, ids] of Object.entries(want)) {
    const target = REDIRECTS.find((r) => r.from === from)!.to;
    for (const id of ids) if (!html[target].includes(`id="${id}"`)) bad.push(`${from}#${id} → ${target}: δεν υπάρχει το id`);
  }
  assert.deepEqual(bad, [], bad.join('\n  '));
});

// ── nginx ─────────────────────────────────────────────────────────────────────────────
const conf = () => read(join(HERE, '../../../tools/deploy/site/nginx.conf')).replace(/(^|\s)#[^\n]*/g, '$1');
const mapOf = (name: string): Record<string, string> => {
  const body = new RegExp(`map \\$uri \\$${name} \\{([^}]*)\\}`).exec(conf())?.[1];
  assert.ok(body, `nginx.conf: λείπει το map $${name}`);
  return Object.fromEntries([...body!.matchAll(/^\s*(\S+)\s+([^;]+);/gm)].map((m) => [m[1], m[2].trim()]).filter(([k]) => k !== 'default'));
};

test('nginx ↔ πίνακας: οι ίδιοι redirects, με και χωρίς τελική κάθετο', () => {
  const want: Record<number, Record<string, string>> = { 301: {}, 302: {} };
  for (const r of REDIRECTS) {
    want[r.status][r.from] = to(r.to);
    if (r.from !== '/') want[r.status][`${r.from}/`] = to(r.to);
  }
  assert.deepEqual(mapOf('moved'), want[301]);
  assert.deepEqual(mapOf('home'), want[302]);
});

test('nginx: τα redirects φεύγουν με ΟΛΕΣ τις κεφαλίδες — μέσα στο ένα location, χωρίς δικό τους add_header', () => {
  const c = conf();
  assert.equal((c.match(/\blocation\b/g) ?? []).length, 1, 'δεύτερο location: τα add_header του πρώτου δεν ισχύουν εκεί');
  const loc = c.slice(c.indexOf('location / {'));
  const i301 = loc.indexOf('if ($moved) { return 301 $moved$is_args$args; }');
  const i302 = loc.indexOf('if ($home)  { return 302 $home$is_args$args; }');
  const files = loc.indexOf('try_files');
  assert.ok(i301 > 0 && i302 > 0 && files > 0, 'λείπει κάποιο από τα δύο redirects ή το try_files');
  assert.ok(i301 < files && i302 < files, 'τα στατικά stubs θα απαντούσαν πριν από το πραγματικό redirect');
  for (const h of ['X-Robots-Tag', 'Cache-Control "public, max-age=300"', 'Content-Security-Policy']) {
    assert.ok(loc.includes(h), `λείπει η κεφαλίδα ${h} από το location`);
  }
});

// ── σύνδεσμοι ──────────────────────────────────────────────────────────────────────────
/** Παλιά διεύθυνση σελίδας μέσα σε εισαγωγικά ή παρένθεση. Τα στατικά αρχεία `/data/…json` δεν μετακινήθηκαν. */
const OLD_PATH = new RegExp(`["'\`(=]/(?:${OLD.filter((p) => p !== '/').map((p) => p.slice(1)).join('|')})(?=["'\`)#?]|/["'\`)#?])`, 'g');

test('μονάδες τεστ: ο ανιχνευτής παλιών διευθύνσεων πιάνει κάθε μορφή και αφήνει τα στατικά αρχεία', () => {
  const hits = (s: string) => (s.match(OLD_PATH) ?? []).length;
  for (const s of ['"/map"', "'/explore#TOX-1'", '`/data?var=x`', '"/air/"', '(/status)', '"/point/#insitu"']) assert.equal(hits(s), 1, s);
  for (const s of ['"/data/catalog.json"', '`/data/series/${id}.json`', `"${BASE}/map/"`, '"/mark.svg"', '"/js/fresh.js"']) assert.equal(hits(s), 0, s);
});

test('dist/: καμία παλιά διεύθυνση σε HTML, JS ή JSON — ούτε σε popup που το χτίζει το JavaScript', () => {
  const bad: string[] = [];
  const files = walk(DIST).filter((f) => ['.html', '.js', '.json'].includes(extname(f)) && !(f.endsWith('.html') && isRedirectStub(read(f))));
  assert.ok(files.some((f) => f.endsWith('.js')) && files.some((f) => f.includes('/geo/')), 'δεν σαρώθηκαν JS ή δεδομένα χάρτη');
  for (const f of files) {
    for (const m of new Set(read(f).match(OLD_PATH) ?? [])) bad.push(`${relative(DIST, f)}: ${m}`);
  }
  assert.deepEqual(bad, [], bad.join('\n  '));
});

test('dist/: κάθε εσωτερικός σύνδεσμος καταλήγει σε αρχείο, χωρίς ενδιάμεσο redirect', () => {
  const bad: string[] = [];
  let n = 0;
  for (const { page, file } of pages()) {
    for (const m of read(file).matchAll(/\b(?:href|src)="(\/[^"]*)"/g)) {
      n++;
      const path = m[1].replace(/&amp;/g, '&').replace(/[?#].*$/, '');
      const target = join(DIST, path);
      if (path.endsWith('/') ? !existsSync(join(target, 'index.html')) || isRedirectStub(read(join(target, 'index.html'))) : !existsSync(target) || statSync(target).isDirectory()) {
        bad.push(`${page}: ${m[1]}`);
      }
    }
  }
  assert.ok(n > 100, `βρέθηκαν ${n} σύνδεσμοι — ο έλεγχος τυφλώθηκε`);
  assert.deepEqual([...new Set(bad)], [], bad.join('\n  '));
});
