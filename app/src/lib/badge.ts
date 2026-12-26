/**
 * ΤΡΙΑ ΛΕΞΙΛΟΓΙΑ, ΤΡΕΙΣ ΟΨΕΙΣ, ΕΝΑ COMPONENT (ia_plan 02, 2026-09-13).
 *
 *   • ΤΥΠΟΣ ΠΗΓΗΣ   — «από πού ήρθε αυτός ο αριθμός;»        → γεμάτο pale fill, γωνία 3 px
 *   • ΔΙΑΘΕΣΙΜΟΤΗΤΑ — «υπάρχει τιμή, και πόσο παλιά;»          → pill με περίγραμμα + γλύφος σχήματος
 *   • ΕΤΟΙΜΟΤΗΤΑ    — «τι επιτρέπεται να χτιστεί πάνω του;»    → λευκό, περίγραμμα, πάνω άκρο 3 px
 *
 * ΠΟΤΕ ΔΥΟ ΛΕΞΙΛΟΓΙΑ ΣΕ ΕΝΑ BADGE. Αν η διαθεσιμότητα και η ετοιμότητα μοιράζονταν όψη, το «ΜΗ
 * ΔΙΑΘΕΣΙΜΟ» (δεν ήρθε τιμή σήμερα) θα διαβαζόταν ίδιο με το «BLOCKED» (δεν επιτρέπεται μοντέλο) —
 * δύο εντελώς διαφορετικές αλήθειες. Γι' αυτό το `BadgeProps` είναι discriminated union: ένα badge
 * έχει ΕΝΑ `kind` και ΜΙΑ τιμή από το λεξιλόγιο αυτού του kind.
 *
 * ΓΙΑΤΙ ΟΧΙ ΑΡΙΣΤΕΡΗ ΜΠΑΡΑ ΣΤΗΝ ΕΤΟΙΜΟΤΗΤΑ (απόκλιση από το plan 02 §ii): το `design.test.ts` απαγορεύει border-left ≥ 3 px,
 * και λέει ρητά ότι η έμφαση κουτιού πάει στο ΠΑΝΩ άκρο. Ως το D-68 το αριστερό άκρο ήταν της ράγας προέλευσης, που αποσύρθηκε.
 *
 * ΚΑΘΑΡΕΣ ΣΥΝΑΡΤΗΣΕΙΣ, ΚΑΝΕΝΑ node:* IMPORT: το `badgeHtml()` θα τρέξει και σε client script
 * (`data.astro` legend, `map.astro` popups). Γι' αυτό ο τύπος `SourceClass` έρχεται από τον κατάλογο
 * ΜΟΝΟ ως τύπος (σβήνεται στο build) και η συντομογραφία `SOURCE_EL_COMPACT` είναι αντίγραφο που
 * το `badge.test.ts` κρατά ίσο με το `SOURCE_EL` του καταλόγου — ένα value import του
 * `reference/catalog.ts` θα έφερνε το `node:fs` στον browser.
 */
import type { SourceClass } from './reference/catalog.ts';

export type { SourceClass };

// ═══ (iii) ΤΥΠΟΣ ΠΗΓΗΣ ═══════════════════════════════════════════════════════════════════════

export const SOURCE_CLASSES = ['official', 'in_situ', 'satellite', 'model', 'meteorology', 'derived'] as const satisfies readonly SourceClass[];

/** Αγγλικά — ΜΟΝΟ τεκμηρίωση. Το «IN-SITU» δεν εμφανίζεται δημόσια (canon `taxonomy.catalog_source_classes`). */
export const SOURCE_EN: Record<SourceClass, string> = {
  official: 'OFFICIAL', in_situ: 'IN-SITU', satellite: 'SATELLITE',
  model: 'MODEL', meteorology: 'METEOROLOGY', derived: 'DERIVED',
};

/** Η δημόσια ετικέτα. Ο δορυφόρος γράφει «Παρατήρηση δορυφόρου» παντού (`docs/24` §5.6). Πεζά από το D-68: μια ετικέτα δεν φωνάζει δίπλα σε πρόταση. */
export const SOURCE_EL: Record<SourceClass, string> = {
  official: 'Επίσημη πηγή', in_situ: 'Μέτρηση', satellite: 'Παρατήρηση δορυφόρου',
  model: 'Μοντέλο', meteorology: 'Μετεωρολογία', derived: 'Παράγωγο',
};

