/**
 * EFAS — Η ΤΕΛΕΥΤΑΙΑ ΔΙΑΘΕΣΙΜΗ ΥΔΡΟΛΟΓΙΚΗ ΦΟΡΤΙΣΗ ΤΟΥ ΑΞΙΟΥ (live-data Phase 7, owner 2026-09-14 · docs/24 §2.110).
 *
 * Διαβάζει ΜΟΝΟ το `data/derived/efas_forcing_latest.json` (`tools/efas/efas_forcing_latest.py`). Καμία κλήση στο build.
 *
 * ΤΙ ΕΙΝΑΙ: για την τελευταία ΠΛΗΡΗ ημέρα του EFAS historical v5.0 στο κελί εκβολής του Αξιού, αν ο ημερήσιος μέσος είναι
 * στο ανώτερο δέκατο των ημερών του ΙΔΙΟΥ κελιού 1992–2025 — «αυξημένη σε σχέση με τη βάση του EFAS». Ετικέτα:
 * LATEST AVAILABLE EFAS FORCING — ποτέ «live», ποτέ «τώρα».
 *
 * ΤΙ ΔΕΝ ΕΙΝΑΙ: παροχή (ο τύπος ΔΕΝ έχει πεδίο m³/s· το εσωτερικό κατώφλι του artefact δεν περνά ποτέ από εδώ), εποχή,
 * ανωμαλία ημέρας-του-έτους, φορτίο θρεπτικών, θολότητα ή απόκριση του κόλπου (River Response BLOCKED), προειδοποίηση
 * πλημμύρας (όροι CEMS-FLOODS). Χωρίς πλήρη ημέρα η κατάσταση είναι NO_COMPLETE_DAY — ποτέ «όχι αυξημένη».
 */
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
// Με κατάληξη `.ts`, όπως το `oceanColour.ts`: το φορτώνει και το `node --test`.
import { efasForcingAvailability, type AvailabilityVerdict } from '../freshness.ts';

export type EfasState = 'ELEVATED' | 'NOT_ELEVATED';
export type ForcingState = EfasState | 'NO_COMPLETE_DAY';
export type EfasDay = { date: string; mouth_elevated: boolean; trunk_elevated: boolean };
export type EfasRun = { start: string; end: string; days: number };
export type EfasForcing = {
  dataset: string; system_version: string; variable: string; doi: string; doi_url: string;
  licence: string; licence_url: string; attribution: string; label: string;
  fetched_at: string; generated_at: string; latency: { documented: string; measured: string };
  mouth: { river: string; lat: number; lon: number };
  trunk: { lat: number; lon: number };
  baseline: { first_day: string; last_day: string; n_days: number; months: number[]; mouth_days: number; trunk_given_mouth: number };
  window: { last_complete_day: string | null; last_valid_time: string; days: EfasDay[]; runs: EfasRun[] };
  crosscheck_days: number;
  latest: { day: string; state: EfasState; trunk_state: EfasState; cells_agree: boolean } | null;
};

export const DATASET = 'efas-historical';
export const LABEL = 'LATEST AVAILABLE EFAS FORCING';
const ATTRIBUTION_HEAD = 'Contains modified Copernicus Emergency Management Service information ';

const firstExisting = (cands: string[]) =>
  cands.map((p) => fileURLToPath(new URL(p, import.meta.url))).find((p) => existsSync(p)) ?? null;
/* Δύο βάθη, όπως στο `oceanColour.ts`: dev/test στο `src/lib/reference/`, build σε chunk του `dist/`. */
const META = firstExisting(['../../../../data/derived/efas_forcing_latest.json', '../../../data/derived/efas_forcing_latest.json']);
const ISO_DAY = /^\d{4}-\d{2}-\d{2}$/;
const DAY_MS = 86_400_000;

function fail(msg: string): never {
  throw new Error(`efas_forcing_latest.json: ${msg} — ξανατρέξε το tools/efas/efas_forcing_latest.py`);
}

/** Συνεχόμενες ημέρες της εκβολής πάνω από τη βάση. Κενό στο ημερολόγιο διακόπτει τη σειρά. */
export function runsOf(days: EfasDay[]): EfasRun[] {
  const out: EfasRun[] = [];
  let prev: string | null = null;
  for (const d of days) {
    if (d.mouth_elevated) {
      const last = out.at(-1);
      if (last && prev && last.end === prev && Date.parse(d.date) - Date.parse(prev) === DAY_MS) {
        last.end = d.date; last.days += 1;
      } else out.push({ start: d.date, end: d.date, days: 1 });
    }
    prev = d.date;
  }
  return out;
}

