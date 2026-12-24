/**
 * Φύλακας ΠΡΟΟΔΕΥΤΙΚΗΣ ΑΠΟΚΑΛΥΨΗΣ στο χτισμένο `dist/` — «πόσο διαβάζει κανείς ΠΡΙΝ κλικάρει».
 *
 * ΤΙ ΕΠΙΑΣΕ (μετρημένο, 2026-09-11). Ο ιδιοκτήτης είδε το ζωντανό site και είπε «έχει πολύ
 * κείμενο και είναι άσχημο». Μετρημένο στο `dist/`, πριν από οποιοδήποτε κλικ, με τον μετρητή
 * παρακάτω: το `/method` έδειχνε **8.668** ορατές λέξεις μέσα στο `<main>` και το `/history`
 * **7.526** — δεκαπλάσιες από τη σελίδα εισόδου. Δεν υπήρχε κανένας φύλακας γι' αυτό: το
 * `ia.test.ts` μετρά τις λέξεις **όλου** του HTML (άρα και ό,τι είναι κλειστό σε `<details>`),
 * που είναι σωστό για το «πόσο μεγάλη είναι η σελίδα» και **τυφλό** για το «πόσο δείχνει».
 *
 * ΕΝΑΣ ΚΑΝΟΝΑΣ (ως 2026-12-22 ήταν δύο): το `visibleBeforeClick`, ό,τι βλέπει ο αναγνώστης χωρίς να ανοίξει
 * τίποτα, μένει κάτω από το κατώφλι. Ο δεύτερος, «το σύνολο των λέξεων δεν πέφτει ποτέ», καταργήθηκε με το D-60:
 * εμπόδιζε να σβηστεί κείμενο που έπαψε να ισχύει. Το τι σβήνεται το κρίνει η ανάγνωση, όχι ένας μετρητής.
 *
 * ΓΙΑΤΙ ΣΤΟ `<main>`: το header/footer/banner τα γράφει το `Base.astro`, που ανήκει σε άλλον.
 * Το κατώφλι των 2.500 μετριέται ΚΑΙ στις δύο
 * εκδοχές, ώστε να μην κρύβεται τίποτα έξω από το `<main>`.
 *
 * Τρέξιμο (από app/):  npm test        (το `pretest` χτίζει πρώτα)
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { distPages } from '../../scripts/check_numbers.mjs';

/**
 * Ορατές λέξεις: ό,τι μένει αφού φύγουν tags, style και script.
 * ΓΙΑΤΙ ΑΝΤΙΓΡΑΦΟ ΚΑΙ ΟΧΙ `import { visibleWords } from './ia.test.ts'`: το `ia.test.ts` είναι
 * αρχείο ΕΛΕΓΧΩΝ — ένα import του καταχωρεί ΚΑΙ τους δέκα ελέγχους του μέσα σε αυτή τη
 * διεργασία, άρα το `npm test` θα τους μετρούσε δύο φορές. Οι ίδιες τρεις μονάδες-δοκιμές
 * τρέχουν και εδώ, ώστε οι δύο υλοποιήσεις να μην αποκλίνουν σιωπηλά.
 */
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
 * Το περιεχόμενο κάθε ΚΛΕΙΣΤΟΥ `<details>` φεύγει· το `<summary>` του μένει, γιατί αυτό ακριβώς
 * διαβάζει ο αναγνώστης πριν αποφασίσει. Ένα `<details open>` μετράει ΟΛΟΚΛΗΡΟ — αλλιώς ένα
 * `open` θα κατέβαζε τον αριθμό χωρίς να κρύψει τίποτα.
 * Δουλεύει από ΜΕΣΑ ΠΡΟΣ ΤΑ ΕΞΩ: το `(?:(?!<details)[\s\S])*?` δέχεται μόνο σώμα **χωρίς** άλλο
 * `<details>`, άρα κάθε γύρος πιάνει τα εσώτατα και ο επόμενος τα περιβάλλοντα. (Ένα σκέτο
 * non-greedy `[\s\S]*?` θα τερμάτιζε στο ΠΡΩΤΟ `</details>` και δεν θα έπτυσσε ποτέ φωλιά.)
 */
