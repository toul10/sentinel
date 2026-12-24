/**
 * ΜΗΤΡΩΟ ΣΗΜΑΣΙΟΛΟΓΙΚΩΝ ΙΣΧΥΡΙΣΜΩΝ (owner 2026-09-13 production closure · docs/24 §2.106).
 *
 * ΤΟ ΠΡΟΒΛΗΜΑ ΠΟΥ ΛΥΝΕΙ. Ο γενικός φύλακας (`check_numbers.mjs`) ταιριάζει **τιμές**, όχι νόημα:
 * ένα «8 ζώνες» περνά αν ΚΑΠΟΙΟ 8 υπάρχει στο §2, και ως 2026-09-13 ένα «1» περνούσε από ένα «0,840»
 * (ταίριασμα στην πιο χοντρή ακρίβεια). Εδώ κάθε βασικός δημόσιος αριθμός έχει:
 *
 *   id        το όνομα του ισχυρισμού· η σελίδα σημαδεύει την τιμή με `data-claim="id"` (μόνο attribute)
 *   pages     { σελίδα: locate }. `locate` = RegExp με ομάδα (?<n>…) — προαιρετικά (?<label>…) — όταν
 *             το σημαδεμένο στοιχείο έχει κι άλλους αριθμούς· `null` = ολόκληρο το κείμενο είναι η τιμή.
 *             Σημαία `g` = κάθε εμφάνιση ελέγχεται.
 *   expected  (label?) → αριθμός | [lo, hi] | { value, label } | null — ΥΠΟΛΟΓΙΖΕΤΑΙ ΤΩΡΑ από το
 *             παραγόμενο αρχείο. ΚΑΝΕΝΑ literal τιμής σε αυτό το αρχείο. `null` = η πηγή δεν έχει τιμή
 *             και η οθόνη ΔΕΝ πρέπει να δείχνει αριθμό.
 *   unit      μονάδα όπως τη διαβάζει ο άνθρωπος ('' για αδιάστατο ή πλήθος)
 *   rule      { decimals } | { sig } | { tolerance } — βλ. `numparse.mjs`
 *   docs24    η γραμμή του docs/24 §2 που ορίζει τον αριθμό
 *   source    αρχείο → κανόνας, σε μία γραμμή
 *
 * ΤΙ ΔΕΝ ΕΙΝΑΙ ΕΔΩ ΚΑΙ ΓΙΑΤΙ: βλ. `NOT_RENDERED` στο τέλος — αριθμοί που ζητήθηκαν αλλά δεν
 * τυπώνονται σε καμία σελίδα· δεν επινοείται ισχυρισμός για αριθμό που δεν υπάρχει.
 */
import { csv, json, one, num, s9, mergeSweep } from './readers.mjs';

// ── αναγνώστες ανά αρχείο ────────────────────────────────────────────────────
const ZONES = 'data/derived/zone_status.json';
const CLOSURES = 'data/curated/shellfish_closures.csv';
const INVENTORY = 'analysis/hab/03_event_inventory.csv';
const ZDM = 'data/curated/zdm_zone_distance.csv';
const CATALOG = 'app/public/data/catalog.json';
const AIR = 'data/curated/air_pm_measurements.csv';
const EKBY = 'data/curated/ekby_measurements.csv';
const P = (f) => `data/derived/patterns/${f}`;

const zones = () => {
  const z = json(ZONES).zones;
  if (!z || typeof z !== 'object' || Object.keys(z).length === 0) throw new Error(`${ZONES}: κανένα zones`);
  return Object.values(z);
};
const toxic = () => {
  const rows = csv(INVENTORY).filter((r) => r.target_class === 'toxic_phytoplankton');
  if (!rows.length) throw new Error(`${INVENTORY}: κανένα toxic_phytoplankton`);
  return rows;
};
const datasets = () => {
  const d = json(CATALOG).datasets;
  if (!Array.isArray(d) || d.length === 0) throw new Error(`${CATALOG}: κανένα dataset`);
  return d;
};
const sumField = (rows, f) => rows.reduce((a, r) => {
  const v = r[f] ?? 0;
  if (!Number.isFinite(v)) throw new Error(`${CATALOG}: ${f} μη αριθμός`);
  return a + v;
}, 0);
const fieldRow = () => one(csv(P('a7_field_dependence.csv')),
  (r) => r.var === 'thetao' && r.quantity.includes('ετήσιος'), 'a7_field_dependence.csv thetao/ετήσιος');
