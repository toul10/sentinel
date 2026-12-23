/**
 * Freshness — ΠΟΛΙΤΙΚΗ ΑΝΑ ΠΗΓΗ, ΟΧΙ ΕΝΑ ΚΑΘΟΛΙΚΟ «STALE > 3 h» (owner 2026-09-13 production closure).
 *
 * Καθαρές συναρτήσεις, ΧΩΡΙΣ imports: τεστάρονται με `node --test` χωρίς build και δεν
 * εξαρτώνται από το πού τρέχουν (SSR, node, μελλοντικό client refresh).
 *
 * ΚΑΘΕ ΠΗΓΗ ΕΧΕΙ ΤΟ ΔΙΚΟ ΤΗΣ ΡΟΛΟΙ. Ένα κοινό όριο είναι λάθος προς ΔΥΟ κατευθύνσεις: ένα 3ωρο
 * όριο θα έγραφε «ΠΑΛΙΟ» σε κάθε ημερήσιο μοντέλο που δημοσιεύεται μήνα μετά, και ένα μηνιαίο θα
 * άφηνε ωριαία τιμή δύο ημερών να λέει «ΠΡΟΣΦΑΤΟ». Ο πίνακας `FRESHNESS_POLICY` είναι η ΜΙΑ πηγή
 * αλήθειας· τεκμηρίωση: `docs/24` §2.97 (α), γραμμή «πολιτική φρεσκάδας ανά πηγή».
 *
 *  1. (Ήταν ο δικός μας σταθμός. Αποσύρθηκε 2026-12-22, D-60· η αρίθμηση των υπόλοιπων μένει, την επικαλείται το `docs/24`.)
 *
 *  2. ΠΡΟΓΝΩΣΗ ΚΑΙΡΟΥ (`openmeteo_icon_eu`) — ICON-EU μέσω Open-Meteo, αρχείο `weather_forecast.json`. Ρολόι: το run του μοντέλου.
 *     Το όριο είναι ΤΟ ΙΔΙΟ με της πρότασης (`tools/conclusions/rules.py`, EXPIRY_H): η πηγή δεν λέγεται παλιά όσο η πρόταση ισχύει,
 *     ούτε το αντίστροφο. `weatherRunAvailability()`. (Ως 2026-12-23 ήταν ωριαίες τιμές από κλήση στο build, που έφυγε με το D-63.)
 *
 *  3. ΗΜΕΡΗΣΙΟ ΜΟΝΤΕΛΟ (`copernicus_medsea_my`) — MEDSEA phy/bgc `cmems_mod_med_*_my_4.2km_P1D-m`.
 *     Η ΣΥΧΝΟΤΗΤΑ ΔΗΜΟΣΙΕΥΣΗΣ ΔΕΝ ΕΙΝΑΙ Η ΣΥΧΝΟΤΗΤΑ ΤΗΣ ΤΙΜΗΣ: η τιμή είναι ημερήσια, το προϊόν
 *     επεκτείνεται ΜΗΝΙΑΙΑ. Η περιγραφή του προϊόντος, αυτολεξεί στο `docs/70` §7.2 (E-06,
 *     επαληθευμένο 2026-09-09 με `tools/copernicus/check_interim.py`): «extended … on a monthly
 *     basis through one-month extensions in interim mode, reaching one month before present».
 *     Παράδειγμα από τα ίδια τα αρχεία: η ημέρα 2025-08-01 έχει bulletin `b20250907`.
 *     ΠΑΡΑΓΩΓΗ ΤΟΥ ΟΡΙΟΥ: αμέσως μετά από μια επέκταση η νεότερη ημέρα απέχει ≈ 1 μήνα από το
 *     σήμερα· ακριβώς πριν από την επόμενη, ≈ 2 μήνες. Με μήνα = 31 ημέρες (τον μακρύτερο, ώστε
 *     μια έγκαιρη επέκταση να μη βγει ποτέ «ΠΑΛΙΟ»): STALE όταν η νεότερη ημέρα είναι παλαιότερη
 *     των 31 + 31 = 62 ημερών — δηλαδή έχασε τουλάχιστον μία επέκταση (η πηγή δεν παρέδωσε, ή εμείς
 *     δεν την κατεβάσαμε). `dailyModelAvailability()`.
 *     ΕΞΑΙΡΕΙΤΑΙ: `cmems_mod_med_phy-wflux_my_4.2km_P1D-m` — ΔΕΝ έχει interim (docs/70 §7.2), άρα
 *     δεν ακολουθεί αυτό το ρολόι. Καμία σελίδα δεν δείχνει διαθεσιμότητα γι' αυτό.
 *
 *  4. ΔΟΡΥΦΟΡΟΣ (`copernicus_sst_nrt`) — SST L3S/L4 NRT, ημερήσιο (`data/catalog/sources.json`
 *     `copernicus-sst`). ΔΥΟ ΔΙΑΦΟΡΕΤΙΚΕΣ ΑΠΟΥΣΙΕΣ, ΠΟΤΕ ΘΟΛΩΜΕΝΕΣ:
 *       • η αλυσίδα ΔΕΝ ΠΑΡΕΔΩΣΕ το αρχείο της ημέρας            ⇒ STALE (ως την τελευταία παράδοση)
 *       • το αρχείο ήρθε, αλλά το pixel δεν έχει έγκυρη ανάκτηση
 *         (σύννεφο, βροχή, μάσκα ποιότητας)                         ⇒ NO_CURRENT_OBSERVATION
 *     Το δεύτερο είναι η ΚΑΝΟΝΙΚΗ κατάσταση του οπτικού/υπέρυθρου δορυφόρου (27 % των ημερών έχουν
 *     ανάκτηση στο pixel του σημείου — `24` §2.19): δεν είναι βλάβη πηγής και δεν είναι μηδέν.
 *     Η ΚΑΘΥΣΤΕΡΗΣΗ ΔΗΜΟΣΙΕΥΣΗΣ ΤΟΥ NRT ΔΕΝ ΕΙΝΑΙ ΚΑΤΑΓΕΓΡΑΜΜΕΝΗ ΣΤΟ REPO (`SATELLITE_LATENCY_DAYS
 *     = null`). Γι' αυτό η συνάρτηση ΔΕΝ μαντεύει από ηλικία ποια ημέρα «έπρεπε» να έχει έρθει: ο
 *     caller δίνει ρητά την ημέρα που ζητά. `satelliteAvailability()`.
 *
 *  5. ΕΠΙΣΗΜΟ ΔΙΟΙΚΗΤΙΚΟ ΑΡΧΕΙΟ (`official_diavgeia`) — ΔΑΟΚ μέσω Διαύγειας. ΔΥΟ ΑΝΕΞΑΡΤΗΤΑ ΡΟΛΟΓΙΑ:
 *       (α) ΗΛΙΚΙΑ ΣΥΓΧΡΟΝΙΣΜΟΥ (`synced_at`) — υγεία της εισαγωγής. Πάνω από 14 ημέρες ⇒ ΕΙΔΟΠΟΙΗΣΗ
 *           ενημέρωσης αρχείου, ΤΙΠΟΤΑ ΑΛΛΟ. Δεν αλλάζει το καθεστώς καμίας ζώνης, δεν κάνει καμία
 *           ζώνη UNKNOWN ή «ΠΑΛΙΟ», και δεν αλλάζει την ετικέτα διαθεσιμότητας του καθεστώτος.
 *           `officialSyncNotice()`.
 *       (β) ΗΜΕΡΟΜΗΝΙΑ ΤΗΣ ΤΕΛΕΥΤΑΙΑΣ ΑΠΟΦΑΣΗΣ ανά ζώνη — το καθεστώς και το «ως». Μόνο ο κανόνας
 *           ηλικίας απόφασης της ίδιας της ζώνης (`stale_threshold_days` του `zone_status.json`,
 *           σήμερα 400 — διαβάζεται, δεν γράφεται εδώ) σημαίνει το αρχείο μιας ζώνης ως παλιό.
 *           Η ηλικία (`days_since_latest_decision`) μετριέται από τον generator ως προς το `as_of`
 *           = την πιο πρόσφατη απόφαση του αρχείου (`tools/import/build_zone_status.py`), όχι ως
 *           προς το build. `officialZoneRecordOld()`, `officialStatusAvailability()`.
 *     Οι συναρτήσεις του (β) ΔΕΝ ΔΕΧΟΝΤΑΙ `synced_at` ως όρισμα — επίτηδες: το ρολόι (α) δεν έχει
 *     διαδρομή προς την ετικέτα καθεστώτος.
 */

