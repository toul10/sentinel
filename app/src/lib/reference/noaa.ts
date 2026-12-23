/**
 * NOAA/NCEI — ΤΟ ΑΡΧΕΙΟ ΤΟΥ ΕΡΓΟΥ, ΟΠΩΣ ΤΟ ΒΛΕΠΕΙ Η ΟΘΟΝΗ (D-55, D-56 · docs/24 §2.112, §2.113).
 *
 * Διαβάζει ΜΟΝΟ τρία μικρά artefacts του `data/derived/`, ποτέ το ίδιο το αρχείο (`data/external/noaa/`, εκτός git):
 *   noaa_archive_health.json   ← tools/noaa/update.py --check-only   (υγεία GHCNh)
 *   noaa_icoads_health.json    ← tools/noaa/icoads_archive.py --check-only
 *   noaa_icoads_sst_match.json ← tools/analysis/noaa_icoads_sst_match.py
 *
 * ΤΙ ΔΕΙΧΝΕΤΑΙ ΚΑΙ ΠΟΥ (απόφαση D-56):
 *   /status   η υγεία των δύο αρχείων — ΗΜΕΡΟΜΗΝΙΕΣ, όχι τιμές καιρού ή θάλασσας.
 *   /climate  ο έλεγχος ΣΤΑΘΜΗΣ του reanalysis με SST πλοίων — ποτέ έλεγχος τάσης.
 *
 * ΤΙ ΔΕΝ ΔΕΙΧΝΕΤΑΙ ΠΟΥΘΕΝΑ: θερμοκρασία/άνεμος/βροχή του αεροδρομίου ως «τώρα» (καθυστέρηση ~2 εβδομάδων), τιμή
 * σταθμού ξηράς ως νερό, παρατήρηση πλοίου μεταφερμένη στο σημείο αναφοράς, «τάση» από τα πλοία.
 *
 * Ό,τι δεν αναγνωρίζεται σπάει το build (docs/80 §6): καλύτερα χωρίς σελίδα παρά με σιωπηλά λάθος αριθμό.
 */
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const firstExisting = (cands: string[]) =>
  cands.map((p) => fileURLToPath(new URL(p, import.meta.url))).find((p) => existsSync(p)) ?? null;
/* Δύο βάθη, όπως στο `efasForcing.ts`: dev/test στο `src/lib/reference/`, build σε chunk του `dist/`. */
const at = (name: string) => firstExisting([`../../../../data/derived/${name}`, `../../../data/derived/${name}`]);

function read(name: string): any | null {
  const p = at(name);
  return p ? JSON.parse(readFileSync(p, 'utf8')) : null;
}

function fail(name: string, msg: string): never {
  throw new Error(`${name}: ${msg}`);
}

const ISO_DAY = /^\d{4}-\d{2}-\d{2}/;
const MODES = new Set(['DAILY ARCHIVE SOURCE CHECK', 'DAILY ARCHIVE UPDATE']);

// ─────────────────────────────────────────────────────────────────────────────────── υγεία
export type ArchiveHealth = {
  kind: 'ghcnh' | 'icoads';
  mode: string;
  ok: boolean;
  status: string;
  lastCheck: string;
  lastSuccess: string | null;
  /** Τελευταία ΠΑΡΑΤΗΡΗΣΗ που κρατά το αρχείο (μόνο GHCNh — το ICOADS δεν έχει «τελευταία» με νόημα). */
  latestObservation: string | null;
  window: string;
};

export const ghcnhHealth = (): ArchiveHealth | null => {
  const h = read('noaa_archive_health.json');
  return h ? parseGhcnhHealth(h) : null;
};

export function parseGhcnhHealth(h: any): ArchiveHealth {
  const N = 'noaa_archive_health.json';
  if (!MODES.has(h.mode)) fail(N, `άγνωστο mode «${h.mode}»`);
  if (!ISO_DAY.test(h.last_check ?? '')) fail(N, 'λείπει last_check');
  const obs = Object.values(h.stations ?? {})
    .map((s: any) => s?.latest_source_observation)
    .filter((x): x is string => typeof x === 'string' && ISO_DAY.test(x))
    .sort();
  return {
    kind: 'ghcnh', mode: h.mode, ok: h.source_status === 'ok', status: h.source_status,
    lastCheck: h.last_check, lastSuccess: h.last_success ?? null,
    latestObservation: obs.at(-1) ?? null, window: h.window ?? 'δεν δηλώνεται',
  };
}

