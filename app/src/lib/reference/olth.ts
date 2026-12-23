/**
 * Μετρήσεις ΟΛΘ (Οργανισμός Λιμένος Θεσσαλονίκης) από το data/curated/observations.csv.
 *
 * ΓΙΑΤΙ ΥΠΑΡΧΕΙ: είναι τα πρώτα ΠΡΑΓΜΑΤΙΚΑ δεδομένα που δείχνει το dashboard — **21 δειγματοληψίες
 * σε 10 χρόνια (2014–2024)**, επίσημες εργαστηριακές αναλύσεις μέσα στο λιμάνι. Δεν είναι δικές μας
 * μετρήσεις και δεν περνούν από κανέναν δείκτη: εμφανίζονται όπως είναι, με το qc τους (docs/21 §4.5).
 *
 * Η ΔΙΑΤΥΠΩΣΗ ΕΙΝΑΙ ΜΙΑ (docs/24 §7.1 A1–A3, §1.3 N1): «δειγματοληψίες», ποτέ «χρόνια μετρήσεων».
 * Είκοσι μία ημέρες δειγματοληψίας σε δέκα χρόνια δεν είναι χρονοσειρά. Το πλήθος μετριέται εδώ
 * (`summary.campaigns`) και η σελίδα το διαβάζει — δεν γράφεται νούμερο με το χέρι πουθενά.
 *
 * ΔΙΑΒΑΖΕΤΑΙ ΣΤΟ BUILD, όχι στον browser: η σελίδα είναι static και το CSV ψήνεται στο HTML.
 * Το app διαβάζει ΜΟΝΟ από data/curated/ και data/derived/ (docs/80 §2) — ποτέ raw/ ή external/.
 *
 * ΚΑΝΟΝΕΣ ΠΟΥ ΤΗΡΟΥΝΤΑΙ ΕΔΩ:
 *  - Censored τιμή («<» όριο ανίχνευσης) ΔΕΝ είναι αριθμός: value = null, ποτέ 0 ούτε το όριο (docs/80 Α4).
 *  - Το qc σημαίνει, δεν σβήνει: οι 16 «αδύνατες» τιμές DO μένουν, με qc='suspect' (docs/80 §4.1).
 *  - Δεν εφευρίσκονται συντεταγμένες: όπου η έκθεση δεν δίνει θέση, τα lat/lon μένουν κενά.
 *  - **Από 2026-09-07 (D1 → C5) οι συντεταγμένες ΕΜΦΑΝΙΖΟΝΤΑΙ** στο `/history`, με τον όρο του
 *    docs/24 §2.6: μόνο πάνω στο `station_key`, ποτέ στο `station_id`, μόνο για τις γραμμές που το
 *    έχουν, ποτέ με `coord_status='refuted_outlier'`. Ο μοναδικός δρόμος προς την οθόνη είναι η
 *    `stationSites()` παρακάτω — καμία σελίδα δεν διαβάζει τα ωμά `lat`/`lon`.
 *  - Ό,τι δεν αναγνωρίζεται (άγνωστο qc, μη αριθμητική τιμή, στήλη που λείπει) σπάει το build
 *    με μήνυμα — δεν σιωπά (docs/80 §6, κανόνας 2).
 */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

export type Qc = 'ok' | 'suspect' | 'bad' | 'unknown';
const QC_VALUES: readonly Qc[] = ['ok', 'suspect', 'bad', 'unknown'];