/**
 * Συμπαγής μορφή — μόνο σε πυκνό πίνακα (`/data`, ≥ 20 γραμμές). ΙΣΗ με το `SOURCE_EL` του
 * `reference/catalog.ts` (το ελέγχει το `badge.test.ts`): αυτό διαβάζει σήμερα το `/data`.
 */
export const SOURCE_EL_COMPACT: Record<SourceClass, string> = { ...SOURCE_EL, satellite: 'Δορυφόρος' };

/** «Παράγωγο από …»: από τι υπολογίστηκε. */
export const FROM_EL: Record<SourceClass, string> = {
  official: 'από επίσημη πηγή', in_situ: 'από μέτρηση', satellite: 'από παρατήρηση δορυφόρου',
  model: 'από μοντέλο', meteorology: 'από μετεωρολογία', derived: 'από παράγωγο',
};

export const THIRD_PARTY_EL = 'Μέτρηση τρίτου';

export type Product = 'L3S' | 'L4' | 'REP';
/** Ίδια μορφή με τα chips που κλειδώνει το `point.test.ts` §5.6.2: L3S παρατήρηση, L4/REP ανάλυση. */
export const PRODUCT_EL: Record<Product, string> = {
  L3S: 'L3S (παρατήρηση)', L4: 'L4 (ανάλυση)', REP: 'L4 REP (ανάλυση)',
};

/** Τα μετρημένα pale ζεύγη του `/data` (`app.css` `.cls.*`). Καθρέφτης των `--src-*` του app.css. */
export const SOURCE_COLOR: Record<SourceClass, { fg: string; bg: string }> = {
  official:    { fg: '#7A1C4C', bg: '#F6E1EC' },
  in_situ:     { fg: '#0B4A52', bg: '#DCECEB' },
  satellite:   { fg: '#24475D', bg: '#DFE8EE' },
  model:       { fg: '#5C3C16', bg: '#F0E6DA' },
  meteorology: { fg: '#42611A', bg: '#E8EFDC' },
  derived:     { fg: '#3B5158', bg: '#E6ECEB' },
};

// ═══ (i) ΔΙΑΘΕΣΙΜΟΤΗΤΑ ═══════════════════════════════════════════════════════════════════════

/**
 * `NO_CURRENT_OBSERVATION` — ΝΕΟ, owner 2026-09-13 production closure (`freshness.ts` κλάση 4). Ο
 * δορυφόρος έχει ΔΥΟ απουσίες που δεν επιτρέπεται να μοιάζουν: «η αλυσίδα δεν παρέδωσε» (STALE /
 * UNAVAILABLE) και «το αρχείο ήρθε, αλλά σύννεφο, βροχή ή μάσκα ποιότητας κρύβουν το pixel» — που
 * είναι η κανονική κατάσταση του οπτικού/υπέρυθρου δορυφόρου, όχι βλάβη και όχι μηδέν.
 */
export const AVAILABILITY = ['CURRENT', 'STALE', 'UNAVAILABLE', 'NO_CURRENT_OBSERVATION', 'NOT_MEASURED'] as const;
export type Availability = (typeof AVAILABILITY)[number];

/**
 * Κανένα πράσινο, κανένα ✓ (`docs/24` §5.4).
 * `bg: null` = χωρίς fill: το κείμενο κάθεται στο έδαφος της σελίδας, άρα η αντίθεση μετριέται
 * στο ΧΕΙΡΟΤΕΡΟ από τα τρία εδάφη (--paper, --sand, --foam).
 */
export const AVAIL: Record<Availability, {
  label: string; glyph: string; fg: string; bg: string | null; border: 'solid' | 'dashed'; gloss: string;
}> = {
  CURRENT:        { label: 'Πρόσφατο',             glyph: '◆', fg: '#17203A', bg: null,      border: 'solid',
                    gloss: 'υπάρχει τιμή εντός του ορίου της πηγής' },
  STALE:          { label: 'Παλιό',                glyph: '◇', fg: '#6B4E05', bg: '#FFF4D6', border: 'solid',
                    gloss: 'υπάρχει τιμή, πιο παλιά από το όριο της πηγής — πάντα με ημερομηνία' },
  UNAVAILABLE:    { label: 'Μη διαθέσιμο',         glyph: '○', fg: '#3F4E6B', bg: null,      border: 'solid',
                    gloss: 'αναμενόταν τιμή και δεν ήρθε — πάντα με λόγο' },
  // ◐ = πηγή παρούσα, θέα κρυμμένη. Χωρίς fill: μετριέται στο χειρότερο έδαφος (--foam 6,99:1).
  NO_CURRENT_OBSERVATION:
                  { label: 'Καμία τρέχουσα παρατήρηση, η πηγή λειτουργεί', glyph: '◐', fg: '#3A4F7A', bg: null, border: 'solid',
                    gloss: 'το αρχείο της ημέρας ήρθε, αλλά σύννεφα, βροχή ή μάσκα ποιότητας κρύβουν το σημείο — δεν είναι βλάβη πηγής ούτε μηδέν' },
  NOT_MEASURED:   { label: 'Δεν μετριέται',         glyph: '—', fg: '#4F5B78', bg: null,      border: 'dashed',
                    gloss: 'καμία πηγή του έργου δεν το μετρά' },
};