// ═══ ΠΟΛΙΤΙΚΗ ΑΝΑ ΠΗΓΗ — ΕΞΩΤΕΡΙΚΕΣ ΠΗΓΕΣ ══════════════════════════════════════════════════════

const HOUR_MS = 3_600_000;
const DAY_MS = 86_400_000;

/** Πρόγνωση καιρού και δορυφορική θερμοκρασία: τα όρια της πρότασης, ίδια με EXPIRY_H["weather"] και SEA_MAX_AGE_D του rules.py. */
export const WEATHER_STALE_AFTER_H = 42;
export const SEA_STALE_AFTER_D = 5;

/** MEDSEA `*_my_*`: «reaching one month before present» (docs/70 §7.2) — μήνας = 31 ημέρες. */
export const MEDSEA_INTERIM_HORIZON_DAYS = 31;
/** MEDSEA `*_my_*`: «one-month extensions … on a monthly basis» (docs/70 §7.2). */
export const MEDSEA_EXTENSION_DAYS = 31;
/** Ορίζοντας + ένας κύκλος επέκτασης: πέρα από αυτό χάθηκε τουλάχιστον μία επέκταση. */
export const MEDSEA_STALE_AFTER_DAYS = MEDSEA_INTERIM_HORIZON_DAYS + MEDSEA_EXTENSION_DAYS;

