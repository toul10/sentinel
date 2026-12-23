/**
 * ΤΡΕΙΣ ΚΡΙΣΙΜΟΙ ΕΛΕΓΧΟΙ ΤΟΥ Sprint 2 — σημασιολογία, φρεσκάδα, ταυτότητα πηγής.
 *
 * Δεν ελέγχουν εμφάνιση. Ελέγχουν ότι το προϊόν **δεν λέει πράγματα που δεν ξέρει**, και ότι
 * κάθε αριθμός που δείχνει κουβαλά **πότε** και **από πού**.
 *
 * Τρέξιμο: npm test  (το pretest χτίζει)
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { distPages } from '../../scripts/check_numbers.mjs';
import { pageId } from './routes.mjs';
import * as ekby from './reference/ekby.ts';
import * as chl from './reference/chl.ts';
import { official, isStale } from './reference/official.ts';
import { conclusions } from './reference/conclusions.ts';
import { HOME } from './regions.ts';
// §8 (2026-09-13): το παράθυρο μερικού έτους υπολογίζεται από το CSV, με τα ίδια ονόματα μηνών και την ίδια μορφή αριθμού με τη σελίδα.
import { MONTHS_EL } from './reference/air.ts';
import { readPattern, reqNum } from './reference/patternsCsv.ts';
import { num } from './format.ts';

const pages = () => distPages()!;
const pageHtml = (p: string) => readFileSync(pages().find((x) => x.page === p)!.file, 'utf8');
const visible = (html: string) =>
  html.replace(/<(script|style)[\s\S]*?<\/\1>/g, '')
      .replace(/<!--[\s\S]*?-->/g, '')
      .replace(/<[^>]+>/g, ' ')
      .replace(/\s+/g, ' ');

// ═══ 1. ΣΗΜΑΣΙΟΛΟΓΙΑ ΚΑΘΕΣΤΩΤΟΣ ═════════════════════════════════════════════════════════════
test('ΣΗΜΑΣΙΟΛΟΓΙΑ: καμία δήλωση ασφάλειας ή καταλληλότητας, σε καμία σελίδα', () => {
  // ΓΙΑΤΙ ΥΠΑΡΧΕΙ: δεν μετράμε τίποτα που να στηρίζει τέτοια δήλωση. Η κοντινότερη επίσημη
  // δειγματοληψία απέχει 7,88 km, δικό μας όργανο δεν υπάρχει, και η αρχή που κρίνει την
  // καταλληλότητα των υδάτων κολύμβησης είναι άλλη (ΥΠΕΝ).
  const BANNED = [
    /\bασφαλ[έήήςές]/i,                       // ασφαλές / ασφαλής / ασφαλή
    /νερό\s+είναι\s+καθαρ/i,
    /κατάλληλο\s+για\s+(κολύμβηση|κατανάλωση|βρώση)/i,
    /\bSAFE\b/i,
    /safe\s+to\s+(eat|swim)/i,
  ];
  const bad: string[] = [];
  for (const { page, file } of pages()) {
    const t = visible(readFileSync(file, 'utf8'));
    for (const re of BANNED) {
      const m = re.exec(t);
      if (m) bad.push(`${page}: «${t.slice(Math.max(0, m.index - 40), m.index + 60).trim()}»`);
    }
  }
  assert.deepEqual(bad, [], bad.join('\n  '));
});

test('ΣΗΜΑΣΙΟΛΟΓΙΑ: καμία ζώνη δεν χαρακτηρίζεται «ανοιχτή»', () => {
  // Η λέξη «ανοιχτή» υπονοεί άδεια. Καμία απόφαση δεν τη δίνει: μια άρση λέει «επιτρέπουμε
  // την αλιεία», δηλαδή αίρει μέτρο — δεν πιστοποιεί κατάσταση νερού. Η επιτρεπτή διατύπωση
  // είναι **«δεν βρέθηκε ενεργός περιορισμός»**.
  const bad: string[] = [];
  for (const { page, file } of pages()) {
    const t = visible(readFileSync(file, 'utf8'));
    if (/ζών[εη]ς?\s+ανοιχτ/i.test(t) || /ανοιχτ[έήής]+\s+ζών/i.test(t)) bad.push(`${page}`);
    // ΓΕΝΙΚΕΥΘΗΚΕ 2026-09-12: ο παρονομαστής ήταν καρφωμένος στο 7 και η ζώνη ΠΑΛΙΟΜΑΝΑΣ τον
    // έκανε 8 — ο έλεγχος θα τυφλωνόταν σιωπηλά στο ίδιο ακριβώς μοτίβο που γράφτηκε να πιάνει.
    if (/\d\s*\/\s*\d\s*ζών/i.test(t)) bad.push(`${page}: μοτίβο «Χ/Ψ ζώνες» — διαβάζεται ως «ανοιχτές»`);
  }
  assert.deepEqual(bad, [], `«ανοιχτή ζώνη» δεν στηρίζεται από καμία απόφαση: ${bad.join(', ')}`);
});

test('ΣΗΜΑΣΙΟΛΟΓΙΑ: η επιτρεπτή διατύπωση υπάρχει όντως εκεί που μιλάμε για όστρακα', () => {
  // Ο αρνητικός έλεγχος μόνος του περνά και σε κενή σελίδα. Αυτός κλειδώνει το ΘΕΤΙΚΟ. Ως τις 2026-12-23 οι ζώνες ζούσαν
  // στην αρχική· τώρα στη «Θάλασσα & νερά» (D-63). Ο αριθμός λέγεται στον ενικό όταν είναι ένας.
  const t = visible(pageHtml('/sea').replace(/<details[\s\S]*?<\/details>/g, ' '));
  // ΚΑΙ ΠΡΕΠΕΙ ΝΑ ΛΕΕΙ ΣΕ ΤΙ. Τα ονόματα από κάτω είναι ονόματα παραλιών· χωρίς αυτή τη λέξη
  // το «0 ενεργοί περιορισμοί» διαβάζεται ως πιστοποιητικό κολύμβησης.
  assert.match(t, /\d+ (?:ενεργός περιορισμός|ενεργοί περιορισμοί) διάθεσης οστράκων σε \d+ ζώνες/,
    'η σελίδα μετρά ΠΕΡΙΟΡΙΣΜΟΥΣ διάθεσης οστράκων, όχι «ανοιχτές ζώνες»');
  assert.match(t, /Δεν αφορά κολύμβηση/, 'η άρνηση κολύμβησης πρέπει να είναι ΟΡΑΤΗ, όχι μέσα σε <details>');
  if (official().zones.some((z) => z.status !== 'RESTRICTED')) {
    assert.match(t, /Δεν βρέθηκε ενεργός περιορισμός/, 'κάθε ζώνη χωρίς μέτρο το λέει με τη διατύπωση που στηρίζεται');
  }
  // Στην αρχική η πρόταση για τα όστρακα δεν ταξιδεύει ποτέ χωρίς την ίδια άρνηση.
  if (conclusions(new Date(), HOME).some((c) => c.topic === 'shellfish' && c.speaks)) {
    assert.match(visible(pageHtml('/')), /Δεν αφορά κολύμβηση/, 'αρχική: η πρόταση για τα όστρακα χωρίς την άρνηση κολύμβησης');
  }
});

// ═══ 2. ΦΡΕΣΚΑΔΑ ═════════════════════════════════════════════════════════════════════════════
test('ΦΡΕΣΚΑΔΑ: κάθε ζώνη δηλώνει ημερομηνία απόφασης', () => {
  // Ένας αριθμός χωρίς χρόνο δεν είναι περιβαλλοντική πληροφορία.
  const items = pageHtml('/sea').match(/<li class="zrow[^"]*"[\s\S]*?<\/li>/g) ?? [];
  assert.equal(items.length, official().zones.length, `βρέθηκαν ${items.length} ζώνες στην οθόνη`);
  assert.ok(items.length >= 7, 'ο έλεγχος τυφλώθηκε');
  for (const li of items) {
    assert.match(li, /Τελευταία επίσημη απόφαση/, 'ζώνη χωρίς ημερομηνία απόφασης');
    assert.match(li, /\d{4}/, 'ζώνη χωρίς έτος στην ημερομηνία');
    assert.match(li, /href="https:\/\/diavgeia\.gov\.gr/, 'ζώνη χωρίς σύνδεσμο στην απόφαση');
  }
});

test('ΦΡΕΣΚΑΔΑ: το παλιό διοικητικό αρχείο σημαίνεται ρητά, σε ΟΣΕΣ ζώνες είναι παλιό', () => {
  const o = official(), old = o.zones.filter((z) => isStale(z, o.staleThreshold)).length;
  assert.equal(pageHtml('/sea').split('διοικητικό αρχείο είναι παλιό').length - 1, old,
    'παλιά διοικητική πληροφορία δεν γίνεται τρέχουσα περιβαλλοντική');
});

test('ΦΡΕΣΚΑΔΑ: ο συγχρονισμός πηγής είναι ΧΩΡΙΣΤΟΣ από την ημερομηνία απόφασης', () => {
  // Δύο διαφορετικά πράγματα: πότε ΕΜΕΙΣ διαβάσαμε τη Διαύγεια, και πότε αποφάσισε η αρχή.
  const t = visible(pageHtml('/sea'));
  assert.match(t, /Συγχρονισμός πηγής/, 'λείπει ο χρόνος συγχρονισμού');
  assert.match(t, /Δεν είναι πότε δειγματολήφθηκε το νερό/,
    'ο συγχρονισμός πρέπει να δηλώνει ρητά ότι ΔΕΝ είναι η ώρα δειγματοληψίας');
});

test('ΔΟΡΥΦΟΡΟΣ: καμία απόλυτη διατύπωση — η αποτυχία σε ένα σημείο δεν είναι αποτυχία του δορυφόρου', () => {
  // ΤΟ ΛΑΘΟΣ ΠΟΥ ΤΟ ΓΕΝΝΗΣΕ (`24` §2.90). Η αρχική έγραφε «στο pixel του μυχού η χλωροφύλλη δίνει
  // 0 από 57 έγκυρες ανακτήσεις … αποτυγχάνει η ατμοσφαιρική διόρθωση … και καμία προσπάθεια δεν το
  // αλλάζει». Και τα τρία σκέλη ήταν λάθος: το **57 είναι το πλήθος των επεισοδίων**, η μέτρηση
  // γίνεται στο pixel της **ζώνης κάθε επεισοδίου** (όχι του σταθμού), και η αιτία που γράφει η
  // πηγή είναι **νέφωση**. Το ίδιο έγγραφο δίνει 6/57 και 7/57 με χωρικό παράθυρο.
  // Ο κανόνας: η σελίδα λέει ότι η παρατήρηση ΣΤΟ ΣΗΜΕΙΟ είναι αραιή — ποτέ ότι ο δορυφόρος
  // απέτυχε, ποτέ ότι τίποτα δεν το αλλάζει.
  const ABSOLUTE = [
    /δεν υπάρχουν δορυφορικ/i,
    /καμία δορυφορική (παρατήρηση|πηγή|ανάκτηση)/i,
    /καμία προσπάθεια δεν το αλλάζει/i,
    /δορυφορικά δεδομένα (δεν είναι|δεν ε?ίναι) διαθέσιμα/i,
    /ο δορυφόρος (απέτυχε|δεν δουλεύει)/i,
  ];
  const bad: string[] = [];
  for (const { page, file } of pages()) {
    const t = visible(readFileSync(file, 'utf8'));
    for (const re of ABSOLUTE) {
      const m = re.exec(t);
      if (m) bad.push(`${page}: «${m[0]}»`);
    }
  }
  assert.deepEqual(bad, [], `απόλυτη διατύπωση για τον δορυφόρο (η αποτυχία σε ένα σημείο δεν είναι αποτυχία του δορυφόρου, \`24\` §2.90):\n  ${bad.join('\n  ')}`);
  // Το θετικό σκέλος (η πρόταση κάλυψης, με την αιτία της, αυτούσια) ελέγχεται στο `sea.test.ts`.
});

test('ΖΩΝΕΣ: η λέξη στην πρόζα συμφωνεί με το πλήθος των δεδομένων', () => {
  // ΤΟ ΣΦΑΛΜΑ ΠΟΥ ΤΟ ΓΕΝΝΗΣΕ (`24` §2.91). Η ζώνη ΠΑΛΙΟΜΑΝΑΣ έλειπε επί δεκαετία· όταν μπήκε,
  // τα δεδομένα έγιναν **οκτώ ζώνες** ενώ η πρόζα έγραφε **«επτά»** σε τέσσερις σελίδες — και
  // ΚΑΝΕΝΑΣ από τους 289 φύλακες δεν το είδε, γιατί όλοι έλεγχαν αριθμούς, κανένας τη λέξη.
  // Το «μη αφήσεις πουθενά μεικτή κατάσταση 7/8» χρειάζεται εκτελέσιμο έλεγχο, όχι προσοχή.
  const WORDS: Record<number, string> = {
    5: 'πέντε', 6: 'έξι', 7: 'επτά', 8: 'οκτώ', 9: 'εννέα', 10: 'δέκα',
  };
  const zonesJson = JSON.parse(
    readFileSync(new URL('../../../data/derived/zone_status.json', import.meta.url), 'utf8'),
  ) as { zones: Record<string, unknown> };
  const n = Object.keys(zonesJson.zones).length;
  const right = WORDS[n];
  assert.ok(right, `${n} ζώνες — δεν υπάρχει λέξη στον πίνακα, πρόσθεσέ την`);
  const wrong = Object.entries(WORDS).filter(([k]) => Number(k) !== n).map(([, w]) => w);

  const bad: string[] = [];
  for (const { page, file } of pages()) {
    const t = visible(readFileSync(file, 'utf8'));
    for (const w of wrong) {
      const re = new RegExp(`${w}\\s+ζών(ες|ων|ε)`, 'i');
      const m = re.exec(t);
      if (m) bad.push(`${page}: «${m[0]}» ενώ τα δεδομένα έχουν ${n} (${right})`);
    }
  }
  assert.deepEqual(bad, [], `η πρόζα λέει άλλο πλήθος ζωνών από τα δεδομένα:\n  ${bad.join('\n  ')}`);
});

// ═══ 3. ΤΑΥΤΟΤΗΤΑ ΠΗΓΗΣ ══════════════════════════════════════════════════════════════════════
test('ΤΑΥΤΟΤΗΤΑ ΠΗΓΗΣ: κάθε σειρά του καταλόγου έχει κατηγορία από το κλειστό λεξιλόγιο', () => {
  const cat = JSON.parse(readFileSync('public/data/catalog.json', 'utf8'));
  const OK = new Set(['in_situ', 'satellite', 'model', 'meteorology', 'official', 'derived']);
  const bad = cat.datasets.filter((d: { source: string }) => !OK.has(d.source));
  assert.deepEqual(bad, [], 'σειρά με κατηγορία πηγής εκτός λεξιλογίου');
  assert.ok(cat.datasets.length > 50, `μόνο ${cat.datasets.length} σειρές — ο έλεγχος τυφλώνεται`);
});

test('ΤΑΥΤΟΤΗΤΑ ΠΗΓΗΣ: ο πίνακας διαθεσιμότητας δείχνει chip σε ΚΑΘΕ γραμμή', () => {
  const html = readFileSync(pages().find((p) => p.page === '/data')!.file, 'utf8');
  const tbl = /<table class="avail"[\s\S]*?<\/table>/.exec(html);
  assert.ok(tbl, 'λείπει ο πίνακας διαθεσιμότητας');
  const rows = tbl![0].match(/<tr\b[\s\S]*?<\/tr>/g)!.slice(1);   // χωρίς την κεφαλίδα
  // 2026-09-13 (ia_plan 02, ένα badge): τα πέντε `.tag/.mdl/.src/.cls/.sat` αντικαταστάθηκαν από το
  // `<Badge kind="source">`, που γράφει `data-kind="source"` (`badge.ts` badgeHtml). Ο κανόνας ΙΔΙΟΣ —
  // chip πηγής σε ΚΑΘΕ γραμμή, και στις γραμμές-κεφαλίδες οικογένειας `tr.famh` — αλλάζει μόνο το markup.
  // Νέος φύλακας τύφλωσης: ένας μετονομασμένος ή άδειος πίνακας ΔΕΝ περνά με «0 χωρίς chip».
  assert.ok(rows.length > 100, `μόνο ${rows.length} γραμμές στον πίνακα διαθεσιμότητας — ο έλεγχος τυφλώθηκε`);
  const without = rows.filter((r) => !/data-kind="source"/.test(r));
  assert.deepEqual(without.length, 0,
    `${without.length} γραμμές χωρίς chip κατηγορίας πηγής — αριθμός χωρίς ταυτότητα`);
});

test('ΤΑΥΤΟΤΗΤΑ ΠΗΓΗΣ: οι αραιές σειρές δηλώνονται ως σημεία, όχι ως συνεχείς', () => {
  // Ο κανόνας που εμποδίζει το ψέμα «παρακολουθούμε συνεχώς». Ελέγχεται στα ΔΕΔΟΜΕΝΑ, όχι
  // στην εμφάνιση: αν μια σειρά με <1 παρατήρηση ανά 30 ημέρες δηλωθεί `line`, σπάει εδώ.
  const cat = JSON.parse(readFileSync('public/data/catalog.json', 'utf8'));
  const bad: string[] = [];
  for (const d of cat.datasets as { key: string; n: number; start: string; end: string; render: string }[]) {
    const days = (Date.parse(d.end) - Date.parse(d.start)) / 864e5 + 1;
    const perDay = d.n / days;
    if (d.render === 'line' && perDay < 1 / 32) bad.push(`${d.key}: ${perDay.toFixed(4)}/ημέρα δηλωμένη ως συνεχής`);
    if (d.render === 'points' && perDay > 0.9) bad.push(`${d.key}: σχεδόν ημερήσια αλλά δηλωμένη ως σημεία`);
  }
  assert.deepEqual(bad, [], bad.join('\n  '));
});

// ═══ 4. ΧΩΡΙΚΗ ΟΨΗ: ΕΚΘΕΣΗ ΠΑΡΑΚΟΛΟΥΘΗΣΗΣ, ΟΧΙ ΚΑΤΑΤΑΞΗ ΚΙΝΔΥΝΟΥ ════════════════════════════
test('ΧΩΡΙΚΗ ΟΨΗ: αλφαβητική σειρά και ρητή άρνηση κατάταξης', () => {
  // ΓΙΑΤΙ ΥΠΑΡΧΕΙ: μια φθίνουσα μπάρα ΕΙΝΑΙ ισχυρισμός. Διαβάζεται «η Χαλάστρα είναι η χειρότερη
  // ζώνη» — και δεν το ξέρουμε: όπου υπάρχει περισσότερη οστρακοκαλλιέργεια, ελέγχεται πυκνότερα,
  // και η προσπάθεια δειγματοληψίας ανά ζώνη ΔΕΝ δημοσιεύεται. Είναι ακριβώς το είδος ισχυρισμού
  // που ο φύλακας του κειμένου δεν πιάνει, επειδή δεν είναι πρόταση — είναι σειρά.
  const html = pageHtml('/data');
  const seg = html.slice(html.indexOf('zbars'));
  const zones = [...seg.slice(0, seg.indexOf('</ul>')).matchAll(/class="lab">([^<]+)</g)].map((m) => m[1]);
  assert.ok(zones.length >= 5, `περίμενα ≥5 ζώνες στη χωρική όψη, βρήκα ${zones.length}`);
  assert.deepEqual(zones, [...zones].sort((a, b) => a.localeCompare(b, 'el')),
    `η χωρική όψη ΔΕΝ είναι αλφαβητική: ${zones.join(', ')} — φθίνουσα σειρά διαβάζεται ως κατάταξη κινδύνου`);

  const t = visible(html);
  assert.match(t, /δεν είναι κατάταξη/i, 'λείπει η ρητή άρνηση κατάταξης δίπλα στη χωρική όψη');
  assert.match(t, /δεν συγκρίνονται ζώνες\s+μεταξύ τους/i, 'λείπει ο περιορισμός σύγκρισης ζωνών');

  // Και οι τρεις όψεις πρέπει να δηλώνουν ότι είναι ΟΙ ΙΔΙΕΣ, όχι τρία σύνολα.
  assert.match(t, /Τρεις όψεις των ίδιων \d+ επεισοδίων/, 'λείπει ο τίτλος των τριών όψεων');
});

// ═══ 5. ΚΑΘΕ DEEP LINK ΠΡΕΠΕΙ ΝΑ ΠΡΟΣΓΕΙΩΝΕΤΑΙ ΚΑΠΟΥ ══════════════════════════════════════════
test('DEEP LINKS: κάθε #ταυτότητα οδηγεί σε κάτι που υπάρχει, και κάθε καρτέλα στο δικό της παράθυρο δεδομένων', () => {
  // ΓΙΑΤΙ ΥΠΑΡΧΕΙ: και τα ΔΥΟ συστήματα deep-link του Sprint 2 απέτυχαν ΣΙΩΠΗΛΑ.
  //  • `#TOX-20` κυλούσε σε κλειστή καρτέλα — καμία δεν άνοιγε.
  //  • `/data?loc=…` από τα popup του χάρτη έστελνε πέντε ετικέτες που ΚΑΜΙΑ δεν υπάρχει στον
  //    κατάλογο· ο guard `[...fLoc.options].some(...)` τις πετούσε αμίλητος και ο επισκέπτης
  //    έβλεπε την προεπιλεγμένη όψη νομίζοντας ότι βλέπει το σημείο που πάτησε.
  // Ένας σύνδεσμος που δείχνει στο πουθενά είναι χειρότερος από κανέναν σύνδεσμο.
  const html = Object.fromEntries(pages().map((p) => [p.page, readFileSync(p.file, 'utf8')]));
  const bad: string[] = [];

  // (α) όλα τα #ids που στοχεύει οποιαδήποτε σελίδα υπάρχουν στη σελίδα-στόχο
  for (const [page, h] of Object.entries(html)) {
    for (const m of h.matchAll(/href="(\/[a-z/-]*)#([A-Za-z0-9_-]+)"/g)) {
      const target = pageId(m[1]);
      const t = html[target];
      if (!t) { bad.push(`${page} → ${target}#${m[2]}: η σελίδα δεν υπάρχει`); continue; }
      if (!new RegExp(`id="${m[2]}"`).test(t)) bad.push(`${page} → ${target}#${m[2]}: το id δεν υπάρχει`);
    }
  }

  // (α′) και κάθε σύνδεσμος μέσα στην ίδια σελίδα (ευρετήρια) το ίδιο
  for (const [page, h] of Object.entries(html)) {
    for (const m of h.matchAll(/href="#([^"]+)"/g)) if (!h.includes(`id="${m[1]}"`)) bad.push(`${page} → #${m[1]}: το id δεν υπάρχει στη σελίδα`);
  }

  // (β) το /data φορτώνει το script που ΑΝΟΙΓΕΙ την καρτέλα — αλλιώς το #id είναι διακοσμητικό
  assert.match(html['/data'], /<script src="\/js\/deeplink\.js"/,
    '/data: χωρίς το deeplink script, το #TOX-xx κυλάει σε ΚΛΕΙΣΤΗ καρτέλα');

  // (γ) έφυγε 2026-12-23: ο χάρτης δεν έχει πια σημεία που στέλνουν `?loc=` στα δεδομένα (D-63).

  // (δ) κάθε `/data?from=…&to=…` που εκπέμπει καρτέλα επεισοδίου ΠΕΡΙΕΧΕΙ την ημερομηνία της.
  // Ο guard (α) κοιτά μόνο `#id` και ο (γ) μόνο `?loc=` — έμενε τρύπα ακριβώς στο σχήμα του
  // σφάλματος που είχε απομείνει: 43 καρτέλες, ΕΝΑΣ σύνδεσμος `?range=1y`, που για επεισόδιο
  // του 2022 άνοιγε παράθυρο 2025→2026.
  const ex = html['/data'];
  const cards = [...ex.matchAll(/<details id="(TOX-\d+)"[\s\S]*?<\/details>/g)];
  assert.ok(cards.length >= 20, `περίμενα ≥20 καρτέλες επεισοδίων, βρήκα ${cards.length}`);
  const seen = new Set<string>();
  for (const c of cards) {
    const m = /\/data\/\?[^"]*from=(\d{4}-\d{2}-\d{2})&(?:amp;)?to=(\d{4}-\d{2}-\d{2})/.exec(c[0]);
    if (!m) { bad.push(`${c[1]}: ο σύνδεσμος δεδομένων δεν φέρει παράθυρο from/to`); continue; }
    seen.add(`${m[1]}|${m[2]}`);
    const d = /<span class="ed">(\d{2})\/(\d{2})\/(\d{4})</.exec(c[0]);
    if (!d) { bad.push(`${c[1]}: δεν βρέθηκε ημερομηνία στην καρτέλα`); continue; }
    const iso = `${d[3]}-${d[2]}-${d[1]}`;
    if (!(m[1] <= iso && iso <= m[2])) bad.push(`${c[1]}: το παράθυρο ${m[1]}…${m[2]} ΔΕΝ περιέχει ${iso}`);
  }
  // Και δεν επιτρέπεται να είναι ΟΛΑ το ίδιο παράθυρο — αυτό ήταν ακριβώς το σφάλμα.
  if (cards.length > 1 && seen.size === 1) bad.push(`και οι ${cards.length} καρτέλες στέλνουν ΤΟ ΙΔΙΟ παράθυρο`);

  assert.deepEqual(bad, [], bad.join('\n  '));
});

// ═══ 6. ΜΑΡΚΑ: ΣΗΜΑ ΣΕ ΚΑΘΕ ΣΕΛΙΔΑ, TAGLINE ΠΟΥΘΕΝΑ ══════════════════════════════════════════
test('ΜΑΡΚΑ: σήμα + όνομα σε κάθε σελίδα, κανένα tagline, καμία raster εκδοχή', () => {
  // ΓΙΑΤΙ ΥΠΑΡΧΕΙ: το εγκεκριμένο λογότυπο συνοδευόταν από «Cleaner Seas. Brighter Tomorrows.»
  // — **υπόσχεση αποτελέσματος**, ίδια κατηγορία με ό,τι έβγαλε το Sprint 1 από την οθόνη
  // (Bloom Risk, πρόβλεψη, score). Το σήμα μπαίνει· η υπόσχεση όχι, και ο φύλακας το κλειδώνει.
  const TAGLINES = [
    /cleaner\s+seas/i, /brighter\s+tomorrows/i,
    /καθαρ[έή]ς?\s+θάλασσ/i, /φωτειν[όάο]\s+αύριο/i,
  ];
  const bad: string[] = [];
  for (const { page, file } of pages()) {
    const html = readFileSync(file, 'utf8');
    if (!/<b class="brand">/.test(html)) bad.push(`${page}: λείπει το .brand του header`);
    if (!/<img src="\/mark\.svg"/.test(html)) bad.push(`${page}: λείπει το σήμα /mark.svg`);
    if (!/<link rel="icon" href="\/mark\.svg"/.test(html)) bad.push(`${page}: λείπει το favicon`);
    if (!/>Sentinel<\/b>/.test(html)) bad.push(`${page}: λείπει το όνομα δίπλα στο σήμα`);
    if (/thermaikos sentinel/i.test(html)) bad.push(`${page}: το παλιό όνομα (D-66)`);
    // Καμία raster εκδοχή του σήματος: ένα PNG/JPG λογότυπο θα ήταν 20–60× βαρύτερο.
    if (/<img[^>]+src="[^"]*(logo|mark)[^"]*\.(png|jpe?g|webp)"/i.test(html)) {
      bad.push(`${page}: raster εκδοχή του σήματος — το σήμα είναι SVG`);
    }
    const t = visible(html);
    for (const re of TAGLINES) if (re.test(t)) bad.push(`${page}: tagline «${re.source}»`);
  }
  assert.deepEqual(bad, [], bad.join('\n  '));

  // Το ίδιο το αρχείο: διανυσματικό και μικρό. 2 KB είναι ταβάνι, όχι στόχος.
  const svg = readFileSync(new URL('../../public/mark.svg', import.meta.url), 'utf8');
  assert.ok(svg.startsWith('<svg'), 'το /mark.svg δεν είναι SVG');
  assert.ok(!/<image\b/i.test(svg), 'το /mark.svg ενσωματώνει raster εικόνα');
  assert.ok(svg.length <= 2048, `το /mark.svg είναι ${svg.length} B — ταβάνι 2048 B`);
});

// ═══ 7. ΧΛΩΡΟΦΥΛΛΗ: ΜΙΑ ΠΡΟΤΑΣΗ ΓΙΑ ΤΟ ΤΙ ΥΠΑΡΧΕΙ ═══════════════════════════════════════════
// ΤΟ ΣΦΑΛΜΑ ΠΟΥ ΤΟ ΓΕΝΝΗΣΕ (2026-09-13, PUBLIC-CLAIM-AUDIT). Η σελίδα του αέρα και η Μέθοδος αρνούνταν
// απόλυτα ότι το έργο έχει μετρημένη χλωροφύλλη, ενώ δύο άλλες σελίδες δημοσίευαν τις
// 388 τιμές του ΕΚΒΥ. Κανένας φύλακας δεν το είδε: όλοι έλεγχαν αριθμούς, κανένας ότι δύο σελίδες
// λένε αντίθετα πράγματα για το ΙΔΙΟ δεδομένο. Η διόρθωση είναι δομική — μία πρόταση στο
// `reference/chl.ts` — και αυτοί οι έλεγχοι την κλειδώνουν.
//
// ΔΥΟ ΕΠΙΠΕΔΑ, σκόπιμα: (α) ο πηγαίος κώδικας, που τρέχει ΧΩΡΙΣ build (`node --test
// src/lib/semantics.test.ts --test-name-pattern "ΧΛΩΡΟΦΥΛΛΗ"`), (β) το dist, όπως κάθε άλλος
// έλεγχος αυτού του αρχείου, γιατί αυτό διαβάζει ο επισκέπτης.
const CHL_DENIAL: RegExp[] = [
  /καμ[ίι]α\s+μέτρηση\s+χλωροφύλλης/i,
  /καμ[ίι]α\s+μετρημένη\s+χλωροφύλλη/i,
  // «δεν έχουμε / δεν υπάρχει μέτρηση χλωροφύλλης» ΧΩΡΙΣ τόπο — η κανονική πρόταση λέει «… στο
  // σημείο αναφοράς», που είναι αληθές και επιτρέπεται.
  /δεν\s+(?:έχουμε|υπάρχ(?:ει|ουν))\s+(?:καμ[ίι]α\s+)?(?:μέτρηση|μετρήσεις)\s+χλωροφύλλης(?!\s+στο\s+σημείο)/i,
];

const SRC = fileURLToPath(new URL('..', import.meta.url));
const walkSrc = (d: string): string[] => readdirSync(d).flatMap((n) => {
  const p = join(d, n);
  return statSync(p).isDirectory() ? walkSrc(p) : [p];
});

test('ΧΛΩΡΟΦΥΛΛΗ (πηγαίος κώδικας, χωρίς build): καμία απόλυτη άρνηση όσο τα δεδομένα έχουν in-situ τιμές', () => {
  const held = ekby.coverage().chlN;
  // Ο έλεγχος δεσμεύει ΜΟΝΟ όσο τα δεδομένα κρατούν μετρημένη χλωροφύλλη. Αν ποτέ φύγει η πηγή,
  // η άρνηση ξαναγίνεται θεμιτή — αλλά τότε αλλάζει και η κανονική πρόταση.
  assert.ok(held > 0, `s9_summary.csv: chl_n = ${held} — ο έλεγχος δεν έχει αντικείμενο`);
  const files = walkSrc(SRC).filter((f) => /\.(astro|ts)$/.test(f) && !f.endsWith('.test.ts'));
  assert.ok(files.some((f) => f.endsWith('pages/thermaikos/sea.astro')), 'δεν βρέθηκαν οι σελίδες — ο έλεγχος τυφλώνεται');
  const bad: string[] = [];
  for (const f of files) {
    const t = readFileSync(f, 'utf8').replace(/\s+/g, ' ');
    for (const re of CHL_DENIAL) {
      const m = re.exec(t);
      if (m) bad.push(`${relative(SRC, f)}: «${m[0]}»`);
    }
  }
  assert.deepEqual(bad, [],
    `απόλυτη άρνηση μετρημένης χλωροφύλλης ενώ τα δεδομένα έχουν ${held} τιμές ΕΚΒΥ — χρησιμοποίησε chl.availabilitySentence():\n  ${bad.join('\n  ')}`);
});

test('ΧΛΩΡΟΦΥΛΛΗ (πηγαίος κώδικας, χωρίς build): όποιος μιλά για μετρημένη χλωροφύλλη διαβάζει την ΚΟΙΝΗ πρόταση', () => {
  for (const f of ['pages/thermaikos/sea.astro', 'pages/thermaikos/method.astro', 'components/PmStation.astro']) {
    const src = readFileSync(join(SRC, f), 'utf8');
    assert.match(src, /import \* as chl from '(?:\.\.\/)+lib\/reference\/chl'/, `${f}: δεν εισάγει το reference/chl`);
    assert.match(src, /\{chl\.availabilitySentence\(\)\}/, `${f}: δεν τυπώνει την κοινή πρόταση`);
  }
});

test('ΧΛΩΡΟΦΥΛΛΗ: η κοινή πρόταση λέει και τα τέσσερα σκέλη, με αριθμούς από τα δεδομένα', () => {
  const s = chl.availabilitySentence();
  const a = chl.availability();
  // (1) ιστορική in-situ: πλήθος και περίοδος από το s9_summary.csv, όχι γραμμένα με το χέρι
  assert.equal(a.inSituN, ekby.coverage().chlN);
  assert.ok(s.includes(`${a.inSituN} μετρήσεις του ΕΚΒΥ`), 'λείπει το πλήθος των μετρήσεων ΕΚΒΥ');
  assert.ok(s.includes(a.firstIso.slice(0, 4)) && s.includes(a.lastIso.slice(0, 4)), 'λείπει η περίοδος');
  // Μήνας, όχι ημέρα: οι ημερομηνίες 2016–2019 της πηγής έχουν ακρίβεια μήνα (`24` §2.22).
  assert.doesNotMatch(s, /\d{4}-\d{2}-\d{2}/, 'η πρόταση τυπώνει ISO ημέρα — η πηγή έχει ακρίβεια μήνα');
  // Τα έτη του Πίν. 2 συμφωνούν με το curated CSV.
  const t2 = readFileSync(new URL('../../../data/curated/diversity2019_table2.csv', import.meta.url), 'utf8')
    .split(/\r?\n/).slice(1).filter(Boolean).map((l) => l.split(',')[2]);
  assert.equal(Math.min(...t2.map((d) => +d.slice(0, 4))), chl.TABLE2_YEARS.first);
  assert.equal(Math.max(...t2.map((d) => +d.slice(0, 4))), chl.TABLE2_YEARS.last);
  // (2) όχι στο σημείο, όχι μετά
  // owner 2026-09-13 final audit: το «ούτε μετά» περιορίζεται στα δεδομένα μας — δεν ισχυριζόμαστε κάτι για πηγές που δεν έχουμε.
  assert.match(s, /δεν υπάρχει μέτρηση χλωροφύλλης στο σημείο αναφοράς ούτε, στα δεδομένα που έχουμε, μετά/);
  // (3) δορυφόρος: η ετικέτα owner αυτολεξεί (READINESS_TOPICS.chlorophyll.sublabel).
  // 2026-09-13: ήταν /VALIDATED SPATIAL CONTEXT — προσωρινά, ΜΟΝΟ ίδια ημέρα/ — η παλιά διατύπωση του closure,
  // δεύτερη ετικέτα δίπλα στο badge. Τώρα: η ετικέτα, ΚΑΙ το «προσωρινή», ΚΑΙ το «ΜΟΝΟ ίδια ημέρα».
  assert.match(s, /VALIDATED SAME-DAY SPATIAL CONTEXT \(προσωρινή ετυμηγορία\): ΜΟΝΟ ίδια ημέρα/);
  assert.doesNotMatch(s, /VALIDATED SPATIAL CONTEXT/, 'η παλιά ετικέτα χωρίς SAME-DAY επέστρεψε');
  assert.match(s, /όχι συνεχής τοπικός αισθητήρας/);
  // (4) BGC: GROUND-TRUTH-CLOSURE §1
  assert.match(s, /ΜΟΝΤΕΛΟ, πλαίσιο ανοιχτής θάλασσας, με NO LOCAL SKILL/);
  // Και η ίδια δεν πιάνεται από τον φύλακα που την προστατεύει.
  for (const re of CHL_DENIAL) assert.doesNotMatch(s, re);
});

test('ΧΛΩΡΟΦΥΛΛΗ (dist): καμία σελίδα δεν αρνείται μετρημένη χλωροφύλλη, και η κοινή πρόταση φτάνει στην οθόνη', () => {
  assert.ok(ekby.coverage().chlN > 0);
  const bad: string[] = [];
  for (const { page, file } of pages()) {
    const t = visible(readFileSync(file, 'utf8'));
    for (const re of CHL_DENIAL) {
      const m = re.exec(t);
      if (m) bad.push(`${page}: «${t.slice(Math.max(0, m.index - 40), m.index + 60).trim()}»`);
    }
  }
  assert.deepEqual(bad, [], bad.join('\n  '));
  const sentence = chl.availabilitySentence();
  for (const p of ['/sea', '/weather', '/method']) {
    const t = visible(pageHtml(p));
    assert.ok(t.includes(sentence), `${p}: η κοινή πρόταση για τη χλωροφύλλη δεν φτάνει στη σελίδα`);
  }
});

// ═══ 8. ΑΕΡΑΣ, ΜΕΡΙΚΟ ΕΤΟΣ: ΚΑΝΕΝΑ ΣΤΑΤΙΣΤΙΚΟ ΔΕΝ ΔΙΑΒΑΖΕΤΑΙ ΩΣ ΟΛΟΚΛΗΡΟ ΕΤΟΣ ═══════════════════════
// 2026-09-13 (owner production closure). Το τελευταίο έτος της πηγής PM είναι μερικό (`a6_coverage.csv`
// `days_expected` < 365). Η «κάλυψη 90,1 %» στο tooltip της στήλης διαβαζόταν ως κάλυψη ΕΤΟΥΣ — καλύτερη
// από έτη με διπλάσιες μετρημένες ημέρες — και στον πίνακα το έτος ζούσε σε ΑΛΛΟ κελί από το ποσοστό.
// Κανόνας: κάθε ποσοστό μερικού έτους φέρει «Ιαν–<μήνας> <έτος>» ΜΕΣΑ στο ίδιο στοιχείο (κελί, tooltip,
// παράγραφο). Το παράθυρο ΥΠΟΛΟΓΙΖΕΤΑΙ από το CSV όπως στη σελίδα — δεν γράφεται «2024» με το χέρι.

/** Τα μερικά έτη του `a6_coverage.csv`: παράθυρο «Ιαν–Ιούν 2024» και η κάλυψη όπως τυπώνεται («90,1 %»). */
const partialAirYears = () => readPattern('a6_coverage.csv').flatMap((r) => {
  const year = reqNum(r, 'year'), exp = reqNum(r, 'days_expected');
  const full = new Date(Date.UTC(year, 1, 29)).getUTCMonth() === 1 ? 366 : 365;
  if (exp >= full) return [];
  let cum = 0, m = 0;
  for (; m < 12 && cum < exp; m++) cum += new Date(Date.UTC(year, m + 1, 0)).getUTCDate();
  assert.equal(cum, exp,
    `${year}: days_expected = ${exp} δεν κλείνει σε τέλος μήνα — η σελίδα γράφει τότε πλήθος ημερών· ξαναγράψε τον έλεγχο`);
  return [{ year, scope: `Ιαν–${MONTHS_EL[m - 1]} ${year}`, capture: `${num(reqNum(r, 'capture_pm10_pct'), 1)} %` }];
});

