/**
 * ΠΟΤΕ ΗΡΘΕ ΚΑΘΕ ΠΗΓΗ ΠΟΥ ΑΝΑΝΕΩΝΕΤΑΙ (Φάση 3, D-63). Το διαβάζουν η λίστα των πηγών (/data) και η κατάσταση (/status): η ίδια
 * πηγή δεν μπορεί να έχει άλλη ημερομηνία στις δύο σελίδες, και μια νέα πηγή που ανανεώνεται δεν μπορεί να λείψει από καμία.
 *
 * Η ετυμηγορία είναι του `freshness.ts`, με το ρολόι κάθε πηγής: το run για τον καιρό, η ώρα της λήψης για το κύμα, η νεότερη ημέρα
 * για τον δορυφόρο.
 */
import { conclusions, type Conclusion, type Topic } from './conclusions.ts';
import { sentinel2Latest, sentinel2Availability } from './sentinel2.ts';
import { oceanColourLatest, oceanColourAvailabilityOf } from './oceanColour.ts';
import { efasForcingLatest, efasForcingAvailabilityOf } from './efasForcing.ts';
import { camsAirLatest, camsAirAvailabilityOf } from './camsAir.ts';
import { copernicusWaves } from './waves.ts';
import { HOME } from '../regions.ts';
import { official } from './official.ts';
import {
  forecastArtefactAvailability, officialStatusAvailability, officialSyncNotice, seaSurfaceAvailability, weatherRunAvailability, type AvailabilityVerdict,
  CAMS_AQ_STALE_AFTER_H, EFAS_LATENCY_DAYS, OFFICIAL_SYNC_NOTICE_DAYS, SEA_STALE_AFTER_D, SENTINEL2_RECENT_DAYS, WAVE_FORECAST_STALE_AFTER_HOURS, WEATHER_STALE_AFTER_H,
} from '../freshness.ts';

type Read = { k: string; iso: string | null; verdict: AvailabilityVerdict };
/**
 * `clock` = η στιγμή που κρίνεται, `due` = από πότε και μετά λέγεται πρόσφατη: τα ίδια όρια με την ετυμηγορία, ώστε στην /status η
 * κουκκίδα μιας πρόσφατης πηγής να μη βγαίνει ποτέ έξω από τη ζώνη της. Στο κύμα κρίνεται η λήψη, όχι το δελτίο που γράφεται.
 */
export type Latest = Read & { clock: number | null; due: number; late: boolean };

const H = 3_600_000, DAY = 24 * H;
const SPAN: Record<string, number> = {
  'icon-eu': WEATHER_STALE_AFTER_H * H, cams: CAMS_AQ_STALE_AFTER_H * H, waves: WAVE_FORECAST_STALE_AFTER_HOURS * H, sst: SEA_STALE_AFTER_D * DAY,
  s2: SENTINEL2_RECENT_DAYS * DAY, oc: SENTINEL2_RECENT_DAYS * DAY, efas: (EFAS_LATENCY_DAYS + 3) * DAY, diavgeia: OFFICIAL_SYNC_NOTICE_DAYS * DAY,
};

/** Κλειδί = `SourceCard.key` του `provenance.ts`. */
export function latestOf(now: Date): Record<string, Latest> {
  const said = Object.fromEntries(conclusions(now, HOME).map((c) => [c.topic, c])) as Record<Topic, Conclusion>;
  const s2 = sentinel2Latest(), oc = oceanColourLatest(), ef = efasForcingLatest(), cams = camsAirLatest(HOME), waves = copernicusWaves(), o = official();
  const step = waves?.times.filter((t) => Date.parse(t) <= now.getTime()).at(-1) ?? null;
  const read: Record<string, Read> = {
    'icon-eu': { k: 'Νεότερη πρόγνωση', iso: said.weather.base, verdict: weatherRunAvailability({ runAt: said.weather.base }, now) },
    cams: { k: 'Νεότερη πρόγνωση', iso: cams?.base_time ?? null, verdict: camsAirAvailabilityOf(cams, now) },
    waves: { k: 'Νεότερη πρόγνωση', iso: said.wave.base, verdict: forecastArtefactAvailability({ bulletinAt: said.wave.base, fetchedAt: waves?._meta.fetched_at, stepValidAt: step }, now) },
    sst: { k: 'Νεότερη ημέρα', iso: said.sea.base, verdict: seaSurfaceAvailability({ lastDay: said.sea.base, seen: said.sea.speaks }, now) },
    s2: { k: 'Νεότερη εικόνα', iso: s2?.acquired_at ?? null, verdict: sentinel2Availability(s2, now) },
    oc: { k: 'Νεότερος χάρτης', iso: oc?.image?.date ?? null, verdict: oceanColourAvailabilityOf(oc, now) },
    efas: { k: 'Νεότερη ημέρα', iso: ef?.latest?.day ?? null, verdict: efasForcingAvailabilityOf(ef, now) },
    diavgeia: { k: 'Τελευταίος έλεγχος', iso: o.syncedAt, verdict: officialStatusAvailability(o.asOf) },
  };
  const today = Date.parse(now.toISOString().slice(0, 10)), sync = officialSyncNotice(o.syncedAt, now).notice;
  return Object.fromEntries(Object.entries(read).map(([key, l]) => {
    const clock = key === 'waves' ? waves?._meta.fetched_at : l.iso;
    // Η θερμοκρασία του δορυφόρου κρίνεται σε ολόκληρες ημέρες. Η Διαύγεια δεν παλιώνει· αυτό που αργεί είναι ο δικός μας έλεγχος.
    return [key, { ...l, clock: clock ? Date.parse(clock) : null, due: (key === 'sst' ? today : now.getTime()) - SPAN[key], late: key === 'diavgeia' ? sync : l.verdict.value !== 'CURRENT' }];
  }));
}