/**
 * SST NRT: η καθυστέρηση δημοσίευσης ΔΕΝ είναι καταγεγραμμένη στο repo. `null` = κανένα όριο
 * ηλικίας· η κατάσταση κρίνεται ΜΟΝΟ από το αν η αλυσίδα παρέδωσε την ημέρα που ζητήθηκε.
 */
export const SATELLITE_LATENCY_DAYS: number | null = null;

/** Διαύγεια: συγχρονισμός παλαιότερος από αυτό ⇒ ειδοποίηση υγείας εισαγωγής (ΟΧΙ καθεστώς). */
export const OFFICIAL_SYNC_NOTICE_DAYS = 14;

/**
 * (6) ΑΡΧΕΙΟ ΠΡΟΓΝΩΣΗΣ ΚΥΜΑΤΩΝ — Copernicus MEDWAM4 (live-data Phase 2, owner 2026-09-14). Το αρχείο κατεβαίνει με
 * `tools/copernicus/fetch_waves.py` (3 ώρες πίσω, 24 μπροστά). Δύο ρολόγια: η ΛΗΨΗ (πόσο παλιά είναι η πρόγνωση)
 * και το ΒΗΜΑ (αν υπάρχει ώρα ισχύος κοντά στο «τώρα»). Όριο λήψης 36 h: το προϊόν ενημερώνεται δύο φορές την
 * ημέρα κατά το brief — μια πρόγνωση πάνω από 36 h έχει χάσει τουλάχιστον δύο κύκλους.
 */
export const WAVE_FORECAST_STALE_AFTER_HOURS = 36;
/** Πόσο μακριά από το «τώρα» επιτρέπεται να είναι η ώρα ισχύος του βήματος που δείχνεται. */
export const WAVE_STEP_TOLERANCE_HOURS = 1;

/* SENTINEL-2 — ΕΙΚΟΝΑ ΦΥΣΙΚΩΝ ΧΡΩΜΑΤΩΝ (live-data Phase 4, owner 2026-09-14). Μετρημένο στο STAC 20 Αυγ–11 Σεπ 2026:
   datatakes που καλύπτουν όλο το κουτί GULF κάθε 2 έως 5 ημέρες. Όριο = το μεγαλύτερο κενό (5) + δύο ημέρες για
   σύννεφα. Μετά από αυτό η εικόνα λέγεται ΠΑΛΙΑ με την ημερομηνία της — ποτέ «σήμερα». */
export const SENTINEL2_RECENT_DAYS = 7;

/* ΧΡΩΜΑ ΝΕΡΟΥ 100 m (live-data Phase 5, owner 2026-09-14). Η καθυστέρηση είναι ΤΟΥ ΠΑΡΑΓΩΓΟΥ, αυτολεξεί από την
   περιγραφή του προϊόντος (copernicusmarine describe, OCEANCOLOUR_MED_BGC_HR_L3_NRT_009_205): «within 24 hours up to
   3 days after end of the day». Οι έγκυρες ημέρες είναι οι διελεύσεις Sentinel-2 — ίδιο όριο «πρόσφατης» με την εικόνα. */
export const HR_OC_LATENCY_DAYS = 3;

/* EFAS HISTORICAL — ΦΟΡΤΙΣΗ ΤΟΥ ΑΞΙΟΥ (live-data Phase 7, owner 2026-09-14). Η καθυστέρηση είναι η ΓΡΑΜΜΕΝΗ στην περιγραφή του
   dataset στο EWDS: «up until near-real time, with a delay of 6 days». Μετρημένη μία φορά (λήψη 2026-09-14): τελευταίο εξάωρο
   11/09 06:00 — λιγότερη· ο κανόνας στηρίζεται στο γραμμένο, όχι σε μία παρατήρηση. Το όριο προσθέτει τρεις ημέρες: η ηλικία
   μετριέται από την ΑΡΧΗ της ημέρας, η ημέρα κλείνει μόνο με το 00:00 της επόμενης, και ένας ημερήσιος κύκλος λήψης.
   Ούτε το CURRENT είναι «live»: η ετικέτα μένει «τελευταία διαθέσιμη φόρτιση EFAS». */
export const EFAS_LATENCY_DAYS = 6;

/* CAMS — ΠΡΟΓΝΩΣΗ ΣΚΟΝΗΣ ΚΑΙ ΚΑΠΝΟΥ (live-data Phase 6 μέσω ADS, owner 2026-09-14). Ένας κύκλος την ημέρα, βάση 00:00 UTC·
   εγγυημένη διαθεσιμότητα ολόκληρου του ορίζοντα (49–96 h) ως 10:00 UTC — αυτολεξεί από την τεκμηρίωση CAMS Regional. Μια
   πρόγνωση μένει «πρόσφατη» ως τη στιγμή που ΠΡΕΠΕΙ να υπάρχει η επόμενη (βάση + 24 h + 10 h)· μετά λέγεται ΠΑΛΙΑ με τη βάση
   της, όσα βήματα κι αν έχει μπροστά. */