/* eslint-disable @typescript-eslint/no-explicit-any */
/**
 * Έλεγχος ΚΑΙ ΕΠΙΛΟΓΗ πεδίων. Ό,τι δεν αντιγράφεται ρητά εδώ δεν φτάνει στη σελίδα. Το artefact δεν γράφει κανένα m³/s,
 * ούτε το κατώφλι (docs/24 §2.110). Αντιφατικό artefact σπάει το build.
 */
export function parseEfasForcing(raw: unknown): EfasForcing {
  const m = (raw as { _meta?: any } | null)?._meta;
  if (!m) fail('λείπει το _meta');
  if (m.dataset !== DATASET || m.system_version !== 'version_5_0' || m.variable !== 'river_discharge_in_the_last_6_hours') {
    fail(`άλλο προϊόν «${m.dataset} / ${m.system_version} / ${m.variable}»`);
  }
  if (m.label !== LABEL) fail(`ετικέτα «${m.label}» ≠ ${LABEL}`);
  if (typeof m.attribution !== 'string' || !m.attribution.startsWith(ATTRIBUTION_HEAD)) fail('λείπει η αναφορά CEMS (όροι CEMS-FLOODS)');
  const b = m.baseline;
  if (b?.quantile !== 0.9 || b.comparator !== '>=' || b.last_day !== '2025-12-31') fail('άλλος ορισμός βάσης (p90, >=, πλήρη έτη ως το 2025)');
  if (!Array.isArray(b.months) || b.months.length !== 12 || b.months.reduce((s: number, n: number) => s + n, 0) !== b.mouth_days) {
    fail('οι μήνες δεν αθροίζουν στις ημέρες πάνω από τη βάση');
  }
  if (!(b.transfer?.trunk_given_mouth >= 0 && b.transfer.trunk_given_mouth <= 1)) fail('άκυρη συμφωνία κελιών');
  const xc = m.crosscheck;
  if (!(xc?.overlap_days >= 7 && xc.max_abs_diff_m3s <= xc.tolerance_m3s)) fail('η διασταύρωση με την παγωμένη σειρά δεν πέρασε');
  const w = m.window;
  if (!w || !Array.isArray(w.days)) fail('λείπει το παράθυρο');
  const days: EfasDay[] = w.days.map((d: any) => ({ date: d.date, mouth_elevated: d.mouth_elevated === true, trunk_elevated: d.trunk_elevated === true }));
  days.forEach((d, i) => {
    if (!ISO_DAY.test(d.date) || (i > 0 && d.date <= days[i - 1].date)) fail(`ημέρα «${d.date}» εκτός σειράς`);
  });
  const last = days.at(-1) ?? null;
  if ((w.last_complete_day ?? null) !== (last?.date ?? null)) fail('last_complete_day ≠ τελευταία ημέρα του παραθύρου');
  if (last && !(last.date < String(w.last_valid_time).slice(0, 10))) fail('πλήρης ημέρα που δεν έκλεισε πριν το τελευταίο εξάωρο');
  const lt = m.latest;
  const st = (on: boolean): EfasState => (on ? 'ELEVATED' : 'NOT_ELEVATED');
  if (last) {
    if (!lt || lt.day !== last.date || lt.state !== st(last.mouth_elevated) || lt.trunk_state !== st(last.trunk_elevated)) {
      fail('η κατάσταση δεν ταιριάζει με τη σημαία της τελευταίας ημέρας');
    }
  } else if (lt) fail('κατάσταση χωρίς πλήρη ημέρα');
  const inBox = (c: any) => c && c.lat > 40 && c.lat < 41.3 && c.lon > 22 && c.lon < 23.3;
  const mo = m.cells?.mouth, tr = m.cells?.trunk;
  if (!inBox(mo) || !inBox(tr)) fail('κελιά εκτός κουτιού του έργου');
  return {
    dataset: m.dataset, system_version: m.system_version, variable: m.variable, doi: m.doi, doi_url: m.doi_url,
    licence: m.licence, licence_url: m.licence_url, attribution: m.attribution, label: m.label,
    fetched_at: m.fetched_at, generated_at: m.generated_at, latency: { documented: m.latency?.documented, measured: m.latency?.measured },
    mouth: { river: mo.river, lat: mo.lat, lon: mo.lon }, trunk: { lat: tr.lat, lon: tr.lon },
    baseline: { first_day: b.first_day, last_day: b.last_day, n_days: b.n_days, months: [...b.months], mouth_days: b.mouth_days,
      trunk_given_mouth: b.transfer.trunk_given_mouth },
    window: { last_complete_day: last?.date ?? null, last_valid_time: w.last_valid_time, days, runs: runsOf(days) },
    crosscheck_days: xc.overlap_days,
    latest: lt ? { day: lt.day, state: lt.state, trunk_state: lt.trunk_state, cells_agree: lt.state === lt.trunk_state } : null,
  };
}
/* eslint-enable @typescript-eslint/no-explicit-any */

