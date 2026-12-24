/**
 * Η ΣΚΗΝΗ ΔΕΝ ΛΕΕΙ ΠΟΤΕ ΚΑΤΙ ΠΟΥ ΔΕΝ ΛΕΕΙ Η ΠΡΟΤΑΣΗ (docs/50 D-67): ποια θέματα δείχνει, πότε δείχνει άνεμο και βροχή, και αν το φως της
 * πέφτει στην ώρα του. Το ίδιο το σχέδιο το κρίνει μάτι, όχι test.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { gzipSync } from 'node:zlib';
import { conclusions, parseConclusions, parts, behind } from './conclusions.ts';
import { film, FILM_MAX_AGE_DAYS } from './film.ts';
import { field, scene, shot, view, zoneShot } from './scene.ts';
import { derived, derivedJson, HOME, ROOT } from '../regions.ts';
import { sky } from '../scene/gulf.js';
import { RAMP } from '../scene/sea.js';
import { distPages } from '../../../scripts/check_numbers.mjs';

const raw = derivedJson(HOME, 'conclusions.json'), fresh = new Date(raw._meta.generated_at), long = new Date('2030-01-01T00:00:00Z');
const PUBLIC = join(ROOT, 'app', 'public');
/** Φτιαχτό, όχι το αρχείο της ημέρας: το πεδίο μπορεί να λείπει ή να είναι παλιό, και η ανανέωση πρέπει να περνά κι έτσι. */
const made = { region: HOME.slug, box: HOME.scene!.box, fetched_at: '2026-12-23T21:00:00Z' };

test('κάθε πρόταση ξαναβγαίνει ακέραιη από τα κομμάτια της, και το lead είναι πάντα η αρχή της', () => {
  for (const c of [...conclusions(fresh, HOME), ...conclusions(long, HOME)]) assert.equal(parts(c).join(''), c.text, c.topic);
  assert.deepEqual(parts({ text: 'Κύμα έως 1 m στον έξω κόλπο.', lead: 'Κύμα έως 1 m' }), ['Κύμα έως 1 m', ' ', 'στον έξω κόλπο.']);
  assert.deepEqual(parts({ text: 'Ενεργός περιορισμός διάθεσης: Περαία.', lead: 'Ενεργός περιορισμός διάθεσης' }), ['Ενεργός περιορισμός διάθεσης', ': ', 'Περαία.']);
  assert.deepEqual(parts({ text: 'Χωρίς πρόταση: σύννεφα.', lead: '' }), ['', '', 'Χωρίς πρόταση: σύννεφα.']);
  const bad = structuredClone(raw), speaks = bad.items.find((x: { silent: boolean }) => !x.silent);
  speaks.lead = 'Κάτι άλλο';
  assert.throws(() => parseConclusions(bad, fresh), /δεν είναι η αρχή της πρότασης/);
});

test('σημείο έχει μόνο θέμα που μιλά: ό,τι σώπασε ή έληξε δεν δείχνεται', () => {
  const zones = [{ lat: 40.5, lon: 22.9 }];
  const now = scene(fresh, HOME, zones)!, later = scene(long, HOME, zones)!;
  assert.deepEqual(Object.keys(now.client.spots).sort(), conclusions(fresh, HOME).filter((c) => c.speaks).map((c) => c.topic).sort());
  assert.deepEqual(Object.keys(later.client.spots), ['shellfish'], 'μόνο το επίσημο καθεστώς δεν λήγει');
  assert.equal(later.client.field, null, 'άνεμος και βροχή μετά τη λήξη της πρότασης');
  const b = now.client.box;
  for (const [t, s] of Object.entries(now.client.spots)) assert.ok(s!.rect[0] >= b.west && s!.rect[2] <= b.east && s!.rect[1] >= b.south && s!.rect[3] <= b.north && s!.rect[0] < s!.rect[2], t);
});

