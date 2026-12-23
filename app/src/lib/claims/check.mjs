/**
 * Ο έλεγχος των σημασιολογικών ισχυρισμών πάνω στο ΧΤΙΣΜΕΝΟ site (owner 2026-09-13 production closure).
 *
 * Για κάθε `data-claim="id"`:
 *   1. το id υπάρχει στο μητρώο            — αλλιώς failure (ορφανό attribute)
 *   2. η σελίδα είναι στις `pages` του id   — αλλιώς failure (ο ισχυρισμός ταξίδεψε χωρίς να δηλωθεί)
 *   3. ο αριθμός βρίσκεται (ολόκληρο κείμενο ή `locate`), διαβάζεται με ελληνική στίξη, και περνά
 *      τον κανόνα του απέναντι στην τιμή που υπολογίζεται ΤΩΡΑ από το παραγόμενο αρχείο.
 * Και για κάθε id: κάθε σελίδα των `pages` του πρέπει να τον δείχνει τουλάχιστον μία φορά —
 * αλλιώς failure (σελίδα που έχασε το σήμα ή τον αριθμό, και ο έλεγχος θα περνούσε κενός).
 *
 * Η στήλη `docs24` κάθε ισχυρισμού πρέπει να είναι υπαρκτή επικεφαλίδα του docs/24 §2.
 */
import { readFileSync } from 'node:fs';
import { claimElements } from './extract.mjs';
import { parseClaimValue, parseNumber, findNumbers, ruleCheck } from './numparse.mjs';

