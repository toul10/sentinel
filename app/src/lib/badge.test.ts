/**
 * Φύλακας των ΤΡΙΩΝ ΛΕΞΙΛΟΓΙΩΝ (τύπος πηγής · διαθεσιμότητα · ετοιμότητα) και του κανόνα
 * μηδέν/κενό/άγνωστο — ia_plan 02.
 *
 * ΜΟΝΑΔΙΚΟ ΕΠΙΠΕΔΟ, ΣΚΟΠΙΜΑ: καμία σελίδα δεν αποδίδει ακόμη `<Badge>` (η μετάβαση των call sites
 * είναι επόμενο βήμα). Ένας έλεγχος dist εδώ θα έβρισκε μηδέν badges και θα «περνούσε τυφλός».
 * Η μόνη σάρωση του src/ είναι ο RATCHET των παλιών παραλλαγών (§5): αναφέρει, και σπάει μόνο αν
 * ο αριθμός ΑΝΕΒΕΙ.
 *
 * Τρέξιμο (από app/, χωρίς build):  node --test src/lib/badge.test.ts
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, dirname, relative, basename } from 'node:path';
import { fileURLToPath } from 'node:url';
import * as B from './badge.ts';
import { SOURCE_EL as CATALOG_SOURCE_EL } from './reference/catalog.ts';

const SRC = join(dirname(fileURLToPath(import.meta.url)), '..');
const CSS = readFileSync(join(SRC, 'styles', 'app.css'), 'utf8');

// ── Αντίθεση WCAG 2.1 (ιδιωτικό αντίγραφο: το import του design.test.ts θα ξανάτρεχε τα tests του) ──
const chan = (c: number) => (c / 255 <= 0.04045 ? c / 255 / 12.92 : ((c / 255 + 0.055) / 1.055) ** 2.4);
function lum(hex: string): number {
  const h = hex.replace('#', '');
  const p = h.length === 3 ? h.split('').map((x) => x + x) : (h.match(/../g) as string[]);
  const [r, g, b] = p.map((x) => parseInt(x, 16));
  return 0.2126 * chan(r) + 0.7152 * chan(g) + 0.0722 * chan(b);
}
const contrast = (a: string, b: string) => {
  const x = lum(a), y = lum(b);
  return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
};
const token = (name: string) => {
  const m = new RegExp(`--${name}\\s*:\\s*(#[0-9a-fA-F]{3,6})`).exec(CSS);
  return m?.[1];
};

// ── 1. Τα λεξιλόγια είναι ΚΛΕΙΣΤΑ και ΧΩΡΙΣΤΑ ─────────────────────────────────────────────────

test('λεξιλόγια: έξι κατηγορίες πηγής, πέντε διαθεσιμότητας, έξι ετοιμότητας — όχι μία παραπάνω', () => {
  assert.deepEqual([...B.SOURCE_CLASSES].sort(),
    ['derived', 'in_situ', 'meteorology', 'model', 'official', 'satellite']);
  // 2026-09-13 — owner 2026-09-13 production closure: η διαθεσιμότητα γίνεται ΕΞΙ τιμές. Προστέθηκε το
  // NO_CURRENT_OBSERVATION («Καμία τρέχουσα παρατήρηση, η πηγή λειτουργεί»): ο δορυφόρος που παρέδωσε
  // αρχείο χωρίς έγκυρη ανάκτηση (σύννεφο/βροχή/μάσκα) δεν είναι ούτε STALE ούτε UNAVAILABLE. Το
  // λεξιλόγιο μένει ΚΛΕΙΣΤΟ — μία ακόμη τιμή σπάει αυτή τη γραμμή όπως πριν.
  // 2026-12-22 (D-60): έφυγε το PRE_DEPLOYMENT, η κατάσταση του δικού μας σταθμού.
  assert.deepEqual([...B.AVAILABILITY], ['CURRENT', 'STALE', 'UNAVAILABLE', 'NO_CURRENT_OBSERVATION', 'NOT_MEASURED']);
  assert.deepEqual([...B.READINESS], ['READY', 'SHADOW', 'RESEARCH', 'DESCRIPTIVE', 'BLOCKED', 'REJECTED']);
  for (const v of B.SOURCE_CLASSES) {
    assert.ok(B.SOURCE_EL[v] && B.SOURCE_EN[v] && B.SOURCE_COLOR[v], `κατηγορία ${v} χωρίς ετικέτα ή χρώμα`);
  }
  assert.equal(B.SOURCE_EL.satellite, 'Παρατήρηση δορυφόρου', 'ο δορυφόρος γράφει «Παρατήρηση δορυφόρου» παντού (§5.6)');
  // D-68: μια ετικέτα κάθεται δίπλα σε πρόταση, άρα γράφεται όπως η πρόταση, με πεζά.
  const shown = [...Object.values(B.SOURCE_EL), ...Object.values(B.SOURCE_EL_COMPACT), ...Object.values(B.AVAIL).map((a) => a.label), B.THIRD_PARTY_EL, ...Object.values(B.PRODUCT_EL)];
  assert.deepEqual(shown.filter((s) => /\p{Lu}{2}/u.test(s.replace(/L3S|L4|REP/g, ''))), [], 'ετικέτα με κεφαλαία');
  assert.ok(!Object.values(B.SOURCE_EL).some((s) => /IN-SITU/.test(s)), 'το «IN-SITU» δεν εμφανίζεται δημόσια');
});

test('διαθεσιμότητα ≠ ετοιμότητα: ούτε κοινό token, ούτε κοινή ετικέτα, ούτε κοινή κλάση CSS', () => {
  const av = new Set<string>(B.AVAILABILITY), rd = new Set<string>(B.READINESS);
  assert.deepEqual([...av].filter((x) => rd.has(x)), [], 'κοινό token');
  const avLabels = new Set(Object.values(B.AVAIL).map((a) => a.label));
  const rdLabels = [...Object.values(B.READY).map((r) => r.short), ...Object.values(B.READINESS_TOPICS).map((t) => t.label)];
  assert.deepEqual(rdLabels.filter((l) => avLabels.has(l)), [], 'κοινή ετικέτα');
  const a = B.render({ kind: 'availability', value: 'UNAVAILABLE', reason: 'η κλήση απέτυχε' });
  const r = B.render({ kind: 'readiness', topic: 'oxygen' });
  assert.ok(a.cls.every((c) => !r.cls.includes(c)), 'κοινή κλάση ανάμεσα σε availability και readiness');
  assert.notEqual(a.sr, r.sr, 'ο screen reader δεν ξεχωρίζει τους δύο άξονες');
});

test('η συντομογραφία του /data είναι ΙΣΗ με το SOURCE_EL του καταλόγου (μία διατύπωση, όχι δύο)', () => {
  assert.deepEqual(B.SOURCE_EL_COMPACT, CATALOG_SOURCE_EL);
});

// ── 2. Αποφάσεις owner 2026-09-13 — αυτολεξεί ────────────────────────────────────────────────

test('ετοιμότητα: οι αποφάσεις του owner αποδίδονται ΑΥΤΟΛΕΞΕΙ', () => {
  const t = B.READINESS_TOPICS;
  assert.deepEqual([t.bgc_local.value, t.bgc_local.label], ['REJECTED', 'NO LOCAL SKILL']);
  assert.equal(t.river_response.value, 'BLOCKED');
  assert.equal(t.river_response.sublabel,
    'NOT YET TESTED · PREDICTOR VALIDATED · PREPROCESSING PROTOCOL FAILED BEFORE TARGET ACCESS');
  // 2026-12-26 (D-70): η δοκιμή σταμάτησε πριν κριθεί, άρα ούτε «τρέχει» ούτε «απορρίφθηκε».
  assert.deepEqual([t.sst_shadow.value, t.sst_shadow.sublabel], ['BLOCKED', 'PROSPECTIVE TRIAL STOPPED BEFORE VERDICT, NOT PUBLIC']);
  assert.deepEqual([t.phytoplankton.value, t.phytoplankton.label], ['RESEARCH', 'READY FOR MODEL RESEARCH']);
  assert.deepEqual([t.hab.value, t.hab.label], ['BLOCKED', 'BLOCKED ON TEMPORAL GROUND TRUTH']);
  assert.deepEqual([t.oxygen.value, t.oxygen.label], ['BLOCKED', 'BLOCKED ON DEPTH-AWARE GROUND TRUTH']);
  assert.equal(t.table2_insitu.value, 'DESCRIPTIVE');
  assert.match(t.chlorophyll.sublabel ?? '', /VALIDATED SAME-DAY SPATIAL CONTEXT/);
  // Και το badge τα τυπώνει — όχι μόνο το μητρώο τα κρατά.
  const html = B.badgeHtml({ kind: 'readiness', topic: 'river_response' });
  assert.match(html, /bdg-rd--BLOCKED/);
  assert.ok(html.includes(t.river_response.sublabel!), 'η υποετικέτα του River Response δεν τυπώνεται αυτολεξεί');
  for (const [k, v] of Object.entries(t)) assert.doesNotThrow(() => B.validate({ kind: 'readiness', topic: k as B.ReadinessTopic }), k);
});

// ── 3. Επικύρωση: τα λάθη σπάνε το build ─────────────────────────────────────────────────────

test('validate(): κάθε απαγορευμένος συνδυασμός ρίχνει σφάλμα', () => {
  const bad: [string, B.BadgeProps][] = [
    ['STALE χωρίς asOf', { kind: 'availability', value: 'STALE' }],
    ['STALE με άκυρο asOf', { kind: 'availability', value: 'STALE', asOf: 'χθες' }],
    ['UNAVAILABLE χωρίς λόγο', { kind: 'availability', value: 'UNAVAILABLE' }],
    ['NO_CURRENT_OBSERVATION χωρίς ημέρα', { kind: 'availability', value: 'NO_CURRENT_OBSERVATION' }],
    ['NOT_MEASURED χωρίς λόγο', { kind: 'availability', value: 'NOT_MEASURED', reason: '  ' }],
    ['καταργημένη κατάσταση του σταθμού (D-60)', { kind: 'availability', value: 'PRE_DEPLOYMENT' as B.Availability, reason: 'λόγος' }],
    ['λόγος που καθησυχάζει', { kind: 'availability', value: 'NOT_MEASURED', reason: 'το νερό είναι εντάξει' }],
    ['readiness χωρίς label', { kind: 'readiness', value: 'BLOCKED', label: '' }],
    ['readiness null', { kind: 'readiness', value: null as unknown as B.Readiness, label: 'X' }],
    ['καταργημένη ετικέτα', { kind: 'readiness', value: 'BLOCKED', label: 'BLOCKED BY MISSING PREDICTOR' }],
    ['καταργημένη ετικέτα (2)', { kind: 'readiness', value: 'SHADOW', label: 'SST nowcast' }],
    ['SHADOW με «πρόβλεψη»', { kind: 'readiness', value: 'SHADOW', label: 'SHADOW', sublabel: 'πρόβλεψη αύριο' }],
    ['θέμα με άλλη ετικέτα', { kind: 'readiness', topic: 'river_response', value: 'RESEARCH', label: 'READY FOR MODEL RESEARCH' }],
    ['product σε model', { kind: 'source', value: 'model', product: 'L4' }],
    ['thirdParty σε satellite', { kind: 'source', value: 'satellite', thirdParty: true }],
    ['from σε official', { kind: 'source', value: 'official', from: 'in_situ' }],
    ['with === value', { kind: 'source', value: 'model', with: 'model' }],
    ['άγνωστη κατηγορία', { kind: 'source', value: 'buoy' as B.SourceClass }],
    ['καταργημένο είδος «δοκιμαστικό» (D-60)', { kind: 'trial' } as unknown as B.BadgeProps],
  ];
  for (const [why, p] of bad) assert.throws(() => B.validate(p), undefined, `δεν έσπασε: ${why}`);

  const good: B.BadgeProps[] = [
    { kind: 'source', value: 'in_situ', thirdParty: true, detail: 'ΟΛΘ Α.Ε.' },
    { kind: 'source', value: 'satellite', product: 'L3S', detail: 'Copernicus SST' },
    { kind: 'source', value: 'satellite', with: 'model' },
    { kind: 'source', value: 'derived', from: 'official' },
    { kind: 'availability', value: 'STALE', asOf: '2026-08-31' },
    { kind: 'availability', value: 'UNAVAILABLE', reason: 'η κλήση στο build απέτυχε' },
    { kind: 'availability', value: 'NO_CURRENT_OBSERVATION', asOf: '2026-08-31' },
  ];
  for (const p of good) assert.doesNotThrow(() => B.validate(p), JSON.stringify(p));
});

test('δορυφόρος: «καμία τρέχουσα παρατήρηση» ΔΕΝ διαβάζεται ως βλάβη πηγής, ως παλιό ή ως μηδέν', () => {
  // owner 2026-09-13 production closure. Κείμενο, γλύφος και χρώμα διαφέρουν από ΚΑΙ τα δύο «αποτυχίας».
  const gap = B.AVAIL.NO_CURRENT_OBSERVATION;
  assert.match(gap.label, /^Καμία τρέχουσα παρατήρηση, η πηγή λειτουργεί$/);
  for (const other of ['UNAVAILABLE', 'STALE'] as const) {
    assert.notEqual(gap.label, B.AVAIL[other].label, `ίδια ετικέτα με ${other}`);
    assert.notEqual(gap.glyph, B.AVAIL[other].glyph, `ίδιος γλύφος με ${other}`);
    assert.notEqual(gap.fg.toLowerCase(), B.AVAIL[other].fg.toLowerCase(), `ίδιο χρώμα με ${other}`);
  }
  assert.doesNotMatch(gap.label, /ΜΗ ΔΙΑΘΕΣΙΜΟ|ΠΑΛΙΟ|ΒΛΑΒ|ΑΠΟΤΥΧ/i, 'η ετικέτα υπονοεί αποτυχία πηγής');
  const text = B.badgeHtml({ kind: 'availability', value: 'NO_CURRENT_OBSERVATION', asOf: '2026-08-31' }).replace(/<[^>]*>/g, '');
  assert.equal(text, 'Διαθεσιμότητα: ◐Καμία τρέχουσα παρατήρηση, η πηγή λειτουργεί ως 31 Αυγ 2026');
  // Κανένα ψηφίο εκτός από την ημερομηνία: η απουσία ανάκτησης δεν τυπώνεται ποτέ ως «0».
  assert.doesNotMatch(text.replace('31 Αυγ 2026', ''), /\d/, 'ψηφίο μέσα σε badge απουσίας ανάκτησης');
});

// ── 4. Όχι μόνο χρώμα (WCAG 1.4.1) και αντίθεση ≥ 4,5:1 (WCAG 1.4.3) ─────────────────────────

test('κάθε badge έχει ΚΕΙΜΕΝΟ και πρόθεμα άξονα για screen reader· η διαθεσιμότητα και ΣΧΗΜΑ', () => {
  const all: B.BadgeProps[] = [
    ...B.SOURCE_CLASSES.map((value) => ({ kind: 'source', value }) as B.BadgeProps),
    ...B.AVAILABILITY.map((value) => ({ kind: 'availability', value, asOf: '2026-08-31', reason: 'λόγος' }) as B.BadgeProps),
    ...B.READINESS.map((value) => ({ kind: 'readiness', value, label: B.READY[value].short }) as B.BadgeProps),
  ];
  for (const p of all) {
    const r = B.render(p);
    assert.ok(r.text.trim().length > 1, `${JSON.stringify(p)}: χωρίς κείμενο`);
    assert.ok(r.sr.trim().length > 1, `${JSON.stringify(p)}: χωρίς πρόθεμα άξονα`);
    assert.match(B.badgeHtml(p), /<span class="sr-only">/);
  }
  const glyphs = B.AVAILABILITY.map((v) => B.AVAIL[v].glyph);
  assert.equal(new Set(glyphs).size, glyphs.length, 'δύο καταστάσεις διαθεσιμότητας με τον ίδιο γλύφο');
  assert.ok(!glyphs.some((g) => /[✓✔✗✘]/.test(g)), 'κανένα ✓/✗ — είναι ετυμηγορία, όχι διαθεσιμότητα');
});

test('αντίθεση: κάθε χρώμα κειμένου badge ≥ 4,5:1 — μετρημένο, με πίνακα', () => {
  const grounds = { paper: token('paper')!, sand: token('sand')!, foam: token('foam')! };
  assert.ok(grounds.paper && grounds.sand && grounds.foam, 'λείπουν τα εδάφη από το :root');
  const rows: { axis: string; value: string; fg: string; bg: string; ratio: number }[] = [];
  for (const v of B.SOURCE_CLASSES) {
    const { fg, bg } = B.SOURCE_COLOR[v];
    rows.push({ axis: 'source', value: v, fg, bg, ratio: contrast(fg, bg) });
  }
  for (const v of B.AVAILABILITY) {
    const { fg, bg } = B.AVAIL[v];
    if (bg) rows.push({ axis: 'availability', value: v, fg, bg, ratio: contrast(fg, bg) });
    else {
      // Χωρίς fill: μετράται στο ΧΕΙΡΟΤΕΡΟ έδαφος.
      const [name, g] = Object.entries(grounds).sort((a, b) => contrast(fg, a[1]) - contrast(fg, b[1]))[0];
      rows.push({ axis: 'availability', value: v, fg, bg: `${g} (--${name})`, ratio: contrast(fg, g) });
    }
  }
  for (const v of B.READINESS) {
    rows.push({ axis: 'readiness', value: v, fg: B.READY[v].fg, bg: '#FFFFFF', ratio: contrast(B.READY[v].fg, '#FFFFFF') });
  }
  console.log('\n  ΑΝΤΙΘΕΣΗ BADGES\n' + rows.map((r) =>
    `  ${r.axis.padEnd(13)}${r.value.padEnd(16)}${r.fg} σε ${r.bg.padEnd(18)}${r.ratio.toFixed(2)}:1`).join('\n'));
  const bad = rows.filter((r) => r.ratio < 4.5).map((r) => `${r.axis} ${r.value}: ${r.ratio.toFixed(2)}:1`);
  assert.deepEqual(bad, [], bad.join('\n  '));
});

test('app.css: τα tokens της ενότητας BADGES είναι ΤΑ ΙΔΙΑ hex με το badge.ts (μία πηγή αλήθειας)', () => {
  const bad: string[] = [];
  const eq = (name: string, want: string | null) => {
    if (want === null) return;
    const got = token(name);
    if (!got) bad.push(`λείπει --${name}`);
    else if (got.toLowerCase() !== want.toLowerCase()) bad.push(`--${name}: css ${got} ≠ ts ${want}`);
  };
  for (const v of B.SOURCE_CLASSES) { eq(`src-${v}-fg`, B.SOURCE_COLOR[v].fg); eq(`src-${v}-bg`, B.SOURCE_COLOR[v].bg); }
  for (const v of B.AVAILABILITY) { eq(`av-${v.toLowerCase()}-fg`, B.AVAIL[v].fg); eq(`av-${v.toLowerCase()}-bg`, B.AVAIL[v].bg); }
  for (const v of B.READINESS) { eq(`rd-${v.toLowerCase()}-fg`, B.READY[v].fg); eq(`rd-${v.toLowerCase()}-edge`, B.READY[v].edge); }
  assert.deepEqual(bad, [], bad.join('\n  '));
  // Και κάθε κλάση που εκπέμπει το render() έχει κανόνα.
  const classes = new Set<string>(['bdg', 'bdg-g', 'bdg-t', 'bdg-p', 'bdg-d', 'bdg-s']);
  for (const v of B.SOURCE_CLASSES) classes.add(`bdg-src--${v}`);
  for (const v of B.AVAILABILITY) classes.add(`bdg-av--${v}`);
  for (const v of B.READINESS) classes.add(`bdg-rd--${v}`);
  const orphan = [...classes].filter((c) => !new RegExp(`\\.${c}(?![\\w-])`).test(CSS));
  assert.deepEqual(orphan, [], `κλάσεις badge χωρίς κανόνα: ${orphan.join(', ')}`);
});

// ── 5. Μηδέν, κενό, άγνωστο ──────────────────────────────────────────────────────────────────

/** ΑΝΕΞΑΡΤΗΤΗ λίστα από το `B.REASSURING`: αλλιώς ο έλεγχος θα επαλήθευε τον εαυτό του. */
const CALM = [/ασφαλ/i, /καθαρ/i, /ανοιχτ/i, /ανοικτ/i, /υγι[ήέ]/i, /εντάξει/i, /χωρίς κίνδυνο/i, /\bOK\b/i, /✓/, /\bsafe\b/i, /clean/i];

