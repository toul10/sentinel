/**
 * ΠΕΡΙΟΧΕΣ (docs/50 D-64). Ό,τι ελέγχεται γρήγορα και χωρίς ρολόι. Αν οι ίδιες οι σελίδες μιας δοκιμαστικής περιοχής στέκουν, το ελέγχει το
 * `npm run test:regions`, ΟΧΙ αυτό εδώ: μια αδημοσίευτη περιοχή δεν πρέπει να μπορεί να σταματήσει την ανανέωση του ζωντανού site.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { BUILT, HOME, REGIONS, ROOT, TOPICS, derived, derivedJson, region, stationsEl, toRegion, type Region } from './regions.ts';
import { conclusions } from './reference/conclusions.ts';
import { boxIn, covers, xy } from './ui/projection.ts';
import { PAGES, to } from './routes.mjs';

const DIST = join(ROOT, 'app', 'dist');
const draft = (over: object = {}): Region => toRegion({ ...HOME, slug: 'dokimi', published: false, name: 'Δοκιμή', shellfish: undefined, ...over } as never);

test('ο Θερμαϊκός: ίδιες σελίδες και ίδιοι σύνδεσμοι με τον πίνακα διευθύνσεων', () => {
  assert.equal(HOME.home, true);
  assert.deepEqual(HOME.pages, PAGES);
  assert.deepEqual(HOME.topics, [...TOPICS]);
  for (const p of PAGES) assert.equal(HOME.to(p.path), to(p.path));
  assert.equal(HOME.to(HOME.rules), '/thermaikos/method/#conclusions');
});

test('άλλη περιοχή: μόνο οι κοινές σελίδες, σύνδεσμοι μέσα στη δική της διεύθυνση, και σφάλμα για σελίδα που δεν έχει', () => {
  const r = draft();
  assert.deepEqual(r.pages.map((p) => p.path), ['/', '/sea', '/weather', '/data']);
  assert.deepEqual(r.topics, ['sea', 'weather', 'air', 'wave']);
  assert.equal(r.to('/sea#wave'), '/dokimi/sea/#wave');
  assert.equal(r.to(r.rules), '/dokimi/data/#rules');
  assert.throws(() => r.to('/map'), /δεν υπάρχει σελίδα/);
  assert.deepEqual(draft({ weather: undefined, air: undefined }).pages.map((p) => p.path), ['/', '/sea', '/data'], 'μενού προς σελίδα χωρίς θέματα');
  assert.throws(() => region('atlantida'), /config\/regions\/atlantida\.json/);
});

test('αρχείο που λείπει: σπάει σε δημοσιευμένη περιοχή, λέγεται σε δοκιμαστική· και ποτέ αρχείο άλλης περιοχής', () => {
  assert.throws(() => derived(HOME, 'den_yparxei.json'), /λείπει για την περιοχή thermaikos/);
  assert.equal(derived(draft(), 'den_yparxei.json'), null);
  assert.equal(derived(HOME, 'den_yparxei.json', true), null);
  // Ο Θερμαϊκός διαβάζει τη ρίζα του data/derived· μια περιοχή που θα δήλωνε τον ίδιο φάκελο θα έβλεπε τα δικά του αρχεία.
  assert.throws(() => derivedJson({ ...draft(), home: true }, 'conclusions.json'), /είναι της περιοχής thermaikos, όχι της dokimi/);
  assert.throws(() => conclusions(new Date(), draft()), /build\.py --region dokimi/);
});

test('λόγια από το αρχείο της περιοχής', () => {
  assert.equal(stationsEl(HOME), 'τρεις σταθμούς της πόλης');
  assert.equal(stationsEl(draft({ air: { ...HOME.air, stations: { Α: 'Α' }, stations_of: 'του Χ' } })), 'έναν σταθμό του Χ');
});

test('χάρτης: ο οικισμός που πέφτει πάνω σε σημείο το δηλώνει, ο διπλανός όχι', () => {
  const b = boxIn({ meta: { bbox: [22, 36, 25, 39] } } as never, 23, 24, 37, 38);
  const at = (lon: number, lat: number) => ({ name: 'Πόλη', at: xy(b, lon, lat) });
  const sea = { name: 'Θάλασσα', lon: 23.3, lat: 37.5 };
  assert.equal(covers(b, 390, at(23.3, 37.5), sea), true);
  assert.equal(covers(b, 390, at(23.42, 37.51), sea), true, 'πάνω στην ετικέτα του σημείου');
  assert.equal(covers(b, 390, at(23.3, 37.6), sea), false);
  assert.equal(covers(b, 390, at(23.7, 37.5), sea), false);
  assert.equal(covers(b, 390, at(23.75, 37.5), { ...sea, lon: 23.9 }), true, 'δεξιά στον χάρτη η ετικέτα γυρίζει αριστερά');
});

test('κανένας αναγνώστης δεν έχει προεπιλεγμένη περιοχή', () => {
  for (const f of ['reference/conclusions', 'reference/seaSeason', 'reference/weather', 'reference/camsAir', 'ui/projection', 'regions']) {
    assert.doesNotMatch(readFileSync(join(ROOT, 'app', 'src', 'lib', `${f}.ts`), 'utf8'), /\b(?:r|region|reg)(?::\s*Region)?\s*=\s*(?:HOME|region\()/, `${f}.ts: η περιοχή δίνεται πάντα ρητά`);
  }
});

test('ΤΟ DIST ΕΧΕΙ ΜΟΝΟ ΔΗΜΟΣΙΕΥΜΕΝΕΣ ΠΕΡΙΟΧΕΣ', { skip: !existsSync(DIST) && 'δεν υπάρχει dist' }, () => {
  assert.deepEqual(BUILT, REGIONS.filter((r) => r.published), 'τα tests τρέχουν με REGIONS=all');
  const files = readdirSync(DIST, { recursive: true }).map(String);
  for (const r of REGIONS) {
    const has = files.some((f) => f === r.slug || f.startsWith(`${r.slug}/`));
    assert.equal(has, r.published, r.published ? `λείπει η ${r.slug}` : `η αδημοσίευτη ${r.slug} βγήκε στο dist`);
    if (!r.published) {
      for (const f of files.filter((x) => /\.(html|js|json|xml|txt)$/.test(x))) assert.ok(!readFileSync(join(DIST, f), 'utf8').includes(r.slug), `${f}: αναφέρει την αδημοσίευτη ${r.slug}`);
    }
  }
});
