/**
 * ΤΑ ΠΕΝΤΕ ΣΥΜΠΕΡΑΣΜΑΤΑ ΣΤΗΝ ΟΘΟΝΗ (docs/50 D-62). Οι κανόνες ελέγχονται στο `tools/conclusions/rules_test.py`· εδώ ελέγχεται ότι η
 * σελίδα λέει ΑΚΡΙΒΩΣ ό,τι βγήκε από αυτούς, και ότι μια πρόταση που έληξε δεν φαίνεται ποτέ.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { EXPIRED, TOPICS, TOPIC_EL, TOPIC_PAGE, conclusions, parseConclusions, share } from './conclusions.ts';
import { HOME } from '../regions.ts';
import { BASE, to } from '../routes.mjs';

const file = (rel: string) => new URL(rel, import.meta.url);
const raw = () => JSON.parse(readFileSync(file('../../../../data/derived/conclusions.json'), 'utf8'));
const at = new Date(raw()._meta.generated_at);
type Item = Record<string, unknown> & { topic: string; silent: boolean };
const change = (topic: string, patch: Record<string, unknown>) => {
  const d = raw() as { items: Item[] };
  Object.assign(d.items.find((x) => x.topic === topic)!, patch);
  return d;
};
/** Ένα θέμα που μιλά σίγουρα, όποια μέρα κι αν τρέξει το test. */
const speaking = { silent: false, sentence: 'Κύμα έως 1 m.', lead: 'Κύμα έως 1 m', evidence: 'Πρόγνωση.', note: '', base_time: '2026-12-22T00:00:00Z', valid_until: '2026-12-24T12:00:00Z' };

test('συμπεράσματα: πέντε θέματα, η πρόταση περνά αυτολεξεί, η σιωπή λέει γιατί', () => {
  const c = parseConclusions(raw(), at);
  assert.deepEqual(c.map((x) => x.topic), [...TOPICS]);
  for (const [i, x] of (raw().items as Item[]).entries()) {
    assert.equal(c[i].text, x.silent ? `Χωρίς πρόταση: ${x.reason}.` : x.sentence);
    assert.equal(c[i].speaks, !x.silent);
  }
});

test('συμπεράσματα: μετά την ώρα λήξης δεν μένει ούτε η πρόταση ούτε το τεκμήριό της', () => {
  const one = (now: string) => parseConclusions(change('wave', speaking), new Date(now)).find((x) => x.topic === 'wave')!;
  assert.equal(one('2026-12-24T11:59:59Z').text, speaking.sentence);
  const old = one('2026-12-24T12:00:00Z');
  assert.deepEqual([old.speaks, old.text, old.why], [false, EXPIRED, []]);
});

test('συμπεράσματα: το επίσημο καθεστώς δεν λήγει, κάθε άλλη πρόταση χωρίς ώρα λήξης σπάει το build', () => {
  assert.equal(parseConclusions(change('shellfish', { valid_until: null }), new Date('2030-01-01')).at(-1)!.speaks, true);
  assert.throws(() => parseConclusions(change('wave', { ...speaking, valid_until: null }), at), /χωρίς ώρα λήξης/);
});

test('συμπεράσματα: λειψό αρχείο σπάει το build, δεν δείχνει μισή πρόταση', () => {
  const bad: [Record<string, unknown>, RegExp][] = [
    [{ ...speaking, evidence: '' }, /χωρίς τεκμήριο/],
    [{ ...speaking, sentence: 'α'.repeat(201), lead: 'α' }, /πολύ μεγάλη/],
    [{ ...speaking, lead: 'Κύμα έως 2 m' }, /δεν είναι η αρχή/],
    [{ ...speaking, base_time: '2026-12-22' }, /base_time/],
    [{ silent: true, reason: '' }, /χωρίς αιτία/],
    [{ ...speaking, source: { kind: 'model', name: 'x', url: 'http://x' } }, /σύνδεσμο/],
    [{ ...speaking, source: { kind: 'measured', name: 'x', url: 'https://x' } }, /είδος/],
  ];
  for (const [patch, why] of bad) assert.throws(() => parseConclusions(change('wave', patch), at), why);
  assert.throws(() => parseConclusions({ items: raw().items.slice(1) }, at), /δεν έχει τα θέματα/);
});

