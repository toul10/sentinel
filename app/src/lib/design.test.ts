/**
 * Φύλακας ΤΟΥ ΣΧΕΔΙΑΣΤΙΚΟΥ ΣΥΣΤΗΜΑΤΟΣ (`24` §2.81, `docs/design/IDENTITY.md`).
 *
 * ΤΙ ΕΠΙΑΣΕ, ΠΡΙΝ ΓΡΑΦΤΕΙ ΜΙΑ ΓΡΑΜΜΗ ΣΧΕΔΙΑΣΗΣ. Το `app.css` ήταν 156 γραμμές με σωστή παλέτα και
 * μετρημένες αντιθέσεις — και **καμία έννοια συστήματος**: ούτε κλίμακα τυπογραφίας, ούτε κλίμακα
 * αποστάσεων, ούτε μέτρο ανάγνωσης. Τρία μετρημένα συμπτώματα:
 *   • Η **σελίδα εισόδου χρησιμοποιούσε κλάσεις που δεν υπήρχαν πουθενά**: το `blockquote.note`
 *     της παραπομπής «μπορώ να κολυμπήσω;» (το μόνο πράγμα της σελίδας που οδηγεί τον πολίτη
 *     κάπου χρήσιμα, `24` §2.64) ήταν **γυμνό browser default**. Η δήλωση `.note` υπήρχε — αλλά
 *     scoped στο `/method`, δηλαδή με `[data-astro-cid-…]`, δηλαδή **όχι εδώ**. Κανένας έλεγχος
 *     δεν κοιτούσε αν μια κλάση του HTML αντιστοιχεί σε κανόνα που ΙΣΧΥΕΙ γι' αυτή τη σελίδα.
 *   • Το chip προέλευσης `.model-chip` είχε `white-space:nowrap` πάνω σε κείμενο ~70 χαρακτήρων.
 *     Στα 320 px το inline-block δεν μπορούσε να σπάσει, η στήλη του πλέγματος άνοιγε
 *     (`min-width:auto`) και **έσερνε το body οριζόντια** — WCAG 1.4.10, η ίδια αποτυχία που τα
 *     §2.39/§2.52 είχαν διορθώσει για πίνακες και product ids. Η ίδια η σήμανση προέλευσης
 *     έσπαγε την προσβασιμότητα.
 *   • Η πρόζα έτρεχε σε όλο το πλάτος των 1080 px: ~140 χαρακτήρες ανά γραμμή, διπλάσιοι από το
 *     όριο όπου το μάτι βρίσκει την επόμενη γραμμή.
 *
 * ΤΙ ΕΛΕΓΧΕΙ ΕΔΩ — **συμπεριφορά, όχι ύπαρξη** (το μάθημα των §2.37/§2.39/§2.77):
 *   1. καμία κλάση της σελίδας εισόδου χωρίς κανόνα που ισχύει γι' ΑΥΤΗ τη σελίδα·
 *   2. κάθε χρώμα του συστήματος περνά το κατώφλι — ο λόγος **υπολογίζεται εδώ**, δεν αντιγράφεται
 *      από σχόλιο (ένα σχόλιο δεν ξέρει αν άλλαξε το hex από κάτω του)·
 *   3. η ράγα απόστασης έχει τρία διαφορετικά **σχήματα**, όχι μόνο τρία χρώματα (WCAG 1.4.1)·
 *   4. κανένα `white-space:nowrap` σε στοιχείο που κουβαλά πρόζα (1.4.10)·
 *   5. κανένα «·» ως διαχωριστικό meta στο κέλυφος και στη σελίδα εισόδου·
 *   6. η ετικέτα ομάδας του nav δεν είναι κεφαλαία, και **κανένας** σύνδεσμος του nav δεν έχασε
 *      αντίθεση με την αλλαγή (ο κανόνας του §2.39 #1: ένταση στο κύριο, ποτέ αφαίρεση από το
 *      δευτερεύον)·
 *   7. κλειδώματα που ΔΕΝ πυροδοτήθηκαν σε αυτή τη συνεδρία, δηλωμένα ως τέτοια: chips,
 *      μηδέν client JS, καμία web font.
 *
 * ΓΙΑΤΙ ΣΤΟ ΧΤΙΣΜΕΝΟ dist/ ΟΠΟΥ ΓΙΝΕΤΑΙ: ό,τι βλέπει ο αναγνώστης είναι το HTML και το CSS που
 * του σερβίρεται — ίδιος λόγος με τα `a11y.test.ts`, `ia.test.ts` και `check_numbers.mjs`.
 *
 * Τρέξιμο (από app/):  npm test        (το `pretest` χτίζει πρώτα)
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { gzipSync } from 'node:zlib';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { distPages, DIST } from '../../scripts/check_numbers.mjs';

const CSS = join(dirname(fileURLToPath(import.meta.url)), '..', 'styles', 'app.css');
const css = () => readFileSync(CSS, 'utf8');

// ── Ο υπολογιστής αντίθεσης (WCAG 2.1, 1.4.3 / 1.4.11) ───────────────────────────────────────
const chan = (c: number) => (c / 255 <= 0.04045 ? c / 255 / 12.92 : ((c / 255 + 0.055) / 1.055) ** 2.4);
function luminance(hex: string): number {
  const h = hex.replace('#', '');
  const p = h.length === 3 ? h.split('').map((x) => x + x) : (h.match(/../g) as string[]);
  const [r, g, b] = p.map((x) => parseInt(x, 16));
  return 0.2126 * chan(r) + 0.7152 * chan(g) + 0.0722 * chan(b);
}
export function contrast(a: string, b: string): number {
  const x = luminance(a), y = luminance(b);
  return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
}

/** Τα tokens χρώματος του `:root`, διαβασμένα από το ίδιο το CSS — όχι αντιγραμμένα εδώ. */
export function tokens(source: string): Record<string, string> {
  const root = /:root\{([\s\S]*?)\n\}/.exec(source);
  assert.ok(root, 'το app.css δεν έχει μπλοκ :root — το σύστημα δεν έχει tokens');
  const out: Record<string, string> = {};
  for (const m of root![1].matchAll(/--([\w-]+)\s*:\s*(#[0-9a-fA-F]{3,8})/g)) out[m[1]] = m[2];
  return out;
}

/**
 * Κάθε κανόνας του CSS ως {επιλογέας, σώμα}. Τα σχόλια φεύγουν ΠΡΩΤΑ: σε αυτό το αρχείο κάθε
 * κανόνας που αξίζει έλεγχο έχει σχόλιο από πάνω του, και ένας σαρωτής που δεν τα αφαιρεί
 * σαρώνει ακριβώς τους λάθος κανόνες.
 */
export function cssRules(source: string): { sel: string; body: string }[] {
  const naked = source.replace(/\/\*[\s\S]*?\*\//g, '\n');
  const out: { sel: string; body: string }[] = [];
  for (const chunk of naked.split('}')) {
    const i = chunk.lastIndexOf('{');
    if (i < 0) continue;
    const sel = chunk.slice(0, i).split(/[;{]/).pop()!.trim().replace(/\s+/g, ' ');
    if (sel.startsWith('@') || !sel) continue;
    out.push({ sel, body: chunk.slice(i + 1) });
  }
  return out;
}

/** Το σώμα ενός κανόνα, με τον ΑΚΡΙΒΗ επιλογέα (όχι πρόθεμα). */
function rule(source: string, selector: string): string | null {
  const esc = selector.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const m = new RegExp(`(?:^|[},/*\\s])${esc}\\{([^}]*)\\}`, 'm').exec(source);
  return m ? m[1] : null;
}

const page = (route: string) => {
  const p = distPages()!.find((x: { page: string }) => x.page === route);
  assert.ok(p, `δεν βρέθηκε το ${route} στο dist/ — τρέξε npm run build`);
  return readFileSync(p!.file, 'utf8');
};

/**
 * Το CSS που ΠΡΑΓΜΑΤΙΚΑ φορτώνει μια σελίδα — όχι όλο το dist.
 *
 * ΚΑΙ ΤΑ ΔΥΟ ΚΑΝΑΛΙΑ, ΓΙΑΤΙ ΤΟ ASTRO ΔΙΑΛΕΓΕΙ ΜΟΝΟ ΤΟΥ: κάτω από ένα κατώφλι μεγέθους γράφει το
 * scoped CSS της σελίδας **inline σε `<style>`**· πάνω από αυτό το βγάζει σε `<link>`. Το κατώφλι
 * το περνά ή δεν το περνά η σελίδα ανάλογα με το πόσο CSS έχει — δηλαδή **αλλάζει από μόνο του**
 * καθώς δουλεύει κανείς. Ένας σαρωτής που κοιτά μόνο τα `<link>` βλέπει το `/method` χωρίς τους
 * μισούς κανόνες του και αναφέρει ορφανές κλάσεις που δεν είναι ορφανές. Μετρημένο: το `/method`
 * έχει **ένα** `<style>`, και κανένα από τα `.v2`, `code.cmd`, `.card.term` δεν είναι στο bundle.
 */
function cssOf(html: string): string {
  const hrefs = [...html.matchAll(/<link\b[^>]*rel="stylesheet"[^>]*href="([^"]+)"/g)].map((m) => m[1]);
  const inline = [...html.matchAll(/<style\b[^>]*>([\s\S]*?)<\/style>/g)].map((m) => m[1]);
  assert.ok(hrefs.length + inline.length > 0, 'η σελίδα δεν φορτώνει κανένα stylesheet');
  return [...hrefs.map((h) => readFileSync(join(DIST, h.replace(/^\//, '')), 'utf8')), ...inline].join('\n');
}

// ── 0. Ο ίδιος ο μετρητής, πριν τον εμπιστευτούμε ────────────────────────────────────────────

test('μονάδες τεστ: ο υπολογιστής αντίθεσης δίνει τα γνωστά άκρα', () => {
  assert.equal(Math.round(contrast('#000000', '#ffffff') * 100) / 100, 21);
  assert.equal(contrast('#abcdef', '#abcdef'), 1);
  // Η τιμή που το `24` §2.39 μέτρησε στο χέρι όταν σκούρυνε το --teal: #137F8E σε --foam.
  assert.equal(contrast('#137F8E', '#EDF3F1').toFixed(2), '4.20');
  // …και το χρώμα που την αντικατέστησε.
  assert.equal(contrast('#0F6C79', '#EDF3F1').toFixed(2), '5.43');
});

test('μονάδες τεστ: ο αναγνώστης tokens και κανόνων διαβάζει ΑΚΡΙΒΗ επιλογέα', () => {
  const sample = ':root{\n  --a:#112233; --b:#fff;\n}\n.x{color:red}\n.xy{color:blue}\n';
  assert.deepEqual(tokens(sample), { a: '#112233', b: '#fff' });
  assert.equal(rule(sample, '.x'), 'color:red');
  assert.equal(rule(sample, '.xy'), 'color:blue');
  assert.equal(rule(sample, '.z'), null);
});

test('μονάδες τεστ: ο σαρωτής κανόνων βλέπει ΚΑΘΕ κανόνα, όχι έναν στους δύο', () => {
  const sample = '/* σχόλιο με { και } μέσα */\n.a{x:1}\n/* κι άλλο */\n.b{y:2}\n' +
    '@media(max-width:9px){.c{z:3}}\n.d,\n.e{w:4}\n';
  assert.deepEqual(cssRules(sample), [
    { sel: '.a', body: 'x:1' },
    { sel: '.b', body: 'y:2' },
    { sel: '.c', body: 'z:3' },
    { sel: '.d, .e', body: 'w:4' },
  ]);
});

// ── 1. Καμία κλάση χωρίς κανόνα που ισχύει γι' ΑΥΤΗ τη σελίδα ────────────────────────────────

test('dist/ «/»: κάθε κλάση του HTML έχει κανόνα που ΙΣΧΥΕΙ εδώ — όχι scoped σε άλλη σελίδα', () => {
  const html = page('/');
  const sheet = cssOf(html);
  const used = new Set<string>();
  for (const m of html.matchAll(/\sclass="([^"]*)"/g)) for (const c of m[1].split(/\s+/)) if (c) used.add(c);
  assert.ok(used.size > 15, `βρέθηκαν ${used.size} κλάσεις — ο έλεγχος τυφλώθηκε`);
  // Τα scope ids ΠΟΥ ΦΟΡΑΕΙ αυτή η σελίδα. Ένας κανόνας `.x[data-astro-cid-ΑΛΛΟ]` υπάρχει στο
  // bundle αλλά **δεν ισχύει εδώ** — αυτό ακριβώς ήταν το εύρημα με το `.note`.
  const cids = new Set([...html.matchAll(/data-astro-cid-([\w-]+)/g)].map((m) => m[1]));
  const orphan: string[] = [];
  for (const c of [...used].sort()) {
    const token = c.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const re = new RegExp(String.raw`\.${token}(?![\w-])(?:\[data-astro-cid-([\w-]+)\])?`, 'g');
    let ok = false;
    for (const m of sheet.matchAll(re)) if (!m[1] || cids.has(m[1])) { ok = true; break; }
    if (!ok) orphan.push(c);
  }
  assert.deepEqual(orphan, [],
    `κλάσεις της σελίδας εισόδου χωρίς καμία δήλωση που να ισχύει εδώ: ${orphan.join(', ')}`);
});

// ── 2. Κάθε χρώμα, μετρημένο ΕΔΩ ─────────────────────────────────────────────────────────────

test('app.css: τα δύο εδάφη και τα χρώματα κειμένου περνούν το 4,5:1 (WCAG 1.4.3)', () => {
  const t = tokens(css());
  for (const need of ['foam', 'paper', 'sand', 'tx', 'mut', 'gulf', 'deep', 'ink']) {
    assert.ok(t[need], `λείπει το token --${need} από το :root`);
  }
  const grounds = ['foam', 'paper', 'sand'] as const;
  const bad: string[] = [];
  for (const fg of ['tx', 'mut', 'gulf', 'deep', 'ink']) {
    for (const bg of grounds) {
      const r = contrast(t[fg], t[bg]);
      if (r < 4.5) bad.push(`--${fg} σε --${bg}: ${r.toFixed(2)}:1`);
    }
  }
  assert.deepEqual(bad, [], `χρώματα κειμένου κάτω από 4,5:1:\n  ${bad.join('\n  ')}`);
});

test('app.css: κείμενο πάνω σε σκούρο, και το πορτοκαλί της θέσης, διαβάζονται (WCAG 1.4.3, 1.4.11)', () => {
  // Κάθε κανόνας των σκούρων οικογενειών με χρώμα σε hex και ΧΩΡΙΣ δικό του φόντο κάθεται πάνω στο --ink.
  const source = css(), t = tokens(source), bad: string[] = [];
  let seen = 0;
  for (const r of cssRules(source)) {
    if (!/^(header\.site|\.phead|\.console|\.now-(?:id|when)|\.sc-(?:bar|cap|play|when|hours|tools)|\.hm-(?:cap|attr))/.test(r.sel) || /background/.test(r.body)) continue;
    for (const m of r.body.matchAll(/(?:^|;)\s*color:\s*(#[0-9a-fA-F]{3,6})/g)) { seen++; if (contrast(m[1], t.ink) < 4.5) bad.push(`${r.sel}: ${contrast(m[1], t.ink).toFixed(2)}:1`); }
  }
  assert.ok(seen >= 8, `μόνο ${seen} χρώματα — ο έλεγχος τυφλώθηκε`);
  assert.deepEqual(bad, []);
  for (const bg of ['ink']) assert.ok(contrast(t.flesh, t[bg]) >= 4.5, `--flesh σε --${bg}`);
});

test('app.css: τα δύο χρώματα απόστασης ορίζονται και περνούν το 3:1 (WCAG 1.4.11)', () => {
  const t = tokens(css());
  // Η ράγα είναι μη-κειμενικό περιεχόμενο: το κατώφλι είναι 3:1. Ελέγχεται ΚΑΙ στο 4,5:1
  // επειδή τα ίδια hex μπορεί αύριο να γίνουν χρώμα κειμένου σε ετικέτα υπομνήματος.
  for (const name of ['silt', 'orbit', 'teal']) {
    assert.ok(t[name], `λείπει το token --${name} — η ράγα απόστασης δεν έχει χρώμα`);
    for (const bg of ['foam', 'paper', 'sand']) {
      const r = contrast(t[name], t[bg]);
      assert.ok(r >= 4.5, `--${name} σε --${bg}: ${r.toFixed(2)}:1 — κάτω από 4,5:1`);
    }
  }
});

// ── 3. Η ράγα: τρεις ΠΥΚΝΟΤΗΤΕΣ, όχι τρία χρώματα ────────────────────────────────────────────

test('app.css: οι τρεις ράγες διαφέρουν σε ΠΥΚΝΟΤΗΤΑ, όχι μόνο σε χρώμα (WCAG 1.4.1)', () => {
  const source = css();
  // ΓΙΑΤΙ ΟΧΙ `border-left:dashed/dotted`: το μήκος της παύλας ενός border το διαλέγει ο browser
  // από το ΥΨΟΣ του στοιχείου, ώστε να κλείνει ακέραιος αριθμός παυλών. Σε κοντό μπλοκ
  // «διάστικτη» και «διακεκομμένη» βγαίνουν ΙΔΙΕΣ — δηλαδή η ράγα θα δήλωνε άλλη πηγή ανάλογα με
  // το πόσο κείμενο έχει δίπλα της. Ο έλεγχος απαιτεί ρητή περίοδο σε pixels, όχι border-style.
  const rail = rule(source, '.rail');
  assert.ok(rail, 'λείπει ο κανόνας .rail');
  assert.match(rail!, /repeating-linear-gradient/,
    'η ράγα δεν είναι gradient — ένα border-style αλλάζει πυκνότητα με το ύψος του στοιχείου');
  assert.ok(!/border-left/.test(rail!), 'η ράγα δεν επιτρέπεται να είναι border-left');

  const density = new Map<string, number>();
  for (const cls of ['.r-sat', '.r-inst', '.r-mod']) {
    const body = rule(source, cls);
    assert.ok(body, `λείπει ο κανόνας ${cls} — η απόσταση δεν φαίνεται`);
    const on = /--rail-on:\s*(\d+)px/.exec(body!);
    const period = /--rail-period:\s*(\d+)px/.exec(body!);
    const col = /--rail-color:\s*([^;]+)/.exec(body!);
    assert.ok(on && period, `${cls} χωρίς ρητή περίοδο σε px`);
    assert.ok(col, `${cls} χωρίς --rail-color`);
    density.set(cls, Number(on![1]) / Number(period![1]));
  }
  assert.equal(new Set(density.values()).size, 3,
    `οι τρεις ράγες έχουν ${new Set(density.values()).size} πυκνότητες: ` +
    `${[...density].map(([k, v]) => `${k}=${(v * 100).toFixed(0)}%`).join(', ')} — ` +
    'με αχρωματοψία γίνονται μία');
  // Και οι πυκνότητες πρέπει να είναι ΔΙΑΚΡΙΤΕΣ στο μάτι, όχι απλώς άνισοι αριθμοί: κάθε ζεύγος
  // χωρίζεται τουλάχιστον κατά το ένα τρίτο της μικρότερης. Χωρίς αυτό, «8 % και 9 %» θα
  // περνούσαν τον έλεγχο και θα ήταν το ίδιο πράγμα στην οθόνη.
  const v = [...density.values()].sort((a, b) => a - b);
  for (let i = 1; i < v.length; i++) {
    assert.ok(v[i] - v[i - 1] >= v[i - 1] / 3,
      `πυκνότητες πολύ κοντά: ${(v[i - 1] * 100).toFixed(0)}% και ${(v[i] * 100).toFixed(0)}%`);
  }
});

test('app.css: καμία επιφάνεια με ράγα δεν σβήνει το background-image με shorthand', () => {
  // ΜΕΤΡΗΜΕΝΗ ΠΑΓΙΔΑ: το `background:var(--paper)` είναι shorthand και **μηδενίζει το
  // `background-image`**. Η `.card` ορίζεται ΜΕΤΑ το `.rail` — άρα με shorthand η ράγα θα
  // εξαφανιζόταν από κάθε κάρτα, σιωπηλά, χωρίς καμία ένδειξη στο build. Ο έλεγχος καλύπτει
  // κάθε επιλογέα που μπορεί να συνυπάρχει με ράγα.
  const RAILABLE = ['.card', '.note', '.fold'];
  const bad: string[] = [];
  for (const sel of RAILABLE) {
    const body = rule(css(), sel);
    assert.ok(body, `λείπει ο κανόνας ${sel} — ο έλεγχος τυφλώθηκε`);
    if (/(^|;)\s*background:/.test(body!)) bad.push(sel);
  }
  assert.deepEqual(bad, [],
    `shorthand \`background:\` σε επιφάνεια που φοράει ράγα — σβήνει τη ράγα: ${bad.join(', ')}`);
});

test('dist/ «/»: όπου υπάρχει chip προέλευσης, υπάρχει και η ράγα του — σε όλες τις σελίδες', () => {
  // Ο κανόνας δεν άλλαξε· άλλαξε το ΠΕΔΙΟ. Η σελίδα εισόδου δεν έχει πια κάρτες τιμών, οπότε
  // ο έλεγχος θα περνούσε κενός. Εφαρμόζεται πλέον σε ΚΑΘΕ σελίδα που έχει τέτοιο chip.
  const bad: string[] = [];
  for (const { page: route, file } of distPages()!) {
    const html = readFileSync(file, 'utf8');
    const cards = html.match(/<div class="card[^"]*"[\s\S]*?<\/div>/g) ?? [];
    for (const c of cards) {
      if (/\bΜΟΝΤΕΛΟ\b/.test(c) && !/\br-mod\b/.test(c)) bad.push(`${route}: chip ΜΟΝΤΕΛΟ χωρίς .r-mod`);
    }
  }
  assert.deepEqual(bad, [], bad.join('\n  '));
});


test('app.css: το χρωματιστό αριστερό άκρο ανήκει ΜΟΝΟ στη ράγα — μία έννοια ανά κανάλι', () => {
  // Το προηγούμενο CSS έβαζε `border-left:4px solid var(--teal)` στο `.onpage`, `--deep` στο
  // `.note`, `--shoal` στο `.fold` και `#B98F16` στη λωρίδα φάσης — τέσσερα άσχετα στοιχεία με
  // την ίδια χειρονομία, ως γενική διακόσμηση «κουτιού με έμφαση». Η ράγα κάνει αυτή τη
  // χειρονομία **σήμανση πηγής**. Δύο γλώσσες στο ίδιο κανάλι σημαίνει ότι ο αναγνώστης μαθαίνει
  // «τιρκουάζ αριστερή γραμμή = όργανο μέσα στο νερό» και τη βλέπει σε ένα ευρετήριο.
  const bad = cssRules(css())
    .filter((r) => {
      const m = /border-left:\s*([^;]+)/.exec(r.body);
      if (!m) return false;
      const w = /(\d+)px|var\(--rail\)/.exec(m[1]);
      const thick = m[1].includes('var(--rail)') || (w && Number(w[1]) >= 3);
      return thick && !/\brail\b/.test(r.sel);
    })
    .map((r) => r.sel);
  assert.deepEqual(bad, [],
    `χρωματιστό αριστερό άκρο εκτός ράγας: ${bad.join(', ')} — η έμφαση κουτιού πάει στο πάνω άκρο`);
  // Και ο σαρωτής πρέπει να ΒΛΕΠΕΙ αριστερά άκρα, αλλιώς περνά σε κενό αρχείο: τα λεπτά
  // ουδέτερα (1–2 px) επιτρέπονται και είναι στίξη, όχι σήμανση πηγής.
  assert.ok(cssRules(css()).some((r) => /border-left:\s*[12]px/.test(r.body)),
    'κανένα αριστερό άκρο πουθενά — ο έλεγχος τυφλώθηκε');
});

// ── 4. Κανένα nowrap πάνω σε πρόζα ───────────────────────────────────────────────────────────

test('app.css: κανένα white-space:nowrap σε στοιχείο που κουβαλά πρόζα (WCAG 1.4.10)', () => {
  // ΔΥΟ ΜΟΝΟ εξαιρέσεις, και καμία δεν περιέχει πρόταση:
  //   .sr-only  — clip pattern, δεν αποδίδεται ποτέ σε pixels·
  //   th.num/td.num — κελί με ΑΡΙΘΜΟ, και ο πίνακας κυλά μέσα στο δικό του `.tw`.
  //   .cls — chip κατηγορίας πηγής: **μία λέξη** (ΜΕΤΡΗΣΗ / ΜΟΝΤΕΛΟ / ΔΟΡΥΦΟΡΟΣ / ΕΠΙΣΗΜΟ).
  //          Αν σπάσει στη μέση παύει να είναι σήμα και γίνεται θόρυβος. Το όριο είναι
  //          «μία λέξη», όχι «λίγες» — προστέθηκε Sprint 2 με τον Data Explorer.
  const ALLOWED = [/^\.sr-only$/, /^th\.num,td\.num$/, /^\.cls$/];
  // ΤΑ ΣΧΟΛΙΑ ΦΕΥΓΟΥΝ ΠΡΩΤΑ, ΚΑΙ ΕΙΝΑΙ Ο ΛΟΓΟΣ ΠΟΥ Ο ΕΛΕΓΧΟΣ ΗΤΑΝ ΤΥΦΛΟΣ ΣΤΗΝ ΠΡΩΤΗ ΓΡΑΦΗ.
  // Ο σαρωτής ζητούσε «αρχή αρχείου ή `}`» πριν από τον επιλογέα. Σε αυτό το CSS **κάθε**
  // κανόνας που αξίζει έλεγχο έχει σχόλιο από πάνω του, δηλαδή ο προηγούμενος χαρακτήρας
  // είναι `/` και όχι `}` — άρα οι κανόνες με σχόλιο **δεν σαρώνονταν καθόλου**, ανάμεσά τους
  // ο `.model-chip` που ήταν ακριβώς το εύρημα. Ο έλεγχος περνούσε στον παλιό κώδικα και το
  // απέδειξε η δοκιμή επαναφοράς. Αυτό είναι το ίδιο μοτίβο «ύπαρξη αντί για λειτουργία»
  // που το §2.77 βρήκε έντεκα φορές — εδώ πιάστηκε πριν φύγει.
  // ΚΑΙ ΤΟ ΤΑΙΡΙΑΣΜΑ ΓΙΝΕΤΑΙ ΜΕ ΔΙΑΣΠΑΣΗ, ΟΧΙ ΜΕ REGEX ΠΟΥ ΚΑΤΑΝΑΛΩΝΕΙ ΤΟ `}`. Η δεύτερη
  // γραφή χρησιμοποιούσε `(^|[};])` ως πρόθεμα — και το `}` που έκλεινε τον κανόνα Α το
  // κατανάλωνε το ίδιο το match του Α, άρα ο κανόνας Β δεν είχε πρόθεμα να πιαστεί: ο
  // σαρωτής έβλεπε **έναν στους δύο** κανόνες. Το αποκάλυψε ο μετρητής από κάτω, όχι ο
  // έλεγχος — γι' αυτό ο μετρητής υπάρχει.
  const rules = cssRules(css());
  const withNowrap = rules.filter((r) => /white-space:\s*nowrap/.test(r.body));
  assert.equal(withNowrap.length, ALLOWED.length,
    `ο σαρωτής βρήκε ${withNowrap.length} κανόνες με nowrap ενώ ξέρουμε ${ALLOWED.length} ` +
    `επιτρεπτούς: ${withNowrap.map((r) => r.sel).join(', ') || '—'}`);
  const bad = withNowrap.filter((r) => !ALLOWED.some((re) => re.test(r.sel))).map((r) => r.sel);
  assert.deepEqual(bad, [],
    `nowrap πάνω σε πρόζα — στα 320 px σέρνει ΟΛΟ το body: ${bad.join(', ')}`);
});

// ── 5. Το «·» δεν είναι δομή ─────────────────────────────────────────────────────────────────

test('dist/ «/»: κανένα « · » ως διαχωριστικό meta στη σελίδα εισόδου και στο κέλυφος', () => {
  // Η μία εξαίρεση που υπήρχε (το status pill του σταθμού, O-71) έφυγε μαζί του 2026-12-22 (D-60).
  const text = page('/')
    .replace(/<style[\s\S]*?<\/style>/g, ' ')
    .replace(/<!--[\s\S]*?-->/g, ' ')
    .replace(/<[^>]*>/g, ' ');
  const hits = (text.match(/ · /g) ?? []).length;
  assert.equal(hits, 0,
    `βρέθηκαν ${hits} «·» ως διαχωριστικά: δεν είναι δομή αλλά χαρακτήρας — ο screen reader τα ` +
    'διαβάζει απρόβλεπτα και δεν δίνουν σημείο αναδίπλωσης στα 320 px');
});

// ── 6. Το nav: ούτε κεφαλαία, ούτε σκούρυνε ──────────────────────────────────────────────────

test('app.css: κανένα κεφαλαίο στο nav, και κανένας σύνδεσμός του δεν σκούρυνε', () => {
  // Οι ομάδες του μενού έφυγαν (5 προορισμοί, επίπεδο)· μένει ο κανόνας που τις ακολουθούσε: η ιεραρχία γίνεται με ένταση στο
  // κύριο, ποτέ με αφαίρεση από το δευτερεύον (`24` §2.39 #1).
  const source = css(), ink = tokens(source).ink;
  for (const r of cssRules(source).filter((x) => /header\.site/.test(x.sel))) {
    assert.ok(!/text-transform/.test(r.body), `${r.sel}: κεφαλαία στο nav`);
  }
  for (const sel of ['header.site nav a', 'header.site .site-nav > ul > li > a']) {
    const link = /color:\s*(#[0-9a-fA-F]{3,6})/.exec(rule(source, sel) ?? '')?.[1];
    assert.ok(link, `${sel}: σύνδεσμος του nav χωρίς ρητό hex`);
    assert.ok(contrast(link!, ink) >= 7.31, `${sel}: ${contrast(link!, ink).toFixed(2)}:1 — ήταν 7,31:1`);
  }
});

// ── 7. Το μέτρο ανάγνωσης ────────────────────────────────────────────────────────────────────

test('app.css: η πρόζα του main κόβεται στο μέτρο ανάγνωσης, οι πίνακες όχι', () => {
  const source = css();
  assert.match(source, /--measure:\s*\d+ch/, 'δεν ορίζεται μέτρο ανάγνωσης');
  // Ο ΕΠΙΛΟΓΕΑΣ ΔΕΝ ΕΠΙΤΡΕΠΕΤΑΙ ΝΑ ΕΙΝΑΙ «ΑΜΕΣΟ ΠΑΙΔΙ»: μετά το §2.81 η πρόζα των δύο μεγάλων
  // σελίδων ζει ΜΕΣΑ σε `<details>`. Ένα `main > p` θα έκοβε στο μέτρο μόνο ό,τι έμεινε έξω —
  // δηλαδή θα άφηνε ακάλυπτο ακριβώς το κείμενο που ο αναγνώστης άνοιξε για να διαβάσει.
  const prose = rule(source, 'main p,main li,main blockquote,main dd');
  assert.ok(prose && /max-width:\s*var\(--measure\)/.test(prose),
    'η πρόζα του main δεν κόβεται: σε 1080 px μια γραμμή 16 px είναι ~140 χαρακτήρες');
  // Χωρίς τα σχόλια: η ίδια η εξήγηση από πάνω αναφέρει το `main > p` ως το λάθος που αποφεύγεται.
  assert.ok(!cssRules(source).some((r) => /main\s*>\s*p\b/.test(r.sel)),
    'ο επιλογέας του μέτρου είναι «άμεσο παιδί του main» — δεν φτάνει την πρόζα μέσα σε <details>');
  // Και ο πίνακας ΔΕΝ κόβεται — αλλιώς η διόρθωση της πρόζας θα έσπαγε τα δεδομένα.
  const table = rule(source, 'table');
  assert.ok(table && /width:\s*100%/.test(table!) && !/max-width/.test(table!),
    'ο πίνακας δεν επιτρέπεται να πάρει το μέτρο ανάγνωσης');
});

// ── 8. ΚΛΕΙΔΩΜΑΤΑ ΠΟΥ ΔΕΝ ΠΥΡΟΔΟΤΗΘΗΚΑΝ ΣΕ ΑΥΤΗ ΤΗ ΣΥΝΕΔΡΙΑ ────────────────────────────────
// Τα τρία που ακολουθούν περνούσαν ΚΑΙ ΠΡΙΝ από αυτή τη δουλειά. Δεν βρήκαν τίποτα· υπάρχουν
// ώστε η επόμενη σχεδιαστική αλλαγή να μην μπορεί να τα λύσει σιωπηλά. Δηλώνονται ρητά ως
// κλειδώματα και όχι ως ευρήματα — ένας έλεγχος που δεν μπορούσε ποτέ να αποτύχει είναι χειρότερος
// από κανέναν, και ένας που ΘΑ μπορούσε αλλά δεν αποτυγχάνει σήμερα πρέπει να το λέει.

test('ΠΡΟΫΠΟΛΟΓΙΣΜΟΣ JS: μόνο όσα routes γράφονται εδώ έχουν JS, με ταβάνι — και μία γραμματοσειρά, δική μας', () => {
  // ⚠ ΑΥΤΟ ΤΟ TEST ΑΛΛΑΞΕ ΑΝΑΛΛΟΙΩΤΗ 2026-09-12, ΔΕΝ ΑΠΟΔΥΝΑΜΩΘΗΚΕ.
  // Ήταν boolean («κανένα <script> πουθενά»). Έγινε **προϋπολογισμός**, γιατί το `docs/30` §11.3
  // **πάντα** προέβλεπε islands σε charts/χάρτη/φόρμα με ταβάνια `/data` ≤60 KB gz και
  // `/reports` ≤80 KB gz. Το zero-JS ήταν η ΥΛΟΠΟΙΗΣΗ, όχι ο κανόνας — και το ταβάνι δεν είχε
  // γραφτεί ποτέ ως έλεγχος. Τώρα γράφεται.
  //
  // Ο κανόνας του §11.3 όταν το ταβάνι πιέζεται: **πέφτει το feature, όχι το budget.**
  // Τα ταβάνια είναι του `docs/30` §11.3, όχι δικά μου. ΞΑΝΑΜΕΤΡΗΜΕΝΟ 2026-09-12, μετά τα
  // σχήματα σημείων, τους ελληνικούς πίνακες του `fmtDate` και τον δείκτη με βάθος:
  // **/data 24,5 KB** (ταβάνι 60) · **/map 44,0 KB** (ταβάνι 80) · **/explore 0,5 KB**
  // (ταβάνι 2) · **/ 0 KB**. Τα σχόλια που γερνούν είναι ψέματα με ημερομηνία — αν ποτέ
  // πλησιάσουν, ο κανόνας του §11.3 λέει **πέφτει το feature, όχι το budget**.
  // Τα δύο scripts των επεισοδίων (deep link, φίλτρα) ήρθαν στο `/data` μαζί με τα επεισόδια (D-63) και μετρούν στα ίδια 60 KB.
  // D-63 (2026-12-23): `/sea`, `/weather` και `/status` παίρνουν 2 KB για το ίδιο `/js/fresh.js` με την αρχική, γιατί δείχνουν
  // κι αυτές κάτι που λήγει ανάμεσα σε δύο builds.
  // owner 2026-09-14 (product correction): η αρχική παίρνει ταβάνι 2 KB για το `/js/fresh.js` — η φρεσκάδα κάθε
  // τιμής κρίνεται ΤΗ ΣΤΙΓΜΗ ΤΗΣ ΑΝΑΓΝΩΣΗΣ, όχι μόνο στο build. Χωρίς JS η κάρτα λέει «ΤΕΛΕΥΤΑΙΑ ΔΙΑΘΕΣΙΜΗ ΤΙΜΗ».
  // D-67 (2026-12-23): η αρχική πάει από 2 σε 14 KB, για τη σκηνή (`lib/scene/`, χωρίς βιβλιοθήκη). Τα αρχεία
  // που φέρνει μετά το load έχουν δικό τους ταβάνι στο `reference/scene.test.ts`.
  const ALLOWED: Record<string, number> = {
    '/': 14 * 1024, '/map': 80 * 1024, '/data': 60 * 1024, '/sea': 2 * 1024, '/weather': 2 * 1024, '/status': 2 * 1024,
  };
  const bad: string[] = [];
  const jsDir = join(DIST, '_astro');
  const gz = (f: string) => gzipSync(readFileSync(f)).length;

  for (const { page: route, file } of distPages()!) {
    const html = readFileSync(file, 'utf8');
    const scripts = [...html.matchAll(/<script[^>]*src="([^"]+)"/g)].map((m) => m[1]);
    const inline = /<script(?![^>]*\bsrc=)/i.test(html);
    if (inline) bad.push(`${route}: inline <script> — απαγορεύεται, σπάει το CSP script-src 'self'`);
    const budget = ALLOWED[route];
    if (scripts.length && budget === undefined) {
      bad.push(`${route}: ${scripts.length} script χωρίς προϋπολογισμό στο ALLOWED`);
      continue;
    }
    if (!scripts.length) continue;
    let total = 0;
    for (const src of scripts) total += gz(join(DIST, src.replace(/^\//, '')));
    if (total > budget!) bad.push(`${route}: ${total} B gz > ταβάνι ${budget} B`);
  }
  assert.deepEqual(bad, [], bad.join('\n  '));

  // ΜΙΑ γραμματοσειρά (D-67), μόνο για τίτλους, από εμάς, προφορτωμένη. Ως τότε ήταν μηδέν· τρίτος δεν επιτράπηκε ποτέ.
  const FONT = '/fonts/commissioner-flair.woff2';
  for (const { page: route, file } of distPages()!) {
    const html = readFileSync(file, 'utf8'), fonts = [...html.matchAll(/[^"'(\s]+\.(?:woff2?|ttf|otf)\b/gi)].map((m) => m[0]);
    assert.deepEqual([...new Set(fonts)], [FONT], `${route}: γραμματοσειρές`);
    assert.ok(!/@font-face|fonts\.(googleapis|gstatic)/i.test(html), `${route}: γραμματοσειρά από αλλού`);
  }
  assert.deepEqual([...css().matchAll(/url\(([^)]*\.(?:woff2?|ttf|otf))\)/gi)].map((m) => m[1]), [FONT], 'το app.css φορτώνει κι άλλη γραμματοσειρά');
  assert.ok(readFileSync(join(DIST, FONT)).length < 38 * 1024, 'η γραμματοσειρά μεγάλωσε');

  // Και το ΜΗΔΕΝ παραμένει μηδέν εκεί που πρέπει: κανένα JS εκτός των δηλωμένων routes.
  const withJs = distPages()!.filter(({ file }) => /<script[^>]*src=/i.test(readFileSync(file, 'utf8')))
    .map(({ page }) => page).sort();
  assert.deepEqual(withJs, Object.keys(ALLOWED).sort(),
    `JS επιτρέπεται ΜΟΝΟ στα ${Object.keys(ALLOWED).join(', ')} — βρέθηκε σε ${withJs.join(', ')}`);
});


test('ΚΛΕΙΔΩΜΑ: ΚΑΜΙΑ σελίδα δεν δείχνει συνθετική τιμή', () => {
  // Ως 2026-12-22 ο κανόνας κάλυπτε μόνο την αρχική, γιατί το /data και το /status είχαν ακόμη τη γεννήτρια
  // του σταθμού. Η γεννήτρια διαγράφηκε (D-60), άρα τώρα ισχύει παντού: αυτό το site δεν έχει συνθετικές τιμές.
  // (Το «δοκιμαστική λειτουργία» των μοντέλων στο /method είναι άλλο πράγμα και γράφεται με πεζά.)
  const bad: string[] = [];
  for (const { page: route, file } of distPages()!) {
    const h = readFileSync(file, 'utf8');
    for (const token of ['ΔΟΚΙΜΑΣΤΙΚ', 'DEMO_MODE', 'γεννήτρια', 'class="trial"', 'trial-card']) {
      if (h.includes(token)) bad.push(`${route}: «${token}»`);
    }
  }
  assert.deepEqual(bad, [], `συνθετική τιμή ή σήμανσή της: ${bad.join(', ')}`);
});

test('ΚΛΕΙΔΩΜΑ: στην αρχική, κάθε τιμή με μονάδα δηλώνει κατηγορία πηγής στην ίδια ενότητα', () => {
  const html = page('/');
  const main = html.slice(html.indexOf('<main'));
  // ΚΑΘΕ ΤΙΜΗ ΜΕ ΜΟΝΑΔΑ ΔΗΛΩΝΕΙ ΠΗΓΗ — ο ακριβέστερος κανόνας, όχι ο χαλαρότερος.
  // Η πρώτη γραφή απαγόρευε κάθε μονάδα (°C, PSU…) στην αρχική. Ήταν σωστή όσο η σελίδα δεν
  // είχε καμία τιμή· έγινε λάθος όταν μπήκε το περιβαλλοντικό πλαίσιο, που δείχνει **εκτίμηση
  // μοντέλου** — νόμιμη, αρκεί να λέει ότι είναι μοντέλο. Ο κανόνας που μένει είναι ο
  // ουσιαστικός: **καμία μονάδα χωρίς δηλωμένη κατηγορία πηγής στην ίδια ενότητα.**
  const UNITS = ['°C', 'NTU', 'µS/cm', 'μS/cm', 'PSU', 'mg/L', 'µg/L'];
  const sections = main.split(/<section\b/).slice(1);
  for (const sec of sections) {
    const text = sec.replace(/<[^>]+>/g, ' ');
    const used = UNITS.filter((u) => text.includes(u));
    if (!used.length) continue;
    const declares = /ΜΟΝΤΕΛΟ|ΔΟΡΥΦΟΡΟΣ|ΜΕΤΡΗΣΗ|ΕΠΙΣΗΜΟ|(Μοντέλο|Δορυφόρος|Επίσημη πηγή):/.test(text);
    assert.ok(declares,
      `ενότητα με μονάδες ${used.join(', ')} χωρίς κατηγορία πηγής — ο αναγνώστης δεν ξέρει τι βλέπει`);
  }
});


test('ΚΛΕΙΔΩΜΑ (δεν πυροδοτήθηκε): το focus ring μένει πάνω από 3:1 στα δύο εδάφη του', () => {
  const t = tokens(css());
  const ring = /:focus-visible\{[^}]*outline:\s*2px solid var\(--([\w-]+)\)/.exec(css())?.[1];
  assert.ok(ring, 'δεν βρέθηκε το focus ring — `30` §11 το απαιτεί ορατό, 2 px');
  // Μόνο τα εδάφη που ΟΡΙΖΟΝΤΑΙ σήμερα: αν ζητούσαμε ονομαστικά το `--sand`, ο έλεγχος θα
  // απέτυχε στον παλιό κώδικα επειδή έλειπε το token, όχι επειδή το ring ήταν αδύνατο — και
  // θα είχαμε βαφτίσει «εύρημα» ένα σφάλμα του ίδιου του ελέγχου. Η ύπαρξη των tokens
  // ελέγχεται παραπάνω, όπου ανήκει.
  const grounds = ['foam', 'paper', 'sand'].filter((g) => t[g]);
  assert.ok(grounds.length >= 2, `βρέθηκαν ${grounds.length} εδάφη — ο έλεγχος τυφλώθηκε`);
  for (const bg of grounds) {
    const r = contrast(t[ring!], t[bg]);
    assert.ok(r >= 3, `focus ring --${ring} σε --${bg}: ${r.toFixed(2)}:1 — κάτω από 3:1 (1.4.11)`);
  }
});

/**
 * ΦΥΛΑΚΑΣ MERGE: η ράγα ζει ΜΟΝΟ στο `app.css`.
 *
 * ΓΙΑΤΙ ΥΠΑΡΧΕΙ, ΚΑΙ ΓΙΑΤΙ ΔΕΝ ΠΥΡΟΔΟΤΕΙΤΑΙ ΣΕ ΑΥΤΟ ΤΟ worktree. Όσο το `app.css` γραφόταν, οι
 * ειδικοί των υπόλοιπων σελίδων **αναγκάστηκαν να γράψουν τη ράγα τοπικά**, σε `<style>` της κάθε
 * σελίδας. Στο merge οι δύο εκδοχές **δεν συγκρούονται ορατά**: τα scoped styles του Astro
 * μεταγλωττίζονται σε `.r-mod[data-astro-cid-…]`, δηλαδή **κερδίζουν σε specificity** από το
 * global. Άρα μια σελίδα μπορεί να δείχνει ράγα άλλης πυκνότητας ή άλλου χρώματος από τη διπλανή
 * της, και κανένα build, κανένα warning και καμία άλλη δοκιμή δεν θα το πει. Η ίδια η ιδέα —
 * «ίδια γραμμή, ίδια απόσταση, σε κάθε σελίδα» — θα έσπαγε σιωπηλά.
 *
 * Ο έλεγχος περνά εδώ επειδή σε αυτό το worktree καμία σελίδα δεν έχει ακόμη ράγα στο `<style>`
 * της. Πυροδοτείται **στο merge**, που είναι ακριβώς όπου χρειάζεται.
 */
test('ΚΛΕΙΔΩΜΑ MERGE (δεν πυροδοτήθηκε εδώ): καμία σελίδα δεν ξαναγράφει τη ράγα τοπικά', () => {
  const SRC = join(dirname(fileURLToPath(import.meta.url)), '..');
  const OWNED = ['rail', 'r-inst', 'r-sat', 'r-mod', 'raillegend'];
  const bad: string[] = [];
  let scanned = 0;
  const files = ['pages', 'components', 'layouts'].flatMap((d) => (readdirSync(join(SRC, d), { recursive: true }) as string[]).map((n) => join(d, n)));
  for (const f of files.filter((n) => n.endsWith('.astro'))) {
    const src = readFileSync(join(SRC, f), 'utf8');
    for (const m of src.matchAll(/<style\b[^>]*>([\s\S]*?)<\/style>/g)) {
      scanned++;
      const naked = m[1].replace(/\/\*[\s\S]*?\*\//g, '\n');
      // ΤΙ ΕΙΝΑΙ ΠΡΑΓΜΑΤΙΚΑ ΕΠΙΚΙΝΔΥΝΟ — και τι όχι. Η πρώτη γραφή σήμαινε **κάθε** αναφορά
      // στις κλάσεις της ράγας, και χτύπησε σε `.chart.rail{padding-left:22px}`: μια σελίδα
      // που απλώς ρυθμίζει το κενό της δικής της κάρτας. Αυτό είναι **σύνθεση**, όχι
      // αναορισμός — δεν αλλάζει ούτε πυκνότητα, ούτε χρώμα, ούτε μηχανισμό, άρα δεν μπορεί
      // να κάνει δύο σελίδες να δείχνουν διαφορετική ράγα. Επικίνδυνο είναι μόνο να
      // ξαναγραφτεί η **εμφάνιση**: `background-image`, `border-left`, ή τα ίδια τα tokens.
      for (const m2 of naked.matchAll(/([^{}]*)\{([^}]*)\}/g)) {
        const sel = m2[1], body = m2[2];
        const touches = OWNED.some((c) => new RegExp(String.raw`\.${c}(?![\w-])`).test(sel));
        if (!touches) continue;
        if (/background-image|border-left|--rail-/.test(body)) {
          bad.push(`${f}: ${sel.trim().slice(0, 40)}`);
        }
      }
    }
  }
  assert.ok(files.length > 30 && scanned >= 3, `${files.length} αρχεία, ${scanned} μπλοκ <style> — ο έλεγχος τυφλώθηκε`);
  assert.deepEqual(bad, [],
    'η ράγα ξαναγράφεται τοπικά και τα scoped styles ΚΕΡΔΙΖΟΥΝ σε specificity — διαγράψτε τα ' +
    `τοπικά μπλοκ και αφήστε το app.css: ${bad.join(', ')}`);
});

test('ΣΚΟΤΕΙΝΕΣ ΕΠΙΦΑΝΕΙΕΣ: κανένα token κειμένου-σε-λευκό πάνω σε σκούρο φόντο', () => {
  // ΓΙΑΤΙ ΥΠΑΡΧΕΙ — ΚΑΙ ΓΙΑΤΙ ΤΟ ΕΓΡΑΨΑ ΜΟΝΟ ΑΦΟΥ ΤΟ ΕΠΑΘΑ. Έγραψα `.asof b{color:var(--tx)}`
  // για μια γραμμή που ζει ΜΕΣΑ στο hero (--ink #06222B). Το `--tx` είναι το token κειμένου σε
  // ΛΕΥΚΟ φόντο: η ημερομηνία «31 Αυγ 2026» έγινε **αόρατη** στην παραγωγή. Κανένας από τους
  // 285 φύλακες δεν το είδε, επειδή όλοι διαβάζουν **κείμενο** — και το κείμενο ήταν εκεί.
  // Το έπιασε μόνο screenshot. Αυτός ο έλεγχος κάνει το επόμενο τέτοιο λάθος να σπάει το build.
  const css = readFileSync(new URL('../styles/app.css', import.meta.url), 'utf8')
    .replace(/\/\*[\s\S]*?\*\//g, '');            // τα σχόλια ΔΕΝ είναι κανόνες
  // Επιλογείς που ζουν αποδεδειγμένα πάνω σε --ink / --bay / --deep. Η `.ask-band` ΔΕΝ είναι
  // εδώ: το φόντο της είναι --sand (#F3EDE4), φωτεινό — η πρώτη γραφή της λίστας την είχε βάλει
  // και ο έλεγχος γκρίνιαξε σωστά για κάτι που ήταν σωστό. Η λίστα γράφεται από το `background`
  // κάθε επιφάνειας, όχι από το πόσο «κύρια» μοιάζει.
  // Η ΛΙΣΤΑ ΔΕΝ ΓΡΑΦΕΤΑΙ ΠΙΑ ΜΟΝΟ ΜΕ ΤΟ ΧΕΡΙ. Ήταν σιωπηλά τυφλή σε **έξι** σκούρες επιφάνειες
  // (`.skip`, `.phead`, `.cta:hover`, `.refpin span`, `.z`, `.maplegend .ref`) — ένας φύλακας που
  // περνάει επειδή δεν κοιτάζει. Το δεύτερο σκέλος παρακάτω απαιτεί κάθε κανόνας που **δηλώνει**
  // σκούρο φόντο να καλύπτεται από αυτό το regex: η επόμενη σκούρα επιφάνεια σπάει το build
  // μέχρι να μπει εδώ.
  // owner 2026-09-14 (design sprint): δύο νέες σκοτεινές οικογένειες, `.console*` (hero κονσόλα) και `.hm*`
  // (στατικός χάρτης). Μπαίνουν ΕΔΩ ώστε και τα δύο σκέλη του ελέγχου να τις βλέπουν — δεν χαλαρώνει τίποτα.
  // owner 2026-09-14 (live-data Phase 7): ο γεμάτος ρόμβος της φόρτισης EFAS (`.efk`, `.mk-efas`) — σχήμα χωρίς κείμενο.
  const DARK = /^(header\.site|\.hero|\.tally|\.asof|\.notswim|\.zlist|\.zst|\.zdate|\.sync|\.kicker|\.pips?|\.skip|\.phead|\.cta:hover|\.refpin span|\.z\b|\.maplegend \.ref|\.console|\.hm|\.now-id|\.sc-(?:bar|tools|back)|\.hs-l3|\.efk\.efk-ELEVATED|\.mk-efas\.efk-ELEVATED span|\.aq \.is-now)\b/;
  // Σκούρο = ένα από τα τρία σκούρα tokens, ή hex όπου το λευκό διαβάζεται τουλάχιστον 7:1. Ως το D-67 έψαχνε «#0…», δηλαδή μόνο την παλιά παλέτα.
  const DARK_BG = { test: (body: string) => /background(?:-color)?\s*:\s*var\(\s*--(?:ink|bay|deep)\s*\)/.test(body)
    || [...body.matchAll(/background(?:-color)?\s*:\s*(#[0-9a-fA-F]{6})\b/g)].some((m) => contrast(m[1], '#FFFFFF') >= 7) };
  const LIGHT_TOKENS = /color\s*:\s*var\(\s*--(tx|mut|ink|deep|bay)\s*\)/;
  const bad: string[] = [];
  for (const m of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    const sel = m[1].trim(), body = m[2];
    if (sel.startsWith('@') || !DARK.test(sel)) continue;
    if (LIGHT_TOKENS.test(body)) bad.push(`${sel} → ${LIGHT_TOKENS.exec(body)![0]}`);
  }
  assert.deepEqual(bad, [],
    `token κειμένου-σε-λευκό πάνω σε σκούρα επιφάνεια (αόρατο κείμενο):\n  ${bad.join('\n  ')}`);

  // ΔΕΥΤΕΡΟ ΣΚΕΛΟΣ: καμία σκούρα επιφάνεια εκτός λίστας.
  const uncovered: string[] = [];
  for (const m of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    const sel = m[1].trim();
    if (sel.startsWith('@') || !DARK_BG.test(m[2])) continue;
    if (!DARK.test(sel)) uncovered.push(sel);
  }
  assert.deepEqual(uncovered, [],
    `σκούρο φόντο σε επιλογέα εκτός της λίστας DARK — ο έλεγχος θα ήταν τυφλός εκεί:\n  ${uncovered.join('\n  ')}`);
});
