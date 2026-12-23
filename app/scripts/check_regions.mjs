#!/usr/bin/env node
/**
 * ΣΤΕΚΕΙ ΜΙΑ ΠΕΡΙΟΧΗ ΜΟΝΗ ΤΗΣ; (docs/50 D-64)
 *
 *   npm run test:regions        χτίζει ΟΛΕΣ τις περιοχές στο dist-regions και τις ελέγχει
 *
 * Ελέγχει κάθε περιοχή εκτός από τον Θερμαϊκό: ότι έχει τις σελίδες της και μόνο αυτές, ότι κάθε σύνδεσμος οδηγεί κάπου μέσα στη δική της
 * διεύθυνση, ότι δεν γράφει τόπο άλλης περιοχής, ότι οι προτάσεις είναι του δικού της αρχείου, και ότι περνά το preflight του site.
 *
 * ΔΕΝ ΤΡΕΧΕΙ ΣΤΟ `npm test`: το ίδιο test τρέχει πριν από κάθε αυτόματη ανανέωση, και μια δοκιμαστική περιοχή δεν επιτρέπεται να σταματήσει
 * το ζωντανό site. Όποια μέρα κι αν τρέξει περνά: με παλιά στοιχεία οι προτάσεις έχουν λήξει, και η σελίδα πρέπει να το λέει.
 */
import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join, posix } from 'node:path';
import { REGIONS, ROOT, derivedJson } from '../src/lib/regions.ts';
import { EXPIRED } from '../src/lib/reference/conclusions.ts';

const DIST = join(ROOT, 'app', 'dist-regions');
const bad = [];
const check = (ok, msg) => { if (!ok) bad.push(msg); };
const read = (f) => readFileSync(join(DIST, f), 'utf8');
const unescape = (s) => s.replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&nbsp;|\u00a0/g, ' ').replace(/&amp;/g, '&');
/** Ό,τι διαβάζει κάποιος ή μια συσκευή ανάγνωσης: κείμενο, και τα attributes που ακούγονται ή εμφανίζονται. */
const words = (html) => unescape([
  html.replace(/<(script|style)[\s\S]*?<\/\1>/g, ' ').replace(/<[^>]*>/g, ' '),
  ...[...html.matchAll(/\b(?:title|alt|aria-label|content)="([^"]*)"/g)].map((m) => m[1]),
].join(' ')).replace(/\s+/g, ' ');
/** Κάθε κείμενο ενός αρχείου ρυθμίσεων που θα ήταν ξένο σε άλλη σελίδα, και η ρίζα του ονόματος για όλες τις πτώσεις. */
const places = (r) => [r.name.slice(0, -2), r.point.label, ...r.map.towns.map((t) => t.slice(0, -1)), r.sea?.near, r.sea?.in_situ, r.weather?.of, r.weather?.station.name,
  ...Object.values(r.air?.stations ?? {}), r.air?.stations_of, r.wave?.at, r.wave?.note, r.shellfish?.authority].filter(Boolean);

