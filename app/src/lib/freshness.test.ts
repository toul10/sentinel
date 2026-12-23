import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  WEATHER_STALE_AFTER_H, SEA_STALE_AFTER_D, MEDSEA_INTERIM_HORIZON_DAYS, MEDSEA_EXTENSION_DAYS,
  MEDSEA_STALE_AFTER_DAYS, SATELLITE_LATENCY_DAYS, OFFICIAL_SYNC_NOTICE_DAYS, FRESHNESS_POLICY, policyFor,
  forecastArtefactAvailability,
  imageryAvailability, oceanColourAvailability, HR_OC_LATENCY_DAYS, efasForcingAvailability, EFAS_LATENCY_DAYS,
  camsForecastAvailability, CAMS_AQ_STALE_AFTER_H,
  weatherRunAvailability, seaSurfaceAvailability, dailyModelAvailability, satelliteAvailability, officialZoneRecordOld,
  officialStatusAvailability, officialSyncNotice, type AvailabilityVerdict,
} from './freshness.ts';
import { AVAILABILITY, validate } from './badge.ts';

// ═══ ΠΟΛΙΤΙΚΗ ΑΝΑ ΠΗΓΗ — owner 2026-09-13 production closure ═══════════════════════════════════

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const read = (rel: string) => readFileSync(join(ROOT, rel), 'utf8');
const DAY = 86_400_000;
const daysBefore = (now: Date, d: number) => new Date(now.getTime() - d * DAY).toISOString().slice(0, 10);

/** Κάθε ετυμηγορία: τιμή του λεξιλογίου του badge, περνά το validate(), και ΚΑΝΕΝΑ αριθμητικό πεδίο. */
function assertBadgeSafe(v: AvailabilityVerdict, where: string) {
  assert.ok((AVAILABILITY as readonly string[]).includes(v.value), `${where}: «${v.value}» εκτός λεξιλογίου`);
  assert.doesNotThrow(() => validate({ kind: 'availability', ...v }), `${where}: το badge δεν επικυρώνεται`);
  for (const [k, x] of Object.entries(v)) {
    assert.notEqual(typeof x, 'number', `${where}: πεδίο «${k}» αριθμός — η ετυμηγορία δεν κουβαλά τιμή`);
  }
}

