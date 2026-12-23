/**
 * CAMS — ΠΡΟΓΝΩΣΗ ΣΚΟΝΗΣ ΚΑΙ ΚΑΠΝΟΥ ΠΥΡΚΑΓΙΑΣ (live-data Phase 6 μέσω ADS, owner 2026-09-14 · docs/24 §2.111).
 *
 * Διαβάζει ΜΟΝΟ το `data/derived/cams_air_forecast.json` (`tools/cams/cams_air_forecast.py`). Καμία κλήση στο build.
 *
 * ΤΙ ΕΙΝΑΙ: ωριαία πρόγνωση 0–96 h του ENSEMBLE του CAMS (διάμεσος έντεκα συστημάτων) στο κελί 0,1° που περιέχει το σημείο
 * αναφοράς, στο πρώτο στρώμα του μοντέλου. ΠΕΙΡΑΜΑΤΙΚΗ κατά τον παραγωγό — και για τη σκόνη (docs/24 §2.111: δύο επίσημες
 * πηγές διαφωνούν, κρατιέται η συντηρητική ανάγνωση).
 *
 * ΤΙ ΔΕΝ ΕΚΘΕΤΕΙ: PM10 — ο τύπος δεν έχει πεδίο (ίδια μονάδα με τον σταθμό του ΟΛΘ, στην ίδια σελίδα: δύο σειρές, όχι μία). Καμία
 * συγκέντρωση σε πρόζα: οι τιμές ζουν μόνο σε `<text>` του γραφήματος. Καμία σύνδεση με το νερό του κόλπου (§2.15).
 */
// Με κατάληξη `.ts`, όπως τα `oceanColour.ts` / `efasForcing.ts`: το φορτώνει και το `node --test`.
import { camsForecastAvailability, type AvailabilityVerdict } from '../freshness.ts';
import { derivedJson, type Region } from '../regions.ts';
import { frame, text, geo, scale, thin, type Tick } from '../charts/frame.ts';

export type CamsAir = {
  dataset: string; doi: string; doi_url: string; base_time: string; fetched_at: string; horizon_hours: number;
  cell: { lat: number; lon: number; km_from_reference: number };
  licence: string; licence_url: string; attribution: string; citation: string;
  validation: 'EXPERIMENTAL'; surface_note: string;
  times: string[]; dust: (number | null)[]; smoke: (number | null)[];
};

export const DATASET = 'cams-europe-air-quality-forecasts';
const HORIZON = 96;
const HOUR_MS = 3_600_000;

function fail(msg: string): never {
  throw new Error(`cams_air_forecast.json: ${msg} — ξανατρέξε το tools/cams/cams_air_forecast.py`);
}