test('valueText(): 0 / — / Μη διαθέσιμο / Δεν μετριέται / Δεν εφαρμόζεται / Άγνωστο — κατά κανόνα', () => {
  assert.equal(B.valueText({ value: 0, complete: true, scope: 'σε 8 ζώνες' }).text, '0');
  assert.equal(B.valueText({ value: 2.5 }).text, '2,5', 'ελληνική υποδιαστολή');
  assert.equal(B.valueText({ value: -1.2 }).text, '−1,2', 'πρόσημο μείον τυπογραφικό');
  const d = B.valueText({ dash: true, reason: 'δεν υπάρχει ροή για να μετρηθεί' });
  assert.deepEqual([d.text, d.aria], ['—', 'δεν υπάρχει ροή για να μετρηθεί']);
  assert.equal(B.valueText({ absence: 'UNAVAILABLE', reason: 'η κλήση στο build απέτυχε' }).text, 'Μη διαθέσιμο');
  assert.equal(B.valueText({ absence: 'NOT_MEASURED', reason: 'κανένα όργανο στον πυθμένα' }).text, 'Δεν μετριέται');
  assert.equal(B.valueText({ absence: 'NOT_APPLICABLE' }).text, 'Δεν εφαρμόζεται');
  assert.equal(B.valueText({ absence: 'UNKNOWN' }).text, 'Άγνωστο');

  // ΚΑΜΙΑ ΣΙΩΠΗΛΗ ΕΠΙΣΤΡΟΦΗ ΜΗΔΕΝ
  assert.throws(() => B.valueText({ value: 0 }), undefined, 'μηδέν χωρίς πλήρη πηγή και πεδίο');
  assert.throws(() => B.valueText({ value: 0, complete: true }), undefined, 'μηδέν χωρίς πεδίο');
  assert.throws(() => B.valueText({ value: Number.NaN }), undefined, 'NaN ως τιμή');
  assert.throws(() => B.valueText({ value: null } as unknown as B.ValueState), undefined, 'null χωρίς απουσία');
  assert.throws(() => B.valueText({ dash: true, reason: '' }), undefined, '«—» χωρίς λόγο');
  assert.throws(() => B.valueText({ absence: 'UNAVAILABLE' }), undefined, '«Μη διαθέσιμο» χωρίς λόγο');
  assert.throws(() => B.valueText({ absence: 'NOT_MEASURED', reason: 'άρα καθαρό' }), undefined, 'λόγος που καθησυχάζει');
});

