/**
 * E3 — «κάθε αριθμός στο app έχει γραμμή στο docs/24 §2», ως μηχανή.
 *
 * ΤΙ ΚΑΝΕΙ: σαρώνει τα χτισμένα `dist/<σελίδα>/index.html`, βγάζει τους **σημαντικούς** αριθμούς (αυτούς που
 * ένας αναγνώστης θα διάβαζε ως τιμή) και ψάχνει τον καθένα στο `docs/24-metrics-and-evidence.md`.
 *
 * ΤΡΙΑ ΑΠΟΤΕΛΕΣΜΑΤΑ, όχι δύο:
 *   βρέθηκε στο §2                     → πέρασε.
 *   βρέθηκε στο docs/24, εκτός §2      → **προειδοποίηση** (§1 S/C rows, §3): τεκμηριωμένο, αλλά η
 *                                        γραμμή του δεν είναι εκεί που λέει το §0 ότι ζουν οι μετρικές.
 *   δεν βρέθηκε πουθενά στο docs/24    → **failure**, με σελίδα, συμφραζόμενο και τι να κάνει ο άνθρωπος.
 *
 * ΤΙ ΔΕΝ ΚΑΝΕΙ: δεν πιάνει κάθε «2» και κάθε «7 ημέρες». Ένα test που σπάει σε αριθμό πλοήγησης
 * είναι test που κάποιος σβήνει. Οι κανόνες σημαντικότητας είναι στο §Α παρακάτω, γραμμένοι ώστε να
 * πιάνουν το πραγματικό ρίσκο: **τιμή με μονάδα, με δεκαδικό κόμμα, με πρόσημο, ή σε καρτα-τιμή**.
 * Οι σειρές (πίνακες δεδομένων, tooltips, άξονες, κείμενα-ισοδύναμα) εξαιρούνται με **ονομαστικούς
 * κανόνες**, ο καθένας με τον λόγο του δίπλα στον κώδικα: η σειρά έχει γραμμή στο §2, οι τιμές της
 * κλειδώνονται στα CSV από τα `reference/method.test.ts` και `reference/patterns.test.ts`.
 *
 * ΓΝΩΣΤΟ ΟΡΙΟ: η αντιστοίχιση γίνεται σε **τιμές**, όχι σε νόημα. Ένας μικρός ακέραιος («23») σχεδόν
 * πάντα υπάρχει κάπου στο doc και περνάει κατά σύμπτωση. Ο έλεγχος είναι δυνατός εκεί που μετράει:
 * σε αριθμούς με δεκαδικά, με χιλιάδες, με πρόσημο — δηλαδή στους αριθμούς που ταξιδεύουν.
 *
 * ΓΙ' ΑΥΤΟ ΔΥΟ ΕΠΙΠΕΔΑ (owner 2026-09-13 production closure, docs/24 §2.106):
 *   (α) ΑΥΣΤΗΡΗ ΑΚΡΙΒΕΙΑ στη γενική σάρωση: ο αριθμός της οθόνης καλύπτεται μόνο από αριθμό του doc με
 *       ΙΔΙΑ τιμή και ΟΧΙ λιγότερα δεκαδικά (τελικά μηδενικά επιτρέπονται). Ως τώρα το ταίριασμα γινόταν
 *       στην πιο χοντρή ακρίβεια, και ένα «1» της οθόνης «τεκμηριωνόταν» από ένα «0,840». Στρογγυλοποίηση
 *       ακριβέστερης τιμής επιτρέπεται ΜΟΝΟ μέσω (β).
 *   (β) ΜΗΤΡΩΟ ΙΣΧΥΡΙΣΜΩΝ (`app/src/lib/claims/registry.mjs`): οι βασικοί δημόσιοι αριθμοί σημαδεύονται
 *       με `data-claim="id"` και ελέγχονται απέναντι στην τιμή που υπολογίζεται ΤΩΡΑ από το παραγόμενο
 *       αρχείο, με ρητό κανόνα στρογγυλοποίησης ανά ισχυρισμό — νόημα, όχι σύμπτωση τιμής.
 *
 * Τρέξιμο μόνο του (από app/, μετά από `npm run build`):
 *     node scripts/check_numbers.mjs            # αναφορά + exit 1 αν λείπει γραμμή
 *     node scripts/check_numbers.mjs --all      # δείχνει και τους αριθμούς που πέρασαν
 *     node scripts/check_numbers.mjs --ignored  # δείχνει τι αγνοήθηκε και γιατί (calibration)
 *
 * Μέσα στο `npm test` το τρέχει το `src/lib/numbers.test.ts`.
 */