/* eslint-disable @typescript-eslint/no-explicit-any */
/** Έλεγχος ΚΑΙ ΕΠΙΛΟΓΗ πεδίων: ό,τι δεν αντιγράφεται εδώ (το PM10) δεν φτάνει στη σελίδα. */
export function parseCamsAir(raw: unknown): CamsAir {
  const a = raw as { _meta?: any; times?: unknown; series?: any } | null;
  const m = a?._meta;
  if (!m) fail('λείπει το _meta');
  if (m.dataset !== DATASET || m.model !== 'ensemble' || m.level !== '0' || m.type !== 'forecast') fail('άλλο προϊόν');
  if (m.validation?.status !== 'EXPERIMENTAL') fail('η σκόνη και ο καπνός είναι ΠΕΙΡΑΜΑΤΙΚΑ κατά τον παραγωγό (§2.111)');
  if (JSON.stringify(m.published) !== JSON.stringify(['dust', 'smoke'])) fail(`δημοσιεύονται «${m.published}» — μόνο σκόνη και καπνός`);
  if (m.licence !== 'CC BY 4.0' || typeof m.citation !== 'string' || !m.citation.includes('(Accessed on ')) fail('λείπει άδεια ή citation');
  if (m.horizon_hours !== HORIZON) fail(`ορίζοντας ${m.horizon_hours} h`);
  const base = Date.parse(m.base_time);
  if (Number.isNaN(base) || new Date(base).getUTCHours() !== 0) fail(`βάση «${m.base_time}» δεν είναι 00:00 UTC`);
  const times = a!.times as string[];
  if (!Array.isArray(times) || times.length !== HORIZON + 1) fail('χρόνοι ≠ 97');
  times.forEach((t, h) => { if (Date.parse(t) !== base + h * HOUR_MS) fail(`βήμα ${h}: «${t}» ≠ βάση + ${h} h`); });
  const series = (k: string): (number | null)[] => {
    const s = a!.series?.[k];
    if (!Array.isArray(s) || s.length !== HORIZON + 1) fail(`σειρά ${k} ≠ 97 βήματα`);
    return s.map((x: unknown) => {
      if (x === null) return null;
      if (typeof x !== 'number' || !Number.isFinite(x) || x < 0) fail(`σειρά ${k}: άκυρη τιμή «${x}»`);
      return x;
    });
  };
  if (!(m.cell?.km_from_reference >= 0 && m.cell.km_from_reference <= 8)) fail('κελί μακριά από το σημείο αναφοράς');
  return {
    dataset: m.dataset, doi: m.doi, doi_url: m.doi_url, base_time: m.base_time, fetched_at: m.fetched_at, horizon_hours: m.horizon_hours,
    cell: { lat: m.cell.lat, lon: m.cell.lon, km_from_reference: m.cell.km_from_reference },
    licence: m.licence, licence_url: m.licence_url, attribution: m.attribution, citation: m.citation,
    validation: 'EXPERIMENTAL', surface_note: m.surface_note,
    times: [...times], dust: series('dust'), smoke: series('smoke'),
  };
}
/* eslint-enable @typescript-eslint/no-explicit-any */

/** Το τελευταίο artefact — ή null αν δεν έχει παραχθεί ποτέ (η σελίδα λέει «Μη διαθέσιμο», ποτέ «καθαρός αέρας»). */
export function camsAirLatest(r: Region): CamsAir | null {
  const doc = derivedJson(r, 'cams_air_forecast.json', true);
  return doc ? parseCamsAir(doc) : null;
}

export const camsAirAvailabilityOf = (m: CamsAir | null, now: Date): AvailabilityVerdict =>
  camsForecastAvailability({ baseTime: m?.base_time ?? null }, now);

const MON = ['Ιαν', 'Φεβ', 'Μαρ', 'Απρ', 'Μαΐ', 'Ιουν', 'Ιουλ', 'Αυγ', 'Σεπ', 'Οκτ', 'Νοε', 'Δεκ'];
const ATHENS = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Athens', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', hourCycle: 'h23' });
const athens = (iso: string) => {
  const p = Object.fromEntries(ATHENS.formatToParts(new Date(iso)).map((x) => [x.type, x.value]));
  return { day: Number(p.day), month: Number(p.month), hour: Number(p.hour) };
};
const dec = (v: number) => String(Number(v.toPrecision(2))).replace('.', ',');
/** «Στρογγυλό» άνω όριο κλίμακας: 1, 2, 5 × 10^k. Χωρίς τιμές ⇒ 1 — η κλίμακα δεν εφευρίσκει συγκέντρωση. */
export function niceTop(v: number): number {
  if (!(v > 0)) return 1;
  const p = 10 ** Math.floor(Math.log10(v));
  const f = v / p;
  return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * p;
}

/** Γραμμή με ΔΙΑΚΟΠΗ σε κάθε null — απουσία δεν ενώνεται και δεν γίνεται μηδέν. */
export function pathD(values: (number | null)[], x: (i: number) => string, y: (v: number) => string): string {
  let d = '', pen = false;
  values.forEach((v, i) => {
    if (v === null) { pen = false; return; }
    d += `${pen ? 'L' : 'M'}${x(i)} ${y(v)} `;
    pen = true;
  });
  return d.trim();
}

