/**
 * «ΤΙ ΑΛΛΑΞΕ» (docs/50 D-63): μόνο γεγονότα με ημερομηνία, μέσα στο παράθυρο, μία γραμμή το καθένα.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { changes, CHANGE_WINDOW_DAYS, MAX_CHANGES, SEA_MIN_DAYS } from './changes.ts';
import { acts, thermaikosEvents } from '../reference/thermaikosEvents.ts';
import { conclusions, type Conclusion } from '../reference/conclusions.ts';
import { HOME } from '../regions.ts';

const HEAD = 'ada,issue_date,zone,act_type,reason_class,url';
const csv = (...rows: string[]) => [HEAD, ...rows].join('\n') + '\n';

test('acts: μία γραμμή ανά απόφαση, με όλες τις ζώνες της, μόνο μέσα στο παράθυρο', () => {
  const got = acts(csv(
    'Α1,2026-12-10,"ΧΑΛΑΣΤΡΑ",λήψη,toxic_phytoplankton,https://diavgeia.gov.gr/1',
    'Α1,2026-12-10,"ΑΓΓΕΛΟΧΩΡΙ, ΝΟΤΙΑ",λήψη,toxic_phytoplankton,https://diavgeia.gov.gr/1',
    'Α1,2026-12-10,ΧΑΛΑΣΤΡΑ,λήψη,toxic_phytoplankton,https://diavgeia.gov.gr/1',
    'Α2,2026-12-10,ΧΑΛΑΣΤΡΑ,άρση,n_a,https://diavgeia.gov.gr/2',
    'Α3,2026-11-20,ΧΑΛΑΣΤΡΑ,λήψη,biotoxin,https://diavgeia.gov.gr/3',
    'Α4,2026-12-12,ΧΑΛΑΣΤΡΑ,παράταση,biotoxin,https://diavgeia.gov.gr/4',
  ), '2026-11-22', '2026-12-23');
  assert.deepEqual(got.map((a) => [a.ada, a.act, a.zones]), [['Α1', 'λήψη', ['ΧΑΛΑΣΤΡΑ', 'ΑΓΓΕΛΟΧΩΡΙ, ΝΟΤΙΑ']], ['Α2', 'άρση', ['ΧΑΛΑΣΤΡΑ']]]);
  assert.throws(() => acts('ada,zone\nΑ1,Χ\n', '2026-01-01', '2026-12-31'), /λείπει η στήλη issue_date/);
});

test('changes: η θάλασσα γράφεται μόνο αφού κρατήσει, και μόνο αν άρχισε μέσα στο παράθυρο', () => {
  const sea = (since: string | null, base = '2026-12-21T00:00:00Z', verdict = 'cold') => ({ topic: 'sea', since, base, verdict }) as unknown as Conclusion;
  const at = '2026-12-23T06:00:00Z';
  // Χωρίς ταβάνι: σε μήνα με τέσσερις νεότερες αποφάσεις η θάλασσα πέφτει έξω από τη λίστα, και ο κανόνας της δεν αλλάζει.
  const has = (c?: Conclusion) => changes(at, c, thermaikosEvents(at), Infinity).items.filter((x) => x.kind === 'sea');
  assert.deepEqual(has(sea('2026-12-11')), [{ kind: 'sea', date: '2026-12-11', verdict: 'cold' }]);
  assert.equal(has(sea('2026-12-20')).length, 0, `δύο ημέρες δεν είναι αλλαγή (όριο ${SEA_MIN_DAYS})`);
  assert.equal(has(sea('2026-12-19')).length, 1, 'τρεις ημέρες είναι');
  assert.equal(has(sea('2026-10-01')).length, 0, 'άρχισε πριν από το παράθυρο');
  assert.equal(has(sea(null)).length, 0);
  assert.equal(has(sea('2026-12-11', undefined, 'usual')).length, 0, '«συνηθισμένη» δεν είναι αλλαγή');
  assert.equal(has(undefined).length, 0);
});

test('changes: πάνω στα πραγματικά δεδομένα, σε κάθε μήνα του αρχείου, οι κανόνες κρατούν', () => {
  let full = 0;
  for (let y = 2016; y <= 2026; y++) for (let m = 1; m <= 12; m++) {
    const at = `${y}-${String(m).padStart(2, '0')}-28T12:00:00Z`;
    const { items, more, from, to } = changes(at, undefined, thermaikosEvents(at));
    assert.ok(items.length <= MAX_CHANGES);
    assert.ok(more === 0 || items.length === MAX_CHANGES, `${at}: κρύβει ${more} ενώ χωρούσαν`);
    assert.equal((Date.parse(to) - Date.parse(from)) / 86_400_000, CHANGE_WINDOW_DAYS);
    for (const c of items) assert.ok(c.date >= from && c.date <= to, `${at}: ${c.kind} της ${c.date} έξω από το παράθυρο`);
    assert.deepEqual(items.map((c) => c.date), items.map((c) => c.date).sort().reverse(), `${at}: όχι από το νεότερο`);
    if (items.length === MAX_CHANGES) full++;
  }
  assert.ok(full > 0, 'κανένας μήνας δεν γέμισε τη λίστα — το ταβάνι δεν δοκιμάστηκε');
});

test('changes: η σημερινή λίστα δεν χάνει την ένδειξη «ασυνήθιστα» που λέει η πρόταση', () => {
  const sea = conclusions(new Date(), HOME).find((c) => c.topic === 'sea')!;
  const { items, from } = changes(new Date().toISOString(), sea, thermaikosEvents(new Date().toISOString()));
  if (sea.since && sea.since >= from && (Date.parse(sea.base!) - Date.parse(sea.since)) / 86_400_000 + 1 >= SEA_MIN_DAYS && items.length < MAX_CHANGES) {
    assert.ok(items.some((c) => c.kind === 'sea'));
  }
});

test('changes: περιοχή χωρίς δικά της γεγονότα δείχνει μόνο τη θάλασσα, και γεγονός έξω από το παράθυρο δεν μπαίνει', () => {
  const at = '2026-12-23T06:00:00Z', sea = { topic: 'sea', since: '2026-12-11', base: '2026-12-21T00:00:00Z', verdict: 'warm' } as unknown as Conclusion;
  assert.deepEqual(changes(at, sea).items, [{ kind: 'sea', date: '2026-12-11', verdict: 'warm' }]);
  assert.deepEqual(changes(at).items, []);
  const old = { kind: 'episode', date: '2026-10-01', id: 'x', zones: ['Χ'], genera: [] } as const;
  assert.deepEqual(changes(at, undefined, [{ ...old, zones: ['Χ'], genera: [] }]).items, []);
});