// ── dist/ ──
const page = (p: string) => file(`../../../dist${BASE}${p === '/' ? '' : p}/index.html`);
const text = (h: string) => h.replace(/<[^>]+>/g, '').replace(/&nbsp;|\u00a0/g, ' ').replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, '&').replace(/\s+/g, ' ').trim();
/** Οι προτάσεις μιας σελίδας: στην αρχική μία λίστα, στη σελίδα του θέματος η καθεμία δίπλα στο τεκμήριό της (D-68). */
const rowsOf = (p: string) => {
  assert.ok(existsSync(page(p)), 'χρειάζεται build στο dist/ — τρέξε npm run build');
  const html = readFileSync(page(p), 'utf8'), at0 = p === '/' ? html.search(/<ul class="cn[ "]/) : html.search(/<article class="pt-say cn-one[ "]/);
  assert.ok(at0 > 0, `${p}: χωρίς συμπεράσματα`);
  const inner = (h: string, cls: string) => { const m = new RegExp(`<(\\w+)[^>]*class="${cls}"[^>]*>([\\s\\S]*?)</\\1>`).exec(h); return m ? text(m[2]) : null; };
  const found = p === '/' ? html.slice(at0, html.indexOf('</ul>', at0)).matchAll(/<li([^>]*)>([\s\S]*?)<\/li>/g) : html.matchAll(/<article class="pt-say cn-one([^>]*)>([\s\S]*?)<\/article>/g);
  return { html, at0, rows: [...found].map((m) => ({
    attrs: m[1], html: m[2], topic: /data-topic="(\w+)"/.exec(m[1])![1] as (typeof TOPICS)[number], said: inner(m[2], 'cn-s')!, why: inner(m[2], 'cn-w'),
  })) };
};
/* Η ώρα του build κρίνει ποια έχουν λήξει: γι' αυτό συγκρίνεται με «τώρα» ΚΑΙ με το κείμενο λήξης, ποτέ σιωπηλά. */
const want = Object.fromEntries(conclusions(at, HOME).map((c) => [c.topic, c]));

test('dist/: η αρχική δείχνει τα πέντε κάτω από τον τίτλο, πριν από τον χάρτη, και η πρόταση οδηγεί στο τεκμήριό της', () => {
  const { html, at0, rows } = rowsOf('/');
  const [h1, picture] = [html.indexOf('<h1'), html.search(/class="(?:sc|hm)"/)];
  assert.ok(h1 > 0 && h1 < at0 && at0 < picture, 'τα συμπεράσματα δεν είναι ανάμεσα στον τίτλο και στη σκηνή');
  assert.deepEqual(rows.map((r) => r.topic), [...TOPICS]);
  for (const r of rows) assert.match(r.html, new RegExp(`<a class="cn-s" href="${to(TOPIC_PAGE[r.topic]).replace(/[/#]/g, '\\$&')}"`), `${r.topic}: η πρόταση δεν οδηγεί στο τεκμήριό της`);
  // Κάτω από πρόταση γράφεται μόνο ό,τι αλλάζει το νόημά της αν λείψει (D-67): πού αλλού μπορεί να φυσά περισσότερο, και τι ΔΕΝ αφορούν τα όστρακα.
  const noted = rows.filter((r) => ['weather', 'shellfish'].includes(r.topic) && want[r.topic].speaks && want[r.topic].note && r.said !== EXPIRED);
  assert.deepEqual(rows.filter((r) => r.why !== null).map((r) => [r.topic, r.why]), noted.map((r) => [r.topic, text(want[r.topic].note)]));
});