const acf = (v, lag) => num(one(csv(P('a4_acf.csv')),
  (r) => r.var === v && r.cell === 'inner_nearest' && r.baseline === 'harm', `a4_acf.csv ${v}`), `acf_${lag}`, `a4_acf.csv ${v}`);
const a5station = (parameter, col) => {
  const vals = [...new Set(csv(P('a5_stations.csv'))
    .filter((r) => r.parameter === parameter && r.scope_kind === 'station_key')
    .map((r) => num(r, col, `a5_stations.csv ${parameter}`)))];
  if (vals.length !== 1) throw new Error(`a5_stations.csv: «${col}» της «${parameter}» έχει ${vals.length} τιμές στο station_key`);
  return vals[0];
};
const climBand = (v, k) => {
  const avg = json('data/derived/climatology.json').vars?.[v]?.avg;
  if (!Array.isArray(avg) || avg.length !== 12) throw new Error(`climatology.json: λείπουν 12 μήνες «${v}»`);
  return [Math.min(...avg) * k, Math.max(...avg) * k];
};
/** O₂ mmol/m³ → mg/L: 32 g/mol ÷ 1000 (docs/24 §2.106· `climatology.ts` O2_MMOL_M3_TO_MG_L). Φυσική σταθερά, όχι μετρική. */
const O2_MG_PER_MMOL = 32 / 1000;
const MONTH_ACC = ['Ιανουάριο', 'Φεβρουάριο', 'Μάρτιο', 'Απρίλιο', 'Μάιο', 'Ιούνιο',
  'Ιούλιο', 'Αύγουστο', 'Σεπτέμβριο', 'Οκτώβριο', 'Νοέμβριο', 'Δεκέμβριο'];
const seasonal = () => one(csv(P('a1_seasonal_summary.csv')),
  (r) => r.var === 'thetao' && r.cell === 'inner_nearest', 'a1_seasonal_summary.csv thetao/inner_nearest');

const COUNT = { decimals: 0 };
const D = (d) => ({ decimals: d });