export const CAMS_AQ_GUARANTEED_H = 10;
export const CAMS_AQ_STALE_AFTER_H = 24 + CAMS_AQ_GUARANTEED_H;

export type FreshnessProduct =
  | 'openmeteo_icon_eu' | 'copernicus_medsea_my' | 'copernicus_sst_nrt' | 'official_diavgeia'
  | 'copernicus_wav_anfc' | 'sentinel2_l2a_tci' | 'copernicus_hr_oc_nrt' | 'efas_historical' | 'cams_europe_aq_forecast';

/**
 * Ο ΠΙΝΑΚΑΣ ΤΗΣ ΠΟΛΙΤΙΚΗΣ. Κάθε γραμμή: τι μετρά το ρολόι, πόσο συχνά δημοσιεύει η πηγή, ποιο
 * είναι το όριο και από πού τεκμηριώνεται. Ένα προϊόν εκτός πίνακα δεν έχει κανόνα — και
 * `policyFor()` σπάει αντί να του δανείσει τον κανόνα άλλης πηγής.
 */
export const FRESHNESS_POLICY: Readonly<Record<FreshnessProduct, {
  clock: string; cadence: string; rule: string; evidence: string;
}>> = {
  openmeteo_icon_eu: {
    clock: 'run του μοντέλου πίσω από την πρόταση του καιρού',
    cadence: 'νέο run κάθε έξι ώρες (σε αυτό έγινε η δοκιμή)· λήψη με το `live-refresh.yml`',
    rule: `CURRENT < ${WEATHER_STALE_AFTER_H} h από το run · STALE μετά, με την ώρα του run · UNAVAILABLE χωρίς αρχείο`,
    evidence: 'docs/50 D-62 · tools/conclusions/rules.py · data/derived/weather_forecast.json',
  },
  copernicus_medsea_my: {
    clock: 'νεότερη ημέρα (DAILY_AGGREGATE) του αρχείου ως προς το build',
    cadence: 'μηνιαία επέκταση interim ενός μήνα, «reaching one month before present»',
    rule: `CURRENT ≤ ${MEDSEA_STALE_AFTER_DAYS} ημέρες (${MEDSEA_INTERIM_HORIZON_DAYS} ορίζοντας + ${MEDSEA_EXTENSION_DAYS} κύκλος) · STALE μετά`,
    evidence: 'docs/70 §7.2 (E-06) · tools/copernicus/check_interim.py · data/catalog/sources.json copernicus-medsea-phy/-bgc',
  },
  copernicus_sst_nrt: {
    clock: 'παράδοση του αρχείου της ζητούμενης ημέρας · έγκυρη ανάκτηση στο pixel',
    cadence: 'ημερήσιο NRT — καθυστέρηση δημοσίευσης μη καταγεγραμμένη',
    rule: `παραδόθηκε + έγκυρη ⇒ CURRENT · παραδόθηκε χωρίς έγκυρη ⇒ NO_CURRENT_OBSERVATION · δεν παραδόθηκε ⇒ STALE (για την πρόταση: νεότερη ημέρα > ${SEA_STALE_AFTER_D} ημέρες)`,
    evidence: 'data/catalog/sources.json copernicus-sst · docs/70 §3.4 · docs/24 §2.19',
  },
  official_diavgeia: {
    clock: '(α) synced_at — υγεία εισαγωγής · (β) τελευταία απόφαση ανά ζώνη — καθεστώς',
    cadence: 'κατά συμβάν (αποφάσεις) · συγχρονισμός με script',
    rule: `(α) > ${OFFICIAL_SYNC_NOTICE_DAYS} ημέρες ⇒ ειδοποίηση μόνο · (β) days_since_latest_decision > stale_threshold_days ⇒ ζώνη ΠΑΛΙΟ`,
    evidence: 'owner 2026-09-13 production closure · data/derived/zone_status.json · tools/import/build_zone_status.py',
  },
  copernicus_wav_anfc: {
    clock: 'ώρα λήψης του αρχείου πρόγνωσης (fetched_at) · ώρα ισχύος του βήματος που δείχνεται',
    cadence: 'ωριαία βήματα πρόγνωσης· λήψη με script (δύο κύκλοι ημερησίως κατά το brief, μη επαληθευμένο)',
    rule: `CURRENT αν λήψη ≤ ${WAVE_FORECAST_STALE_AFTER_HOURS} h ΚΑΙ βήμα εντός ±${WAVE_STEP_TOLERANCE_HOURS} h · STALE αλλιώς (με ώρα λήψης) · UNAVAILABLE χωρίς αρχείο`,
    evidence: 'owner 2026-09-14 live-data Phase 2 · tools/copernicus/fetch_waves.py · data/derived/waves_copernicus.json',
  },
  sentinel2_l2a_tci: {
    clock: 'ώρα λήψης (acquired_at) της επιλεγμένης εικόνας ως προς τη στιγμή του build και ξανά της ανάγνωσης',
    cadence: 'datatakes που καλύπτουν όλο το κουτί κάθε λίγες ημέρες· τα σύννεφα αφαιρούν λήψεις· λήψη με script',
    rule: `CURRENT ≤ ${SENTINEL2_RECENT_DAYS} ημέρες από τη λήψη · STALE μετά (με ημερομηνία λήψης) · UNAVAILABLE χωρίς δεκτή εικόνα`,
    evidence: 'owner 2026-09-14 live-data Phase 4 · tools/sentinel2/fetch_s2_latest.py · data/derived/sentinel2_latest.json',
  },
  copernicus_hr_oc_nrt: {
    clock: '(α) η νεότερη ημέρα που έχει παραδώσει ο παραγωγός στο αντίγραφό μας · (β) η ημέρα της τελευταίας έγκυρης παρατήρησης',
    cadence: `ημερήσιο L3 NRT· έγκυρα pixel μόνο σε ημέρες διέλευσης Sentinel-2 χωρίς σύννεφα· καθυστέρηση παραγωγού έως ${HR_OC_LATENCY_DAYS} ημέρες· λήψη με script`,
    rule: `(α) παλαιότερη από ${HR_OC_LATENCY_DAYS + 1} ημέρες ⇒ STALE · αλλιώς (β) ≤ ${SENTINEL2_RECENT_DAYS} ημέρες ⇒ CURRENT · αλλιώς NO_CURRENT_OBSERVATION (παραδόθηκε, καμία έγκυρη παρατήρηση — όχι μηδέν) · τίποτα ⇒ UNAVAILABLE`,
    evidence: 'owner 2026-09-14 live-data Phase 5 · tools/analysis/hr_latest_view.py · data/derived/hr_ocean_colour_latest.json',
  },
  efas_historical: {
    clock: 'η τελευταία ΠΛΗΡΗΣ ημέρα (τέσσερα εξάωρα) στο αντίγραφό μας, ως προς τη στιγμή του build',
    cadence: `EWDS efas-historical v5.0: ημερήσια ενημέρωση, καθυστέρηση ${EFAS_LATENCY_DAYS} ημερών κατά την περιγραφή του dataset· όχι ροή· λήψη με script`,
    rule: `ηλικία ≤ ${EFAS_LATENCY_DAYS + 3} ημέρες ⇒ CURRENT ως «τελευταία διαθέσιμη», ποτέ «live» · STALE μετά (με την ημέρα) · καμία πλήρης ημέρα ⇒ UNAVAILABLE — ποτέ «όχι αυξημένη»`,
    evidence: 'owner 2026-09-14 live-data Phase 7 · tools/efas/efas_forcing_latest.py · data/derived/efas_forcing_latest.json · docs/24 §2.110',
  },
  cams_europe_aq_forecast: {
    clock: 'η βάση της πρόγνωσης (00:00 UTC της ημέρας κύκλου) ως προς τη στιγμή του build — όχι η ώρα λήψης, όχι το βήμα',
    cadence: `ένας κύκλος την ημέρα, ορίζοντας 0–96 h ωριαία· ολόκληρος εγγυημένα διαθέσιμος ως ${CAMS_AQ_GUARANTEED_H}:00 UTC· λήψη με script`,
    rule: `βάση ≤ ${CAMS_AQ_STALE_AFTER_H} h ⇒ CURRENT (ως την εγγυημένη ώρα του επόμενου κύκλου) · STALE μετά (με τη βάση) · χωρίς αρχείο ⇒ UNAVAILABLE`,
    evidence: 'owner 2026-09-14 live-data Phase 6 · CAMS Regional documentation (ECMWF Confluence, 2026-03-16) · tools/cams/cams_air_forecast.py · docs/24 §2.111',
  },
};

