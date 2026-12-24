/**
 * Γράφημα «δώδεκα μήνες δίπλα στα συνηθισμένα»: μία γραμμή, η ζώνη όπου έπεσαν τα 8 στα 10 προηγούμενα έτη, και χρώμα ΜΟΝΟ εκεί που η
 * γραμμή βγαίνει από τη ζώνη. Μηδέν JS: τα tooltips είναι `<title>` σε αόρατες εβδομαδιαίες λωρίδες.
 */
import { frame, geo, pc, gc, text, thinEven, type Tick } from './frame.ts';
import { MON, dec, fmtDate, fmtDay } from '../ui/time.ts';
import type { SeaDay } from '../reference/seaSeason.ts';

export const LINE = '#23365F', COLD = '#3F74B5', WARM = '#C4622D', BAND = '#CDD6E8', USUAL = '#4F5B78';
/** Μέτρηση τρίτου μέσα στο νερό ή στον αέρα: το ίδιο `--teal` με την κουκκίδα της ετικέτας πηγής. */
export const OBS = '#0F6C79';
const T = (v: number) => `${dec(v)}\u00a0°C`;

/** Τα πολύγωνα ανάμεσα στη γραμμή και στην άκρη της ζώνης, με τα σημεία τομής υπολογισμένα. */
export function outside(xs: number[], v: number[], edge: number[], side: 1 | -1): [number, number][][] {
  const out: [number, number][][] = [];
  let top: [number, number][] = [], base: [number, number][] = [];
  const over = (i: number) => side * (v[i] - edge[i]) > 0;
  const flush = () => { if (top.length > 1) out.push([...top, ...base.reverse()]); top = []; base = []; };
  for (let i = 0; i < xs.length; i++) {
    if (i > 0 && over(i) !== over(i - 1)) {
      const a = v[i - 1] - edge[i - 1], b = v[i] - edge[i], t = a / (a - b);
      const x = xs[i - 1] + t * (xs[i] - xs[i - 1]), y = v[i - 1] + t * (v[i] - v[i - 1]);
      top.push([x, y]); base.push([x, y]);
      if (!over(i)) flush();
    }
    if (over(i)) { top.push([xs[i], v[i]]); base.push([xs[i], edge[i]]); }
  }
  flush();
  return out;
}

