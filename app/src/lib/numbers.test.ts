/**
 * E3 — ο κανόνας του `docs/24` §0 ως test.
 *
 *   «Κάθε αριθμός στο dashboard έχει μια γραμμή σε αυτό το doc. Αν δεν έχει, δεν εμφανίζεται.»
 *
 * Μέχρι τώρα τον επέβαλλε άνθρωπος με grep. Εδώ τον επιβάλλει το `npm test`: σαρώνει το **χτισμένο**
 * `dist/`, βγάζει τους αριθμούς που ένας αναγνώστης διαβάζει ως **τιμή**, και ψάχνει τον καθένα στο
 * `docs/24-metrics-and-evidence.md`. Ό,τι δεν βρίσκεται → fail, με τον αριθμό, τη σελίδα, το
 * συμφραζόμενο και τι να κάνει ο άνθρωπος.
 *
 * ΓΙΑΤΙ ΔΕΝ ΠΙΑΝΕΙ ΚΑΘΕ «2»: ένα test που σπάει σε αριθμό πλοήγησης, σε έτος ή σε κάθε κελί ενός
 * πίνακα 39 ετών είναι test που κάποιος σβήνει — και τότε δεν φυλάει τίποτα. Ελέγχονται οι αριθμοί
 * που **διαβάζονται ως ισχυρισμός**: τιμές καρτών, αριθμοί με μονάδα, με δεκαδικό κόμμα, με πρόσημο.
 * Οι κανόνες, με τον λόγο του καθενός, ζουν στο `app/scripts/check_numbers.mjs`.
 *
 * ΠΟΥ ΚΟΥΜΠΩΝΕΙ ΜΕ ΤΑ ΑΛΛΑ TESTS: τα `reference/method.test.ts` και `reference/patterns.test.ts`
 * κλειδώνουν τις **τιμές των CSV** πάνω στους αριθμούς του §2. Αυτό εδώ κλειδώνει την **οθόνη** πάνω
 * στο doc. Μαζί κλείνουν τον κύκλο: CSV → doc → σελίδα.
 *
 * Τρέξιμο (από app/):  npm test        (το `pretest` χτίζει πρώτα)
 *                      node scripts/check_numbers.mjs --ignored   για calibration
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, writeFileSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import {
  run, check, chunks, docIndex, section2, decimalsOf, toNumber, report, summary, entryFor,
  SKIP_CONTEXT, distPages, matches, DOC,
} from '../../scripts/check_numbers.mjs';
import { ALLOWLIST, DEBT } from '../../scripts/numbers-allowlist.mjs';
import { parseNumber, parseClaimValue, ruleCheck } from './claims/numparse.mjs';
import { claimElements } from './claims/extract.mjs';
import { checkClaims, validateEntry, section2Ids, reportClaim } from './claims/check.mjs';
import { findNumbers } from './claims/numparse.mjs';
import { CLAIMS, NOT_RENDERED } from './claims/registry.mjs';
import { mergeSweep, ROOT } from './claims/readers.mjs';

// ── βοηθητικό: συνθετική σελίδα σε προσωρινό αρχείο ─────────────────────────
function writeTmp(html: string): string {
  const f = join(mkdtempSync(join(tmpdir(), 'numbers-test-')), 'index.html');
  writeFileSync(f, html);
  return f;
}

// ── 1. Ο μηχανισμός: τι μετράει ως αριθμός και πότε ταιριάζει ────────────────

test('ελληνική στίξη: υποδιαστολή για δεκαδικά, τελεία για χιλιάδες (docs/24 §5.5)', () => {
  assert.equal(toNumber('1.052'), 1052);
  assert.equal(toNumber('0,492'), 0.492);
  assert.equal(toNumber('10.000'), 10000);
  assert.equal(decimalsOf('0,492'), 3);
  assert.equal(decimalsOf('1.052'), 0);
});

test('ο parser δίνει chunks με τη μονάδα τους: η κάρτα «+0,492 °C/δεκαετία» είναι ΕΝΑ κείμενο', () => {
  const cs = chunks('<div class="card"><div class="v">+0,492<span class="u">°C/δεκαετία</span></div></div>');
  assert.equal(cs.length, 1);
  assert.equal(cs[0].text, '+0,492°C/δεκαετία');
  assert.equal(cs[0].tag, 'div');
});

test('ο parser δεν διαβάζει αριθμούς από attributes, style ή script', () => {
  const cs = chunks('<style>.a{width:9999px}</style><svg viewBox="0 0 960 280"><path d="M1.0,9.1"/></svg><p>κείμενο 5</p>');
  assert.deepEqual(cs.map((c) => c.text), ['κείμενο 5']); // ούτε 9999, ούτε 960, ούτε 1.0
});

test('τα HTML entities αποκωδικοποιούνται ΠΡΙΝ τη σάρωση — αλλιώς το &#8212; διαβάζεται «8212»', () => {
  const cs = chunks('<p>&#8212; 12,5 &micro;g/L</p>');
  assert.equal(cs[0].text, '— 12,5 µg/L');
});

test('το §2 απομονώνεται από τις «## 2.» ως «## 3.», και το ευρετήριο αγνοεί paths και παραπομπές', () => {
  const md = '## 2. Α\n- Το νούμερο: **+0,492 °C**, `a7_climatology_1991_2020.csv`, docs/21 §4.5\n\n## 3. Β\n- 777\n';
  const values = docIndex(section2(md)).map((d) => d.value);
  assert.deepEqual(values, [0.492]); // ούτε 1991, ούτε 2020, ούτε 7, ούτε 21, ούτε 4.5
  assert.ok(docIndex(md).some((d) => d.value === 777)); // όλο το doc τα βλέπει όλα
});

test('ΑΥΣΤΗΡΗ ΑΚΡΙΒΕΙΑ: η γενική σάρωση δεν στρογγυλοποιεί — «1» ΔΕΝ τεκμηριώνεται από «0,840»', () => {
  // ΑΛΛΑΓΗ ΚΛΕΙΔΩΜΕΝΗΣ ΑΠΟΦΑΣΗΣ — owner 2026-09-13 production closure (docs/24 §2.106).
  // ΗΤΑΝ: «ταίριασμα στην πιο χοντρή ακρίβεια· το §5.2 κανόνας 6 επιτρέπει +1,87 → «+1,9» και
  // 49,7 → «50»». Ο ίδιος κανόνας δούλευε και ανάποδα («1» ← «0,840», «28,5» ← άσχετο «29») και
  // ο owner τον απέρριψε ως τελικό επιστημονικό φύλακα. Η στρογγυλοποίηση ακριβέστερης τιμής
  // επιτρέπεται πλέον ΜΟΝΟ μέσω ισχυρισμού του μητρώου (δες το επόμενο test) — ο φύλακας δεν
  // χαλαρώνει, μεταφέρεται εκεί όπου υπάρχει αναμενόμενη τιμή και ρητός κανόνας.
  const lit = (s: string) => ({ value: Math.abs(toNumber(s)), decimals: decimalsOf(s) });
  assert.ok(!matches(lit('1'), lit('0,840')), '«1» ΔΕΝ τεκμηριώνεται από «0,840» (πιο χοντρή οθόνη)');
  assert.ok(!matches(lit('0,980'), lit('1')), '«0,980» ΔΕΝ τεκμηριώνεται από «1» (λιγότερο ακριβές doc)');
  assert.ok(!matches(lit('1,9'), lit('1,87')), '«+1,9» δεν περνά πια από τη γενική σάρωση — θέλει ισχυρισμό');
  assert.ok(!matches(lit('50'), lit('49,7')), '«50» δεν περνά πια από τη γενική σάρωση — θέλει ισχυρισμό');
  assert.ok(!matches(lit('28,5'), lit('29')), 'το «28,5 °C» της αρχικής περνούσε από ένα άσχετο «29»');
  assert.ok(matches(lit('0,84'), lit('0,840')), 'τελικό μηδενικό δεν είναι πληροφορία: «0,84» ↔ «0,840»');
  assert.ok(matches(lit('1.052'), lit('1.052')), 'ίδια τιμή, ίδια ακρίβεια');
  assert.ok(!matches(lit('0,84'), lit('0,841')), '«0,84» ΔΕΝ είναι το «0,841» στη γενική σάρωση');
});

// ── 1β. Ο parser και οι κανόνες των ισχυρισμών (owner 2026-09-13 production closure) ──────────

test('ισχυρισμοί: ελληνική στίξη, χιλιάδες, αρνητικά (U+2212 και ASCII), εύρη', () => {
  assert.deepEqual(parseNumber('22.068'), { lit: '22.068', value: 22068, decimals: 0, pm: false });
  assert.equal(parseNumber('0,840').value, 0.84);
  assert.equal(parseNumber('0,840').decimals, 3);
  assert.equal(parseNumber('−0,192').value, -0.192, 'τυπογραφικό μείον U+2212');
  assert.equal(parseNumber('-999').value, -999, 'ASCII μείον');
  assert.equal(parseNumber('+3,5').value, 3.5);
  assert.throws(() => parseNumber('1.23'), /ελληνική στίξη/, '«1.23» δεν είναι ελληνική γραφή αριθμού');

  const r1 = parseClaimValue('42–66');
  assert.equal(r1.kind, 'range');
  assert.deepEqual([r1.lo.value, r1.hi.value], [42, 66]);
  const r2 = parseClaimValue('42 και 66');
  assert.deepEqual([r2.lo.value, r2.hi.value], [42, 66]);
  const r3 = parseClaimValue('7,20 – 8,55');
  assert.deepEqual([r3.lo.value, r3.hi.value, r3.hi.decimals], [7.2, 8.55, 2]);
  const r4 = parseClaimValue('1,29 - 6,09 km');
  assert.deepEqual([r4.lo.value, r4.hi.value], [1.29, 6.09], 'ASCII παύλα με κενά = διαχωριστικό, όχι πρόσημο');
  const r5 = parseClaimValue('−8,8…+3,5');
  assert.deepEqual([r5.lo.value, r5.hi.value], [-8.8, 3.5], 'κολλητό πρόσημο μένει πρόσημο');
  assert.equal(parseClaimValue('115 σειρές').n.value, 115);
  assert.throws(() => parseClaimValue('115 σειρές · 22.068 τιμές'), /δύο αριθμοί|locate/, 'δύο αριθμοί χωρίς locate = ασάφεια');
  assert.throws(() => parseClaimValue('καμία τιμή'), /κανένας αριθμός/);
});

test('ισχυρισμοί: κανόνες στρογγυλοποίησης — «0,84» ↔ 0,8401 (2 δεκαδικά) περνά, «1» ↔ 0,840 όχι', () => {
  const ok = (shown: string, exp: number, rule: object) => ruleCheck(parseNumber(shown), exp, rule).ok;
  assert.ok(ok('0,84', 0.8401, { decimals: 2 }), '«0,84» είναι το 0,8401 σε 2 δεκαδικά');
  assert.ok(!ok('0,85', 0.8401, { decimals: 2 }), '«0,85» ΔΕΝ είναι');
  assert.ok(!ok('1', 0.84, { decimals: 3 }), '«1» ΔΕΝ είναι το 0,840 όταν ο κανόνας λέει 3 δεκαδικά');
  assert.ok(!ok('0,8', 0.84, { decimals: 2 }), 'λάθος πλήθος δεκαδικών σπάει ακόμη κι αν η τιμή είναι κοντά');
  assert.ok(ok('6,3', 6.344, { decimals: 1 }), '«6,3 km» ↔ 6,344');
  assert.ok(ok('−0,11', -0.10646, { decimals: 2 }), 'αρνητικό με U+2212');
  assert.ok(ok('0,0000', 7.9e-21, { decimals: 4 }), 'αριθμητικό μηδέν float');
  assert.ok(ok('0,073', 0.0733, { decimals: 3 }));
  assert.ok(ok('0,125', 0.1245, { decimals: 3 }) && ok('0,124', 0.1245, { decimals: 3 }), 'ισοπαλία: και οι δύο φορές είναι σωστή στρογγυλοποίηση');
  // Πλήθος: ισότητα, όχι ανοχή ½.
  assert.ok(ok('419', 419, { decimals: 0 }));
  assert.ok(!ok('418', 419, { decimals: 0 }));
  assert.ok(ok('22.068', 22068, { decimals: 0 }));
  // Σημαντικά ψηφία και ανοχή.
  assert.ok(ok('2.500', 2478, { sig: 2 }));
  assert.ok(!ok('2.400', 2478, { sig: 2 }));
  assert.ok(ok('9,9', 10, { tolerance: 0.1 }));
  assert.ok(!ok('9,8', 10, { tolerance: 0.1 }));
  assert.equal(ruleCheck(parseNumber('5'), Number.NaN, { decimals: 0 }).ok, false, 'μη πεπερασμένη αναμενόμενη τιμή σπάει');
});

test('ισχυρισμοί: ο extractor βλέπει data-claim σε inline και block στοιχεία, με ετικέτα, χωρίς script', () => {
  const els = claimElements(`
    <script>var x = '<b data-claim="ghost">1</b>';</script>
    <p class="sub" data-claim="a b">Στο αρχείο των <b data-claim="c">419</b> αποφάσεων &amp; 8 ζώνες</p>
    <td class="num" data-claim="zone-km" data-claim-label="Κλειδί Ημαθίας"><span class="na">εκτός μητρώου</span></td>`);
  assert.deepEqual(els.map((e) => e.ids.join('+')), ['a+b', 'c', 'zone-km'], 'το script αγνοείται, το φωλιασμένο <b> βρίσκεται');
  assert.equal(els[0].text, 'Στο αρχείο των 419 αποφάσεων & 8 ζώνες');
  assert.equal(els[1].text, '419');
  assert.equal(els[2].label, 'Κλειδί Ημαθίας');
  assert.equal(els[2].text, 'εκτός μητρώου');
});

// Συνθετικό μητρώο για τα tests του ελέγχου — οι αναμενόμενες τιμές εδώ είναι του test, όχι της οθόνης.
const DOC_MIN = '## 2. Μ\n### 2.1 Δοκιμή\n- τίποτα\n\n## 3. Τ\n';
const fakeClaims = (exp: number | number[]) => [{
  id: 'demo-zones', unit: 'ζώνες', rule: { decimals: 0 }, docs24: '2.1',
  source: 'συνθετικό — μόνο για το test',
  pages: { '/test-claims': /σε (?<n>\d+) ζώνες/u },
  expected: () => exp,
}, {
  id: 'demo-km', unit: 'km', rule: { decimals: 1 }, docs24: '2.1',
  source: 'συνθετικό — μόνο για το test',
  pages: { '/test-claims': null },
  expected: (label?: string) => (label === 'Α' ? 6.344 : null),
}];

test('ισχυρισμοί: σωστή τιμή περνά· λάθος, ορφανό id, λείπον από σελίδα, άγνωστη σελίδα σπάνε', () => {
  const html = (n: string, extra = '') => `<p data-claim="demo-zones">ενεργοί περιορισμοί σε ${n} ζώνες</p>
    <table><tr><td data-claim="demo-km" data-claim-label="Α">6,3 km</td></tr>
    <tr><td data-claim="demo-km" data-claim-label="Β"><span class="na">εκτός μητρώου</span></td></tr></table>${extra}`;
  // Λατινικά paths: το μητρώο δέχεται μόνο μορφή πραγματικής διαδρομής (`/[a-z-]*`).
  const pages = (h: string) => [{ page: '/test-claims', file: writeTmp(h) }];

  const good = checkClaims({ pages: pages(html('8')), claims: fakeClaims(8), docText: DOC_MIN });
  assert.deepEqual(good.failures, [], 'σωστές τιμές, σωστοί κανόνες');
  assert.equal(good.checks, 3);

  const wrong = checkClaims({ pages: pages(html('7')), claims: fakeClaims(8), docText: DOC_MIN });
  assert.equal(wrong.failures.length, 1);
  assert.match(wrong.failures[0].why, /πλήθος 7 ≠ 8/);

  const orphan = checkClaims({ pages: pages(html('8', '<b data-claim="no-such-id">3</b>')), claims: fakeClaims(8), docText: DOC_MIN });
  assert.ok(orphan.failures.some((f) => /δεν υπάρχει στο μητρώο/.test(f.why)), 'ορφανό data-claim σπάει');

  const missing = checkClaims({ pages: pages('<p>σε 8 ζώνες</p>'), claims: fakeClaims(8), docText: DOC_MIN });
  assert.ok(missing.failures.some((f) => f.id === 'demo-zones' && /λείπει από τη σελίδα/.test(f.why)),
    'ισχυρισμός που έχασε το σήμα του από δηλωμένη σελίδα σπάει — αλλιώς ο έλεγχος θα περνούσε κενός');

  const elsewhere = checkClaims({
    pages: [...pages(html('8')), { page: '/elsewhere', file: writeTmp('<b data-claim="demo-zones">σε 8 ζώνες</b>') }],
    claims: fakeClaims(8), docText: DOC_MIN,
  });
  assert.ok(elsewhere.failures.some((f) => f.page === '/elsewhere' && /δεν δηλώνει το μητρώο/.test(f.why)));

  const noNumberExpected = checkClaims({
    pages: pages(html('8').replace('<span class="na">εκτός μητρώου</span>', '4,2 km')),
    claims: fakeClaims(8), docText: DOC_MIN,
  });
  assert.ok(noNumberExpected.failures.some((f) => /δεν έχουν τιμή/.test(f.why)), 'αριθμός εκεί που η πηγή δεν έχει τιμή σπάει');

  const badRow = checkClaims({ pages: pages(html('8')), claims: [{ ...fakeClaims(8)[0], docs24: '2.99' }, fakeClaims(8)[1]], docText: DOC_MIN });
  assert.ok(badRow.failures.some((f) => /§2\.99 δεν υπάρχει/.test(f.why)), 'γραμμή docs/24 που δεν υπάρχει σπάει');
});

test('ισχυρισμοί καλύπτουν τη γενική σάρωση ΜΟΝΟ στο ίδιο στοιχείο: «6,3 km» ↔ 6,344 περνά εκεί, όχι αλλού', () => {
  const html = `<table><tr><td data-claim="demo-km" data-claim-label="Α">6,3 km</td></tr></table>
    <p>Και σε άλλη πρόταση: 6,3 km από κάπου αλλού.</p>
    <p data-claim="demo-zones">σε 8 ζώνες</p>`;
  const r = check({ docText: DOC_MIN, pages: [{ page: '/test-claims', file: writeTmp(html) }], claims: fakeClaims(8) });
  assert.deepEqual(r.claimFailures, []);
  assert.ok(r.ok.some((x: { lit: string; where: string }) => x.lit === '6,3' && /ισχυρισμός demo-km/.test(x.where)));
  assert.deepEqual(r.failures.map((f: { lit: string }) => f.lit), ['6,3'],
    'ο ίδιος αριθμός έξω από το στοιχείο του ισχυρισμού δεν καλύπτεται');
});

test('τεκμηριωμένος αριθμός περνά· ίδιος αριθμός χωρίς γραμμή σπάει, και το μήνυμα λέει πού', () => {
  const doc = '## 2. Μ\n- **Το νούμερο.** μέσο **1,48 °C**, max **4,00 °C**\n\n## 3. Τ\n';
  const page = (v: string) => [{
    page: '/δοκιμή',
    file: writeTmp(`<div class="card"><div class="k">Spread</div><div class="v">${v}<span class="u">°C</span></div></div>`),
  }];
  assert.equal(check({ docText: doc, pages: page('1,48') }).failures.length, 0);
  const bad = check({ docText: doc, pages: page('3,71') });
  assert.equal(bad.failures.length, 1);
  assert.equal(bad.failures[0].lit, '3,71');
  assert.match(report(bad.failures[0]), /σελίδα \/δοκιμή/);
  assert.match(report(bad.failures[0]), /docs\/24 §2/);
});

test('οι εξαιρέσεις συμφραζομένων: κείμενο-ισοδύναμο, tooltip σειράς — και ΚΑΜΙΑ για «ζωντανή» ή «δοκιμαστική» κάρτα', () => {
  const doc = '## 2. Μ\n- τίποτα εδώ\n\n## 3. Τ\n';
  const html = `
    <div class="card trial-card live"><div class="k">ΔΟΚΙΜΑΣΤΙΚΟ</div><div class="r">50,6 mS/cm</div></div>
    <details><summary>Ο πίνακας όλων των ετών (κείμενο)</summary><p>1988: 61,5 ημέρες</p></details>
    <svg><title>ΜΟΝΤΕΛΟ — ετήσιος μέσος</title><rect><title>1988: 61,5 ημέρες</title></rect></svg>
    <table><tr><td class="num">94,3</td><td>ισχυρισμός 7,7 °C</td></tr></table>`;
  const r = check({ docText: doc, pages: [{ page: '/δοκιμή', file: writeTmp(html) }] });
  // Το 50,6 ΕΞΑΙΡΟΥΝΤΑΝ ως τις 2026-12-22 (τιμές του σταθμού). Χωρίς σταθμό, η εξαίρεση θα ήταν παραθυράκι (D-60).
  assert.deepEqual(r.failures.map((f) => f.lit), ['50,6', '7,7'],
    'ελέγχονται ο ισχυρισμός σε κελί χωρίς num και κάθε τιμή κάρτας, όποια κλάση κι αν φορά');
});

test('γυμνός ακέραιος + ουσιαστικό ποσότητας ΕΙΝΑΙ ισχυρισμός (`24` §2.54)', () => {
  // ΤΙ ΕΠΙΑΣΕ: ο κανόνας «χωρίς μονάδα/πρόσημο/δεκαδικό → πρόζα» έκρυβε 2.348 αριθμούς, και μέσα
  // του ζούσαν 93 γυμνοί ακέραιοι που είναι ισχυρισμοί: «τα 37 κελιά», «n = 11 δείγματα ΟΛΘ»,
  // «ο μέσος των 39 ετών». Η μονάδα τους είναι το ουσιαστικό δίπλα τους.
  const doc = '## 2. Μ\n- Το πλέγμα έχει **37 κελιά** και η σειρά **39 έτη**.\n\n## 3. Τ\n';
  const ok = check({
    docText: doc,
    pages: [{ page: '/δοκιμή', file: writeTmp('<p>Τα 37 κελιά είναι ΕΝΑ δείγμα· ο μέσος των 39 ετών.</p>') }],
  });
  assert.equal(ok.failures.length, 0, 'τεκμηριωμένα μετρήματα περνούν');

  const bad = check({
    docText: doc,
    pages: [{ page: '/δοκιμή', file: writeTmp('<p>Βρέθηκαν 214 δειγματοληψίες πυθμένα στα δεδομένα.</p>') }],
  });
  assert.deepEqual(bad.failures.map((x) => x.lit), ['214'],
    'αδήλωτο μέτρημα πρέπει να σπάει τον έλεγχο');

  // Το κατώφλι ≥ 2 κρατά έξω τον τρόπο γραφής, όχι ισχυρισμούς.
  // ΣΗΜΕΙΩΣΗ ΑΠΟ ΤΗ ΔΟΚΙΜΗ: το «0 ημέρες» ΔΕΝ είναι παράδειγμα εδώ — το `UNIT_AFTER` μετρά ήδη
  // την «ημέρα» ως ΜΟΝΑΔΑ, οπότε ελεγχόταν και πριν από αυτόν τον κανόνα. Το βρήκε το ίδιο το
  // σενάριό μου όταν απέτυχε, και μένει γραμμένο ώστε να μην ξαναγραφτεί λάθος παράδειγμα.
  const prose = check({
    docText: doc,
    pages: [{ page: '/δοκιμή', file: writeTmp('<p>Δεν έμεινε 1 σταθμός και δεν χάθηκε 1 δείγμα.</p>') }],
  });
  assert.equal(prose.failures.length, 0, 'το «1 σταθμός» είναι τρόπος γραφής, όχι μέτρημα');

  // Και ένας αριθμός χωρίς ΑΝΑΓΝΩΡΙΣΜΕΝΟ ουσιαστικό ποσότητας μένει πρόζα: ο κανόνας είναι
  // λίστα, όχι μαντεψιά. Το «214 προφίλ» ΔΕΝ πιάνεται — η λίστα δεν έχει «προφίλ» — και αυτό
  // είναι συνειδητό όριο, γραμμένο εδώ ώστε να μη θεωρηθεί ποτέ ότι ο κανόνας τα πιάνει όλα.
  const plain = check({
    docText: doc,
    pages: [{ page: '/δοκιμή', file: writeTmp('<p>Βρέθηκαν 214 προφίλ και το κείμενο αναφέρει 214.</p>') }],
  });
  assert.equal(plain.failures.length, 0, 'γυμνός αριθμός χωρίς αναγνωρισμένο ουσιαστικό δεν γίνεται ισχυρισμός');
});

test('το «κείμενο-ισοδύναμο» εξαιρεί ΤΗ ΣΕΙΡΑ, όχι ό,τι μπει μέσα του (`24` §2.54)', () => {
  const doc = '## 2. Μ\n- Η σειρά έχει **61,5** και **7** έτη.\n\n## 3. Τ\n';
  const html = `
    <details><summary>Ο πίνακας όλων των ετών (κείμενο)</summary>
      <p>1988: 61,5 ημέρες</p>
      <p>Το 2019 είναι το ψυχρότερο και το θερμότερο μέσα στα 7 έτη — δεν είναι κατάταξη.</p>
      <p>Το 2019 είναι το ψυχρότερο και το θερμότερο μέσα στα 9 έτη — δεν είναι κατάταξη.</p>
    </details>`;
  const r = check({ docText: doc, pages: [{ page: '/δοκιμή', file: writeTmp(html) }] });
  // Η γραμμή σειράς («1988: 61,5 ημέρες») μένει εξαιρεμένη· η ΠΡΟΤΑΣΗ ελέγχεται κανονικά, και
  // σπάει μόνο εκείνη που δεν έχει γραμμή στο §2.
  assert.deepEqual(r.failures.map((x) => x.lit), ['9'],
    'η πρόζα μέσα σε text-equivalent είναι ισχυρισμός· η γραμμή σειράς δεν είναι');
});

// ── 2. Οι λίστες εξαιρέσεων: χωρίς λόγο, δεν μπαίνει ────────────────────────

test('κάθε εγγραφή ALLOWLIST/DEBT φέρει σελίδα, αριθμό και ΛΟΓΟ', () => {
  for (const [name, list, field] of [['ALLOWLIST', ALLOWLIST, 'why'], ['DEBT', DEBT, 'note']] as const) {
    for (const e of list as { value?: string; match?: RegExp; context?: RegExp;
                              page: string; why?: string; note?: string }[]) {
      // ΔΥΟ ΜΟΡΦΕΣ ΕΓΓΡΑΦΗΣ, ΙΔΙΟΣ ΚΑΝΟΝΑΣ «ΧΩΡΙΣ ΛΟΓΟ ΔΕΝ ΜΠΑΙΝΕΙ».
      //   value  — ένας συγκεκριμένος αριθμός, όπως τυπώνεται.
      //   match  — μοτίβο, ΜΟΝΟ για αυτούσια παραθέματα τρίτου που αλλάζουν με κάθε ενημέρωση
      //            (π.χ. κύτταρα/L από απόφαση ΔΑΟΚ). Απαιτείται ΚΑΙ `context`: χωρίς αυτό το
      //            μοτίβο θα κάλυπτε κάθε αριθμό της σελίδας και η εξαίρεση θα γινόταν τρύπα.
      if (e.match) {
        assert.ok(e.match instanceof RegExp, `${name}: το «match» πρέπει να είναι RegExp`);
        assert.ok(e.context instanceof RegExp,
          `${name}: εγγραφή μοτίβου ΧΩΡΙΣ «context» θα έπιανε κάθε αριθμό της σελίδας`);
        assert.ok(e.value === undefined,
          `${name}: εγγραφή με «match» ΚΑΙ «value» — διάλεξε ένα, αλλιώς δεν ξέρεις ποιο ισχύει`);
      } else {
        assert.match(e.value ?? '', /^[+−±-]?[\d.,]+$/, `${name}: value «${e.value}» δεν είναι αριθμός όπως τυπώνεται`);
      }
      assert.match(e.page ?? '', /^(\/[a-z-]*|\*)$/, `${name} ${e.value ?? e.match}: λείπει ή είναι λάθος το page`);
      const reason = (e as Record<string, string>)[field] ?? '';
      assert.ok(reason.length >= 20, `${name} ${e.value ?? e.match} (${e.page}): χωρίς λόγο δεν μπαίνει — γράψε «${field}»`);
    }
  }
});

test('entryFor: η εγγραφή ταιριάζει με ή χωρίς πρόσημο, και μόνο στη σελίδα της', () => {
  const list = [{ value: '70', page: '/history', why: 'x'.repeat(20) }];
  assert.ok(entryFor(list, { lit: '±70', page: '/history' }));
  assert.ok(entryFor(list, { lit: '70', page: '/history' }));
  assert.equal(entryFor(list, { lit: '70', page: '/climate' }), undefined);
});

// ── 3. Ο ΚΑΝΟΝΑΣ, πάνω στο πραγματικό build ─────────────────────────────────

test('docs/24 §0: κάθε αριθμός της οθόνης έχει γραμμή στο docs/24', () => {
  const r = run();
  assert.ok(!r.fatal, r.fatal);

  // Το χρέος, οι εκτός-§2 και οι ξεπερασμένες εγγραφές τυπώνονται σε κάθε τρέξιμο, στο stderr ώστε
  // να μη θαφτούν στο buffer του node:test. Πράσινο test ≠ καθαρός λογαριασμός.
  const warn = summary(r);
  if (warn.includes('ΠΡΟΕΙΔΟΠΟΙΗΣΗ') || warn.includes('ΧΡΕΟΣ') || warn.includes('ΞΕΠΕΡΑΣΜΕΝΕΣ')) {
    process.stderr.write(`\n${warn}\n\n`);
  }

  // ΓΙΑΤΙ ΟΙ ΞΕΠΕΡΑΣΜΕΝΕΣ ΕΓΓΡΑΦΕΣ ΔΕΝ ΣΠΑΝΕ ΤΟ TEST: μια εγγραφή που δεν χρειάζεται πια είναι
  // αδρανής — δεν αφήνει κανέναν ατεκμηρίωτο αριθμό να περάσει. Αν έσπαγε, τότε το να γράψει κάποιος
  // τη γραμμή στο docs/24 (δηλαδή να κάνει το σωστό) θα κοκκίνιζε το build. Ακριβώς αυτή η πίεση
  // σβήνει τα tests. Μεγαλώνει η λίστα → αδύνατον· ξεχνιέται γραμμή μέσα της → μόνο ακαταστασία.
  assert.equal(
    r.failures.length, 0,
    `\n${r.failures.length} αριθμ(οί) σε σελίδα χωρίς γραμμή στο docs/24:\n${r.failures.map(report).join('\n')}`,
  );
  // (β) Οι σημασιολογικοί ισχυρισμοί (owner 2026-09-13 production closure): τιμή από το παραγόμενο
  // αρχείο, ρητός κανόνας, κάθε δηλωμένη σελίδα, κανένα ορφανό data-claim.
  assert.equal(
    r.claimFailures.length, 0,
    `\n${r.claimFailures.length} ισχυρισμ(οί) απέτυχαν:\n${r.claimFailures.map(reportClaim).join('\n')}`,
  );
});

test('ο έλεγχος τρέχει πάνω σε πραγματικές σελίδες, όχι σε άδειο dist', () => {
  const r = run();
  assert.ok(!r.fatal, r.fatal);
  assert.ok(r.ok.length + r.debt.length >= 150, `ελέγχθηκαν μόνο ${r.ok.length + r.debt.length} αριθμοί — μήπως το dist είναι ελλιπές;`);
  assert.ok(r.docCount2 > 300, `το §2 έδωσε μόνο ${r.docCount2} αριθμούς — μήπως άλλαξε η δομή του docs/24;`);
  // Κάθε ζεύγος (ισχυρισμός, σελίδα) ελέγχθηκε τουλάχιστον μία φορά — ένα μητρώο που δεν αγγίζει
  // σελίδα είναι αρχείο, όχι φύλακας.
  const pairs = CLAIMS.reduce((a, c) => a + Object.keys(c.pages).length, 0);
  assert.ok(r.claimChecks >= pairs, `μόνο ${r.claimChecks} έλεγχοι ισχυρισμών για ${pairs} ζεύγη ισχυρισμού–σελίδας`);
});

// ── 3β. Το μητρώο ισχυρισμών (owner 2026-09-13 production closure, docs/24 §2.106) ─────────────

test('μητρώο: κάθε ισχυρισμός έχει σχήμα, υπαρκτή γραμμή στο docs/24 §2 και υπολογίσιμη τιμή', () => {
  const ids2 = section2Ids(readFileSync(DOC, 'utf8'));
  const zoneNames = Object.keys(JSON.parse(readFileSync(join(ROOT, 'data', 'derived', 'zone_status.json'), 'utf8')).zones);
  assert.ok(CLAIMS.length >= 20, `μόνο ${CLAIMS.length} ισχυρισμοί`);
  assert.equal(new Set(CLAIMS.map((c) => c.id)).size, CLAIMS.length, 'διπλό id');
  for (const c of CLAIMS) {
    assert.deepEqual(validateEntry(c, ids2), [], `${c.id}`);
    const labels = c.id === 'zone-km' ? zoneNames : [undefined];
    for (const l of labels) {
      const v = c.expected(l);
      const vals = v === null ? [] : Array.isArray(v) ? v : typeof v === 'object' ? [v.value] : [v];
      for (const x of vals) assert.ok(Number.isFinite(x), `${c.id}${l ? ` (${l})` : ''}: μη πεπερασμένη αναμενόμενη τιμή ${x}`);
    }
  }
});

test('μητρώο: καμία αναμενόμενη τιμή γραμμένη ως literal — υπολογίζεται από το αρχείο', () => {
  // Αν κάποιος «διορθώσει» έναν ισχυρισμό γράφοντας `expected: () => 419`, ο έλεγχος θα γινόταν
  // σταθερά απέναντι σε σταθερά — ακριβώς το «33–57» που σάπισε στο /explore. Κάθε αριθμός ≥ 11
  // (οι μικροί συγκρούονται με lags, κατώφλια, μήνες) ή με δεκαδικά δεν επιτρέπεται στον κώδικα.
  const code = readFileSync(join(ROOT, 'app', 'src', 'lib', 'claims', 'registry.mjs'), 'utf8')
    .replace(/\/\*[\s\S]*?\*\//g, ' ').replace(/\/\/.*$/gm, ' ');
  const lits = new Set([...code.matchAll(/(?<![\w.])\d+(?:\.\d+)?(?![\w.])/g)].map((m) => Number(m[0])));
  for (const c of CLAIMS) {
    if (c.id === 'zone-km') continue;
    const v = c.expected();
    const vals = Array.isArray(v) ? v : typeof v === 'object' && v !== null ? [v.value] : [v];
    for (const x of vals) {
      if (Number.isInteger(x) && x < 11) continue;
      assert.ok(!lits.has(x), `${c.id}: η αναμενόμενη τιμή ${x} εμφανίζεται ως literal στο registry.mjs`);
    }
  }
});

test('σάρωση συγχώνευσης: η έξοδος του consolidate_events.py --sweep = ο πίνακας του analysis/hab/02', () => {
  // Ο ισχυρισμός «merge-sweep-range» τρέχει το εργαλείο· το 02 είναι η δημοσιευμένη μορφή του ίδιου
  // πίνακα. Αν αποκλίνουν, ένα από τα δύο είναι παλιό — και το «42–66» της οθόνης δεν έχει μία πηγή.
  const md = readFileSync(join(ROOT, 'analysis', 'hab', '02_event_definition.md'), 'utf8');
  const sec = md.slice(md.indexOf('### Σάρωση'));
  const table = [...sec.slice(0, sec.indexOf('\n\n*(')).matchAll(/^\|\s*\**(\d+)\**\s*\|\s*\**(\d+)\**\s*\|\s*\**(\d+)\**\s*\|\s*$/gm)]
    .map((m) => ({ gap: Number(m[1]), zone: Number(m[2]), gulf: Number(m[3]) }));
  assert.ok(table.length >= 2, 'ο πίνακας σάρωσης του analysis/hab/02 δεν βρέθηκε');
  assert.deepEqual(mergeSweep().rows, table);
});

test('ΖΗΤΗΘΗΚΑΝ, ΔΕΝ ΤΥΠΩΝΟΝΤΑΙ: αν τυπωθούν, χρειάζονται ισχυρισμό — ο φύλακας το λέει (dist)', () => {
  for (const n of NOT_RENDERED) {
    assert.ok(n.what.length > 10 && n.why.length > 20, `NOT_RENDERED χωρίς περιγραφή/λόγο: ${n.what}`);
    if (!n.guard) continue;
    const v = n.expected();
    assert.ok(Number.isInteger(v) && v > 99, `${n.what}: guard μόνο για αριθμό που δεν συγχέεται (${v})`);
    const lit = v.toLocaleString('el');
    const hits: string[] = [];
    for (const { page, file } of distPages()!) {
      for (const c of chunks(readFileSync(file, 'utf8'))) {
        if (findNumbers(c.text).some((x) => x.body === lit)) hits.push(`${page}: «${c.text.slice(0, 120)}»`);
      }
    }
    assert.deepEqual(hits, [], `«${lit}» (${n.what}) τυπώνεται χωρίς εγγραφή στο CLAIMS:\n  ${hits.join('\n  ')}`);
  }
});

test('ό,τι αλλάζει σε κάθε ανανέωση ζει σε δύο κουτιά, και η εξαίρεση δεν πιάνει τίποτα έξω από αυτά (dist)', () => {
  // 2026-12-23 (D-63), στη θέση του κανόνα για την κάρτα «Τελευταίες τιμές» που έφυγε. Το πρόβλημα ήταν το ίδιο: ένας
  // αριθμός που αλλάζει κάθε έξι ώρες περνούσε τη σάρωση μόνο αν κάποιος άσχετος αριθμός του §2 τύχαινε να είναι ίδιος —
  // άρα κάποια νύχτα θα μπλόκαρε το deploy. Το αντάλλαγμα κάθε εξαίρεσης είναι έλεγχος της τιμής έναντι του αρχείου:
  // `.cn` (αρχική) και `.cn-one` (σελίδα θέματος) στο `conclusions.test.ts`, `.daily` στο `charts.test.ts`.
  assert.equal(SKIP_CONTEXT.length, 2, 'νέα εξαίρεση θέλει δικό της αντάλλαγμα, γραμμένο εδώ');
  const hit = (classes: string) => SKIP_CONTEXT.some((r) => r.hit({ classes, text: '13,6 °C' } as never));
  for (const c of ['bare console cn', 'pt pt-say cn-one cn-w', 'pt-see daily ch ch-svg', 'pt rows fold in until daily until-now tw']) assert.ok(hit(c), `δεν πιάνει το «${c}»`);
  for (const c of ['pt pt-say', 'cn-one-old', 'facts', 'sts dg-d kvs', 'hs hs-grid', 'cn-src', 'card nval', 'daily-old', 'scn']) assert.ok(!hit(c), `πιάνει το «${c}», έξω από τα δύο κουτιά`);
  const where = (cls: string) => distPages()!.filter(({ file }) => new RegExp(`class="(?:[^"]* )?${cls}(?: [^"]*)?"`).test(readFileSync(file, 'utf8'))).map((p) => p.page).sort();
  assert.deepEqual([where('cn'), where('cn-one')], [['/'], ['/sea', '/weather']]);
  assert.ok(where('daily').every((p) => ['/sea', '/weather'].includes(p)) && where('daily').includes('/sea'), `κουτί .daily σε: ${where('daily')}`);
});

// ── 4. ΕΠΙΚΟΙΝΩΝΙΑ ΜΕ ΤΟΝ ΠΟΛΙΤΗ (`24` §2.64) ───────────────────────────────
//
// Έλεγχος επικοινωνίας επιστημονικής αβεβαιότητας, 2026-09-11. Τρία ευρήματα σοβαρότητας «οδηγεί
// σε λάθος ενέργεια πολίτη», όλα επαληθευμένα από το παραγόμενο dist/ πριν διορθωθούν.

test('dist/: το redirect του §5.4 φτάνει στη ΣΕΛΙΔΑ ΕΙΣΟΔΟΥ, όχι μόνο στο /status', () => {
  // ΤΙ ΕΠΙΑΣΕ: η ρίζα «κολύμβ» εμφανιζόταν σε **0** από τις 7 σελίδες περιεχομένου· το
  // `bathingwaterprofiles.gr` μόνο σε `/status` (9ο του nav) και `/open-data`. Ο πολίτης που
  // μπαίνει με το ερώτημα «μπορώ να κολυμπήσω;» έφευγε χωρίς να μάθει ότι η απάντηση υπάρχει
  // και είναι δημόσια — η σιωπή διαβαζόταν ως απόκρυψη.
  const home = distPages().find((p) => p.page === '/');
  assert.ok(home, 'δεν βρέθηκε η σελίδα εισόδου στο dist/');
  const html = readFileSync(home!.file, 'utf8');
  assert.match(html, /bathingwaterprofiles\.gr/,
    'η σελίδα εισόδου δεν παραπέμπει στην αρμόδια αρχή (§5.4: redirect-to-authority)');
  assert.match(html, /ΥΠΕΝ/, 'η παραπομπή δεν ονομάζει τον φορέα');
  assert.match(html, /κολύμπι|κολύμβ/,
    'η παραπομπή δεν χρησιμοποιεί τη λέξη που ψάχνει ο πολίτης — τότε δεν τη βρίσκει');
  // …και ΔΕΝ δίνει ετυμηγορία: το §5.4 απαγορεύει ρητά αυτές τις λέξεις.
  for (const w of ['κατάλληλο', 'ακατάλληλο', 'ασφαλές', 'μολυσμένο', 'υγιεινό']) {
    assert.doesNotMatch(html, new RegExp(w, 'i'), `η σελίδα εισόδου λέει «${w}» — §5.4`);
  }
});

test('dist/: κανένα μοντέλο σε ρήμα παρόντος με υποκείμενο τη θάλασσα (§5.2 κανόνας 5)', () => {
  // Ο κανόνας είναι δικός τους: «Το μοντέλο δίνει», όχι «η θάλασσα είναι». Παραβιαζόταν σε
  // ΤΡΕΙΣ σελίδες, με τον πιο διαβασμένο αριθμό του site (+0,88 °C).
  for (const { page, file } of distPages()) {
    const html = readFileSync(file, 'utf8');
    assert.doesNotMatch(html, /κόλπος είναι σήμερα/,
      `${page}: μοντέλο σε ρήμα παρόντος με υποκείμενο «ο κόλπος» — §5.2 κανόνας 5`);
  }
});

test('dist/: καμία αγγλική φράση-κλειδί στη σελίδα εισόδου', () => {
  // «Screening indicators από low-cost sensors» — τέσσερις αγγλικές λέξεις ακριβώς εκεί όπου ο
  // πολίτης ψάχνει «τι είναι τελικά αυτό».
  const home = distPages().find((p) => p.page === '/');
  const html = readFileSync(home!.file, 'utf8');
  for (const phrase of ['Screening indicators', 'low-cost sensors']) {
    assert.ok(!html.includes(phrase), `η σελίδα εισόδου γράφει «${phrase}» στα αγγλικά`);
  }
});