/**
 * (10) Πρόγνωση CAMS σκόνης/καπνού. ΕΝΑ ρολόι: η βάση του κύκλου. Μια πρόγνωση που κατέβηκε σήμερα αλλά έχει βάση προχθές
 * είναι ΠΑΛΙΑ· και το ότι έχει βήματα «για τώρα» δεν την κάνει πρόσφατη. Βάση μετά το build σπάει.
 */
export function camsForecastAvailability(a: { baseTime: string | null | undefined }, now: Date): AvailabilityVerdict {
  if (!validIso(a.baseTime)) return { value: 'UNAVAILABLE', reason: 'δεν υπάρχει αρχείο πρόγνωσης CAMS' };
  const base = a.baseTime as string;
  const ageH = (now.getTime() - Date.parse(base)) / HOUR_MS;
  if (ageH < 0) throw new Error('freshness: βάση πρόγνωσης CAMS μετά τη στιγμή του build — αντιφατική είσοδος');
  return ageH <= CAMS_AQ_STALE_AFTER_H ? { value: 'CURRENT', asOf: base } : { value: 'STALE', asOf: base };
}

/**
 * (9) Φόρτιση EFAS του Αξιού. ΕΝΑ ρολόι: η τελευταία πλήρης ημέρα. Η κατάσταση (πάνω / όχι πάνω από τη βάση) ΔΕΝ είναι
 * διαθεσιμότητα και δεν περνά από εδώ — απουσία ημέρας ⇒ UNAVAILABLE, ποτέ «όχι αυξημένη». Ημέρα μετά το build σπάει.
 */
