/**
 * Φύλακας προσβασιμότητας στο ΧΤΙΣΜΕΝΟ dist/ (audit «reader» 2026-09-07, R-11).
 *
 * ΤΙ ΕΠΙΑΣΕ: 35 πίνακες χωρίς `<caption>` και τα 10 sparklines του /data με `role="img"` + `aria-label`
 * αλλά χωρίς `<title>` μέσα στο `<svg>`. Λειτουργικά προσβάσιμα — αλλά το όνομα ενός πίνακα ζούσε σε μια
 * επικεφαλίδα ΕΞΩ από αυτόν, και το όνομα ενός SVG σε ένα attribute που δεν ταξιδεύει με το markup. Η
 * μονάδα που ταξιδεύει είναι ο πίνακας / η κάρτα (docs/24 §5.2 κανόνας 1): το caption λέει τι είναι ο
 * πίνακας ΚΑΙ φέρει τη σήμανση ΜΕΤΡΗΣΗ/ΜΟΝΤΕΛΟ όταν ο πίνακας έχει αριθμούς ευρημάτων.
 *
 * ΤΙ ΕΛΕΓΧΕΙ, σε κάθε σελίδα του dist/:
 *   • κάθε `<table>` έχει `<caption>` ως ΠΡΩΤΟ παιδί, με κείμενο (όχι κενό)·
 *   • κάθε `<svg role="img">` έχει `<title>` ως ΠΡΩΤΟ παιδί, με κείμενο.
 * «Πρώτο παιδί» επειδή έτσι το ορίζουν το HTML (caption) και το SVG-AAM (title): ένα `<title>` μετά από
 * σχήματα ή ένα `<caption>` μετά το `<thead>` διαβάζεται από λιγότερα AT, και το HTML parser το
 * μετακινεί ή το αγνοεί. Το `<title>` ΜΕΣΑ σε σχήμα (`<rect><title>`) είναι tooltip, όχι όνομα — δεν
 * μετρά και δεν ελέγχεται εδώ. Το caption μπορεί να είναι `.sr-only` (app.css) όταν υπάρχει ορατή
 * επικεφαλίδα ακριβώς από πάνω· ορατό όταν δεν υπάρχει — τότε φέρει και το ορατό chip.
 *
 * ΓΙΑΤΙ ΣΤΟ dist/ ΚΑΙ ΟΧΙ ΣΤΗΝ ΠΗΓΗ: οι πίνακες γράφονται σε .astro και σε template strings (SVG
 * builders), και ένας `.map()` φτιάχνει δύο πίνακες από μία γραμμή πηγής. Ό,τι βλέπει ο αναγνώστης
 * είναι το HTML — αυτό ελέγχεται, όπως στο glue.test.ts και στο check_numbers.mjs.
 *
 * Τρέξιμο (από app/):  npm test        (το `pretest` χτίζει πρώτα)
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { distPages } from '../../scripts/check_numbers.mjs';

/** Opening tags που πρέπει να έχουν όνομα ως πρώτο παιδί. Τα attributes με `>` μέσα σε quotes δεν κόβουν το tag. */
const OPEN = /<(table|svg)\b((?:"[^"]*"|'[^']*'|[^>])*?)>/g;

/** Ό,τι ακολουθεί αμέσως μετά το opening tag — κενά και σχόλια δεν μετρούν ως «παιδί», κείμενο ναι. */
function after(html: string, i: number): string {
  let j = i;
  for (;;) {
    while (j < html.length && /\s/.test(html[j])) j++;
    if (html.startsWith('<!--', j)) {
      const e = html.indexOf('-->', j);
      j = e < 0 ? html.length : e + 3;
      continue;
    }
    // 2026-09-13 (ia_plan 02): ΤΟ ΠΑΡΑΘΥΡΟ ΗΤΑΝ 600 χαρακτήρες — αρκούσε όσο το chip ήταν ένα
    // `<span class="tag">`. Ένα `<Badge>` γράφει φωλιασμένα spans (sr-only, `.bdg-t`, `.bdg-p`, `.bdg-d`),
    // και ένα caption με δύο badges ξεπερνά τους 600 χαρακτήρες πριν από το `</caption>`: ο φύλακας
    // ανέφερε «χωρίς <caption>» τέσσερις πίνακες (/climate, /method) που το έχουν ως πρώτο παιδί. Ο
    // ΚΑΝΟΝΑΣ ΔΕΝ ΑΛΛΑΖΕΙ (`^<caption` = πρώτο παιδί, με κείμενο)· μεγαλώνει μόνο το παράθυρο ανάγνωσης.
    // Μετρημένο στο dist: το μακρύτερο caption/title είναι 683 χαρακτήρες (/method, πίνακας bias/RMSE)·
    // 2000 ≈ τριπλάσιο, όχι «όσο χωράει». Το fixture του unit test κρατά το κάτω όριο.
    return html.slice(j, j + 2000);
  }
}

const textOf = (s: string) => s.replace(/<[^>]*>/g, '').replace(/\s+/g, ' ').trim();

/** Τα στοιχεία χωρίς όνομα, με τη θέση τους — ώστε το μήνυμα να λέει ΠΟΙΟΣ πίνακας, όχι «κάτι λείπει». */
export function offenders(html: string): string[] {
  const out: string[] = [];
  for (const m of html.matchAll(OPEN)) {
    const [whole, tag, attrs] = m;
    if (tag === 'svg' && !/\brole\s*=\s*"img"/.test(attrs)) continue; // διακοσμητικό (aria-hidden) ή χωρίς ρόλο
    const need = tag === 'table' ? 'caption' : 'title';
    const next = after(html, m.index! + whole.length);
    const hit = new RegExp(`^<${need}\\b[^>]*>([\\s\\S]*?)</${need}>`).exec(next);
    const where = `<${tag}${attrs.trim() ? ' ' + attrs.trim().slice(0, 70) : ''}>`;
    if (!hit) out.push(`${where} χωρίς <${need}> ως πρώτο παιδί · «${textOf(next).slice(0, 70)}…»`);
    else if (!textOf(hit[1])) out.push(`${where} με κενό <${need}>`);
  }
  return out;
}

test('μονάδες τεστ: ο ανιχνευτής θέλει <caption>/<title> ΠΡΩΤΟ παιδί, με κείμενο', () => {
  assert.equal(offenders('<table><caption>Τι είναι</caption><tr><td>1</td></tr></table>').length, 0);
  assert.equal(offenders('<table class="mon">\n  <!-- x -->\n  <caption class="sr-only">Τι <b>είναι</b></caption></table>').length, 0);
  assert.equal(offenders('<table><thead><tr><th>a</th></tr></thead></table>').length, 1);
  assert.equal(offenders('<table><caption> </caption></table>').length, 1, 'κενό caption = χωρίς όνομα');
  assert.equal(offenders('<table><tbody></tbody><caption>αργά</caption></table>').length, 1, 'caption μετά το tbody δεν είναι πρώτο παιδί');
  // 2026-09-13: caption με `<Badge>` μακρύτερο από το παλιό παράθυρο των 600 χαρακτήρων ΠΡΕΠΕΙ να περνά —
  // φρένο ώστε το παράθυρο του `after()` να μη μικρύνει ξανά σιωπηλά κάτω από το markup ενός badge.
  const longCap = `<table><caption>${'λεζάντα '.repeat(60)}<span class="bdg bdg-src bdg-src--model" data-kind="source" data-value="model"><span class="sr-only">Πηγή: </span><span class="bdg-t">ΜΟΝΤΕΛΟ</span></span></caption><tr><td>1</td></tr></table>`;
  assert.ok(longCap.length > 600, `το fixture (${longCap.length}) πρέπει να ξεπερνά το παλιό παράθυρο των 600`);
  assert.equal(offenders(longCap).length, 0, 'caption με badge πάνω από 600 χαρακτήρες διαβάστηκε ως «χωρίς caption»');
  assert.equal(offenders(`<table><thead></thead>${'x'.repeat(700)}<caption>αργά</caption></table>`).length, 1,
    'ένα caption πιο μακριά μέσα στο παράθυρο ΔΕΝ είναι πρώτο παιδί — το ευρύτερο παράθυρο δεν χαλαρώνει τον κανόνα');
  assert.equal(offenders('<svg viewBox="0 0 1 1" role="img" aria-label="x"><title>x</title><path/></svg>').length, 0);
  assert.equal(offenders('<svg role="img" aria-label="x"><path/></svg>').length, 1);
  assert.equal(offenders('<svg role="img" aria-labelledby="t"><path/><title id="t">αργά</title></svg>').length, 1, 'title μετά από σχήμα');
  assert.equal(offenders('<svg aria-hidden="true"><path/></svg>').length, 0, 'διακοσμητικό: δεν χρειάζεται όνομα');
  assert.equal(offenders('<rect><title>tooltip</title></rect>').length, 0);
  assert.equal(offenders('<table><thead/></table><svg role="img"></svg>').length, 2);
});

test('dist/: κάθε <table> με <caption>, κάθε <svg role="img"> με <title> — πρώτο παιδί (R-11)', () => {
  const pages = distPages();
  assert.ok(pages && pages.length > 0, 'χρειάζεται build στο dist/ — τρέξε npm run build');
  const bad: string[] = [];
  let tables = 0, svgs = 0;
  for (const { page, file } of pages!) {
    const html = readFileSync(file, 'utf8');
    tables += (html.match(/<table\b/g) ?? []).length;
    svgs += (html.match(/<svg\b[^>]*\brole="img"/g) ?? []).length;
    for (const o of offenders(html)) bad.push(`${page}: ${o}`);
  }
  assert.deepEqual(bad, [], `στοιχεία χωρίς όνομα (${bad.length}):\n  ${bad.join('\n  ')}`);
  // Ο φύλακας πρέπει να βλέπει κάτι: αν το dist δεν έχει ούτε πίνακα ούτε SVG, δεν πέρασε — τυφλώθηκε.
  assert.ok(tables > 0 && svgs > 0, `dist/ χωρίς πίνακες (${tables}) ή SVG role="img" (${svgs}) — ο έλεγχος δεν βλέπει τίποτα`);
});

/**
 * DoD #13 (docs/30 §11 Charts): κάθε γράφημα του `/data` έχει **και** `<details>` με πίνακα.
 *
 * Το `aria-label` λέει το εύρος· δεν λέει το **σχήμα**. Χωρίς τον πίνακα, ένας χρήστης screen
 * reader μαθαίνει ότι η θερμοκρασία ήταν «18,2 – 23,7 °C» και τίποτα για το πότε ανέβηκε.
 * Ο έλεγχος μετράει ζεύγη: όσα `role="img"` γραφήματα, τόσα `<details class="tbl">`.
 */
test('/data: το διάγραμμα έχει server-rendered ισοδύναμο σε HTML (DoD #13)', () => {
  // ΑΛΛΑΞΕ ΤΟ ΜΕΣΟ, ΟΧΙ Ο ΣΚΟΠΟΣ (Sprint 2). Το `/data` είχε server-rendered SVG, ένα
  // `<details class="tbl">` ανά γράφημα. Τώρα έχει **ένα** διαδραστικό διάγραμμα (uPlot island)
  // που σχεδιάζεται από JS — άρα ο παλιός μετρητής «όσα SVG, τόσα details» μετράει 0 και 0.
  //
  // Η αναλλοίωτη που φυλάει ο έλεγχος δεν ήταν ποτέ το `<details>`: ήταν ότι **ο χρήστης screen
  // reader και ο χρήστης χωρίς JS παίρνουν το ίδιο περιεχόμενο σε κείμενο**. Αυτό ελέγχεται εδώ,
  // πάνω στον πίνακα διαθεσιμότητας που είναι server-rendered.
  const data = distPages()!.find((p) => p.page === '/data');
  assert.ok(data, 'δεν βρέθηκε το /data στο dist/');
  const html = readFileSync(data!.file, 'utf8');

  assert.match(html, /id="plot"[^>]*role="img"/, 'το δοχείο του διαγράμματος δηλώνεται ως εικόνα');
  assert.match(html, /aria-label="[^"]*πίνακ/, 'και το aria-label παραπέμπει στο κειμενικό ισοδύναμο');

  const avail = /<table class="avail"[\s\S]*?<\/table>/.exec(html);
  assert.ok(avail, 'λείπει ο πίνακας διαθεσιμότητας — χωρίς αυτόν η σελίδα είναι κενή χωρίς JS');
  const rows = (avail![0].match(/<tr\b/g) ?? []).length;
  assert.ok(rows > 20,
    `ο πίνακας διαθεσιμότητας έχει ${rows} γραμμές — πρέπει να απαριθμεί ΚΑΘΕ σειρά του καταλόγου`);

  // Και το μήνυμα για τον χρήστη χωρίς JavaScript υπάρχει στο HTML, όχι μόνο στη σκέψη μας.
  assert.match(html, /Χωρίς JavaScript/, 'λείπει η δήλωση για τον αναγνώστη χωρίς JavaScript');
});


