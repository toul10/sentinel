/**
 * «Ώρα με την ώρα»: άνεμος και βροχή σε ΔΥΟ γραφήματα με κοινό άξονα χρόνου, ποτέ δύο κλίμακες στο ίδιο. Ο άξονας του ανέμου είναι
 * οι βαθμίδες Beaufort, η ίδια δημόσια κλίμακα που γράφει η πρόταση. Ώρες και ημέρες σε ώρα Ελλάδας. Μηδέν JS.
 */
import { frame, geo, pc, gc, text, thin, type Tick } from './frame.ts';
import { athens, dec } from '../ui/time.ts';
import { BEAUFORT_MS, beaufort, type Hour } from '../reference/weather.ts';

export const WIND = '#23365F', RAIN = '#3F74B5';
const GRID = '#D8E0EF', INK = '#17203A', REF = '#4F5B78';
const WEEK = ['Κυρ', 'Δευ', 'Τρί', 'Τετ', 'Πέμ', 'Παρ', 'Σάβ'];
const dayName = (date: string) => { const d = new Date(`${date}T12:00:00Z`); return `${WEEK[d.getUTCDay()]} ${d.getUTCDate()}/${d.getUTCMonth() + 1}`; };
const GUTTER = { l: 30, r: 4 }, PLOT = 200;

/** Μεσάνυχτα και ετικέτες ώρας, κοινά στα δύο γραφήματα. Μια ημέρα με λιγότερες από 8 ώρες δεν χωρά το όνομά της. */
function timeAxis(hours: Hour[]) {
  const n = hours.length, a = hours.map((h) => athens(h.at));
  const starts = a.flatMap((x, i) => (i === 0 || x.date !== a[i - 1].date ? [i] : []));
  const midnights = starts.filter((i) => i > 0).map((i) => `<line x1="${pc((i / n) * 100)}" x2="${pc((i / n) * 100)}" y1="0" y2="100%" stroke="#BAC4DA" stroke-width="1"/>`).join('');
  const days = starts.flatMap((i, k) => ((starts[k + 1] ?? n) - i >= 8 ? [text(pc((i / n) * 100), '0', dayName(a[i].date), { anchor: 'start', dx: 5, dy: '-.6em', fill: INK, cls: 'ch-b' })] : [])).join('');
  const ticks: Tick[] = a.flatMap((x, i) => (x.hour % 6 === 0 && x.hour !== 0 ? [{ at: (i + 0.5) / n, label: `${String(x.hour).padStart(2, '0')}:00` }] : []));
  const cls = thin(ticks, GUTTER.l + GUTTER.r, { gap: 6 });
  const clock = ticks.map((t, k) => text(pc(t.at * 100), '100%', t.label, { anchor: 'middle', dy: 18, cls: cls[k] || undefined })).join('');
  // Η ώρα που ΤΕΛΕΙΩΝΕΙ στη χρονοσήμανση i, με την ημέρα που αρχίζει: «Τετ 23/12, 23:00–00:00».
  const hour = (i: number) => { const s = athens(new Date(Date.parse(hours[i].at) - 3_600_000).toISOString()); return `${dayName(s.date)}, ${s.clock}–${a[i].clock}`; };
  return { n, midnights, days, clock, hour, when: (i: number) => `${dayName(a[i].date)}, ${a[i].clock}` };
}
const hover = (n: number, tip: (i: number) => string | null) => Array.from({ length: n }, (_, i) => {
  const said = tip(i);
  return said === null ? '' : `<rect x="${pc((i / n) * 100)}" y="0%" width="${pc(100 / n)}" height="100%" fill="transparent"><title>${said}</title></rect>`;
}).join('');