export function efasForcingAvailability(a: { lastCompleteDay: string | null | undefined }, now: Date): AvailabilityVerdict {
  if (!validIso(a.lastCompleteDay)) return { value: 'UNAVAILABLE', reason: 'καμία πλήρης ημέρα EFAS στο αντίγραφό μας' };
  const day = a.lastCompleteDay as string;
  const ageD = (now.getTime() - Date.parse(day)) / DAY_MS;
  if (ageD < 0) throw new Error('freshness: ημέρα EFAS μετά τη στιγμή του build — αντιφατική είσοδος');
  return ageD <= EFAS_LATENCY_DAYS + 3 ? { value: 'CURRENT', asOf: day } : { value: 'STALE', asOf: day };
}

/**
 * (8) Χρώμα νερού 100 m. ΔΥΟ ΑΠΟΥΣΙΕΣ ΠΟΥ ΔΕΝ ΜΟΙΑΖΟΥΝ, όπως στο (4):
 *   • το αντίγραφό μας είναι πίσω από τον παραγωγό (δεν ξανατρέξαμε τη λήψη)       ⇒ STALE, ως την τελευταία παράδοση
 *   • το προϊόν ήρθε, αλλά καμία έγκυρη παρατήρηση για πάνω από SENTINEL2_RECENT_DAYS
 *     (χωρίς διέλευση, σύννεφο, μάσκες)                                           ⇒ NO_CURRENT_OBSERVATION — ποτέ μηδέν
 * Η ημέρα της εικόνας δεν μπορεί να είναι μετά την τελευταία παράδοση — αντιφατική είσοδος σπάει.
 */
export function oceanColourAvailability(
  a: { imageDay: string | null | undefined; deliveredLastDay: string | null | undefined }, now: Date,
): AvailabilityVerdict {
  if (!validIso(a.deliveredLastDay)) return { value: 'UNAVAILABLE', reason: 'δεν έχει κατέβει το προϊόν χρώματος νερού 100 m' };
  const delivered = a.deliveredLastDay as string;
  const img = validIso(a.imageDay) ? (a.imageDay as string) : null;
  if (img && Date.parse(img) > Date.parse(delivered)) {
    throw new Error('freshness: παρατήρηση μετά την τελευταία παραδομένη ημέρα — αντιφατική είσοδος');
  }
  const ageD = (iso: string) => (now.getTime() - Date.parse(iso)) / (24 * 3_600_000);
  if (ageD(delivered) > HR_OC_LATENCY_DAYS + 1) return { value: 'STALE', asOf: delivered };
  if (img && ageD(img) <= SENTINEL2_RECENT_DAYS) return { value: 'CURRENT', asOf: img };
  return { value: 'NO_CURRENT_OBSERVATION', asOf: delivered };
}

/**
 * (7) Εικόνα Sentinel-2. Το ρολόι είναι η ΩΡΑ ΛΗΨΗΣ, όχι η ώρα που κατέβηκε το αρχείο: μια παλιά εικόνα που
 * κατέβηκε σήμερα είναι παλιά εικόνα. Χωρίς ώρα λήψης ⇒ UNAVAILABLE — ποτέ «κενός κόλπος».
 */
export function imageryAvailability(a: { acquiredAt: string | null | undefined }, now: Date): AvailabilityVerdict {
  if (!validIso(a.acquiredAt)) return { value: 'UNAVAILABLE', reason: 'δεν υπάρχει δεκτή εικόνα Sentinel-2' };
  const ageD = (now.getTime() - Date.parse(a.acquiredAt as string)) / (24 * 3_600_000);
  return ageD <= SENTINEL2_RECENT_DAYS ? { value: 'CURRENT', asOf: a.acquiredAt as string } : { value: 'STALE', asOf: a.acquiredAt as string };
}

export function policyFor(product: string) {
  if (!(product in FRESHNESS_POLICY)) {
    throw new Error(`freshness: προϊόν «${product}» χωρίς πολιτική — δεν δανείζεται κανόνα άλλης πηγής`);
  }
  return FRESHNESS_POLICY[product as FreshnessProduct];
}

/**
 * Η απόφαση διαθεσιμότητας, στο σχήμα του `<Badge kind="availability">` (`badge.ts`). Κανένα
 * πεδίο τιμής: η ετυμηγορία δεν κουβαλά ποτέ αριθμό, άρα δεν μπορεί να γίνει «0».
 */
export type AvailabilityVerdict =
  | { value: 'CURRENT'; asOf?: string }
  | { value: 'STALE'; asOf: string }
  | { value: 'UNAVAILABLE'; reason: string }
  | { value: 'NO_CURRENT_OBSERVATION'; asOf: string };