/** Ποσοστό-στατιστικό· όχι κατώφλι («≥ 90 %», «&lt; 90 %»). */
const STAT_PCT = /(?<!(?:[≥≤<>]|&lt;|&gt;)\s*)\d+(?:,\d+)?\s*%/;
/** Όρια «φύλλων»: κελί, tooltip, παράγραφος, στοιχείο λίστας. Το inline markup (b, span, code, a) μένει μέσα. */
const LEAF = /<\/?(?:title|text|td|th|p|li|div|summary|caption|h[1-6]|tr|thead|tbody|table|blockquote|ol|ul|g|svg|details|section|header|footer|main|nav)\b[^>]*>/gi;
const stripCode = (html: string) => html.replace(/<(script|style)[\s\S]*?<\/\1>/g, '').replace(/<!--[\s\S]*?-->/g, '');
const leaves = (html: string) => stripCode(html).split(LEAF).map((s) => visible(s).trim()).filter(Boolean);

test('ΑΕΡΑΣ, ΜΕΡΙΚΟ ΕΤΟΣ (dist, /weather): κάθε ποσοστό του μερικού έτους φέρει «Ιαν–Ιούν ΕΕΕΕ» στο ΙΔΙΟ στοιχείο ή tooltip', () => {
  const partial = partialAirYears();
  assert.ok(partial.length > 0, 'a6_coverage.csv χωρίς μερικό έτος — ο έλεγχος δεν έχει αντικείμενο· σβήσ\' τον συνειδητά');
  const html = pageHtml('/weather');
  const leafs = leaves(html);
  const bad: string[] = [];
  for (const { year, scope, capture } of partial) {
    // Αυτόνομη αναφορά στο έτος: όχι μέσα σε εύρος («2014–2024») ούτε σε ημερομηνία («2024-06-21»).
    const yr = new RegExp(`(?<![\\d–/.-])${year}(?![\\d-])`);
    // (α) κάθε φύλλο με ποσοστό ΚΑΙ αναφορά στο έτος λέει και το παράθυρο
    for (const l of leafs) {
      if (STAT_PCT.test(l) && yr.test(l) && !l.includes(scope)) bad.push(`ποσοστό δίπλα στο ${year} χωρίς «${scope}»: «${l.slice(0, 160)}»`);
    }
    // (β) η κάλυψη του CSV υπάρχει στη σελίδα, και ΚΑΘΕ εμφάνισή της είναι σε φύλλο με το παράθυρο
    const withCapture = leafs.filter((l) => l.includes(capture));
    assert.ok(withCapture.length >= 2,
      `η κάλυψη ${capture} του ${year} βρέθηκε σε ${withCapture.length} στοιχεία — περίμενα tooltip ΚΑΙ κελί πίνακα (ο έλεγχος τυφλώθηκε)`);
    for (const l of withCapture) if (!l.includes(scope)) bad.push(`«${capture}» χωρίς «${scope}» στο ίδιο στοιχείο: «${l.slice(0, 160)}»`);
    // (γ) κάθε γραμμή πίνακα του έτους: το κελί του έτους λέει το παράθυρο, και κάθε κελί με ποσοστό επίσης
    let rows = 0;
    for (const tr of stripCode(html).match(/<tr\b[\s\S]*?<\/tr>/g) ?? []) {
      const cells = (tr.match(/<t[dh]\b[\s\S]*?<\/t[dh]>/g) ?? []).map((c) => visible(c).trim());
      if (!cells.length || !yr.test(cells[0])) continue;
      rows++;
      if (!cells[0].includes(scope)) bad.push(`γραμμή πίνακα «${cells[0]}» χωρίς «${scope}» στο κελί του έτους`);
      for (const c of cells.slice(1)) if (STAT_PCT.test(c) && !c.includes(scope)) bad.push(`κελί «${c}» της γραμμής ${year} χωρίς «${scope}»`);
    }
    assert.ok(rows >= 1, `καμία γραμμή πίνακα για το ${year} στο /weather — ο έλεγχος τυφλώθηκε`);
    // (δ) το tooltip της στήλης (`<g><title>…</title>`) — το owner ήρε το κλείδωμα κειμένου του γραφήματος γι' αυτό
    const tips = [...html.matchAll(/<title>([^<]*)<\/title>/g)].map((m) => m[1]).filter((t) => yr.test(t));
    assert.ok(tips.length >= 1, `κανένα tooltip για το ${year} στο γράφημα του /weather — ο έλεγχος τυφλώθηκε`);
    for (const t of tips) if (!t.includes(scope)) bad.push(`tooltip «${t}» χωρίς «${scope}»`);
  }
  assert.deepEqual(bad, [], `στατιστικό μερικού έτους που διαβάζεται ως ολόκληρο έτος:\n  ${bad.join('\n  ')}`);
});