export const CLAIMS = [
  // ── ΧΡΩΜΑ ΝΕΡΟΥ 100 m (live-data Phase 5) ────────────────────────────────────
  {
    id: 'hr-oc-coverage', unit: '%', rule: COUNT, docs24: '2.109',
    source: 'data/derived/hr_ocean_colour_latest.json → _meta.image.valid_fraction × 100, ακέραιο',
    pages: { '/map': null, '/status': null },
    expected: () => {
      const im = json('data/derived/hr_ocean_colour_latest.json')._meta?.image;
      return im ? Math.round(im.valid_fraction * 100) : null;
    },
  },
  // ── ΕΙΚΟΝΑ SENTINEL-2 ───────────────────────────────────────────────────────
  {
    // 2026-12-23 (D-63): αλλάζει με κάθε νέα λήψη. Ως τότε περνούσε μόνο επειδή κάποιος άλλος αριθμός του §2 τύχαινε να είναι ίδιος.
    id: 's2-cloud-in-box', unit: '%', rule: D(2), docs24: '2.117',
    source: 'data/derived/sentinel2_latest.json → _meta.scl_in_box.cloud_shadow_cirrus_pct_of_valid',
    pages: { '/status': /^(?<n>\d+,\d+) %/u },
    expected: () => json('data/derived/sentinel2_latest.json')._meta?.scl_in_box?.cloud_shadow_cirrus_pct_of_valid ?? null,
  },
  // ── ΦΟΡΤΙΣΗ EFAS ΤΟΥ ΑΞΙΟΥ (live-data Phase 7) ──────────────────────────────
  {
    id: 'efas-trunk-given-mouth', unit: '%', rule: COUNT, docs24: '2.110',
    source: 'data/derived/efas_forcing_latest.json → _meta.baseline.transfer.trunk_given_mouth × 100, ακέραιο',
    pages: { '/status': null },
    expected: () => {
      const b = json('data/derived/efas_forcing_latest.json')._meta?.baseline;
      return b ? Math.round(b.transfer.trunk_given_mouth * 100) : null;
    },
  },
  // ── ΕΠΙΣΗΜΟ ΚΑΘΕΣΤΩΣ ────────────────────────────────────────────────────────
  {
    id: 'zones-total', unit: 'ζώνες', rule: COUNT, docs24: '2.97',
    source: `${ZONES} → πλήθος κλειδιών του zones`,
    pages: { '/sea': /σε (?<n>\d+) ζώνες/u, '/map': /από τις (?<n>\d+)/u },
    expected: () => zones().length,
  },
  {
    id: 'zones-restricted', unit: 'περιορισμοί', rule: COUNT, docs24: '2.97',
    source: `${ZONES} → ζώνες με status = RESTRICTED`,
    pages: { '/sea': null },
    expected: () => zones().filter((z) => z.status === 'RESTRICTED').length,
  },
  // ── ΕΠΕΙΣΟΔΙΑ ΤΟΞΙΚΟΥ ΦΥΤΟΠΛΑΓΚΤΟΥ ─────────────────────────────────────────────
  {
    id: 'toxic-decisions', unit: 'αποφάσεις', rule: COUNT, docs24: '2.96',
    source: `${CLOSURES} → reason_class = toxic_phytoplankton ΚΑΙ act_type = λήψη`,
    pages: { '/data': null },
    expected: () => csv(CLOSURES).filter((r) => r.reason_class === 'toxic_phytoplankton' && r.act_type === 'λήψη').length,
  },
  {
    id: 'toxic-episodes', unit: 'επεισόδια', rule: COUNT, docs24: '2.96',
    source: `${INVENTORY} → γραμμές target_class = toxic_phytoplankton`,
    pages: { '/sea': null, '/data': null, '/method': null, '/map': /από τα (?<n>\d+)/u },
    expected: () => toxic().length,
  },
  {
    id: 'episodes-with-cells', unit: 'επεισόδια', rule: COUNT, docs24: '2.97',
    source: `${INVENTORY} → toxic με μη κενό max_cells_l`,
    pages: { '/data': /από τις (?<n>\d+)/u, '/method': null },
    expected: () => toxic().filter((r) => r.max_cells_l.trim() !== '').length,
  },
  {
    id: 'merge-sweep-range', unit: 'επεισόδια', rule: COUNT, docs24: '2.96',
    source: 'tools/hab/consolidate_events.py --sweep → min/max της στήλης «ΚΟΛΠΟΣ» (διακολπικά)',
    pages: { '/data': null },
    expected: () => { const s = mergeSweep(); return [s.gulfMin, s.gulfMax]; },
  },
  {
    // Η απόσταση κάθε ζώνης από το σημείο αναφοράς, με το όνομά της.
    id: 'zone-km', unit: 'km', rule: D(1), docs24: '2.94',
    source: `${ZDM} → km_min της ζώνης με το όνομα της ετικέτας· κενό ⇒ καμία τιμή στην οθόνη`,
    pages: { '/map': null },
    expected: (label) => {
      if (!label) throw new Error('zone-km χωρίς ετικέτα ζώνης');
      const r = one(csv(ZDM), (x) => x.zone === label, `${ZDM} ζώνη «${label}»`);
      return r.km_min === '' ? null : num(r, 'km_min', ZDM);
    },
  },
  // ── ΚΑΤΑΛΟΓΟΣ ΔΕΔΟΜΕΝΩΝ ───────────────────────────────────────────────────────
  {
    id: 'data-series', unit: 'σειρές', rule: COUNT, docs24: '2.93',
    source: `${CATALOG} → πλήθος datasets`,
    pages: { '/data': /(?<n>\d+) σειρές/u },
    expected: () => datasets().length,
  },
  {
    id: 'data-values', unit: 'τιμές', rule: COUNT, docs24: '2.93',
    source: `${CATALOG} → Σ n`,
    pages: { '/data': /(?<n>[\d.]+) τιμές/u },
    expected: () => sumField(datasets(), 'n'),
  },
  {
    id: 'censored', unit: 'δειγματοληψίες', rule: COUNT, docs24: '2.93',
    source: `${CATALOG} → Σ censored («Μη ανιχνεύσιμο»)`,
    pages: { '/data': /από τις (?<n>\d+) δεν έχουν/u },
    expected: () => sumField(datasets(), 'censored'),
  },
  {
    id: 'censored-no-limit', unit: 'δειγματοληψίες', rule: COUNT, docs24: '2.93',
    source: `${CATALOG} → Σ censored_no_limit`,
    pages: { '/data': /οι (?<n>\d+) από τις \d+/u },
    expected: () => sumField(datasets(), 'censored_no_limit'),
  },
  // ── ΕΚΒΥ ──────────────────────────────────────────────────────────────────────
  {
    id: 'ekby-chl-measurements', unit: 'μετρήσεις', rule: COUNT, docs24: '2.22',
    source: `${P('s9_summary.csv')} → chl_n`,
    pages: { '/sea': null, '/method': /(?<n>\d+) μετρήσεις του ΕΚΒΥ/u, '/weather': /(?<n>\d+) μετρήσεις του ΕΚΒΥ/u },
    expected: () => s9('chl_n'),
  },
  {
    id: 'ekby-bottom-profiles', unit: 'προφίλ', rule: COUNT, docs24: '2.22',
    source: `${P('s9_summary.csv')} → n_bottom_profiles`,
    pages: { '/method': /στα (?<n>\d+)$/u, '/sea': null },
    expected: () => s9('n_bottom_profiles'),
  },
  {
    id: 'ekby-hypoxic-profiles', unit: 'προφίλ', rule: COUNT, docs24: '2.22',
    source: `${P('s9_summary.csv')} → n_hypoxic_profiles`,
    pages: { '/method': /^(?<n>\d+) στα/u, '/sea': null },
    expected: () => s9('n_hypoxic_profiles'),
  },
  {
    id: 'ekby-bottom-o2-min', unit: 'mg/L', rule: D(2), docs24: '2.22',
    source: `${P('s9_summary.csv')} → bottom_do_min_mgl`,
    pages: { '/method': /^(?<n>\d+,\d+) mg\/L/u, '/sea': /^(?<n>\d+,\d+) mg\/L$/u },
    expected: () => s9('bottom_do_min_mgl'),
  },
  {
    id: 'ekby-station-km-range', unit: 'km', rule: D(2), docs24: '2.22',
    source: `${P('s9_summary.csv')} → nearest_station_km – farthest_station_km`,
    pages: { '/sea': /^(?<n>\d+,\d+ (?:–|ως) \d+,\d+) km/u },
    expected: () => [s9('nearest_station_km'), s9('farthest_station_km')],
  },
  {
    id: 'chl-range', unit: 'µg/L', rule: D(2), docs24: '2.22',
    source: `${P('s9_summary.csv')} → chl_min_ug_l – chl_max_ug_l`,
    pages: { '/sea': /^(?<n>\d+,\d+ – \d+,\d+) [µμ]g\/L/u },
    expected: () => [s9('chl_min_ug_l'), s9('chl_max_ug_l')],
  },
  {
    id: 'chl-median', unit: 'µg/L', rule: D(2), docs24: '2.22',
    source: `${P('s9_summary.csv')} → chl_median_ug_l`,
    pages: { '/sea': /διάμεσος (?<n>\d+,\d+)/u },
    expected: () => s9('chl_median_ug_l'),
  },
  {
    id: 'chl-surface-median', unit: 'µg/L', rule: D(2), docs24: '2.22',
    source: `${P('s9_summary.csv')} → chl_surface_median_ug_l`,
    pages: { '/sea': /επιφάνεια (?<n>\d+,\d+)/u },
    expected: () => s9('chl_surface_median_ug_l'),
  },
  {
    id: 'chl-bottom-median', unit: 'µg/L', rule: D(2), docs24: '2.22',
    source: `${P('s9_summary.csv')} → chl_bottom_median_ug_l`,
    pages: { '/sea': /πυθμένα (?<n>\d+,\d+)/u },
    expected: () => s9('chl_bottom_median_ug_l'),
  },
  // ── ΜΟΝΤΕΛΟ: ΤΑΣΗ, ΚΥΚΛΟΣ, ΑΝΕΞΑΡΤΗΣΙΑ ΚΕΛΙΩΝ ────────────────────────────────
  {
    id: 'field-r-min', unit: '', rule: D(3), docs24: '2.5',
    source: `${P('a7_field_dependence.csv')} thetao/ετήσιος μέσος → r_min`,
    pages: { '/climate': /ελάχιστο (?<n>\d+,\d+)/u, '/method': /χειρότερη περίπτωση (?<n>\d+,\d+)/u },
    expected: () => num(fieldRow(), 'r_min', 'a7_field_dependence.csv'),
  },
  {
    id: 'field-r-mean-detrended', unit: '', rule: D(3), docs24: '2.5',
    source: `${P('a7_field_dependence.csv')} thetao/ετήσιος μέσος → r_mean_detrended`,
    pages: { '/method': /r πέφτει σε (?<n>\d+,\d+)/u },
    expected: () => num(fieldRow(), 'r_mean_detrended', 'a7_field_dependence.csv'),
  },
  {
    id: 'annual-mean-first', unit: '°C', rule: D(1), docs24: '2.5',
    source: `${P('a7_annual_means.csv')} thetao/r04c07/ANN, complete = True → mean του πρώτου έτους (και το έτος)`,
    pages: { '/climate': /από (?<n>\d+,\d+) °C το (?<label>\d{4})/u },
    expected: () => {
      const rows = csv(P('a7_annual_means.csv')).filter((r) => r.var === 'thetao' && r.cell_id === 'r04c07' && r.season === 'ANN' && r.complete === 'True');
      if (!rows.length) throw new Error('a7_annual_means.csv: κανένα πλήρες έτος r04c07');
      const first = rows.reduce((a, b) => (num(b, 'period_year', 'a7') < num(a, 'period_year', 'a7') ? b : a));
      return { value: num(first, 'mean', 'a7_annual_means.csv'), label: first.period_year };
    },
  },
  {
    // D-56: ο έλεγχος ΣΤΑΘΜΗΣ με SST πλοίων — ζώνη που ορίστηκε στο artefact ΠΡΙΝ τον υπολογισμό.
    id: 'ship-sst-median', unit: '°C', rule: D(2), docs24: '2.113',
    source: 'data/derived/noaa_icoads_sst_match.json → tiers[headline_tier].independent_ships.median_diff_c',
    pages: { '/climate': /^(?<n>[−+-]\d+,\d+) °C$/u },
    expected: () => {
      const m = json('data/derived/noaa_icoads_sst_match.json');
      const t = m.tiers?.[m.headline_tier]?.independent_ships;
      if (!t || typeof t.median_diff_c !== 'number') throw new Error('noaa_icoads_sst_match.json: λείπει ο διάμεσος της ζώνης');
      return t.median_diff_c;
    },
  },
  {
    id: 'seasonal-min', unit: '°C', rule: D(1), docs24: '2.11',
    source: `${P('a1_seasonal_summary.csv')} thetao/inner_nearest → mean_min (και month_min)`,
    pages: { '/climate': /^(?<n>\d+,\d+) °C τον (?<label>\S+)$/u },
    expected: () => { const r = seasonal(); return { value: num(r, 'mean_min', 'a1'), label: MONTH_ACC[num(r, 'month_min', 'a1') - 1] }; },
  },
  {
    id: 'seasonal-max', unit: '°C', rule: D(1), docs24: '2.11',
    source: `${P('a1_seasonal_summary.csv')} thetao/inner_nearest → mean_max (και month_max)`,
    pages: { '/climate': /^(?<n>\d+,\d+) °C τον (?<label>\S+)$/u },
    expected: () => { const r = seasonal(); return { value: num(r, 'mean_max', 'a1'), label: MONTH_ACC[num(r, 'month_max', 'a1') - 1] }; },
  },
  {
    id: 'clim-json-minus-product', unit: '°C', rule: D(4), docs24: '2.2',
    source: `${P('a7_clim_decomposition.csv')} thetao → μέσος json_minus_product_1993_2020`,
    pages: { '/method': null },
    expected: () => {
      const rows = csv(P('a7_clim_decomposition.csv')).filter((r) => r.var === 'thetao');
      if (rows.length !== 12) throw new Error(`a7_clim_decomposition.csv: ${rows.length} μήνες thetao`);
      return rows.reduce((a, r) => a + num(r, 'json_minus_product_1993_2020', 'a7_clim_decomposition.csv'), 0) / rows.length;
    },
  },
  {
    id: 'mhw-threshold-shift', unit: '°C', rule: D(3), docs24: '2.4',
    source: `${P('a7_mhw_baseline_sensitivity.csv')} inner_nearest/2024 → thr_shift_alt_minus_wmo`,
    pages: { '/method': /μετατόπιση κατωφλιού είναι (?<n>[−+-]?\d+,\d+) °C/u },
    expected: () => num(one(csv(P('a7_mhw_baseline_sensitivity.csv')), (r) => r.cell === 'inner_nearest' && r.year === '2024', 'a7_mhw_baseline_sensitivity.csv 2024'), 'thr_shift_alt_minus_wmo', 'a7'),
  },
  {
    id: 'mhw-days-trend-detr-p', unit: '', rule: D(4), docs24: '2.4',
    source: `${P('a7_mhw_days_trend.csv')} r04c07 → detr_kendall_p`,
    pages: { '/method': /Μετά από detrend:[^()]*\(CI [^)]*?, p = (?<n>\d+,\d+)\)/u },
    expected: () => num(one(csv(P('a7_mhw_days_trend.csv')), (r) => r.cell_id === 'r04c07', 'a7_mhw_days_trend.csv r04c07'), 'detr_kendall_p', 'a7'),
  },
  {
    id: 'acf-chl-lag1', unit: '', rule: D(2), docs24: '2.14',
    source: `${P('a4_acf.csv')} chl/inner_nearest/harm → acf_1`,
    pages: { '/method': /χθεσινή της τιμή \((?<n>[−-]?\d+,\d+)\)/u },
    expected: () => acf('chl', 1),
  },
  {
    id: 'acf-chl-lag3', unit: '', rule: D(2), docs24: '2.14',
    source: `${P('a4_acf.csv')} chl/inner_nearest/harm → acf_3`,
    pages: { '/method': /τρεις ημέρες πριν \((?<n>[−-]?\d+,\d+)\)/u },
    expected: () => acf('chl', 3),
  },
  {
    id: 'acf-chl-lag7', unit: '', rule: D(2), docs24: '2.14',
    source: `${P('a4_acf.csv')} chl/inner_nearest/harm → acf_7`,
    pages: { '/method': /μία εβδομάδα πριν \((?<n>[−-]?\d+,\d+)\)/u },
    expected: () => acf('chl', 7),
  },
  {
    id: 'acf-thetao-lag1', unit: '', rule: D(2), docs24: '2.14',
    source: `${P('a4_acf.csv')} thetao/inner_nearest/harm → acf_1`,
    pages: { '/method': /\((?<n>[−-]?\d+,\d+) στη μία ημέρα/u },
    expected: () => acf('thetao', 1),
  },
  {
    id: 'acf-thetao-lag7', unit: '', rule: D(2), docs24: '2.14',
    source: `${P('a4_acf.csv')} thetao/inner_nearest/harm → acf_7`,
    pages: { '/method': /(?<n>[−-]?\d+,\d+) στις επτά\)/u },
    expected: () => acf('thetao', 7),
  },
  // ── ΟΛΘ / ΚΛΙΜΑΤΟΛΟΓΙΑ ΣΤΟ /history ───────────────────────────────────────────
  {
    id: 'olth-do-p-perm', unit: '', rule: D(3), docs24: '2.8',
    source: `${P('a5_trends.csv')} do_mg_l/campaign_mean → p_perm`,
    pages: { '/history': /p_perm = (?<n>\d+,\d+)/u },
    expected: () => num(one(csv(P('a5_trends.csv')), (r) => r.parameter === 'do_mg_l' && r.scope === 'campaign_mean', 'a5_trends.csv do_mg_l/campaign_mean'), 'p_perm', 'a5_trends.csv'),
  },
  {
    id: 'band-temp', unit: '°C', rule: D(1), docs24: '2.2',
    source: 'data/derived/climatology.json vars.thetao.avg → min–max των 12 μηνών',
    pages: { '/history': /μηνιαίους μέσους (?<n>\d+,\d+ – \d+,\d+)/u },
    expected: () => climBand('thetao', 1),
  },
  {
    id: 'band-do', unit: 'mg/L', rule: D(2), docs24: '2.2',
    source: 'data/derived/climatology.json vars.o2.avg × 32/1000 → min–max των 12 μηνών',
    pages: { '/history': /μηνιαίους μέσους (?<n>\d+,\d+ – \d+,\d+)/u },
    expected: () => climBand('o2', O2_MG_PER_MMOL),
  },
  {
    id: 'friedman-ph-chi2', unit: '', rule: D(2), docs24: '2.65',
    source: `${P('a5_stations.csv')} ph/station_key → friedman_chi2`,
    pages: { '/history': /pH χ² = (?<n>\d+,\d+)/u },
    expected: () => a5station('ph', 'friedman_chi2'),
  },
  {
    id: 'kendall-w-ph', unit: '', rule: D(2), docs24: '2.65',
    source: `${P('a5_stations.csv')} ph/station_key → kendall_W`,
    pages: { '/history': /και από \d+,\d+ σε (?<n>\d+,\d+)\./u },
    expected: () => a5station('ph', 'kendall_W'),
  },
];