test('πολιτική: ΕΝΑ όριο ανά κλάση, όχι ένα καθολικό — κάθε γραμμή με ρολόι, συχνότητα και τεκμηρίωση', () => {
  // owner 2026-09-14 (live-data Phase 2): νέα κλάση `copernicus_wav_anfc` — αρχείο πρόγνωσης κυμάτων.
  assert.deepEqual(Object.keys(FRESHNESS_POLICY).sort(),
    ['cams_europe_aq_forecast', 'copernicus_hr_oc_nrt', 'copernicus_medsea_my', 'copernicus_sst_nrt', 'copernicus_wav_anfc', 'efas_historical', 'official_diavgeia', 'openmeteo_icon_eu', 'sentinel2_l2a_tci']);
  // owner 2026-09-14 (live-data Phase 6 μέσω ADS): πρόγνωση CAMS — ρολόι η ΒΑΣΗ του κύκλου, όριο η εγγυημένη ώρα του επόμενου.
  const nowC = new Date('2026-09-15T09:59:00Z');
  assert.equal(CAMS_AQ_STALE_AFTER_H, 34, 'βάση + 24 h + εγγυημένη διαθεσιμότητα 10:00 UTC');
  assert.deepEqual(camsForecastAvailability({ baseTime: '2026-09-14T00:00:00Z' }, nowC), { value: 'CURRENT', asOf: '2026-09-14T00:00:00Z' },
    'χθεσινός κύκλος πριν τις 10:00 UTC: ο σημερινός δεν είναι ακόμη εγγυημένος');
  assert.deepEqual(camsForecastAvailability({ baseTime: '2026-09-14T00:00:00Z' }, new Date('2026-09-15T10:01:00Z')),
    { value: 'STALE', asOf: '2026-09-14T00:00:00Z' }, 'μετά τις 10:00 UTC ο χθεσινός κύκλος είναι παλιός, όσα βήματα κι αν έχει μπροστά');
  assert.equal(camsForecastAvailability({ baseTime: null }, nowC).value, 'UNAVAILABLE');
  assert.throws(() => camsForecastAvailability({ baseTime: '2026-09-16T00:00:00Z' }, nowC), /αντιφατική/);
  // owner 2026-09-14 (live-data Phase 7): EFAS historical — η καθυστέρηση είναι η ΓΡΑΜΜΕΝΗ· απουσία ημέρας ≠ «όχι αυξημένη».
  const nowE = new Date('2026-09-14T17:00:00Z');
  assert.equal(EFAS_LATENCY_DAYS, 6, 'η καθυστέρηση είναι της περιγραφής του dataset: «with a delay of 6 days»');
  assert.deepEqual(efasForcingAvailability({ lastCompleteDay: '2026-09-10' }, nowE), { value: 'CURRENT', asOf: '2026-09-10' });
  assert.deepEqual(efasForcingAvailability({ lastCompleteDay: '2026-09-06' }, nowE), { value: 'CURRENT', asOf: '2026-09-06' },
    'στο όριο: γραμμένη καθυστέρηση + αρχή ημέρας + κλείσιμο ημέρας + κύκλος λήψης');
  assert.deepEqual(efasForcingAvailability({ lastCompleteDay: '2026-09-05' }, nowE), { value: 'STALE', asOf: '2026-09-05' });
  assert.equal(efasForcingAvailability({ lastCompleteDay: null }, nowE).value, 'UNAVAILABLE');
  assert.throws(() => efasForcingAvailability({ lastCompleteDay: '2026-09-15' }, nowE), /αντιφατική/);
  // owner 2026-09-14 (live-data Phase 4): νέα κλάση `sentinel2_l2a_tci` — το ρολόι είναι η ώρα ΛΗΨΗΣ της εικόνας,
  // όχι του κατεβάσματος: μια παλιά λήψη που κατέβηκε σήμερα μένει παλιά.
  const nowS = new Date('2026-09-14T12:00:00Z');
  assert.equal(imageryAvailability({ acquiredAt: '2026-09-11T09:29:21Z' }, nowS).value, 'CURRENT');
  assert.equal(imageryAvailability({ acquiredAt: '2026-09-01T09:29:21Z' }, nowS).value, 'STALE', 'λήψη 13 ημερών πρέπει να είναι STALE');
  assert.equal(imageryAvailability({ acquiredAt: null }, nowS).value, 'UNAVAILABLE');
  assert.equal(imageryAvailability({ acquiredAt: 'όχι ημερομηνία' }, nowS).value, 'UNAVAILABLE');
  // owner 2026-09-14 (live-data Phase 5): χρώμα νερού 100 m — δύο ρολόγια (παράδοση / παρατήρηση), δύο απουσίες.
  const nowH = new Date('2026-09-14T12:00:00Z');
  assert.equal(HR_OC_LATENCY_DAYS, 3, 'η καθυστέρηση είναι του παραγωγού: «within 24 hours up to 3 days»');
  assert.deepEqual(oceanColourAvailability({ imageDay: '2026-09-11', deliveredLastDay: '2026-09-12' }, nowH), { value: 'CURRENT', asOf: '2026-09-11' });
  assert.deepEqual(oceanColourAvailability({ imageDay: '2026-09-01', deliveredLastDay: '2026-09-12' }, nowH),
    { value: 'NO_CURRENT_OBSERVATION', asOf: '2026-09-12' }, 'παραδόθηκε, αλλά καμία έγκυρη παρατήρηση για 13 ημέρες — ούτε μηδέν ούτε ΠΑΛΙΟ');
  assert.deepEqual(oceanColourAvailability({ imageDay: null, deliveredLastDay: '2026-09-12' }, nowH), { value: 'NO_CURRENT_OBSERVATION', asOf: '2026-09-12' });
  assert.deepEqual(oceanColourAvailability({ imageDay: '2026-09-04', deliveredLastDay: '2026-09-05' }, nowH),
    { value: 'STALE', asOf: '2026-09-05' }, 'το αντίγραφό μας είναι πίσω από τον παραγωγό — ΠΑΛΙΟ, όχι «καμία παρατήρηση»');
  assert.equal(oceanColourAvailability({ imageDay: null, deliveredLastDay: null }, nowH).value, 'UNAVAILABLE');
  assert.throws(() => oceanColourAvailability({ imageDay: '2026-09-13', deliveredLastDay: '2026-09-12' }, nowH), /αντιφατική/);
  // Πρόγνωση: η ΛΗΨΗ αποφασίζει· ένα βήμα «για τώρα» μέσα σε παλιό αρχείο δεν το κάνει πρόσφατο.
  const nowW = new Date('2026-09-14T12:00:00Z'), bulletinAt = '2026-09-13T12:00:00Z';
  assert.equal(forecastArtefactAvailability({ bulletinAt, fetchedAt: '2026-09-14T06:00:00Z', stepValidAt: '2026-09-14T12:00Z' }, nowW).value, 'CURRENT');
  assert.equal(forecastArtefactAvailability({ bulletinAt, fetchedAt: '2026-09-12T20:00:00Z', stepValidAt: '2026-09-14T12:00Z' }, nowW).value, 'STALE',
    'αρχείο 40 ωρών με βήμα για τώρα είναι ΠΑΛΙΟ');
  assert.equal(forecastArtefactAvailability({ bulletinAt, fetchedAt: '2026-09-14T06:00:00Z', stepValidAt: null }, nowW).value, 'STALE',
    'χωρίς βήμα κοντά στο τώρα — ποτέ «πρόσφατο»');
  assert.equal(forecastArtefactAvailability({ bulletinAt: null, fetchedAt: null, stepValidAt: null }, nowW).value, 'UNAVAILABLE');
  assert.equal(forecastArtefactAvailability({ bulletinAt: null, fetchedAt: '2026-09-14T06:00:00Z', stepValidAt: '2026-09-14T12:00Z' }, nowW).value, 'UNAVAILABLE');
  // Κάθε πρωί κατεβαίνει το χθεσινό δελτίο: γράφεται η ημέρα ΤΟΥ, όπως στη λίστα των πηγών. Αλλιώς ο έλεγχος «ίδια ημερομηνία
  // στο /data και στο /status» έκοβε ολόκληρη την ανανέωση (2026-12-23).
  for (const fetchedAt of ['2026-09-14T06:00:00Z', '2026-09-12T20:00:00Z']) {
    const v = forecastArtefactAvailability({ bulletinAt, fetchedAt, stepValidAt: '2026-09-14T12:00Z' }, nowW);
    assert.ok('asOf' in v && v.asOf === bulletinAt, `λήψη ${fetchedAt}: γράφει άλλη ημέρα από το δελτίο`);
  }
  for (const [k, p] of Object.entries(FRESHNESS_POLICY)) {
    for (const f of ['clock', 'cadence', 'rule', 'evidence'] as const) assert.ok(p[f].trim().length > 5, `${k}.${f} κενό`);
  }
  // Τα όρια ΔΙΑΦΕΡΟΥΝ ανά κλάση: η ίδια ηλικία δίνει άλλη ετυμηγορία σε άλλη πηγή.
  const now4 = new Date('2026-09-13T12:00:00Z');
  assert.equal(weatherRunAvailability({ runAt: '2026-09-09T12:00:00Z' }, now4).value, 'STALE', 'πρόγνωση καιρού 4 ημερών');
  assert.equal(seaSurfaceAvailability({ lastDay: '2026-09-09', seen: true }, now4).value, 'CURRENT', 'δορυφόρος 4 ημερών');
  assert.equal(dailyModelAvailability('2026-09-09', now4).value, 'CURRENT', 'ημερήσιο μοντέλο 4 ημερών');
  const fortyFourDays = dailyModelAvailability('2026-07-31', new Date('2026-09-13T12:00:00Z'));
  assert.equal(fortyFourDays.value, 'CURRENT', 'MEDSEA interim με νεότερη ημέρα 44 ημερών είναι μέσα στον κύκλο δημοσίευσης');
  // Προϊόν χωρίς πολιτική δεν δανείζεται κανόνα.
  assert.throws(() => policyFor('copernicus_medsea_wflux'), /χωρίς πολιτική/);
  assert.doesNotThrow(() => policyFor('copernicus_medsea_my'));
  // Το module μένει καθαρό: κανένα import.
  assert.doesNotMatch(read('app/src/lib/freshness.ts'), /^\s*import\s/m, 'το freshness.ts απέκτησε import');
});

