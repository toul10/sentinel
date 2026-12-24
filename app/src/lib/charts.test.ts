/**
 * Φύλακας ΕΝΤΙΜΟΤΗΤΑΣ ΓΡΑΦΗΜΑΤΩΝ στο ΧΤΙΣΜΕΝΟ dist/ (έλεγχος «visualisation», `24` §2.51).
 *
 * ΤΙ ΕΠΙΑΣΕ: στο `/history`, **8** τιμές διαλυμένου οξυγόνου με `qc='suspect'` (17,30–22,70 mg/L —
 * γνωστό ΣΥΣΤΗΜΑΤΙΚΟ σφάλμα μεθόδου, `80` §4.1) όριζαν μόνες τους τον άξονα y και στρίμωχναν τα
 * **76 πραγματικά** δείγματα (4,55–11,90) στο **36,2 %** του ύψους. Το σφάλμα έπαιρνε τα δύο τρίτα
 * της εικόνας, η μέτρηση το ένα τρίτο.
 *
 * ΓΙΑΤΙ ΣΤΟ dist/: ο ίδιος λόγος με το `a11y.test.ts` και το `check_numbers.mjs` — ό,τι βλέπει ο
 * αναγνώστης είναι το παραγόμενο SVG. Μια σταθερά στην πηγή δεν αποδεικνύει τι σχεδιάστηκε.
 *
 * ΓΙΑΤΙ ΕΛΕΓΧΕΙ ΣΥΜΠΕΡΙΦΟΡΑ ΚΑΙ ΟΧΙ ΥΠΑΡΞΗ: το επαναλαμβανόμενο εύρημα αυτού του ελέγχου, πέντε
 * φορές πια, είναι φύλακες που βεβαιώνουν ότι κάτι *υπάρχει* αντί για το ότι *κάνει* κάτι. Εδώ
 * μετριούνται οι ΠΡΑΓΜΑΤΙΚΕΣ ετικέτες του άξονα απέναντι στις ΠΡΑΓΜΑΤΙΚΕΣ τιμές των σημείων.
 *
 * ── ΤΑ ΚΛΕΙΔΙΑ ΓΕΩΜΕΤΡΙΑΣ ΑΝΤΙΚΑΤΑΣΤΑΘΗΚΑΝ ΣΥΝΕΙΔΗΤΑ (2026-09-13, UX audit mobile, ευρήματα 2–3) ──
 *
 * ΤΙ ΚΛΕΙΔΩΝΑΝ: `viewBox="0 0 520 230"` (band charts), `viewBox="0 0 960 250"` (covm/covy), PH 140 και
 * PLOT 190 σε μονάδες viewBox, ticks `font-size="10.5"`, λεζάντες `font-size="9.5"`. Ήταν ο ΤΡΟΠΟΣ
 * που τα tests έβρισκαν τα στοιχεία — και έγιναν ο λόγος που το ίδιο το πρόβλημα δεν διορθωνόταν:
 * το interim CSS της ίδιας ημέρας έγραφε ρητά «ΓΙΑΤΙ ΟΧΙ ΝΕΟ viewBox: η γεωμετρία είναι κλειδωμένη
 * από το charts.test.ts» και έβαλε `min-width` έως **1.205 px**, δηλαδή scroll τεσσάρων οθονών στο κινητό.
 * Ένα viewBox που κλιμακώνει κείμενο ΚΑΙ γεωμετρία μαζί ήταν ακριβώς η αιτία των 2,5–8,5 px κειμένου.
 *
 * ΤΙ ΚΛΕΙΔΩΝΕΤΑΙ ΤΩΡΑ — οι αναλλοίωτες που είχαν σημασία, όχι οι αριθμοί που τις υλοποιούσαν:
 *   • κανένα σταθερό πλάτος σε px: το `svg.ch-svg` χωρίς viewBox/width/height, κανένα `min-width`
 *     στα γραφήματα του `app.css`, περιθώρια ≤ ⅓ του στενότερου `.ch`·
 *   • κείμενο ≥ 11 px: κανένα `font-size` attribute, και το CSS σε rem ≥ 0,6875·
 *   • κάθε γράφημα `role="img"` + `<title>` + `aria-describedby` που δείχνει σε υπαρκτό id·
 *   • κανένα διπλό κείμενο (ούτε «κινητή» ούτε «desktop» εκδοχή): το πλήθος κειμένων ανά γράφημα
 *     είναι ΑΚΡΙΒΩΣ όσο πριν από το refactor·
 *   • τα πλήθη σημείων ανά γράφημα (στήλες, κουκκίδες, κορυφές καμπυλών, tooltips) ίδια με πριν —
 *     μετρημένα στο dist/ ΠΡΙΝ από την αλλαγή και γραμμένα εδώ με το χέρι.
 * Τα ευρήματα §2.51–§2.53 παρακάτω μένουν αυτούσια· άλλαξε μόνο ΠΩΣ διαβάζεται η γεωμετρία (ποσοστά
 * του κουτιού σχεδίασης αντί για μονάδες viewBox).
 *
 * ΠΡΟΣΟΧΗ ΣΤΑ ΠΛΗΘΗ: όταν αλλάξουν τα ΔΕΔΟΜΕΝΑ (π.χ. νέο έτος στο /climate),
 * το test σπάει σκόπιμα. Ενημέρωσε τον αριθμό μαζί με το CSV που τον άλλαξε — όχι για να περάσει.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { distPages } from '../../scripts/check_numbers.mjs';
import { THIN, textWidth, thin, thinEven } from './charts/frame.ts';
import { BAND, COLD, LINE, OBS, USUAL, WARM } from './charts/season.ts';
import { film } from './reference/film.ts';
import { seaSeason } from './reference/seaSeason.ts';
import { beaufort, weatherHours } from './reference/weather.ts';
import { HOME } from './regions.ts';
import { athens, dec, fmtDate, fmtDay } from './ui/time.ts';

const page = (name: string): string => {
  const p = distPages().find((x) => x.page === name);
  assert.ok(p, `δεν βρέθηκε η σελίδα ${name} στο dist/ — τρέξε npm run build`);
  return readFileSync(p.file, 'utf8');
};

const el = (s: string) => Number(s.replace(/\./g, '').replace(',', '.'));
const pct = (s: string) => Number(s.replace('%', ''));

/**
 * Το μπλοκ `<div class="ch">…</div>` ενός γραφήματος, από το id του `<title>` του. Μετρά βάθος `<div>`:
 * το SVG έχει ΦΩΛΙΑΣΜΕΝΑ `<svg>` (καμπύλες, άγκυρες), άρα ένα `[\s\S]*?</svg>` σταματά πολύ νωρίς.
 */
function chart(html: string, titleId: string): string {
  const i = html.indexOf(`<title id="${titleId}">`);
  assert.ok(i > 0, `δεν βρέθηκε το γράφημα ${titleId} στο dist/`);
  const from = html.lastIndexOf('<div class="ch"', i);
  const re = /<div\b|<\/div>/g;
  re.lastIndex = from;
  let depth = 0;
  for (let m; (m = re.exec(html));) {
    if (m[0] === '<div') depth++;
    else if (--depth === 0) return html.slice(from, re.lastIndex);
  }
  throw new Error(`${titleId}: ανοιχτό <div class="ch">`);
}
/** Μόνο το εξωτερικό SVG του γραφήματος (χωρίς τις `.ch-note`). */
const svgOf = (block: string) => block.slice(block.indexOf('<svg class="ch-svg'), block.lastIndexOf('</svg>') + 6);
const notesOf = (block: string) => [...block.matchAll(/<p class="ch-note">([^<]*)<\/p>/g)].map((m) => m[1]);

// ─── Απογραφή: τα 15 γραφήματα και τα πλήθη τους ΠΡΙΝ από το refactor ─────────────────────────────