export const icoadsHealth = (): ArchiveHealth | null => {
  const h = read('noaa_icoads_health.json');
  return h ? parseIcoadsHealth(h) : null;
};

export function parseIcoadsHealth(h: any): ArchiveHealth {
  const N = 'noaa_icoads_health.json';
  if (!MODES.has(h.mode)) fail(N, `άγνωστο mode «${h.mode}»`);
  if (!ISO_DAY.test(h.last_check ?? '')) fail(N, 'λείπει last_check');
  if (!Array.isArray(h.window_months) || h.window_months.length === 0) fail(N, 'λείπει window_months');
  return {
    kind: 'icoads', mode: h.mode, ok: h.source_status === 'ok', status: h.source_status,
    lastCheck: h.last_check, lastSuccess: h.last_success ?? null, latestObservation: null,
    window: `${h.window_months[0]} – ${h.window_months.at(-1)}`,
  };
}

// ───────────────────────────────────────────────────────────── SST πλοίων έναντι reanalysis
export type Season = 'DJF' | 'MAM' | 'JJA' | 'SON';
export type TierStats = {
  km: number; days: number; years: number; reports: number; platforms: number;
  firstDay: string; lastDay: string;
  medianDiff: number; ci: [number, number] | null; mae: number;
  bySeason: Partial<Record<Season, { days: number; median: number }>>;
  profileDays: number; profileMedian: number | null;
  /** Ημέρες πλοίου που αφαιρέθηκαν γιατί την ίδια μέρα υπήρχε κοντά αναφορά προφίλ (πιθανή αφομοίωση). */
  removedDays: number; removedPlatforms: string[];
  /** Ομάδες πλοίο × μήνας του bootstrap. */
  clusters: number;
  decades: Record<string, number>;
};
export type SstMatch = {
  cellId: string; modelFirstDay: string; modelLastDay: string; modelDepthM: number;
  headlineKm: number; tiers: TierStats[];
  shipTypes: string; profileTypes: string; assimilated: string; independenceSource: string;
  /** Προκαθορισμένες παραλλαγές της ζώνης της σελίδας (D-56): το εύρος, όχι μια επιλεγμένη. */
  robustness: { variants: number; medianMin: number; medianMax: number; ciExcludesZero: number; variantsWithCi: number;
    seeds: number; seedsExcludingZero: number };
};

export const SEASON_EL: Record<Season, string> = {
  DJF: 'χειμώνας', MAM: 'άνοιξη', JJA: 'καλοκαίρι', SON: 'φθινόπωρο',
};

export const sstMatch = (): SstMatch | null => {
  const m = read('noaa_icoads_sst_match.json');
  return m ? parseSstMatch(m) : null;
};