// ═══ 9. ΔΕΔΟΜΕΝΑ ΠΟΛΙΤΩΝ: ΤΟ ΣΤΡΩΜΑ ΔΕΝ ΥΠΑΡΧΕΙ ══════════════════════════════════════════════════
// 2026-09-13 (owner production closure). Η σελίδα των αδειών (σήμερα `Licences.astro` στο /data) τύπωνε, στον πίνακα «Τι δημοσιεύουμε εμείς», γραμμή
// άδειας για φωτογραφίες πολιτών με άδεια NC — δηλαδή δήλωνε ότι υπάρχει κάτι τέτοιο προς αδειοδότηση. Κανένα
// στρώμα αναφορών κοινού δεν υπάρχει (LONG-TERM TODO). Κανόνας: (α) καμία άδεια NC, καμία γραμμή για
// φωτογραφίες πολιτών, καμία ενεστωτική δήλωση ότι υπάρχουν/συλλέγονται/δημοσιεύονται δεδομένα πολιτών, και
// ούτε «δεν υπάρχει ΔΗΜΟΣΙΟ στρώμα» (υπονοεί μη δημόσιο)· (β) κάθε στοιχείο που αναφέρει δεδομένα πολιτών
// λέει ΣΤΟ ΙΔΙΟ στοιχείο ότι δεν υπάρχουν — έτσι μένει νόμιμη μόνο η γραμμή «δεν εκδίδεται» του bundle.
const CITIZEN_BANNED: RegExp[] = [
  /\bBY[-\s]?NC\b/i,                                   // ΟΧΙ «non-commercial»: οι όροι Open-Meteo το γράφουν νόμιμα
  /φωτογραφ\p{L}*\s+(?:των\s+)?πολιτών/iu,
  /citizen[\s_-]*photos?/i,
  /δεν\s+υπάρχει\s+δημόσι\p{L}*\s+στρώμα/iu,
  /(?<!δεν\s)(?:υπάρχ(?:ει|ουν)|δημοσιεύ(?:ει|ονται|ουμε)|συλλέγ(?:ει|ονται|ουμε)|δεχόμαστε|περιέχει)\s+(?:[^\s.;·]+\s+){0,3}?(?:αναφορ|φωτογραφ|παρατηρήσ|δεδομέν)\p{L}*\s+(?:των\s+)?πολιτών/iu,
];
const CITIZEN_WORD = /πολιτών|citizen|community|(?:αναφορ|δεδομέν|παρατηρήσ|φωτογραφ)\p{L}*\s+(?:της\s+)?κοινότητ/iu;
const LAYER_ABSENT = /δεν\s+υπάρχ(?:ει|ουν)/iu;
/** Όρια στοιχείου για τον κανόνα (β): γραμμή πίνακα ΟΛΟΚΛΗΡΗ (το όνομα αρχείου και η άρνηση είναι σε γειτονικά κελιά). */
const CITIZEN_UNIT = /<\/?(?:tr|p|li|title|summary|caption|h[1-6]|blockquote|div|dd|dt)\b[^>]*>/gi;