// ═══ (ii) ΕΤΟΙΜΟΤΗΤΑ ═════════════════════════════════════════════════════════════════════════

export const READINESS = ['READY', 'SHADOW', 'RESEARCH', 'DESCRIPTIVE', 'BLOCKED', 'REJECTED'] as const;
export type Readiness = (typeof READINESS)[number];

/**
 * Οι ετικέτες μένουν ΑΓΓΛΙΚΑ, όπως στο canon — τεχνικοί όροι που ταυτίζονται με το closure.
 * Κανένα πράσινο για READY: ένα πράσινο «READY» δίπλα στο «Οξυγόνο» θα διαβαζόταν «εντάξει».
 * `edge` = το πάνω άκρο 3 px (μη-κειμενικό, διακοσμητικό — το νόημα το λέει το κείμενο).
 */
export const READY: Record<Readiness, {
  short: string; fg: string; edge: string; edgeStyle: 'solid' | 'dashed'; gloss: string;
}> = {
  READY:       { short: 'READY',                    fg: '#17203A', edge: '#17203A', edgeStyle: 'solid',
                 gloss: 'η μέθοδος είναι έτοιμη· η δημόσια χρήση εξαρτάται από τα δεδομένα' },
  SHADOW:      { short: 'SHADOW',                   fg: '#4F5B78', edge: '#4F5B78', edgeStyle: 'dashed',
                 gloss: 'τρέχει σε σκιά για έλεγχο, δεν δημοσιεύεται' },
  RESEARCH:    { short: 'READY FOR MODEL RESEARCH', fg: '#4F5B78', edge: '#4F5B78', edgeStyle: 'solid',
                 gloss: 'υπάρχουν δεδομένα για έρευνα μοντέλου — όχι για δημόσια ένδειξη' },
  DESCRIPTIVE: { short: 'DESCRIPTIVE ONLY',         fg: '#4F5B78', edge: '#CBD5E4', edgeStyle: 'solid',
                 gloss: 'περιγράφει τι μετρήθηκε· δεν στηρίζει μοντέλο' },
  BLOCKED:     { short: 'BLOCKED',                  fg: '#8E1F58', edge: '#8E1F58', edgeStyle: 'solid',
                 gloss: 'λείπει προϋπόθεση — η ετικέτα λέει ποια' },
  REJECTED:    { short: 'REJECTED',                 fg: '#8E1F58', edge: '#8E1F58', edgeStyle: 'dashed',
                 gloss: 'ελέγχθηκε και δεν στέκει για αυτή τη χρήση' },
};

export type ReadinessTopic =
  | 'sst_shadow' | 'anomaly' | 'phytoplankton' | 'nutrients' | 'chlorophyll' | 'table2_insitu'
  | 'bgc_local' | 'turbidity' | 'oxygen' | 'hab' | 'ph' | 'mixing' | 'river_response';

/**
 * ΟΙ ΕΤΙΚΕΤΕΣ ΕΤΟΙΜΟΤΗΤΑΣ ΕΙΝΑΙ ΚΛΕΙΔΩΜΕΝΕΣ (2026-09-13). Το `label` είναι η ΠΛΗΡΗΣ canonical ετικέτα, το
 * `sublabel` η εξήγηση αυτολεξεί. Αλλάζουν μόνο με νέα απόφαση, όχι με διόρθωση κειμένου.
 */