/**
 * Μετρημένα στο dist/ του build 2026-09-13 15:34, πάνω στους ΠΑΛΙΟΥΣ generators (ένα SVG με viewBox).
 * `text` = `<text>` του SVG + `.ch-note` (οι μακριές σημειώσεις βγήκαν σε HTML που αναδιπλώνεται — ίδιο
 * κείμενο, ίδιο πλήθος). `poly`/`pathV` = κορυφές ανά `<polygon>`/`<path>` με τη σειρά εμφάνισης.
 */
const INVENTORY: { page: string; id: string; rect: number; circle: number; tips: number; text: number; poly: number[]; pathV: (number | 'ακτή')[] }[] = [
  // 2026-09-13 (owner production closure): ο owner ήρε το κλείδωμα κειμένου ΑΥΤΟΥ του γραφήματος για ένα
  // πράγμα — το tooltip της στήλης του μερικού έτους αρχίζει πια «Ιαν–Ιούν 2024:» αντί «2024:», ώστε η
  // «κάλυψη 90,1 %» να μη διαβάζεται ως κάλυψη έτους. Η αλλαγή είναι ΜΕΣΑ σε <title>: δεν αλλάζει ούτε
  // το `text` (<text> + .ch-note) ούτε το `tips` (πλήθος <title>), και οι αριθμοί εδώ μένουν σκόπιμα ίδιοι.
  // Το περιεχόμενο του tooltip το κλειδώνει το semantics.test.ts §8, όχι αυτή η απογραφή.
  { page: '/weather', id: 'pm-t', rect: 18, circle: 0, tips: 10, text: 27, poly: [], pathV: [] },
  // owner 2026-09-14 (live-data Phase 6 μέσω ADS, D-50): ΝΕΟ γράφημα, όχι refactor — πρόγνωση CAMS σκόνης και καπνού, δύο
  // γραμμές 97 ωριαίων βημάτων, καμία τελεία και κανένα tooltip (οι τιμές είναι πειραματικές, μόνο ετικέτες άξονα).
  { page: '/weather', id: 'cams-t', rect: 0, circle: 0, tips: 0, text: 10, poly: [], pathV: [97, 97] },
  // D-68 (2026-12-24): οι ετήσιοι μέσοι έγιναν στήλες από τον μέσο των ετών (ήταν κουκκίδες), με γραμμένο το θερμότερο έτος και τον μέσο. Στις ζεστές
  // ημέρες γράφονται οι δύο μέσοι περιόδων, και στον κύκλο κάθε μήνας απέκτησε λωρίδα με την τιμή του. Τα έτη και οι μήνες είναι όσα ήταν.
  { page: '/climate', id: 'ann-t', rect: 39, circle: 0, tips: 39, text: 13, poly: [], pathV: [] },
  { page: '/climate', id: 'strip-t', rect: 1, circle: 37, tips: 37, text: 6, poly: [], pathV: [] },
  { page: '/climate', id: 'warm-t', rect: 39, circle: 0, tips: 39, text: 15, poly: [], pathV: [] },
  { page: '/climate', id: 'cyc-t', rect: 12, circle: 0, tips: 12, text: 18, poly: [24], pathV: [12] },
  // D-68 (2026-12-24): τα δείγματα μιας ημέρας έχουν ΕΝΑ κείμενο με όλες τις τιμές τους (ήταν ένα ανά κουκκίδα), άρα 84 → 21. Η σημείωση
  // «τι είναι η ζώνη» πέρασε στο υπόμνημα, μπήκε η μονάδα πάνω από τον άξονα και το όνομα της ομάδας με τη νέα μέθοδο. Οι δύο χάρτες απέκτησαν
  // νερό και ακτογραμμή. Τρία νέα γραφήματα: διαφορά ανά ημέρα, η μικρότερη αλλαγή που θα φαινόταν, τα όρια του αρσενικού.
  { page: '/history', id: 'temp-title', rect: 0, circle: 84, tips: 21, text: 17, poly: [24], pathV: [12] },
  { page: '/history', id: 'do-title', rect: 0, circle: 76, tips: 21, text: 19, poly: [24], pathV: [12, 3, 3, 3, 3, 3, 3, 3, 3] },
  { page: '/history', id: 'spread-t', rect: 21, circle: 0, tips: 21, text: 18, poly: [], pathV: [] },
  { page: '/history', id: 'map-wide-title', rect: 5, circle: 3, tips: 6, text: 6, poly: [], pathV: ['ακτή'] },
  { page: '/history', id: 'map-port-title', rect: 1, circle: 7, tips: 7, text: 8, poly: [], pathV: ['ακτή'] },
  { page: '/history', id: 'mdt-t', rect: 2, circle: 0, tips: 2, text: 9, poly: [], pathV: [] },
  { page: '/history', id: 'as-t', rect: 2, circle: 0, tips: 2, text: 10, poly: [], pathV: [] },
  { page: '/method', id: 'mhw-t', rect: 39, circle: 39, tips: 78, text: 17, poly: [], pathV: [39] },
  { page: '/method', id: 'base-t', rect: 0, circle: 0, tips: 0, text: 17, poly: [732], pathV: [366] },
  // D-68 (2026-12-24): η χλωροφύλλη βγήκε από το πτυσσόμενο με λιγότερες ετικέτες (επτά αντί για δώδεκα), και μπήκε το οξυγόνο ανά μήνα.
  { page: '/method', id: 'oxy-t', rect: 24, circle: 0, tips: 12, text: 19, poly: [], pathV: [] },
  { page: '/method', id: 'acf-t', rect: 30, circle: 0, tips: 30, text: 7, poly: [], pathV: [30] },
];

/**
 * ΤΑ ΤΡΙΑ ΓΡΑΦΗΜΑΤΑ ΤΗΣ ΗΜΕΡΑΣ (Φάση 3, D-63): ξαναζωγραφίζονται σε κάθε ανανέωση, άρα κανένα πλήθος τους δεν γράφεται με το χέρι.
 * Περνούν από τους ίδιους κανόνες πλαισίου με τα υπόλοιπα, και τα πλήθη τους ελέγχονται μεταξύ τους πιο κάτω. Η πρόγνωση λείπει όταν
 * έχει λήξει, και η βροχή όταν δεν προβλέπεται καμία· τότε η σελίδα το λέει με λόγια.
 */
const has = (p: string, id: string) => page(p).includes(`<title id="${id}">`);
const DAILY: { page: string; id: string }[] = [
  { page: '/sea', id: 'sea-t' },
  ...(has('/weather', 'wind-t') ? [{ page: '/weather', id: 'wind-t' }] : []),
  ...(has('/weather', 'rain-t') ? [{ page: '/weather', id: 'rain-t' }] : []),
];
const CHARTS: { page: string; id: string }[] = [...INVENTORY, ...DAILY];
const PAGES = [...new Set(CHARTS.map((c) => c.page))];

test('απογραφή: κάθε γράφημα του site είναι γνωστό εδώ και ζει στο κοινό πλαίσιο `.ch` — κανένα SVG role="img" εκτός αυτού', () => {
  let total = 0;
  for (const { page: p, file } of distPages()!) {
    // Ο χάρτης έχει δικά του SVG (Leaflet και περιλήψεις ζωνών), με δικούς του φύλακες.
    if (p === '/map') continue;
    const html = readFileSync(file, 'utf8');
    const frames = (html.match(/<div class="ch"/g) ?? []).length;
    const imgs = (html.match(/<svg\b[^>]*\brole="img"/g) ?? []).length;
    const expected = CHARTS.filter((c) => c.page === p).length;
    assert.equal(frames, expected, `${p}: ${frames} πλαίσια .ch, αναμένονταν ${expected}`);
    assert.equal(imgs, expected, `${p}: ${imgs} SVG role="img" — γράφημα έξω από το κοινό πλαίσιο ή διπλό`);
    total += frames;
  }
  assert.equal(total, INVENTORY.length + DAILY.length);
  assert.equal(INVENTORY.length, 17, '10 του refactor που ζουν ακόμη, το PM10, η πρόγνωση CAMS, η δομή autocorrelation, τρία του λιμανιού και το οξυγόνο της Μεθόδου');
});