function citizenClaims(html: string): string[] {
  const clean = stripCode(html);
  const t = visible(clean);
  const bad: string[] = [];
  for (const re of CITIZEN_BANNED) {
    const m = re.exec(t);
    if (m) bad.push(`«${t.slice(Math.max(0, m.index - 40), m.index + 90).trim()}»`);
  }
  for (const u of clean.split(CITIZEN_UNIT).map((s) => visible(s).trim())) {
    if (CITIZEN_WORD.test(u) && !LAYER_ABSENT.test(u)) bad.push(`δεδομένα πολιτών χωρίς «δεν υπάρχει» στο ίδιο στοιχείο: «${u.slice(0, 160)}»`);
  }
  return bad;
}

test('ΠΟΛΙΤΕΣ (χωρίς build): ο φύλακας πιάνει τις παλιές διατυπώσεις και αφήνει τη ρητή άρνηση', () => {
  const caught = {
    'γραμμή άδειας': '<tr><td>Φωτογραφίες πολιτών</td><td><b>CC BY-NC 4.0</b></td><td>Μόνο όσες έχουν ρητή συγκατάθεση· δεν μπαίνουν στα bulk dumps.</td></tr>',
    '«δημόσιο στρώμα»': '<tr><td><code>data/<b>citizen_reports.csv</b></code></td><td>Αναφορές πολιτών. Δεν υπάρχει δημόσιο στρώμα αναφορών — το αρχείο δεν εκδίδεται.</td><td>δεν εκδίδεται</td></tr>',
    'ενεστώτας χωρίς άρνηση': '<p>Σχετικές αναφορές πολιτών — εγκεκριμένα reports ±48 ώρες και ±2 km.</p>',
    'ενεστώτας δίπλα σε άσχετη άρνηση': '<p>Δεν υπάρχει μέτρηση στο σημείο· υπάρχουν όμως 12 αναφορές πολιτών.</p>',
    'αγγλικά': '<li>Community reports: 12 this week</li>',
  };
  for (const [what, html] of Object.entries(caught)) {
    assert.ok(citizenClaims(html).length > 0, `ο φύλακας ΔΕΝ έπιασε: ${what}`);
  }
  const allowed = [
    '<tr><td><code>data/<b>citizen_reports.csv</b></code></td><td>Δεν υπάρχει στρώμα αναφορών πολιτών: καμία αναφορά δεν συλλέγεται και καμία δεν δημοσιεύεται. Το αρχείο δεν εκδίδεται.</td><td class="via">δεν εκδίδεται</td></tr>',
    '<td>Όροι Open-Meteo (non-commercial, χωρίς key)</td>',
    '<p>Ο πολίτης ρωτά «μπορώ να κολυμπήσω;».</p>',
  ];
  for (const html of allowed) assert.deepEqual(citizenClaims(html), [], `ψευδώς θετικό: ${html}`);
});