export const READINESS_TOPICS: Record<ReadinessTopic, {
  topic: string; value: Readiness; label: string; sublabel?: string;
}> = {
  // D-70: η δοκιμή σταμάτησε πριν κριθεί. Ούτε SHADOW (δεν τρέχει) ούτε REJECTED (δεν βγήκε κρίση).
  sst_shadow:     { topic: 'Θερμοκρασία επιφάνειας — εκτίμηση τέλους ημέρας', value: 'BLOCKED',
                    label: 'BLOCKED', sublabel: 'PROSPECTIVE TRIAL STOPPED BEFORE VERDICT, NOT PUBLIC' },
  anomaly:        { topic: 'Ανίχνευση ανωμαλίας', value: 'READY', label: 'READY' },
  phytoplankton:  { topic: 'Αφθονία φυτοπλαγκτού (ολική, όχι τοξικό)', value: 'RESEARCH',
                    label: 'READY FOR MODEL RESEARCH' },
  nutrients:      { topic: 'Θρεπτικά / ευτροφισμός', value: 'DESCRIPTIVE', label: 'DESCRIPTIVE ONLY' },
  chlorophyll:    { topic: 'Χλωροφύλλη', value: 'DESCRIPTIVE', label: 'DESCRIPTIVE ONLY',
                    sublabel: 'SATELLITE: VALIDATED SAME-DAY SPATIAL CONTEXT' },
  table2_insitu:  { topic: 'Table 2 in-situ (2017–2018)', value: 'DESCRIPTIVE', label: 'DESCRIPTIVE ONLY' },
  bgc_local:      { topic: 'Βιογεωχημικό μοντέλο — τοπική χρήση', value: 'REJECTED',
                    label: 'NO LOCAL SKILL', sublabel: 'MODEL REMAINS OFFSHORE CONTEXT' },
  turbidity:      { topic: 'Θολότητα / πλούμιο', value: 'DESCRIPTIVE', label: 'DESCRIPTIVE ONLY' },
  oxygen:         { topic: 'Οξυγόνο / υποξία', value: 'BLOCKED', label: 'BLOCKED ON DEPTH-AWARE GROUND TRUTH' },
  hab:            { topic: 'Τοξικό φυτοπλαγκτόν (HAB)', value: 'BLOCKED', label: 'BLOCKED ON TEMPORAL GROUND TRUTH' },
  ph:             { topic: 'pH', value: 'BLOCKED', label: 'BLOCKED' },
  mixing:         { topic: 'Ανάμειξη / στρωμάτωση', value: 'REJECTED', label: 'REJECTED' },
  river_response: { topic: 'Επιρροή ποταμού', value: 'BLOCKED', label: 'BLOCKED',
                    sublabel: 'NOT YET TESTED · PREDICTOR VALIDATED · PREPROCESSING PROTOCOL FAILED BEFORE TARGET ACCESS' },
};

/** Καταργημένες ετικέτες (canon `readiness.taxonomy_canonical`, `river_response.current_label`). */
export const RETIRED_READINESS_LABELS: readonly RegExp[] = [
  /BLOCKED\s+BY\s+MISSING\s+PREDICTOR/i,
  /BLOCKED\s*→\s*READY/i,
  /READY\s+FOR\s+PROSPECTIVE\s+VALIDATION/i,
  /ANOMALY\s*\/\s*UNSUPERVISED\s+ONLY/i,
  /BLOCKED\s+BY\s+GROUND\s+TRUTH/i,
  /SST\s+NOWCAST/i,
];

/** Λέξεις που δεν συνοδεύουν ΠΟΤΕ badge SHADOW (canon `sst_shadow.semantics`). */
export const SHADOW_FORBIDDEN: readonly RegExp[] = [/πρόβλεψ/i, /nowcast/i, /real[-\s]?time/i, /\bτώρα\b/i];

// ═══ (iv) ΜΗΔΕΝ, ΚΕΝΟ, ΑΓΝΩΣΤΟ ═══════════════════════════════════════════════════════════════

/**
 * Λέξεις καθησύχασης: καμία απουσία τιμής, κανένας λόγος και καμία λεπτομέρεια badge δεν
 * επιτρέπεται να υπονοεί ασφάλεια, άδεια, καθαρότητα, υγεία ή «όλα καλά» (ia_plan 02 §iv).
 * Ρίζες, όχι λέξεις — μία ρίζα πιάνει κάθε κατάληξη. (Οι λέξεις αυτούσιες δεν γράφονται ούτε σε
 * σχόλιο: το `copy.test.ts` σαρώνει το src/ μαζί με τα σχόλια.)
 */