const validIso = (s: string | null | undefined): s is string => !!s && !Number.isNaN(Date.parse(s));
const isNum = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);

/** (2) Πρόγνωση καιρού. Κρίνεται το run, όχι η λήψη: ένα παλιό run που κατέβηκε τώρα είναι παλιό. */
export function weatherRunAvailability(a: { runAt: string | null | undefined }, now: Date): AvailabilityVerdict {
  if (!validIso(a.runAt)) return { value: 'UNAVAILABLE', reason: 'δεν υπάρχει αρχείο πρόγνωσης καιρού' };
  const run = a.runAt as string;
  const ageH = (now.getTime() - Date.parse(run)) / HOUR_MS;
  if (ageH < 0) throw new Error('freshness: run πρόγνωσης μετά τη στιγμή του build — αντιφατική είσοδος');
  return ageH < WEATHER_STALE_AFTER_H ? { value: 'CURRENT', asOf: run } : { value: 'STALE', asOf: run };
}

/**
 * (4) Δορυφορική θερμοκρασία πίσω από την πρόταση της θάλασσας. `lastDay` = η νεότερη ημέρα που παραδόθηκε· `seen` = υπήρξε καθαρή
 * λήψη μέσα στο όριο, δηλαδή η πρόταση μιλά. Οι δύο απουσίες μένουν χωριστές: δεν ήρθε αρχείο ⇒ STALE, ήρθε με σύννεφα ⇒
 * NO_CURRENT_OBSERVATION.
 */
export function seaSurfaceAvailability(a: { lastDay: string | null | undefined; seen: boolean }, now: Date): AvailabilityVerdict {
  if (!validIso(a.lastDay)) return { value: 'UNAVAILABLE', reason: 'δεν έχουν έρθει δορυφορικές θερμοκρασίες' };
  const day = a.lastDay as string;
  const ageD = Math.floor((Date.parse(now.toISOString().slice(0, 10)) - Date.parse(day.slice(0, 10))) / DAY_MS);
  if (ageD < 0) throw new Error('freshness: δορυφορική ημέρα μετά τη στιγμή του build — αντιφατική είσοδος');
  if (ageD > SEA_STALE_AFTER_D) return { value: 'STALE', asOf: day };
  return a.seen ? { value: 'CURRENT', asOf: day } : { value: 'NO_CURRENT_OBSERVATION', asOf: day };
}

/**
 * (3) Ημερήσιο μοντέλο — MEDSEA `*_my_*` με interim. `latestDay` = η νεότερη ημέρα με τιμή στο
 * αρχείο (ISO ημερομηνία, UTC). Η ημέρα ταξιδεύει ΠΑΝΤΑ ως `asOf`: μια ημερήσια τιμή χωρίς ημέρα
 * διαβάζεται «σήμερα».
 */
export function dailyModelAvailability(latestDay: string | null | undefined, now: Date): AvailabilityVerdict {
  if (!validIso(latestDay)) return { value: 'UNAVAILABLE', reason: 'το αρχείο του μοντέλου δεν έχει ημέρα με τιμή' };
  const ageDays = Math.floor((now.getTime() - Date.parse(latestDay)) / DAY_MS);
  return ageDays > MEDSEA_STALE_AFTER_DAYS ? { value: 'STALE', asOf: latestDay } : { value: 'CURRENT', asOf: latestDay };
}

/**
 * (4) Δορυφόρος — SST NRT.
 * @param day              η ημέρα που ζητά η σελίδα (ISO). Ο caller την ορίζει ρητά — βλ. κεφαλίδα.
 * @param lastDeliveredDay η νεότερη ημέρα για την οποία η αλυσίδα παρέδωσε αρχείο, ΑΝΕΞΑΡΤΗΤΑ από
 *                         το αν το pixel είχε έγκυρη ανάκτηση· null = τίποτα δεν παραδόθηκε.
 * @param validRetrieval   έγκυρη ανάκτηση στο pixel για την `day` (μετά από μάσκες σύννεφου/βροχής/ποιότητας).
 */
export function satelliteAvailability(s: {
  day: string; lastDeliveredDay: string | null | undefined; validRetrieval: boolean;
}): AvailabilityVerdict {
  if (!validIso(s.day)) throw new Error(`freshness: άκυρη ζητούμενη ημέρα «${s.day}»`);
  const delivered = validIso(s.lastDeliveredDay) && Date.parse(s.lastDeliveredDay) >= Date.parse(s.day);
  if (!delivered) {
    if (s.validRetrieval) throw new Error('freshness: έγκυρη ανάκτηση για ημέρα που δεν παραδόθηκε — αντιφατική είσοδος');
    return validIso(s.lastDeliveredDay)
      ? { value: 'STALE', asOf: s.lastDeliveredDay }
      : { value: 'UNAVAILABLE', reason: 'η αλυσίδα του δορυφορικού προϊόντος δεν έχει παραδώσει αρχείο' };
  }
  // Παραδόθηκε. Η απουσία ανάκτησης είναι σύννεφο/βροχή/μάσκα — η πηγή λειτουργεί, και ΔΕΝ είναι 0.
  return s.validRetrieval ? { value: 'CURRENT', asOf: s.day } : { value: 'NO_CURRENT_OBSERVATION', asOf: s.day };
}