export function collapseDetails(html: string): string {
  let prev: string;
  do {
    prev = html;
    html = html.replace(
      /<details(?![^>]*\bopen\b)[^>]*>((?:(?!<details)[\s\S])*?)<\/details>/g,
      (_whole, inner: string) => {
        const s = /<summary[^>]*>[\s\S]*?<\/summary>/.exec(inner);
        return s ? s[0] : ' ';
      },
    );
  } while (html !== prev);
  return html;
}

/** Ορατές λέξεις ΠΡΙΝ από κλικ. */
export const visibleBeforeClick = (html: string): number => visibleWords(collapseDetails(html));

/** Το `<main>` μιας σελίδας — ό,τι ανήκει στη σελίδα και όχι στο layout. */
const mainOf = (html: string): string => /<main[\s\S]*?<\/main>/.exec(html)?.[0] ?? '';

/**
 * ΤΟ ΚΑΤΩΦΛΙ. Δεν είναι αριθμός οθόνης — δεν τυπώνεται σε καμία σελίδα· είναι το σημείο όπου μια
 * σελίδα τεκμηρίωσης παύει να είναι σελίδα και γίνεται έγγραφο.
 */
const MAX_BEFORE_CLICK = 2500;

/** Οι δύο σελίδες τεκμηρίωσης που φυλά αυτό το αρχείο. */
const LONG_PAGES = ['/history', '/method'];

/**
 * ΑΝΩΤΑΤΟ ΑΝΑ ΕΝΟΤΗΤΑ. Το άθροισμα δεν αρκεί: μια σελίδα μπορεί να περάσει τις 2.500 και να τις
 * έχει ΟΛΕΣ σε μία ενότητα — δηλαδή να έχει ακριβώς το πρόβλημα που λύνουμε, σε ένα σημείο.
 */
const MAX_PER_SECTION = 340;

const pages = () => {
  const p = distPages();
  assert.ok(p && p.length > 0, 'χρειάζεται build στο dist/ — τρέξε npm run build');
  return p!;
};

const longPages = () => pages().filter((p) => LONG_PAGES.includes(p.page));

test('μονάδες τεστ: ο μετρητής ορατών λέξεων αγνοεί markup, style και script', () => {
  assert.equal(visibleWords('<p>ένα δύο <b>τρία</b></p>'), 3);
  assert.equal(visibleWords('<style>.a{color:red}</style><p>μία</p>'), 1);
  assert.equal(visibleWords('<script>var a = 1 + 2 + 3;</script><p>μία</p>'), 1);
  assert.equal(visibleWords('<div></div>'), 0);
});

test('μονάδες τεστ: ο μετρητής «πριν από κλικ» κρύβει το σώμα και κρατά το summary', () => {
  const d = '<p>έξω</p><details><summary>δες μέσα</summary><p>ένα δύο τρία τέσσερα</p></details>';
  assert.equal(visibleBeforeClick(d), 3, 'το κλειστό σώμα δεν κρύφτηκε ή χάθηκε το summary');
  assert.equal(visibleWords(d), 7, 'το σύνολο του HTML πρέπει να μένει ακέραιο');
  // Φωλιασμένα: το εξωτερικό είναι κλειστό, άρα φεύγει ΚΑΙ το εσωτερικό summary.
  const nested = '<details><summary>α</summary><details><summary>β</summary><p>γ δ</p></details></details>';
  assert.equal(visibleBeforeClick(nested), 1);
  // Ανοιχτό = ορατό, ολόκληρο.
  assert.equal(visibleBeforeClick('<details open><summary>α</summary><p>β γ</p></details>'), 3);
});

