/**
 * Φύλακας ΤΟΥ ΔΙΠΛΩΜΑΤΟΣ ΚΑΙ ΤΗΣ ΡΑΓΑΣ, στο ΧΤΙΣΜΕΝΟ `dist/` (`docs/design/IDENTITY.md`).
 *
 * ΤΙ ΕΠΙΑΣΕ. Τρεις σελίδες με δεδομένα τρίτων ξανάγραφαν την ίδια επιφύλαξη σε κάθε ενότητα: **4.401 / 4.215 / 2.429** λέξεις
 * που έφταναν στον αναγνώστη χωρίς να ζητηθούν. Ο ιδιοκτήτης το απέρριψε με τρεις λέξεις: «έχει πολύ κείμενο».
 *
 * ΤΙ ΕΛΕΓΧΕΙ — συμπεριφορά, όχι ύπαρξη:
 *   • πόσες λέξεις φτάνουν στον αναγνώστη **πριν ανοίξει οτιδήποτε**, σε ΚΑΘΕ σελίδα·
 *   • ότι οι επιφυλάξεις που μπήκαν σε κουτί υπάρχουν ακόμη, αυτολεξεί·
 *   • ότι κανένα `<summary>` δεν κρύβει **αριθμό**: ένας αριθμός σε κλειστό κουτί είναι ισχυρισμός που δεν διαβάζεται·
 *   • ότι κάθε `<h2>` μένει **έξω** από το `<details>` του: αλλιώς χάνεται ο σκελετός της σελίδας μόλις κλείσουν τα κουτιά·
 *   • ότι η ράγα **συμφωνεί με το badge μέσα στο μπλοκ της**, και έχει κείμενο-ισοδύναμο στη σελίδα που τη χρησιμοποιεί.
 *
 * ΤΙ ΑΛΛΑΞΕ 2026-12-23 (D-63). Οι δύο από τις τρεις σελίδες έφυγαν: οι κανόνες του διπλώματος ισχύουν πια για όλες, και της ράγας
 * για όποια έχει ράγα. ΕΦΥΓΕ το αντίβαρο «τουλάχιστον 2.600 λέξεις με όλα ανοιχτά»: ζητούσε κείμενο, και το ελάχιστο όριο
 * λέξεων καταργήθηκε με το D-60 (κανόνας 6). Το όριο των 1.800 μένει ως έχει, όπως και ο τρόπος που μετριέται.
 *
 * ΓΙΑΤΙ ΣΤΟ dist/: ό,τι βλέπει ο αναγνώστης είναι το HTML — ίδιος λόγος με τα `a11y.test.ts`,
 * `ia.test.ts`, `charts.test.ts` και `check_numbers.mjs`.
 *
 * ΠΡΟΣΟΧΗ ΣΤΟ ΟΝΟΜΑ: το `ia.test.ts` εξάγει ήδη `visibleWords()`, που **ΔΕΝ διπλώνει** τα
 * `<details>` — μετρά όλο το κείμενο. Είναι άλλο μέγεθος, με άλλον σκοπό (κατώφλι «μεγάλης
 * σελίδας»). Η συνάρτηση εδώ λέγεται `wordsBeforeOpening` ακριβώς για να μη συγχέονται.
 *
 * Τρέξιμο (από app/):  npm test        (το `pretest` χτίζει πρώτα)
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { distPages } from '../../scripts/check_numbers.mjs';

/**
 * ΤΟ ΚΑΤΩΦΛΙ. **ΔΕΝ είναι αριθμός οθόνης** — δεν τυπώνεται πουθενά· είναι ο προϋπολογισμός
 * της σελίδας. Μπαίνει στα 1.800 επειδή κάτω από εκεί μια σελίδα διαβάζεται με δύο-τρεις κυλίσεις.
 */
const BUDGET = 1800;

/** Αφαιρεί το ΠΕΡΙΕΧΟΜΕΝΟ κάθε `<details>`, κρατώντας μόνο το `<summary>` του. */
export function collapseDetails(html: string): string {
  let out = '', i = 0;
  for (;;) {
    const o = html.indexOf('<details', i);
    if (o < 0) { out += html.slice(i); break; }
    out += html.slice(i, o);
    let depth = 0, end = -1;
    const re = /<\/?details\b/g; re.lastIndex = o;
    let m: RegExpExecArray | null;
    while ((m = re.exec(html))) {
      if (m[0] === '<details') depth++;
      else { depth--; if (depth === 0) { end = m.index + '</details>'.length; break; } }
    }
    if (end < 0) { out += html.slice(o); break; }
    const sm = /<summary[^>]*>([\s\S]*?)<\/summary>/i.exec(html.slice(o, end));
    out += sm ? `<summary>${sm[1]}</summary>` : '';
    i = end;
  }
  return out;
}