export function windChart(hours: Hour[], says: { upto: number; claim: string }, ids: { title: string; desc: string }): string {
  const t = timeAxis(hours), open = / ή /.test(says.claim);
  // Η γραμμή της πρότασης: «έως 4» = ως το τέλος της βαθμίδας 4. «8 ή περισσότερο» = η αρχή της βαθμίδας 8.
  const said = open ? BEAUFORT_MS[says.upto - 1 < 7 ? says.upto - 1 : 7] : BEAUFORT_MS[Math.min(says.upto, 11)];
  const most = Math.max(said, ...hours.map((h) => h.wind));
  const top = BEAUFORT_MS.find((x) => x > most && x >= 10.8) ?? 40;
  const y = (v: number) => 100 - (v / top) * 100;
  const edges = [0, ...BEAUFORT_MS.filter((x) => x <= top)];
  const grid = edges.map((e) => `<line x1="0" x2="100%" y1="${pc(y(e))}" y2="${pc(y(e))}" stroke="${GRID}" stroke-width="1"/>`).join('')
    // Σε θύελλα οι χαμηλές βαθμίδες στενεύουν: όπου δεν χωρά ο αριθμός μένει μόνο η γραμμή της.
    + edges.slice(1, -1).map((e, k) => (((edges[k + 2] - e) / top) * PLOT >= 13 ? text('0', pc(y((e + edges[k + 2]) / 2)), String(k + 1), { anchor: 'end', dx: -8, dy: '.35em' }) : '')).join('');
  const line = `<path d="M${hours.map((h, i) => `${gc(((i + 0.5) / t.n) * 100)} ${gc(y(h.wind))}`).join('L')}" fill="none" stroke="${WIND}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/>`;
  const peak = hours.reduce((m, h, i) => (h.wind > hours[m].wind ? i : m), 0);
  return frame({
    titleId: ids.title, describedBy: ids.desc,
    title: `Άνεμος στην πρόγνωση, ώρα με την ώρα, σε μποφόρ. Ψηλότερα: ${beaufort(hours[peak].wind)} μποφόρ, ${t.when(peak)}. Η πρόταση γράφει ${says.claim}.`,
    gutter: { ...GUTTER, t: 26, b: 28 }, height: PLOT,
    body: grid + t.midnights + t.days + t.clock
      + `<line x1="0" x2="100%" y1="${pc(y(said))}" y2="${pc(y(said))}" stroke="${REF}" stroke-width="1.5" stroke-dasharray="5 4"/>`
      + text('100%', pc(y(said)), `η πρόταση: ${says.claim}`, { anchor: 'end', dy: -7, fill: INK, cls: 'ch-b' })
      + geo(line)
      + `<circle cx="${pc(((peak + 0.5) / t.n) * 100)}" cy="${pc(y(hours[peak].wind))}" r="4.5" fill="${WIND}" stroke="#FFFFFF" stroke-width="2"/>`
      + hover(t.n, (i) => `${t.when(i)}: ${beaufort(hours[i].wind)} μποφόρ (${dec(hours[i].wind)} m/s)`),
  });
}

/** `alone`: χωρίς το γράφημα του ανέμου από πάνω, οι ημέρες γράφονται εδώ. */
export function rainChart(hours: Hour[], total: number, ids: { title: string; desc: string }, alone = false): string {
  const t = timeAxis(hours), most = Math.max(...hours.map((h) => h.rain));
  const top = [2, 4, 6, 10, 20, 40, 80].find((x) => x >= most) ?? Math.ceil(most / 10) * 10;
  const y = (v: number) => 100 - (v / top) * 100;
  const grid = [0, top / 2, top].map((v) => `<line x1="0" x2="100%" y1="${pc(y(v))}" y2="${pc(y(v))}" stroke="${GRID}" stroke-width="1"/>`
    + text('0', pc(y(v)), String(v), { anchor: 'end', dx: -8, dy: '.35em' })).join('');
  const bars = hours.flatMap((h, i) => (h.rain > 0
    ? [`<rect x="${pc(((i + 0.14) / t.n) * 100)}" y="${pc(y(h.rain))}" width="${pc(72 / t.n)}" height="${pc((h.rain / top) * 100)}" fill="${RAIN}"/>`] : [])).join('');
  return frame({
    titleId: ids.title, describedBy: ids.desc,
    title: `Βροχή στην πρόγνωση, ώρα με την ώρα, σε χιλιοστά. Σύνολο ${dec(total)} mm.`,
    gutter: { ...GUTTER, t: alone ? 26 : 10, b: 28 }, height: 96,
    // Το Open-Meteo δίνει τη βροχή της ώρας που ΤΕΛΕΙΩΝΕΙ στη χρονοσήμανση.
    body: grid + t.midnights + (alone ? t.days : '') + bars + t.clock + hover(t.n, (i) => (hours[i].rain > 0 ? `${t.hour(i)}: ${dec(hours[i].rain)} mm` : null)),
  });
}
