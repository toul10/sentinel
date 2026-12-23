/**
 * ΟΙ ΩΡΕΣ ΠΙΣΩ ΑΠΟ ΤΗΝ ΠΡΟΤΑΣΗ ΤΟΥ ΚΑΙΡΟΥ (Φάση 3, D-63 · docs/24 §2.114).
 *
 * Ακριβώς το ίδιο παράθυρο με το `tools/conclusions/rules.py`: από την ώρα που βγήκε η πρόταση ως το `window_end`. Όταν η πρόταση
 * σωπαίνει ή έχει λήξει, δεν υπάρχουν ούτε ώρες. Διαβάζει ΜΟΝΟ αρχεία του repo.
 *
 * Η ΤΙΜΗ ΕΙΝΑΙ ΜΟΝΤΕΛΟ, ΧΩΡΙΣ ΤΗ ΔΙΟΡΘΩΣΗ: το μοντέλο δείχνει συνήθως λιγότερο άνεμο από το όργανο του αεροδρομίου, γι' αυτό το «έως» της
 * πρότασης είναι ψηλότερα από τη γραμμή. Το γράφημα δείχνει και τα δύο, αλλιώς θα διαβαζόταν ότι η πρόταση υπερβάλλει.
 */
import { derivedJson, type Region } from '../regions.ts';
import { behind } from './conclusions.ts';

/** Κλίμακα Beaufort του WMO, m/s: η αρχή κάθε βαθμίδας από το 1. Ίδια με το `BEAUFORT_MS` του rules.py (`weather.test.ts`). */
export const BEAUFORT_MS = [0.3, 1.6, 3.4, 5.5, 8.0, 10.8, 13.9, 17.2, 20.8, 24.5, 28.5, 32.7] as const;
export const beaufort = (ms: number): number => BEAUFORT_MS.filter((x) => Math.round(ms * 10) / 10 >= x).length;
/** Οι έξι βαθμίδες του European Air Quality Index, από την καλύτερη. Ίδιες με το `EAQI_EL` του rules.py. */
export const EAQI_EL = ['καλή', 'αρκετά καλή', 'μέτρια', 'κακή', 'πολύ κακή', 'εξαιρετικά κακή'] as const;

export type Hour = { at: string; wind: number; rain: number };
/** Άνεμος και βροχή δοκιμάζονται χωριστά (`rules.PARTS`): το μισό που δεν πέρασε στην περιοχή είναι null, και δεν σχεδιάζεται. */
export type WeatherHours = { hours: Hour[]; run: string; validUntil: string; wind: { upto: number; claim: string } | null; rain: { total: number } | null };

type Forecast = { _meta: { run_at: string; fetched_at: string; cell: { lat: number; lon: number } }; times: string[]; series: { wind_speed_ms: (number | null)[]; precipitation_mm: (number | null)[] } };

const load = (r: Region): Forecast | null => derivedJson(r, 'weather_forecast.json');

/** Ποιο run, πότε κατέβηκε, ποιο κελί. Καμία τιμή. null μόνο σε δοκιμαστική περιοχή χωρίς λήψη. */
export const forecastMeta = (r: Region) => load(r)?._meta ?? null;

export function hoursBetween(f: Forecast, from: string, to: string): Hour[] {
  const a = Math.floor(Date.parse(from) / 3_600_000) * 3_600_000, z = Date.parse(to);
  return f.times.flatMap((t, i): Hour[] => {
    const ms = Date.parse(t), wind = f.series.wind_speed_ms[i], rain = f.series.precipitation_mm[i];
    return ms >= a && ms < z && wind !== null && rain !== null ? [{ at: t, wind, rain }] : [];
  });
}

export function weatherHours(now: Date, r: Region): WeatherHours | null {
  const b = r.topics.includes('weather') ? behind('weather', now, r) : null;
  const f = b && load(r);
  if (!b || !f) return null;
  // Νεότερη λήψη από αυτήν που κρίθηκε θα έδειχνε άλλες ώρες από όσες λέει η πρόταση.
  if (f._meta.run_at !== b.said.base) throw new Error('weather_forecast.json και conclusions.json είναι από άλλο run — τρέξε το tools/conclusions/build.py');
  const claim = /(έως \d+|\d+)\s*μποφόρ( ή περισσότερο)?/.exec(b.said.text), upto: number | null = b.values.beaufort_upto;
  if ((upto === null) !== (claim === null)) throw new Error(`conclusions.json: η πρόταση του καιρού και οι τιμές της δεν συμφωνούν για τον άνεμο: «${b.said.text}»`);
  const hours = hoursBetween(f, b.from, b.values.window_end);
  return {
    hours, run: f._meta.run_at, validUntil: b.said.validUntil!,
    wind: upto === null || !claim ? null : { upto, claim: claim[0] },
    rain: b.values.rain_mm === null ? null : { total: hours.reduce((s, h) => s + h.rain, 0) },
  };
}