test('καμία μορφή απουσίας, κανένα υπόμνημα και καμία ετικέτα δεν υπονοεί ασφαλές/ανοιχτό/καθαρό/υγιές/εντάξει', () => {
  const outputs = [
    ...Object.values(B.ABSENCE_EL),
    B.valueText({ value: 0, complete: true, scope: 'σε 8 ζώνες' }).text,
    B.valueText({ dash: true, reason: 'x' }).text,
    ...Object.values(B.AVAIL).flatMap((a) => [a.label, a.gloss, a.glyph]),
    ...Object.values(B.READY).flatMap((r) => [r.short, r.gloss]),
    ...Object.values(B.READINESS_TOPICS).flatMap((t) => [t.label, t.sublabel ?? '', t.topic]),
    ...(['source', 'availability', 'readiness'] as const).flatMap((ax) => B.legendItems(ax).flatMap((i) => [i.html, i.gloss])),
  ];
  const bad = outputs.flatMap((o) => CALM.filter((re) => re.test(o)).map((re) => `«${o}» ~ ${re}`));
  assert.deepEqual(bad, [], bad.join('\n  '));
  // Το υπόμνημα δεν φέρνει αριθμό οθόνης (check:numbers).
  for (const ax of ['source', 'availability', 'readiness'] as const) {
    for (const i of B.legendItems(ax)) assert.doesNotMatch(i.gloss, /\d/, `υπόμνημα ${ax}/${i.value} με ψηφίο`);
  }
});

