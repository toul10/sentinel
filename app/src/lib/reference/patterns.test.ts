/**
 * Έλεγχος του κοινού reader των `data/derived/patterns/*.csv`.
 *
 * Δύο μισά, σκόπιμα:
 *  1. **Ο parser** πάνω σε συνθετικό κείμενο — εκεί ελέγχονται οι διαδρομές ΣΦΑΛΜΑΤΟΣ (λάθος
 *     πλήθος πεδίων, διπλή στήλη, μη αριθμητική τιμή). Δεν μπαίνει fixture CSV στον φάκελο
 *     δεδομένων: ο φάκελος είναι έξοδος των analysis scripts, όχι χώρος του app.
 *  2. **Τα ΠΡΑΓΜΑΤΙΚΑ CSV** που διαβάζει το `/history` — με τους αριθμούς του `docs/24` §2.6–§2.9.
 *     Αν ξανατρέξει ένα analysis script και αλλάξει αριθμός, σπάει εδώ ΚΑΙ αλλάζει στα docs — μαζί,
 *     όχι με το χέρι. Αυτό είναι όλο το νόημα του «κάθε αριθμός έχει γραμμή στο docs/24 §2».
 *
 * Τρέξιμο (από app/):  node --test src/lib/reference/*.test.ts
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { parseCsvLine, parseTable, load, columns, where, one, expectCount } from './patterns.ts';
import { distPages } from '../../../scripts/check_numbers.mjs';

// ---------- 1. ο parser ----------

test('parseCsvLine: κόμμα μέσα σε εισαγωγικά δεν σπάει το πεδίο', () => {
  assert.deepEqual(parseCsvLine('a,"b, c",,"x ""y"" z"'), ['a', 'b, c', '', 'x "y" z']);
  assert.deepEqual(parseCsvLine('a5,,'), ['a5', '', '']);
});

test('parseTable: κεφαλίδα και γραμμές, με τη σειρά του CSV', () => {
  const t = parseTable('t', 'a,b\n1,x\n2,y\n');
  assert.deepEqual(t.columns, ['a', 'b']);
  assert.equal(t.rows.length, 2);
  assert.equal(t.rows[0].num('a'), 1);
  assert.equal(t.rows[1].str('b'), 'y');
});

test('parseTable: σπάει σε λάθος πλήθος πεδίων, με τον αριθμό γραμμής', () => {
  assert.throws(() => parseTable('t', 'a,b\n1,x\n2\n'), /γραμμή 3: 1 πεδία αντί για 2/);
});

test('parseTable: σπάει σε διπλή στήλη, κενό όνομα στήλης, ή κεφαλίδα χωρίς δεδομένα', () => {
  assert.throws(() => parseTable('t', 'a,a\n1,2\n'), /διπλή στήλη «a»/);
  assert.throws(() => parseTable('t', 'a,\n1,2\n'), /κενό όνομα στήλης/);
  assert.throws(() => parseTable('t', 'a,b\n'), /κεφαλίδα χωρίς γραμμές δεδομένων/);
});

test('str/num: άγνωστη στήλη σπάει και λέει ποιες υπάρχουν — ποτέ undefined', () => {
  const r = parseTable('t', 'a,b\n1,x\n').rows[0];
  assert.throws(() => r.str('c'), /λείπει η στήλη «c» \(υπάρχουν: a, b\)/);
  assert.throws(() => r.num('c'), /λείπει η στήλη «c»/);
});

test('num vs numOrNull: το κενό είναι πληροφορία, το «abc» είναι σφάλμα', () => {
  const r = parseTable('t', 'v,e,bad\n2.5,,abc\n').rows[0];
  assert.equal(r.num('v'), 2.5);
  assert.equal(r.numOrNull('v'), 2.5);
  // Κενό κελί: το numOrNull το επιστρέφει ως null, το num σπάει. Ποτέ 0, ποτέ NaN.
  assert.equal(r.numOrNull('e'), null);
  assert.throws(() => r.num('e'), /κενή αριθμητική τιμή στη στήλη «e»/);
  // Μη αριθμητικό: σπάνε ΚΑΙ ΤΑ ΔΥΟ — αλλιώς ένα «abc» θα περνούσε σιωπηλά ως null.
  assert.throws(() => r.num('bad'), /μη αριθμητική τιμή «abc» στη στήλη «bad»/);
  assert.throws(() => r.numOrNull('bad'), /μη αριθμητική τιμή «abc»/);
  // Και το κενό string του Number('') δεν γίνεται 0.
  assert.notEqual(r.numOrNull('e'), 0);
});

test('bool: μόνο True/False του pandas — τίποτα άλλο δεν περνά', () => {
  const r = parseTable('t', 'y,n,e,x\nTrue,False,,ναι\n').rows[0];
  assert.equal(r.bool('y'), true);
  assert.equal(r.bool('n'), false);
  assert.equal(r.boolOrNull('e'), null);
  assert.throws(() => r.bool('e'), /κενή τιμή στη στήλη «e»/);
  assert.throws(() => r.bool('x'), /δεν είναι True\/False αλλά «ναι»/);
});

test('one(): σπάει σε 0 και σε >1 — ποτέ «η πρώτη που βρέθηκε»', () => {
  const rows = parseTable('t', 'k,v\na,1\na,2\nb,3\n').rows;
  assert.equal(one(rows, { k: 'b' }).num('v'), 3);
  assert.throws(() => one(rows, { k: 'a' }), /2 γραμμές για k=a — περίμενα ακριβώς 1/);
  assert.throws(() => one(rows, { k: 'z' }), /0 γραμμές για k=z/);
  assert.equal(where(rows, { k: 'a' }).length, 2);
});

test('expectCount(): φύλακας πλήθους μετά από φίλτρο', () => {
  assert.equal(expectCount([1, 2], 2, 'γραμμές').length, 2);
  assert.throws(() => expectCount([1, 2], 3, 'γραμμές'), /2 γραμμές αντί για 3/);
});

test('load(): άκυρο όνομα και ανύπαρκτο αρχείο σπάνε με μήνυμα', () => {
  assert.throws(() => load('../curated/observations'), /άκυρο όνομα πίνακα/);
  assert.throws(() => load('a5_δεν_υπάρχει'), /άκυρο όνομα πίνακα/);
  assert.throws(() => load('a5_no_such_table'), /δεν διαβάστηκε το .*a5_no_such_table\.csv/);
});

test('load(): ο ίδιος πίνακας διαβάζεται μία φορά ανά build', () => {
  assert.equal(load('a5_stations'), load('a5_stations'));
});

// ---------- 2. τα πραγματικά CSV του /history ----------

test('a5_stations: same-day spread 1,48 °C μέσο, 4,0 °C max (docs/24 §2.6)', () => {
  const rows = load('a5_stations');
  assert.equal(rows.length, 60); // 5 παράμετροι × 4 σταθμοί × 3 scopes (`24` §2.65)
  // ΤΟ SPREAD ζει στο `report_order`: δεν χρειάζεται ταυτότητα σταθμού, άρα ισχύει και στις 21.
  const t = one(rows, { parameter: 'temp_c', station: 'olth-1', scope_kind: 'report_order' });
  assert.equal(t.num('mean_daily_spread'), 1.476);
  assert.equal(t.num('max_daily_spread'), 4.0);
  assert.equal(t.num('n_campaigns'), 21);
  // ΤΟ FRIEDMAN ζει στο `station_key`: ρωτά για ΘΕΣΕΙΣ. Οι παλιές τιμές (13,725 / p_BH 0,0165)
  // ήταν του `report_order`, δηλαδή της ΣΕΙΡΑΣ ΤΗΣ ΕΚΘΕΣΗΣ — και είναι πια ρητά ΜΗ σημαντικές.
  const tk = one(rows, { parameter: 'temp_c', station: 'S_1_2', scope_kind: 'station_key' });
  assert.equal(tk.num('friedman_chi2'), 4.554);
  assert.equal(tk.num('n_campaigns'), 18);
  assert.equal(tk.bool('friedman_survives_BH_q05'), false);
  const phk = one(rows, { parameter: 'ph', station: 'S_1_2', scope_kind: 'station_key' });
  assert.equal(phk.num('friedman_chi2'), 6.25);
  assert.equal(phk.bool('friedman_survives_BH_q05'), false);
  // 1,48 °C spread έναντι της μέγιστης απόκλισης σταθμού: το spread είναι μεγαλύτερο από τη
  // συστηματική διαφορά. Αθροιστικό μέγεθος — κανένας σταθμός δεν ονομάζεται (§2.6 απαγόρευση).
  const dev = where(rows, { parameter: 'temp_c', scope_kind: 'station_key' })
    .map((r) => Math.abs(r.num('mean_dev_from_daily_mean')));
  assert.ok(Math.max(...dev) < 1.476,
    'η μέγιστη απόκλιση θέσης πρέπει να μένει μικρότερη από το same-day spread (§2.6)');
});

test('a5_trends: MDT των 4 εκτιμήσιμων παραμέτρων (docs/24 §2.8)', () => {
  const rows = load('a5_trends');
  const est = where(rows, { scope: 'campaign_mean' })
    .filter((r) => r.bool('estimable') && r.num('censored_pct') <= 5);
  assert.deepEqual(est.map((r) => r.str('parameter')), ['temp_c', 'ph', 'do_mg_l', 'do_sat_s38']);
  const mdt = est.map((r) => r.num('min_detectable_trend_per_decade'));
  // Από 2026-09-08 κάθε MDT είναι η ΔΙΑΜΕΣΟΣ 9 ανεξάρτητων Monte Carlo (docs/24 §2.8) — γι' αυτό οι
  // τιμές είναι σταθερές στο πρώτο δεκαδικό και όχι στο δεύτερο. Το εύρος των 9 είναι στο ίδιο CSV.
  assert.deepEqual(mdt.map((v) => Number(v.toFixed(2))), [7.25, 0.3, 4.17, 44.84]);
  // Ο έλεγχος που έχει σημασία: η οθόνη τυπώνει ±7,2 και το εύρος MC ΠΕΡΙΕΧΕΙ τη διάμεσο.
  for (const r of est) {
    const [v, lo, hi] = ['min_detectable_trend_per_decade', 'mdt_mc_lo', 'mdt_mc_hi'].map((c) => r.num(c));
    assert.ok(lo <= v && v <= hi, `${r.str('parameter')}: ${v} εκτός [${lo}, ${hi}]`);
    // Το πιο θορυβώδες σήμερα είναι το pH στο 4,05 % — αν αυτό το τεστ σπάσει, κοίτα εκεί πρώτα.
    assert.ok((hi - lo) / v < 0.05, `${r.str('parameter')}: εύρος MC ${(100 * (hi - lo) / v).toFixed(1)} % — πολύ θορυβώδες για να τυπωθεί`);
    assert.equal(r.num('mdt_mc_reps'), 9);
  }
  // Καμία τάση δεν επιβιώνει BH· η μικρότερη είναι το DO με p_perm 0,073 → p_BH 0,293.
  assert.ok(est.every((r) => r.bool('survives_BH_q05') === false));
  const dox = one(rows, { parameter: 'do_mg_l', scope: 'campaign_mean' });
  assert.equal(dox.num('p_perm'), 0.0733);
  assert.equal(dox.num('p_BH'), 0.2932);
});

test('a5_trends: το μαγγάνιο είναι «significant» και ΔΕΝ βγαίνει σε οθόνη (N14)', () => {
  // Η μοναδική γραμμή με significant_005=True. Ο μηχανισμός λογοκρισίας είναι συνάρτηση του ΕΤΟΥΣ,
  // άρα κάθε «τάση» είναι τάση του οργάνου. Το φίλτρο της σελίδας κρατά estimable — όχι significant.
  const mn = one(load('a5_trends'), { parameter: 'mn_ug_l', scope: 'campaign_mean' });
  assert.equal(mn.bool('significant_005'), true);
  assert.equal(mn.bool('estimable'), false);
  assert.ok(mn.num('censored_pct') > 5);
});

test('a5_censored_diagnostics: 12 παράμετροι, 713 λογοκριμένες, 110 χωρίς όριο (docs/24 §2.7)', () => {
  const rows = load('a5_censored_diagnostics');
  assert.equal(rows.length, 12);
  const censored = rows.reduce((a, r) => a + (r.num('n') - r.num('n_detect')), 0);
  const noDL = rows.reduce((a, r) => a + r.num('n_censored_without_DL'), 0);
  // 668 → 713 και 82 → 110 στις 2026-09-07: +39 «<» από τις 40 τιμές μόνο-PDF (P-03), +3 Mn (P-02),
  // +4 Zn − 1 Cu της 03/04/2017 (P-01)· οι 28 νέες χωρίς όριο είναι «Μη ανιχνεύσιμο» των 2014–2015.
  assert.equal(censored, 713);
  assert.equal(noDL, 110);
  // Το αρσενικό: 71,4 % censored, DL 10–100 µg/L, detects 1,0–5,0, 100 % των «<» πάνω από το max detect.
  const as = one(rows, { parameter: 'as_ug_l' });
  assert.equal(as.num('censored_pct'), 71.4);
  assert.equal(as.num('dl_min'), 10);
  assert.equal(as.num('dl_max'), 100);
  assert.equal(as.num('detect_min'), 1);
  assert.equal(as.num('detect_max'), 5);
  assert.equal(as.num('pct_DL_above_max_detect'), 100);
  assert.equal(one(rows, { parameter: 'pb_ug_l' }).num('pct_DL_above_max_detect'), 73.3);
  // TPH: το όριο πάει 50 → 10.000 µg/L, δηλαδή ×200.
  const tph = one(rows, { parameter: 'tph_ug_l' });
  assert.equal(tph.num('dl_min'), 50);
  assert.equal(tph.num('dl_max'), 10000);
  assert.equal(tph.num('dl_ratio'), 200);
  // Οι έξι pooled_estimable (Ba, Cu, Mn, Ni, Zn, TSS) — και καμία τους δεν παίρνει ποτέ τάση.
  const pooled = rows.filter((r) => r.bool('pooled_estimable')).map((r) => r.str('parameter'));
  assert.deepEqual(pooled, ['ba_ug_l', 'cu_ug_l', 'mn_ug_l', 'ni_ug_l', 'zn_ug_l', 'tss_mg_l']);
  // Το νικέλιο: 0 % → 96 % censored με μία αλλαγή μεθόδου, χωρίς ένδειξη ότι άλλαξε το νερό.
  assert.match(one(rows, { parameter: 'ni_ug_l' }).str('detects_by_era'), /20\/20 detects \(0 % cens\).*2\/48 detects \(96 % cens\)/s);
});

test('a5_do_hypotheses: οι δύο αναγνώσεις του κορεσμού (docs/24 §1.2 C2, §2.9)', () => {
  const rows = load('a5_do_hypotheses');
  assert.equal(rows.length, 3); // ψυχρές · θερμές · ο διαχωριστής
  const cold = one(rows, { scope: 'cold Οκτ–Μαρ' });
  // Ανάγνωση 1 (το % βγήκε από πίνακα γλυκού νερού): χειμερινός υπερκορεσμός 126 % σε 9 δειγματοληψίες.
  assert.equal(cold.num('H1_sat_median'), 126.1);
  assert.equal(cold.num('n_campaigns'), 9);
  // Ανάγνωση 2 (τα mg/L είναι ~25 % πάνω): κανένας υπερκορεσμός πάνω από 120 %.
  assert.equal(cold.num('H2_campaigns_over_120'), 0);
  // Ο διαχωριστής δεν διαχωρίζει: το αρχείο δεν λέει ποια ανάγνωση ισχύει.
  const d = one(rows, { scope: 'ΔΙΑΧΩΡΙΣΤΗΣ err_fresh ~ T' });
  assert.match(d.str('note'), /ΔΕΝ ξεχωρίζουν H1 από H2/);
  assert.equal(d.numOrNull('H1_sat_median'), null); // η γραμμή του διαχωριστή δεν έχει κορεσμούς
});

test('a5_do_suspect: 8 γραμμές = 2 δειγματοληψίες × 4 σταθμοί (docs/24 §3.3)', () => {
  const rows = load('a5_do_suspect');
  assert.equal(rows.length, 8);
  assert.deepEqual(
    Array.from(new Set(rows.map((r) => r.str('time')))).sort(),
    ['2018-11-12', '2019-05-21'],
  );
  // 191–225 % του μεγίστου ΑΚΟΜΗ ΚΑΙ αν το νερό ήταν γλυκό.
  const fresh = rows.map((r) => r.num('do_sat_fresh'));
  assert.equal(Math.min(...fresh).toFixed(0), '191');
  assert.equal(Math.max(...fresh).toFixed(0), '225');
  // Διά 2: μέσα στη ζώνη των καθαρών προ-2023 δειγματοληψιών — 8/8 στη μία ανάγνωση, 6/8 στην άλλη.
  assert.equal(rows.filter((r) => r.bool('inside_pre2023_band_s38_after_halving')).length, 8);
  assert.equal(rows.filter((r) => r.bool('inside_pre2023_band_H2_after_halving')).length, 6);
});

test('columns(): η κεφαλίδα όπως γράφτηκε από το analysis script', () => {
  assert.deepEqual(columns('a5_do_hypotheses').slice(0, 3), ['scope', 'n_campaigns', 'n_rows']);
  assert.ok(columns('a5_censored_diagnostics').includes('pct_DL_above_max_detect'));
});

/**
 * ΤΟ ΤΕΣΤ ΣΤΑΘΜΩΝ ΤΡΕΧΕΙ ΣΤΗ ΘΕΣΗ, ΟΧΙ ΣΤΗ ΣΕΙΡΑ ΤΗΣ ΕΚΘΕΣΗΣ (`24` §2.65).
 *
 * ΤΙ ΕΠΙΑΣΕ: το Friedman του `a5_olth_deep.py` έτρεχε σε `station_id` — **σειρά στην έκθεση**,
 * που αλλάζει **πέντε φορές** στα 2014–2016. Το repo το είχε ήδη αποδείξει και είχε διορθώσει
 * τα **trends** (commit 08ed91a)· το Friedman ξέμεινε. Με ίδιο n και ίδιο test, αλλάζοντας μόνο
 * την ετικέτα: temp p 0,0064 → **0,2075**, pH p 0,0035 → **0,1001**. Ο δημοσιευμένος ισχυρισμός
 * «επιβιώνει τη διόρθωση πολλαπλών ελέγχων» ίσχυε για τη **σειρά**, όχι για τη **θέση**.
 */
