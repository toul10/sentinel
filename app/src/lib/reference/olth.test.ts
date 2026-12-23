/**
 * Έλεγχος του reader ΟΛΘ πάνω στο ΠΡΑΓΜΑΤΙΚΟ data/curated/observations.csv.
 * Οι αριθμοί είναι αυτοί του docs/70 §8 (1.344 γραμμές, 21 δειγματοληψίες, 4 σταθμοί, 16 suspect).
 * Αν αλλάξει το CSV (νέα έκθεση ΟΛΘ), αλλάζουν ΚΑΙ εδώ ΚΑΙ στα docs — μαζί, όχι με το χέρι.
 *
 * 2026-09-07: οι αριθμοί μετακινήθηκαν από τα PDF των εκθέσεων (tools/analysis/FINDINGS_pdf.md):
 * η δειγματοληψία 29/10/2015 ανακτήθηκε (το xlsx είναι κενό στην πηγή), 4 τιμές TSS και 12 pH
 * σταμάτησαν να χάνονται σιωπηλά, και 3 ημερομηνίες διορθώθηκαν από την έκθεση αντί για το όνομα
 * αρχείου — η 2018-12-11 είναι στην πραγματικότητα **2018-11-12**, δηλαδή άλλη εποχή.
 * 2026-09-07 (audit «pipeline» P-01…P-04): 1.304 → 1.344 — 40 τιμές που η έκθεση δίνει και το xlsx
 * παρέλειψε, 3 «<» Mn που το xlsx έχασε, 8 διορθώσεις μεταγραφής της σαρωμένης 03/04/2017 (Zn ×4,
 * Cu, Cd ×2, TPH) και οι 4 σταθμοί της με ταυτότητα από οπτική ανάγνωση (`visual_readback`).
 *
 * Τρέξιμο (από app/):  node --test src/lib/reference/*.test.ts
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  rows, campaigns, stations, parameters, values, unitOf, methodsOf, stationLabels,
  monthOf, dayOf, summary, parseCsvLine,
  stationSites, unkeyedGroups, coverage, distanceM, DM_STEP_M,
} from './olth.ts';

test('parseCsvLine: κόμμα μέσα σε εισαγωγικά δεν σπάει το πεδίο', () => {
  assert.deepEqual(parseCsvLine('a,"b, c",,"x ""y"" z"'), ['a', 'b, c', '', 'x "y" z']);
  assert.deepEqual(parseCsvLine('olth,,'), ['olth', '', '']);
});

test('1.344 γραμμές ΟΛΘ, 21 δειγματοληψίες, 4 σταθμοί', () => {
  assert.equal(rows.length, 1344);
  assert.equal(campaigns.length, 21);
  assert.deepEqual(stations, ['olth-1', 'olth-2', 'olth-3', 'olth-4']);
  assert.equal(campaigns[0], '2014-06-25');
  assert.equal(campaigns[campaigns.length - 1], '2024-07-08');
  assert.equal(parameters.length, 16);
  assert.equal(summary.rows, 1344);
  assert.equal(summary.campaigns, 21);
  assert.equal(summary.licence, 'CC BY-SA 4.0');
  assert.deepEqual(summary.retrievedAt, ['2026-09-04']);
});

test('16 γραμμές suspect — οι δύο δειγματοληψίες με αδύνατο DO (docs/80 §4.1)', () => {
  const suspect = rows.filter((r) => r.qc === 'suspect');
  assert.equal(suspect.length, 16);
  assert.equal(summary.suspect, 16);
  // 2018-11-12, ΟΧΙ 2018-12-11: η ημερομηνία έρχεται πλέον από την έκθεση, όχι από το όνομα
  // αρχείου (tools/analysis/FINDINGS_pdf.md §7 P-C). Αλλάζει εποχή — Νοέμβριος, όχι Δεκέμβριος.
  assert.deepEqual(Array.from(new Set(suspect.map((r) => r.time))).sort(), ['2018-11-12', '2019-05-21']);
  assert.deepEqual(Array.from(new Set(suspect.map((r) => r.parameter))).sort(), ['do_mg_l', 'do_pct']);
  // Σημαίνονται, δεν σβήνονται: η τιμή υπάρχει.
  assert.ok(suspect.every((r) => r.value !== null && r.value > 15));
});

test('censored γραμμές: value null, ποτέ αριθμός (docs/80 Α4)', () => {
  const cens = rows.filter((r) => r.censor !== '');
  assert.ok(cens.length > 0);
  assert.ok(cens.every((r) => r.value === null));
  assert.ok(cens.every((r) => r.censor === '<'));
  assert.equal(summary.censored, cens.length);
  // Και αντίστροφα: ό,τι δεν είναι censored έχει αριθμό.
  assert.ok(rows.filter((r) => r.censor === '').every((r) => typeof r.value === 'number'));
});

test('values(): θερμοκρασία, DO, pH όπως στο docs/70 §8', () => {
  const t = values('temp_c');
  assert.equal(t.length, 84);   // 80 + 4 από την ανακτημένη 29/10/2015
  const tv = t.map((x) => x.value as number);
  assert.equal(Math.min(...tv), 9.7);
  assert.equal(Math.max(...tv), 27.6);
  assert.ok(t.every((x) => x.qc === 'ok'));
  assert.equal(unitOf('temp_c'), '°C');

  const d = values('do_mg_l');
  assert.equal(d.length, 84);   // 80 + 4 από την ανακτημένη 29/10/2015
  assert.equal(d.filter((x) => x.qc === 'suspect').length, 8);
  assert.equal(unitOf('do_mg_l'), 'mg/L');

  const p = values('ph');
  // 68 → 84: +4 από την ανακτημένη 29/10/2015 και +12 που σταματούν να χάνονται σιωπηλά —
  // ήταν γραμμένες ως «8.14 (18.2 °C)» και το regex τιμής τις απέρριπτε (FINDINGS_pdf §7 P-B).
  // Η θερμοκρασία μέτρησης κρατιέται πλέον στο measured_at_temp_c: είναι τεκμήριο για το DA-4.
  assert.equal(p.length, 84);
  assert.ok(p.every((x) => x.qc === 'ok' && x.value !== null));
  assert.equal(p.filter((x) => (x.value as number) > 8.5 || (x.value as number) < 7.6).length, 4);
  assert.deepEqual(methodsOf('ph', '2024-07-08'), ['APHA 4500-H⁺ B']);
  // Ταξινόμηση: χρόνος, μετά σταθμός.
  assert.equal(p[0].time, '2014-06-25');
  assert.equal(p[0].station_id, 'olth-1');
});

test('ονομασίες σταθμών: μόνο όπου τις δίνει η έκθεση, χωρίς «διόρθωση»', () => {
  const labels = stationLabels();
  assert.deepEqual(Object.keys(labels), ['olth-1', 'olth-2', 'olth-3', 'olth-4']);
  // Ο olth-2 έχει δύο διαφορετικές ονομασίες σε δύο εκθέσεις — αυτό ΠΡΕΠΕΙ να φαίνεται.
  assert.equal(labels['olth-2'].length, 2);
  assert.ok(labels['olth-1'].every((l) => l.campaigns.length >= 1));
});

test('monthOf / dayOf διαβάζουν το string, όχι Date', () => {
  assert.equal(monthOf('2014-06-25'), 6);
  assert.equal(dayOf('2014-06-25'), 25);
  assert.equal(monthOf('2024-07-08'), 7);
  assert.equal(dayOf('2024-07-08'), 8);
});

test('station_key: ταυτότητα σταθμού, ποτέ εικασία (FINDINGS_pdf §1)', () => {
  // Το station_id (olth-1…4) είναι η ΣΕΙΡΑ στην έκθεση και η διάταξη αλλάζει 5 φορές στα
  // 2014–2016 — δεν είναι ταυτότητα. Ταυτότητα είναι το station_key.
  const withKey = rows.filter((r) => r.station_key);
  assert.ok(withKey.length > 0, 'το station_key πρέπει να υπάρχει στο CSV');
  const keys = Array.from(new Set(withKey.map((r) => r.station_key))).sort();
  assert.deepEqual(keys, ['S_1_2', 'S_5_6', 'S_BREAK', 'S_KRIP']);
  // Όπου η ταύτιση δεν ήταν μοναδική, το πεδίο μένει ΚΕΝΟ — καμία εικασία δεν περνά ως γεγονός.
  const noKey = rows.filter((r) => !r.station_key);
  assert.ok(
    noKey.every((r) => {
      const src = r.station_key_source as string;
      return src === 'unmatched' || src === 'report_gives_no_location';
    }),
    'κάθε κενό station_key πρέπει να δηλώνει ΓΙΑΤΙ είναι κενό',
  );
});

test('καμία απορριμμένη συντεταγμένη στις lat/lon (FINDINGS_pdf §2)', () => {
  // Ο S_KRIP των 2014–2016 τυπώνεται σε τρίτη θέση, 1.781 m από τη modal και 1.125 m έξω από το
  // πλέγμα των άλλων σταθμών της ίδιας σελίδας. Μένει στις lat_refuted/lon_refuted ΜΟΝΟ.
  const withCoords = rows.filter((r) => r.lat);
  assert.ok(withCoords.length > 0);
  assert.ok(
    withCoords.every((r) => r.coord_status !== 'refuted_outlier'),
    'καμία γραμμή με coord_status=refuted_outlier δεν επιτρέπεται να έχει lat/lon',
  );
});

// ---------------------------------------------------------------------------
// Ο ΟΡΟΣ του docs/24 §2.6 (2026-09-07), ως tests. Κάθε ένα από τα παρακάτω σπάει αν κάποτε
// γλιστρήσει στην per-station όψη refuted συντεταγμένη ή το station_id αντί για το station_key.
// ---------------------------------------------------------------------------

test('distanceM: haversine — γνωστές αποστάσεις του DA-2', () => {
  // Ο S_KRIP δεν κλείνει σε σημείο: 281 m ανάμεσα στις δύο εύλογες γραφές (docs/80 DA-2 β).
  const d = distanceM({ lat: 40.633611, lon: 22.923889 }, { lat: 40.635, lon: 22.926667 });
  assert.equal(Math.round(d), 281);
  // Ίδιο σημείο ⇒ 0· συμμετρία.
  assert.equal(distanceM({ lat: 40.6, lon: 22.9 }, { lat: 40.6, lon: 22.9 }), 0);
  const a = { lat: 40.616, lon: 22.936 }, b = { lat: 40.479168, lon: 22.791666 };
  assert.equal(Math.round(distanceM(a, b)), Math.round(distanceM(b, a)));
});

test('stationSites(): ΤΑΥΤΟΤΗΤΑ (station_key), ποτέ σειρά (station_id)', () => {
  const sites = stationSites();
  assert.deepEqual(sites.map((x) => x.key), ['S_1_2', 'S_5_6', 'S_BREAK', 'S_KRIP']);
  // Ο ΦΡΟΥΡΟΣ: κανένα αναγνωριστικό της per-station όψης δεν επιτρέπεται να είναι «olth-N».
  for (const x of sites) {
    assert.ok(!/^olth-\d+$/.test(x.key), `το ${x.key} είναι station_id, όχι station_key`);
  }
  // Και ο τύπος δεν κουβαλά καν το πεδίο — ώστε να μη μπορεί να διαρρεύσει σε template.
  for (const x of sites) {
    assert.ok(!Object.prototype.hasOwnProperty.call(x, 'station_id'),
      'το StationSite δεν επιτρέπεται να αποκτήσει πεδίο station_id');
    assert.ok(!Object.keys(x).some((k) => k.toLowerCase().includes('station_id')));
  }
  // Οι τέσσερις έχουν ΤΑ ΙΔΙΑ πλήθη: κάθε έκθεση δειγματοληπτεί και τους τέσσερις την ίδια ημέρα.
  // 288 = 263 + 16 (03/04/2017, οπτική ανάγνωση) + 6 (2014-11-26 μόνο-PDF) + 3 (2015-05-21 μόνο-PDF).
  for (const x of sites) {
    assert.equal(x.rows, 288);
    assert.equal(x.campaigns, 18);
    assert.equal(x.first, '2014-06-25');
    assert.equal(x.last, '2022-11-01');
  }
});

test('stationSites(): καμία refuted συντεταγμένη φτάνει στην οθόνη', () => {
  const sites = stationSites();
  for (const x of sites) {
    assert.notEqual(x.coordStatus, 'refuted_outlier');
    assert.ok(Number.isFinite(x.lat) && Number.isFinite(x.lon), `${x.key}: κενή συντεταγμένη σε per-station όψη`);
    // Ούτε ως «εναλλακτική»: η refuted δεν είναι δεύτερη γνώμη, είναι ανασκευασμένη.
    assert.notEqual(x.alt?.coordStatus, 'refuted_outlier');
  }
  // Ο S_KRIP των 2014–2016 έχει 4 δειγματοληψίες με refuted θέση: μετριούνται, δεν σχεδιάζονται.
  const krip = sites.find((x) => x.key === 'S_KRIP')!;
  assert.equal(krip.refutedCampaigns, 4);
  assert.ok(distanceM(krip, { lat: 40.63, lon: 22.903333 }) > 1700, 'η refuted θέση απέχει ~1.781 m — γι᾿ αυτό έπεσε');
  for (const x of sites.filter((y) => y.key !== 'S_KRIP')) assert.equal(x.refutedCampaigns, 0);
});

test('stationSites(): η modal επιλογή δίνει ΑΚΡΙΒΩΣ τις τιμές του docs/80 DA-2', () => {
  const by = Object.fromEntries(stationSites().map((x) => [x.key, x]));
  assert.deepEqual(
    Object.fromEntries(Object.entries(by).map(([k, v]) => [k, [v.lat, v.lon]])),
    {
      S_1_2: [40.633417, 22.932222],
      S_5_6: [40.633361, 22.916667],
      S_BREAK: [40.628333, 22.9275],
      S_KRIP: [40.633611, 22.923889],
    },
  );
  // Η επιλεγμένη είναι η modal: 12 από τις 18 δειγματοληψίες, το DMS template — οι 11 εκθέσεις με
  // text layer 2017-11 → 2022-11 και η σαρωμένη 03/04/2017, που τυπώνει το ίδιο template (διαβάστηκε
  // με το μάτι, tools/import/olth_visual_readback.csv).
  for (const x of Object.values(by)) {
    assert.equal(x.coordCampaigns, 12);
    assert.equal(x.coordStatus, 'dms_template_repeat');
  }
  // ΜΟΝΟ ο S_KRIP έχει δύο γραφές πάνω από το βήμα της κωδικοποίησης· οι άλλοι τρεις κλειδώνουν
  // σε ±70 m (docs/70 §7). Το «και οι δύο εύλογες» είναι κρίση του DA-2, δεν ελέγχεται εδώ.
  assert.equal(by.S_KRIP.exceedsEncodingStep, true);
  assert.equal(Math.round(by.S_KRIP.alt!.distanceM), 281);
  // Οι άλλοι τρεις: οι δύο κωδικοποιήσεις του αρχείου συμφωνούν σε ±70 m — μία τάξη μεγέθους
  // μικρότερο από τα 281 m του S_KRIP. Τα ακέραια μέτρα κλειδώνονται, όχι μόνο το κατώφλι.
  assert.deepEqual(
    Object.fromEntries(['S_1_2', 'S_5_6', 'S_BREAK'].map((k) => [k, Math.round(by[k].alt!.distanceM)])),
    { S_1_2: 48, S_5_6: 3, S_BREAK: 70 },
  );
  for (const k of ['S_1_2', 'S_5_6', 'S_BREAK']) {
    assert.equal(by[k].exceedsEncodingStep, false, `${k}: οι δύο γραφές είναι μέσα σε ένα βήμα DM — μία θέση`);
    assert.ok(Math.round(by[k].alt!.distanceM) <= 70, `${k}: οι δύο κωδικοποιήσεις μέσα σε ±70 m`);
    assert.ok(by[k].alt!.distanceM < by.S_KRIP.alt!.distanceM / 3);
  }
  // Το κατώφλι δεν είναι αυθαίρετο: είναι το βήμα 0,1΄ της κωδικοποίησης DM των εκθέσεων.
  assert.equal(Math.round(DM_STEP_M), 185);
  assert.ok(by.S_KRIP.alt!.distanceM > DM_STEP_M);
  for (const k of ['S_1_2', 'S_5_6', 'S_BREAK']) assert.ok(by[k].alt!.distanceM < DM_STEP_M);
});

test('unkeyedGroups(): 192 γραμμές έξω από τον χάρτη, με δηλωμένη αιτία', () => {
  const g = unkeyedGroups();
  // Από 2026-09-07 καμία «unmatched»: η 03/04/2017 ταυτίστηκε με οπτική ανάγνωση της σάρωσης
  // (P-04). Μένουν μόνο οι εκθέσεις 2023–2024 που δεν γράφουν θέση — 192 = 188 + 4 Ba της
  // 06/06/2023 που η έκθεση δίνει και το xlsx παρέλειψε (P-03).
  assert.deepEqual(g.map((x) => x.reason), ['report_gives_no_location']);
  const byReason = Object.fromEntries(g.map((x) => [x.reason, x]));
  assert.equal(byReason.report_gives_no_location.rows, 192);
  assert.deepEqual(byReason.report_gives_no_location.campaigns, ['2023-06-06', '2023-12-01', '2024-07-08']);
  assert.equal(rows.filter((r) => r.station_key_source === 'visual_readback').length, 64);
  assert.deepEqual(Array.from(new Set(rows.filter((r) => r.station_key_source === 'visual_readback').map((r) => r.time))), ['2017-04-03']);
  assert.equal(coverage.unkeyedRows, 192);
  assert.equal(coverage.keyedRows, 1152);
  assert.equal(coverage.keyedRows + coverage.unkeyedRows, summary.rows);
  assert.equal(coverage.keyedCampaigns, 18);
  assert.equal(coverage.unkeyedCampaigns, 3);
  assert.equal(coverage.keyedCampaigns + coverage.unkeyedCampaigns, campaigns.length);
});