test('badgeHtml(): escape, και κανένα « · » ως κείμενο ανάμεσα σε ετικέτα και λεπτομέρεια', () => {
  const h = B.badgeHtml({ kind: 'source', value: 'model', detail: '<b>κελί</b> "x"' });
  assert.ok(!h.includes('<b>'), 'χωρίς escape');
  assert.ok(h.includes('&lt;b&gt;κελί&lt;/b&gt; &quot;x&quot;'));
  const text = B.badgeHtml({ kind: 'source', value: 'in_situ', thirdParty: true, detail: 'ΟΛΘ Α.Ε.' }).replace(/<[^>]*>/g, '');
  assert.equal(text, 'Πηγή: Μέτρηση τρίτου ΟΛΘ Α.Ε.');
  assert.match(CSS, /\.bdg-d::before\{[^}]*content:/, 'ο διαχωριστής ζωγραφίζεται από το CSS');
});

// ── 6. RATCHET: οι ασυνεπείς παλιές παραλλαγές badge ΜΟΝΟ ΜΕΙΩΝΟΝΤΑΙ ─────────────────────────

/**
 * Οι παραλλαγές του ia_plan 02 §iii («Σημερινές ασυνεπείς παραλλαγές»): ίδια κατηγορία πηγής, έως
 * πέντε χρώματα και τρεις διατυπώσεις. ΜΕΤΡΑΕΙ:
 *   (α) markup — `class="…"` (και σε template strings) με token παλιού badge, `class:list={['cls'|'sat', …`,
 *       και το popup `class="pv">ΕΠΙΣΗΜΟ` του χάρτη (τα άλλα `.pv` είναι σημειώσεις, όχι πηγή)·
 *   (β) κανόνες CSS — στο app.css και στα scoped `<style>` — που ορίζουν αυτές τις κλάσεις.
 * ΔΕΝ μετράει: `.tag.open` (δεν είναι κλάση πηγής — γίνεται πρόζα).
 */
