/**
 * Φύλακας ΕΠΙΦΑΝΕΙΑΣ ΕΞΑΡΤΗΣΕΩΝ (`24` §2.58).
 *
 * ΤΙ ΕΠΙΑΣΕ: το `package.json` δήλωνε **τέσσερα** dependencies σε στατικό site με **μηδέν client
 * JS**. Τα τρία — `@astrojs/svelte`, `svelte`, `uplot` — δεν χρησιμοποιούνταν πουθενά: το
 * `astro.config.mjs` έχει `integrations: []` και το `src/components/` είναι κενό. Τα δύο πρώτα
 * εμφανίζονταν **μόνο μέσα σε σχόλιο** — στο ίδιο σχόλιο που εξηγεί γιατί αφαιρέθηκαν από τα
 * integrations. Αφαιρέθηκαν από τα integrations, **έμειναν στα dependencies**: 173 → **160**
 * πακέτα στο `node_modules`.
 *
 * ΓΙΑΤΙ ΕΧΕΙ ΣΗΜΑΣΙΑ: κάθε αχρησιμοποίητο πακέτο είναι καθαρή επιφάνεια supply-chain με μηδενικό
 * όφελος. Σε έργο που δημοσιεύει περιβαλλοντικά δεδομένα, ο κώδικας που τρέχει στο build είναι
 * μέρος της αλυσίδας εμπιστοσύνης.
 *
 * ΓΙΑΤΙ ΑΦΑΙΡΟΥΝΤΑΙ ΤΑ ΣΧΟΛΙΑ ΠΡΙΝ ΤΗΝ ΑΝΑΖΗΤΗΣΗ: ένα naive `grep` θα έβρισκε το «svelte» μέσα στο
 * σχόλιο και θα έλεγε «χρησιμοποιείται» — δηλαδή θα επαλήθευε **ύπαρξη κειμένου** αντί για
 * **χρήση**. Είναι το μοτίβο που βρέθηκε οκτώ φορές σε αυτόν τον έλεγχο.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { join } from 'node:path';

const APP = fileURLToPath(new URL('../../', import.meta.url));

/** Κώδικας χωρίς σχόλια: `//…` και `/*…*\/`. Αρκετά καλό για import statements. */
const stripComments = (src: string) =>
  src.replace(/\/\*[\s\S]*?\*\//g, ' ').replace(/(^|[^:])\/\/.*$/gm, '$1');

function sources(dir: string, out: string[] = []): string[] {
  for (const name of readdirSync(dir)) {
    if (name === 'node_modules' || name === 'dist' || name.startsWith('.')) continue;
    const p = join(dir, name);
    if (statSync(p).isDirectory()) sources(p, out);
    else if (/\.(ts|mjs|js|astro)$/.test(name)) out.push(p);
  }
  return out;
}

test('κάθε dependency του package.json χρησιμοποιείται ΠΡΑΓΜΑΤΙΚΑ (όχι μέσα σε σχόλιο)', () => {
  const pkg = JSON.parse(readFileSync(join(APP, 'package.json'), 'utf8'));
  const deps: string[] = Object.keys(pkg.dependencies ?? {});
  assert.ok(deps.length > 0, 'κανένα dependency — το test θα ήταν κενό');

  const files = [
    ...sources(join(APP, 'src')),
    ...sources(join(APP, 'scripts')),
    join(APP, 'astro.config.mjs'),
  ];
  const code = files.map((f) => stripComments(readFileSync(f, 'utf8'))).join('\n');

  const unused = deps.filter((d) => {
    // `import … from 'x'`, `import 'x'`, `require('x')`, και subpaths όπως `'astro/config'`.
    const esc = d.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    return !new RegExp(`(?:from|import|require\\()\\s*['"]${esc}(?:/[^'"]*)?['"]`).test(code);
  });
  assert.deepEqual(unused, [],
    `dependencies που δεν εισάγονται πουθενά: ${unused.join(', ')} — καθαρή επιφάνεια supply-chain`);
});

test('ο ανιχνευτής ΔΕΝ μετράει αναφορά μέσα σε σχόλιο ως χρήση', () => {
  // Η ακριβής μορφή του ευρήματος: το «svelte» ζούσε μόνο σε σχόλιο του astro.config.mjs.
  const withComment = stripComments(`
    // Το @astrojs/svelte έγραφε ένα client.svelte.js στο dist που κανείς δεν φόρτωνε.
    /* import x from 'uplot'; */
    import { defineConfig } from 'astro/config';
  `);
  const seen = (d: string) => new RegExp(`(?:from|import|require\\()\\s*['"]${d}(?:/[^'"]*)?['"]`).test(withComment);
  assert.equal(seen('svelte'), false, 'αναφορά σε σχόλιο δεν είναι χρήση');
  assert.equal(seen('uplot'), false, 'import μέσα σε block comment δεν είναι χρήση');
  assert.equal(seen('astro'), true, 'πραγματικό import πρέπει να μετράει, με subpath');
});