test('ΠΟΛΙΤΕΣ (πηγαίος κώδικας, χωρίς build): καμία άδεια NC ή γραμμή φωτογραφιών πολιτών σε σελίδα ή module', () => {
  const files = walkSrc(SRC).filter((f) => /\.(astro|ts)$/.test(f) && !f.endsWith('.test.ts'));
  assert.ok(files.some((f) => f.endsWith('components/data/Licences.astro')), 'δεν βρέθηκαν οι άδειες — ο έλεγχος τυφλώνεται');
  const bad: string[] = [];
  for (const f of files) {
    // Χωρίς σχόλια: η ιστορία της αφαίρεσης επιτρέπεται να ειπωθεί εκεί.
    const t = readFileSync(f, 'utf8')
      .replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|[^:'"`\\])\/\/[^\n]*/g, '$1').replace(/\s+/g, ' ');
    for (const re of CITIZEN_BANNED) {
      const m = re.exec(t);
      if (m) bad.push(`${relative(SRC, f)}: «${m[0]}»`);
    }
  }
  assert.deepEqual(bad, [], `δήλωση ότι υπάρχουν δεδομένα/φωτογραφίες πολιτών:\n  ${bad.join('\n  ')}`);
});

test('ΠΟΛΙΤΕΣ (dist): καμία σελίδα δεν δηλώνει ότι υπάρχουν δεδομένα πολιτών ή άδεια για φωτογραφίες τους', () => {
  const all = pages();
  const odHtml = pageHtml('/data');
  assert.ok(visible(odHtml).length > 2000, '/data σχεδόν κενό — ο έλεγχος τυφλώνεται');
  const bad: string[] = [];
  for (const { page, file } of all) for (const b of citizenClaims(readFileSync(file, 'utf8'))) bad.push(`${page}: ${b}`);
  assert.deepEqual(bad, [], `δεδομένα πολιτών ως υπαρκτά:\n  ${bad.join('\n  ')}`);
  // Ο πίνακας «Τι δημοσιεύουμε εμείς» δεν έχει γραμμή για κάτι που δεν υπάρχει.
  const i = odHtml.indexOf('id="cap-publish"');
  assert.ok(i > 0, 'λείπει ο πίνακας αδειών του /data');
  const table = odHtml.slice(i, odHtml.indexOf('</table>', i));
  assert.doesNotMatch(visible(table), /πολιτών|citizen|\bNC\b/i, 'ο πίνακας αδειών έχει ξανά γραμμή για δεδομένα πολιτών');
});