test('a5_stations: τρία scopes, και το station_key ΔΕΝ δείχνει συστηματική διαφορά (§2.65)', () => {
  const rows = load('a5_stations');
  const scopes = new Set(rows.map((r) => r.str('scope_kind')));
  assert.deepEqual([...scopes].sort(), ['report_order', 'report_order_matched', 'station_key'],
    'λείπει scope — η σύγκριση «σειρά έκθεσης ↔ θέση» δεν μπορεί να γίνει');

  const p = (param: string, scope: string) =>
    where(rows, { parameter: param, scope_kind: scope })[0].num('friedman_p');

  for (const param of ['temp_c', 'ph']) {
    // (α) Το ΑΚΡΙΒΕΣ ΕΥΡΗΜΑ: ίδιο n, αλλάζει μόνο η ετικέτα, και το σήμα εξαφανίζεται.
    const matched = p(param, 'report_order_matched');
    const real = p(param, 'station_key');
    assert.ok(matched < 0.05, `${param}: το report_order_matched ΟΦΕΙΛΕ να είναι σημαντικό (${matched}) — αλλιώς το εύρημα δεν αναπαράγεται`);
    assert.ok(real > 0.05,
      `${param}: το station_key δίνει p=${real} — αν γίνει σημαντικό, η δημόσια πρόταση πρέπει να ξαναγραφτεί`);
    // (β) Και το n πρέπει να είναι ΤΟ ΙΔΙΟ, αλλιώς η σύγκριση δεν απομονώνει την ταυτότητα.
    const n = (scope: string) => where(rows, { parameter: param, scope_kind: scope })[0].num('n_campaigns');
    assert.equal(n('station_key'), n('report_order_matched'),
      `${param}: τα δύο scopes έχουν διαφορετικό n — η διαφορά δεν είναι μόνο η ταυτότητα`);
  }

  // (γ) Η BH τρέχει ΑΝΑ SCOPE: τρία scopes = τρία ερωτήματα, όχι μία οικογένεια.
  const fams = new Set(rows.map((r) => r.str('BH_family')));
  assert.equal(fams.size, 3, `περίμενα τρεις οικογένειες BH, βρήκα ${fams.size}: ${[...fams]}`);
});

test('dist/: η δημόσια σελίδα ΔΕΝ ισχυρίζεται πια συστηματική διαφορά θέσης (§2.65)', () => {
  const hist = distPages().find((x) => x.page === '/history');
  assert.ok(hist, 'δεν βρέθηκε το /history στο dist/');
  const html = readFileSync(hist!.file, 'utf8');
  const i = html.indexOf('Είναι συστηματική η διαφορά');
  assert.ok(i > 0, 'δεν βρέθηκε η παράγραφος');
  const section = html.slice(i, i + 2500).replace(/<[^>]+>/g, '');
  assert.doesNotMatch(section, /επιβιώνει τη διόρθωση πολλαπλών ελέγχων(?!»)/,
    'η σελίδα ισχυρίζεται ξανά ότι η διαφορά θέσης επιβιώνει FDR');
  assert.match(section, /καμία συστηματική\s+διαφορά|Όχι —/,
    'η σελίδα δεν δίνει την απάντηση «όχι»');
  assert.match(section, /σειρά στην έκθεση, όχι ταυτότητα/,
    'η σελίδα δεν εξηγεί ΓΙΑΤΙ άλλαξε το συμπέρασμα');
});