/**
 * ΖΗΤΗΘΗΚΑΝ, ΔΕΝ ΤΥΠΩΝΟΝΤΑΙ (2026-09-13). Καταγράφονται ώστε η απουσία να είναι ρητή: αν ποτέ
 * μπουν σε σελίδα, χρειάζονται εγγραφή στο CLAIMS. Όπου ο αριθμός είναι αρκετά μοναδικός ώστε να μη
 * συγχέεται με άλλον (`guard: true`), το `numbers.test.ts` ελέγχει ότι δεν εμφανίζεται σε ορατό κείμενο.
 */
export const NOT_RENDERED = [
  // 2026-12-23 (D-63): τα πλήθη της παλιάς αρχικής. Η σελίδα «Τώρα» δεν μετρά πια τι έχουμε.
  { what: 'Αποφάσεις ΔΑΟΚ στο αρχείο (docs/24 §2.87)', why: 'έφυγε με την παλιά αρχική· τις τοξικές τις γράφει το /data με δικό τους ισχυρισμό', guard: true, expected: () => csv(CLOSURES).length },
  { what: 'Παρατηρήσεις in situ του καταλόγου (docs/24 §2.93)', why: 'έφυγε με την παλιά αρχική· το /data γράφει το σύνολο όλων των πηγών', guard: true, expected: () => sumField(datasets().filter((d) => d.source === 'in_situ'), 'n') },
  { what: 'Ημερήσιες τιμές PM του ΟΛΘ (docs/24 §2.105)', why: 'έφυγε με την παλιά αρχική· το /weather γράφει ημέρες με τιμή PM10, άλλο μέγεθος', guard: true, expected: () => csv(AIR).filter((r) => String(r.value ?? '').trim() !== '').length },
  { what: 'Γραμμές του αρχείου ΕΚΒΥ (docs/24 §2.87)', why: 'έφυγε με την παλιά αρχική· το /sea γράφει προφίλ και μετρήσεις, όχι γραμμές', guard: true, expected: () => csv(EKBY).length },
  {
    what: 'ΟΛΘ φυσικοχημικά — αποδιπλασιασμένα σημεία του καταλόγου (docs/24 §2.93)',
    why: 'το /data γράφει ανά οικογένεια μόνο πλήθος σειρών· οι τιμές ανά σειρά είναι στήλη td.num',
    guard: true,
    expected: () => sumField(datasets().filter((d) => d.dataset === 'ΟΛΘ Α.Ε. — φυσικοχημικά'), 'n'),
  },
  {
    what: 'Πίνακας 2 (Genitsaris et al. 2019) — γραμμές, ημερομηνίες, σταθμοί (docs/24 §2.99)',
    why: 'το /method γράφει μόνο «Table 2 in-situ (2017–2018)» και τα έτη· §2.99: «ψηφία — μόνο …»',
    guard: false,
    expected: () => csv('data/curated/diversity2019_table2.csv').length,
  },
  {
    what: 'Αριθμοί στον πίνακα ετοιμότητας του /method',
    why: 'ο πίνακας γράφει μόνο ετικέτες (READINESS_TOPICS) και προτάσεις χωρίς ψηφία (method.astro «ΚΑΝΕΝΑΣ ΝΕΟΣ ΑΡΙΘΜΟΣ»)· οι αριθμοί του «Τι έχουμε μάθει» είναι στο CLAIMS',
    guard: false,
    expected: () => null,
  },
];