export const REASSURING: readonly RegExp[] = [
  /ασφαλ/i, /καθαρ/i, /ανοιχτ/i, /υγι[ήέε]/i, /εντάξει/i, /χωρίς\s+κίνδυνο/i,
  /\bOK\b/, /✓|✔/, /\bsafe\b/i, /\bclean\b/i, /\bhealthy\b/i,
];

export type Absence = 'UNAVAILABLE' | 'NOT_MEASURED' | 'NOT_APPLICABLE' | 'UNKNOWN';

export const ABSENCE_EL: Record<Absence, string> = {
  UNAVAILABLE: 'Μη διαθέσιμο',
  NOT_MEASURED: 'Δεν μετριέται',
  NOT_APPLICABLE: 'Δεν εφαρμόζεται',
  UNKNOWN: 'Άγνωστο',
};

export type ValueState =
  /** Μετρημένη τιμή. Το ΜΗΔΕΝ θέλει πλήρη, διαβασμένη πηγή ΚΑΙ δηλωμένο πεδίο (`scope`). */
  | { value: number; complete?: boolean; scope?: string; format?: (n: number) => string }
  /** Παύλα: μόνο μέσα σε πίνακα/κάρτα, και ΠΑΝΤΑ με λόγο (γίνεται aria-label). */
  | { value?: null; dash: true; reason: string }
  /** Απουσία με όνομα. UNAVAILABLE και NOT_MEASURED θέλουν λόγο. */
  | { value?: null; absence: Absence; reason?: string };

export type ValueText = { text: string; reason?: string; aria?: string };

const el = (n: number) => String(n).replace('-', '−').replace('.', ',');

function assertCalm(s: string | undefined, where: string) {
  if (!s) return;
  for (const re of REASSURING) {
    if (re.test(s)) throw new Error(`${where}: «${s}» υπονοεί καθησύχαση (${re}) — η απουσία τιμής δεν είναι ετυμηγορία`);
  }
}

/**
 * Πώς τυπώνεται μια τιμή που μπορεί να λείπει. ΚΑΜΙΑ ΣΙΩΠΗΛΗ ΕΠΙΣΤΡΟΦΗ ΜΗΔΕΝ: `null`/`NaN` χωρίς
 * δηλωμένη απουσία ρίχνει σφάλμα (σπάει το build) αντί να γίνει «0» ή «—».
 *
 *   0                  ← μετρημένο μηδέν, `complete:true` + `scope` («σε 8 ζώνες»)
 *   —                  ← `dash` + `reason` (ο λόγος πάει στο aria-label)
 *   Μη διαθέσιμο       ← η πηγή υπάρχει, αναμενόταν τιμή, δεν ήρθε (+ λόγος)
 *   Δεν μετριέται      ← καμία πηγή του έργου (+ λόγος)
 *   Δεν εφαρμόζεται    ← η έννοια δεν έχει νόημα για τη γραμμή
 *   Άγνωστο            ← η πηγή δεν επιλύει (αντικρουόμενες πράξεις, χωρίς συντεταγμένες)
 */
export function valueText(s: ValueState): ValueText {
  if ('dash' in s) {
    if (!s.reason?.trim()) throw new Error('«—» χωρίς λόγο: ο αναγνώστης δεν ξέρει αν είναι μηδέν, αποτυχία ή «δεν εφαρμόζεται»');
    assertCalm(s.reason, '«—»');
    return { text: '—', reason: s.reason, aria: s.reason };
  }
  if ('absence' in s) {
    if (!(s.absence in ABSENCE_EL)) throw new Error(`άγνωστη απουσία «${s.absence}»`);
    if ((s.absence === 'UNAVAILABLE' || s.absence === 'NOT_MEASURED') && !s.reason?.trim()) {
      throw new Error(`«${ABSENCE_EL[s.absence]}» χωρίς λόγο`);
    }
    assertCalm(s.reason, ABSENCE_EL[s.absence]);
    return s.reason ? { text: ABSENCE_EL[s.absence], reason: s.reason } : { text: ABSENCE_EL[s.absence] };
  }
  const v = (s as { value: unknown }).value;
  if (typeof v !== 'number' || !Number.isFinite(v)) {
    throw new Error(`τιμή ${String(v)} χωρίς δηλωμένη απουσία — ΚΑΜΙΑ ΣΙΩΠΗΛΗ ΕΠΙΣΤΡΟΦΗ ΜΗΔΕΝ`);
  }
  if (v === 0 && !(s.complete === true && s.scope?.trim())) {
    throw new Error('μηδέν χωρίς `complete:true` και `scope`: ένα 0 από ελλιπή πηγή διαβάζεται «καθαρό»');
  }
  assertCalm(s.scope, 'πεδίο μηδενός');
  return { text: s.format ? s.format(v) : el(v) };
}