test('κάθε γράφημα: role="img", <title> πρώτο παιδί με κείμενο, aria-describedby σε υπαρκτά ids', () => {
  for (const c of CHARTS) {
    const html = page(c.page);
    const open = svgOf(chart(html, c.id)).match(/^<svg[^>]*>/)![0];
    assert.match(open, /\brole="img"/, `${c.id}: χωρίς role="img"`);
    assert.match(open, new RegExp(`aria-labelledby="${c.id}"`), `${c.id}: το όνομα δεν δείχνει στον τίτλο`);
    const after = svgOf(chart(html, c.id)).slice(open.length);
    const title = after.match(new RegExp(`^<title id="${c.id}">([^<]+)</title>`));
    assert.ok(title && title[1].trim().length > 20, `${c.id}: το <title> δεν είναι πρώτο παιδί ή είναι κενό`);
    const desc = open.match(/aria-describedby="([^"]+)"/);
    assert.ok(desc, `${c.id}: χωρίς aria-describedby`);
    for (const id of desc![1].split(/\s+/)) {
      assert.ok(html.includes(`id="${id}"`), `${c.id}: το aria-describedby δείχνει στο ανύπαρκτο #${id}`);
    }
  }
});

test('καμία σταθερή διάσταση σε px: το SVG γεμίζει το πλάτος του, το app.css δεν επιβάλλει min-width', () => {
  for (const c of CHARTS) {
    const block = chart(page(c.page), c.id);
    const open = svgOf(block).match(/^<svg[^>]*>/)![0];
    // Χωρίς viewBox: 1 μονάδα = 1 CSS px, άρα το κείμενο ΔΕΝ κλιμακώνεται με το πλάτος.
    assert.doesNotMatch(open, /(?<![\w-])(viewBox|width|height)=/, `${c.id}: το εξωτερικό SVG έχει ${open}`);
    // Εσωτερικά SVG: είτε η γεωμετρία 0–1000 που γεμίζει το κουτί, είτε άγκυρα χωρίς διαστάσεις.
    for (const m of svgOf(block).slice(open.length).matchAll(/<svg\b[^>]*>/g)) {
      const ok = /^<svg class="ch-geo" viewBox="0 0 1000 1000" preserveAspectRatio="none" width="100%" height="100%">$/.test(m[0])
        || /^<svg x="-?[\d.]+%" y="-?[\d.]+%" overflow="visible">$/.test(m[0]);
      assert.ok(ok, `${c.id}: εσωτερικό SVG με σταθερές διαστάσεις: ${m[0]}`);
    }
    // Κάθε σχήμα δεδομένων τοποθετείται σε ποσοστά (ή σε 0 μέσα σε άγκυρα) — ποτέ σε απόλυτα px.
    for (const m of block.matchAll(/<(rect|circle|line)\b([^>]*)>/g)) {
      // Lookbehind, όχι `\b`: το `stroke-width="0.8"` είναι πάχος γραμμής σε px — σωστά.
      for (const a of m[2].matchAll(/(?<![\w-])(x|y|x1|x2|y1|y2|cx|cy|width|height)="([^"]*)"/g)) {
        assert.match(a[2], /^(-?[\d.]+%|0|-?9)$/, `${c.id}: <${m[1]} ${a[1]}="${a[2]}"> σε απόλυτες μονάδες`);
      }
    }
    // Περιθώρια ετικετών ≤ ⅓ του στενότερου `.ch` (210 px): η περιοχή σχεδίασης δεν εξαφανίζεται.
    const g = (k: string) => Number(block.match(new RegExp(`--ch-${k}:([\\d.]+)rem`))![1]) * 16;
    assert.ok(g('l') + g('r') <= 70, `${c.id}: περιθώρια ${g('l') + g('r')} px — τρώνε την περιοχή σχεδίασης στο κινητό`);
  }
  const css = readFileSync(new URL('../styles/app.css', import.meta.url), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '');
  for (const m of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (!/\.ch\b|\.ch-|\.chart\b/.test(m[1])) continue;
    assert.doesNotMatch(m[2], /\bmin-width\s*:/, `app.css: ${m[1].trim()} ξαναβάζει min-width σε γράφημα`);
    assert.doesNotMatch(m[2], /(^|;)\s*width\s*:\s*\d+px/, `app.css: ${m[1].trim()} δίνει σταθερό πλάτος σε γράφημα`);
  }
});

test('κείμενο γραφήματος ≥ 11 px: κανένα font-size attribute, και το CSS σε rem ≥ 0,6875', () => {
  for (const c of CHARTS) {
    const block = chart(page(c.page), c.id);
    assert.doesNotMatch(block, /font-size=/, `${c.id}: font-size attribute — θα ξαναδέσει το μέγεθος σε μονάδες`);
  }
  const css = readFileSync(new URL('../styles/app.css', import.meta.url), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '');
  assert.doesNotMatch(css, /(^|\})\s*(html|:root)\s*\{[^}]*font-size/, 'το root font-size άλλαξε — τα rem δεν είναι πια 16 px');
  const rule = (sel: string) => css.match(new RegExp(`${sel.replace(/[.]/g, '\\.')}\\{([^}]*)\\}`))?.[1];
  for (const sel of ['.ch-svg text', '.ch-note']) {
    const body = rule(sel);
    assert.ok(body, `app.css: λείπει ο κανόνας ${sel}`);
    const fs = body!.match(/font-size:\s*([\d.]+)rem/);
    assert.ok(fs, `${sel}: το font-size δεν είναι σε rem — ${body}`);
    assert.ok(Number(fs![1]) >= 0.6875, `${sel}: ${fs![1]}rem = ${Number(fs![1]) * 16} px < 11 px`);
  }
  // Κανένας άλλος κανόνας γραφήματος δεν μικραίνει το κείμενο.
  for (const m of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (!/\.ch\b|\.ch-/.test(m[1]) || /\.ch-svg text|\.ch-note/.test(m[1])) continue;
    assert.doesNotMatch(m[2], /font-size/, `app.css: ${m[1].trim()} αλλάζει μέγεθος κειμένου γραφήματος`);
  }
});

test('αραίωση ετικετών: κάθε κλάση ch-hN του dist έχει ΑΚΡΙΒΩΣ έναν κανόνα container στο app.css', () => {
  const css = readFileSync(new URL('../styles/app.css', import.meta.url), 'utf8');
  for (const bp of THIN) {
    const rem = bp / 16;
    const re = new RegExp(`@container ch \\(max-width:${String(rem).replace('.', '\\.')}rem\\)\\{\\.ch-svg \\.ch-h${bp}\\{display:none\\}\\}`, 'g');
    assert.equal((css.match(re) ?? []).length, 1, `app.css: ο κανόνας για ch-h${bp} (${rem}rem) λείπει ή είναι διπλός`);
  }
  for (const p of PAGES) {
    for (const m of page(p).matchAll(/class="ch-h(\d+)"/g)) {
      assert.ok((THIN as readonly number[]).includes(Number(m[1])), `${p}: κλάση ch-h${m[1]} χωρίς κατώφλι στο THIN`);
    }
  }
});