/** Μία γραμμή του ενιαίου σχήματος (docs/80 §4) — μόνο τα πεδία που χρειάζεται η σελίδα. */
export interface OlthRow {
  station_id: string;
  station_label: string;
  /** ISO ημερομηνία με time_precision = day: «κάποια στιγμή της ημέρας», ΟΧΙ μεσάνυχτα. */
  time: string;
  parameter: string;
  /** null όταν censored ή κενό — ποτέ δεν μαντεύεται. */
  value: number | null;
  unit: string;
  censor: string;
  detection_limit: string;
  qc: Qc;
  method: string;
  licence: string;
  source_file: string;
  retrieved_at: string;
  /**
   * Η ΤΑΥΤΟΤΗΤΑ του σταθμού — S_1_2 / S_5_6 / S_KRIP / S_BREAK.
   * ΠΡΟΣΟΧΗ: το `station_id` (olth-1…4) είναι η ΣΕΙΡΑ στην έκθεση και η διάταξη αλλάζει πέντε
   * φορές στα 2014–2016 (tools/analysis/FINDINGS_pdf.md §1). Κάθε ανάλυση ή εμφάνιση «ανά
   * σταθμό» δουλεύει σε ΑΥΤΟ. Κενό όταν η ταύτιση δεν ήταν μοναδική — ποτέ εικασία.
   */
  station_key: string;
  station_label_canonical: string;
  /** Γιατί το station_key είναι κενό, όταν είναι: unmatched | report_gives_no_location. */
  station_key_source: string;
  /** Κενά όταν η έκθεση δεν δίνει συντεταγμένες ή όταν η τιμή απορρίφθηκε ως outlier. */
  lat: string;
  lon: string;
  /** dms_template_repeat | packed_crosschecked | single_encoding. Ποτέ refuted_outlier εδώ. */
  coord_status: string;
}

/** Ό,τι χρειάζεται ένα διάγραμμα ή ένας πίνακας: πότε, πού, πόσο, με τι σημαία. */
export interface OlthValue {
  time: string;
  station_id: string;
  value: number | null;
  qc: Qc;
  censor: string;
}

// app/src/lib/reference → ../../../../ = ρίζα του repo.
const CSV = fileURLToPath(new URL('../../../../data/curated/observations.csv', import.meta.url));

/** RFC-4180 γραμμή: εισαγωγικά γύρω από πεδία με κόμμα (π.χ. station_label), «""» = ένα εισαγωγικό. */
export function parseCsvLine(line: string): string[] {
  const out: string[] = [];
  let cur = '';
  let quoted = false;
  for (let i = 0; i < line.length; i++) {
    const c = line[i];
    if (quoted) {
      if (c === '"') {
        if (line[i + 1] === '"') { cur += '"'; i++; } else quoted = false;
      } else cur += c;
    } else if (c === '"') quoted = true;
    else if (c === ',') { out.push(cur); cur = ''; }
    else cur += c;
  }
  out.push(cur);
  return out;
}

function load(): OlthRow[] {
  // Χωρίς try/catch: αν λείπει το curated CSV, η σελίδα /history δεν έχει νόημα — το build πρέπει να σπάσει.
  const text = readFileSync(CSV, 'utf8');
  const lines = text.split(/\r?\n/).filter((l) => l.trim() !== '');
  const cols = parseCsvLine(lines[0]);
  const col = (name: string) => {
    const i = cols.indexOf(name);
    if (i < 0) throw new Error(`observations.csv: λείπει η στήλη «${name}»`);
    return i;
  };
  const I = {
    source: col('source'), station_id: col('station_id'), station_label: col('station_label'),
    time: col('time'), parameter: col('parameter'), value: col('value'), unit: col('unit'),
    censor: col('censor'), detection_limit: col('detection_limit'), qc: col('qc'), method: col('method'),
    licence: col('licence'), source_file: col('source_file'), retrieved_at: col('retrieved_at'),
    station_key: col('station_key'), station_label_canonical: col('station_label_canonical'),
    station_key_source: col('station_key_source'), lat: col('lat'), lon: col('lon'),
    coord_status: col('coord_status'),
  };

  const rows: OlthRow[] = [];
  for (let n = 1; n < lines.length; n++) {
    const c = parseCsvLine(lines[n]);
    if (c[I.source] !== 'olth') continue;
    const censor = c[I.censor].trim();
    const raw = c[I.value].trim();
    // Censored ⇒ null, ακόμη κι αν κάποιος γράψει αριθμό στη στήλη — το όριο δεν είναι μέτρηση.
    let value: number | null = null;
    if (!censor && raw !== '') {
      value = Number(raw);
      if (Number.isNaN(value)) throw new Error(`observations.csv γραμμή ${n + 1}: μη αριθμητική τιμή «${raw}»`);
    }
    const qc = c[I.qc].trim() as Qc;
    if (!QC_VALUES.includes(qc)) throw new Error(`observations.csv γραμμή ${n + 1}: άγνωστο qc «${qc}»`);
    rows.push({
      station_id: c[I.station_id], station_label: c[I.station_label], time: c[I.time],
      parameter: c[I.parameter], value, unit: c[I.unit], censor, detection_limit: c[I.detection_limit],
      qc, method: c[I.method], licence: c[I.licence], source_file: c[I.source_file],
      retrieved_at: c[I.retrieved_at],
      station_key: c[I.station_key], station_label_canonical: c[I.station_label_canonical],
      station_key_source: c[I.station_key_source],
      lat: c[I.lat], lon: c[I.lon], coord_status: c[I.coord_status],
    });
  }
  return rows;
}