// ═══ BADGE ═══════════════════════════════════════════════════════════════════════════════════

export type BadgeProps =
  | { kind: 'source'; value: SourceClass;
      detail?: string;          // φορέας / προϊόν / κελί: «ΟΛΘ Α.Ε.», «Copernicus SST», «κελί 5,2 km»
      thirdParty?: boolean;     // in_situ μόνο → «ΜΕΤΡΗΣΗ ΤΡΙΤΟΥ»
      product?: Product;        // satellite μόνο → «L3S (ΠΑΡΑΤΗΡΗΣΗ)» | «L4 (ΑΝΑΛΥΣΗ)»
      with?: SourceClass;       // «(+ ΜΟΝΤΕΛΟ)» — αριθμός που μπλέκει δεύτερη πηγή
      from?: SourceClass;       // derived μόνο → «ΠΑΡΑΓΩΓΟ» + «από ΕΠΙΣΗΜΟ»
      compact?: boolean }       // μόνο σε πίνακες ≥ 20 γραμμών (/data)
  | { kind: 'availability'; value: Availability;
      asOf?: string;            // ISO — ΥΠΟΧΡΕΩΤΙΚΟ για STALE
      reason?: string }         // ΥΠΟΧΡΕΩΤΙΚΟ για UNAVAILABLE και NOT_MEASURED
  | { kind: 'readiness'; topic: ReadinessTopic }                           // προτιμώμενο: από το μητρώο
  | { kind: 'readiness'; value: Readiness; label: string; sublabel?: string; topic?: ReadinessTopic };

export type BadgeKind = BadgeProps['kind'];

export type Rendered = {
  cls: string[];
  /** Κρυφό πρόθεμα για screen reader: ποιο λεξιλόγιο μιλά («Πηγή:», «Διαθεσιμότητα:», «Ετοιμότητα:»). */
  sr: string;
  glyph?: string;
  text: string;
  product?: string;
  detail?: string;
  sub?: string;
  value: string;
};

export const AXIS_EL = { source: 'Πηγή', availability: 'Διαθεσιμότητα', readiness: 'Ετοιμότητα' } as const;

const isIso = (s: string | undefined) => !!s && !Number.isNaN(Date.parse(s));

/** «31 Αυγ 2026» — απόλυτη ημερομηνία UTC, ποτέ «πριν Χ» (στατική σελίδα: η σχετική ηλικία παγώνει). */
export function fmtAsOf(iso: string): string {
  return new Intl.DateTimeFormat('el-GR', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })
    .format(new Date(iso)).replace(/\.$/, '');
}

function resolveReadiness(p: Extract<BadgeProps, { kind: 'readiness' }>) {
  const reg = p.topic ? READINESS_TOPICS[p.topic] : undefined;
  if (p.topic && !reg) throw new Error(`readiness: άγνωστο θέμα «${p.topic}»`);
  if ('value' in p) {
    if (reg && (reg.value !== p.value || reg.label !== p.label || (reg.sublabel ?? '') !== (p.sublabel ?? ''))) {
      throw new Error(`readiness «${p.topic}»: η ετικέτα αποκλίνει από το μητρώο (${reg.value} «${reg.label}»)`);
    }
    return { value: p.value, label: p.label, sublabel: p.sublabel };
  }
  return { value: reg!.value, label: reg!.label, sublabel: reg!.sublabel };
}