/** Οι επικεφαλίδες «### 2.N» του §2. */
export function section2Ids(docText) {
  const start = docText.search(/^## 2\. /m);
  const end = docText.search(/^## 3\. /m);
  if (start < 0 || end < 0) throw new Error('docs/24: δεν βρέθηκαν οι επικεφαλίδες «## 2.» / «## 3.»');
  return new Set([...docText.slice(start, end).matchAll(/^### (2\.\d+) /gm)].map((m) => m[1]));
}

/** Σχήμα εγγραφής. Επιστρέφει λίστα προβλημάτων (κενή = εντάξει). */
export function validateEntry(c, ids2) {
  const bad = [];
  if (!/^[a-z0-9][a-z0-9-]*$/.test(c.id ?? '')) bad.push(`id «${c.id}» δεν είναι kebab-case`);
  if (!c.pages || typeof c.pages !== 'object' || Object.keys(c.pages).length === 0) bad.push('χωρίς pages');
  for (const [p, loc] of Object.entries(c.pages ?? {})) {
    if (!/^\/[a-z-]*$/.test(p)) bad.push(`σελίδα «${p}»`);
    if (loc !== null && !(loc instanceof RegExp)) bad.push(`${p}: locate πρέπει να είναι RegExp ή null`);
    if (loc instanceof RegExp && !/\(\?<n>/.test(loc.source)) bad.push(`${p}: το locate δεν έχει ομάδα (?<n>…)`);
  }
  if (typeof c.expected !== 'function') bad.push('expected δεν είναι συνάρτηση (η τιμή υπολογίζεται, δεν γράφεται)');
  if (typeof c.unit !== 'string') bad.push('χωρίς unit');
  const r = c.rule ?? {};
  const kinds = ['decimals', 'sig', 'tolerance'].filter((k) => k in r);
  if (kinds.length !== 1) bad.push(`κανόνας: ακριβώς ένα από decimals/sig/tolerance (${JSON.stringify(c.rule)})`);
  if (!/^2\.\d+$/.test(c.docs24 ?? '')) bad.push(`docs24 «${c.docs24}»`);
  else if (ids2 && !ids2.has(c.docs24)) bad.push(`docs24 §${c.docs24} δεν υπάρχει στο §2`);
  if (typeof c.source !== 'string' || c.source.length < 10) bad.push('χωρίς source (αρχείο → κανόνας)');
  return bad;
}

function targets(c, page, el) {
  const loc = c.pages[page];
  if (!loc) return [{ raw: el.text, label: el.label, whole: true }];
  const ms = loc.flags.includes('g') ? [...el.text.matchAll(loc)] : [loc.exec(el.text)].filter(Boolean);
  return ms.map((m) => ({ raw: m.groups.n, label: m.groups.label ?? el.label, whole: false, at: m.index }));
}

/** Ένας ισχυρισμός σε ένα στοιχείο → [{ ok, why, lits[] }]. */
export function evaluate(c, page, el) {
  const out = [];
  let ts;
  try { ts = targets(c, page, el); } catch (e) { return [{ ok: false, why: e.message, lits: [] }]; }
  if (ts.length === 0) return [{ ok: false, why: `το locate ${c.pages[page]} δεν βρήκε τίποτα στο «${el.text.slice(0, 160)}»`, lits: [] }];
  for (const t of ts) {
    let exp;
    try {
      exp = c.expected(t.label ?? undefined);
    } catch (e) {
      out.push({ ok: false, why: `η αναμενόμενη τιμή δεν υπολογίστηκε: ${e.message}`, lits: [] });
      continue;
    }
    let label = null;
    if (exp && typeof exp === 'object' && !Array.isArray(exp)) { label = exp.label; exp = exp.value; }
    if (label !== null && label !== undefined && String(label) !== String(t.label)) {
      out.push({ ok: false, why: `ετικέτα «${t.label}» ενώ τα δεδομένα λένε «${label}»`, lits: [] });
      continue;
    }
    if (exp === null) {
      // Η πηγή ΔΕΝ έχει τιμή (π.χ. ζώνη εκτός μητρώου): η οθόνη ΔΕΝ πρέπει να δείχνει αριθμό.
      const n = findNumbers(t.raw).length;
      out.push(n === 0 ? { ok: true, lits: [] } : { ok: false, why: `τα δεδομένα δεν έχουν τιμή, η οθόνη δείχνει «${t.raw}»`, lits: [] });
      continue;
    }
    let shown;
    try {
      shown = parseClaimValue(t.raw);
    } catch (e) {
      out.push({ ok: false, why: e.message, lits: [] });
      continue;
    }
    if (Array.isArray(exp)) {
      if (shown.kind !== 'range') { out.push({ ok: false, why: `αναμενόταν εύρος [${exp}], η οθόνη δείχνει «${t.raw}»`, lits: [] }); continue; }
      const a = ruleCheck(shown.lo, exp[0], c.rule);
      const b = ruleCheck(shown.hi, exp[1], c.rule);
      out.push({ ok: a.ok && b.ok, why: [a.why, b.why].filter(Boolean).join(' · '), lits: [shown.lo.lit, shown.hi.lit] });
    } else {
      if (shown.kind !== 'single') { out.push({ ok: false, why: `αναμενόταν ένας αριθμός (${exp}), η οθόνη δείχνει εύρος «${t.raw}»`, lits: [] }); continue; }
      const r = ruleCheck(shown.n, exp, c.rule);
      out.push({ ok: r.ok, why: r.why, lits: [shown.n.lit] });
    }
  }
  return out;
}

/**
 * Ο έλεγχος. `pages` = [{ page, file }] (όπως `distPages()`), `claims` = το μητρώο.
 * Επιστρέφει { failures, checks, covered }: `covered` τροφοδοτεί τη γενική σάρωση — αριθμός που
 * πέρασε εδώ θεωρείται τεκμηριωμένος ΜΟΝΟ στο ίδιο στοιχείο της ίδιας σελίδας.
 */
export function checkClaims({ pages, claims, docText }) {
  const failures = [];
  const covered = [];
  let checks = 0;
  const ids2 = docText ? section2Ids(docText) : null;
  const byId = new Map();
  for (const c of claims) {
    if (byId.has(c.id)) failures.push({ id: c.id, page: '—', why: 'διπλό id στο μητρώο' });
    byId.set(c.id, c);
    for (const b of validateEntry(c, ids2)) failures.push({ id: c.id, page: '—', why: `μητρώο: ${b}` });
  }
  const built = new Set(pages.map((p) => p.page));
  const seen = new Map(claims.map((c) => [c.id, new Set()]));

  for (const { page, file } of pages) {
    for (const el of claimElements(readFileSync(file, 'utf8'))) {
      for (const id of el.ids) {
        const c = byId.get(id);
        if (!c) { failures.push({ id, page, why: `data-claim «${id}» δεν υπάρχει στο μητρώο (app/src/lib/claims/registry.mjs)`, text: el.text }); continue; }
        if (!(page in c.pages)) { failures.push({ id, page, why: `ο ισχυρισμός εμφανίζεται σε σελίδα που δεν δηλώνει το μητρώο (${Object.keys(c.pages).join(', ')})`, text: el.text }); continue; }
        seen.get(id).add(page);
        for (const r of evaluate(c, page, el)) {
          checks++;
          if (r.ok) covered.push({ page, id, lits: r.lits, text: el.text, start: el.start, end: el.end });
          else failures.push({ id, page, why: r.why, text: el.text });
        }
      }
    }
  }
  for (const c of claims) {
    for (const p of Object.keys(c.pages ?? {})) {
      if (!built.has(p)) failures.push({ id: c.id, page: p, why: 'η σελίδα του μητρώου δεν υπάρχει στο build' });
      else if (!seen.get(c.id).has(p)) failures.push({ id: c.id, page: p, why: 'λείπει από τη σελίδα: κανένα στοιχείο με αυτό το data-claim' });
    }
  }
  return { failures, checks, covered };
}

/**
 * Αριθμός της γενικής σάρωσης που τον κάλυψε ισχυρισμός ΣΤΟ ΙΔΙΟ ΣΤΟΙΧΕΙΟ: ίδια σελίδα, ίδιο literal,
 * και το chunk της σάρωσης και το στοιχείο του ισχυρισμού περιέχουν το ένα το άλλο ΣΤΟ HTML (θέσεις,
 * όχι κείμενο). Η πρώτη γραφή σύγκρινε κείμενο και κάλυπτε το ίδιο «6,3 km» σε άλλη παράγραφο.
 * Όριο: ίδιο literal δύο φορές στο ΙΔΙΟ chunk, μία μέσα και μία έξω από ένα inline `<b data-claim>`,
 * καλύπτεται και στις δύο θέσεις — το chunk δεν κρατά θέση ανά αριθμό.
 */
export function coveredBy(covered, item) {
  const bare = (l) => String(l).replace(/^[+−±-]\s?/, '');
  const s = item.chunkStart;
  const e = item.chunkEnd;
  if (!Number.isInteger(s) || !Number.isInteger(e) || s < 0) return undefined;
  return covered.find((c) => c.page === item.page
    && c.lits.some((l) => bare(l) === bare(item.lit))
    && ((s >= c.start && e <= c.end) || (c.start >= s && c.end <= e)));
}

export function reportClaim(f) {
  return `  [${f.id}] · σελίδα ${f.page}\n    ${f.why}${f.text ? `\n    κείμενο: «${f.text.slice(0, 180)}»` : ''}`;
}

export { parseNumber };
