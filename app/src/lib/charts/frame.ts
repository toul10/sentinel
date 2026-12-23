/**
 * ΚΟΙΝΟ ΠΛΑΙΣΙΟ ΓΡΑΦΗΜΑΤΩΝ — ένα σύστημα για τα 15 inline SVG των /air /climate /history /method /point.
 *
 * ΤΙ ΔΙΟΡΘΩΝΕΙ (2026-09-13, UX audit mobile, ευρήματα 2–3). Κάθε γράφημα ήταν ΕΝΑ SVG με viewBox
 * (520–1040 μονάδες), δηλαδή κείμενο και γεωμετρία κλιμακώνονταν μαζί. Στα 294 px του κινητού το
 * `font-size="10.5"` αποδιδόταν 2,5–4 px, το `min-width:700px` το ανέβασε σε 7,5–8,5 px με scroll, και
 * το δάπεδο ανά γράφημα (έως 1.205 px) το έφερε στα 11 px με ΑΚΟΜΗ περισσότερο scroll. Το πρόβλημα
 * δεν ήταν το μέγεθος: ήταν ότι κείμενο και γεωμετρία μοιράζονταν την ίδια κλίμακα.
 *
 * ΠΩΣ ΤΑ ΧΩΡΙΖΕΙ — χωρίς JS και χωρίς δεύτερο αντίγραφο κειμένου:
 *   • Το εξωτερικό `<svg role="img">` ΔΕΝ έχει viewBox: 1 μονάδα = 1 CSS px. Το κουτί του είναι ΑΚΡΙΒΩΣ
 *     η περιοχή σχεδίασης (πλάτος 100 %, ύψος σε rem). Θέσεις δεδομένων γράφονται σε ΠΟΣΟΣΤΑ του κουτιού
 *     (`x="37.5%"`), μεγέθη σε px: μια κουκκίδα r=3 μένει 3 px, ένα κείμενο μένει στο μέγεθος του CSS.
 *   • Ετικέτες άξονα = SVG `<text>` σε ποσοστιαία θέση, `overflow:visible` προς τα περιθώρια του `.ch-box`.
 *     ΓΙΑΤΙ ΟΧΙ HTML (που πρότεινε το brief): το `check_numbers.mjs` εξαιρεί τις ετικέτες άξονα επειδή το
 *     tag `text` ανήκει στα `SERIES_TAGS` («επαναλαμβανόμενη γραμμή σειράς»). Ένα `<span>` σε `<div>`
 *     θα έβγαινε με tag `div` και κάθε «18,0» ή «0,25» θα ζητούσε γραμμή στο docs/24.
 *   • Καμπύλες και ζώνες (`<path>`, `<polygon>`) = εσωτερικό `<svg viewBox="0 0 1000 1000"
 *     preserveAspectRatio="none">` με `vector-effect="non-scaling-stroke"`. Μόνο αυτά τεντώνονται — και
 *     μια γραμμή δεν έχει σχήμα να χαλάσει. Κουκκίδες, τρίγωνα και στήλες ΔΕΝ μπαίνουν εκεί.
 *   • Μακριές σημειώσεις (που δεν χωρούν σε μία γραμμή SVG) = `<p class="ch-note">` πάνω ή κάτω από το
 *     κουτί, ΜΕΣΑ στο ίδιο `.ch`: αναδιπλώνονται, και ταξιδεύουν με το screenshot του γραφήματος.
 *   • Αραίωση ετικετών με container queries (`thin()`): κάθε ετικέτα παίρνει την κλάση του μεγαλύτερου
 *     πλάτους στο οποίο δεν χωράει. Το CSS είναι στο `app.css` §ΙΓ.
 */

export const MUT = '#4F5B78';

export const esc = (s: string): string =>
  s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

/** Ποσοστό με δύο δεκαδικά: 0,01 % ενός κουτιού 1.000 px είναι 0,1 px. */
export const pc = (v: number): string => `${Number(v.toFixed(2)) || 0}%`;

/** Συντεταγμένη του εσωτερικού viewBox 0–1000 από ποσοστό (0–100). */
export const gc = (v: number): string => `${Number((v * 10).toFixed(1)) || 0}`;

const rem = (px: number): string => `${Number((px / 16).toFixed(4))}rem`;

/** Περιθώρια του κουτιού σχεδίασης σε CSS px — εκεί κάθονται οι ετικέτες. Γράφονται ως rem. */
export interface Gutter { l: number; r: number; t: number; b: number }