export function legacyBadgeHits(): { file: string; markup: number; css: number }[] {
  const walk = (d: string): string[] => readdirSync(d).flatMap((n) => {
    const p = join(d, n);
    return statSync(p).isDirectory() ? walk(p) : [p];
  });
  const SKIP = new Set(['badge.ts', 'Badge.astro', 'BadgeLegend.astro']);
  const LEGACY_SEL = /(?<![\w-])\.(cls|mdl|tag|model-chip|mes|src|prod|sat)(?![\w-])/;
  const legacyTokens = (t: string[]) => {
    const s = new Set(t);
    if (s.has('cls') || s.has('mdl') || s.has('model-chip') || s.has('mes') || s.has('src')) return true;
    if (s.has('sat') && t.every((x) => x === 'sat' || x === 'withmodel')) return true;
    if (s.has('prod') && (s.has('obs') || s.has('ana') || s.has('insitu'))) return true;
    if (s.has('tag') && (s.size === 1 || s.has('model') || s.has('mod') || s.has('sat') || s.has('meas'))) return true;
    return false;
  };
  const out: { file: string; markup: number; css: number }[] = [];
  for (const f of walk(SRC)) {
    if (!/\.(astro|ts|css)$/.test(f) || f.endsWith('.test.ts') || SKIP.has(basename(f))) continue;
    const text = readFileSync(f, 'utf8');
    let markup = 0, css = 0;
    let sheet = f.endsWith('.css') ? text : [...text.matchAll(/<style\b[^>]*>([\s\S]*?)<\/style>/g)].map((m) => m[1]).join('\n');
    const body = f.endsWith('.css') ? '' : text.replace(/<style\b[^>]*>[\s\S]*?<\/style>/g, '');
    for (const m of body.matchAll(/\bclass="([^"]*)"/g)) if (legacyTokens(m[1].trim().split(/\s+/))) markup++;
    for (const m of body.matchAll(/\bclass:list=\{\[\s*'([\w-]+)'/g)) if (['cls', 'sat', 'tag', 'mdl', 'src', 'mes'].includes(m[1])) markup++;
    markup += [...body.matchAll(/\bclass="pv">\s*ΕΠΙΣΗΜΟ/g)].length;
    sheet = sheet.replace(/\/\*[\s\S]*?\*\//g, '');
    for (const m of sheet.matchAll(/([^{}]+)\{[^{}]*\}/g)) {
      const sel = m[1].trim();
      if (!sel.startsWith('@') && LEGACY_SEL.test(sel)) css++;
    }
    if (markup || css) out.push({ file: relative(SRC, f), markup, css });
  }
  return out;
}

/**
 * ΒΑΣΗ ΤΟΥ RATCHET — μετρημένη 2026-09-13 στο working tree (πριν τη μετάβαση των call sites).
 * Η μετάβαση προς `<Badge>` ΚΑΤΕΒΑΖΕΙ αυτόν τον αριθμό· όποιος τον κατεβάσει, τον γράφει εδώ.
 * Ποτέ δεν ανεβαίνει: μια νέα `class="tag sat"` σε σελίδα σπάει το test.
 */
// 149 = markup 113 (method 32 · point 26 · climate 20 · history 16 · air 11 · data 2 · index 2 · map 2 ·
//       open-data 1 · status 1) + κανόνες CSS 36 (app.css 14 · scoped: point 5 · history 4 · air 3 ·
//       climate 3 · method 3 · open-data 2 · status 2).
// 2026-09-13 (ομάδα climate-history): −43 → 106. /climate markup 20 + css 3 και /history markup 16 +
//       css 4 έγιναν `<Badge kind="source">`· τα `.tag.open` του /history έγιναν απλή έμφαση.
// 2026-09-13 (ομάδα point-air): −45 → 61. /point markup 26 + css 5 και /air markup 11 + css 3 έγιναν
//       `<Badge kind="source">` (το προϊόν L3S/L4/REP μέσα στο ίδιο badge). Ο σαρωτής μετρούσε ήδη
//       λιγότερα: ταυτόχρονες μεταβάσεις άλλων ομάδων στο ίδιο δέντρο — αφαιρείται μόνο το δικό μας μερίδιο.
// 2026-09-13 (integrator method/point/air/climate/history): −47 → 14, ΜΕΤΡΗΜΕΝΟ. /method markup 32 + css 3
//       (ομάδα method) και τα 12 των index/data/map/open-data/status (άλλο workflow, ήδη στο δέντρο) βγαίνουν
//       0. Μένουν μόνο 14 κανόνες CSS στο app.css (ενότητα BADGES/legacy). Αν ανέβει ξανά, σπάει στην αλλαγή
//       που το ανέβασε — η βάση ΔΕΝ ξαναψηλώνει.
const LEGACY_BASELINE = 14;

test('RATCHET: οι παλιές παραλλαγές badge πηγής δεν αυξάνονται (αναφορά, όχι απαγόρευση)', () => {
  const hits = legacyBadgeHits();
  const total = hits.reduce((s, h) => s + h.markup + h.css, 0);
  console.log(`\n  ΠΑΛΙΕΣ ΠΑΡΑΛΛΑΓΕΣ BADGE: ${total} (βάση ${LEGACY_BASELINE})\n` +
    hits.map((h) => `  ${h.file.padEnd(28)} markup ${String(h.markup).padStart(3)}  css ${String(h.css).padStart(3)}`).join('\n'));
  assert.ok(total > 0 || LEGACY_BASELINE === 0, 'ο σαρωτής δεν βρήκε τίποτα ενώ η βάση δεν είναι μηδέν — τυφλώθηκε');
  assert.ok(total <= LEGACY_BASELINE,
    `οι παλιές παραλλαγές badge ΑΝΕΒΗΚΑΝ: ${total} > ${LEGACY_BASELINE}. Χρησιμοποίησε <Badge> (components/Badge.astro)`);
  if (total < LEGACY_BASELINE) console.log(`  ↓ κατέβηκαν σε ${total}: χαμήλωσε το LEGACY_BASELINE στο badge.test.ts`);
});