test('υπόμνημα: κάθε δείγμα έχει το χρώμα που ζωγραφίζει το γράφημα της θάλασσας', () => {
  // Το δείγμα ζει στο app.css και το χρώμα στο season.ts: δύο αντίγραφα που αλλιώς θα απέκλιναν σιωπηλά.
  const css = readFileSync('src/styles/app.css', 'utf8');
  for (const [cls, hex] of [['ck-line', LINE], ['ck-band', BAND], ['ck-dash', USUAL], ['ck-cold', COLD], ['ck-warm', WARM], ['ck-obs', OBS]]) {
    const rule = new RegExp(`\\.ckey \\.${cls}\\{([^}]*)\\}`).exec(css);
    assert.ok(rule?.[1].includes(hex), `${cls}: το υπόμνημα δεν έχει το ${hex} του γραφήματος`);
  }
});

test('thinEven(): οι μήνες μένουν σε ίσες αποστάσεις σε κάθε πλάτος, και καμία ετικέτα δεν πέφτει πάνω στην άλλη', () => {
  const MONTHS = ['Ιαν', 'Φεβ', 'Μαρ', 'Απρ', 'Μαΐ', 'Ιουν', 'Ιουλ', 'Αυγ', 'Σεπ', 'Οκτ', 'Νοε', 'Δεκ'];
  for (let first = 0; first < 12; first++) {
    const ticks = Array.from({ length: 11 }, (_, i) => ({ at: (i + 0.5) / 12, label: MONTHS[(first + i) % 12] }));
    const cls = thinEven(ticks, 58, 12);
    // Στο πλάτος W κρύβονται όσες έχουν κατώφλι ≥ W: ελέγχεται κάθε κάδος στο στενότερο πλάτος του.
    THIN.forEach((_, k) => {
      const box = THIN[k + 1] ?? 210;
      const seen = ticks.map((t, i) => ({ t, i })).filter(({ i }) => !cls[i] || Number(cls[i].slice(4)) <= box);
      assert.ok(seen.length >= 2, `${box} px: έμειναν ${seen.length} μήνες`);
      const steps = new Set(seen.slice(1).map(({ i }, n) => i - seen[n].i));
      assert.equal(steps.size, 1, `${box} px: άνισα κενά ανάμεσα στους μήνες (${seen.map(({ t }) => t.label).join(', ')})`);
      for (let n = 1; n < seen.length; n++) {
        const room = (seen[n].t.at - seen[n - 1].t.at) * (box - 58) - (textWidth(seen[n].t.label) + textWidth(seen[n - 1].t.label)) / 2;
        assert.ok(room >= 0, `${box} px: «${seen[n - 1].t.label}» πάνω στο «${seen[n].t.label}»`);
      }
    });
  }
});

test('thin(): μονότονο, «όλες ή καμία» σέβεται, και πάνω από το μεγαλύτερο κατώφλι φαίνονται όλες', () => {
  const years = Array.from({ length: 39 }, (_, i) => ({ at: (i + 0.5) / 39, label: String(1987 + i) }));
  const cls = thin(years, 58);
  const rank = (c: string) => (c ? THIN.indexOf(Number(c.slice(4)) as typeof THIN[number]) : THIN.length);
  // Μονότονο ως προς το πλάτος: ό,τι κρύβεται σε πλατύτερο κατώφλι κρύβεται και σε κάθε στενότερο.
  for (const k of THIN.keys()) {
    const hiddenAt = (j: number) => cls.filter((c) => rank(c) <= j).length;
    if (k > 0) assert.ok(hiddenAt(k) >= hiddenAt(k - 1));
  }
  assert.ok(cls.filter((c) => c === '').length >= 2, 'κάτι πρέπει να μένει ορατό ακόμη και στα 210 px');
  const words = [0.2, 0.3, 0.8].map((at) => ({ at, label: 'συγκρίσιμο' }));
  const together = thin(words, 58, { together: true });
  assert.equal(new Set(together).size, 1, `«όλες ή καμία»: ${together.join(', ')}`);
  assert.deepEqual(thin([{ at: 0.5, label: '1' }], 58), [''], 'μία ετικέτα που χωράει δεν κρύβεται ποτέ');
});

test('κανένα διπλό και κανένα χαμένο κείμενο: ίδιο πλήθος κειμένων ανά γράφημα με πριν από το refactor', () => {
  for (const c of CHARTS) {
    const block = chart(page(c.page), c.id), want = INVENTORY.find((x) => x.id === c.id)?.text;
    const svgTexts = [...svgOf(block).matchAll(/<text\b([^>]*)>([^<]*)<\/text>/g)];
    const notes = notesOf(block);
    if (want !== undefined) assert.equal(svgTexts.length + notes.length, want,
      `${c.id}: ${svgTexts.length} <text> + ${notes.length} σημειώσεις ≠ ${want} — διπλό (κινητό/desktop) ή χαμένο κείμενο`);
    // Μια «κινητή» εκδοχή θα είχε ίδιο κείμενο στην ΙΔΙΑ θέση· ίδιο κείμενο σε άλλη θέση είναι άλλη ετικέτα (μήνας «Μ»).
    const seen = new Set<string>();
    for (const t of svgTexts) {
      const key = `${t[2]}@${t[1].match(/x="([^"]*)"/)?.[1]}/${t[1].match(/y="([^"]*)"/)?.[1]}/${t[1].match(/dy="([^"]*)"/)?.[1]}`;
      assert.ok(!seen.has(key), `${c.id}: το κείμενο «${t[2]}» υπάρχει δύο φορές στην ίδια θέση`);
      seen.add(key);
    }
    for (const n of notes) assert.ok(!svgTexts.some((t) => t[2] === n), `${c.id}: η σημείωση υπάρχει και ως <text>`);
  }
});