export interface FrameSpec {
  titleId: string;
  title: string;
  describedBy: string;
  gutter: Gutter;
  /** Ύψος της περιοχής σχεδίασης σε CSS px (γράφεται rem). */
  height?: number;
  /** Χάρτες: σταθερή αναλογία πλάτος/ύψος, ώστε ένα τετράγωνο να μένει τετράγωνο. */
  aspect?: [number, number];
  /** Σημειώσεις σε κείμενο (όχι HTML) — πριν ή μετά το κουτί. */
  before?: string[];
  after?: string[];
  /** Επιπλέον κλάση στο `.ch-box`. */
  boxClass?: string;
  body: string;
}

export function frame(s: FrameSpec): string {
  const g = s.gutter;
  const vars = [`--ch-l:${rem(g.l)}`, `--ch-r:${rem(g.r)}`, `--ch-t:${rem(g.t)}`, `--ch-b:${rem(g.b)}`];
  if (s.height !== undefined) vars.push(`--ch-h:${rem(s.height)}`);
  if (s.aspect) vars.push(`--ch-ar:${s.aspect[0]}/${s.aspect[1]}`);
  const note = (t: string) => `<p class="ch-note">${esc(t)}</p>`;
  return `<div class="ch" style="${vars.join(';')}">`
    + (s.before ?? []).map(note).join('')
    + `<div class="ch-box${s.boxClass ? ` ${s.boxClass}` : ''}">`
    + `<svg class="ch-svg${s.aspect ? ' ch-map' : ''}" role="img" aria-labelledby="${s.titleId}" aria-describedby="${s.describedBy}">`
    + `<title id="${s.titleId}">${esc(s.title)}</title>`
    + s.body
    + '</svg></div>'
    + (s.after ?? []).map(note).join('')
    + '</div>';
}

export interface TextOpt {
  anchor?: 'start' | 'middle' | 'end';
  dx?: number | string;
  dy?: number | string;
  fill?: string;
  cls?: string;
  /** Άλλα attributes αυτούσια (opacity, paint-order…). */
  extra?: string;
}

/** Ένα `<text>` σε ποσοστιαία θέση. Κανένα `font-size` attribute: το μέγεθος το δίνει το CSS σε rem. */
export function text(x: string, y: string, label: string, o: TextOpt = {}): string {
  return `<text x="${x}" y="${y}"`
    + (o.dx !== undefined ? ` dx="${o.dx}"` : '')
    + (o.dy !== undefined ? ` dy="${o.dy}"` : '')
    + (o.anchor ? ` text-anchor="${o.anchor}"` : '')
    + ` fill="${o.fill ?? MUT}"`
    + (o.cls ? ` class="${o.cls}"` : '')
    + (o.extra ? ` ${o.extra}` : '')
    + `>${esc(label)}</text>`;
}

/** Γεωμετρία που τεντώνεται: μόνο `<path>`/`<polygon>` χωρίς tooltip, σε συντεταγμένες 0–1000. */
export const geo = (children: string): string =>
  `<svg class="ch-geo" viewBox="0 0 1000 1000" preserveAspectRatio="none" width="100%" height="100%">${children}</svg>`;

/** Άγκυρα: νέα αρχή αξόνων σε ποσοστιαία θέση, με περιεχόμενο σε px (τρίγωνα, σταυρόνημα, περιστροφή). */
export const at = (x: string, y: string, children: string): string =>
  `<svg x="${x}" y="${y}" overflow="visible">${children}</svg>`;

/** Μονάδες viewBox → ποσοστό του κουτιού σχεδίασης. */
export function scale(L: number, T: number, pw: number, ph: number) {
  return {
    X: (u: number) => pc(((u - L) / pw) * 100),
    Y: (u: number) => pc(((u - T) / ph) * 100),
    W: (u: number) => pc((u / pw) * 100),
    H: (u: number) => pc((u / ph) * 100),
    /** Για το εσωτερικό viewBox 0–1000 του `geo()`. */
    gx: (u: number) => gc(((u - L) / pw) * 100),
    gy: (u: number) => gc(((u - T) / ph) * 100),
  };
}

// ─── Αραίωση ετικετών ──────────────────────────────────────────────────────────────────────────

/**
 * Κατώφλια πλάτους του `.ch` (CSS px σε root 16 px). Για καθένα υπάρχει ΕΝΑΣ κανόνας στο `app.css`
 * (`@container ch (max-width:…rem){.ch-svg .ch-hN{display:none}}`). Η λίστα και το CSS πρέπει να
 * συμφωνούν — το ελέγχει το `charts.test.ts`.
 */
export const THIN = [960, 800, 640, 560, 460, 400, 340, 300, 270, 240] as const;
/** Το στενότερο `.ch` που μετρήθηκε: `.chart` μέσα σε `details.fold.rail` στα 320 px viewport. */
const FLOOR = 210;
/** Μέγεθος κειμένου γραφήματος σε px — ίδιο με το `.ch-svg text{font-size:.72rem}`. */
export const FONT_PX = 11.52;