import { readFileSync, readdirSync, statSync, existsSync } from 'node:fs';
import { join, dirname, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { ALLOWLIST, DEBT } from './numbers-allowlist.mjs';
import { CLAIMS } from '../src/lib/claims/registry.mjs';
import { checkClaims, coveredBy, reportClaim } from '../src/lib/claims/check.mjs';
import { pageId, REGION } from '../src/lib/routes.mjs';

const APP = join(dirname(fileURLToPath(import.meta.url)), '..');
const ROOT = join(APP, '..');
// `APP_DIST` (design sprint 2026-09-14): έλεγχος πάνω σε build με `--outDir` αλλού, ώστε παράλληλες σελίδες να
// ελέγχονται χωρίς να γράφουν η μία το dist της άλλης. Προεπιλογή: το `app/dist` — το CI δεν αλλάζει.
export const DIST = process.env.APP_DIST || join(APP, 'dist');
export const DOC = join(ROOT, 'docs', '24-metrics-and-evidence.md');

// ─────────────────────────────────────────────────────────────────────────────
// Α. Τι είναι «σημαντικός αριθμός»
// ─────────────────────────────────────────────────────────────────────────────

/** Μονάδες που κάνουν έναν αριθμό τιμή. Ελληνικά και αγγλικά, όπως γράφονται στις σελίδες. */
const UNIT = String.raw`(?:°\s?C|°|%|‰|mg\/L|µg\/L|μg\/L|µg\/m³|μg\/m³|µmol\/kg|μmol\/kg|mS\/cm|NTU|psu|pp|km|m³|m\b|cfu|ημέρες|ημέρα|ημ\.|ημ\/έτος|\/έτος|ημέρες\/έτος|°C\/δεκαετία|έτη|χρόνια|φορές|×)`;

/**
 * Ο αριθμός, με ελληνική στίξη: χιλιάδες με τελεία, δεκαδικά με κόμμα.
 * Τα lookarounds απορρίπτουν ό,τι κολλάει σε γράμμα/ψηφίο — `r04c07`, `PM10`, `S_1_2`, `1,1e-12`.
 * (Το `\b` της JS δεν δουλεύει σωστά δίπλα σε ελληνικά, γι' αυτό ρητά lookarounds.)
 */
const WORDISH = String.raw`\p{L}\p{N}_`;
const NUM_RE = new RegExp(
  String.raw`(?<![${WORDISH}.,])([+\-−±]\s?)?(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?)(?![${WORDISH}]|[.,]\d)`,
  'gu',
);

/**
 * Ό,τι μασκάρεται ΠΡΙΝ το σκανάρισμα: δεν είναι μετρήσεις, είναι στίξη του κειμένου.
 * Κάθε γραμμή έχει λόγο — αλλιώς δεν μπαίνει.
 */
const MASKS = [
  [/\d{4}-\d{2}-\d{2}/g, 'ημερομηνία ISO'],
  [/\d{1,2}\/\d{1,2}(?:\/\d{2,4})?/g, 'ημερομηνία'],
  [/\d{1,2}:\d{2}/g, 'ώρα'],
  [/§\s?\d+(?:\.\d+)*/g, 'παραπομπή σε ενότητα'],
  [/docs\/\d+/g, 'παραπομπή σε doc'],
  [/#\s?\d+(?![\d,])/g, 'κωδικός ευρήματος / κατάταξη με #'],
  [/\b\d{1,2}(?:ος|ης|ο|η|α)\b/g, 'τακτικό αριθμητικό'],
  [/\bp\s?=\s?[\d,]+e-\d+/gi, 'p-value σε εκθετική μορφή'],
];

/** Κλάσεις-δείκτες: μέσα τους κάθε αριθμός είναι τιμή, ακόμη κι αν είναι σκέτο ακέραιος. */
const VALUE_CLASSES = ['v'];

/**
 * Κατηγορίες που ΔΕΝ μπορούν να έχουν γραμμή στο §2 — και ο λόγος είναι εδώ, στον κώδικα, όχι σε
 * allowlist. Δεν είναι εξαιρέσεις· είναι άλλο είδος αριθμού.
 */
export const SKIP_CONTEXT = [
  {
    // 2026-12-23 (docs/50 D-63): στη θέση της κάρτας «Τελευταίες τιμές», που έφυγε. Τα γραφήματα της ημέρας (θερμοκρασία δώδεκα μηνών,
    // ώρες ανέμου και βροχής) ξαναζωγραφίζονται σε κάθε ανανέωση: ένας αριθμός τους θα περνούσε εδώ μόνο κατά σύμπτωση, και κάποια νύχτα
    // θα μπλόκαρε το deploy. Το αντάλλαγμα: το `charts.test.ts` ξαναβγάζει κάθε αριθμό του κουτιού από το αρχείο δεδομένων του.
    why: 'γράφημα ή πίνακας που ξαναβγαίνει σε κάθε ανανέωση — ορισμός στο docs/24 §2.115 και §2.116, τιμές έναντι αρχείου στο charts.test.ts',
    hit: (c) => /(?:^|\s)daily(?:\s|$)/.test(c.classes),
  },
  {
    // ΠΡΟΣΤΕΘΗΚΕ 2026-12-23 (docs/50 D-62). Η πρόταση και το τεκμήριο κάθε συμπεράσματος αλλάζουν με κάθε ανανέωση. Το αντάλλαγμα είναι
    // αυστηρότερο από μια γραμμή στο §2: το `conclusions.test.ts` απαιτεί το κείμενο ΟΛΗΣ της λίστας να είναι ΑΥΤΟΛΕΞΕΙ του conclusions.json,
    // και το `tools/conclusions/build_test.py` να ξαναβγαίνει το ίδιο JSON από τα δεδομένα του ίδιου commit.
    why: 'πρόταση ή τεκμήριο συμπεράσματος — αυτολεξεί από το conclusions.json, αλλάζει με κάθε ανανέωση· ορισμός στο docs/24 §2.114',
    // `.cn` = η λίστα της αρχικής, `.cn-one` = η πρόταση στη σελίδα του θέματός της (D-68).
    hit: (c) => /(?:^|\s)cn(?:-one)?(?:\s|$)/.test(c.classes),
  },
];

/** Συντεταγμένες: `40,479 N` — θέση, όχι μετρική. Μασκάρεται στη θέση της. */
const COORD_RE = /\d{1,3},\d+\s?[NEΝΕWΔ]\b/gu;

// ─────────────────────────────────────────────────────────────────────────────
// Β. Ο parser του docs/24 — τι μετράει ως «γραμμή στο §2»
// ─────────────────────────────────────────────────────────────────────────────

/**
 * Καθαρίζει το markdown ΠΡΙΝ βγάλει αριθμούς. Χωρίς αυτό, τα `a7_climatology_1991_2020.csv`,
 * `r04c04…r04c07` και `docs/21 §4.5` μπαίνουν στο ευρετήριο και τεκμηριώνουν μισή οθόνη χωρίς λόγο.
 */
function cleanDoc(md) {
  return md
    .replace(/^(#{1,6})\s*\d+(?:\.\d+)*\.?\s*/gm, ' ') // ο ΑΡΙΘΜΟΣ της επικεφαλίδας («## 2.»), όχι το κείμενό της
    .replace(/```[\s\S]*?```/g, ' ') // fenced blocks
    .replace(/`[^`\n]*`/g, ' ') // inline code: paths, ονόματα στηλών, flags
    .replace(/\]\([^)]*\)/g, '] ') // markdown link targets
    .replace(/\b[\w./-]+\.(?:csv|json|py|md|ts|html|mjs|nc)\b/g, ' ') // γυμνά paths
    .replace(/docs\/\d+/g, ' ')
    .replace(/§\s?\d+(?:\.\d+)*/g, ' ')
    .replace(/\bAUDIT\s?#\s?\d+/g, ' ');
}

/** Το §2, από την επικεφαλίδα «## 2.» ως την «## 3.». */
export function section2(md) {
  const start = md.search(/^## 2\. /m);
  const end = md.search(/^## 3\. /m);
  if (start < 0 || end < 0) throw new Error('docs/24: δεν βρέθηκαν οι επικεφαλίδες «## 2.» / «## 3.»');
  return md.slice(start, end);
}

/** value → decimals, για κάθε αριθμό που γράφει το doc. */
export function docIndex(text) {
  const out = [];
  for (const m of cleanDoc(text).matchAll(NUM_RE)) {
    const lit = m[2];
    out.push({ value: Math.abs(toNumber(lit)), decimals: decimalsOf(lit) });
  }
  return out;
}

export function toNumber(lit) {
  return Number(lit.replace(/\./g, '').replace(',', '.'));
}

export function decimalsOf(lit) {
  const i = lit.indexOf(',');
  return i < 0 ? 0 : lit.length - i - 1;
}

/**
 * ΑΥΣΤΗΡΗ ΑΚΡΙΒΕΙΑ (owner 2026-09-13 production closure, docs/24 §2.106).
 *
 * Ο αριθμός της οθόνης καλύπτεται από αριθμό του doc μόνο αν (1) το doc ΔΕΝ είναι λιγότερο ακριβές
 * (doc.decimals ≥ screen.decimals) και (2) οι δύο τιμές είναι ΙΣΕΣ στην ακρίβεια του doc — δηλαδή η
 * οθόνη έκοψε το πολύ τελικά μηδενικά («0,84» ↔ «0,840»), όχι πληροφορία.
 *
 * ΤΙ ΗΤΑΝ ΩΣ 2026-09-13 ΚΑΙ ΓΙΑΤΙ ΑΛΛΑΞΕ: ταίριασμα στην **πιο χοντρή** από τις δύο ακρίβειες,
 * `round(x·10^min(d_οθόνης, d_doc))`. Το σκεπτικό ήταν να περνά το +1,87 ως «+1,9». Στην πράξη
 * δούλευε και ανάποδα: ένα «1» της οθόνης «τεκμηριωνόταν» από το «0,840», το «0,980» από το «1», το
 * «28,5 °C» από ένα άσχετο «29». 22 αριθμοί οθόνης περνούσαν μόνο έτσι (και 6 ακόμη μετρούσαν ως §2
 * ενώ τεκμηριώνονταν μόνο εκτός §2). Η στρογγυλοποίηση ακριβέστερης τιμής επιτρέπεται πλέον ΜΟΝΟ
 * μέσω ισχυρισμού του μητρώου (`app/src/lib/claims/registry.mjs`), με ρητό κανόνα και αναμενόμενη
 * τιμή από το παραγόμενο αρχείο.
 * ΜΗΝ το γυρίσεις σε ±1 ή σε «πιο χοντρή ακρίβεια»: αυτό είναι ακριβώς το σφάλμα που διορθώθηκε.
 */
export function matches(screen, doc) {
  if (doc.decimals < screen.decimals) return false;
  const f = 10 ** doc.decimals;
  return Math.round(screen.value * f) === Math.round(doc.value * f);
}

// ─────────────────────────────────────────────────────────────────────────────
// Γ. Ο parser των σελίδων — chunks ορατού κειμένου, με τις κλάσεις τους
// ─────────────────────────────────────────────────────────────────────────────

const INLINE = new Set([
  'b', 'strong', 'i', 'em', 'span', 'a', 'sup', 'sub', 'small', 'code', 'abbr', 'u', 's', 'mark',
  'var', 'time', 'q', 'br', 'wbr', 'tspan', 'nobr', 'del', 'ins', 'kbd',
]);
const DROP = new Set(['style', 'script', 'template']);
// Τα σχήματα του SVG ΔΕΝ είναι void: το `<rect><title>…</title></rect>` είναι ο τρόπος που μπαίνει
// tooltip σε στήλη — αν τα κλείσουμε εδώ, χάνεται η γονική σχέση που ξεχωρίζει το tooltip από τον
// τίτλο του γραφήματος. Όσα γράφονται αυτοκλειόμενα (`<line …/>`) τα πιάνει το selfClose.
const VOID = new Set(['br', 'wbr', 'img', 'input', 'hr', 'meta', 'link', 'source', 'area', 'col']);

const ENTITIES = {
  nbsp: ' ', amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", middot: '·', ndash: '–', mdash: '—',
  hellip: '…', deg: '°', plusmn: '±', times: '×', minus: '−', laquo: '«', raquo: '»', thinsp: ' ',
  ensp: ' ', emsp: ' ', shy: '', sup2: '²', sup3: '³', micro: 'µ', permil: '‰',
};

function decodeEntities(s) {
  return s
    .replace(/&#x([0-9a-f]+);/gi, (_, h) => String.fromCodePoint(parseInt(h, 16)))
    .replace(/&#(\d+);/g, (_, d) => String.fromCodePoint(Number(d)))
    .replace(/&([a-z][a-z0-9]*);/gi, (m, n) => (n.toLowerCase() in ENTITIES ? ENTITIES[n.toLowerCase()] : m));
}

/**
 * Σπάει το HTML σε chunks ορατού κειμένου. Τα inline tags διαλύονται, ώστε η κάρτα
 * `<div class="v">+0,492<span class="u">°C/δεκαετία</span></div>` να δώσει **ένα** chunk με τη μονάδα
 * του — αλλιώς κάθε τιμή κάρτας θα έμοιαζε γυμνός αριθμός.
 */
export function chunks(html) {
  const out = [];
  const stack = [];
  let buf = '';
  // Θέση του chunk στο HTML [start, end): το μητρώο ισχυρισμών καλύπτει αριθμό ΜΟΝΟ μέσα στο δικό του
  // στοιχείο (`claims/check.mjs` `coveredBy`). Με σύγκριση κειμένου, ένα «6,3 km» ισχυρισμού κάλυπτε
  // και το ίδιο «6,3 km» σε άλλη παράγραφο — το έπιασε το `numbers.test.ts` (2026-09-13).
  let bufStart = -1;
  let inSvgText = false;
  let boxes = 0;
  const textEqDetails = new Set();

  const flush = (endAt) => {
    const text = decodeEntities(buf).replace(/\s+/g, ' ').trim();
    const start = bufStart;
    buf = '';
    bufStart = -1;
    if (!text) return;
    const el = stack[stack.length - 1];
    if (el && el.tag === 'summary' && /\(κείμενο\)\s*$/.test(text)) {
      const d = [...stack].reverse().find((e) => e.tag === 'details');
      if (d) textEqDetails.add(d.id);
    }
    if (!/\d/.test(text)) return;
    const parent = stack[stack.length - 2];
    const cell = [...stack].reverse().find((e) => e.tag === 'td' || e.tag === 'th');
    const box = [...stack].reverse().find((e) => /\b(card|chart)\b/.test(e.cls));
    out.push({
      text,
      tag: el ? el.tag : 'body',
      parentTag: parent ? parent.tag : '',
      cell: cell ? `${cell.tag}.${cell.cls}` : '',
      box: box ? box.id : -1,
      // ΟΛΑ τα περιβάλλοντα <details>, όχι μόνο ένα. ΗΤΑΝ `stack.find(…)` = το ΕΞΩΤΕΡΙΚΟ, ενώ ο
      // κανόνας «(κείμενο)» από πάνω σημαδεύει το ΕΣΩΤΕΡΙΚΟ (`[...stack].reverse().find`). Όσο
      // κανένα <details> δεν ήταν φωλιασμένο, τα δύο συνέπιπταν και η ασυμμετρία ήταν αόρατη.
      // Με την προοδευτική αποκάλυψη του `24` §2.80 (ένα `details.fold` ανά ενότητα) τα
      // κείμενα-ισοδύναμα των γραφημάτων βρέθηκαν ΜΕΣΑ σε άλλο <details>, οι δύο ταυτότητες
      // απέκλιναν, και το `textEq` γινόταν σιωπηλά `false` για ό,τι ζούσε εκεί μέσα.
      details: stack.filter((e) => e.tag === 'details').map((e) => e.id),
      classes: stack.map((e) => e.cls).filter(Boolean).join(' '),
      inSvg: stack.some((e) => e.tag === 'svg'),
      svgText: inSvgText,
      start,
      end: endAt,
    });
  };

  const re = /<!--[\s\S]*?-->|<(\/?)([a-zA-Z][\w:-]*)((?:"[^"]*"|'[^']*'|[^>])*?)(\/?)>/g;
  let last = 0;
  let m;
  while ((m = re.exec(html))) {
    const piece = html.slice(last, m.index);
    if (piece && bufStart < 0) bufStart = last;
    buf += piece;
    last = re.lastIndex;
    if (m[0].startsWith('<!--')) continue;
    const [, close, rawTag, attrs, selfClose] = m;
    const tag = rawTag.toLowerCase();

    if (DROP.has(tag)) {
      if (!close) {
        const end = html.indexOf(`</${tag}`, re.lastIndex);
        re.lastIndex = end < 0 ? html.length : end;
        last = re.lastIndex;
      }
      continue;
    }
    // ── ΤΑ ATTRIBUTES ΕΙΝΑΙ ΚΕΙΜΕΝΟ ΠΟΥ ΔΙΑΒΑΖΕΙ ΑΝΘΡΩΠΟΣ (2026-09-11, `24` §2.42) ──
    // Ο tokenizer ΚΑΤΑΝΑΛΩΝΕΙ τα tags: μόνο ό,τι είναι ΑΝΑΜΕΣΑ σε tags μπαίνει στο `buf`.
    // Το `attrs` χρησιμοποιούνταν αποκλειστικά για το `class`. Άρα κανένα `aria-label`, `alt`
    // ή `title` δεν έφτανε ποτέ στον έλεγχο — και αυτά είναι ακριβώς τα «text equivalents»,
    // δηλαδή το κείμενο που ακούει ο χρήστης screen reader. Ένα sparkline που δίνει το εύρος
    // ΜΟΝΟ στο aria-label (ο σωστός τρόπος να γίνει προσβάσιμο ένα γράφημα) θα έστελνε αριθμό
    // στον χρήστη ΧΩΡΙΣ γραμμή στο docs/24 §2, και ο φύλακας δεν θα το ήξερε.
    // Σήμερα δεν διαρρέει τίποτα κρίσιμο· το κανάλι όμως ήταν ανοιχτό.
    if (!close && attrs) {
      for (const am of attrs.matchAll(/\b(aria-label|alt|title)\s*=\s*"([^"]*)"/g)) {
        const val = am[2].trim();
        if (!val) continue;
        const cls = /\bclass\s*=\s*"([^"]*)"/.exec(attrs)?.[1] ?? '';
        if (!/\d/.test(val)) continue;
        // ΤΟ `box` ΠΡΕΠΕΙ ΝΑ ΥΠΟΛΟΓΙΖΕΤΑΙ ΟΠΩΣ ΚΑΙ ΣΤΟ ΟΡΑΤΟ ΚΕΙΜΕΝΟ. Με `box: -1` το chunk
        // έχανε τη σύνδεση με το κουτί του γραφήματος — και μαζί της κάθε σήμανση που ζει στο
        // κουτί (π.χ. `ΔΟΚΙΜΑΣΤΙΚΟ`), οπότε ένα aria-label δοκιμαστικής τιμής εμφανιζόταν ως
        // πραγματικό χρέος τεκμηρίωσης. Η πρώτη γραφή αυτού του μπλοκ το έκανε ακριβώς αυτό.
        const abox = [...stack].reverse().find((e) => /\b(card|chart)\b/.test(e.cls));
        const acell = [...stack].reverse().find((e) => e.tag === 'td' || e.tag === 'th');
        out.push({
          text: val,
          tag: `@${am[1]}`,
          parentTag: tag,
          cell: acell ? `${acell.tag}.${acell.cls}` : '',
          box: abox ? abox.id : -1,
          // ΟΛΑ τα περιβάλλοντα <details>, όχι μόνο ένα. ΗΤΑΝ `stack.find(…)` = το ΕΞΩΤΕΡΙΚΟ, ενώ ο
      // κανόνας «(κείμενο)» από πάνω σημαδεύει το ΕΣΩΤΕΡΙΚΟ (`[...stack].reverse().find`). Όσο
      // κανένα <details> δεν ήταν φωλιασμένο, τα δύο συνέπιπταν και η ασυμμετρία ήταν αόρατη.
      // Με την προοδευτική αποκάλυψη του `24` §2.80 (ένα `details.fold` ανά ενότητα) τα
      // κείμενα-ισοδύναμα των γραφημάτων βρέθηκαν ΜΕΣΑ σε άλλο <details>, οι δύο ταυτότητες
      // απέκλιναν, και το `textEq` γινόταν σιωπηλά `false` για ό,τι ζούσε εκεί μέσα.
      details: stack.filter((e) => e.tag === 'details').map((e) => e.id),
          classes: [...stack.map((e) => e.cls).filter(Boolean), cls].filter(Boolean).join(' '),
          inSvg: stack.some((e) => e.tag === 'svg') || tag === 'svg',
          svgText: false,
          start: m.index,
          end: m.index,
        });
      }
    }

    if (INLINE.has(tag)) continue; // δεν σπάει chunk, δεν αλλάζει stack

    flush(m.index);
    if (tag === 'text' || tag === 'title' || tag === 'desc') inSvgText = !close && tag === 'text';
    if (close) {
      const i = stack.map((e) => e.tag).lastIndexOf(tag);
      if (i >= 0) stack.length = i;
    } else if (!selfClose && !VOID.has(tag)) {
      const cls = /\bclass\s*=\s*"([^"]*)"/.exec(attrs)?.[1] ?? '';
      stack.push({ tag, cls, id: boxes++ });
    }
  }
  const tail = html.slice(last);
  if (tail && bufStart < 0) bufStart = last;
  buf += tail;
  flush(html.length);

  // Κείμενο-ισοδύναμο είναι ό,τι βρίσκεται μέσα σε **οποιοδήποτε** <details> με summary «(κείμενο)»,
  // σε όποιο βάθος φωλιάσματος κι αν είναι αυτό.
  for (const c of out) c.textEq = c.details.some((id) => textEqDetails.has(id));

  // Επαναλαμβανόμενη γραμμή σειράς: ίδιος **σκελετός** κειμένου με άλλους αριθμούς, πολλές φορές
  // στη σελίδα («W-TPH-IR 2017-11-07→2022-11-01: 6/44 detects (86 % cens)» × 20). Είναι CSV
  // τυπωμένο σε λίστα αντί για πίνακα — οι λέξεις αλλάζουν ανά γραμμή, γι' αυτό συνθλίβονται κι αυτές.
  const shape = (t) => t.replace(NUM_RE, '#').replace(/\p{L}+/gu, 'w');
  const counts = new Map();
  for (const c of out) counts.set(shape(c.text), (counts.get(shape(c.text)) ?? 0) + 1);
  for (const c of out) c.repeats = counts.get(shape(c.text)) ?? 1;
  return out;
}

// ─────────────────────────────────────────────────────────────────────────────
// Δ. Ο έλεγχος
// ─────────────────────────────────────────────────────────────────────────────

function maskAll(text) {
  let t = text;
  for (const [re] of MASKS) t = t.replace(re, (s) => ' '.repeat(s.length));
  t = t.replace(COORD_RE, (s) => ' '.repeat(s.length));
  return t;
}

/** Μονάδα «κολλητά μετά», επιτρέποντας ενδιάμεσο εύρος τιμών: «60–140/έτος», «10–100 µg/L». */
const UNIT_AFTER = new RegExp(String.raw`^[\s ]*(?:[–—…\-−+±\d,.\s/]{0,12})${UNIT}`, 'u');
const PERCENT_AFTER = /^[\s ]*%/;

/** Γιατί αυτός ο αριθμός διαβάζεται ως τιμή — ή `null` αν δεν διαβάζεται. */
/**
 * ΟΥΣΙΑΣΤΙΚΑ ΠΟΣΟΤΗΤΑΣ — «39 **ετών**», «37 **κελιά**», «11 **δείγματα**», «13 **έτη**».
 *
 * ΓΙΑΤΙ ΠΡΟΣΤΕΘΗΚΕ (2026-09-11, `24` §2.54). Ο κανόνας «χωρίς μονάδα/πρόσημο/δεκαδικό → πρόζα»
 * έκρυβε **2.348** αριθμούς, τον μεγαλύτερο κουβά του ελέγχου. Μέσα του ζούσαν **93 γυμνοί
 * ακέραιοι που είναι ΙΣΧΥΡΙΣΜΟΙ** — «τα **37** κελιά είναι ΕΝΑ δείγμα», «n = **11** δείγματα ΟΛΘ»,
 * «πάνω από τον μέσο των **39** ετών». Ένας ακέραιος χωρίς μονάδα δεν είναι λιγότερο ισχυρισμός
 * από έναν με μονάδα· απλώς η μονάδα του είναι **το ουσιαστικό δίπλα του**.
 *
 * ΤΟ ΚΟΣΤΟΣ ΜΕΤΡΗΘΗΚΕ ΠΡΙΝ ΜΠΕΙ Ο ΚΑΝΟΝΑΣ: και οι **93 έχουν ήδη γραμμή στο §2** — 0 στο
 * υπόλοιπο doc, 0 πουθενά. Δηλαδή ο κανόνας δεν δημιουργεί χρέος σήμερα· πιάνει τον **επόμενο**
 * αδήλωτο ισχυρισμό. Το κατώφλι `>= 2` κρατά έξω τα «0» και «1» της πρόζας («ένα σημείο»,
 * «0 ημέρες»), που δεν είναι μετρήσιμοι ισχυρισμοί αλλά τρόπος γραφής.
 */
const COUNT_AFTER = new RegExp('^\\s*(?:'
  + 'ημέρ\\w*|έτη|ετών|χρόν\\w*|μήν\\w*|εβδομάδ\\w*|ώρ[εα]\\w*|λεπτ\\w*'
  + '|σταθμ\\w*|δείγματ\\w*|δειγματοληψ\\w*|μετρήσ\\w*|τιμ[έώής]\\w*|γραμμ[έώής]\\w*'
  + '|σημεί\\w*|θέσε\\w*|κελι\\w*|pixel|φορ[έά]\\w*|records?|αποφάσ\\w*|εκθέσ\\w*'
  + '|αρχεί\\w*|σελίδ\\w*|παράμετρ\\w*|επεισόδι\\w*|γεγονότ\\w*'
  + ')');

function significance({ lit, sign, after, isValueClass }) {
  if (/,/.test(lit)) return 'δεκαδικό κόμμα';
  if (/\./.test(lit)) return 'χιλιάδες';
  if (sign) return 'πρόσημο';
  if (PERCENT_AFTER.test(after) || UNIT_AFTER.test(after)) return 'μονάδα';
  if (isValueClass) return 'τιμή κάρτας';
  if (COUNT_AFTER.test(after) && Math.abs(toNumber(lit)) >= 2) return 'μέτρημα';
  return null;
}

const YEAR = (v, d) => d === 0 && v >= 1900 && v <= 2100;

/**
 * ΠΡΟΤΑΣΗ, ΟΧΙ ΓΡΑΜΜΗ ΣΕΙΡΑΣ — έξι ή περισσότερες ελληνικές λέξεις ≥ 4 γραμμάτων (`24` §2.54).
 * (έξι οπουδήποτε μέσα στο chunk, όχι συνεχόμενες — η πρώτη μορφή απαιτούσε συνεχόμενες και
 * δεν έπιασε ΚΑΜΙΑ από τις δύο γνωστές περιπτώσεις· φάνηκε γιατί μέτρησα την επίπτωση πριν).
 * Χρησιμοποιείται για να ΜΗΝ εξαιρείται η πρόζα που ζει μέσα σε ένα «κείμενο-ισοδύναμο»:
 * το `<details>` εξαιρείται επειδή περιέχει **τη σειρά με άλλη μορφή**, όχι επειδή ό,τι μπει
 * μέσα του παύει να είναι ισχυρισμός. Μετρημένο στο `dist/`: 2 τέτοιες περιπτώσεις
 * («μέσα στα **7** έτη 2019–2025», «οι **30** τιμές ACF»), και οι δύο ήδη τεκμηριωμένες.
 */
const GREEK_WORD = /[Α-Ωα-ωίϊΐόάέύϋΰήώΆΈΉΊΌΎΏ]{4,}/g;
const PROSE_CHUNK = { test: (t) => (t.match(GREEK_WORD) ?? []).length >= 6 };

/** Ετικέτα άξονα = ΟΛΟΚΛΗΡΟ το `<text>` είναι ένας αριθμός (με προαιρετικό «%» ή «×»), τίποτε άλλο. */
const BARE_NUMBER = /^\s*[−+-]?[\d.,]+\s*[%×]?\s*$/;

/** Πού επιτρέπεται να μετρήσει η επανάληψη ως «σειρά»: ποτέ σε πρόζα, τίτλο ή τιμή κάρτας. */
const SERIES_TAGS = new Set(['li', 'dd', 'dt', 'td', 'text', 'title', 'option', 'tr']);

export function scanPage(page, html) {
  const found = { checked: [], ignored: [] };
  let prev = '';
  for (const chunk of chunks(html)) {
    const skip = SKIP_CONTEXT.find((s) => s.hit(chunk));
    const isValueClass = chunk.classes.split(/\s+/).some((c) => VALUE_CLASSES.includes(c));
    const masked = maskAll(chunk.text);
    for (const m of masked.matchAll(NUM_RE)) {
      const lit = m[2];
      const sign = (m[1] ?? '').trim();
      const value = Math.abs(toNumber(lit));
      const decimals = decimalsOf(lit);
      const at = m.index + m[0].length;
      const after = chunk.text.slice(at, at + 24);
      const item = {
        page,
        lit: (sign || '') + lit,
        value,
        decimals,
        // Η τιμή κάρτας είναι σχεδόν γυμνή («+0,492°C/δεκαετία») — χωρίς την ετικέτα της από πάνω,
        // ο άνθρωπος που διαβάζει το μήνυμα δεν ξέρει ποια κάρτα να ανοίξει.
        context: (chunk.text.length < 30 && prev ? `${prev} → ` : '') + context(chunk.text, m.index, m[0].length),
        chunkClasses: chunk.classes,
        // Για το ταίριασμα με στοιχείο `data-claim` (ίδιο στοιχείο, ίδια σελίδα) — βλ. `coveredBy`.
        chunkText: chunk.text,
        chunkStart: chunk.start,
        chunkEnd: chunk.end,
      };
      const why = significance({ lit, sign, after, isValueClass });

      if (!why) { found.ignored.push({ ...item, reason: 'χωρίς μονάδα/πρόσημο/δεκαδικό — πρόζα' }); continue; }
      if (YEAR(value, decimals) && why !== 'μονάδα') { found.ignored.push({ ...item, reason: 'έτος' }); continue; }
      if (skip) { found.ignored.push({ ...item, reason: skip.why }); continue; }
      if (chunk.textEq && !PROSE_CHUNK.test(chunk.text)) {
        // `<details><summary>… (κείμενο)</summary>`: το **κείμενο-ισοδύναμο** ενός γραφήματος, όπως
        // το απαιτεί ο κανόνας προσβασιμότητας του έργου. Είναι η ίδια σειρά με άλλη μορφή — ο
        // πίνακας των 39 ετών, οι 30 τιμές ACF, οι μέθοδοι ανά παράμετρο. Αν έμπαινε στον έλεγχο,
        // το κείμενο-ισοδύναμο θα κόστιζε περισσότερο από το γράφημα και θα έφευγε από τις σελίδες.
        found.ignored.push({ ...item, reason: 'κείμενο-ισοδύναμο γραφήματος (details «(κείμενο)»)' });
        continue;
      }
      if (SERIES_TAGS.has(chunk.tag) && chunk.repeats >= 4 && !isValueClass) {
        // Ίδιο σχήμα κειμένου, άλλοι αριθμοί, ≥4 φορές στη σελίδα: γραμμή σειράς, όχι ισχυρισμός.
        // Πιάνει τα CSV που τυπώνονται σε λίστα (`<li>9/20 detects (55 % cens)</li>`) εκεί που η
        // σελίδα δεν διάλεξε πίνακα. Η πρόζα και οι τιμές καρτών δεν επαναλαμβάνονται ποτέ έτσι.
        found.ignored.push({ ...item, reason: `επαναλαμβανόμενη γραμμή σειράς (×${chunk.repeats})` });
        continue;
      }
      if (/^td\..*\bnum\b/.test(chunk.cell)) {
        // Κελί **αριθμητικής στήλης** πίνακα (`<td class="num">`): οι πίνακες των σελίδων είναι
        // τυπωμένα `data/derived/patterns/*.csv` — η ΣΕΙΡΑ έχει γραμμή στο §2 (ορισμός, script,
        // CSV, missing-data rule) και τις ΤΙΜΕΣ τους τις κλειδώνουν τα method/patterns tests
        // απέναντι στα ίδια τα CSV. Απαίτηση για γραμμή στο §2 ανά κελί σημαίνει 60 γραμμές για
        // έναν πίνακα 11 ετών — αυτό είναι το test που σβήνεται.
        // ΠΡΟΣΟΧΗ: η εξαίρεση είναι το `class="num"`, δηλαδή **δήλωση της σελίδας** ότι η στήλη
        // είναι δεδομένα. Ένας ισχυρισμός σε κελί χωρίς `num` (ή σε `th`) ελέγχεται κανονικά.
        found.ignored.push({ ...item, reason: 'κελί αριθμητικής στήλης πίνακα (td.num)' });
        continue;
      }
      if (chunk.inSvg && (chunk.tag === 'title' || chunk.tag === 'desc') && chunk.parentTag !== 'svg') {
        // Tooltip σημείου/στήλης (`<rect><title>1988: 61 ημέρες</title></rect>`): είναι **η ίδια η
        // σειρά ζωγραφισμένη**, όχι ισχυρισμός. Η σειρά έχει τη γραμμή της στο §2 (ορισμός, script,
        // CSV) και τους αριθμούς της τους ελέγχουν τα method/patterns tests απέναντι στα CSV. Ένα
        // test που απαιτεί γραμμή στο §2 για καθεμία από 39 ετήσιες τιμές θα σβηνόταν την πρώτη μέρα.
        // Ο τίτλος του ΙΔΙΟΥ του γραφήματος (άμεσο παιδί του <svg>, εκεί που ζει η σήμανση
        // ΜΕΤΡΗΣΗ/ΜΟΝΤΕΛΟ) ελέγχεται κανονικά.
        found.ignored.push({ ...item, reason: 'tooltip σημείου σειράς σε SVG' });
        continue;
      }
      if (chunk.svgText && !sign && BARE_NUMBER.test(chunk.text)) {
        // Άξονας γραφήματος: η κλίμακα είναι απεικόνιση της σειράς, όχι ισχυρισμός.
        //
        // ΓΙΑΤΙ «ΟΛΟΚΛΗΡΟ ΤΟ <text> ΕΙΝΑΙ ΓΥΜΝΟΣ ΑΡΙΘΜΟΣ» ΚΑΙ ΟΧΙ `why !== 'μονάδα'`
        // (2026-09-11, `24` §2.51). Η παλιά συνθήκη ήταν **άχρηστη και επικίνδυνη ταυτόχρονα**:
        // το `significance()` επιστρέφει `'δεκαδικό κόμμα'` ΠΡΙΝ προλάβει να δει τη μονάδα, άρα
        // **κάθε δεκαδικό μέσα σε SVG <text> αγνοούνταν — ακόμη κι με «mg/L» δίπλα του**. Οι
        // γνήσιες ετικέτες άξονα είναι ακέραιες και κόβονταν ήδη νωρίτερα ως πρόζα, άρα ο κανόνας
        // δεν εξαιρούσε ΚΑΜΙΑ πραγματική ετικέτα — μετρήθηκε σε όλο το `dist/`: **2 hits, και τα
        // δύο ήταν πρόταση-ισχυρισμός μέσα σε γράφημα**. Δηλαδή ο φύλακας έκρινε από τη ΘΕΣΗ
        // (είναι σε <text>;) αντί από το ΠΕΡΙΕΧΟΜΕΝΟ (είναι ετικέτα;) — το ίδιο μοτίβο «ο φύλακας
        // επαληθεύει ύπαρξη, όχι λειτουργία» που βρέθηκε 5 φορές σε αυτόν τον έλεγχο.
        found.ignored.push({ ...item, reason: 'ετικέτα άξονα SVG' });
        continue;
      }
      found.checked.push({ ...item, why });
    }
    prev = chunk.text.slice(0, 60);
  }
  return found;
}

function context(text, index, len) {
  const a = Math.max(0, index - 45);
  const b = Math.min(text.length, index + len + 45);
  return (a > 0 ? '…' : '') + text.slice(a, b).trim() + (b < text.length ? '…' : '');
}

/**
 * Στατικό redirect του Astro για παλιά διεύθυνση: μια γραμμή, χωρίς περιεχόμενο να ελεγχθεί. Το όριο μεγέθους είναι ο
 * κανόνας — μια κανονική σελίδα με `http-equiv="refresh"` δεν γλιτώνει τον έλεγχο (ίδιος κανόνας στο preflight).
 */
export const isRedirectStub = (html) => html.length < 1000 && html.includes('<meta http-equiv="refresh"');

/**
 * Οι σελίδες του build. Το `page` είναι η ταυτότητα ΜΕΣΑ στην περιοχή (`/map`, όχι `/thermaikos/map` — `routes.mjs`),
 * ώστε claims, allowlist, tests και docs/24 να μη γράφουν πουθενά την περιοχή. Τα redirect stubs δεν επιστρέφονται.
 */
export function distPages(dir = DIST) {
  if (!existsSync(dir)) return null;
  const walk = (d) => readdirSync(d).flatMap((n) => {
    const p = join(d, n);
    return statSync(p).isDirectory() ? walk(p) : [p];
  });
  return walk(dir)
    .filter((f) => f.endsWith('.html'))
    .sort()
    .filter((f) => !isRedirectStub(readFileSync(f, 'utf8')))
    .map((f) => ({ page: pageId('/' + relative(dir, f).replace(/index\.html$/, '')), file: f }));
}

/**
 * Ταιριάζει εγγραφή λίστας με αριθμό ΚΑΙ σελίδα. Ο αριθμός γράφεται όπως τυπώνεται, με ή χωρίς πρόσημο.
 *
 * ΜΟΤΙΒΟ ΑΝΤΙ ΓΙΑ ΤΙΜΗ (2026-09-12). Μια εγγραφή μπορεί να δώσει `match: /…/` αντί για `value` —
 * **μόνο** όταν οι αριθμοί είναι **αυτούσια παραθέματα από έγγραφο τρίτου** και άρα (α) δεν είναι
 * δικές μας μετρικές και (β) αλλάζουν όποτε εκδίδεται νέα απόφαση, οπότε μια λίστα σταθερών τιμών
 * θα σάπιζε σε κάθε ενημέρωση. Ο κανόνας «χωρίς λόγο δεν μπαίνει» ΔΕΝ χαλαρώνει, και ο ratchet
 * μένει: εγγραφή που δεν ταιριάζει σε κανέναν αριθμό θεωρείται ξεπερασμένη και σπάει το test.
 */
export function entryFor(list, item) {
  const bare = item.lit.replace(/^[+−±-]\s?/, '');
  return list.find((e) => {
    if (e.page !== item.page && e.page !== '*') return false;
    if (e.match) return e.match.test(item.lit) && (!e.context || e.context.test(item.context ?? ''));
    return e.value === item.lit || e.value === bare;
  });
}

/**
 * Ο έλεγχος. Το κατώφλι αποτυχίας είναι το γράμμα του `docs/24` §0 — «Κάθε αριθμός στο dashboard έχει
 * μια γραμμή σε **αυτό το doc**» — άρα:
 *   • δεν βρέθηκε **πουθενά** στο docs/24        → **failure** (σπάει το npm test)
 *   • βρέθηκε στο docs/24 αλλά **έξω από το §2** → **προειδοποίηση** (τυπώνεται, δεν σπάει)
 * Ο λόγος που το δεύτερο δεν σπάει: οι γραμμές του §1 (S/C rows) και του §3 είναι κανονική
 * τεκμηρίωση· το «να μεταφερθεί και στο §2» είναι δουλειά του κατόχου του doc, όχι λόγος να μείνει
 * κόκκινο το test. Ένα μονίμως κόκκινο test σβήνεται, και τότε δεν φυλάει τίποτα.
 */
export function check({ docText, pages, claims = null }) {
  const idx2 = docIndex(section2(docText));
  const idxAll = docIndex(docText);
  const failures = [];
  const outsideS2 = [];
  const debt = [];
  const ok = [];
  const ignored = [];
  const used = new Set();
  // (β) Το μητρώο ισχυρισμών τρέχει ΠΡΩΤΟ: ό,τι πέρασε εδώ καλύπτει τον ίδιο αριθμό, στο ίδιο
  // στοιχείο, και στη γενική σάρωση (αλλιώς μια σωστή στρογγυλοποίηση «6,3» του 6,344 θα έσπαγε).
  const cl = claims ? checkClaims({ pages, claims, docText }) : { failures: [], checks: 0, covered: [] };

  for (const { page, file } of pages) {
    const res = scanPage(page, readFileSync(file, 'utf8'));
    ignored.push(...res.ignored);
    for (const item of res.checked) {
      if (idx2.some((d) => matches(item, d))) { ok.push({ ...item, where: '§2' }); continue; }
      const byClaim = coveredBy(cl.covered, item);
      if (byClaim) { ok.push({ ...item, where: `ισχυρισμός ${byClaim.id}` }); continue; }
      const a = entryFor(ALLOWLIST, item);
      if (a) { used.add(a); ok.push({ ...item, where: `allowlist: ${a.why}` }); continue; }
      if (idxAll.some((d) => matches(item, d))) {
        outsideS2.push(item);
        ok.push({ ...item, where: 'docs/24, εκτός §2' });
        continue;
      }
      const d = entryFor(DEBT, item);
      if (d) { used.add(d); debt.push({ ...item, note: d.note }); continue; }
      failures.push(item);
    }
  }
  // Ratchet: εγγραφή που δεν ταίριαξε πουθενά είναι ξεπερασμένη — ο αριθμός έφυγε ή άλλαξε. Σβήνεται.
  const stale = [...ALLOWLIST, ...DEBT].filter((e) => !used.has(e));
  return {
    failures, outsideS2, debt, stale, ok, ignored, docCount2: idx2.length, docCountAll: idxAll.length,
    claimFailures: cl.failures, claimChecks: cl.checks, claimCount: claims ? claims.length : 0,
  };
}

/**
 * Πόσες σελίδες ΠΡΕΠΕΙ τουλάχιστον να έχει το build: μία ανά `src/pages/**.astro`. Οι `[region]` δεν είναι σελίδες αλλά καλούπια: κάθε άλλη
 * δημοσιευμένη περιοχή δίνει σίγουρα αρχική και `/data`, οι υπόλοιπες εξαρτώνται από τα θέματά της.
 */
function expectedPages() {
  const dir = join(APP, 'src', 'pages');
  const walk = (d) => readdirSync(d).flatMap((n) => {
    const p = join(d, n);
    return statSync(p).isDirectory() ? walk(p) : [p];
  });
  const regions = join(APP, '..', 'config', 'regions');
  const others = readdirSync(regions).filter((f) => f.endsWith('.json')).map((f) => JSON.parse(readFileSync(join(regions, f), 'utf8')))
    .filter((r) => r.published && r.slug !== REGION.slug).length;
  return walk(dir).filter((f) => f.endsWith('.astro') && !f.includes('[')).length + 2 * others;
}

export function run() {
  if (!existsSync(DOC)) {
    return { fatal: `Δεν βρέθηκε το ${DOC} — ο έλεγχος δεν έχει απέναντι σε τι να συγκρίνει τους αριθμούς.` };
  }
  const pages = distPages();
  const want = expectedPages();
  if (!pages || pages.length === 0) {
    return {
      fatal: `Δεν υπάρχει build στο ${DIST}. Ο έλεγχος του docs/24 §0 τρέχει πάνω στο ΧΤΙΣΜΕΝΟ site — τρέξε «npm run build» και ξαναδοκίμασε.`,
    };
  }
  if (pages.length < want) {
    // Μισοχτισμένο dist (π.χ. build που τρέχει αυτή τη στιγμή) δίνει ΨΕΥΤΙΚΑ «πέρασε»: οι σελίδες
    // που λείπουν δεν ελέγχονται καθόλου. Καλύτερα δυνατό σφάλμα παρά σιωπηλά μισός έλεγχος.
    return {
      fatal: `Ελλιπές build: ${pages.length} σελίδες στο dist/ ενώ το src/pages/ έχει ${want}. `
        + 'Μισοχτισμένο dist σημαίνει μισός έλεγχος — τρέξε «npm run build» και ξαναδοκίμασε '
        + '(αν τρέχει build αυτή τη στιγμή, περίμενε να τελειώσει).',
    };
  }
  return check({ docText: readFileSync(DOC, 'utf8'), pages, claims: CLAIMS });
}

/** Το μήνυμα αποτυχίας: ο αριθμός, η σελίδα, το συμφραζόμενο, και τι κάνει ο άνθρωπος. */
export function report(item) {
  return [
    `  ${item.lit}  ·  σελίδα ${item.page}`,
    `    συμφραζόμενα: ${item.context}`,
    `    → γράψε γραμμή γι' αυτόν τον αριθμό στο docs/24 §2 (ορισμός · αλγόριθμος · inputs ·`,
    `      αβεβαιότητα · missing-data rule · script · CSV), ή αφαίρεσέ τον από τη σελίδα.`,
    `      Αν ΔΕΝ μπορεί να έχει γραμμή (π.χ. δεν είναι μετρική), γράψε εγγραφή ΜΕ ΛΟΓΟ στο`,
    `      app/scripts/numbers-allowlist.mjs — χωρίς λόγο δεν μπαίνει.`,
  ].join('\n');
}

export function summary(r) {
  const lines = [
    `docs/24 §2: ${r.docCount2} αριθμοί στο ευρετήριο (όλο το doc: ${r.docCountAll})`,
    `ελέγχθηκαν ${r.ok.length + r.debt.length + r.failures.length} αριθμοί οθόνης · αγνοήθηκαν ${r.ignored.length} (πρόζα, έτη, ημερομηνίες, σειρές)`,
    `μητρώο ισχυρισμών: ${r.claimCount ?? 0} ισχυρισμοί · ${r.claimChecks ?? 0} έλεγχοι σε σελίδες · ${(r.claimFailures ?? []).length} αποτυχίες`,
  ];
  if (r.outsideS2.length) {
    lines.push(`\nΠΡΟΕΙΔΟΠΟΙΗΣΗ — τεκμηριωμένα στο docs/24 αλλά ΟΧΙ στο §2 (${r.outsideS2.length}):`);
    for (const i of r.outsideS2) lines.push(`  ${i.lit} · ${i.page} · ${i.context}`);
    lines.push('  → η γραμμή τους ζει στο §1/§3· το §0 τα καλύπτει, το §2 όχι ακόμη.');
  }
  if (r.debt.length) {
    lines.push(`\nΧΡΕΟΣ ΤΕΚΜΗΡΙΩΣΗΣ — καταγεγραμμένο στο numbers-allowlist.mjs (${r.debt.length}):`);
    for (const i of r.debt) lines.push(`  ${i.lit} · ${i.page} · ${i.note}`);
    lines.push('  → κάθε γραμμή που γράφεται στο docs/24 σβήνει μία εγγραφή από το DEBT.');
  }
  if (r.stale.length) {
    lines.push(`\nΞΕΠΕΡΑΣΜΕΝΕΣ ΕΓΓΡΑΦΕΣ στο numbers-allowlist.mjs (${r.stale.length}) — ΚΑΛΑ ΝΕΑ:`);
    for (const e of r.stale) lines.push(`  ${e.value} · ${e.page} — ο αριθμός τεκμηριώθηκε ή έφυγε από τη σελίδα· σβήσε τη γραμμή.`);
  }
  return lines.join('\n');
}

// ── CLI ──────────────────────────────────────────────────────────────────────
if (process.argv[1] && import.meta.url.endsWith(process.argv[1].replace(/^.*?(?=\/scripts\/)/, ''))) {
  const r = run();
  if (r.fatal) { console.error(r.fatal); process.exit(1); }
  console.log(summary(r));

  if (process.argv.includes('--ignored')) {
    const by = new Map();
    for (const i of r.ignored) by.set(i.reason.replace(/ \(×\d+\)$/, ''), (by.get(i.reason.replace(/ \(×\d+\)$/, '')) ?? 0) + 1);
    console.log('\nαγνοήθηκαν, ανά λόγο:');
    for (const [k, v] of [...by].sort((a, b) => b[1] - a[1])) console.log(`  ${v}× ${k}`);
  }
  if (process.argv.includes('--all')) {
    console.log('\nπέρασαν:');
    for (const i of r.ok) console.log(`  ${i.lit} · ${i.page} · ${i.where} · ${i.context}`);
  }
  if (r.failures.length) {
    console.log(`\nΧΩΡΙΣ ΓΡΑΜΜΗ ΣΤΟ docs/24 (${r.failures.length}):`);
    for (const i of r.failures) console.log(report(i));
  }
  if (r.claimFailures.length) {
    console.log(`\nΙΣΧΥΡΙΣΜΟΙ ΠΟΥ ΑΠΕΤΥΧΑΝ (${r.claimFailures.length}) — app/src/lib/claims/registry.mjs:`);
    for (const f of r.claimFailures) console.log(reportClaim(f));
  }
  // Οι ξεπερασμένες εγγραφές είναι ακαταστασία, όχι κίνδυνος: τυπώνονται (summary), δεν σπάνε.
  process.exit(r.failures.length || r.claimFailures.length ? 1 : 0);
}