const uniqSorted = (xs: string[]) => Array.from(new Set(xs)).sort();

/** Όλες οι γραμμές ΟΛΘ, με τη σειρά του CSV. */
export const rows: readonly OlthRow[] = load();

/** Ημερομηνίες δειγματοληψίας, αύξουσα σειρά (ISO, άρα η αλφαβητική είναι και χρονολογική). */
export const campaigns: readonly string[] = uniqSorted(rows.map((r) => r.time));

/**
 * Αναγνωριστικά σταθμών (olth-1 … olth-4) — **ΣΕΙΡΑ ΣΤΗΝ ΕΚΘΕΣΗ, ΟΧΙ ΤΑΥΤΟΤΗΤΑ**.
 * Δεν παίρνει ποτέ συντεταγμένη και δεν μπαίνει ποτέ σε per-station όψη: γι' αυτό υπάρχει η
 * `stationSites()`, που κλειδώνει πάνω στο `station_key` (docs/24 §2.6, όρος 2026-09-07).
 */
export const stations: readonly string[] = uniqSorted(rows.map((r) => r.station_id));

/** Παράμετροι που εμφανίζονται στο CSV (canonical keys του docs/80 §4). */
export const parameters: readonly string[] = uniqSorted(rows.map((r) => r.parameter));

/** Τιμές μιας παραμέτρου, ταξινομημένες κατά χρόνο και σταθμό. Κρατούν qc και censor. */
export function values(parameter: string): OlthValue[] {
  return rows
    .filter((r) => r.parameter === parameter)
    .map(({ time, station_id, value, qc, censor }) => ({ time, station_id, value, qc, censor }))
    .sort((a, b) => a.time.localeCompare(b.time) || a.station_id.localeCompare(b.station_id));
}

/** Η μονάδα όπως γράφεται στο CSV (π.χ. «µg/L (από mg/L ×1000)») — η πρώτη που εμφανίζεται. */
export function unitOf(parameter: string): string {
  return rows.find((r) => r.parameter === parameter)?.unit ?? '';
}

/** Μέθοδοι ανάλυσης μιας παραμέτρου σε μια δειγματοληψία (κενές μένουν έξω). */
export function methodsOf(parameter: string, time: string): string[] {
  return uniqSorted(
    rows.filter((r) => r.parameter === parameter && r.time === time && r.method.trim() !== '').map((r) => r.method),
  );
}

export interface StationLabel { label: string; campaigns: string[] }

/**
 * Ονομασίες σταθμών, όπως τις δίνουν οι εκθέσεις — μαζί με τις δειγματοληψίες όπου εμφανίζονται.
 * Οι περισσότερες εκθέσεις δίνουν μόνο αριθμό· όπου υπάρχουν ονόματα, δεν συμπίπτουν πάντα
 * μεταξύ ετών. Το δείχνουμε, δεν το «διορθώνουμε».
 */
export function stationLabels(): Record<string, StationLabel[]> {
  const out: Record<string, StationLabel[]> = {};
  for (const s of stations) {
    const byLabel = new Map<string, Set<string>>();
    for (const r of rows) {
      if (r.station_id !== s || r.station_label.trim() === '') continue;
      if (!byLabel.has(r.station_label)) byLabel.set(r.station_label, new Set());
      byLabel.get(r.station_label)!.add(r.time);
    }
    out[s] = Array.from(byLabel, ([label, c]) => ({ label, campaigns: Array.from(c).sort() }))
      .sort((a, b) => a.campaigns[0].localeCompare(b.campaigns[0]));
  }
  return out;
}

/** Μήνας 1–12 από ISO ημερομηνία — από το string, όχι από Date, για να μην μετακινηθεί από timezone. */
export function monthOf(time: string): number {
  return Number(time.slice(5, 7));
}