const words = (html: string): number => {
  const t = html
    .replace(/<script[\s\S]*?<\/script>/g, ' ')
    .replace(/<style[\s\S]*?<\/style>/g, ' ')
    .replace(/<[^>]*>/g, ' ')
    .replace(/&[a-z]+;|&#\d+;/gi, ' ');
  return (t.match(/\S+/g) ?? []).length;
};

/** Λέξεις που φτάνουν στον αναγνώστη ΠΡΙΝ ανοίξει οποιοδήποτε `<details>`. */
export const wordsBeforeOpening = (html: string): number => words(collapseDetails(html));
/** Λέξεις με ΟΛΑ ανοιχτά — η απόδειξη ότι δεν διαγράφηκε τίποτα. */
export const wordsWithAllOpen = (html: string): number => words(html);

const pages = () => {
  const p = distPages();
  assert.ok(p && p.length > 0, 'χρειάζεται build στο dist/ — τρέξε npm run build');
  return p!;
};
test('μονάδες τεστ: ο μετρητής διπλώνει το <details> και κρατά το <summary>', () => {
  assert.equal(wordsBeforeOpening('<p>ένα δύο</p><details><summary>τρία</summary><p>τέσσερα πέντε έξι</p></details>'), 3);
  assert.equal(wordsWithAllOpen('<p>ένα δύο</p><details><summary>τρία</summary><p>τέσσερα πέντε έξι</p></details>'), 6);
  // Φωλιασμένα: το εξωτερικό τα καταπίνει όλα, μένει μόνο το δικό του summary.
  assert.equal(wordsBeforeOpening('<details><summary>α</summary><details><summary>β</summary>γ</details></details>'), 1);
  // Ασυμβίβαστο markup δεν κρεμάει τον μετρητή.
  assert.equal(wordsBeforeOpening('<details><summary>α</summary>β'), 2);
});

// ── 1. Ο προϋπολογισμός της σελίδας, και οι επιφυλάξεις που δεν πέφτουν μαζί του ─────────

test('dist/: καμία σελίδα δεν στέλνει πάνω από τον προϋπολογισμό λέξεων πριν ανοίξει τίποτα', () => {
  const bad: string[] = [];
  for (const { page, file } of pages()) {
    const n = wordsBeforeOpening(readFileSync(file, 'utf8'));
    if (n > BUDGET) bad.push(`${page}: ${n} λέξεις πριν το άνοιγμα, προϋπολογισμός ${BUDGET}`);
  }
  assert.deepEqual(bad, [], bad.join('\n  '));
});

/**
 * ΔΕΝ ΠΥΡΟΔΟΤΕΙΤΑΙ ΣΤΟΝ ΠΑΛΙΟ ΚΩΔΙΚΑ — δηλωμένο. Οι προτάσεις υπήρχαν και πριν, ορατές.
 * Μένει γιατί ελέγχει το ΜΟΝΟ πράγμα που ο προϋπολογισμός λέξεων δεν πιάνει: ότι η μείωση
 * δεν έφαγε **συγκεκριμένες** επιφυλάξεις. Ένας μετρητής λέξεων περνά και με σβησμένη
 * επιφύλαξη, αρκεί να μπει άλλη πρόζα στη θέση της.
 */
test('dist/: οι επιφυλάξεις που μετακόμισαν πίσω από <summary> ΥΠΑΡΧΟΥΝ ακόμη στη σελίδα', () => {
  const must: Record<string, string[]> = {
    '/climate': [
      'Είναι μοντέλο, όχι μέτρηση',
      'N_eff',
      'Theil',
      'δεν τρέχει ελεύθερο',
    ],
    '/weather': [
      'Είναι αέρας, όχι νερό',
      'δεν πρέπει να διαβαστεί ως δήλωση συμμόρφωσης',
      'SERVICE',
    ],
  };
  const bad: string[] = [];
  let checked = 0;
  for (const page of Object.keys(must)) {
    const html = readFileSync(pages().find((p) => p.page === page)!.file, 'utf8');
    for (const phrase of must[page]) {
      checked++;
      if (!html.includes(phrase)) bad.push(`${page}: χάθηκε η φράση «${phrase}»`);
    }
  }
  assert.ok(checked >= 7, `ελέγχθηκαν ${checked} φράσεις — ο έλεγχος τυφλώθηκε`);
  assert.deepEqual(bad, [], bad.join('\n  '));
});

// ── 2. Η ράγα λέει την ίδια πηγή με το badge που είναι μέσα της ──────────────────────────

/** Τα badge που χρησιμοποιεί το σύστημα για να πει την πηγή ΜΕΣΑ στη μονάδα (§5.2, §5.6). */
const BADGE = /<span[^>]*class="(?:src|mdl|sat|prod|mes)[^"]*"[^>]*>([\s\S]*?)<\/span>/g;
/**
 * 2026-09-13 (ia_plan 02): το `<Badge kind="source">` γράφει `class="bdg bdg-src …"` με ΦΩΛΙΑΣΜΕΝΑ spans
 * (sr-only «Πηγή:», `.bdg-t`, `.bdg-p`, `.bdg-d`). Το BADGE παραπάνω δεν το βλέπει — και με lazy `</span>` θα
 * σταματούσε στο πρώτο εσωτερικό span, διαβάζοντας μόνο «Πηγή:». Εδώ πιάνεται ολόκληρο το badge. Οι
 * κανόνες (α)–(δ) μένουν ίδιοι· αλλάζει μόνο ο αναγνώστης. Μόνο ο άξονας ΠΗΓΗΣ (`bdg-src`): ένα badge
 * ετοιμότητας ή διαθεσιμότητας δεν λέει από πού ήρθε ο αριθμός.
 */