test('dist/: κάθε πρόταση και κάθε «γιατί» είναι αυτολεξεί του αρχείου, με πηγή και ώρα λήξης — αρχική και σελίδες θέματος', () => {
  const topicsOf = (p: string) => TOPICS.filter((t) => TOPIC_PAGE[t].startsWith(`${p}#`));
  let whys = 0;
  for (const p of ['/', '/sea', '/weather']) {
    const { rows } = rowsOf(p);
    if (p !== '/') assert.deepEqual(rows.map((r) => r.topic).sort(), topicsOf(p).sort(), `${p}: άλλα θέματα από όσα στέλνει εδώ η αρχική`);
    for (const r of rows) {
      const w = want[r.topic], who = `${p} ${r.topic}`;
      assert.ok([text(w.text), EXPIRED].includes(r.said), `${who}: η οθόνη λέει «${r.said}», το αρχείο «${w.text}»`);
      assert.match(r.html, /class="cn-src"[^>]*>[\s\S]*?<a href="https:\/\//, `${who}: χωρίς σύνδεσμο πηγής`);
      assert.ok(text(r.html).startsWith(TOPIC_EL[r.topic]), `${who}: χωρίς το όνομα του θέματος`);
      const speaks = w.speaks && r.said !== EXPIRED;
      if (speaks && w.validUntil) assert.ok(r.attrs.includes(`data-valid-until="${w.validUntil}"`) && r.attrs.includes('data-expired='), `${who}: το fresh.js δεν θα το κρύψει όταν λήξει`);
      if (p === '/') continue;
      if (speaks) whys++;
      assert.equal(r.why, speaks ? text(w.why.join(' ')) : null, `${who}: το «γιατί» δεν είναι αυτό του αρχείου`);
      // Το κουτί εξαιρείται από τη σάρωση των αριθμών: ό,τι άλλο γράφει εκτός από την πρόταση, το «γιατί» και την πηγή δεν έχει ψηφίο.
      const rest = text(r.html.replace(/<p class="cn-(?:s|w|src)"[\s\S]*?<\/p>/g, ' '));
      assert.doesNotMatch(rest, /\d/, `${who}: αριθμός μέσα στο κουτί, έξω από την πρόταση — «${rest}»`);
    }
  }
  assert.ok(whys > 0 || TOPICS.every((t) => !want[t].speaks), 'καμία σελίδα δεν γράφει το «γιατί» μιας πρότασης — ο έλεγχος τυφλώθηκε');
});

test('fresh.js: πρόταση που έληξε αντικαθίσταται στην ανάγνωση, και σε σελίδα που μένει ανοιχτή', () => {
  const until = '2026-12-24T12:00:00Z', s = { textContent: 'πρόταση' }, cls = new Set<string>(), again: (() => void)[] = [];
  let now = '2026-12-24T11:59:00Z';
  const el = { getAttribute: (k: string) => (k === 'data-valid-until' ? until : k === 'data-expired' ? EXPIRED : null), querySelector: () => s, classList: cls };
  const doc = { querySelectorAll: (q: string) => (q === '[data-valid-until]' ? [el] : []), addEventListener: (e: string, f: () => void) => { if (e === 'visibilitychange') again.push(f); } };
  const load = () => new Function('document', 'Date', 'setInterval', readFileSync(file('../../../public/js/fresh.js'), 'utf8'))(doc, { now: () => Date.parse(now), parse: Date.parse }, (f: () => void, ms: number) => { assert.ok(ms <= 60_000); again.push(f); });
  load();
  assert.deepEqual([s.textContent, cls.size], ['πρόταση', 0]);
  assert.equal(again.length, 2, 'ξανακοιτά και με την ώρα και όταν γυρίσει ο αναγνώστης');
  now = until;
  for (const look of again) { s.textContent = 'πρόταση'; cls.clear(); look(); assert.deepEqual([s.textContent, [...cls]], [EXPIRED, ['is-old']]); }
  s.textContent = 'πρόταση'; cls.clear(); load();
  assert.deepEqual([s.textContent, [...cls]], [EXPIRED, ['is-old']], 'σελίδα από cache, ανοιγμένη μετά τη λήξη');
});

test('ποσοστό δοκιμής: ακέραιο, εκτός αν η στρογγύλευση θα έκρυβε ότι δεν πέρασε το όριο', () => {
  assert.equal(share(90, 652, 725, 90), '89,9');
  assert.equal(share(90, 8999, 10_000, 90), '89,9', 'ποτέ «90,0» για κάτι που δεν έφτασε το 90');
  assert.equal(share(90, 653, 725, 90), '90');
  assert.equal(share(93, 677, 725, 90), '93');
  assert.equal(share(87, 2007, 2310, 90), '87');
});