/** Ημέρα του μήνα 1–31, ομοίως από το string. */
export function dayOf(time: string): number {
  return Number(time.slice(8, 10));
}

/** Σύνοψη για την κεφαλίδα της σελίδας — όλα μετρημένα από το CSV, τίποτα γραμμένο με το χέρι. */
export const summary = {
  rows: rows.length,
  campaigns: campaigns.length,
  stations: stations.length,
  parameters: parameters.length,
  first: campaigns[0],
  last: campaigns[campaigns.length - 1],
  suspect: rows.filter((r) => r.qc === 'suspect').length,
  censored: rows.filter((r) => r.censor !== '').length,
  licence: uniqSorted(rows.map((r) => r.licence)).join(' · '),
  /** Πίνακας, όχι string: με δεύτερη εισαγωγή ΟΛΘ γίνονται δύο ημερομηνίες και η σελίδα τις δείχνει όλες. */
  retrievedAt: uniqSorted(rows.map((r) => r.retrieved_at)),
  sourceFiles: uniqSorted(rows.map((r) => r.source_file)),
};

// ---------------------------------------------------------------------------
// Per-station όψη — ο ΜΟΝΟΣ δρόμος από το CSV στην οθόνη (docs/24 §2.6, όρος 2026-09-07)
// ---------------------------------------------------------------------------
//
// Η απαγόρευση του §2.6 ίσχυε όσο η ταυτότητα του σταθμού ήταν άγνωστη. Από το D1 υπάρχει το
// `station_key`. Ο όρος που την αντικατέστησε μεταφράζεται εδώ σε κώδικα, ώστε να ΣΠΑΕΙ το build
// αντί να παρασυρθεί μια σελίδα:
//   1. Το κλειδί είναι το `station_key`. Το `station_id` δεν υπάρχει καν στον τύπο `StationSite`.
//   2. Καμία `refuted_outlier` συντεταγμένη δεν φτάνει στην οθόνη — ούτε ως εναλλακτική.
//   3. Μόνο οι γραμμές που έχουν `station_key`· οι υπόλοιπες μετριούνται στο `unkeyed` και
//      λέγονται ρητά, δεν σιωπούν.

export interface LatLon { lat: number; lon: number }

/** Μέση ακτίνα Γης (IUGG, WGS84) σε μέτρα — για haversine σε κλίμακα λίγων km. */
export const EARTH_RADIUS_M = 6_371_008.8;

/** Απόσταση δύο σημείων σε μέτρα (haversine). Χωρίς προβολή: οι αποστάσεις της σελίδας είναι ≤ 30 km. */
export function distanceM(a: LatLon, b: LatLon): number {
  const rad = Math.PI / 180;
  const p1 = a.lat * rad, p2 = b.lat * rad;
  const dp = p2 - p1, dl = (b.lon - a.lon) * rad;
  const h = Math.sin(dp / 2) ** 2 + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) ** 2;
  return 2 * EARTH_RADIUS_M * Math.asin(Math.sqrt(h));
}

/**
 * Η ΑΝΑΛΥΣΗ ΤΗΣ ΚΩΔΙΚΟΠΟΙΗΣΗΣ, γιατί ορίζει πότε δύο γραφές είναι «η ίδια θέση».
 *
 * Οι εκθέσεις 2014–2016 γράφουν DM (`40 0 37,8 Ν`) με βήμα **δέκατο του πρώτου λεπτού** — κάθε
 * packed συντεταγμένη του CSV είναι ακριβές πολλαπλάσιο του 0,1΄. Δύο κωδικοποιήσεις που απέχουν
 * **λιγότερο από ένα βήμα** είναι το ίδιο σημείο γραμμένο δύο φορές (σφάλμα στρογγυλοποίησης).
 * Πάνω από ένα βήμα, είναι **δύο διαφορετικοί ισχυρισμοί** — και η επιλογή γίνεται κρίση.
 */
export const DM_STEP_DEG = 0.1 / 60;