const BDG = /<span[^>]*class="bdg bdg-src\b[^"]*"[^>]*>((?:<span[^>]*>[^<]*<\/span>)*)<\/span>/g;
// Μόνο οι ΚΑΡΤΕΣ (`<div class="rail …">`). Στη Μέθοδο και στο Λιμάνι η ράγα είναι σε `<details>` που συγκρίνουν δύο πηγές: εκεί λέει
// ποια είναι η αναφορά, όχι ποια είναι η μόνη, και ο κανόνας (γ) δεν έχει νόημα.
const RAIL = /<div[^>]*class="rail (r-sat|r-inst|r-mod)"[^>]*>/g;

/** Το μπλοκ μιας ράγας: από το opening div ως το ταιριαστό `</div>`. */
function railBlock(html: string, start: number): string {
  let depth = 0;
  const re = /<\/?div\b/g; re.lastIndex = start;
  let m: RegExpExecArray | null;
  while ((m = re.exec(html))) {
    if (m[0] === '<div') depth++;
    else { depth--; if (depth === 0) return html.slice(start, m.index); }
  }
  return html.slice(start);
}

test('dist/: κάθε ράγα συμφωνεί με το badge πηγής ΜΕΣΑ στο μπλοκ της — και δεν ταξιδεύει ποτέ μόνη', () => {
  const bad: string[] = [];
  let rails = 0;
  for (const { page, file } of pages()) {
    const html = readFileSync(file, 'utf8');
    for (const m of html.matchAll(RAIL)) {
      rails++;
      const kind = m[1];
      const block = railBlock(html, m.index!);
      const badges = [...block.matchAll(BADGE), ...block.matchAll(BDG)].map((b) => b[1].replace(/<[^>]*>/g, '').replace(/\s+/g, ' ').trim());
      const where = `${page} ράγα ${kind}`;
      // (α) Η ράγα είναι ΕΝΙΣΧΥΣΗ, όχι μοναδικός φορέας: χωρίς badge μέσα, ένα screenshot
      //     του μπλοκ δεν λέει από πού ήρθε ο αριθμός — ακριβώς το λάθος του §2.49.
      if (badges.length === 0) { bad.push(`${where}: κανένα badge πηγής μέσα στο μπλοκ`); continue; }
      const model = badges.some((b) => b.includes('ΜΟΝΤΕΛΟ'));
      const third = badges.some((b) => b.includes('ΜΕΤΡΗΣΗ ΤΡΙΤΟΥ'));
      // (β) Αραιή ράγα = κελί μοντέλου. Χωρίς badge ΜΟΝΤΕΛΟ μέσα, η ράγα λέει ψέματα.
      if (kind === 'r-mod' && !model) bad.push(`${where}: αραιή ράγα σε μπλοκ χωρίς badge ΜΟΝΤΕΛΟ — ${badges.join(' | ')}`);
      // (γ) Πυκνή ράγα = δορυφορικό pixel στα 409 m. Ένα ΜΟΝΤΕΛΟ μέσα της είναι αντίφαση.
      if (kind === 'r-sat' && model) bad.push(`${where}: πυκνή ράγα σε μπλοκ που περιέχει ΜΟΝΤΕΛΟ — ${badges.join(' | ')}`);
      // (δ) Μεσαία ράγα = όργανο τρίτου μέσα στο νερό.
      if (kind === 'r-inst' && !third) bad.push(`${where}: μεσαία ράγα χωρίς badge ΜΕΤΡΗΣΗ ΤΡΙΤΟΥ — ${badges.join(' | ')}`);
    }
  }
  assert.ok(rails >= 5, `βρέθηκαν ${rails} ράγες — ο έλεγχος τυφλώθηκε`);
  assert.deepEqual(bad, [], bad.join('\n  '));
});

