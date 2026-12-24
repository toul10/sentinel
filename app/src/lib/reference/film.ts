/**
 * Η ΘΕΡΜΟΚΡΑΣΙΑ ΟΛΟΥ ΤΟΥ ΚΟΛΠΟΥ, ΗΜΕΡΑ ΜΕ ΤΗΝ ΗΜΕΡΑ, ΓΙΑ ΤΗ ΣΚΗΝΗ ΤΟΥ `/sea` (docs/50 D-68 · docs/24 §2.119).
 *
 * Διαβάζει το `app/public/scene/<περιοχή>-sea.json` (`tools/scene/sea_film.py`), το ίδιο που κατεβάζει και ο browser. ΑΠΟΛΥΤΟΙ ΒΑΘΜΟΙ, ΚΑΜΙΑ ΚΡΙΣΗ:
 * το «ασυνήθιστο» το λέει μόνο η πρόταση, για το ένα σημείο που δοκιμάστηκε. Αρχείο που λείπει, είναι παλιό ή άλλης περιοχής = καμία ενότητα.
 */
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { derivedJson, ROOT, type Region } from '../regions.ts';
import { read, RAMP } from '../scene/sea.js';
import { MON } from '../ui/time.ts';
import { ground, type SceneClient } from './scene.ts';

/** Πόσο παλιά μπορεί να είναι η νεότερη ημέρα. Πιο παλιά: η ενότητα φεύγει, γιατί δεν δείχνει πια τους «τελευταίους δύο μήνες». */
export const FILM_MAX_AGE_DAYS = 8;
const PUBLIC = join(ROOT, 'app', 'public');

export type FilmDay = { date: string; min: number; max: number; pin: number | null };
export type Film = {
  client: Pick<SceneClient, 'box' | 'km' | 'land_x' | 'sea_x' | 'files'> & { url: string; lo: number; hi: number; pin: [number, number]; near: string; days: [string, number, number][] };
  days: FilmDay[]; months: { name: string; at: number }[]; lo: number; hi: number; cells: number; still: Record<'wide' | 'tall', string>; ramp: string;
};

const load = (r: Region) => { const p = join(PUBLIC, 'scene', `${r.slug}-sea.json`); return existsSync(p) ? JSON.parse(readFileSync(p, 'utf8')) : null; };
const label = (iso: string) => new Intl.DateTimeFormat('el-GR', { timeZone: 'UTC', weekday: 'long', day: 'numeric', month: 'short' }).format(Date.parse(iso)).replace(',', '');

export function film(now: Date, r: Region, j = load(r)): Film | null {
  if (!r.scene || !r.sea || !j || j._meta.region !== r.slug) return null;
  const m = j._meta, t = read(j), first = Date.parse(m.from), day = (i: number) => new Date(first + i * 864e5).toISOString().slice(0, 10);
  if (now.getTime() - Date.parse(day(t.days - 1)) > FILM_MAX_AGE_DAYS * 864e5) return null;
  const b = m.box, { lat, lon } = r.sea.pixel, i0 = Math.floor(((b.north - lat) / (b.north - b.south)) * m.ny) * m.nx + Math.floor(((lon - b.west) / (b.east - b.west)) * m.nx);
  if (t.at(0, i0) === null) throw new Error(`${r.slug}-sea.json: το σημείο της πρότασης έπεσε στη στεριά — άλλο πλέγμα;`);
  const days = Array.from({ length: t.days }, (_, k): FilmDay => {
    let min = Infinity, max = -Infinity;
    for (let i = 0; i < t.cell.length; i++) { const v = t.at(k, i); if (v !== null) { min = Math.min(min, v); max = Math.max(max, v); } }
    return { date: day(k), min, max, pin: t.at(k, i0) };
  });
  /* Ολόκληροι βαθμοί για όλο το διάστημα: το ίδιο χρώμα σημαίνει το ίδιο κάθε ημέρα. */
  const lo = Math.floor(Math.min(...days.map((d) => d.min))), hi = Math.ceil(Math.max(...days.map((d) => d.max)));
  const sha = derivedJson(r, 'scene.json')._meta.film;
  if (!sha) return null;
  const still = (k: 'wide' | 'tall') => `/scene/${r.slug}-film-${k}.webp?v=${sha[k].slice(0, 8)}`;
  return {
    client: { ...ground(r), url: `/scene/${r.slug}-sea.json?v=${m.fetched_at.replace(/\D/g, '')}`, lo, hi, pin: [lon, lat], near: r.sea.near, days: days.map((d) => [label(d.date), d.min, d.max]) },
    /* Πού αρχίζει κάθε μήνας πάνω στον χάρακα. Ο πρώτος γράφεται στην αρχή του, όποια ημέρα κι αν είναι, εκτός αν τον πατά ο δεύτερος. */
    months: days.flatMap((d, i) => (i === 0 || d.date.endsWith('-01') ? [{ name: MON[Number(d.date.slice(5, 7)) - 1], at: Math.round((i / (t.days - 1)) * 1000) / 10 }] : [])).filter((x, i, all) => i > 0 || !all[1] || all[1].at > 16),
    days, lo, hi, cells: t.wet, still: { wide: still('wide'), tall: still('tall') },
    ramp: `linear-gradient(90deg,${RAMP.map((c: number[]) => `rgb(${c.join()})`).join()})`,
  };
}