/**
 * DoD #12 — αναδιάταξη στα 320 px (WCAG 1.4.10, «200 % zoom»).
 *
 * Στο 200 % zoom ένα παράθυρο 640 px γίνεται 320 CSS px. Ένας πίνακας 6 στηλών δεν χωράει, και
 * **χωρίς δικό του scroll container σέρνει ΟΛΗ τη σελίδα οριζόντια** — ακριβώς η αποτυχία που
 * απαγορεύει το κριτήριο: ο χρήστης πρέπει να κυλά δεξιά-αριστερά για να διαβάσει κάθε γραμμή
 * κειμένου, όχι μόνο τον πίνακα.
 *
 * Ο έλεγχος είναι στατικός επίτηδες: δεν χρειάζεται browser για να ξέρουμε ότι ένας πίνακας
 * χωρίς `.tw` θα ξεχειλίσει. Ό,τι θέλει browser (πραγματικό rendering στα 320 px) μένει
 * χειροκίνητο: το κάνει άνθρωπος πριν από κάθε αλλαγή διάταξης.
 */
test('dist/: κάθε <table> μέσα σε scroll container .tw (DoD #12, reflow 320 px)', () => {
  const pages = distPages();
  const bad: string[] = [];
  let total = 0;
  for (const { page, file } of pages!) {
    const html = readFileSync(file, 'utf8');
    // Κόβουμε το HTML σε κομμάτια που τελειώνουν σε <table και κοιτάμε τι προηγείται.
    for (const m of html.matchAll(/<table\b/g)) {
      total++;
      const before = html.slice(0, m.index);
      const iTw = before.lastIndexOf('class="tw"');
      const iClose = before.lastIndexOf('</div>');
      if (iTw === -1 || iTw < iClose) {
        const around = before.slice(-90).replace(/\s+/g, ' ');
        bad.push(`${page}: πίνακας χωρίς .tw μετά από «…${around.slice(-60)}»`);
      }
    }
  }
  assert.ok(total > 20, `περίμενα δεκάδες πίνακες στο dist, βρήκα ${total} — ο έλεγχος τυφλώθηκε`);
  assert.deepEqual(bad, [], `${bad.length} από ${total} πίνακες χωρίς scroll container:\n  ${bad.join('\n  ')}`);
});