test('dist/: ο κώδικας της ράγας έχει κείμενο-ισοδύναμο, και η λεζάντα δείχνει ΑΚΡΙΒΩΣ όσες ράγες υπάρχουν', () => {
  const bad: string[] = [];
  let withRails = 0;
  for (const { page, file } of pages()) {
    const html = readFileSync(file, 'utf8');
    const kinds = new Set([...html.matchAll(RAIL)].map((m) => m[1]));
    const legend = /<p[^>]*class="raillegend"[^>]*>([\s\S]*?)<\/p>/.exec(html);
    if (kinds.size === 0) continue;
    withRails++;
    if (!legend) { bad.push(`${page}: ${kinds.size} ράγες χωρίς λεζάντα — ο κώδικας είναι μόνο οπτικός`); continue; }
    // Η λεζάντα πρέπει να δείχνει το δείγμα ΚΑΘΕ ράγας που χρησιμοποιεί η σελίδα, και κανένα άλλο.
    const shown = new Set([...legend[1].matchAll(/<i[^>]*class="(r-sat|r-inst|r-mod)"/g)].map((m) => m[1]));
    for (const k of kinds) if (!shown.has(k)) bad.push(`${page}: η λεζάντα δεν δείχνει τη ράγα ${k}`);
    for (const k of shown) if (!kinds.has(k)) bad.push(`${page}: η λεζάντα διδάσκει ράγα ${k} που η σελίδα δεν χρησιμοποιεί`);
    // Και δεν φέρνει ΝΕΟ αριθμό οθόνης: οι αποστάσεις ζουν μετρημένες στις κάρτες.
    const text = legend[1].replace(/<[^>]*>/g, ' ');
    assert.doesNotMatch(text, /\d/, `${page}: η λεζάντα της ράγας περιέχει ψηφίο`);
  }
  assert.ok(withRails >= 1, `${withRails} σελίδες με ράγα — ο έλεγχος τυφλώθηκε`);
  assert.deepEqual(bad, [], bad.join('\n  '));
});

// ── 3. Το δίπλωμα δεν κρύβει ισχυρισμό, και δεν καταπίνει τον σκελετό ────────────────────

/**
 * Ο κανόνας γίνεται εύκολα θύμα της επόμενης επεξεργασίας: το «Ο πίνακας των 39 ετών» στεκόταν στη Μέθοδο ως τις 2026-12-23.
 * ΕΞΑΙΡΟΥΝΤΑΙ οι λίστες του /data: εκεί το `<summary>` είναι η ίδια η γραμμή (έτος, επεισόδιο), όχι το καπάκι ενός κουτιού.
 */
test('dist/: κανένα <summary> δεν κρύβει ψηφίο — το κλειστό κουτί δεν είναι θέση για ισχυρισμό', () => {
  const bad: string[] = [];
  let checked = 0;
  for (const { page, file } of pages()) {
    const html = readFileSync(file, 'utf8');
    for (const m of html.matchAll(/<details([^>]*)>\s*<summary[^>]*>([\s\S]*?)<\/summary>/g)) {
      if (/id="TOX-|class="fold yr"/.test(m[1])) continue;
      checked++;
      const t = m[2].replace(/<[^>]*>/g, '').replace(/\s+/g, ' ').trim();
      if (/\d/.test(t)) bad.push(`${page}: «${t.slice(0, 60)}»`);
      // …και λέει ΤΙ έχει μέσα: ένα «Περισσότερα» είναι κλικ στα τυφλά.
      if (t.split(/\s+/).length < 3) bad.push(`${page}: summary χωρίς περιεχόμενο — «${t}»`);
    }
  }
  assert.ok(checked >= 20, `βρέθηκαν ${checked} summary — ο έλεγχος τυφλώθηκε`);
  assert.deepEqual(bad, [], bad.join('\n  '));
});

/**
 * Ο κανόνας που κάνει τη σελίδα να διαβάζεται κλειστή: αν ο τίτλος της ενότητας μπει μέσα στο κουτί, η κλειστή σελίδα χάνει τον σκελετό της.
 */
test('dist/: κάθε <h2> μένει ΕΞΩ από το <details> του — η κλειστή σελίδα κρατά τον σκελετό της', () => {
  const bad: string[] = [];
  let h2s = 0;
  for (const { page, file } of pages()) {
    const html = readFileSync(file, 'utf8');
    const closed = collapseDetails(html);
    for (const m of html.matchAll(/<h2\b[^>]*>([\s\S]*?)<\/h2>/g)) {
      h2s++;
      if (!closed.includes(m[0])) {
        bad.push(`${page}: ο τίτλος «${m[1].replace(/<[^>]*>/g, '').trim().slice(0, 40)}» εξαφανίζεται όταν κλείσουν τα κουτιά`);
      }
    }
  }
  assert.ok(h2s >= 15, `βρέθηκαν ${h2s} <h2> — ο έλεγχος τυφλώθηκε`);
  assert.deepEqual(bad, [], bad.join('\n  '));
});