test('άνεμος και βροχή μόνο από το ίδιο run με την πρόταση, και μόνο αν φτάνουν ως το τέλος της', () => {
  const w = behind('weather', fresh, HOME);
  if (!w) return;
  const good = { _meta: { ...made, run_at: w.said.base, from: w.said.base, hours: 72 } }, at = (m: object) => field(fresh, HOME, () => ({ _meta: { ...good._meta, ...m } }));
  assert.equal(at({})!.end, w.values.window_end);
  assert.equal(at({})!.until, w.said.validUntil);
  assert.equal(at({ run_at: '2026-01-01T00:00:00Z' }), null, 'άλλο run');
  assert.equal(at({ hours: 3 }), null, 'κοντό πεδίο');
  assert.equal(at({ box: { ...made.box, west: 0 } }), null, 'άλλο κάδρο');
  assert.equal(field(fresh, HOME, () => null), null, 'χωρίς αρχείο');
});

test('τα αρχεία της σκηνής είναι αυτά που έγραψε το εργαλείο, και χωρούν στον προϋπολογισμό τους', () => {
  const meta = derivedJson(HOME, 'scene.json')._meta, kb = { l: 0, s: 0 };
  for (const [name, f] of Object.entries(meta.files) as [string, { bytes: number; sha256: string }][]) {
    const body = readFileSync(join(PUBLIC, 'scene', name));
    assert.equal(createHash('sha256').update(body).digest('hex'), f.sha256, `${name}: άλλο αρχείο από αυτό που περιγράφει το scene.json`);
    kb[/-l\./.test(name) ? 'l' : 's'] += body.length / 1024 / (name.endsWith('.bin') ? 3.5 : 1);
  }
  assert.ok(kb.l < 900 && kb.s < 330, `σκηνή ${kb.l.toFixed(0)} KB σε υπολογιστή, ${kb.s.toFixed(0)} KB σε κινητό`);
  for (const k of ['wide', 'tall']) assert.ok(statSync(join(PUBLIC, 'scene', `thermaikos-still-${k}.webp`)).size < 90 * 1024, `ακίνητη εικόνα ${k}`);
});

test('οι εικόνες των σελίδων δείχνουν το σημερινό σημείο κάθε θέματος, και είναι τα αρχεία που έγραψε το poster.mjs', () => {
  const shots = derivedJson(HOME, 'scene.json')._meta.shots;
  for (const t of ['sea', 'weather', 'wave'] as const) assert.ok(shot(t, HOME), `${t}: άλλαξε το σημείο ή ξανάτρεξε το build_scene.py — τρέξε το tools/scene/poster.mjs`);
  for (const [t, m] of Object.entries(shots) as [string, { sha256: string; left?: number; top?: number; zones?: Record<string, [number, number]> }][]) {
    const body = readFileSync(join(PUBLIC, 'scene', `thermaikos-at-${t}.webp`));
    assert.equal(createHash('sha256').update(body).digest('hex'), m.sha256, t);
    assert.ok(body.length < 110 * 1024, `${t}: ${(body.length / 1024).toFixed(0)} KB`);
    for (const [x, y] of m.zones ? Object.values(m.zones) : [[m.left!, m.top!]]) assert.ok(x > 5 && x < (m.zones ? 95 : 75) && y > (m.zones ? 5 : 12) && y < 95, `${t}: η ετικέτα βγαίνει από την εικόνα (${x}, ${y})`);
  }
  // Οι ζώνες αλλάζουν κατάσταση: η εικόνα τους δεν έχει σημάδια, τα γράφει η σελίδα από πάνω. Μια ζώνη χωρίς θέση δεν δείχνεται καθόλου.
  assert.equal(shot('shellfish', HOME), null);
  assert.equal(zoneShot(HOME, [{ lat: 40.2, lon: 22.4 }]), null, 'άλλες ζώνες από αυτές που έχει η εικόνα');
  const html = readFileSync(join(PUBLIC, '..', 'dist', 'thermaikos', 'sea', 'index.html'), 'utf8');
  const marked = [...html.matchAll(/<span class="hm-zone[^>]*><i class="mk-ring zs-\w+"><\/i><em>([^<]+)<\/em>/g)].map((x) => x[1]), listed = [...html.matchAll(/<li class="zrow[^>]*>[\s\S]*?<b>([^<]+)<\/b>/g)].map((x) => x[1]);
  assert.deepEqual(marked.sort(), Object.keys(shots.shellfish.zones).sort(), 'άλλα σημάδια από όσα έχει θέσεις η εικόνα — τρέξε το poster.mjs');
  const off = listed.filter((z) => !marked.includes(z));
  assert.ok(listed.length >= marked.length && (!off.length || html.includes(`έξω από την εικόνα: ${off.join(', ')}`)), `ζώνη που λείπει σιωπηλά από την εικόνα: ${off}`);
});