test('τα πλήθη σημείων κάθε γραφήματος είναι ίδια με πριν από το refactor', () => {
  for (const c of INVENTORY) {
    const block = chart(page(c.page), c.id);
    const cnt = (re: RegExp) => (block.match(re) ?? []).length;
    assert.equal(cnt(/<rect\b/g), c.rect, `${c.id}: στήλες/ορθογώνια`);
    assert.equal(cnt(/<circle\b/g), c.circle, `${c.id}: κουκκίδες`);
    assert.equal(cnt(/<title\b/g) - 1, c.tips, `${c.id}: tooltips`);
    assert.deepEqual([...block.matchAll(/<polygon points="([^"]*)"/g)].map((m) => m[1].trim().split(/\s+/).length), c.poly, `${c.id}: κορυφές ζώνης`);
    // Η ακτογραμμή έχει όσες κορυφές έχει το basemap· καμία καμπύλη δεδομένων δεν φτάνει τις 400.
    const vertices = [...block.matchAll(/<path d="([^"]*)"/g)].map((m) => (m[1].match(/[ML]/g) ?? []).length);
    assert.deepEqual(vertices.map((n) => (n >= 400 ? 'ακτή' : n)), c.pathV, `${c.id}: κορυφές καμπύλης`);
    // Οι καμπύλες που τεντώνονται κρατούν πάχος γραμμής σε px.
    for (const m of block.matchAll(/<svg class="ch-geo"[^>]*>([\s\S]*?)<\/svg>/g)) {
      for (const p of m[1].matchAll(/<path\b[^>]*>/g)) {
        assert.match(p[0], /vector-effect="non-scaling-stroke"/, `${c.id}: καμπύλη χωρίς non-scaling-stroke`);
      }
      assert.doesNotMatch(m[1], /<(circle|rect|text|title)\b/, `${c.id}: κουκκίδα/στήλη/κείμενο μέσα στη γεωμετρία που τεντώνεται`);
    }
  }
});

// ─── Τα γραφήματα της ημέρας (D-63) ───────────────────────────────────────────────────────────────

const tipsOf = (block: string) => [...block.matchAll(/<rect\b[^>]*><title>([^<]*)<\/title><\/rect>/g)].map((m) => m[1]);
const verts = (block: string) => [...block.matchAll(/<path d="([^"]*)"/g)].map((m) => (m[1].match(/[ML]/g) ?? []).length);

test('/weather: το γράφημα του ανέμου δείχνει κάθε ώρα, και η διακεκομμένη γράφει ό,τι και η πρόταση', () => {
  const html = page('/weather');
  if (!has('/weather', 'wind-t')) {
    assert.match(html, /Δεν έχουμε πρόγνωση που να ισχύει τώρα/, 'λείπει το γράφημα του ανέμου χωρίς να το λέει η σελίδα');
    return;
  }
  const wind = chart(html, 'wind-t'), tips = tipsOf(wind);
  assert.ok(tips.length >= 6, `${tips.length} ώρες πρόγνωσης`);
  assert.deepEqual(verts(wind), [tips.length], 'άλλες ώρες η γραμμή, άλλες τα tooltips');
  for (const t of tips) assert.match(t, /^[Α-Ω][α-ωά-ώ]{2} \d{1,2}\/\d{1,2}, \d{2}:00: \d{1,2} μποφόρ \(\d+,\d m\/s\)$/, t);
  const claim = wind.match(/>η πρόταση: ([^<]+)<\/text>/)?.[1];
  assert.ok(claim, 'η διακεκομμένη δεν λέει τι είναι');
  assert.ok(html.replace(/<svg[\s\S]*?<\/svg>/g, '').includes(claim!), `η πρόταση της σελίδας δεν γράφει «${claim}»`);
});

test('/weather: μία στήλη και ένα tooltip για κάθε ώρα με βροχή· χωρίς βροχή το λέει με λόγια', () => {
  const html = page('/weather');
  if (!has('/weather', 'wind-t')) return;
  if (!has('/weather', 'rain-t')) { assert.match(html, /Καμία βροχή σε αυτή την πρόγνωση/); return; }
  const rain = chart(html, 'rain-t'), tips = tipsOf(rain);
  assert.ok(tips.length > 0);
  assert.equal((rain.match(/<rect\b/g) ?? []).length, 2 * tips.length, 'στήλες και tooltips δεν είναι όσες οι ώρες με βροχή');
  for (const t of tips) assert.doesNotMatch(t, /: 0,0 mm/, `στήλη για ώρα χωρίς βροχή: ${t}`);
});

test('/sea: το γράφημα της χρονιάς έχει δύο γραμμές με τα ίδια σημεία, και η τελευταία τιμή του γράφεται δίπλα στη συνηθισμένη', () => {
  const sea = chart(page('/sea'), 'sea-t'), v = verts(sea);
  assert.equal(v.length, 2, 'η θερμοκρασία και η συνηθισμένη');
  assert.equal(v[0], v[1], 'οι δύο γραμμές δεν έχουν τις ίδιες ημέρες');
  assert.ok(v[0] >= 180, `${v[0]} σημεία — λιγότερα από μία χρονιά με βήμα δύο ημερών`);
  const tips = tipsOf(sea), label = [...svgOf(sea).matchAll(/<text[^>]*>([^<]*)<\/text>/g)].map((m) => m[1]);
  assert.ok(tips.length >= 52, `${tips.length} εβδομάδες με tooltip`);
  // Η πρώτη εβδομάδα στη σειρά των tooltips είναι η τελευταία του γραφήματος: ίδιοι αριθμοί με την ετικέτα στην άκρη.
  const [, day, value, usual] = tips[0].match(/^(.+?) \d{4}: ([\d,]+)\u00a0°C\. Συνήθως ([\d,]+)\u00a0°C/) ?? [];
  assert.ok(day, tips[0]);
  assert.ok(label.includes(`${day}: ${value}\u00a0°C`), `η ετικέτα δεν γράφει ${day}: ${value} °C — ${label.slice(-3).join(' | ')}`);
  assert.ok(label.includes(`συνήθως ${usual}\u00a0°C`), `η ετικέτα δεν γράφει τη συνηθισμένη ${usual} °C`);
});

/**
 * ΤΟ ΑΝΤΑΛΛΑΓΜΑ ΤΗΣ ΕΞΑΙΡΕΣΗΣ (docs/24 §2.115, §2.116). Τα κουτιά `.daily` δεν περνούν από τη σάρωση του `check_numbers.mjs`, γιατί αλλάζουν
 * σε κάθε ανανέωση. Εδώ λοιπόν κάθε αριθμός τους ξαναβγαίνει από το αρχείο, και ό,τι δεκαδικό περισσέψει σπάει το test.
 */
/** ΟΛΑ τα κουτιά `.daily` της σελίδας: το γράφημα δίπλα στην πρόταση και ο πίνακάς του στο τέλος (D-68). */
const dailyBox = (p: string): string => {
  const html = page(p), out: string[] = [];
  for (const at of html.matchAll(/<div class="(?:[^"]* )?daily(?: [^"]*)?"/g)) {
    const re = /<\/?div\b/g; re.lastIndex = at.index;
    let depth = 0, end = -1;
    for (let m = re.exec(html); m && end < 0; m = re.exec(html)) {
      depth += m[0] === '<div' ? 1 : -1;
      if (depth === 0) end = m.index;
    }
    assert.ok(end > 0, `${p}: το κουτί .daily δεν κλείνει`);
    out.push(html.slice(at.index, end));
  }
  assert.ok(out.length > 0, `${p}: χωρίς κουτί .daily`);
  return out.join('\n');
};
const words = (h: string) => h.replace(/<[^>]*>|&nbsp;/g, ' ').replace(/\s+/g, ' ').trim();
const rowsOf = (h: string) => [...h.matchAll(/<tr><td[\s\S]*?<\/tr>/g)].map((m) => [...m[0].matchAll(/<td[^>]*>([\s\S]*?)<\/td>/g)].map((c) => words(c[1])));
/** Ό,τι δεκαδικό μένει αφού φύγουν όσα ελέγχθηκαν. */
const unexplained = (h: string, known: string[]) => {
  let t = words(h);
  for (const k of known) { assert.ok(t.includes(words(k)), `δεν βρέθηκε στο κουτί: «${words(k)}»`); t = t.replaceAll(words(k), ' '); }
  return t.match(/.{0,30}\d,\d.{0,20}/g) ?? [];
};

test('/sea: κάθε αριθμός του κουτιού .daily ξαναβγαίνει από το sea_daily.csv ή από το αρχείο της σκηνής', () => {
  // Δύο αρχεία από το 2026-12-24 (D-68): το γράφημα του ενός σημείου, και όλος ο κόλπος ημέρα με την ημέρα. Ο δεύτερος πίνακας κρίνεται χωριστά.
  const all = dailyBox('/sea'), bay = /<caption id="cap-film"[\s\S]*?<\/table>/.exec(all)?.[0] ?? '', box = all.replace(bay, ' '), f = film(new Date(), HOME);
  assert.equal(Boolean(bay), Boolean(f), 'η ενότητα «όλος ο κόλπος» και το αρχείο της δεν συμφωνούν');
  const bayDays = new Map((f?.days ?? []).map((d) => [fmtDate(d.date), d]));
  for (const [date, ...cells] of rowsOf(bay)) {
    const d = bayDays.get(date);
    assert.ok(d, `ημέρα εκτός αρχείου σκηνής: ${date}`);
    assert.deepEqual(cells, [dec(d!.min), dec(d!.max), dec(d!.pin!)], date);
  }
  // Το κείμενο λέει ένα σημείο στον χρόνο, όχι το πιο κρύο με το πιο ζεστό: το L4 μικραίνει τις διαφορές μέσα στον κόλπο (docs/24 §5.6).
  const [a, z] = [f?.days[0], f?.days.at(-1)], bayText = a && z ? [`Η επιφάνεια ${HOME.sea!.near} είχε ${dec(a.pin!)}\u00a0°C στις ${fmtDate(a.date)} και ${dec(z.pin!)}\u00a0°C στις ${fmtDate(z.date)}.`] : [];
  const days = seaSeason(HOME), by = new Map(days.map((d) => [fmtDate(d.date), d])), last = days.at(-1)!;
  const T = (v: number) => `${dec(v)}\u00a0°C`;
  const tips = tipsOf(box);
  for (const t of tips) {
    const d = by.get(t.slice(0, t.indexOf(':')));
    assert.ok(d, `ημέρα εκτός σειράς: ${t}`);
    assert.equal(t, `${fmtDate(d!.date)}: ${T(d!.value)}. Συνήθως ${T(d!.usual)}, από ${dec(d!.low)} ως ${dec(d!.high)}`);
  }
  const rows = rowsOf(box);
  assert.ok(rows.length >= 12, `${rows.length} γραμμές στον πίνακα των μηνών`);
  for (const [date, ...cells] of rows) {
    const d = by.get(date);
    assert.ok(d, `ημέρα εκτός σειράς: ${date}`);
    assert.deepEqual(cells, [dec(d!.value), dec(d!.usual), `${dec(d!.low)}–${dec(d!.high)}`], date);
  }
  assert.equal(rows[0][0], fmtDate(last.date), 'ο πίνακας δεν αρχίζει από τη νεότερη ημέρα');
  const known = [...bayText, ...tips, ...rows.map((r) => r.join(' ')), `Τελευταία τιμή ${T(last.value)}, συνήθως ${T(last.usual)}`, `${fmtDay(last.date)}: ${T(last.value)}`, `συνήθως ${T(last.usual)}`];
  assert.deepEqual(unexplained(box, known), [], 'αριθμός στο κουτί που δεν βγαίνει από το αρχείο');
});

test('/weather: κάθε αριθμός του κουτιού .daily ξαναβγαίνει από το weather_forecast.json', () => {
  if (!has('/weather', 'wind-t')) return;
  const box = dailyBox('/weather');
  // Η στιγμή που βγήκε η πρόταση, όχι το «τώρα» του test: το παράθυρο των ωρών ορίζεται από αυτήν.
  const gen = JSON.parse(readFileSync(new URL('../../../data/derived/conclusions.json', import.meta.url), 'utf8'))._meta.generated_at;
  const w = weatherHours(new Date(gen), HOME)!;
  const when = (at: string) => { const a = athens(at), [, m, d] = a.date.split('-').map(Number); return { ...a, dm: `${d}/${m}` }; };
  const wind = tipsOf(chart(box, 'wind-t'));
  assert.equal(wind.length, w.hours.length, 'άλλες ώρες από όσες κρίνει η πρόταση');
  w.hours.forEach((h, i) => {
    const a = when(h.at);
    assert.match(wind[i], new RegExp(`^\\S+ ${a.dm}, ${a.clock}: ${beaufort(h.wind)} μποφόρ \\(${dec(h.wind)} m/s\\)$`), h.at);
  });
  const wet = w.hours.filter((h) => h.rain > 0), rain = wet.length ? tipsOf(chart(box, 'rain-t')) : [];
  assert.equal(rain.length, wet.length, 'άλλες ώρες με βροχή από το αρχείο');
  // Το Open-Meteo δίνει τη βροχή της ώρας που τελειώνει στη χρονοσήμανση.
  wet.forEach((h, i) => {
    const a = when(h.at), s = when(new Date(Date.parse(h.at) - 3_600_000).toISOString());
    assert.match(rain[i], new RegExp(`^\\S+ ${s.dm}, ${s.clock}–${a.clock}: ${dec(h.rain)} mm$`), h.at);
  });
  // Ο πίνακας: το μέγιστο και το άθροισμα κάθε εξαώρου σε ώρα Ελλάδας, υπολογισμένα εδώ από την αρχή.
  const six: Record<string, { b: number; r: number }> = {};
  for (const h of w.hours) {
    const a = athens(h.at), q = Math.floor(a.hour / 6) * 6, k = `${fmtDate(a.date)}, ${String(q).padStart(2, '0')}–${q + 6}`;
    (six[k] ??= { b: 0, r: 0 }).b = Math.max(six[k].b, beaufort(h.wind)); six[k].r += h.rain;
  }
  const rows = rowsOf(box);
  assert.deepEqual(rows, Object.entries(six).map(([k, v]) => [k, String(v.b), dec(v.r)]));
  const known = [...wind, ...rain, ...rows.map((r) => r.join(' ')), ...(wet.length ? [`Σύνολο ${dec(w.rain!.total)} mm`] : [])];
  assert.deepEqual(unexplained(box, known), [], 'αριθμός στο κουτί που δεν βγαίνει από το αρχείο');
});

// ─── §2.51 — /history ─────────────────────────────────────────────────────────────────────────────

interface Band { id: string; ticks: number[]; ok: number[]; okCy: number[]; inside: number[]; off: number[]; notes: string[] }

function bandCharts(html: string): Band[] {
  return ['temp-title', 'do-title'].map((id) => {
    const block = chart(html, id);
    const svg = svgOf(block);
    const ticks = [...svg.matchAll(/<text x="0" y="[\d.]+%" dx="-6" dy=".35em" text-anchor="end"[^>]*>([−\d.,]+)<\/text>/g)].map((t) => el(t[1]));
    // Μία ομάδα ανά ημέρα δειγματοληψίας: ένα κείμενο με όλες τις τιμές της, και τα σημάδια της.
    const days = [...svg.matchAll(/<g><title>([^<]*)<\/title>([\s\S]*?)<\/g>/g)].map(([, tip, marks]) => {
      const values = [...tip.slice(tip.indexOf(':')).matchAll(/−?\d+,\d+/g)].map((v) => el(v[0]));
      const dots = (marks.match(/<circle /g) ?? []).length, off = (marks.match(/<path d="M[^"]*Z"/g) ?? []).length;
      assert.equal(values.length, dots + off, `${id}: το κείμενο λέει ${values.length} τιμές και σχεδιάζονται ${dots + off}: ${tip}`);
      return { suspect: /qc suspect/.test(tip), values, off };
    });
    const pick = (f: (d: (typeof days)[number]) => boolean) => days.filter(f).flatMap((d) => d.values);
    return {
      id, ticks,
      ok: pick((d) => !d.suspect),
      okCy: [...svg.matchAll(/<circle cx="[\d.]+%" cy="([\d.]+)%" r="4" /g)].map((t) => Number(t[1])),
      inside: pick((d) => d.suspect && d.off === 0),
      off: pick((d) => d.off > 0),
      notes: notesOf(block),
    };
  });
}

test('/history: καμία τιμή qc suspect δεν ορίζει τον άξονα y (`24` §2.51)', () => {
  const charts = bandCharts(page('/history'));
  assert.equal(charts.length, 2, 'περιμένουμε δύο band charts στο /history');
  for (const c of charts) {
    assert.ok(c.ticks.length >= 3, `${c.id}: δεν βρέθηκαν ετικέτες άξονα y`);
    assert.ok(c.ok.length > 0, `${c.id}: κανένα σημείο qc ok`);
    const suspect = [...c.inside, ...c.off];
    if (suspect.length === 0) continue;
    // (α) Ο άξονας ΔΕΝ φτάνει ποτέ στην περιοχή των suspect. Το padding 6 % πάνω από τη
    // μέγιστη πραγματική τιμή είναι θεμιτό· το να φτάνει ο άξονας στο 20 επειδή υπάρχει
    // τιμή 22,70 δεν είναι.
    const maxTick = Math.max(...c.ticks), minSus = Math.min(...suspect);
    assert.ok(maxTick < minSus,
      `${c.id}: ο άξονας φτάνει στο ${maxTick}, μέσα στην περιοχή των ${suspect.length} suspect ` +
      `(από ${minSus}) — δηλαδή τον ορίζει το σφάλμα, όχι η μέτρηση`);
  }
});

test('/history: τα σημεία ΜΕΤΡΗΣΗΣ πιάνουν το ύψος του γραφήματος, όχι ένα τρίτο του', () => {
  // ΤΟ ΑΚΡΙΒΕΣ ΜΕΓΕΘΟΣ ΤΟΥ ΕΥΡΗΜΑΤΟΣ: τα 76 πραγματικά δείγματα οξυγόνου καταλάμβαναν **36,2 %**
  // του ύψους επειδή 8 τιμές suspect τέντωναν τον άξονα. Μετά τη διόρθωση: **89,3 %**.
  // Ο έλεγχος μετρά το ΣΧΕΔΙΑΣΜΕΝΟ `cy` — σε ποσοστό του κουτιού σχεδίασης, που ΕΙΝΑΙ το ύψος.
  for (const c of bandCharts(page('/history'))) {
    assert.ok(c.okCy.length > 0, `${c.id}: κανένα σημείο qc ok στο SVG`);
    const frac = (Math.max(...c.okCy) - Math.min(...c.okCy)) / 100;
    assert.ok(frac >= 0.70,
      `${c.id}: τα ${c.okCy.length} σημεία ΜΕΤΡΗΣΗΣ καταλαμβάνουν ${(frac * 100).toFixed(1)} % του ύψους ` +
      '— κάτι άλλο ορίζει τον άξονα (ήταν 36,2 % όταν τον όριζαν τα qc suspect)');
  }
});

test('/history: τα suspect εκτός κλίμακας ΣΗΜΑΙΝΟΝΤΑΙ, δεν σβήνονται (`80` §4.1)', () => {
  const html = page('/history');
  const withOff = bandCharts(html).filter((c) => c.off.length > 0);
  assert.ok(withOff.length > 0, 'το εύρημα αφορά το οξυγόνο — αν δεν υπάρχει πια, σβήσε τον έλεγχο συνειδητά');
  for (const c of withOff) {
    // Η σημείωση ζει ΜΕΣΑ στο πλαίσιο του γραφήματος (`.ch`), ώστε να ταξιδεύει με το screenshot του.
    const note = c.notes.find((n) => /τιμές qc suspect εκτός κλίμακας/.test(n));
    assert.ok(note, `${c.id}: ${c.off.length} σημεία εκτός κλίμακας χωρίς σημείωση μέσα στο γράφημα`);
    assert.match(note!, new RegExp(`^${c.off.length} τιμές qc suspect εκτός κλίμακας`),
      `${c.id}: η σημείωση δεν συμφωνεί με το πλήθος των marks`);
    // Κάθε mark φέρει την ΠΡΑΓΜΑΤΙΚΗ του τιμή και τη ρητή προειδοποίηση — όχι μόνο σχήμα.
    const tips = [...html.matchAll(/<g><title>([^<]*)<\/title><svg x="[\d.]+%" y="(?:0|100)%" overflow="visible"><path /g)].map((m) => m[1]);
    assert.ok(tips.length > 0, `${c.id}: κανένα κείμενο για τα σημάδια εκτός κλίμακας`);
    for (const t of tips) {
      assert.match(t, /qc suspect/, `mark εκτός κλίμακας χωρίς σήμανση qc: ${t}`);
      assert.match(t, /(πάνω|κάτω) από την κλίμακα/, `mark χωρίς ρητή δήλωση ότι είναι εκτός κλίμακας: ${t}`);
    }
    // …και οι τιμές συνεχίζουν να υπάρχουν σε ΚΕΙΜΕΝΟ, στον μηνιαίο πίνακα από κάτω.
    for (const v of c.off) {
      const s = v.toFixed(2).replace('.', ',');
      assert.ok(html.includes(s), `η τιμή ${s} βγήκε από τον άξονα ΚΑΙ από το κείμενο — αυτό είναι σβήσιμο`);
    }
  }
});

test('/history: το mark εκτός κλίμακας έχει ΑΛΛΟ ΣΧΗΜΑ από κουκκίδα, και κάθεται ΣΤΟ περίγραμμα', () => {
  const html = page('/history');
  // Τρίγωνο (τρία σημεία + Z), όχι <circle>: μια κουκκίδα στο περίγραμμα θα διαβαζόταν ως τιμή
  // σε εκείνο το ύψος — δηλαδή θα αντικαθιστούσε ένα λάθος με άλλο. Σχεδιάζεται σε px γύρω από
  // άγκυρα στο 0 % ή στο 100 % του ύψους: δεν τεντώνεται και δεν μετακινείται με το πλάτος.
  const tri = [...html.matchAll(/<svg x="[\d.]+%" y="(\d+)%" overflow="visible"><path d="M-?[\d.]+,-?[\d.]+ L-?[\d.]+,-?[\d.]+ L-?[\d.]+,-?[\d.]+ Z"[^>]*>/g)];
  assert.ok(tri.length > 0, 'κανένα τρίγωνο εκτός κλίμακας στο dist/');
  for (const t of tri) {
    assert.match(t[0], /stroke="#8E98AA"/, 'το mark πρέπει να μένει στη γκρι οικογένεια του qc');
    assert.ok(t[1] === '0' || t[1] === '100', `τρίγωνο στο ${t[1]} % του ύψους — όχι στο περίγραμμα`);
  }
});

// ─── §2.53 — /method ──────────────────────────────────────────────────────────────────────────────

/**
 * ΔΥΟ ΣΕΙΡΕΣ ΠΟΥ ΑΠΑΝΤΟΥΝ ΔΙΑΦΟΡΕΤΙΚΑ ΕΡΩΤΗΜΑΤΑ ΔΕΝ ΜΟΙΡΑΖΟΝΤΑΙ ΑΞΟΝΑ (`24` §2.53).
 *
 * ΤΙ ΕΠΙΑΣΕ: στο `/method`, οι στήλες (σταθερή βάση 1991–2020, μέγιστο **218**) όριζαν την κλίμακα
 * και η detrended σειρά (μέγιστο **95**) δεν ξεπερνούσε το **43,6 %** του ύψους. Και **13 έτη**
 * είχαν στήλη μηδέν — που διαβάζεται «δεν έγινε τίποτα» — ενώ τα **10** από αυτά είχαν μη-μηδενική
 * detrended, έως **64** ημέρες (1988, 4η θέση στα 39 έτη).
 *
 * ΙΣΤΟΡΙΚΟ, ΟΧΙ ΚΕΙΜΕΝΟ ΟΘΟΝΗΣ (owner 2026-09-13 production closure, `24` §2.4): η λεζάντα δεν γράφει
 * πια ΚΑΝΕΝΑ πλήθος θέσεων κατάταξης ούτε χειρόγραφο έτος/τιμή — ο χειρισμός ισοβαθμιών δεν έχει
 * κανονικό ορισμό. Οι αριθμοί παραπάνω περιγράφουν τι έπιασε ο έλεγχος, όχι τι δείχνει η σελίδα.
 */
const mhwTicks = (svg: string) =>
  [...svg.matchAll(/<text x="0" y="([\d.]+)%" dx="-6" dy=".35em" text-anchor="end"[^>]*>([\d,]+)<\/text>/g)]
    .map((m) => ({ y: Number(m[1]), v: Number(m[2].replace(',', '.')) }));

test('/method: οι δύο σειρές MHW έχουν ΧΩΡΙΣΤΟΥΣ άξονες (`24` §2.53)', () => {
  const ticks = mhwTicks(svgOf(chart(page('/method'), 'mhw-t')));
  assert.ok(ticks.length >= 5, 'περιμένουμε ετικέτες άξονα και στα δύο πλαίσια');
  // ΠΡΟΣΟΧΗ — Η ΠΡΩΤΗ ΜΟΡΦΗ ΑΥΤΟΥ ΤΟΥ ΕΛΕΓΧΟΥ ΗΤΑΝ ΚΕΝΗ. Έκοβε τις ετικέτες στη μέση και
  // συνέκρινε τα δύο μέγιστα — που διαφέρουν ΠΑΝΤΑ, ακόμη και σε έναν ενιαίο άξονα, αφού οι
  // ετικέτες ενός άξονα είναι εξ ορισμού διαφορετικοί αριθμοί. Πέρασε αυτούσιος πάνω στο ΠΑΛΙΟ
  // γράφημα. Το διακριτικό σημάδι δύο ΑΝΕΞΑΡΤΗΤΩΝ αξόνων είναι ότι καθένας έχει το ΔΙΚΟ ΤΟΥ
  // μηδέν, σε δύο διαφορετικά ύψη· ένας ενιαίος άξονας έχει ένα.
  const zeros = ticks.filter((t) => t.v === 0).map((t) => t.y).sort((a, b) => a - b);
  assert.equal(zeros.length, 2,
    `βρέθηκαν ${zeros.length} βάσεις μηδενός — δύο ανεξάρτητοι άξονες έχουν δύο, ένας κοινός έχει μία`);
  // Ήταν «> 100 μονάδες» σε περιοχή 314 μονάδων, δηλαδή > 31,8 % του ύψους.
  assert.ok(zeros[1] - zeros[0] > 30, 'οι δύο βάσεις είναι στο ίδιο ύψος — δεν είναι δύο πλαίσια');
  const up = ticks.filter((t) => t.y <= zeros[0]), dn = ticks.filter((t) => t.y > zeros[0]);
  assert.ok(up.length >= 2 && dn.length >= 2, 'ένα από τα δύο πλαίσια δεν έχει δική του κλίμακα');
  assert.notEqual(Math.max(...up.map((t) => t.v)), Math.max(...dn.map((t) => t.v)),
    'οι δύο άξονες έχουν το ίδιο μέγιστο — δηλαδή τον ορίζει η μία σειρά για την άλλη');
});

test('/method: η detrended σειρά γεμίζει το δικό της πλαίσιο, όχι το 44 % ενός ξένου', () => {
  const svg = svgOf(chart(page('/method'), 'mhw-t'));
  // Το πάνω πλαίσιο αρχίζει στο 0 % και τελειώνει στο μηδέν του: άρα το ύψος ΕΝΟΣ πλαισίου, σε
  // ποσοστό του κουτιού, είναι το y της πρώτης βάσης μηδενός (ήταν η σταθερά PH = 140 μονάδες).
  const PH = Math.min(...mhwTicks(svg).filter((t) => t.v === 0).map((t) => t.y));
  const cys = [...svg.matchAll(/<circle cx="[\d.]+%" cy="([\d.]+)%"/g)].map((m) => Number(m[1]));
  const hs = [...svg.matchAll(/<rect[^>]*height="([\d.]+)%"/g)].map((m) => Number(m[1]));
  assert.ok(cys.length > 0 && hs.length > 0, 'λείπει μία από τις δύο σειρές');
  const detr = (Math.max(...cys) - Math.min(...cys)) / PH;
  const wmo = Math.max(...hs) / PH;
  // ΤΟ ΑΚΡΙΒΕΣ ΕΥΡΗΜΑ: 43,6 %. Και οι δύο σειρές οφείλουν πλέον να αξιοποιούν το πλαίσιό τους.
  assert.ok(detr >= 0.70, `η detrended σειρά πιάνει ${(detr * 100).toFixed(1)} % του πλαισίου της`);
  assert.ok(wmo >= 0.90, `οι στήλες πιάνουν ${(wmo * 100).toFixed(1)} % του πλαισίου τους`);
});

test('/method: το «0» των στηλών εξηγείται ΜΕΣΑ στο γράφημα, και κάθε λεζάντα στέκεται δίπλα στο πλαίσιό της', () => {
  const block = chart(page('/method'), 'mhw-t');
  // Ήταν δύο `<text font-size="9.5">` στην κορυφή κάθε πλαισίου. Είναι δύο `.ch-note` μέσα στο ίδιο
  // `.ch`: η λεζάντα του πάνω πλαισίου ΠΡΙΝ από το SVG, του κάτω ΜΕΤΑ.
  const box = block.indexOf('<div class="ch-box"'), end = block.lastIndexOf('</svg>');
  const before = notesOf(block.slice(0, box)), after = notesOf(block.slice(end));
  assert.equal(before.length + after.length, 2, 'κάθε πλαίσιο οφείλει να λέει ΠΟΙΟ ερώτημα απαντά');
  assert.equal(before.length, 1, 'η λεζάντα του πάνω πλαισίου πρέπει να στέκεται πάνω από το γράφημα');
  assert.match(before[0], /σταθερή βάση/i, 'πάνω από το γράφημα πρέπει να είναι η λεζάντα των στηλών');
  assert.match(after[0], /detrend/i, 'κάτω από το γράφημα πρέπει να είναι η λεζάντα της detrended');
  const all = [...before, ...after].join(' ');
  // Χωρίς αυτό, μια μηδενική στήλη διαβάζεται «δεν έγινε τίποτα» αντί για «κάτω από κατώφλι
  // ορισμένο από μεταγενέστερη, θερμότερη περίοδο».
  assert.match(all, /«0»/, 'το γράφημα δεν εξηγεί τι σημαίνει μηδενική στήλη');
  assert.match(all, /detrend|DETREND/i, 'το κάτω πλαίσιο δεν δηλώνει ότι είναι detrended');
  // ΑΛΛΑΓΗ ΚΛΕΙΔΩΜΕΝΗΣ ΑΠΟΦΑΣΗΣ — owner 2026-09-13 production closure (`24` §2.4). Ήταν
  // `assert.match(all, /θέσεις/)` και κλείδωνε τη λεζάντα «διαφέρει έως 29 θέσεις (1988: 0 ημέρες
  // πάνω, 64 εδώ)». Το πλήθος θέσεων εξαρτάται από τον χειρισμό ισοβαθμιών (13 έτη με στήλη 0) και
  // δεν έχει ΕΝΑΝ κανονικό, αναπαραγώγιμο ορισμό — αφαιρέθηκε από την οθόνη. Ο έλεγχος γίνεται ΔΙΠΛΟΣ,
  // όχι χαλαρότερος: η λεζάντα λέει ακόμη ότι η κατάταξη διαφέρει, ΚΑΙ κανένα πλήθος θέσεων ή
  // χειρόγραφο έτος/τιμή δεν επιστρέφει. Μόνο στις λεζάντες (`all`): τα tooltips του SVG γράφουν τα
  // ίδια έτη και τιμές από τα δεδομένα, και αυτό επιτρέπεται.
  assert.match(all, /κατάταξη/, 'το γράφημα δεν αναφέρει ότι η κατάταξη των δύο σειρών διαφέρει');
  assert.doesNotMatch(all, /θέσ[ηεις]|\b1988\b|\b29\b|\b64\b/,
    'η λεζάντα ξαναγράφει πλήθος θέσεων κατάταξης ή χειρόγραφη τιμή έτους — δεν υπάρχει κανονικός ορισμός ισοβαθμιών');
});

test('/method: κάθε έτος έχει tooltip ΚΑΙ στις δύο σειρές', () => {
  const svg = svgOf(chart(page('/method'), 'mhw-t'));
  const bars = [...svg.matchAll(/<rect[^>]*>[\s\S]*?<title>([^<]*)<\/title>/g)].length;
  const dots = [...svg.matchAll(/<circle[^>]*>[\s\S]*?<title>([^<]*)<\/title>/g)].length;
  assert.equal(bars, dots,
    `${bars} στήλες με tooltip έναντι ${dots} σημείων — η detrended σειρά ήταν αδιάβαστη σημείο-σημείο`);
});
