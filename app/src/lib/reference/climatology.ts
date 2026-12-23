/**
 * Μηνιαίες ζώνες (μέσος ± τυπική απόκλιση) της κλιματολογίας Copernicus, σε μονάδες που
 * συγκρίνονται με τις μετρήσεις ΟΛΘ.
 *
 * Επαναχρησιμοποιεί το ../baseline (ίδιο climatology.json, ίδιο note, ίδιο κελί 40,479 N).
 * Εδώ προστίθεται ΜΟΝΟ μετατροπή μονάδων: το o2 του Copernicus είναι σε mmol/m³, ο ΟΛΘ
 * μετρά διαλυμένο οξυγόνο σε mg/L.
 *   1 mmol/m³ = 1 µmol/L · O₂ = 32 g/mol ⇒ 1 µmol/L = 32 µg/L = 0,032 mg/L.
 *   Άρα mg/L = mmol/m³ × 0,032. Η μετατροπή γράφεται και στη σελίδα, όχι μόνο εδώ.
 *
 * ΔΕΝ υπάρχει pH στην κλιματολογία που κατεβάσαμε (docs/70 §3.2: thetao, so, mlotst, chl, no3, o2).
 * Άρα για το pH δεν υπάρχει ζώνη — και δεν εφευρίσκεται.
 *
 * ΟΡΙΟ (docs/70 §7.1): το κελί είναι μεσο-κόλπος· ο μυχός είναι mask στεριάς στα 4,2 km.
 * Η ζώνη είναι περιφερειακό context, όχι baseline του λιμανιού — καμία σύγκριση εδώ δεν
 * παράγει verdict ή score.
 *
 * ΠΕΡΙΟΔΟΣ ΑΝΑΦΟΡΑΣ (docs/24 §2.2, §7.1 A5/A10): η ζώνη είναι κλιματολογία **1993–2020** του
 * προϊόντος — `referencePeriodEl`. Γράφεται ΡΗΤΑ σε κάθε λεζάντα: χωρίς την περίοδο, η ζώνη
 * διαβάζεται ως «το κανονικό», ενώ το μοντέλο δίνει τον κόλπο +0,88 °C πάνω από αυτήν.
 */
import { expected, meta, monthsEl, referencePeriodEl } from '../baseline/index.ts';
import * as patterns from './patterns.ts';

/**
 * ΠΟΣΟ ΠΑΝΩ ΑΠΟ ΤΗ ΖΩΝΗ ΕΙΝΑΙ Ο ΚΟΛΠΟΣ ΣΗΜΕΡΑ — διαβάζεται, δεν γράφεται (`24` §2.55).
 *
 * Μέχρι σήμερα ο αριθμός ήταν **καρφωμένος σε δύο σελίδες** (`+0,88 °C` σε `index.astro` και
 * `history.astro`) — παρά το ότι το ίδιο το `data/derived/climatology_daily.json` γράφει στο
 * `_meta` του: *«Για να μην ξαναγραφτεί ποτέ ο αριθμός με το χέρι: ο κώδικας που τον χρειάζεται
 * τον διαβάζει από εδώ.»* Η δέσμευση υπήρχε· δεν διαδόθηκε.
 *
 * Πηγή εδώ είναι το `a1_clim_bias.csv` του ίδιου pipeline (`tools/analysis/a1_seasonal.py` Q4),
 * που είναι **ο ίδιος ορισμός** με το `_meta` του JSON — επαληθεύτηκε αριθμητικά: ο μέσος των 12
 * μηνιαίων `bias_2019_2025` δίνει **0,8783**, δηλαδή ακριβώς το `bias_mean` του JSON.
 * Προτιμάται το CSV γιατί το app διαβάζει ήδη `patterns/` και δεν χρειάζεται νέο συγχρονισμό.
 */
export function biasVsReference(v: BandVar | 'so'): number {
  const rows = patterns.where(patterns.load('a1_clim_bias'), { var: v });
  patterns.expectCount(rows, 12, `μήνες στο a1_clim_bias για ${v}`);
  return rows.reduce((a, r) => a + r.num('bias_2019_2025'), 0) / rows.length;
}

/** mmol/m³ → mg/L για O₂: 32 g/mol ÷ 1000. */
export const O2_MMOL_M3_TO_MG_L = 0.032;

export type BandVar = 'thetao' | 'o2';

export interface MonthBand {
  /** 1–12 */
  month: number;
  avg: number;
  std: number;
}

/** Μονάδα εμφάνισης ανά μεταβλητή, ΜΕΤΑ τη μετατροπή. */
export const BAND_UNIT: Record<BandVar, string> = { thetao: '°C', o2: 'mg/L' };

/** Τι μετατροπή έγινε, για να το λέει η σελίδα δίπλα στο διάγραμμα. */
export const BAND_CONVERSION: Record<BandVar, string | null> = {
  thetao: null,
  o2: `mmol/m³ × ${String(O2_MMOL_M3_TO_MG_L).replace('.', ',')} (O₂ = 32 g/mol ÷ 1000)`,
};

/** Οι 12 μήνες μιας μεταβλητής, σε μονάδα εμφάνισης. Σπάει αν λείπει η μεταβλητή — δεν σιωπά. */
export function band(v: BandVar): MonthBand[] {
  const k = v === 'o2' ? O2_MMOL_M3_TO_MG_L : 1;
  return Array.from({ length: 12 }, (_, i) => {
    const e = expected(v, i + 1);
    if (!e) throw new Error(`climatology.json: λείπει η μεταβλητή «${v}»`);
    return { month: i + 1, avg: e.avg * k, std: e.std * k };
  });
}

export { meta, monthsEl, referencePeriodEl };
