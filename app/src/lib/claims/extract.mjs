/**
 * Βρίσκει τα στοιχεία με `data-claim="…"` στο ΧΤΙΣΜΕΝΟ HTML και δίνει το ορατό κείμενό τους.
 *
 * ΓΙΑΤΙ ΧΩΡΙΣΤΟΣ ΑΠΟ ΤΟΝ `chunks()` ΤΟΥ `check_numbers.mjs`. Εκείνος διαλύει τα inline tags (`<b>`,
 * `<span>`) χωρίς να διαβάσει τα attributes τους — και σχεδόν κάθε αριθμός-ισχυρισμός ζει μέσα σε
 * `<b>`. Εδώ το attribute διαβάζεται σε ΚΑΘΕ στοιχείο, inline ή block, και το κείμενο είναι όλο το
 * περιεχόμενο ως το αντίστοιχο κλείσιμο (με βάθος φωλιάσματος).
 *
 *   data-claim="id1 id2"      ένα ή περισσότερα ids του μητρώου· με πολλά ids ο καθένας βρίσκει τον
 *                             αριθμό του με το `locate` του μητρώου.
 *   data-claim-label="…"      ετικέτα (π.χ. όνομα ζώνης) όταν η αναμενόμενη τιμή εξαρτάται από αυτήν.
 *
 * Κείμενο σε `aria-label`/`title` ΔΕΝ σημαδεύεται: τα αντίγραφα εκεί τα καλύπτει η γενική σάρωση.
 */

const INLINE = new Set([
  'b', 'strong', 'i', 'em', 'span', 'a', 'sup', 'sub', 'small', 'code', 'abbr', 'u', 's', 'mark',
  'var', 'time', 'q', 'wbr', 'nobr', 'del', 'ins', 'kbd',
]);
const DROP = new Set(['style', 'script', 'template']);
const VOID = new Set(['br', 'wbr', 'img', 'input', 'hr', 'meta', 'link', 'source', 'area', 'col']);

const ENTITIES = {
  nbsp: ' ', amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", middot: '·', ndash: '–', mdash: '—',
  hellip: '…', deg: '°', plusmn: '±', times: '×', minus: '−', laquo: '«', raquo: '»', thinsp: ' ',
  ensp: ' ', emsp: ' ', shy: '', sup2: '²', sup3: '³', micro: 'µ', permil: '‰',
};

export function decodeEntities(s) {
  return String(s)
    .replace(/&#x([0-9a-f]+);/gi, (_, h) => String.fromCodePoint(parseInt(h, 16)))
    .replace(/&#(\d+);/g, (_, d) => String.fromCodePoint(Number(d)))
    .replace(/&([a-z][a-z0-9]*);/gi, (m, n) => (n.toLowerCase() in ENTITIES ? ENTITIES[n.toLowerCase()] : m));
}

/** Ορατό κείμενο ενός κομματιού HTML: inline tags διαλύονται, τα υπόλοιπα γίνονται κενό. */
export function visibleText(html) {
  return decodeEntities(
    String(html)
      .replace(/<!--[\s\S]*?-->/g, '')
      .replace(/<(style|script|template)\b[\s\S]*?<\/\1\s*>/gi, ' ')
      .replace(/<\/?([a-zA-Z][\w:-]*)(?:"[^"]*"|'[^']*'|[^>])*>/g, (_, t) => (INLINE.has(t.toLowerCase()) ? '' : ' ')),
  ).replace(/\s+/g, ' ').trim();
}

const TAG = /<!--[\s\S]*?-->|<(\/?)([a-zA-Z][\w:-]*)((?:"[^"]*"|'[^']*'|[^>])*?)(\/?)>/g;

/** [{ ids, label, tag, text }] για κάθε στοιχείο με `data-claim`, με τη σειρά που ανοίγουν. */
export function claimElements(html) {
  const src = String(html);
  const found = [];
  const stack = [];
  const re = new RegExp(TAG.source, 'g');
  let m;
  const close = (entry, endIndex) => {
    if (entry.claim) { entry.claim.html = src.slice(entry.claim.start, endIndex); entry.claim.end = endIndex; }
  };
  while ((m = re.exec(src))) {
    if (m[0].startsWith('<!--')) continue;
    const [, isClose, raw, attrs, self] = m;
    const tag = raw.toLowerCase();
    if (!isClose && DROP.has(tag)) {
      const end = src.toLowerCase().indexOf(`</${tag}`, re.lastIndex);
      re.lastIndex = end < 0 ? src.length : end;
      continue;
    }
    if (isClose) {
      const i = stack.map((e) => e.tag).lastIndexOf(tag);
      if (i < 0) continue;
      for (const e of stack.slice(i)) close(e, m.index);
      stack.length = i;
      continue;
    }
    const cm = /(?:^|\s)data-claim\s*=\s*"([^"]*)"/.exec(attrs);
    const lm = /(?:^|\s)data-claim-label\s*=\s*"([^"]*)"/.exec(attrs);
    const claim = cm
      ? { ids: cm[1].trim().split(/\s+/).filter(Boolean), label: lm ? decodeEntities(lm[1]) : null, tag, start: re.lastIndex, html: null }
      : null;
    if (claim) found.push(claim);
    if (self || VOID.has(tag)) {
      if (claim) { claim.html = ''; claim.end = claim.start; }
      continue;
    }
    stack.push({ tag, claim });
  }
  for (const e of stack) close(e, src.length);
  // `start`/`end` = θέση του περιεχομένου στο HTML: με αυτήν (όχι με το κείμενο) η γενική σάρωση
  // ξέρει ότι ένας αριθμός βρίσκεται ΜΕΣΑ στο στοιχείο του ισχυρισμού.
  return found.map((c) => ({ ids: c.ids, label: c.label, tag: c.tag, start: c.start, end: c.end, text: visibleText(c.html ?? '') }));
}