/** Σφάλμα = σπασμένο build. Καλείται από το `Badge.astro` και από το `badgeHtml()`. */
export function validate(p: BadgeProps): void {
  switch (p.kind) {
    case 'source': {
      if (!SOURCE_CLASSES.includes(p.value)) throw new Error(`source: άγνωστη κατηγορία «${p.value}»`);
      if (p.thirdParty && p.value !== 'in_situ') throw new Error('source: `thirdParty` μόνο σε in_situ');
      if (p.product && p.value !== 'satellite') throw new Error('source: `product` μόνο σε satellite');
      if (p.product && !(p.product in PRODUCT_EL)) throw new Error(`source: άγνωστο προϊόν «${p.product}»`);
      if (p.from && p.value !== 'derived') throw new Error('source: `from` μόνο σε derived');
      if (p.from && !SOURCE_CLASSES.includes(p.from)) throw new Error(`source: άγνωστο from «${p.from}»`);
      if (p.with && !SOURCE_CLASSES.includes(p.with)) throw new Error(`source: άγνωστο with «${p.with}»`);
      if (p.with && p.with === p.value) throw new Error('source: `with` ίδιο με την κατηγορία');
      assertCalm(p.detail, 'source detail');
      return;
    }
    case 'availability': {
      if (!AVAILABILITY.includes(p.value)) throw new Error(`availability: άγνωστη τιμή «${p.value}»`);
      if (p.value === 'STALE' && !isIso(p.asOf)) throw new Error('availability STALE χωρίς έγκυρο `asOf` — «ΠΑΛΙΟ» πάντα με ημερομηνία');
      if (p.value === 'NO_CURRENT_OBSERVATION' && !isIso(p.asOf)) {
        throw new Error('availability NO_CURRENT_OBSERVATION χωρίς έγκυρο `asOf` — για ποια ημέρα ήρθε το αρχείο χωρίς ανάκτηση');
      }
      if (p.asOf && !isIso(p.asOf)) throw new Error(`availability: άκυρο asOf «${p.asOf}»`);
      if ((p.value === 'UNAVAILABLE' || p.value === 'NOT_MEASURED') && !p.reason?.trim()) {
        throw new Error(`availability ${p.value} χωρίς \`reason\``);
      }
      assertCalm(p.reason, `availability ${p.value}`);
      return;
    }
    case 'readiness': {
      const r = resolveReadiness(p);
      if (!READINESS.includes(r.value)) throw new Error(`readiness: άγνωστη τιμή «${String(r.value)}» — null δεν επιτρέπεται`);
      if (!r.label?.trim()) throw new Error('readiness χωρίς `label` — η πλήρης canonical ετικέτα είναι υποχρεωτική');
      const all = `${r.label} ${r.sublabel ?? ''}`;
      for (const re of RETIRED_READINESS_LABELS) {
        if (re.test(all)) throw new Error(`readiness: καταργημένη ετικέτα (${re}) — «${all.trim()}»`);
      }
      if (r.value === 'SHADOW') {
        for (const re of SHADOW_FORBIDDEN) if (re.test(all)) throw new Error(`readiness SHADOW με «${re}»`);
      }
      assertCalm(all, 'readiness');
      return;
    }
    default:
      throw new Error(`badge: άγνωστο kind «${(p as { kind: string }).kind}»`);
  }
}

/** Τι γράφεται — χωρίς markup. Το κείμενο ΕΙΝΑΙ η πληροφορία· τίποτα μόνο σε χρώμα ή `title`. */
export function render(p: BadgeProps): Rendered {
  switch (p.kind) {
    case 'source': {
      let text = p.compact ? SOURCE_EL_COMPACT[p.value] : SOURCE_EL[p.value];
      if (p.value === 'in_situ' && p.thirdParty) text = THIRD_PARTY_EL;
      if (p.with) text += ` (+ ${SOURCE_EL[p.with]})`;
      const detail = [p.from ? FROM_EL[p.from] : '', p.detail ?? ''].filter(Boolean).join(', ');
      return {
        cls: ['bdg-src', `bdg-src--${p.value}`], sr: `${AXIS_EL.source}: `, text, value: p.value,
        ...(p.product ? { product: PRODUCT_EL[p.product] } : {}),
        ...(detail ? { detail } : {}),
      };
    }
    case 'availability': {
      // STALE: η ημερομηνία ΕΙΝΑΙ μέρος της ετικέτας («ΠΑΛΙΟ, ως …») — δεν επιτρέπεται να
      // αποκοπεί σε δευτερεύουσα γραμμή. Αλλού: λεπτομέρεια = «ως …» αν δόθηκε· λόγος = δεύτερη γραμμή.
      const a = AVAIL[p.value];
      const stale = p.value === 'STALE';
      const asOf = p.asOf ? `ως ${fmtAsOf(p.asOf)}` : undefined;
      const text = stale && asOf ? `${a.label}, ${asOf}` : a.label;
      const detail = stale ? undefined : asOf;
      return {
        cls: ['bdg-av', `bdg-av--${p.value}`], sr: `${AXIS_EL.availability}: `, glyph: a.glyph, text,
        value: p.value, ...(detail ? { detail } : {}), ...(p.reason ? { sub: p.reason } : {}),
      };
    }
    case 'readiness': {
      const r = resolveReadiness(p);
      return {
        cls: ['bdg-rd', `bdg-rd--${r.value}`], sr: `${AXIS_EL.readiness}: `, text: r.label, value: r.value,
        ...(r.sublabel ? { sub: r.sublabel } : {}),
      };
    }
  }
}