export function seasonChart(days: SeaDay[], near: string, ids: { title: string; desc: string }): string {
  const n = days.length, last = days[n - 1];
  const lo = Math.floor(Math.min(...days.map((d) => Math.min(d.low, d.value))) / 2) * 2 - 1;
  const hi = Math.ceil(Math.max(...days.map((d) => Math.max(d.high, d.value))) / 2) * 2 + 1;
  const x = (i: number) => (i / (n - 1)) * 100, y = (v: number) => ((hi - v) / (hi - lo)) * 100;
  // Μία ημέρα ναι, μία όχι, μετρώντας από το τέλος: ο μέσος 7 ημερών δεν έχει λεπτομέρεια που να χάνεται.
  const pick = days.map((_, i) => i).filter((i) => (n - 1 - i) % 2 === 0);
  const pt = (i: number, v: number) => `${gc(x(i))} ${gc(y(v))}`;
  const path = (f: (d: SeaDay) => number) => `M${pick.map((i) => pt(i, f(days[i]))).join('L')}`;
  const poly = (fill: string, pts: string) => `<polygon points="${pts}" fill="${fill}"/>`;
  const band = [...pick.map((i) => [x(i), days[i].high]), ...[...pick].reverse().map((i) => [x(i), days[i].low])]
    .map(([a, b]) => `${gc(a)},${gc(y(b))}`).join(' ');
  const zone = (side: 1 | -1) => outside(pick.map(x), pick.map((i) => days[i].value), pick.map((i) => (side > 0 ? days[i].high : days[i].low)), side)
    .map((p) => poly(side > 0 ? WARM : COLD, p.map(([a, b]) => `${gc(a)},${gc(y(b))}`).join(' '))).join('');

  const ticks = Array.from({ length: Math.floor(hi / 5) - Math.ceil(lo / 5) + 1 }, (_, i) => (Math.ceil(lo / 5) + i) * 5);
  const grid = ticks.map((t) => `<line x1="0" x2="100%" y1="${pc(y(t))}" y2="${pc(y(t))}" stroke="#D8E0EF" stroke-width="1"/>`
    + text('0', pc(y(t)), String(t), { anchor: 'end', dx: -8, dy: '.35em' })).join('');
  // Ο μήνας γράφεται στη μέση του, και μόνο αν χωρά ολόκληρος μέσα στο παράθυρο.
  const months: (Tick & { i: number })[] = days.flatMap((d, i) => (d.date.endsWith('-15') && i > 9 && i < n - 9 ? [{ i, at: i / (n - 1), label: MON[Number(d.date.slice(5, 7)) - 1] }] : []));
  const cls = thinEven(months, 58, 12);
  const axis = months.map((m, k) => text(pc(x(m.i)), '100%', m.label, { anchor: 'middle', dy: 20, cls: cls[k] || undefined })).join('');

  const weeks: string[] = [];
  for (let e = n - 1; e >= 0; e -= 7) {
    // Κάθε λωρίδα έχει την ημέρα της στη μέση: εκεί στέκεται ο δείκτης του chart.js.
    const s = Math.max(e - 3.5, 0), d = days[e];
    weeks.push(`<rect x="${pc(x(s))}" y="0%" width="${pc(x(e + 3.5) - x(s))}" height="100%" fill="transparent"><title>${fmtDate(d.date)}: ${T(d.value)}. Συνήθως ${T(d.usual)}, από ${dec(d.low)} ως ${dec(d.high)}</title></rect>`);
  }
  // Οι δύο αριθμοί που συγκρίνει η πρόταση, ο ένας κάτω από τον άλλο, στην πλευρά όπου η σειρά ΔΕΝ περνά: από κάτω όταν πέφτει, από
  // πάνω όταν ανεβαίνει. Το ύψος το δίνουν οι 110 τελευταίες ημέρες, όσες πιάνει μια ετικέτα στο στενότερο κινητό.
  const tail = days.slice(-110), falling = days[Math.max(n - 61, 0)].value > last.value;
  const edge = falling ? Math.min(...tail.map((d) => Math.min(d.low, d.value))) : Math.max(...tail.map((d) => Math.max(d.high, d.value)));
  const halo = 'paint-order="stroke" stroke="#FFFFFF" stroke-width="4" stroke-linejoin="round"';
  const ends = text('100%', pc(y(edge)), `${fmtDay(last.date)}: ${T(last.value)}`, { anchor: 'end', dy: falling ? 24 : -28, fill: '#17203A', cls: 'ch-b', extra: halo })
    + text('100%', pc(y(edge)), `συνήθως ${T(last.usual)}`, { anchor: 'end', dy: falling ? 41 : -11, fill: USUAL, extra: halo });

  return frame({
    titleId: ids.title, describedBy: ids.desc,
    title: `Θερμοκρασία επιφάνειας ${near}, ${fmtDate(days[0].date)} ως ${fmtDate(last.date)}, δίπλα στο συνηθισμένο εύρος από το 2008. Τελευταία τιμή ${T(last.value)}, συνήθως ${T(last.usual)}.`,
    gutter: { l: 32, r: 26, t: 12, b: 30 }, height: 320,
    body: grid
      + geo(poly(BAND, band) + zone(-1) + zone(1)
        + `<path d="${path((d) => d.usual)}" fill="none" stroke="${USUAL}" stroke-width="1.5" stroke-dasharray="4 4" vector-effect="non-scaling-stroke"/>`
        + `<path d="${path((d) => d.value)}" fill="none" stroke="${LINE}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/>`)
      + axis
      + `<circle cx="100%" cy="${pc(y(last.value))}" r="5" fill="${LINE}" stroke="#FFFFFF" stroke-width="2"/>`
      + ends + weeks.join(''),
  });
}