/** Το τελευταίο artefact — ή null αν δεν έχει παραχθεί ποτέ (η σελίδα λέει «Μη διαθέσιμο», ποτέ «όχι αυξημένη»). */
export function efasForcingLatest(): EfasForcing | null {
  return META ? parseEfasForcing(JSON.parse(readFileSync(META, 'utf8'))) : null;
}

export const forcingState = (m: EfasForcing | null): ForcingState => m?.latest?.state ?? 'NO_COMPLETE_DAY';

/** Οι λέξεις της κατάστασης — ίδιες σε χάρτη, κατάσταση και αρχική. Καμία δεν λέει «ροή», «πλημμύρα» ή «θολό». */
export const STATE_EL: Record<ForcingState, string> = {
  ELEVATED: 'αυξημένη σε σχέση με τη βάση του EFAS',
  NOT_ELEVATED: 'όχι αυξημένη σε σχέση με τη βάση του EFAS',
  NO_COMPLETE_DAY: 'άγνωστη — καμία πλήρης ημέρα EFAS στο αντίγραφό μας, όχι «χαμηλή»',
};

export const efasForcingAvailabilityOf = (m: EfasForcing | null, now: Date): AvailabilityVerdict =>
  efasForcingAvailability({ lastCompleteDay: m?.window.last_complete_day ?? null }, now);

/** Σειρές ημερών πάνω από τη βάση που αγγίζουν το διάστημα [from, to] (ISO ημέρες). */
export const runsOverlapping = (m: EfasForcing | null, from: string, to: string): EfasRun[] =>
  m ? m.window.runs.filter((r) => r.end >= from && r.start <= to) : [];

/** Από τις ημέρες της εκβολής πάνω από τη βάση, σε πόσες (ακέραιο %) ήταν πάνω από τη δική του βάση και το κελί της επικύρωσης. */
export const trunkGivenMouthPct = (m: EfasForcing) => Math.round(m.baseline.trunk_given_mouth * 100);

const MONTH_INITIAL = ['Ι', 'Φ', 'Μ', 'Α', 'Μ', 'Ι', 'Ι', 'Α', 'Σ', 'Ο', 'Ν', 'Δ'];

/**
 * Σε ποιους μήνες έπεσαν οι ημέρες της βάσης πάνω από το κατώφλι — η εποχή του EFAS ΟΡΑΤΗ, γιατί είναι λάθος (κορυφή
 * Δεκέμβριο, η μέτρηση Μάρτιο). Ύψος ανάλογο του πλήθους· κανένας αριθμός, ούτε στο `aria-label` (φύλακας αριθμών).
 */
export function monthsSvg(m: EfasForcing): string {
  const W = 240, H = 58, PAD = 2, BASE = 42, bw = (W - 2 * PAD) / 12;
  const max = Math.max(...m.baseline.months, 1);
  const bars = m.baseline.months.map((n, i) => {
    const h = Math.max(1, (n / max) * (BASE - 4));
    const x = PAD + i * bw;
    return `<rect x="${(x + 2).toFixed(1)}" y="${(BASE - h).toFixed(1)}" width="${(bw - 4).toFixed(1)}" height="${h.toFixed(1)}" fill="currentColor"/>`
      + `<text x="${(x + bw / 2).toFixed(1)}" y="${H - 2}" text-anchor="middle">${MONTH_INITIAL[i]}</text>`;
  }).join('');
  const name = 'Μήνες των ημερών πάνω από τη βάση στο αρχείο του EFAS, από Ιανουάριο ως Δεκέμβριο — ύψος ανάλογο του πλήθους';
  return `<svg class="efbar" viewBox="0 0 ${W} ${H}" role="img" aria-label="${name}"><title>${name}</title>${bars}</svg>`;
}