test('dist/: οι δύο μεγάλες σελίδες δείχνουν κάτω από το κατώφλι ΠΡΙΝ από κλικ', () => {
  const bad: string[] = [];
  const seen: string[] = [];
  for (const { page, file } of longPages()) {
    const html = readFileSync(file, 'utf8');
    const inMain = visibleBeforeClick(mainOf(html));
    const whole = visibleBeforeClick(html);
    seen.push(page);
    if (inMain >= MAX_BEFORE_CLICK) bad.push(`${page}: ${inMain} ορατές λέξεις στο <main> πριν από κλικ`);
    if (whole >= MAX_BEFORE_CLICK) bad.push(`${page}: ${whole} ορατές λέξεις σε ΟΛΗ τη σελίδα πριν από κλικ`);
  }
  assert.deepEqual(seen.sort(), LONG_PAGES,
    'δεν βρέθηκαν στο dist/ και οι δύο σελίδες που φυλά αυτό το αρχείο — ο έλεγχος τυφλώθηκε');
  assert.deepEqual(bad, [], bad.join('\n  '));
});

test('dist/: καμία ΕΝΟΤΗΤΑ των μεγάλων σελίδων δεν ξεχειλίζει μόνη της', () => {
  const bad: string[] = [];
  let sections = 0;
  for (const { page, file } of longPages()) {
    const main = mainOf(readFileSync(file, 'utf8'));
    // Κόβουμε στα <h2>: ό,τι προηγείται είναι ο πρόλογος. Οι δώδεκα υποενότητες <h3 class="chk"> της Μεθόδου έγιναν γραμμές (D-68).
    const parts = main.split(/(?=<h2\b)/);
    for (const part of parts) {
      sections++;
      const label = /<h[23]\b[^>]*>([\s\S]*?)<\/h[23]>/.exec(part)?.[1]
        .replace(/<[^>]*>/g, '').replace(/\s+/g, ' ').trim().slice(0, 44) ?? '(πρόλογος)';
      const n = visibleBeforeClick(part);
      if (n > MAX_PER_SECTION) bad.push(`${page} «${label}»: ${n} λέξεις πριν από κλικ`);
    }
  }
  // 2026-12-24 (D-68): 16 ενότητες στις δύο σελίδες, ήταν 28 με τις δώδεκα υποενότητες. Το όριο ανά ενότητα έμεινε ίδιο, άρα έγινε αυστηρότερο.
  assert.ok(sections >= 16, `κόπηκαν ${sections} ενότητες — ο έλεγχος τυφλώθηκε`);
  assert.deepEqual(bad, [], bad.join('\n  '));
});

test('dist/: κανένα <details open> — ένα ανοιχτό πτυσσόμενο ακυρώνει τη μέτρηση', () => {
  const bad: string[] = [];
  for (const { page, file } of longPages()) {
    const html = readFileSync(file, 'utf8');
    for (const m of html.matchAll(/<details\b[^>]*\bopen\b[^>]*>/g)) bad.push(`${page}: ${m[0]}`);
  }
  assert.deepEqual(bad, [], bad.join('\n  '));
});

test('dist/: κάθε <summary> λέει ΤΙ ΕΧΕΙ ΜΕΣΑ — όχι «περισσότερα»', () => {
  const bad: string[] = [];
  let total = 0;
  for (const { page, file } of longPages()) {
    const html = readFileSync(file, 'utf8');
    for (const m of html.matchAll(/<summary\b[^>]*>([\s\S]*?)<\/summary>/g)) {
      total++;
      const txt = m[1].replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();
      if (visibleWords(m[1]) < 4) bad.push(`${page}: «${txt}» — πολύ σύντομο για να πει τι κρύβει`);
      if (/^(περισσότερα|δείτε περισσότερα|λεπτομέρειες|more)\b/i.test(txt)) {
        bad.push(`${page}: «${txt}» — ετικέτα χωρίς περιεχόμενο`);
      }
    }
  }
  assert.ok(total > 10, `βρέθηκαν ${total} <summary> — ο έλεγχος τυφλώθηκε`);
  assert.deepEqual(bad, [], bad.join('\n  '));
});