if (!existsSync(DIST)) { console.error('✗ δεν υπάρχει το dist-regions — τρέξε npm run build:regions'); process.exit(1); }
const files = readdirSync(DIST, { recursive: true }).map(String);
const others = REGIONS.filter((r) => !r.home);
let pages = 0, links = 0;
for (const r of others) {
  const mine = files.filter((f) => f.startsWith(`${r.slug}/`) && f.endsWith('.html')).sort();
  const want = r.pages.map((p) => posix.join(r.slug, p.path, 'index.html')).sort();
  check(JSON.stringify(mine) === JSON.stringify(want), `${r.slug}: σελίδες ${mine.join(', ')} αντί για ${want.join(', ')}`);

  const said = (derivedJson(r, 'conclusions.json')?.items ?? []).map((x) => (x.silent ? `Χωρίς πρόταση: ${x.reason}.` : x.sentence).replace(/\u00a0/g, ' '));
  const own = places(r).join(' '), foreign = REGIONS.filter((x) => x.slug !== r.slug).flatMap(places).filter((w) => !own.includes(w));
  for (const f of mine) {
    pages += 1;
    const html = read(f), text = words(html).replaceAll('Thermaikos Sentinel', ' ');
    check((html.match(/<h1[\s>]/g) ?? []).length === 1, `${f}: ${(html.match(/<h1[\s>]/g) ?? []).length} h1`);
    check(r.published !== html.includes('class="draft"'), `${f}: η ταινία «δοκιμαστική περιοχή» ${r.published ? 'έμεινε' : 'λείπει'}`);
    for (const w of foreign) check(!text.includes(w), `${f}: ξένος τόπος «${w}»`);
    const junk = /undefined|NaN|\bnull\b|\[object|Infinity/.exec(text);
    check(!junk, `${f}: «${junk?.[0]}» στο κείμενο: …${text.slice(Math.max(0, (junk?.index ?? 0) - 40), (junk?.index ?? 0) + 40)}…`);
    for (const [, attr, raw] of html.matchAll(/\b(href|src)="([^"]*)"/g)) {
      const url = unescape(raw);
      if (/^(https?:|mailto:)/.test(url)) { check(attr === 'href', `${f}: φορτώνει από τρίτο: ${url}`); continue; }
      links += 1;
      const [path, hash] = url.split('#'), to = path || `/${posix.dirname(f)}/`;
      if (/\.\w+$/.test(to)) { check(existsSync(join(DIST, to)), `${f}: λείπει το αρχείο ${to}`); continue; }
      const target = posix.join(to, 'index.html').slice(1);
      check(to.startsWith(`/${r.slug}/`) && files.includes(target), `${f}: σύνδεσμος έξω από την περιοχή ή σε σελίδα που δεν υπάρχει: ${url}`);
      if (hash && files.includes(target)) check(new RegExp(`\\bid="${hash}"`).test(read(target)), `${f}: δεν υπάρχει το #${hash} στο ${to}`);
    }
    // Οι προτάσεις της αρχικής: αυτολεξεί του δικού της αρχείου, ή η φράση για ό,τι έληξε.
    if (f === `${r.slug}/index.html`) {
      const shown = [...html.matchAll(/<(a|p) class="cn-s"[^>]*>([\s\S]*?)<\/\1>/g)].map((m) => words(m[2]).trim());
      check(shown.length === r.topics.length, `${f}: ${shown.length} προτάσεις για ${r.topics.length} θέματα`);
      // Οι σελίδες της δεν φέρνουν δικά της γεγονότα, άρα κανείς δεν κοίταξε αν άλλαξε κάτι
      check(!text.includes('Τίποτα στις πηγές που παρακολουθούμε'), `${f}: λέει ότι δεν άλλαξε τίποτα, χωρίς να το έχει κοιτάξει`);
      for (const s of shown) check(said.includes(s) || s === EXPIRED.replace(/\u00a0/g, ' '), `${f}: πρόταση που δεν είναι στο conclusions.json: «${s}»`);
    }
  }
}

// Οι ίδιοι έλεγχοι με το δημόσιο site: φράσεις για δικό μας όργανο, noindex. Η φραγή «δοκιμαστική περιοχή» είναι εδώ η αναμενόμενη.
const pf = spawnSync('python3', [join(ROOT, 'tools', 'deploy', 'publish_preflight.py'), '--site', '--dist', DIST], { encoding: 'utf8' });
const blocks = `${pf.stdout}`.split('\n').filter((l) => l.includes('ΦΡΑΓΗ:'));
check(pf.stdout.includes('ΕΛΕΓΧΟΣ ΠΡΙΝ ΤΗ ΔΗΜΟΣΙΕΥΣΗ'), `το preflight δεν έτρεξε: ${pf.error ?? pf.stderr.slice(0, 200)}`);
for (const b of blocks) check(b.includes('περιοχή που δεν έχει δημοσιευτεί'), `preflight:${b.split('ΦΡΑΓΗ:')[1]}`);
check(blocks.length === (others.some((r) => !r.published) ? 1 : 0), `preflight: ${blocks.length} φραγές`);

check(others.length === 0 || (pages > 0 && links > 20), `${pages} σελίδες, ${links} σύνδεσμοι — ο έλεγχος τυφλώθηκε`);
for (const b of bad) console.error(`✗ ${b}`);
console.log(`περιοχές: ${others.map((r) => `${r.slug}${r.published ? '' : ' (αδημοσίευτη)'}`).join(', ') || 'καμία άλλη'} · ${pages} σελίδες · ${links} σύνδεσμοι · ${bad.length} ✗`);
process.exit(bad.length ? 1 : 0);