/**
 * Εκτίμηση πλάτους σε px για το system stack. ΒΑΘΜΟΝΟΜΗΜΕΝΗ 2026-09-13 σε headless Chrome (macOS) με
 * `getComputedTextLength()` στα 11,52 px: «2014» 29,2 · «Ιουν» 22,5 · «συγκρίσιμο» 60,9 · «+0,40» 32,6 ·
 * «S_KRIP» 39,8. Η πρώτη εκτίμηση (πεζά 0,6em, κεφαλαία 0,74em) έδινε «Ιουν» 29,3 — δηλαδή έκρυβε μήνες
 * που χωρούσαν, και στο desktop του /history (δοχείο 450 px) χάνονταν 2 από τους 12.
 */
export function textWidth(s: string, font = FONT_PX): number {
  let em = 0;
  for (const ch of s) {
    em += /\d/.test(ch) ? 0.64
      : /\s/.test(ch) ? 0.28
        : /[ΙIilίιϊΐ|.,:;'’]/.test(ch) ? 0.3
          : /[()«»]/.test(ch) ? 0.36
            : /[†_\-−+·]/.test(ch) ? 0.6
              : /[A-ZΑ-ΩΆΈΉΌΎΏ]/.test(ch) ? 0.7
                : /[a-z]/.test(ch) ? 0.5            // «r04c07» 40,1 px: r και c ≈ 0,47em
                  : 0.58;
  }
  return em * font;
}

export interface Tick { at: number; label: string; anchor?: 'start' | 'middle' | 'end' }

/**
 * Για κάθε ετικέτα άξονα x, η κλάση `ch-hN` του μεγαλύτερου κατωφλίου N στο οποίο ΚΡΥΒΕΤΑΙ ('' = ποτέ).
 * Κάθε κάδος (κάτω κατώφλι, N] αξιολογείται στο ΚΑΤΩ του άκρο — το στενότερο πλάτος όπου ισχύει ο κανόνας.
 * Μονότονο: ό,τι κρύβεται στα N κρύβεται και σε κάθε στενότερο. `together`: όλες ή καμία (π.χ. η σειρά
 * «συγκρίσιμο» — μια λέξη που λείπει από ένα μόνο έτος θα διαβαζόταν «αυτό δεν συγκρίνεται»).
 * Πάνω από το μεγαλύτερο κατώφλι φαίνονται όλες, όπως στο desktop.
 */
export function thin(ticks: Tick[], gutterPx: number, o: { together?: boolean; gap?: number } = {}): string[] {
  // 3 px ελάχιστο κενό: η εκτίμηση πλάτους είναι ήδη ~5 % πάνω από το μετρημένο.
  const gap = o.gap ?? 3;
  const cls = ticks.map(() => '');
  let alive = ticks.map((_, i) => i).sort((a, b) => ticks[a].at - ticks[b].at);
  THIN.forEach((bp, k) => {
    const w = (THIN[k + 1] ?? FLOOR) - gutterPx;
    let right = -Infinity;
    const keep = new Set<number>();
    for (const i of alive) {
      const c = ticks[i].at * w, tw = textWidth(ticks[i].label), a = ticks[i].anchor ?? 'middle';
      const l = a === 'middle' ? c - tw / 2 : a === 'end' ? c - tw : c;
      if (l >= right + gap) { keep.add(i); right = l + tw; }
    }
    const drop = o.together && keep.size < alive.length ? alive : alive.filter((i) => !keep.has(i));
    for (const i of drop) cls[i] = `ch-h${bp}`;
    alive = alive.filter((i) => !drop.includes(i));
  });
  return cls;
}

/**
 * Όπως το `thin`, για ετικέτες σε ίσες αποστάσεις (μήνες): όταν δεν χωρούν, φεύγει μία παρά μία. Το `thin` κρατά όποια
 * χωρά, και στο κινητό άφηνε «Ιαν, Απρ, Ιουν, Αυγ, Νοε»: άνισα κενά σε άξονα χρόνου διαβάζονται ως άνισος χρόνος.
 */
export function thinEven(ticks: Tick[], gutterPx: number, gap = 3): string[] {
  const cls = ticks.map(() => '');
  let alive = ticks.map((_, i) => i);
  THIN.forEach((bp, k) => {
    const w = (THIN[k + 1] ?? FLOOR) - gutterPx;
    const fits = () => alive.every((i, n) => n === 0
      || (ticks[i].at - ticks[alive[n - 1]].at) * w >= (textWidth(ticks[i].label) + textWidth(ticks[alive[n - 1]].label)) / 2 + gap);
    while (alive.length > 2 && !fits()) {
      for (const i of alive.filter((_, n) => n % 2 === 1)) cls[i] = `ch-h${bp}`;
      alive = alive.filter((_, n) => n % 2 === 0);
    }
  });
  return cls;
}