test('κάθε σελίδα ανοίγει με τον κόλπο από τη δική της θέση, και τα αρχεία είναι αυτά που έγραψε το poster.mjs (D-68)', () => {
  const views = HOME.scene!.views!, files = derivedJson(HOME, 'scene.json')._meta.views;
  assert.deepEqual(Object.keys(files).sort(), Object.keys(views).sort(), 'το poster.mjs δεν έτρεξε μετά την αλλαγή των θέσεων');
  const seen = new Set<string>();
  for (const [path, v] of Object.entries(views)) {
    const shown = view(path, HOME)!;
    assert.equal(shown.label, v.label);
    for (const k of ['wide', 'tall'] as const) {
      const body = readFileSync(join(PUBLIC, 'scene', `thermaikos-view-${path.slice(1)}-${k}.webp`)), sha = createHash('sha256').update(body).digest('hex');
      assert.equal(sha, files[path][k], `${path} ${k}`);
      assert.ok(body.length < 110 * 1024, `${path} ${k}: ${(body.length / 1024).toFixed(0)} KB`);
      assert.ok(!seen.has(sha), `${path} ${k}: ίδια εικόνα με άλλη σελίδα`);
      seen.add(sha);
    }
  }
  assert.equal(view('/map', HOME), null, 'ο χάρτης ανοίγει με τον χάρτη');
});

