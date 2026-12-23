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
import { forecastArtefactAvailability, officialStatusAvailability, seaSurfaceAvailability, weatherRunAvailability, type AvailabilityVerdict } from '../freshness.ts';

export type Latest = { k: string; iso: string | null; verdict: AvailabilityVerdict };

/** Κλειδί = `SourceCard.key` του `provenance.ts`. */
export function latestOf(now: Date): Record<string, Latest> {
  const said = Object.fromEntries(conclusions(now, HOME).map((c) => [c.topic, c])) as Record<Topic, Conclusion>;
  const s2 = sentinel2Latest(), oc = oceanColourLatest(), ef = efasForcingLatest(), cams = camsAirLatest(HOME), waves = copernicusWaves(), o = official();
  const step = waves?.times.filter((t) => Date.parse(t) <= now.getTime()).at(-1) ?? null;
  return {
    'icon-eu': { k: 'Νεότερη πρόγνωση', iso: said.weather.base, verdict: weatherRunAvailability({ runAt: said.weather.base }, now) },
    cams: { k: 'Νεότερη πρόγνωση', iso: cams?.base_time ?? null, verdict: camsAirAvailabilityOf(cams, now) },
    waves: { k: 'Νεότερη πρόγνωση', iso: said.wave.base, verdict: forecastArtefactAvailability({ bulletinAt: said.wave.base, fetchedAt: waves?._meta.fetched_at, stepValidAt: step }, now) },
    sst: { k: 'Νεότερη ημέρα', iso: said.sea.base, verdict: seaSurfaceAvailability({ lastDay: said.sea.base, seen: said.sea.speaks }, now) },
    s2: { k: 'Νεότερη εικόνα', iso: s2?.acquired_at ?? null, verdict: sentinel2Availability(s2, now) },
    oc: { k: 'Νεότερος χάρτης', iso: oc?.image?.date ?? null, verdict: oceanColourAvailabilityOf(oc, now) },
    efas: { k: 'Νεότερη ημέρα', iso: ef?.latest?.day ?? null, verdict: efasForcingAvailabilityOf(ef, now) },
    diavgeia: { k: 'Τελευταίος έλεγχος', iso: o.syncedAt, verdict: officialStatusAvailability(o.asOf) },
  };
}