test('κλάση 2 — πρόγνωση καιρού: κρίνεται το run, με το ίδιο όριο που κρατά και η πρόταση', () => {
  // Αν το όριο εδώ και στους κανόνες διαφέρουν, η Κατάσταση λέει «εντάξει» ενώ η αρχική σωπαίνει, ή το αντίστροφο.
  const rules = read('tools/conclusions/rules.py');
  assert.equal(WEATHER_STALE_AFTER_H, Number(/EXPIRY_H = \{"weather": (\d+)/.exec(rules)?.[1]), 'άλλο όριο από το rules.py');
  const now = new Date('2026-09-13T12:00:00Z');
  const run = (h: number) => new Date(now.getTime() - h * 3_600_000).toISOString();
  assert.deepEqual(weatherRunAvailability({ runAt: run(0) }, now), { value: 'CURRENT', asOf: run(0) });
  assert.deepEqual(weatherRunAvailability({ runAt: run(WEATHER_STALE_AFTER_H - 0.01) }, now), { value: 'CURRENT', asOf: run(WEATHER_STALE_AFTER_H - 0.01) });
  assert.deepEqual(weatherRunAvailability({ runAt: run(WEATHER_STALE_AFTER_H) }, now), { value: 'STALE', asOf: run(WEATHER_STALE_AFTER_H) });
  for (const h of [0, 10, WEATHER_STALE_AFTER_H, 200]) assertBadgeSafe(weatherRunAvailability({ runAt: run(h) }, now), `run ${h} h`);
  assert.throws(() => weatherRunAvailability({ runAt: run(-1) }, now), /αντιφατική/);
});

test('κλάση 4β — θερμοκρασία πίσω από την πρόταση: δεν ήρθε αρχείο ≠ ήρθε με σύννεφα', () => {
  const rules = read('tools/conclusions/rules.py');
  assert.equal(SEA_STALE_AFTER_D, Number(/^SEA_MAX_AGE_D = (\d+)/m.exec(rules)?.[1]), 'άλλο όριο από το rules.py');
  const now = new Date('2026-09-13T12:00:00Z');
  const edge = daysBefore(now, SEA_STALE_AFTER_D), past = daysBefore(now, SEA_STALE_AFTER_D + 1);
  assert.deepEqual(seaSurfaceAvailability({ lastDay: edge, seen: true }, now), { value: 'CURRENT', asOf: edge });
  assert.deepEqual(seaSurfaceAvailability({ lastDay: edge, seen: false }, now), { value: 'NO_CURRENT_OBSERVATION', asOf: edge });
  for (const seen of [true, false]) assert.deepEqual(seaSurfaceAvailability({ lastDay: past, seen }, now), { value: 'STALE', asOf: past });
  for (const seen of [true, false]) assertBadgeSafe(seaSurfaceAvailability({ lastDay: edge, seen }, now), `θάλασσα ${seen}`);
  assert.throws(() => seaSurfaceAvailability({ lastDay: '2026-09-14', seen: true }, now), /αντιφατική/);
});

test('κλάση 3 — MEDSEA *_my_*: όριο από τον κύκλο δημοσίευσης του docs/70 §7.2, όχι εφευρεμένο', () => {
  // Η τεκμηρίωση υπάρχει εκεί που λέει ο κώδικας — αλλιώς το όριο είναι αριθμός χωρίς πηγή.
  const d70 = read('docs/70-data-sources.md');
  assert.match(d70, /one-month extensions in interim mode,\s*reaching one month before present/);
  assert.match(d70, /wflux_my_4\.2km_P1D-m`[\s\S]{0,120}\*\*δεν έχει interim επέκταση\*\*/, 'η εξαίρεση του wflux');
  assert.match(FRESHNESS_POLICY.copernicus_medsea_my.evidence, /docs\/70 §7\.2/);
  assert.equal(MEDSEA_STALE_AFTER_DAYS, MEDSEA_INTERIM_HORIZON_DAYS + MEDSEA_EXTENSION_DAYS);
  const now = new Date('2026-09-13T12:00:00Z');
  const edge = daysBefore(now, MEDSEA_STALE_AFTER_DAYS);
  const past = daysBefore(now, MEDSEA_STALE_AFTER_DAYS + 1);
  assert.deepEqual(dailyModelAvailability(edge, now), { value: 'CURRENT', asOf: edge });
  assert.deepEqual(dailyModelAvailability(past, now), { value: 'STALE', asOf: past });
  // Το ημερήσιο προϊόν ΠΑΝΤΑ με ημέρα: ποτέ CURRENT χωρίς asOf.
  assert.ok('asOf' in dailyModelAvailability(edge, now));
  // Η πραγματική κατάσταση του μητρώου στο build της 2026-09-13: ημερομηνία τέλους από τα δεδομένα.
  const reg = JSON.parse(read('data/catalog/sources.json')) as { sources: { id: string; temporal: { end: string } }[] };
  for (const id of ['copernicus-medsea-phy', 'copernicus-medsea-bgc']) {
    const end = reg.sources.find((s) => s.id === id)?.temporal.end;
    assert.ok(end && !Number.isNaN(Date.parse(end)), `${id}: χωρίς ημερομηνία τέλους`);
    assertBadgeSafe(dailyModelAvailability(end, now), id);
  }
});

test('κλάση 4 — δορυφόρος: κενό σύννεφου ≠ STALE ≠ βλάβη ≠ 0', () => {
  assert.equal(SATELLITE_LATENCY_DAYS, null, 'καθυστέρηση NRT μη καταγεγραμμένη — κανένα εφευρεμένο όριο ηλικίας');
  const day = '2026-08-31';
  // Το αρχείο ήρθε, το pixel κρυμμένο: η πηγή λειτουργεί.
  const cloud = satelliteAvailability({ day, lastDeliveredDay: day, validRetrieval: false });
  assert.deepEqual(cloud, { value: 'NO_CURRENT_OBSERVATION', asOf: day });
  assert.notEqual(cloud.value, 'STALE');
  assert.notEqual(cloud.value, 'UNAVAILABLE');
  assertBadgeSafe(cloud, 'σύννεφο');
  // Ίδιο αποτέλεσμα όταν η αλυσίδα έχει ήδη παραδώσει και νεότερες ημέρες.
  assert.equal(satelliteAvailability({ day, lastDeliveredDay: '2026-09-02', validRetrieval: false }).value, 'NO_CURRENT_OBSERVATION');
  // Έγκυρη ανάκτηση.
  assert.deepEqual(satelliteAvailability({ day, lastDeliveredDay: day, validRetrieval: true }), { value: 'CURRENT', asOf: day });
  // Η αλυσίδα ΔΕΝ παρέδωσε την ημέρα: STALE ως την τελευταία παράδοση — όχι «καμία παρατήρηση».
  const stale = satelliteAvailability({ day: '2026-09-12', lastDeliveredDay: day, validRetrieval: false });
  assert.deepEqual(stale, { value: 'STALE', asOf: day });
  assertBadgeSafe(stale, 'μη παράδοση');
  // Τίποτα δεν παραδόθηκε ποτέ: UNAVAILABLE με λόγο.
  const never = satelliteAvailability({ day, lastDeliveredDay: null, validRetrieval: false });
  assert.equal(never.value, 'UNAVAILABLE');
  assertBadgeSafe(never, 'καμία παράδοση');
  // Αντιφατική είσοδος σπάει — δεν «διορθώνεται» σιωπηλά.
  assert.throws(() => satelliteAvailability({ day: '2026-09-12', lastDeliveredDay: day, validRetrieval: true }), /αντιφατική/);
});

type Z = { zone: string; status: 'RESTRICTED' | 'NO_MEASURE' | 'UNKNOWN'; latest_decision_date: string; days_since_latest_decision: number };

test('κλάση 5 — Διαύγεια: η ειδοποίηση συγχρονισμού ΔΕΝ αλλάζει καθεστώς, ετικέτα ή «ΠΑΛΙΟ» καμίας ζώνης', () => {
  const zones: Z[] = [
    { zone: 'Α', status: 'RESTRICTED', latest_decision_date: '2026-08-31', days_since_latest_decision: 0 },
    { zone: 'Β', status: 'NO_MEASURE', latest_decision_date: '2026-06-10', days_since_latest_decision: 82 },
    { zone: 'Γ', status: 'NO_MEASURE', latest_decision_date: '2022-06-09', days_since_latest_decision: 1544 },
  ];
  const threshold = 400;
  const now = new Date('2026-09-13T12:00:00Z');
  const before = JSON.stringify(zones);
  const labelsBefore = zones.map((z) => [z.status, officialZoneRecordOld(z, threshold)]);
  const statusBefore = officialStatusAvailability('2026-08-31');

  // Συγχρονισμός 10 ετών — η εισαγωγή έχει σταματήσει.
  const ancient = officialSyncNotice('2016-09-13T12:00+00:00', now);
  assert.equal(ancient.notice, true);
  assert.deepEqual(Object.keys(ancient).sort(), ['ageDays', 'notice'], 'η ειδοποίηση κουβαλά μόνο ηλικία και σημαία');
  // Φρέσκος συγχρονισμός.
  assert.equal(officialSyncNotice('2026-09-13T12:43+00:00', new Date('2026-09-13T13:00:00Z')).notice, false);
  assert.equal(officialSyncNotice(daysBefore(now, OFFICIAL_SYNC_NOTICE_DAYS) + 'T12:00:00Z', now).notice, false);
  assert.equal(officialSyncNotice(daysBefore(now, OFFICIAL_SYNC_NOTICE_DAYS + 1) + 'T12:00:00Z', now).notice, true);

  // Μετά την ειδοποίηση: ίδιες ζώνες, ίδιο καθεστώς, ίδιο «ΠΑΛΙΟ», ίδια ετικέτα.
  assert.equal(JSON.stringify(zones), before, 'η ειδοποίηση άγγιξε τα δεδομένα των ζωνών');
  assert.deepEqual(zones.map((z) => [z.status, officialZoneRecordOld(z, threshold)]), labelsBefore);
  assert.deepEqual(labelsBefore, [['RESTRICTED', false], ['NO_MEASURE', false], ['NO_MEASURE', true]]);
  assert.deepEqual(officialStatusAvailability('2026-08-31'), statusBefore);
  assert.deepEqual(statusBefore, { value: 'CURRENT', asOf: '2026-08-31' });
  assert.ok(!zones.some((z) => z.status === 'UNKNOWN'));
  // Δομικά: οι συναρτήσεις καθεστώτος ΔΕΝ δέχονται synced_at.
  assert.equal(officialStatusAvailability.length, 1);
  assert.equal(officialZoneRecordOld.length, 2);
  // Μόνο το δικό της όριο κάνει μια ζώνη παλιά — και άκυρο όριο σπάει, δεν λέει «όχι παλιό».
  assert.equal(officialZoneRecordOld({ latest_decision_date: '2025-08-01', days_since_latest_decision: 400 }, 400), false);
  assert.equal(officialZoneRecordOld({ latest_decision_date: '2025-07-31', days_since_latest_decision: 401 }, 400), true);
  assert.throws(() => officialZoneRecordOld(zones[0], Number.NaN), /stale_threshold_days/);
  assert.throws(() => officialSyncNotice('χθες', now), /synced_at/);
});

test('κλάση 5 — πάνω στα πραγματικά δεδομένα και τις σελίδες: το synced_at δεν έχει διαδρομή προς badge ζώνης', () => {
  const j = JSON.parse(read('data/derived/zone_status.json')) as {
    _meta: { as_of: string; synced_at: string; stale_threshold_days: number };
    zones: Record<string, Omit<Z, 'zone'>>;
  };
  const threshold = j._meta.stale_threshold_days;          // διαβάζεται, δεν γράφεται
  for (const [name, z] of Object.entries(j.zones)) {
    assert.equal(officialZoneRecordOld(z, threshold), z.days_since_latest_decision > threshold, name);
  }
  assertBadgeSafe(officialStatusAvailability(j._meta.as_of), 'καθεστώς');

  // Όπου διαβάζεται, το synced_at είναι ΜΟΝΟ τυπωμένη ώρα ή είσοδος της ειδοποίησης.
  const allowed = /fmt(?:Stamp|Local)\(o\.syncedAt\)|officialSyncNotice\(o\.syncedAt|iso: o\.syncedAt, verdict: officialStatusAvailability\(o\.asOf\)/;
  let uses = 0;
  for (const f of ['app/src/pages/thermaikos/sea.astro', 'app/src/pages/thermaikos/status.astro', 'app/src/lib/reference/latest.ts']) {
    const src = read(f);
    for (const m of src.matchAll(/[^\n]*syncedAt[^\n]*/g)) { uses++; assert.match(m[0], allowed, `${f}: χρήση του syncedAt εκτός κανόνα: ${m[0].trim()}`); }
    assert.doesNotMatch(src, /value="STALE"[^>]*syncedAt|OFFICIAL_SYNC_STALE_DAYS|archiveStale/, `${f}: ο συγχρονισμός ξαναέγινε badge «ΠΑΛΙΟ»`);
  }
  assert.ok(uses >= 5, `βρέθηκαν ${uses} χρήσεις — ο φύλακας τυφλώθηκε`);
  // Η αρχική και ο χάρτης δεν διαβάζουν καθόλου το ρολόι του συγχρονισμού.
  for (const f of ['app/src/pages/thermaikos/index.astro', 'app/src/components/region/Home.astro', 'app/src/pages/thermaikos/map.astro']) assert.doesNotMatch(read(f), /syncedAt|OFFICIAL_SYNC/, f);
  const official = read('app/src/lib/reference/official.ts');
  assert.doesNotMatch(official.slice(official.indexOf('export function isStale')), /syncedAt|synced_at/,
    'το isStale απέκτησε εξάρτηση από τον συγχρονισμό');
});

test('καμία διαδρομή δεν τυπώνει απούσα τιμή ως 0', () => {
  const now = new Date('2026-09-13T12:00:00Z');
  for (const none of [null, undefined, 'όχι ημερομηνία']) {
    for (const v of [weatherRunAvailability({ runAt: none }, now), seaSurfaceAvailability({ lastDay: none, seen: false }, now), dailyModelAvailability(none, now)]) {
      assert.equal(v.value, 'UNAVAILABLE', String(none));
      assertBadgeSafe(v, String(none));
    }
  }
  // Στον κώδικα των σελίδων και των αναγνωστών τους: κανένα `?? 0` / `|| 0`. Η απουσία γράφεται, δεν γίνεται μηδέν.
  for (const f of ['pages/thermaikos/index', 'pages/thermaikos/map', 'pages/thermaikos/sea', 'pages/thermaikos/weather', 'pages/thermaikos/status', 'pages/thermaikos/data',
    'pages/[region]/data', 'components/region/Home', 'components/region/Sea', 'components/region/Weather', 'components/region/SourceMap',
    'components/ui/Conclusions', 'components/ui/ConclusionRules', 'components/ui/HeroMap', 'components/data/SourceList', 'components/data/EpisodeExplorer'].map((x) => `app/src/${x}.astro`)
    .concat(['official', 'sat', 'weather', 'latest', 'seaSeason', 'conclusions', 'satDay'].map((x) => `app/src/lib/reference/${x}.ts`), 'app/src/lib/reference/thermaikosEvents.ts', 'app/src/lib/ui/changes.ts', 'app/src/lib/regions.ts')) {
    assert.doesNotMatch(read(f), /\?\?\s*0(?![.\d])|\|\|\s*0(?![.\d])/, `${f}: σιωπηλή επιστροφή μηδέν`);
  }
  // Ώρα της πρόγνωσης χωρίς τιμή δεν μπαίνει στο γράφημα ως άπνοια ή ως «χωρίς βροχή».
  assert.match(read('app/src/lib/reference/weather.ts'), /wind !== null && rain !== null/, 'ώρα χωρίς τιμή δεν φιλτράρεται');
});