// ΓΙΑΤΙ ΠΡΟΣΤΕΘΗΚΕ (2026-09-11, `24` §2.39). Ο έλεγχος από πάνω επιβεβαίωνε ότι κάθε πίνακας
// είναι ΜΕΣΑ σε scroll container. Δεν έλεγχε ότι ο container είναι **προσβάσιμος**. Και οι 56
// ήταν `<div class="tw">` χωρίς `tabindex`, δηλαδή scrollable regions χωρίς κανέναν τρόπο
// εισόδου από πληκτρολόγιο. Chrome και Firefox τα κάνουν auto-focusable· η **WebKit όχι** —
// δηλαδή ο συνδυασμός VoiceOver + Safari, που είναι ο κανονικός για τυφλούς χρήστες Apple.
// Στον πίνακα 13 στηλών του `/air` οι δεξιές στήλες ήταν απρόσιτες. WCAG 2.1.1 (Level A).
// ΕΝΑΣ ΕΛΕΓΧΟΣ ΠΟΥ ΕΠΙΒΕΒΑΙΩΝΕΙ ΥΠΑΡΞΗ ΔΕΝ ΕΠΙΒΕΒΑΙΩΝΕΙ ΛΕΙΤΟΥΡΓΙΑ.
test('dist/: κάθε .tw είναι εστιάσιμο από πληκτρολόγιο (WCAG 2.1.1)', () => {
  const pages = distPages();
  const bad: string[] = [];
  let total = 0;
  for (const { page, file } of pages!) {
    const html = readFileSync(file, 'utf8');
    for (const m of html.matchAll(/<div\b[^>]*class="tw"[^>]*>/g)) {
      total++;
      if (!/tabindex="0"/.test(m[0])) bad.push(`${page}: ${m[0].slice(0, 70)}`);
    }
  }
  assert.ok(total > 20, `περίμενα δεκάδες .tw στο dist, βρήκα ${total} — ο έλεγχος τυφλώθηκε`);
  assert.deepEqual(bad, [], `${bad.length} από ${total} scroll containers χωρίς tabindex="0":\n  ${bad.join('\n  ')}`);
});

