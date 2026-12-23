/**
 * Φύλακας ΙΕΡΑΡΧΙΑΣ ΠΛΗΡΟΦΟΡΙΑΣ στο ΧΤΙΣΜΕΝΟ dist/ (`24` §2.80).
 *
 * ΤΙ ΕΠΙΑΣΕ. Εννέα ισότιμα στοιχεία nav, χωρίς καμία σήμανση για το τι είναι κύριο και τι
 * τεκμηρίωση — και πίσω τους δύο σελίδες που είναι **πάνω από δεκαπλάσιες** από τη σελίδα εισόδου
 * σε ορατές λέξεις. Ο επισκέπτης δεν είχε κανέναν τρόπο να ξέρει ότι το τρίτο link είναι μισή ώρα
 * ανάγνωσης, και οι δύο μεγάλες σελίδες δεν είχαν ούτε σύνοψη ούτε πλοήγηση μέσα τους: η μόνη
 * διαδρομή προς το πόρισμα ήταν να τις διαβάσεις ολόκληρες.
 *
 * ΤΙ ΕΛΕΓΧΕΙ ΕΔΩ — **συμπεριφορά, όχι ύπαρξη** (το μάθημα του §2.37 και του §2.39):
 *   • το nav δηλώνει ομάδες με ΟΝΟΜΑ, και **καμία σελίδα δεν έφυγε**: όσες σελίδες χτίζονται,
 *     τόσα links· η σειρά τους μένει ακέραιη (η ομαδοποίηση είναι σήμανση, όχι μετακίνηση)·
 *   • η ομάδα που περιέχει τη σελίδα εισόδου είναι η **πρώτη** — αλλιώς η «ιεραρχία» λέει το
 *     αντίθετο από αυτό που εννοεί·
 *   • κάθε σελίδα πάνω από το κατώφλι μήκους έχει **σύνοψη ΚΑΙ πλοήγηση μέσα στη σελίδα**, και
 *     η πλοήγηση **φτάνει σε κάθε `<h2>`** της σελίδας — ένα ευρετήριο που δείχνει τα μισά είναι
 *     χειρότερο από κανένα, γιατί ο αναγνώστης νομίζει ότι είδε τον χάρτη·
 *   • κάθε `href="#x"` προσγειώνεται σε **υπαρκτό** `id` της ίδιας σελίδας (σπασμένο anchor =
 *     σιωπηλή αποτυχία: ο browser δεν λέει τίποτα, απλώς δεν κουνιέται)·
 *   • η σελίδα εισόδου απαντά πρώτα, και παραπέμπει στην **αρμόδια αρχή** για την κολύμβηση (`24` §2.64).
 *
 * ΓΙΑΤΙ ΣΤΟ dist/: ό,τι βλέπει ο αναγνώστης είναι το HTML — ίδιος λόγος με τα `a11y.test.ts`,
 * `glue.test.ts` και `check_numbers.mjs`. Η πηγή έχει `.map()` και components· η σελίδα όχι.
 *
 * Τρέξιμο (από app/):  npm test        (το `pretest` χτίζει πρώτα)
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { distPages } from '../../scripts/check_numbers.mjs';
import { PAGES, pageId } from './routes.mjs';

/** Ορατές λέξεις μιας σελίδας: ό,τι μένει αφού φύγουν tags, style και script. */
export function visibleWords(html: string): number {
  const text = html
    .replace(/<script[\s\S]*?<\/script>/g, ' ')
    .replace(/<style[\s\S]*?<\/style>/g, ' ')
    .replace(/<[^>]*>/g, ' ')
    .replace(/&[a-z]+;/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
  return text ? text.split(' ').length : 0;
}

/**
 * Κατώφλι «μεγάλης σελίδας». ΔΕΝ είναι αριθμός οθόνης — δεν τυπώνεται πουθενά· είναι το σημείο
 * όπου μια σελίδα παύει να διαβάζεται με μία κύλιση. Μπαίνει με **περιθώριο και προς τις δύο
 * κατευθύνσεις** ώστε να μην ακουμπά ούτε την επόμενη μεγαλύτερη σελίδα ούτε τις δύο που στοχεύει.
 */
const LONG = 6000;

const pages = () => {
  const p = distPages();
  assert.ok(p && p.length > 0, 'χρειάζεται build στο dist/ — τρέξε npm run build');
  return p!;
};

const headerNav = (html: string) => {
  const m = /<nav\b[^>]*class="site-nav"[\s\S]*?<\/nav>/.exec(html);
  assert.ok(m, 'δεν βρέθηκε η κύρια πλοήγηση (nav.site-nav)');
  return m![0];
};

test('μονάδες τεστ: ο μετρητής ορατών λέξεων αγνοεί markup, style και script', () => {
  assert.equal(visibleWords('<p>ένα δύο <b>τρία</b></p>'), 3);
  assert.equal(visibleWords('<style>.a{color:red}</style><p>μία</p>'), 1);
  assert.equal(visibleWords('<script>var a = 1 + 2 + 3;</script><p>μία</p>'), 1);
  assert.equal(visibleWords('<div></div>'), 0);
});

// ── 1. Η πλοήγηση λέει τι είναι κύριο και τι τεκμηρίωση ──────────────────────────────────

test('dist/: το nav είναι ΕΠΙΠΕΔΟ με ΠΕΝΤΕ προορισμούς — όχι εννέα ισότιμοι (`24` §2.82)', () => {
  // ΤΙ ΑΛΛΑΞΕ (2026-09-12). Ο παλιός κανόνας απαιτούσε **ονομασμένες ομάδες** πάνω σε εννέα
  // links. Ήταν σωστός για εννέα· με πέντε οι ετικέτες ομάδων κόστιζαν **263 px** header στο
  // κινητό — το 32 % της πρώτης οθόνης — για να ονομάσουν ομάδες των δύο.
  // Ο φύλακας ΔΕΝ αφαιρέθηκε: άλλαξε αναλλοίωτη. Τώρα κλειδώνει το ΠΛΗΘΟΣ και τη ΣΕΙΡΑ.
  const html = readFileSync(pages().find((x) => x.page === '/')!.file, 'utf8');
  const nav = html.slice(html.indexOf('<nav class="site-nav"'), html.indexOf('</nav>'));
  const hrefs = [...nav.matchAll(/href="([^"]+)"/g)].map((m) => pageId(m[1]));
  assert.deepEqual(hrefs, ['/', '/map', '/sea', '/weather', '/data'],
    'πέντε προορισμοί, με αυτή τη σειρά: τώρα, πού, θάλασσα, αέρας, δεδομένα και μέθοδος (D-63)');
  assert.equal(nav.includes('class="ngl"'), false,
    'καμία ετικέτα ομάδας: με πέντε items η ομαδοποίηση κοστίζει ύψος χωρίς να προσθέτει νόημα');
});

test('dist/: καμία σελίδα δεν χάθηκε — κάθε route φτάνεται σε ≤2 κλικ από το nav', () => {
  // Ο ΠΑΛΙΟΣ ΚΑΝΟΝΑΣ («καμία σελίδα δεν έφυγε από το nav») ήταν σωστός όταν όλες ήταν στο nav.
  // Με 9→5, τέσσερις σελίδες απέκτησαν ΓΟΝΕΑ. Ο κανόνας του `30` §2 («link που δεν υπάρχει στο
  // nav είναι σελίδα που δεν υπάρχει») τηρείται αν είναι **πρώτο περιεχόμενο** του γονέα.
  // Αυτό ακριβώς ελέγχεται εδώ — όχι ότι υπάρχουν στο nav, αλλά ότι ΦΤΑΝΟΝΤΑΙ.
  const nav = PAGES.filter((p) => p.nav).map((p) => p.path);
  const all = ALL_ROUTES;
  const reachable = new Set(nav);
  for (const n of nav) {
    const entry = pages().find((x) => x.page === n);
    if (!entry) continue;
    const html = readFileSync(entry.file, 'utf8');
    for (const m of html.matchAll(/href="(\/[^"#?]*)/g)) {
      const h = pageId(m[1]);
      if (all.includes(h)) reachable.add(h);
    }
  }
  const lost = all.filter((p) => !reachable.has(p));
  assert.deepEqual(lost, [], `σελίδες απρόσιτες από το nav σε ≤2 κλικ: ${lost.join(', ')}`);
});

// ΚΑΤΑΡΓΗΘΗΚΕ 2026-09-12: δεν υπάρχουν πια ομάδες στο nav (9→5). Η ΣΕΙΡΑ των πέντε
// κλειδώνεται από το «το nav είναι ΕΠΙΠΕΔΟ με ΠΕΝΤΕ προορισμούς» παραπάνω.


// ── 2. Προοδευτική αποκάλυψη στις μεγάλες σελίδες ────────────────────────────────────────

test('dist/: κάθε μεγάλη σελίδα έχει σύνοψη ΚΑΙ πλοήγηση μέσα στη σελίδα (`24` §2.80)', () => {
  const long = pages().filter(({ file }) => visibleWords(readFileSync(file, 'utf8')) >= LONG);
  // Ο φύλακας πρέπει να ΒΛΕΠΕΙ κάτι: αν καμία σελίδα δεν περνά το κατώφλι, δεν πέρασε — τυφλώθηκε.
  assert.ok(long.length >= 2,
    `βρέθηκαν ${long.length} σελίδες πάνω από το κατώφλι — ο έλεγχος δεν ελέγχει τίποτα`);
  const bad: string[] = [];
  for (const { page, file } of long) {
    const html = readFileSync(file, 'utf8');
    const firstH2 = html.indexOf('<h2');
    const lede = html.indexOf('class="lede"');
    const toc = html.search(/<nav\b[^>]*class="onpage"/);
    if (lede < 0) bad.push(`${page}: χωρίς σύνοψη (.lede) — ο αναγνώστης δεν παίρνει το πόρισμα`);
    else if (firstH2 > 0 && lede > firstH2) bad.push(`${page}: η σύνοψη είναι ΜΕΤΑ την πρώτη ενότητα`);
    if (toc < 0) bad.push(`${page}: χωρίς πλοήγηση μέσα στη σελίδα (nav.onpage)`);
    else if (firstH2 > 0 && toc > firstH2) bad.push(`${page}: η πλοήγηση είναι ΜΕΤΑ την πρώτη ενότητα`);
  }
  assert.deepEqual(bad, [], bad.join('\n  '));
});

test('dist/: η πλοήγηση μέσα στη σελίδα φτάνει σε ΚΑΘΕ ενότητα — όχι στις μισές', () => {
  const bad: string[] = [];
  let checked = 0;
  for (const { page, file } of pages()) {
    const html = readFileSync(file, 'utf8');
    // ΣΚΟΠΙΜΑ `class="onpage"` ΑΚΡΙΒΩΣ, ΟΧΙ ΠΡΟΘΕΜΑ: το block της σελίδας εισόδου είναι
    // `class="onpage stack"` και **δεν** είναι ευρετήριο ενοτήτων — δείχνει σε ΑΛΛΕΣ σελίδες, όχι
    // σε anchors της ίδιας. Το να απαιτούσαμε από αυτό να καλύπτει τα `<h2>` της `/` θα ήταν
    // λάθος απαίτηση. Το `checked >= 2` από κάτω εμποδίζει τον έλεγχο να τυφλωθεί από αυτό.
    const nav = /<nav\b[^>]*class="onpage"[\s\S]*?<\/nav>/.exec(html);
    if (!nav) continue;
    checked++;
    const targets = new Set([...nav[0].matchAll(/href="#([^"]+)"/g)].map((m) => m[1]));
    // Κάθε <h2> της σελίδας πρέπει να έχει id ΚΑΙ να είναι στόχος του ευρετηρίου. Ένα ευρετήριο
    // που δείχνει τις μισές ενότητες είναι χειρότερο από κανένα: ο αναγνώστης νομίζει ότι είδε
    // τον χάρτη και δεν ψάχνει παρακάτω.
    for (const m of html.matchAll(/<h2\b([^>]*)>([\s\S]*?)<\/h2>/g)) {
      const id = /id="([^"]+)"/.exec(m[1])?.[1];
      const label = m[2].replace(/<[^>]*>/g, '').replace(/\s+/g, ' ').trim().slice(0, 48);
      if (!id) bad.push(`${page}: <h2> χωρίς id — «${label}»`);
      else if (!targets.has(id)) bad.push(`${page}: η ενότητα «${label}» (#${id}) λείπει από το ευρετήριο`);
    }
  }
  assert.ok(checked >= 2, `βρέθηκαν ${checked} σελίδες με ευρετήριο — ο έλεγχος τυφλώθηκε`);
  assert.deepEqual(bad, [], bad.join('\n  '));
});

test('dist/: κανένα anchor δεν δείχνει στο πουθενά — σπασμένο #link δεν βγάζει σφάλμα πουθενά', () => {
  const bad: string[] = [];
  let total = 0;
  for (const { page, file } of pages()) {
    const html = readFileSync(file, 'utf8');
    const ids = new Set([...html.matchAll(/\sid="([^"]+)"/g)].map((m) => m[1]));
    for (const m of html.matchAll(/href="#([^"]+)"/g)) {
      total++;
      if (!ids.has(m[1])) bad.push(`${page}: href="#${m[1]}" χωρίς αντίστοιχο id`);
    }
  }
  assert.ok(total > 10, `βρέθηκαν ${total} anchors — ο έλεγχος τυφλώθηκε`);
  assert.deepEqual(bad, [], bad.join('\n  '));
});

// ── 3. Η σελίδα εισόδου απαντά την ερώτηση που φέρνει τον επισκέπτη ──────────────────────

test('dist/: η παραπομπή στην αρμόδια αρχή υπάρχει στη σελίδα εισόδου', () => {
  // Ο παλιός κανόνας απαιτούσε να ΠΡΟΗΓΕΙΤΑΙ των τριών «Δεν υπολογίζεται ακόμη». Οι τρεις
  // κάρτες καταργήθηκαν — δεν υπάρχει τίποτα να προηγηθεί. Η αναλλοίωτη που μένει, και είναι
  // η ουσιαστική: **η μόνη ερώτηση που φέρνει τον πολίτη εδώ έχει απάντηση, και είναι δημόσια.**
  const html = readFileSync(pages().find((x) => x.page === '/')!.file, 'utf8');
  assert.match(html, /bathingwaterprofiles\.gr/,
    'η σελίδα εισόδου παραπέμπει στο επίσημο αρχείο υδάτων κολύμβησης');
  assert.match(html, /κολύμ/, 'και το λέει με τη λέξη που θα έψαχνε ο αναγνώστης');
});

test('dist/: η σελίδα εισόδου αρχίζει με ΑΠΑΝΤΗΣΗ, και κάθε απάντηση λέει τι είδους πηγή έχει', () => {
  // ΤΙ ΑΛΛΑΞΕ 2026-12-23 (D-63). Ο κανόνας μετρούσε πόσο κάτω πέφτει ο πρώτος ΑΡΙΘΜΟΣ. Τώρα η πρώτη απάντηση είναι
  // πρόταση, και μια έντιμη σιωπή («Χωρίς πρόταση: …») δεν έχει ψηφίο: ο παλιός έλεγχος θα έκοβε το deploy τη μέρα
  // ακριβώς που η σελίδα κάνει το σωστό. Μετρά λοιπόν πόσα διαβάζει κανείς ως την πρώτη πρόταση.
  const html = readFileSync(pages().find((x) => x.page === '/')!.file, 'utf8');
  const main = html.slice(html.indexOf('<main'), html.indexOf('</main>'));
  const first = main.search(/class="cn-s"/);
  assert.ok(first > 0, 'δεν βρέθηκε καμία πρόταση — ο έλεγχος τυφλώθηκε');
  const before = visibleWords(main.slice(0, main.lastIndexOf('<', first)));
  assert.ok(before <= 15, `${before} λέξεις πριν από την πρώτη πρόταση`);
  const rows = [...main.matchAll(/<li[^>]*data-topic="(\w+)"[^>]*>([\s\S]*?)<\/li>/g)];
  assert.equal(rows.length, 5, `${rows.length} προτάσεις αντί για πέντε`);
  for (const [, topic, li] of rows) {
    const src = /class="cn-src"[^>]*>([\s\S]*?)<\/span>/.exec(li)?.[1].replace(/<[^>]*>/g, '').trim() ?? '';
    assert.match(src, /^(Δορυφόρος|Μοντέλο|Επίσημη πηγή): \S/, `${topic}: δεν λέει αν πίσω είναι δορυφόρος, μοντέλο ή επίσημη πράξη — «${src}»`);
  }
});

// ── 3β. Καμία σελίδα ορφανή, κάθε παιδί ξέρει τον γονέα του (ia_plan 01 §3, 2026-09-13) ──

const ALL_ROUTES = PAGES.map((p) => p.path);
const PARENT: Record<string, string | undefined> = Object.fromEntries(PAGES.map((p) => [p.path, p.parent]));
const linksIn = (fragment: string) =>
  new Set([...fragment.matchAll(/href="(\/[^"#?]*)/g)].map((m) => pageId(m[1])));

test('dist/: ΚΑΘΕ σελίδα φτάνει ΚΑΘΕ route από το nav ή το υποσέλιδο — καμία ορφανή', () => {
  // Ο παραπάνω έλεγχος «≤2 κλικ» δέχεται μια σελίδα που ζει ΜΟΝΟ ως link μέσα στο κείμενο του
  // γονέα. Το υποσέλιδο το έκλεινε: είχε **0 συνδέσμους** (audit UX mobile #6). Τώρα ο κανόνας
  // είναι αυστηρότερος — από ΟΠΟΙΑΔΗΠΟΤΕ σελίδα, κάθε route με ένα κλικ στο κέλυφος.
  const bad: string[] = [];
  let seen = 0;
  for (const { page, file } of pages()) {
    if (!ALL_ROUTES.includes(page)) continue;
    seen++;
    const html = readFileSync(file, 'utf8');
    const footer = /<footer\b[^>]*class="site"[\s\S]*?<\/footer>/.exec(html)?.[0] ?? '';
    const sitemap = /<nav\b[^>]*class="sitemap"[\s\S]*?<\/nav>/.exec(footer)?.[0];
    if (!sitemap) { bad.push(`${page}: χωρίς χάρτη σελίδων στο υποσέλιδο (nav.sitemap)`); continue; }
    const reach = new Set([...linksIn(headerNav(html)), ...linksIn(sitemap)]);
    const lost = ALL_ROUTES.filter((r) => !reach.has(r));
    if (lost.length) bad.push(`${page}: απρόσιτες από nav/υποσέλιδο: ${lost.join(', ')}`);
    // 2026-12-23 (D-63): το υποσέλιδο έχει ΤΙΣ ΙΔΙΕΣ πέντε ομάδες με το μενού, και κάτω από καθεμιά τα παιδιά της.
    const groups = sitemap.split('<div class="smg"').slice(1).map((g) => ({
      head: [...(/<p class="smh">([\s\S]*?)<\/p>/.exec(g)?.[1] ?? '').matchAll(/href="([^"]+)"[^>]*>([^<]+)</g)].map((m) => [pageId(m[1]), m[2].trim()]),
      under: [...(/<ul>([\s\S]*?)<\/ul>/.exec(g)?.[1] ?? '').matchAll(/href="(\/[^"#?]*)/g)].map((m) => pageId(m[1])),
    }));
    if (JSON.stringify(groups.map((g) => g.head[0]?.[0])) !== JSON.stringify(PAGES.filter((p) => p.nav).map((p) => p.path))) {
      bad.push(`${page}: οι ομάδες του υποσέλιδου είναι ${JSON.stringify(groups.map((g) => g.head))}`);
    }
    for (const g of groups) {
      const kids = PAGES.filter((p) => p.parent === g.head[0]?.[0]).map((p) => p.path);
      if (JSON.stringify(g.under.filter((u) => ALL_ROUTES.includes(u))) !== JSON.stringify(kids)) bad.push(`${page}: κάτω από ${g.head[0]?.[0]}: ${JSON.stringify(g.under)} αντί για ${JSON.stringify(kids)}`);
    }
  }
  assert.equal(seen, ALL_ROUTES.length, `βρέθηκαν ${seen}/${ALL_ROUTES.length} routes στο dist`);
  assert.deepEqual(bad, [], bad.join('\n  '));
});

test('dist/: κάθε σελίδα-παιδί έχει διαδρομή ΚΑΙ σημαδεμένο γονέα στο nav· οι κορυφαίες μόνο «page»', () => {
  const bad: string[] = [];
  for (const { page, file } of pages()) {
    if (!ALL_ROUTES.includes(page)) continue;
    const html = readFileSync(file, 'utf8');
    const nav = headerNav(html);
    const marked = [...nav.matchAll(/<a href="([^"]+)" aria-current="([^"]+)"/g)].map((m) => [pageId(m[1]), m[2]]);
    const crumbs = /<nav\b[^>]*class="crumbs"[^>]*>([\s\S]*?)<\/nav>/.exec(html);
    const parent = PARENT[page];
    if (parent) {
      // ARIA 1.2: «true» = μέρος του συνόλου· «page» μόνο για την ίδια τη σελίδα, που δεν είναι στο nav.
      if (JSON.stringify(marked) !== JSON.stringify([[parent, 'true']])) {
        bad.push(`${page}: στο nav σημαδεύονται ${JSON.stringify(marked)} — αναμενόταν μόνο ${parent}=true`);
      }
      if (!crumbs) { bad.push(`${page}: χωρίς διαδρομή (nav.crumbs)`); continue; }
      if (!/aria-label="Διαδρομή"/.test(crumbs[0])) bad.push(`${page}: η διαδρομή χωρίς aria-label`);
      if (!linksIn(crumbs[1]).has(parent)) bad.push(`${page}: η διαδρομή δεν οδηγεί στον γονέα ${parent}`);
      if (!/aria-current="page"[^>]*>[^<]+</.test(crumbs[1])) bad.push(`${page}: η διαδρομή δεν ονομάζει την τρέχουσα σελίδα`);
      const h1 = html.indexOf('<h1');
      if (h1 < 0 || crumbs.index! > h1) bad.push(`${page}: η διαδρομή πρέπει να είναι ΠΑΝΩ από το h1`);
      if (html.indexOf('<main') > crumbs.index!) bad.push(`${page}: η διαδρομή πρέπει να είναι μέσα στο <main>`);
    } else {
      if (JSON.stringify(marked) !== JSON.stringify([[page, 'page']])) {
        bad.push(`${page}: στο nav σημαδεύονται ${JSON.stringify(marked)} — αναμενόταν μόνο ${page}=page`);
      }
      if (crumbs) bad.push(`${page}: κορυφαία σελίδα με διαδρομή — δεν έχει γονέα`);
    }
  }
  assert.deepEqual(bad, [], bad.join('\n  '));
});

// ── 4. Και ο κανόνας που κρατά τα παραπάνω ζωντανά στα 320 px (WCAG 1.4.10) ──────────────

/** Τα `@media` blocks με το σώμα τους (αγκύλες ισορροπημένες· σχόλια αφαιρεμένα πρώτα). */
export function mediaBlocks(source: string): { query: string; body: string }[] {
  const css = source.replace(/\/\*[\s\S]*?\*\//g, '');
  const out: { query: string; body: string }[] = [];
  const re = /@media\s*([^{]+)\{/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(css))) {
    let depth = 1, i = re.lastIndex;
    while (i < css.length && depth) { if (css[i] === '{') depth++; else if (css[i] === '}') depth--; i++; }
    out.push({ query: m[1].trim(), body: css.slice(re.lastIndex, i - 1) });
    re.lastIndex = i;
  }
  return out;
}

test('μονάδες τεστ: ο αναγνώστης @media βλέπει φωλιασμένους κανόνες', () => {
  const b = mediaBlocks('.a{x:1}/* {σχόλιο} */@media (max-width:500px){.b{y:2}.c{z:3}}.d{w:4}');
  assert.deepEqual(b, [{ query: '(max-width:500px)', body: '.b{y:2}.c{z:3}' }]);
});

test('app.css: στο κινητό το nav είναι ΜΙΑ σειρά που κυλά ΜΕΣΑ της — όχι δεύτερη σειρά, όχι hamburger', () => {
  // ΜΕΤΡΗΜΕΝΟ (audit UX mobile #7): header 179 px στα 390 px, επειδή το nav τυλιγόταν σε δύο σειρές.
  // Η λύση ΔΕΝ είναι nowrap στο body (1.4.10): είναι κύλιση ΜΕΣΑ στο nav, σε max-width query που
  // καλύπτει τα 360–412 px.
  const css = readFileSync(new URL('../styles/app.css', import.meta.url), 'utf8');
  const narrow = mediaBlocks(css).filter((b) => {
    const w = /max-width:\s*(\d+)px/.exec(b.query);
    return w && Number(w[1]) >= 412 && Number(w[1]) <= 600;
  });
  const ruleIn = (body: string, sel: string) =>
    new RegExp(`(?:^|\\})\\s*${sel.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\{([^}]*)\\}`).exec(body)?.[1];
  const hit = narrow.find((b) => ruleIn(b.body, 'header.site .site-nav'));
  assert.ok(hit, 'κανένα @media (max-width 412–600 px) δεν ορίζει το header.site .site-nav');
  const nav = ruleIn(hit!.body, 'header.site .site-nav')!;
  const ul = ruleIn(hit!.body, 'header.site .site-nav > ul');
  const li = ruleIn(hit!.body, 'header.site .site-nav > ul > li');
  assert.match(nav, /overflow-x:\s*auto/, 'το nav δεν κυλά μέσα του — θα σέρνει το body ή θα τυλιχτεί');
  assert.match(nav, /flex-wrap:\s*nowrap/, 'το nav τυλίγεται στο κινητό');
  assert.ok(ul && /flex-wrap:\s*nowrap/.test(ul), 'η λίστα του nav τυλίγεται σε δεύτερη σειρά στο κινητό');
  assert.ok(li && /flex:\s*0 0 auto/.test(li), 'τα items συρρικνώνονται αντί να κυλούν');
  assert.ok(!/white-space:\s*nowrap/.test(hit!.body), 'white-space:nowrap στο header — σέρνει το body');
  // Κανένα κουμπί «μενού»: ούτε <details>, ούτε <button> στο header κάποιας σελίδας.
  const html = readFileSync(pages().find((x) => x.page === '/')!.file, 'utf8');
  const header = /<header\b[\s\S]*?<\/header>/.exec(html)![0];
  assert.ok(!/<details|<button/.test(header), 'το header έκρυψε τους προορισμούς πίσω από κουμπί');
});

test('app.css: το ευρετήριο ΤΥΛΙΓΕΤΑΙ και το nav δεν σέρνει τη σελίδα στα 320 px', () => {
  const css = readFileSync(new URL('../styles/app.css', import.meta.url), 'utf8');
  // Το μοτίβο του §2.52/§2.53: ό,τι μπαίνει σε μία σειρά πρέπει να μπορεί να σπάσει σε δύο.
  assert.match(css, /\.onpage ul\{[^}]*flex-wrap:\s*wrap/,
    'το ευρετήριο δεν τυλίγεται — στα 320 px θα σέρνει ΟΛΗ τη σελίδα οριζόντια');
  // Στο desktop το nav ΤΥΛΙΓΕΤΑΙ (ο βασικός κανόνας)· στο κινητό κυλά μέσα του (έλεγχος παραπάνω).
  assert.match(css, /\.site-nav\{[^}]*flex-wrap:\s*wrap/,
    'το nav δεν τυλίγεται στο desktop');
  assert.match(css, /\.site-nav ul\{[^}]*flex-wrap:\s*wrap/,
    'οι σύνδεσμοι μέσα σε κάθε ομάδα δεν τυλίγονται');
  // Και καμία δήλωση nowrap στα νέα blocks: ένα nowrap ακυρώνει το wrap χωρίς να φαίνεται.
  for (const sel of ['.onpage', '.site-nav', '.ngl']) {
    const rules = [...css.matchAll(new RegExp(`\\${sel}[^{]*\\{([^}]*)\\}`, 'g'))].map((m) => m[1]);
    for (const r of rules) {
      assert.ok(!/white-space:\s*nowrap/.test(r), `${sel}: white-space:nowrap σπάει την αναδίπλωση στα 320 px`);
    }
  }
});

test('dist/: κανένα id δύο φορές στην ίδια σελίδα — ένας σύνδεσμος #… πρέπει να πηγαίνει σε ένα μέρος', () => {
  // Οι σελίδες ενώθηκαν από κομμάτια έντεκα παλιών (D-63): δύο γραφήματα με το ίδιο `aria-labelledby` ή δύο ενότητες με την ίδια
  // άγκυρα δεν φαίνονται στο μάτι.
  let ids = 0;
  for (const { page, file } of distPages()!) {
    const html = readFileSync(file, 'utf8').replace(/<(script|style)\b[\s\S]*?<\/\1>/g, '');
    const seen = new Map<string, number>();
    for (const m of html.matchAll(/\sid="([^"]+)"/g)) { seen.set(m[1], (seen.get(m[1]) ?? 0) + 1); ids++; }
    const twice = [...seen].filter(([, n]) => n > 1).map(([id, n]) => `${id} ×${n}`);
    assert.deepEqual(twice, [], `${page}: διπλά id — ${twice.join(', ')}`);
    // Και κάθε aria-labelledby / aria-describedby δείχνει σε id που υπάρχει.
    for (const m of html.matchAll(/aria-(?:labelledby|describedby)="([^"]+)"/g))
      for (const id of m[1].split(/\s+/)) assert.ok(seen.has(id), `${page}: aria δείχνει στο «${id}» που δεν υπάρχει`);
  }
  assert.ok(ids > 100, `βρέθηκαν ${ids} id — ο έλεγχος τυφλώθηκε`);
});