/** Τα πεδία του ρολογιού (β) μιας ζώνης — δομικός τύπος, ώστε το module να μη φέρει imports. */
export type ZoneDecisionClock = { latest_decision_date: string; days_since_latest_decision: number };

/**
 * (5β) Είναι το διοικητικό αρχείο ΑΥΤΗΣ της ζώνης παλιό; Μόνο ο κανόνας ηλικίας απόφασης της ζώνης.
 * Κατώφλι από το `zone_status.json` (`stale_threshold_days`)· άκυρο κατώφλι ή ηλικία σπάει το build
 * αντί να κρίνει σιωπηλά «όχι παλιό».
 */
export function officialZoneRecordOld(z: ZoneDecisionClock, thresholdDays: number): boolean {
  if (!isNum(thresholdDays) || thresholdDays <= 0) {
    throw new Error(`zone_status.json: άκυρο stale_threshold_days «${String(thresholdDays)}»`);
  }
  if (!isNum(z.days_since_latest_decision) || z.days_since_latest_decision < 0) {
    throw new Error(`zone_status.json: άκυρο days_since_latest_decision «${String(z.days_since_latest_decision)}»`);
  }
  return z.days_since_latest_decision > thresholdDays;
}

/**
 * (5β) Η ετικέτα διαθεσιμότητας ΤΟΥ ΚΑΘΕΣΤΩΤΟΣ (αρχική, κάρτα 1): ΠΡΟΣΦΑΤΟ ως την πιο πρόσφατη
 * απόφαση του αρχείου. Δεν δέχεται `synced_at` — το ρολόι (α) δεν έχει διαδρομή εδώ.
 * Γιατί δεν γίνεται ποτέ STALE από το ρολόι (β): η ηλικία μετριέται ως προς το `as_of`, άρα η
 * νεότερη απόφαση έχει ηλικία 0 εξ ορισμού· το «παλιό» σημαίνεται ΑΝΑ ΖΩΝΗ, ονομαστικά.
 */
export function officialStatusAvailability(asOf: string): AvailabilityVerdict {
  if (!validIso(asOf)) throw new Error(`zone_status.json: άκυρο as_of «${asOf}»`);
  return { value: 'CURRENT', asOf };
}

/**
 * (5α) Υγεία εισαγωγής. Επιστρέφει ΜΟΝΟ αν χρειάζεται ειδοποίηση — κανένα πεδίο καθεστώτος ή
 * διαθεσιμότητας, ώστε να μην μπορεί να καταλήξει σε badge ζώνης.
 */
export function officialSyncNotice(syncedAt: string, now: Date): { ageDays: number; notice: boolean } {
  if (!validIso(syncedAt)) throw new Error(`zone_status.json: άκυρο synced_at «${syncedAt}»`);
  const ageDays = (now.getTime() - Date.parse(syncedAt)) / DAY_MS;
  return { ageDays, notice: ageDays > OFFICIAL_SYNC_NOTICE_DAYS };
}

/**
 * (6) Αρχείο πρόγνωσης κυμάτων. `fetchedAt` = πότε κατέβηκε· `stepValidAt` = η ώρα ισχύος του βήματος που
 * δείχνεται. Μια πρόγνωση που κατέβηκε χθες ΔΕΝ γίνεται «πρόσφατη» επειδή έχει βήμα για τώρα.
 * `bulletinAt` = το δελτίο του μοντέλου, και αυτή είναι η ημερομηνία που γράφεται: κάθε πρωί κατεβαίνει το
 * χθεσινό δελτίο των 12:00, άρα η ημέρα της λήψης θα το έδειχνε μία ημέρα νεότερο απ' ό,τι είναι.
 */
export function forecastArtefactAvailability(
  a: { bulletinAt: string | null | undefined; fetchedAt: string | null | undefined; stepValidAt: string | null | undefined },
  now: Date,
): AvailabilityVerdict {
  if (!validIso(a.fetchedAt) || !validIso(a.bulletinAt)) return { value: 'UNAVAILABLE', reason: 'δεν υπάρχει αρχείο πρόγνωσης' };
  const ageH = (now.getTime() - Date.parse(a.fetchedAt)) / HOUR_MS;
  const stepOk = validIso(a.stepValidAt)
    && Math.abs(now.getTime() - Date.parse(a.stepValidAt)) / HOUR_MS <= WAVE_STEP_TOLERANCE_HOURS;
  return ageH <= WAVE_FORECAST_STALE_AFTER_HOURS && stepOk
    ? { value: 'CURRENT', asOf: a.bulletinAt }
    : { value: 'STALE', asOf: a.bulletinAt };
}