export function parseSstMatch(m: any): SstMatch {
  const N = 'noaa_icoads_sst_match.json';
  if (m.cell?.id !== 'r04c07') fail(N, `κελί «${m.cell?.id}» — η σελίδα /climate δείχνει το r04c07`);
  const head = /^(\d+)km$/.exec(m.headline_tier ?? '');
  if (!head) fail(N, 'λείπει headline_tier');
  const tiers: TierStats[] = Object.entries(m.tiers ?? {}).map(([k, t]: [string, any]) => {
    const km = Number(/^(\d+)km$/.exec(k)?.[1]);
    const s = t?.independent_ships;
    const p = t?.profile_surface_NOT_independent;
    if (!Number.isFinite(km) || !s) fail(N, `ζώνη «${k}» χωρίς independent_ships`);
    for (const f of ['days', 'years', 'reports', 'median_diff_c', 'mae_c']) {
      if (typeof s[f] !== 'number' || Number.isNaN(s[f])) fail(N, `${k}.${f} δεν είναι αριθμός`);
    }
    // Κανένα πεδίο τάσης δεν επιτρέπεται να φτάσει στην οθόνη (D-56).
    if (Object.keys(s).some((f) => /trend|slope/i.test(f))) fail(N, `${k}: πεδίο τάσης — απαγορεύεται`);
    if (typeof s.clusters !== 'number') fail(N, `${k}.clusters λείπει — το διάστημα πρέπει να είναι ανά ομάδα`);
    const bySeason: TierStats['bySeason'] = {};
    for (const [se, v] of Object.entries(s.by_season ?? {}) as [Season, any][]) {
      bySeason[se] = { days: v.days, median: v.median_diff_c };
    }
    return {
      km, days: s.days, years: s.years, reports: s.reports, platforms: s.platforms,
      firstDay: s.first_day, lastDay: s.last_day,
      medianDiff: s.median_diff_c, ci: Array.isArray(s.median_diff_ci95_c) ? s.median_diff_ci95_c : null,
      mae: s.mae_c, bySeason,
      profileDays: p?.days ?? 0, profileMedian: typeof p?.median_diff_c === 'number' ? p.median_diff_c : null,
      removedDays: s.removed_profile_coincident?.days ?? 0,
      removedPlatforms: s.removed_profile_coincident?.platforms ?? [],
      clusters: s.clusters, decades: s.days_by_decade ?? {},
    };
  }).sort((a, b) => a.km - b.km);
  if (tiers.length !== 4) fail(N, `αναμένονταν 4 ζώνες, βρέθηκαν ${tiers.length}`);
  const headlineKm = Number(head[1]);
  const depth = Number(m.model?.depth_m);
  // Το βάθος του μοντέλου ΠΡΕΠΕΙ να είναι το 1,02 m της σελίδας (common.DEPTH_M). Η πρώτη εκδοχή του
  // artefact διάβαζε και τα 3,17 m του history CSV — εδώ δεν ξαναπερνά σιωπηλά.
  if (!(Math.abs(depth - 1.0182366) < 1e-3)) fail(N, `βάθος μοντέλου ${m.model?.depth_m} — αναμένεται 1,02 m`);
  if (!(m.model?.last_day <= '2025-07-31')) fail(N, `τέλος ${m.model?.last_day} — μόνο κλειστά έτη πριν το interim (D-56)`);
  if (!tiers.some((t) => t.km === headlineKm)) fail(N, `η ζώνη ${headlineKm} km δεν υπάρχει`);
  const ind = m.independence ?? {};
  const rob = m.robustness_headline;
  if (!rob || !Array.isArray(rob.median_range_c)) fail(N, 'λείπει robustness_headline — η σελίδα δείχνει εύρος, όχι μία επιλογή');
  const robMain = rob.variants?.main;
  const hl = tiers.find((t) => t.km === headlineKm)!;
  if (robMain?.median_diff_c !== hl.medianDiff) fail(N, 'η κύρια παραλλαγή δεν ταυτίζεται με τη ζώνη της σελίδας');
  return {
    cellId: m.cell.id, modelFirstDay: m.model.first_day, modelLastDay: m.model.last_day, modelDepthM: depth,
    headlineKm, tiers,
    shipTypes: Object.values(ind.independent_platform_types ?? {}).join(' · '),
    profileTypes: Object.values(ind.not_independent_platform_types ?? {}).join(' · '),
    assimilated: ind.assimilated ?? '', independenceSource: ind.source ?? '',
    robustness: {
      variants: Object.keys(rob.variants ?? {}).length,
      medianMin: rob.median_range_c[0], medianMax: rob.median_range_c[1],
      ciExcludesZero: rob.variants_ci_excludes_zero, variantsWithCi: rob.variants_with_ci,
      seeds: rob.seed_sweep_main?.seeds ?? 0, seedsExcludingZero: rob.seed_sweep_main?.excludes_zero ?? 0,
    },
  };
}

/** Το διάστημα περιέχει το μηδέν; (τότε: καμία σταθερή συνολική απόκλιση) */
export const ciContainsZero = (t: TierStats) => !!t.ci && t.ci[0] <= 0 && t.ci[1] >= 0;

/** Οι εποχές δίνουν και θετικό και αρνητικό διάμεσο; */
export const seasonsDisagreeInSign = (t: TierStats) => {
  const v = Object.values(t.bySeason).map((x) => x!.median);
  return v.some((x) => x > 0) && v.some((x) => x < 0);
};

/** Η ζώνη που διαβάζει η σελίδα. */
export const headline = (m: SstMatch) => m.tiers.find((t) => t.km === m.headlineKm)!;

export const SCRIPTS = ['tools/noaa/update.py', 'tools/noaa/icoads_archive.py',
  'tools/analysis/noaa_icoads_sst_match.py'] as const;