// Τα `.chart` έγιναν scroll containers (`24` §2.49) — άρα ισχύει γι' αυτά ό,τι και για τα
// `.tw`: χωρίς `tabindex` είναι scrollable regions χωρίς είσοδο από πληκτρολόγιο (WCAG 2.1.1).
test('dist/: κάθε κυλιόμενο .chart είναι εστιάσιμο από πληκτρολόγιο (WCAG 2.1.1)', () => {
  const bad: string[] = [];
  let total = 0;
  for (const { page, file } of distPages()!) {
    const html = readFileSync(file, 'utf8');
    for (const m of html.matchAll(/<div\b[^>]*class="chart(?![\w-])[^"]*"[^>]*>/g)) {
      total++;
      if (!/tabindex="0"/.test(m[0])) bad.push(`${page}: ${m[0].slice(0, 70)}`);
    }
  }
  // D-68: τα μεγάλα γραφήματα ζουν σε `.ch-big`, που χωράει πάντα στο πλάτος και δεν κυλά. `.chart` μένει μόνο μέσα σε τεκμήρια που ανοίγουν.
  const big = distPages()!.reduce((n, { file }) => n + (readFileSync(file, 'utf8').match(/<div class="ch-big"/g) ?? []).length, 0);
  assert.ok(total > 0 && total + big >= 10, `${total} κυλιόμενα και ${big} μεγάλα γραφήματα — ο έλεγχος τυφλώθηκε`);
  assert.deepEqual(bad, [], `${bad.length}/${total} χωρίς tabindex:\n  ${bad.join('\n  ')}`);
});