test('dist/: όπου φαίνεται καρέ της σκηνής γράφει ότι είναι σχέδιο, ότι δεν δείχνει κύμα, και τις τρεις πηγές του', () => {
  let seen = 0;
  for (const { page, file } of distPages()!) {
    const html = readFileSync(file, 'utf8');
    if (page === '/' || !/\/scene\/thermaikos-(?:at|view)-/.test(html)) continue;
    // Η λεζάντα κάτω από την εικόνα λέει τι βλέπεις· οι πηγές και οι άδειες είναι στο υποσέλιδο της ίδιας σελίδας (D-68).
    const under = /<figure class="ph-fig"[\s\S]*?<figcaption>([\s\S]*?)<\/figcaption>/.exec(html)?.[1], cap = /<p class="credit">([\s\S]*?)<\/p>/.exec(html)?.[1];
    assert.ok(under && cap, `${page}: εικόνα χωρίς λεζάντα ή χωρίς πηγές`);
    assert.match(under!, /Σχέδιο: δεν δείχνει τον σημερινό καιρό ή το κύμα\./, page);
    seen++;
    for (const w of [/σχέδιο/, /δορυφόρου Sentinel-2 της \d/, /Contains modified Copernicus Sentinel data 20\d\d/, /EMODnet/, /ESA WorldCover 2021/, /CC BY 4\.0/, /data\/?#licences/]) assert.match(cap!, w, page);
  }
  // Οι σελίδες με δική τους θέση στη ρύθμιση, και ο χάρτης αν δείχνει κάποιο σημείο.
  assert.ok(seen >= Object.keys(HOME.scene!.views!).length, `${seen} σελίδες με εικόνα — ο έλεγχος τυφλώθηκε`);
});

/* ── Η θερμοκρασία πάνω στο νερό του /sea (D-68, docs/24 §2.119) ── */
const SEA = join(PUBLIC, 'scene', `${HOME.slug}-sea.json`), DAY = 864e5;
const packed = () => { const j = JSON.parse(readFileSync(SEA, 'utf8')); return { j, last: new Date(Date.parse(j._meta.from) + (j._meta.days - 1) * DAY) }; };

test('η θερμοκρασία πάνω στο νερό: κάθε ημέρα στέκει, και στο σημείο της πρότασης λέει ό,τι και το γράφημα', () => {
  const { j, last } = packed(), f = film(new Date(last.getTime() + DAY), HOME, j)!;
  assert.equal(f.days.length, j._meta.days);
  assert.equal(f.days.at(-1)!.date, last.toISOString().slice(0, 10));
  for (const d of f.days) {
    assert.ok(d.pin !== null && d.min <= d.pin && d.pin <= d.max, `${d.date}: ${d.min} · ${d.pin} · ${d.max}`);
    assert.ok(d.min >= f.lo && d.max <= f.hi, `${d.date}: έξω από την κλίμακα ${f.lo}–${f.hi}`);
  }
  assert.ok(Number.isInteger(f.lo) && Number.isInteger(f.hi), 'η κλίμακα δεν έχει ολόκληρους βαθμούς');
  // Ίδιο προϊόν, ίδιο κελί με το `sea_daily.csv`. ΔΙΑΜΕΣΟΣ και όχι κάθε ημέρα: αν μείνει πίσω μόνο αυτό το αρχείο, η πηγή μπορεί να έχει διορθώσει κάποιες.
  const l4 = new Map(derived(HOME, 'sea_daily.csv')!.trim().split('\n').slice(1).map((l) => l.split(',')).filter((x) => x[1]).map((x) => [x[0], Number(x[1])]));
  const off = f.days.filter((d) => l4.has(d.date)).map((d) => Math.abs(d.pin! - l4.get(d.date)!)).sort((a, b) => a - b);
  assert.ok(off.length > 30, `μόνο ${off.length} κοινές ημέρες με το sea_daily.csv`);
  assert.ok(off[off.length >> 1] <= 0.06, `άλλο κελί ή ανάποδο πλέγμα: διάμεσος απόκλιση ${off[off.length >> 1].toFixed(2)} °C`);
  // Οι μήνες του χάρακα: στη σειρά, και κανείς πάνω στον άλλον.
  f.months.forEach((m, i) => assert.ok(i === 0 || m.at - f.months[i - 1].at > 10, `${m.name} πάνω στον προηγούμενο`));
});

test('η θερμοκρασία πάνω στο νερό φεύγει όταν παλιώσει, όταν λείπει, και όπου η περιοχή δεν έχει σκηνή', () => {
  const { j, last } = packed(), at = (days: number) => new Date(last.getTime() + days * DAY);
  assert.ok(film(at(FILM_MAX_AGE_DAYS), HOME, j));
  assert.equal(film(at(FILM_MAX_AGE_DAYS + 0.01), HOME, j), null, 'παλιό αρχείο');
  assert.equal(film(at(1), HOME, null), null, 'χωρίς αρχείο');
  assert.equal(film(at(1), { ...HOME, scene: undefined }, j), null, 'περιοχή χωρίς σκηνή');
  assert.equal(film(at(1), HOME, { ...j, _meta: { ...j._meta, region: 'saronikos' } }), null, 'αρχείο άλλης περιοχής');
  assert.throws(() => film(at(1), HOME, { ...j, _meta: { ...j._meta, wet: j._meta.wet - 1 } }), /άλλο μέγεθος/);
  assert.throws(() => film(at(1), { ...HOME, sea: { ...HOME.sea!, pixel: { ...HOME.sea!.pixel, lat: 40.69, lon: 22.51 } } }, j), /στη στεριά/);
});

test('η κλίμακα χρωμάτων ανεβαίνει πάντα σε φωτεινότητα: διαβάζεται και χωρίς χρώμα', () => {
  const lum = RAMP.map((c: number[]) => { const [r, g, b] = c.map((x) => (x / 255 <= 0.04045 ? x / 255 / 12.92 : ((x / 255 + 0.055) / 1.055) ** 2.4)); return 0.2126 * r + 0.7152 * g + 0.0722 * b; });
  lum.forEach((l: number, i: number) => assert.ok(i === 0 || l > lum[i - 1], `βήμα ${i}`));
});

test('dist/sea: η ενότητα δείχνει αυτά που διαβάζει, κάτι που δεν δουλεύει δεν φαίνεται, και τα βαριά κατεβαίνουν μόνο αν φτάσεις εκεί', () => {
  const html = readFileSync(join(PUBLIC, '..', 'dist', 'thermaikos', 'sea', 'index.html'), 'utf8'), fig = /<figure class="sc fl[\s\S]*?<\/figure>/.exec(html)?.[0];
  const built = film(new Date(statSync(join(PUBLIC, '..', 'dist', 'thermaikos', 'sea', 'index.html')).mtime), HOME);
  if (!built) { assert.equal(fig, undefined, 'έμεινε η σκηνή χωρίς στοιχεία'); assert.ok(!/id="(?:bay-days|film-tbl)"/.test(html), 'έμεινε τίτλος ή πίνακας χωρίς σκηνή'); return; }
  assert.ok(fig && html.includes('id="bay-days"') && html.includes('id="film-tbl"'), 'λείπει η ενότητα');
  const said = JSON.parse(/data-film="([^"]+)"/.exec(fig!)![1].replace(/&quot;|&#34;/g, '"').replace(/&amp;|&#38;/g, '&'));
  assert.deepEqual(said, JSON.parse(JSON.stringify(built.client)), 'άλλα στοιχεία στη σελίδα από όσα έχει το αρχείο');
  // Χωρίς JS ή WebGL2: ούτε κουμπί, ούτε οδηγία για κάτι που δεν γίνεται. Μένει η λεζάντα με τον σύνδεσμο στον πίνακα.
  assert.match(fig!, /<div class="sc-hours" hidden/);
  assert.match(html, /<p data-film-help hidden/);
  assert.match(fig!, /href="#film-tbl"/);
  assert.match(html, /Οι ρυτίδες είναι σχέδιο, δεν δείχνουν κύμα\./);
  assert.match(html, /οι διαφορές από σημείο σε σημείο φαίνονται μικρότερες απ' όσο είναι/, 'L4 σε χάρτη χωρίς την επιφύλαξή του (docs/24 §2.21, §5.6)');
  assert.ok(!/ασυνήθιστ/.test(/<section class="pt" aria-labelledby="bay-days"[\s\S]*?<\/section>/.exec(html)![0]), 'κρίση δίπλα στον χάρτη: το «ασυνήθιστα» το λέει μόνο η πρόταση');
  const rows = /<caption id="cap-film"[\s\S]*?<tbody>([\s\S]*?)<\/tbody>/.exec(html)![1].match(/<tr>/g)!.length;
  assert.equal(rows, Math.ceil(built.days.length / 7), 'μία γραμμή ανά εβδομάδα');
  for (const k of ['wide', 'tall'] as const) {
    const body = readFileSync(join(PUBLIC, 'scene', `${HOME.slug}-film-${k}.webp`));
    assert.equal(createHash('sha256').update(body).digest('hex'), derivedJson(HOME, 'scene.json')._meta.film[k], `film-${k}: τρέξε το poster.mjs --film`);
    assert.ok(body.length < 110 * 1024, `film-${k}: ${(body.length / 1024).toFixed(0)} KB`);
  }
  // Η μηχανή και τα στοιχεία: πόσο κατεβάζει όποιος φτάσει ως εκεί, πάνω από τα αρχεία του ανάγλυφου που μετρήθηκαν παραπάνω.
  const js = join(PUBLIC, '..', 'dist', '_astro'), lazy = readdirSync(js).filter((n) => /^(?:gulf|load)\./.test(n)).reduce((n, x) => n + gzipSync(readFileSync(join(js, x))).length, 0), data = gzipSync(readFileSync(SEA)).length;
  assert.ok(lazy > 6 * 1024 && lazy < 11 * 1024, `μηχανή ${(lazy / 1024).toFixed(1)} KB`);
  assert.ok(data < 32 * 1024, `θερμοκρασίες ${(data / 1024).toFixed(1)} KB`);
  assert.ok(existsSync(SEA));
});

test('ήλιος και φεγγάρι στη θέση τους (ακρίβεια μοίρας)', () => {
  const at = (t: string) => sky(Date.parse(t), 40.63, 22.95), near = (a: number, b: number, d: number, what: string) => assert.ok(Math.abs(a - b) <= d, `${what}: ${a.toFixed(1)} αντί ${b}`);
  near(at('2026-12-21T10:26:00Z').sun.alt, 90 - 40.63 - 23.44, 0.3, 'μεσημέρι χειμερινού ηλιοστασίου');
  near(at('2026-06-21T10:30:00Z').sun.alt, 90 - 40.63 + 23.44, 0.3, 'μεσημέρι θερινού ηλιοστασίου');
  near(at('2026-06-21T10:30:00Z').sun.az, 180, 2, 'το μεσημέρι ο ήλιος είναι στον νότο');
  near(at('2026-03-20T04:32:00Z').sun.alt, 0, 1.5, 'ανατολή στην ισημερία');
  assert.ok(at('2026-12-24T01:28:00Z').moon.lit > 0.99, 'πανσέληνος 24/12/2026');
  assert.ok(at('2027-01-07T20:24:00Z').moon.lit < 0.01, 'νέα σελήνη 7/1/2027');
});
