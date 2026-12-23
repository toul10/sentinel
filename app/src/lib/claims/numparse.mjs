/**
 * ΣΗΜΑΣΙΟΛΟΓΙΚΟΙ ΕΛΕΓΧΟΙ ΑΡΙΘΜΩΝ — ο parser και οι κανόνες στρογγυλοποίησης
 * (owner 2026-09-13 production closure).
 *
 * Ο αριθμός της οθόνης γράφεται με ελληνική στίξη (docs/24 §5.5): «.» χιλιάδες, «,» δεκαδικά,
 * «−» (U+2212) ή «-» για αρνητικό. Εδώ διαβάζεται ως { value, decimals, lit } και συγκρίνεται με
 * την ΑΝΑΜΕΝΟΜΕΝΗ τιμή, που υπολογίζεται τη στιγμή του ελέγχου από το παραγόμενο αρχείο
 * (`registry.mjs`), με ΡΗΤΟ κανόνα ανά ισχυρισμό:
 *
 *   { decimals: d }   η οθόνη γράφει ΑΚΡΙΒΩΣ d δεκαδικά και απέχει ≤ ½·10^−d από την αναμενόμενη
 *                     (σωστή στρογγυλοποίηση, όποια φορά κι αν πάρει η ισοπαλία). Πλήθος
 *                     (αναμενόμενη ακέραιη, d = 0) ⇒ ΙΣΟΤΗΤΑ.
 *   { sig: s }        s σημαντικά ψηφία, ίδια ανοχή στη θέση του τελευταίου ψηφίου.
 *   { tolerance: t }  |οθόνη − αναμενόμενη| ≤ t (μόνο όπου η ανοχή είναι η ίδια η δήλωση).
 *
 * Μόνο εδώ επιτρέπεται η οθόνη να στρογγυλοποιεί ακριβέστερη τιμή. Η γενική σάρωση του
 * `check_numbers.mjs` ΔΕΝ στρογγυλοποιεί (ταιριάζει μόνο ίση τιμή, με τελικά μηδενικά το πολύ).
 */

/** Ο αριθμός, όπως στο `check_numbers.mjs`: τα lookarounds απορρίπτουν `PM10`, `r04c07`, `S_1_2`. */
const W = String.raw`\p{L}\p{N}_`;
export const NUM_RE = new RegExp(
  String.raw`(?<![${W}.,])([+\-−±]\s?)?(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?)(?![${W}]|[.,]\d)`,
  'gu',
);

/** Ένα literal («1.052», «−0,192», «+3,5») → { value, decimals, lit }. Σπάει σε ό,τι δεν είναι αριθμός. */
export function parseNumber(raw) {
  const s = String(raw).trim();
  const m = /^([+\-−±])?\s?(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?)$/u.exec(s);
  if (!m) throw new Error(`δεν είναι αριθμός με ελληνική στίξη: «${raw}»`);
  const body = m[2];
  const sign = m[1] === '-' || m[1] === '−' ? -1 : 1;
  const i = body.indexOf(',');
  return {
    lit: s,
    value: sign * Number(body.replace(/\./g, '').replace(',', '.')),
    decimals: i < 0 ? 0 : body.length - i - 1,
    pm: m[1] === '±',
  };
}

/** Όλοι οι αριθμοί ενός κειμένου, με θέση. Το πρόσημο κρατιέται ΜΟΝΟ αν κολλάει στο ψηφίο. */
export function findNumbers(text) {
  const out = [];
  for (const m of String(text).matchAll(NUM_RE)) {
    const signRaw = m[1] ?? '';
    out.push({ index: m.index, end: m.index + m[0].length, signRaw, body: m[2] });
  }
  return out;
}

/** Διαχωριστικό εύρους ανάμεσα σε δύο αριθμούς: «42–66», «42 και 66», «−8,8…+3,5», «7,20 – 8,55». */
const RANGE_SEP = /^\s*(?:–|—|-|−|…|\.{3}|και|έως|ως)\s*$/u;

