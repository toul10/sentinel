/**
 * Η ΣΚΗΝΗ ΔΕΝ ΛΕΕΙ ΠΟΤΕ ΚΑΤΙ ΠΟΥ ΔΕΝ ΛΕΕΙ Η ΠΡΟΤΑΣΗ (docs/50 D-67): ποια θέματα δείχνει, πότε δείχνει άνεμο και βροχή, και αν το φως της
 * πέφτει στην ώρα του. Το ίδιο το σχέδιο το κρίνει μάτι, όχι test.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { conclusions, parseConclusions, parts, behind } from './conclusions.ts';
import { field, scene, shot } from './scene.ts';
import { derivedJson, HOME, ROOT } from '../regions.ts';
import { sky } from '../scene/gulf.js';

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
  for (const [t, m] of Object.entries(shots) as [string, { sha256: string; left: number; top: number }][]) {
    const body = readFileSync(join(PUBLIC, 'scene', `thermaikos-at-${t}.webp`));
    assert.equal(createHash('sha256').update(body).digest('hex'), m.sha256, t);
    assert.ok(body.length < 110 * 1024, `${t}: ${(body.length / 1024).toFixed(0)} KB`);
    assert.ok(m.left > 5 && m.left < 75 && m.top > 12 && m.top < 90, `${t}: η ετικέτα βγαίνει από την εικόνα (${m.left}, ${m.top})`);
  }
  assert.equal(shot('shellfish', HOME), null, 'οι ζώνες αλλάζουν κατάσταση: δεν μπαίνουν σε ακίνητη εικόνα');
});

test('dist/: όπου φαίνεται καρέ της σκηνής γράφει ότι είναι σχέδιο, ότι δεν δείχνει κύμα, και τις τρεις πηγές του', () => {
  let seen = 0;
  for (const p of ['sea', 'weather']) {
    const html = readFileSync(join(PUBLIC, '..', 'dist', 'thermaikos', p, 'index.html'), 'utf8'), cap = /<p class="cn-cap"[^>]*>([\s\S]*?)<\/p>/.exec(html)?.[1];
    assert.equal(html.includes('class="cn-at"'), cap !== undefined, `${p}: εικόνα χωρίς λεζάντα, ή λεζάντα χωρίς εικόνα`);
    if (!cap) continue;
    seen++;
    for (const w of [/σχέδιο/, /δορυφόρου Sentinel-2 της \d/, /όχι τον σημερινό καιρό ή το κύμα/, /Contains modified Copernicus Sentinel data 20\d\d/, /EMODnet/, /ESA WorldCover 2021/, /CC BY 4\.0/, /data\/?#licences/]) assert.match(cap, w, p);
  }
  if (['sea', 'weather', 'air', 'wave'].some((t) => scene(new Date(), HOME)!.client.spots[t as 'sea'])) assert.ok(seen > 0, 'καμία σελίδα δεν έχει εικόνα — ο έλεγχος τυφλώθηκε');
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