/** Μια δεύτερη γραφή της ΙΔΙΑΣ ταυτότητας στο αρχείο — η αβεβαιότητα της θέσης, ως αριθμός. */
export interface AltPosition extends LatLon {
  coordStatus: string;
  campaigns: number;
  /** Απόσταση από την επιλεγμένη θέση, σε μέτρα. Ο S_KRIP δίνει 281 m (docs/80 DA-2 β). */
  distanceM: number;
}

/**
 * Ένας σταθμός όπως επιτρέπεται να εμφανιστεί: **ταυτότητα**, θέση, κάλυψη.
 * ΔΕΝ υπάρχει πεδίο `station_id` — και δεν πρέπει να προστεθεί ποτέ (test το φυλάει).
 */
export interface StationSite extends LatLon {
  /** S_1_2 | S_5_6 | S_KRIP | S_BREAK — ταυτότητα, όχι σειρά. */
  key: string;
  /** `station_label_canonical` του CSV. */
  labelEl: string;
  /** dms_template_repeat | packed_crosschecked | single_encoding — ποτέ refuted_outlier. */
  coordStatus: string;
  /** Πόσες δειγματοληψίες γράφουν ΑΥΤΗ τη θέση (η επιλογή είναι η modal). */
  coordCampaigns: number;
  rows: number;
  campaigns: number;
  first: string;
  last: string;
  /** Δεύτερη θέση της ίδιας ταυτότητας, όταν το αρχείο δίνει δύο. */
  alt: AltPosition | null;
  /** Δειγματοληψίες με coord_status='refuted_outlier': μετρημένες, ποτέ σχεδιασμένες. */
  refutedCampaigns: number;
  /**
   * true όταν οι δύο γραφές του αρχείου απέχουν **πάνω από ένα βήμα DM** (βλ. `DM_STEP_M`) — δηλαδή
   * **δεν είναι το ίδιο σημείο γραμμένο δύο φορές**, αλλά δύο διαφορετικοί ισχυρισμοί.
   *
   * ΤΙ ΔΕΝ ΛΕΕΙ: δεν λέει ότι **και οι δύο θέσεις είναι γεωμετρικά εύλογες**. Αυτό είναι κρίση του
   * `docs/80` DA-2 (β) πάνω στη γεωμετρία των προβλητών, δεν βγαίνει από απόσταση. Στο σημερινό
   * αρχείο τα δύο συμπίπτουν (μόνο ο `S_KRIP`, 281 m)· αν κάποτε πάψουν να συμπίπτουν, η σελίδα
   * πρέπει να λέει «δύο γραφές πάνω από το βήμα», **όχι** «δύο εύλογες θέσεις».
   */
  exceedsEncodingStep: boolean;
}

/** Ό,τι μένει έξω από τον χάρτη και τον per-station πίνακα — και γιατί. */
export interface UnkeyedGroup { reason: string; rows: number; campaigns: string[] }

const REFUTED = 'refuted_outlier';

/** Το βήμα 0,1΄ σε μέτρα, στο πλάτος του λιμανιού — υπολογισμένο, όχι γραμμένο με το χέρι. */
export const DM_STEP_M = distanceM({ lat: 40.63, lon: 22.92 }, { lat: 40.63 + DM_STEP_DEG, lon: 22.92 });

/**
 * Οι σταθμοί με ταυτότητα, με τη θέση που δίνει το αρχείο.
 *
 * ΕΠΙΛΟΓΗ ΘΕΣΗΣ: modal — η συντεταγμένη που γράφουν οι ΠΕΡΙΣΣΟΤΕΡΕΣ δειγματοληψίες. Δεν είναι
 * μέσος όρος: μέσος όρος δύο εναλλακτικών κωδικοποιήσεων παράγει σημείο που δεν έγραψε ποτέ
 * καμία έκθεση. Το αποτέλεσμα ταυτίζεται με τις τιμές του docs/80 DA-2 (test το κλειδώνει).
 *
 * Σπάει το build αν: λείπει ταυτότητα από το CSV, δεν μείνει καμία μη-refuted θέση, ή αν
 * κάποια `refuted_outlier` γραμμή κουβαλά lat/lon.
 */