/**
 * Το γράφημα: σκόνη (συνεχής) και καπνός πυρκαγιάς (διακεκομμένη), ωριαία για τέσσερις ημέρες, στο κοινό πλαίσιο `.ch`.
 * Ετικέτες ημερών στα μεσάνυχτα ΩΡΑΣ ΕΛΛΑΔΑΣ. Οι συγκεντρώσεις γράφονται ΜΟΝΟ ως ετικέτες άξονα.
 */
export function forecastChart(m: CamsAir, describedBy: string): string {
  const W = 1000, H = 1000, L = 0, T = 0;
  const S = scale(L, T, W, H);
  const n = m.times.length;
  const top = niceTop(Math.max(0, ...m.dust.filter((v): v is number => v !== null), ...m.smoke.filter((v): v is number => v !== null)));
  const xi = (i: number) => S.gx((i / (n - 1)) * W);
  const yv = (v: number) => S.gy(H - (v / top) * H);
  const grid = [0, top / 2, top].map((t) =>
    `<line x1="0" x2="100%" y1="${S.Y(H - (t / top) * H)}" y2="${S.Y(H - (t / top) * H)}" stroke="#CBD5E4" stroke-width="0.8"/>`
    + text('0', S.Y(H - (t / top) * H), dec(t), { anchor: 'end', dx: -6, dy: '.35em' })).join('');
  const midnights = m.times.map((t, i) => ({ i, a: athens(t) })).filter(({ a }) => a.hour === 0);
  // Κοντά στη δεξιά άκρη η ετικέτα αγκυρώνεται στο ΤΕΛΟΣ της: τα μεσάνυχτα ώρας Ελλάδας πέφτουν τρεις ώρες πριν το τέλος
  // του ορίζοντα, και με άγκυρα αρχής το «18 Σεπ» κοβόταν στα 390 px (screenshot κινητού 2026-09-14).
  const ticks: Tick[] = midnights.map(({ i, a }) => ({ at: i / (n - 1), label: `${a.day} ${MON[a.month - 1]}`, anchor: i / (n - 1) > 0.85 ? 'end' : 'start' }));
  const cls = thin(ticks, 48);
  const days = midnights.map(({ i }, k) =>
    `<line x1="${S.X((i / (n - 1)) * W)}" x2="${S.X((i / (n - 1)) * W)}" y1="0" y2="100%" stroke="#CBD5E4" stroke-width="0.8" stroke-dasharray="2 3"/>`
    + text(S.X((i / (n - 1)) * W), '100%', ticks[k].label,
      { anchor: ticks[k].anchor, dx: ticks[k].anchor === 'end' ? -3 : 3, dy: '1.3em', cls: cls[k] || undefined })).join('');
  const lines = geo(
    `<path d="${pathD(m.dust, xi, yv)}" fill="none" stroke="#8A5A00" stroke-width="2" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>`
    + `<path d="${pathD(m.smoke, xi, yv)}" fill="none" stroke="#23365F" stroke-width="1.8" stroke-dasharray="5 4" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>`);
  const legend = text('0', '0', 'µg/m³', { anchor: 'end', dx: -6, dy: '-1.05em' })
    + text('100%', '0', 'σκόνη — συνεχής', { anchor: 'end', dy: '-.6em', fill: '#8A5A00' })
    + text('100%', '0', 'καπνός — διακεκομμένη', { anchor: 'end', dy: '.9em', fill: '#23365F' });
  return frame({
    titleId: 'cams-t',
    title: 'Πρόγνωση CAMS για σκόνη και καπνό πυρκαγιάς στο κελί του σημείου αναφοράς, ωριαία για τέσσερις ημέρες, πειραματική κατά τον παραγωγό',
    describedBy, gutter: { l: 44, r: 8, t: 22, b: 30 }, height: 170,
    body: grid + days + lines + legend,
  });
}
