/**
 * Η ΙΔΙΑ ΗΜΕΡΟΜΗΝΙΑ ΠΑΝΤΟΥ (docs/50 D-63): η λίστα των πηγών (/data) και η κατάσταση (/status) διαβάζουν το ίδιο `latestOf`.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { latestOf } from './latest.ts';
import { SOURCES } from './provenance.ts';
import { conclusions } from './conclusions.ts';
import { HOME } from '../regions.ts';
import { fmtDate } from '../ui/time.ts';
import { distPages } from '../../../scripts/check_numbers.mjs';

const now = new Date();

test('μία εγγραφή για κάθε πηγή που ανανεώνεται, και καμία για αρχείο', () => {
  assert.deepEqual(Object.keys(latestOf(now)).sort(), SOURCES.filter((s) => s.cadence !== 'archive').map((s) => s.key).sort());
});

test('μια τιμή λείπει ⇔ η πηγή λέγεται μη διαθέσιμη· και ό,τι σήμερα είναι νωπό σε 60 ημέρες δεν είναι', () => {
  const today = latestOf(now), later = latestOf(new Date(now.getTime() + 60 * 86_400_000));
  for (const [k, l] of Object.entries(today)) {
    if (l.iso === null) assert.equal(l.verdict.value, 'UNAVAILABLE', k);
    // Η Διαύγεια δεν παλιώνει: μια απόφαση ισχύει ως την επόμενη.
    if (k !== 'diavgeia') assert.notEqual(later[k].verdict.value, 'CURRENT', `${k}: νωπό και μετά από δύο μήνες`);
  }
});

test('όταν μια πρόταση μιλά, η πηγή της δεν λέγεται παλιά στην Κατάσταση', () => {
  const l = latestOf(now), key = { sea: 'sst', weather: 'icon-eu' } as const;
  for (const c of conclusions(now, HOME)) {
    if (!(c.topic in key) || !c.speaks) continue;
    const v = l[key[c.topic as keyof typeof key]].verdict.value;
    assert.equal(v, 'CURRENT', `${c.topic}: η αρχική μιλά, η Κατάσταση λέει ${v}`);
  }
});

test('το σχήμα της /status και η ετυμηγορία έχουν ένα όριο: πρόσφατη πηγή ⇒ η κουκκίδα μέσα στη ζώνη της', () => {
  let out = 0;
  for (let h = 0; h <= 24 * 40; h += 5) {
    for (const [k, l] of Object.entries(latestOf(new Date(now.getTime() + h * 3_600_000)))) {
      const inside = l.clock !== null && l.clock >= l.due;
      if (!l.late) assert.ok(inside, `${k}, ${h} ώρες μετά: λέγεται πρόσφατη με την κουκκίδα έξω από τη ζώνη`);
      if (!inside) { out++; assert.ok(l.late, `${k}, ${h} ώρες μετά: έξω από τη ζώνη και λέγεται πρόσφατη`); }
    }
  }
  assert.ok(out > 100, `${out} περιπτώσεις έξω από τη ζώνη — ο έλεγχος τυφλώθηκε`);
});

test('dist/: η νεότερη ημερομηνία κάθε πηγής είναι ίδια στο /data και στο /status', () => {
  const html = Object.fromEntries((distPages() ?? []).map((p) => [p.page, readFileSync(p.file, 'utf8')]));
  assert.ok(html['/data'] && html['/status'], 'χρειάζεται build στο dist/');
  const row = (page: string, id: string) => {
    const h = html[page], i = h.indexOf(`<li id="${id}"`);
    assert.ok(i > 0, `${page}: χωρίς γραμμή #${id}`);
    return h.slice(i, h.indexOf('</li>', i)).replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');
  };
  for (const [k, l] of Object.entries(latestOf(now))) {
    const day = l.iso ? fmtDate(l.iso.slice(0, 10)) : null;
    assert.ok(row('/data', `src-${k}`).includes(`${l.k}: ${day ?? 'δεν υπάρχει ακόμη'}`), `/data ${k}: δεν γράφει «${l.k}: ${day}»`);
    if (day) assert.ok(row('/status', k).includes(day), `/status ${k}: δεν γράφει ${day}`);
  }
});
