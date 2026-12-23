/**
 * SPARKLINES — ΚΑΘΑΡΕΣ ΣΥΝΑΡΤΗΣΕΙΣ, ΧΩΡΙΣ imports (design sprint 2026-09-14).
 *
 * ΤΡΕΙΣ ΚΑΝΟΝΕΣ:
 *  1. ΜΙΑ ΣΕΙΡΑ, ΜΙΑ ΠΗΓΗ. Η γραμμή δεν ενώνει ποτέ τιμές δύο προϊόντων (το Open-Meteo marine δεν
 *     «συνεχίζει» με δορυφόρο). Ο caller δίνει μία σειρά· αυτό το module δεν ξέρει να συγχωνεύει.
 *  2. ΚΕΝΟ = ΚΕΝΟ. `null` σπάει τη γραμμή σε νέο τμήμα (`M`). Ποτέ παρεμβολή, ποτέ μηδέν.
 *  3. ΤΟ ΜΕΛΛΟΝ ΔΕΝ ΖΩΓΡΑΦΙΖΕΤΑΙ. Ο caller κόβει ό,τι είναι μετά τη στιγμή της κλήσης (πρόγνωση).
 */

export type Pt = { t: string; v: number | null };

export type Spark = {
  /** `d` σε viewBox 0 0 W H (preserveAspectRatio none, non-scaling stroke). */
  d: string;
  min: number | null;
  max: number | null;
  first: string | null;
  last: string | null;
  lastXY: [number, number] | null;
  n: number;
};

export const W = 1000;
export const H = 100;

export function spark(pts: Pt[], pad = 8): Spark {
  const vals = pts.map((p) => p.v).filter((v): v is number => typeof v === 'number' && Number.isFinite(v));
  if (!pts.length || !vals.length) return { d: '', min: null, max: null, first: null, last: null, lastXY: null, n: 0 };
  const min = Math.min(...vals), max = Math.max(...vals);
  const span = max - min || 1;
  const x = (i: number) => (pts.length === 1 ? W / 2 : (i / (pts.length - 1)) * W);
  const y = (v: number) => pad + (1 - (v - min) / span) * (H - 2 * pad);
  let d = '';
  let pen = false;
  let lastXY: [number, number] | null = null;
  pts.forEach((p, i) => {
    if (typeof p.v !== 'number' || !Number.isFinite(p.v)) { pen = false; return; }
    const X = Number(x(i).toFixed(1)), Y = Number(y(p.v).toFixed(1));
    d += `${pen ? 'L' : 'M'}${X} ${Y}`;
    pen = true;
    lastXY = [X, Y];
  });
  const withV = pts.filter((p) => typeof p.v === 'number' && Number.isFinite(p.v));
  return { d, min, max, first: withV[0].t, last: withV[withV.length - 1].t, lastXY, n: vals.length };
}

/** Στήλες σε viewBox 0 0 W H: ύψος ανάλογο του max, δάπεδο 0. Ένα 0 γίνεται λεπτή γραμμή βάσης, όχι κενό. */
export function bars(values: number[], gap = 0.25): { x: number; w: number; y: number; h: number }[] {
  const max = Math.max(...values, 0);
  const step = W / Math.max(values.length, 1);
  return values.map((v, i) => {
    const h = max > 0 ? Math.max(4, (v / max) * (H - 4)) : 4;
    return { x: Number((i * step + (step * gap) / 2).toFixed(1)), w: Number((step * (1 - gap)).toFixed(1)), y: Number((H - h).toFixed(1)), h: Number(h.toFixed(1)) };
  });
}
