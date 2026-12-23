/**
 * ΦΥΛΑΚΑΣ ΤΗΣ ΛΙΣΤΑΣ ΠΗΓΩΝ ΤΗΣ `/data` (`provenance.ts`). Το σφάλμα που φυλάσσεται: **μια πηγή που κρατάμε, ή που
 * δείχνει το site, και λείπει από τη σελίδα που λέει «από πού έρχονται τα δεδομένα»**. Και το αντίστροφο: κάρτα για
 * πηγή που δεν υπάρχει στο μητρώο, ή σύνδεσμος που δεν είναι https. Κανένα network call — η επαλήθευση ότι τα URL
 * απαντούν έγινε με το χέρι (σχόλιο του `provenance.ts`).
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { SOURCES, NOT_SHOWN, GROUPS, BASEMAP } from './provenance.ts';
import { datasets } from './catalog.ts';
import { LABEL } from '../nav.ts';
import { ICON } from '../icons.ts';

const here = (p: string) => fileURLToPath(new URL(p, import.meta.url));
const REG = JSON.parse(readFileSync(here('../../../../data/catalog/sources.json'), 'utf8')).sources as { id: string; status: string }[];
const status = new Map(REG.map((s) => [s.id, s.status]));

test('ΚΑΘΕ held του μητρώου είναι στη σελίδα — ως κάρτα ή στο «χωρίς τιμές στο site»', () => {
  const listed = [...SOURCES.flatMap((s) => s.registry), ...NOT_SHOWN.flatMap((n) => n.registry)];
  const held = REG.filter((s) => s.status === 'held').map((s) => s.id);
  const missing = held.filter((id) => !listed.includes(id));
  assert.deepEqual(missing, [], `πηγές που κρατάμε και δεν αναφέρονται στη /data: ${missing.join(', ')}`);
  const twice = listed.filter((id, i) => listed.indexOf(id) !== i);
  assert.deepEqual(twice, [], `πηγή σε δύο σημεία: ${twice.join(', ')}`);
});

test('καμία κάρτα για πηγή που δεν κρατάμε — και η πηγή εκτός μητρώου λέει γιατί', () => {
  for (const s of SOURCES) {
    for (const id of s.registry) assert.equal(status.get(id), 'held', `${s.key}: το «${id}» δεν είναι held στο μητρώο`);
    if (!s.registry.length) assert.ok(s.unregistered?.trim(), `${s.key}: εκτός μητρώου χωρίς λόγο`);
  }
  for (const n of NOT_SHOWN) for (const id of n.registry) assert.equal(status.get(id), 'held', `«${id}» δεν είναι held`);
});

test('κάθε οικογένεια σειρών του καταλόγου ανοίγει σε ΜΙΑ κάρτα', () => {
  const fams = [...new Set(datasets().map((d) => d.dataset))].sort();
  const carded = SOURCES.flatMap((s) => s.families ?? []).sort();
  assert.deepEqual(carded, fams, 'οι οικογένειες του catalog.json και των καρτών διαφέρουν');
});

test('σύνδεσμοι: https, μοναδικοί ανά κάρτα, και κάθε κάρτα έχει τουλάχιστον έναν', () => {
  const all = [...SOURCES.flatMap((s) => s.links), ...NOT_SHOWN.map((n) => n.link), BASEMAP];
  for (const l of all) {
    assert.match(l.href, /^https:\/\/[^\s]+$/, `όχι https: ${l.href}`);
    assert.ok(l.label.trim(), `σύνδεσμος χωρίς ετικέτα: ${l.href}`);
  }
  for (const s of SOURCES) {
    assert.ok(s.links.length, `${s.key}: κάρτα χωρίς πηγή`);
    assert.equal(new Set(s.links.map((l) => l.href)).size, s.links.length, `${s.key}: διπλός σύνδεσμος`);
  }
});

test('κάθε κάρτα ανήκει σε ομάδα με εικονίδιο, και κάθε «πού» είναι σελίδα με όνομα', () => {
  const kinds = new Set(GROUPS.map((g) => g.kind));
  for (const g of GROUPS) assert.ok(g.icon in ICON, `ομάδα ${g.kind}: άγνωστο εικονίδιο ${g.icon}`);
  for (const s of SOURCES) {
    assert.ok(kinds.has(s.kind), `${s.key}: κατηγορία ${s.kind} χωρίς ομάδα`);
    assert.ok(s.where.length, `${s.key}: δεν λέει πού φαίνεται στο site`);
    for (const w of s.where) assert.ok(w.label || LABEL[w.href], `${s.key}: η σελίδα ${w.href} δεν έχει όνομα`);
  }
  assert.equal(new Set(SOURCES.map((s) => s.key)).size, SOURCES.length, 'διπλό key κάρτας');
});

test('κείμενο για τον καθένα: καμία πρόταση «τι μας δίνει» με αριθμό μονάδας', () => {
  // Ο φύλακας των αριθμών οθόνης θα ζητούσε γραμμή στο docs/24 §2 για κάθε «100 m» ή «4,2 km». Η κάρτα λέει τι
  // είναι η πηγή, όχι πόση ανάλυση έχει — η ανάλυση ζει στη σελίδα όπου χρησιμοποιείται.
  const UNIT = /\d\s?(?:m|km|%|°|ημέρ)/u;
  for (const s of SOURCES) for (const t of [s.title, s.what, s.cadenceNote ?? '']) assert.doesNotMatch(t, UNIT, `${s.key}: «${t}»`);
});