// Κάθε σελίδα έχει ΕΝΑ skip link, στο περιεχόμενο, και ο προορισμός του παίρνει focus (`tabindex="-1"`). Η λωρίδα «τρίτη κατηγορία
// πηγής», που κάποτε έμπαινε ανάμεσα, έφυγε μαζί με τη σελίδα `/point` (D-63).
test('dist/: ένα skip link ανά σελίδα, σε στοιχείο που υπάρχει και εστιάζεται', () => {
  const bad: string[] = [];
  for (const { page, file } of distPages()!) {
    const html = readFileSync(file, 'utf8');
    const skips = [...html.matchAll(/<a class="skip[^"]*" href="([^"]+)"/g)].map((m) => m[1]);
    if (skips.join() !== '#main') { bad.push(`${page}: skip → ${skips.join(', ') || 'κανένα'}`); continue; }
    if (!/<main\b[^>]*id="main"[^>]*tabindex="-1"/.test(html)) bad.push(`${page}: το #main δεν εστιάζεται`);
  }
  assert.deepEqual(bad, [], bad.join('\n  '));
});

/**
 * Και ο κανόνας που το κάνει να δουλεύει: το `.tw` πρέπει να υπάρχει **καθολικά**, όχι ανά
 * σελίδα. Μια νέα σελίδα που ξεχνά να ορίσει `.tw{overflow-x:auto}` θα περνούσε τον παραπάνω
 * έλεγχο με τυλιγμένους πίνακες που δεν κυλούν.
 */
test('app.css: το .tw ορίζεται καθολικά με overflow-x', () => {
  const css = readFileSync(new URL('../styles/app.css', import.meta.url), 'utf8');
  assert.match(css, /\.tw\{[^}]*overflow-x:\s*auto/,
    'το .tw πρέπει να ζει στο app.css — αλλιώς κάθε νέα σελίδα το ξαναγράφει ή το ξεχνά');
  // 2026-09-13 (audit mobile-a11y): χωρίς positioned `.tw`, το `.sr-only` (position:absolute) κάθε <Badge>
  // μέσα σε πίνακα δραπετεύει από το clip κύλισης και φαρδαίνει όλο το έγγραφο (/climate 557 px στα 320).
  assert.match(css, /\.tw\{[^}]*overflow-x:\s*auto[^}]*position:\s*relative/,
    'το .tw πρέπει να είναι containing block (position:relative) — αλλιώς τα .sr-only των badges σέρνουν τη σελίδα');
});