const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

/**
 * Το ΙΔΙΟ markup με το `Badge.astro`, ως escaped string — για client scripts (uPlot legend,
 * Leaflet popups). Ο διαχωριστής «·» ανάμεσα σε ετικέτα και λεπτομέρεια ΔΕΝ είναι κείμενο: τον
 * ζωγραφίζει το CSS (`.bdg-d::before`), ώστε το HTML να μην κουβαλά « · » ως δομή
 * (`design.test.ts` §5) και ο screen reader να μη διαβάζει «τελεία».
 */
export function badgeHtml(p: BadgeProps): string {
  validate(p);
  const r = render(p);
  return `<span class="${['bdg', ...r.cls].join(' ')}" data-kind="${p.kind}" data-value="${esc(r.value)}">`
    + (r.sr ? `<span class="sr-only">${esc(r.sr)}</span>` : '')
    + (r.glyph ? `<span class="bdg-g" aria-hidden="true">${esc(r.glyph)}</span>` : '')
    + `<span class="bdg-t">${esc(r.text)}</span>`
    + (r.product ? `<span class="bdg-p"> ${esc(r.product)}</span>` : '')
    + (r.detail ? `<span class="bdg-d"> ${esc(r.detail)}</span>` : '')
    + (r.sub ? `<span class="bdg-s"> ${esc(r.sub)}</span>` : '')
    + '</span>';
}

/** Υπόμνημα μίας γραμμής ανά άξονα: η ετικέτα όπως τυπώνεται + τι σημαίνει. Χωρίς ψηφία. */
export function legendItems(axis: 'source' | 'availability' | 'readiness'): { value: string; html: string; gloss: string }[] {
  if (axis === 'source') {
    const gloss: Record<SourceClass, string> = {
      official: 'πράξη αρμόδιας αρχής',
      // Σύντομο επίτηδες: το υπόμνημα είναι ορατό πριν από κάθε fold (`rail.test.ts`, 1.800 λέξεις ανά σελίδα).
      in_situ: 'όργανο τρίτου φορέα, όχι δικό μας',
      satellite: 'ραδιόμετρο από τροχιά, όχι όργανο στο νερό',
      model: 'αριθμητικό μοντέλο, όχι μέτρηση',
      meteorology: 'μετεωρολογικό πλέγμα',
      derived: 'υπολογισμένο από άλλη πηγή',
    };
    // 2026-09-13 (audit vocab): κάθε in-situ badge των σελίδων γράφει «ΜΕΤΡΗΣΗ ΤΡΙΤΟΥ», αλλά το υπόμνημα
    // έδειχνε σκέτο «ΜΕΤΡΗΣΗ» — ο αναγνώστης δεν έβρισκε στο υπόμνημα το chip που είχε μπροστά του. Καμία
    // σελίδα δεν έχει σήμερα δικό μας in-situ chip· η γραμμή δείχνει το chip που πράγματι τυπώνεται.
    return SOURCE_CLASSES.map((v) => ({
      value: v,
      html: badgeHtml({ kind: 'source', value: v, ...(v === 'in_situ' ? { thirdParty: true } : {}) }),
      gloss: gloss[v],
    }));
  }
  if (axis === 'availability') {
    return AVAILABILITY.map((v) => ({
      value: v,
      // Δείγμα υπομνήματος: χωρίς ημερομηνία/λόγο — γι' αυτό ΔΕΝ περνά από το validate().
      html: `<span class="bdg bdg-av bdg-av--${v}" data-kind="availability" data-value="${v}">`
        + `<span class="sr-only">${AXIS_EL.availability}: </span><span class="bdg-g" aria-hidden="true">${AVAIL[v].glyph}</span>`
        + `<span class="bdg-t">${AVAIL[v].label}</span></span>`,
      gloss: AVAIL[v].gloss,
    }));
  }
  return READINESS.map((v) => ({
    value: v,
    html: badgeHtml({ kind: 'readiness', value: v, label: READY[v].short }),
    gloss: READY[v].gloss,
  }));
}