/**
 * Το κείμενο ενός ισχυρισμού → { kind: 'single', n } ή { kind: 'range', lo, hi }.
 * Περισσότεροι από δύο αριθμοί, ή δύο χωρίς διαχωριστικό εύρους, είναι ΑΣΑΦΕΙΑ και σπάνε:
 * ο ισχυρισμός πρέπει να δείχνει ΠΟΙΟΝ αριθμό ελέγχει (`locate` στο μητρώο).
 */
export function parseClaimValue(text) {
  const t = String(text);
  const nums = findNumbers(t);
  const make = (x, allowSign) => {
    // «7,20 - 8,55»: ASCII/typographic μείον με κενό ΠΡΙΝ και ΜΕΤΑ είναι διαχωριστικό, όχι πρόσημο.
    const sign = allowSign ? x.signRaw.trim() : '';
    return parseNumber(`${sign}${x.body}`);
  };
  if (nums.length === 1) return { kind: 'single', n: make(nums[0], true) };
  if (nums.length === 2) {
    const [a, b] = nums;
    const gap = t.slice(a.end, b.index);
    // Ο NUM_RE κολλά το «- » του «7,20 - 8,55» στον δεύτερο αριθμό ως πρόσημο. Κενό ανάμεσα και
    // κενό μετά το σύμβολο ⇒ είναι διαχωριστικό. Κολλητό στο ψηφίο («−8,8…+3,5») μένει πρόσημο.
    if (/^\s*$/.test(gap) && /^[-−]\s/u.test(b.signRaw)) {
      return { kind: 'range', lo: make(a, true), hi: make(b, false) };
    }
    if (RANGE_SEP.test(gap)) return { kind: 'range', lo: make(a, true), hi: make(b, true) };
    throw new Error(`δύο αριθμοί χωρίς διαχωριστικό εύρους: «${t}»`);
  }
  if (nums.length === 0) throw new Error(`κανένας αριθμός: «${t}»`);
  throw new Error(`${nums.length} αριθμοί — ο ισχυρισμός χρειάζεται locate: «${t}»`);
}

/** Έλεγχος κανόνα. Επιστρέφει { ok, why }. */
export function ruleCheck(shown, expected, rule) {
  if (typeof expected !== 'number' || !Number.isFinite(expected)) {
    return { ok: false, why: `η αναμενόμενη τιμή δεν είναι πεπερασμένος αριθμός (${expected})` };
  }
  if (!rule || typeof rule !== 'object') return { ok: false, why: 'λείπει κανόνας στρογγυλοποίησης' };
  const diff = Math.abs(shown.value - expected);
  const eps = 1e-9 * Math.max(1, Math.abs(expected));
  if ('decimals' in rule) {
    const d = rule.decimals;
    if (shown.decimals !== d) {
      return { ok: false, why: `γράφεται με ${shown.decimals} δεκαδικά, ο κανόνας λέει ${d} (αναμενόμενη ${expected})` };
    }
    if (d === 0 && Number.isInteger(expected)) {
      return shown.value === expected
        ? { ok: true }
        : { ok: false, why: `πλήθος ${shown.lit} ≠ ${expected}` };
    }
    const tol = 0.5 * 10 ** -d + eps;
    return diff <= tol
      ? { ok: true }
      : { ok: false, why: `${shown.lit} δεν είναι στρογγυλοποίηση του ${expected} σε ${d} δεκαδικά` };
  }
  if ('sig' in rule) {
    if (expected === 0) return shown.value === 0 ? { ok: true } : { ok: false, why: `${shown.lit} ≠ 0` };
    const mag = Math.floor(Math.log10(Math.abs(expected)));
    const unit = 10 ** (mag - rule.sig + 1);
    return diff <= unit / 2 + eps
      ? { ok: true }
      : { ok: false, why: `${shown.lit} δεν είναι το ${expected} σε ${rule.sig} σημαντικά ψηφία` };
  }
  if ('tolerance' in rule) {
    return diff <= rule.tolerance + eps
      ? { ok: true }
      : { ok: false, why: `|${shown.lit} − ${expected}| > ${rule.tolerance}` };
  }
  return { ok: false, why: `άγνωστος κανόνας ${JSON.stringify(rule)}` };
}
