/**
 * Τα δύο γραφήματα της «Μεθόδου» που στέκονται έξω από τα κουτιά (D-68): πού δεν εμπιστευόμαστε το μοντέλο. Οξυγόνο στην επιφάνεια
 * μείον οξυγόνο στον πυθμένα, όργανο δίπλα σε μοντέλο, και ο εβδομαδιαίος ρυθμός της χλωροφύλλης του. Ορισμοί: docs/24 §2.23 και §2.14.
 */
import { esc, frame, gc, geo, pc, text, thin, thinEven } from './frame.ts';
import { dec, MON } from '../ui/time.ts';
import { LINE, OBS, WARM } from './season.ts';

/** Το μοντέλο φορά το χρώμα της κουκκίδας του στην ετικέτα πηγής (`--silt`), το όργανο το δικό του (`--teal`). */
export const MODEL = '#8A5A22';
const ZERO = '#8E9CBB', GRID = '#D8E0EF';
const MONTHS = ['Ιανουάριος', 'Φεβρουάριος', 'Μάρτιος', 'Απρίλιος', 'Μάιος', 'Ιούνιος', 'Ιούλιος', 'Αύγουστος', 'Σεπτέμβριος', 'Οκτώβριος', 'Νοέμβριος', 'Δεκέμβριος'];
const sg = (v: number) => (v > 0 ? '+' : '') + dec(v, 2);

export type OxygenMonth = { month: number; measured: number; model: number };

export function oxygenChart(rows: OxygenMonth[], ids: { title: string; desc: string }): string {
  if (rows.length !== 12) throw new Error(`oxygenChart: ${rows.length} μήνες`);
  const all = rows.flatMap((r) => [r.measured, r.model]);
  const hi = Math.ceil(Math.max(...all) * 2 + 0.5) / 2, lo = -1;
  if (Math.min(...all) <= lo + 0.2) throw new Error('oxygenChart: η κλίμακα δεν χωρά το μοντέλο');
  const y = (v: number) => ((hi - v) / (hi - lo)) * 100, cx = (i: number) => ((i + 0.5) / 12) * 100, w = 2.7;
  const grid = Array.from({ length: Math.floor(hi) - lo + 1 }, (_, i) => lo + i).map((t) =>
    `<line x1="0" x2="100%" y1="${pc(y(t))}" y2="${pc(y(t))}" stroke="${t === 0 ? ZERO : GRID}" stroke-width="${t === 0 ? 1.5 : 1}"/>`
    + text('0', pc(y(t)), dec(t, 0), { anchor: 'end', dx: -8, dy: '.35em' })).join('');
  const bar = (x: number, v: number, fill: string) =>
    `<rect x="${pc(x)}" y="${pc(Math.min(y(v), y(0)))}" width="${pc(w)}" height="${pc(Math.abs(y(v) - y(0)))}" fill="${fill}"/>`;
  const bars = rows.map((r, i) =>
    `<g><title>${esc(`${MONTHS[r.month - 1]}: όργανα ${sg(r.measured)}, μοντέλο ${sg(r.model)} mg/L`)}</title>`
    + bar(cx(i) - w - 0.2, r.measured, OBS) + bar(cx(i) + 0.2, r.model, MODEL) + '</g>').join('');
  const cls = thinEven(rows.map((r, i) => ({ at: cx(i) / 100, label: MON[r.month - 1] })), 42, 8);
  const months = rows.map((r, i) => text(pc(cx(i)), '100%', MON[r.month - 1], { anchor: 'middle', dy: 20, cls: cls[i] || undefined })).join('');
  const say = (at: string, dy: number, s: string) => text('0', at, s, { dx: 4, dy });
  return frame({
    titleId: ids.title, describedBy: ids.desc,
    title: 'Οξυγόνο στην επιφάνεια μείον οξυγόνο στον πυθμένα, ανά μήνα: όργανα του ΕΚΒΥ δίπλα στο μοντέλο Copernicus',
    gutter: { l: 30, r: 12, t: 26, b: 30 }, height: 300,
    body: grid + bars + months + say('0%', 12, 'περισσότερο στην επιφάνεια') + say('100%', -6, 'περισσότερο στον πυθμένα')
      + text('0', '0%', 'mg/L', { anchor: 'middle', dx: -10, dy: -12 }),
  });
}

/** Πόσο μοιάζει κάθε ημέρα με τον εαυτό της πριν από 1 έως 30 ημέρες. 1 = ίδια πορεία, 0 = καμία σχέση. */
export function combChart(chl: number[], sst: number[], ids: { title: string; desc: string }): string {
  const n = chl.length, lo = Math.min(-0.3, ...chl), hi = 1;
  if (sst.length !== n) throw new Error('combChart: οι δύο σειρές έχουν άλλο μήκος');
  const x = (i: number) => ((i + 0.5) / n) * 100, y = (v: number) => ((hi - v) / (hi - lo)) * 100, w = 58 / n;
  const grid = [0, 0.5, 1].map((t) =>
    `<line x1="0" x2="100%" y1="${pc(y(t))}" y2="${pc(y(t))}" stroke="${t === 0 ? ZERO : GRID}" stroke-width="${t === 0 ? 1.5 : 1}"/>`
    + text('0', pc(y(t)), dec(t, t === 0.5 ? 1 : 0), { anchor: 'end', dx: -8, dy: '.35em' })).join('');
  const bars = chl.map((v, i) => {
    const week = (i + 1) % 7 === 0;
    return `<rect x="${pc(x(i) - w / 2)}" y="${pc(Math.min(y(v), y(0)))}" width="${pc(w)}" height="${pc(Math.abs(y(v) - y(0)))}" fill="${week ? LINE : '#7F8DAE'}">`
      + `<title>${esc(`${i + 1} ${i ? 'ημέρες' : 'ημέρα'} πριν: ${dec(v, 2)}, θερμοκρασία ${dec(sst[i], 2)}`)}</title></rect>`;
  }).join('');
  const days = chl.map((_, i) => i + 1).filter((d) => d % 7 === 0);
  const cls = thin(days.map((d) => ({ at: x(d - 1) / 100, label: `${d} ημέρες` })), 42, { together: true, gap: 8 });
  const axis = days.map((d, k) => text(pc(x(d - 1)), '100%', `${d} ημέρες`, { anchor: 'middle', dy: 20, cls: cls[k] || undefined })).join('');
  const line = `M${sst.map((v, i) => `${gc(x(i))} ${gc(y(v))}`).join('L')}`;
  return frame({
    titleId: ids.title, describedBy: ids.desc,
    title: 'Μοντέλο: πόσο μοιάζει κάθε ημέρα με όσες πέρασαν, από 1 έως 30 ημέρες πριν. Στήλες η χλωροφύλλη, γραμμή η θερμοκρασία',
    gutter: { l: 30, r: 12, t: 12, b: 30 }, height: 280,
    body: grid + bars
      + geo(`<path d="${line}" fill="none" stroke="${WARM}" stroke-width="2.5" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>`) + axis,
  });
}
