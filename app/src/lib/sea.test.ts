/**
 * Η «ΘΑΛΑΣΣΑ & ΝΕΡΑ» ΣΤΟ ΧΤΙΣΜΕΝΟ `dist/` — οι κανόνες του docs/24 §5.6 για τον δορυφόρο ως μηχανή.
 *
 * Πήρε τη θέση του φύλακα της σελίδας «Το σημείο», που έφυγε στις 2026-12-23 (D-63). Ό,τι έμεινε από τα ευρήματά της στην οθόνη
 * κρατά τους ίδιους κανόνες· ό,τι αφορούσε πίνακες που δεν δείχνονται πια έφυγε μαζί τους, και οι τιμές τους μένουν κλειδωμένες στο
 * `reference/sat.test.ts`. Οι αναμενόμενες τιμές βγαίνουν από το `reference/sat`: το test λέει «η οθόνη λέει ό,τι το CSV».
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { distPages } from '../../scripts/check_numbers.mjs';
import * as sat from './reference/sat.ts';

const pages = distPages();
assert.ok(pages?.length, 'χρειάζεται build στο dist/ — τρέξε npm run build');
const html = readFileSync(pages!.find((p) => p.page === '/sea')!.file, 'utf8');
const visible = (h: string) => h.replace(/<!--[\s\S]*?-->/g, ' ').replace(/<(style|script)\b[\s\S]*?<\/\1>/g, ' ').replace(/<[^>]*>/g, ' ').replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&').replace(/\s+/g, ' ');
const t = visible(html);
const facts = [...(/<ul class="facts">([\s\S]*?)<\/ul>/.exec(html)?.[1] ?? '').matchAll(/<li[^>]*>([\s\S]*?)<\/li>/g)].map((m) => ({ html: m[1], text: visible(m[1]) }));
const fact = (needle: string) => {
  const hit = facts.find((f) => f.text.includes(needle));
  assert.ok(hit, `δεν βρέθηκε το εύρημα «${needle}»`);
  return hit!;
};
const d = (v: number, k = 2) => new Intl.NumberFormat('el-GR', { minimumFractionDigits: k, maximumFractionDigits: k }).format(v);

test('§5.6.1 — skin ≠ ένα μέτρο: η πρόταση υπάρχει ΑΚΡΙΒΩΣ μία φορά, με τα ίδια λόγια', () => {
  assert.equal(t.split(sat.SKIN_SENTENCE).length - 1, 1);
});

test('§5.6.2 — κάθε badge δορυφόρου λέει ΤΙ είναι: L3S παρατήρηση, L4 ανάλυση', () => {
  const badges = [...html.matchAll(/<span class="bdg bdg-src bdg-src--satellite"[^>]*>((?:<span[^>]*>[^<]*<\/span>)*)<\/span>/g)]
    .map((m) => /<span class="bdg-p">([^<]*)<\/span>/.exec(m[1])?.[1].trim() ?? null);
  assert.ok(badges.length >= 4, `${badges.length} badges δορυφόρου — ο έλεγχος τυφλώθηκε`);
  for (const b of badges) assert.ok(b === 'L3S (παρατήρηση)' || b === 'L4 (ανάλυση)', `badge δορυφόρου χωρίς προϊόν: «${b}»`);
});

test('§5.6.2 — ημέρες πάνω από κατώφλι: «τουλάχιστον», από το L4, δίπλα στον αριθμό', () => {
  const x = sat.thresholdsHead.t26;
  assert.equal(x.meanDaysPerYear.isLowerBound, true);
  const f = fact(`${x.thresholdC} °C`);
  assert.ok(f.text.includes(`τουλάχιστον ${d(x.meanDaysPerYear.value, 1)} ημέρες τον χρόνο`), f.text);
  assert.match(f.html, /L4 \(ανάλυση\)/);
});

test('§5.6.3 — η κάλυψη λέγεται αυτούσια, με την αιτία της, δίπλα σε badge παρατήρησης', () => {
  // Η παρατήρηση σε ένα σημείο είναι αραιή επειδή έχει σύννεφα. Ποτέ «ο δορυφόρος απέτυχε» (§2.90).
  assert.match(fact(sat.COVERAGE_SENTENCE).html, /L3S \(παρατήρηση\)/);
  assert.match(sat.COVERAGE_SENTENCE, /σύννεφα/);
});

test('§2.21 — η διαφορά από το κελί του μοντέλου έχει την απόστασή του, και δεν είναι διόρθωση', () => {
  const f = fact(`${d(sat.diffTotal.mad.value)} °C`);
  assert.ok(f.text.includes(`${d(sat.MODEL_CELL.distanceKm, 1)} km`), 'η διαφορά χωρίς την απόσταση διαβάζεται ως σφάλμα του μοντέλου');
  assert.doesNotMatch(t, /διορθωμέν[ηοα] σειρά|σφάλμα του μοντέλου/);
});

test('καμία κρίση για το νερό, καμία αξιολόγηση πρόγνωσης, κανένας μετρητής θαλάσσιου καύσωνα', () => {
  assert.doesNotMatch(t, /η θάλασσα είναι/);
  assert.doesNotMatch(t, /καθαρ\p{L}*\s+(?:νερ|θάλασσ|ακτ|παραλί)/u);
  for (const w of ['MAE', 'ridge', 'persistence', 'skill', 'καύσων']) assert.ok(!t.includes(w), `υλικό της Μεθόδου σε σελίδα πολίτη: «${w}»`);
  // Η κολύμβηση και η ασφάλεια ονομάζονται μόνο για να πούμε ότι ΔΕΝ τις κρίνουμε.
  const rest = t.replace(/Δεν αφορά κολύμβηση\./g, '').replace(/Για κολύμβηση: \S+ \([^)]*\)/g, '').replace(/Δεν είναι βεβαίωση ασφάλειας\./g, '');
  const body = rest.slice(rest.indexOf('Δώδεκα μήνες'), rest.indexOf('Πιο βαθιά'));
  assert.ok(body.length > 1500, 'ο έλεγχος τυφλώθηκε');
  assert.doesNotMatch(body, /κολύμβ|κατάλληλ|ασφαλ|ασφάλ|μολυσμ|υγιειν/i);
});

test('κύμα: μόνο η πρόταση «έως Χ m», καμία άλλη τιμή ή χάρτης του (D-44, D-62)', () => {
  // Μένουν έξω η πρόταση, η εικόνα της περιοχής της, που δεν έχει αριθμό (D-68), και οι δύο λεζάντες που λένε ότι οι εικόνες (D-67) και οι
  // ρυτίδες στο νερό της σκηνής (D-68) ΔΕΝ το δείχνουν.
  const says = /<article class="pt-say[^"]*" data-topic="wave"[\s\S]*?<\/article>/.exec(html);
  assert.ok(says, 'χωρίς την πρόταση του κύματος ο έλεγχος τυφλώνεται');
  assert.doesNotMatch(visible(html.slice(says!.index + says![0].length).split('</section>')[0]), /\d/, 'τιμή δίπλα στην πρόταση του κύματος');
  const out = visible(html.replace(says![0], ' ')).replace('δεν δείχνει τον σημερινό καιρό ή το κύμα', '').replace('Οι ρυτίδες είναι σχέδιο, δεν δείχνουν κύμα.', '');
  assert.doesNotMatch(out, /κύμα|κυματισμ/i, 'το κύμα εμφανίζεται έξω από την πρότασή του');
});