export function stationSites(): StationSite[] {
  const keys = uniqSorted(rows.filter((r) => r.station_key !== '').map((r) => r.station_key));
  return keys.map((key) => {
    const all = rows.filter((r) => r.station_key === key);
    const campaignsOf = (rs: OlthRow[]) => uniqSorted(rs.map((r) => r.time));

    const refuted = all.filter((r) => r.coord_status === REFUTED);
    for (const r of refuted) {
      if (r.lat.trim() !== '' || r.lon.trim() !== '') {
        throw new Error(`observations.csv: ${key} ${r.time} — coord_status=${REFUTED} με lat/lon· δεν επιτρέπεται σε per-station όψη`);
      }
    }

    // Ομαδοποίηση των ΥΠΟΛΟΙΠΩΝ θέσεων. Ό,τι δεν έχει lat/lon δεν είναι θέση, δεν μπαίνει.
    const groups = new Map<string, { lat: number; lon: number; coordStatus: string; rows: OlthRow[] }>();
    for (const r of all) {
      if (r.coord_status === REFUTED) continue;
      if (r.lat.trim() === '' || r.lon.trim() === '') continue;
      const lat = Number(r.lat), lon = Number(r.lon);
      if (Number.isNaN(lat) || Number.isNaN(lon)) {
        throw new Error(`observations.csv: ${key} ${r.time} — μη αριθμητική συντεταγμένη «${r.lat}/${r.lon}»`);
      }
      const id = `${r.lat}|${r.lon}`;
      if (!groups.has(id)) groups.set(id, { lat, lon, coordStatus: r.coord_status, rows: [] });
      groups.get(id)!.rows.push(r);
    }
    if (groups.size === 0) throw new Error(`observations.csv: ${key} — καμία δημοσιεύσιμη συντεταγμένη`);

    const ranked = Array.from(groups.values())
      .map((g) => ({ ...g, campaigns: campaignsOf(g.rows).length }))
      // Modal κατά δειγματοληψίες· ισοπαλία → περισσότερες γραμμές → σταθερή σειρά κατά lat/lon.
      .sort((a, b) => b.campaigns - a.campaigns || b.rows.length - a.rows.length || a.lat - b.lat || a.lon - b.lon);
    const [pick, second] = ranked;

    const times = campaignsOf(all);
    return {
      key,
      labelEl: all[0].station_label_canonical,
      lat: pick.lat, lon: pick.lon,
      coordStatus: pick.coordStatus,
      coordCampaigns: pick.campaigns,
      rows: all.length,
      campaigns: times.length,
      first: times[0], last: times[times.length - 1],
      alt: second
        ? {
            lat: second.lat, lon: second.lon, coordStatus: second.coordStatus,
            campaigns: second.campaigns,
            distanceM: distanceM({ lat: pick.lat, lon: pick.lon }, { lat: second.lat, lon: second.lon }),
          }
        : null,
      refutedCampaigns: campaignsOf(refuted).length,
      exceedsEncodingStep: second !== undefined
        && distanceM({ lat: pick.lat, lon: pick.lon }, { lat: second.lat, lon: second.lon }) > DM_STEP_M,
    };
  });
}

/**
 * Οι γραμμές ΧΩΡΙΣ ταυτότητα, ομαδοποιημένες κατά αιτία. Δεν μπαίνουν στον χάρτη ούτε στον
 * per-station πίνακα — και ο όρος του §2.6 απαιτεί να λέγεται πόσες είναι και γιατί.
 */
export function unkeyedGroups(): UnkeyedGroup[] {
  const noKey = rows.filter((r) => r.station_key === '');
  const reasons = uniqSorted(noKey.map((r) => r.station_key_source));
  return reasons.map((reason) => {
    const rs = noKey.filter((r) => r.station_key_source === reason);
    return { reason, rows: rs.length, campaigns: uniqSorted(rs.map((r) => r.time)) };
  });
}

/** Σύνοψη κάλυψης του χάρτη: πόσες γραμμές μπαίνουν, πόσες μένουν έξω, σε πόσες δειγματοληψίες. */
export const coverage = {
  keyedRows: rows.filter((r) => r.station_key !== '').length,
  unkeyedRows: rows.filter((r) => r.station_key === '').length,
  keyedCampaigns: uniqSorted(rows.filter((r) => r.station_key !== '').map((r) => r.time)).length,
  unkeyedCampaigns: uniqSorted(rows.filter((r) => r.station_key === '').map((r) => r.time)).length,
};