// 2026-09-13 (audit mobile-a11y): 25 `.tw` στο /method και στο /air ήταν στάσεις εστίασης ΧΩΡΙΣ όνομα —
// ο screen reader ανακοίνωνε «ομάδα» 25 φορές. Ένα εστιάσιμο scroll region χρειάζεται role + όνομα, και το
// όνομα πρέπει να δείχνει σε υπαρκτό id (συνήθως το <caption> του πίνακα).
test('dist/: κάθε εστιάσιμο .tw είναι region με όνομα που δείχνει σε υπαρκτό id (WCAG 4.1.2)', () => {
  const bad: string[] = [];
  let total = 0;
  for (const { page, file } of distPages()!) {
    const html = readFileSync(file, 'utf8');
    for (const m of html.matchAll(/<div\b[^>]*class="tw"[^>]*>/g)) {
      if (!/tabindex="0"/.test(m[0])) continue;
      total++;
      const ref = /aria-labelledby="([^"]+)"/.exec(m[0])?.[1];
      if (!/role="region"/.test(m[0]) || !(ref || /aria-label="[^"]+"/.test(m[0]))) {
        bad.push(`${page}: ${m[0].slice(0, 90)}`);
        continue;
      }
      if (ref && !html.includes(`id="${ref}"`)) bad.push(`${page}: aria-labelledby="${ref}" χωρίς στοιχείο`);
    }
  }
  assert.ok(total > 20, `περίμενα δεκάδες .tw στο dist, βρήκα ${total} — ο έλεγχος τυφλώθηκε`);
  assert.deepEqual(bad, [], `${bad.length} από ${total} scroll regions χωρίς όνομα:\n  ${bad.join('\n  ')}`);
});
