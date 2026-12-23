/**
 * Η ΑΡΧΙΚΗ ΕΙΝΑΙ ΜΙΑ ΟΘΟΝΗ ΜΕ ΑΠΑΝΤΗΣΕΙΣ (docs/50 D-63), στο ΧΤΙΣΜΕΝΟ `dist/`.
 *
 * Η παλιά αρχική είχε περίπου 2.000 λέξεις. Το όριο των 400 μετριέται με ΟΛΑ ανοιχτά, και κανένα πτυσσόμενο δεν επιτρέπεται: αλλιώς
 * πιάνεται κρύβοντας κείμενο. Κρατά και την πιο φορτωμένη ημέρα, γιατί κάθε μεταβλητό κομμάτι έχει ταβάνι: οι προτάσεις στα 200
 * γράμματα (`conclusions.ts`), τα νέα του μήνα στα `MAX_CHANGES`.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { distPages } from '../../scripts/check_numbers.mjs';
import { MARK_EL, official, zoneMark } from './reference/official.ts';
import { forecastMeta } from './reference/weather.ts';
import { derivedJson, HOME } from './regions.ts';
import { MAX_CHANGES } from './ui/changes.ts';
import { fmtLocal } from './ui/time.ts';

const pages = distPages();
assert.ok(pages?.length, 'χρειάζεται build στο dist/ — τρέξε npm run build');
const html = readFileSync(pages!.find((p) => p.page === '/')!.file, 'utf8');
const main = html.slice(html.indexOf('<main'), html.indexOf('</main>'));
const text = (h: string) => h.replace(/<(script|style)[\s\S]*?<\/\1>/g, ' ').replace(/<[^>]*>/g, ' ').replace(/&[a-z]+;|&#\d+;/gi, ' ').replace(/\s+/g, ' ').trim();

test('dist/: έως 400 λέξεις, χωρίς τίποτα κρυμμένο', () => {
  const n = text(main).split(' ').length;
  assert.ok(n > 100, `μόνο ${n} λέξεις — ο έλεγχος τυφλώθηκε`);
  assert.ok(n <= 400, `${n} λέξεις`);
  assert.doesNotMatch(main, /<details\b/, 'πτυσσόμενο στην αρχική: το κείμενο κρύφτηκε, δεν κόπηκε');
});

test('dist/: καμία τιμή έξω από τα πέντε συμπεράσματα (D-62)', () => {
  const list = /<ul class="cn[\s\S]*?<\/ul>/.exec(main);
  assert.ok(list, 'χωρίς λίστα συμπερασμάτων — ο έλεγχος τυφλώθηκε');
  const rest = text(main.replace(list![0], ' '));
  assert.doesNotMatch(rest, /\d+(?:,\d+)?\s*(?:°C|μποφόρ|mm\b|m\/s|[µμ]g|%|km\b|FNU)/, 'μέτρο ή πρόγνωση χωρίς σύγκριση δίπλα στα συμπεράσματα');
  assert.doesNotMatch(rest, /(?:πιθανότητα|δείκτης|βαθμολογία|πρόβλεψη)/iu);
});

test('dist/: η κολύμβηση παραπέμπει στην αρμόδια αρχή, και οι προτάσεις λένε πώς βγαίνουν', () => {
  assert.match(main, /<h2>Μπορώ να κολυμπήσω;<\/h2>\s*<p>Δεν το κρίνουμε εμείς\.[\s\S]{0,200}?href="https?:\/\/[^"]*bathingwaterprofiles/);
  assert.match(main, /href="[^"]*\/method\/#conclusions"/);
});

test('dist/: τα νέα του μήνα έχουν ημερομηνία, σύνδεσμο και ταβάνι', () => {
  const feed = /<ul class="feed">([\s\S]*?)<\/ul>/.exec(main);
  if (!feed) { assert.match(main, /Τίποτα στις πηγές που παρακολουθούμε/); return; }
  const items = feed[1].match(/<li>[\s\S]*?<\/li>/g) ?? [];
  assert.ok(items.length > 0 && items.length <= MAX_CHANGES, `${items.length} νέα`);
  for (const li of items) {
    assert.match(li, /class="feed-d">\d{1,2} \S+ \d{4}</, `νέο χωρίς ημερομηνία: ${text(li)}`);
    assert.match(li, /<a href="/, `νέο χωρίς σύνδεσμο: ${text(li)}`);
  }
});

test('dist/: η σκηνή και ο χάρτης δείχνουν κάθε ζώνη με το ίδιο σημάδι, και το υπόμνημα του καθενός το εξηγεί', () => {
  // Ως τις 2026-12-23 το κεχριμπαρί σήμαινε «χωρίς πρόσφατη απόφαση» εδώ και «ενεργός περιορισμός» στον μεγάλο χάρτη, όπου οδηγεί το πάτημα.
  const o = official(), map = readFileSync(pages!.find((x) => x.page === '/map')!.file, 'utf8');
  const status = JSON.parse(/data-status="([^"]*)"/.exec(map)![1].replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&'));
  const here = new Map([...main.matchAll(/<i class="mk-ring zs-([A-Z_]+)"><\/i><em>([^<]+)<\/em>/g)].map((m) => [m[2], m[1]]));
  assert.ok(here.size >= 6, `${here.size} ζώνες στον χάρτη της αρχικής — ο έλεγχος τυφλώθηκε`);
  const key = /class="hm-key">([\s\S]*?)<\/div>/.exec(main)![1], legend = /<ul class="maplegend">([\s\S]*?)<\/ul>/.exec(map)![1];
  for (const z of o.zones) {
    const mark = zoneMark(z, o.staleThreshold);
    assert.equal(status.zones[z.zone].mark, mark, `/map: ${z.zone}`);
    if (!here.has(z.zone)) continue;
    assert.equal(here.get(z.zone), mark, `αρχική: ${z.zone}`);
    for (const [where, h] of [['αρχική', key], ['/map', legend]]) {
      assert.match(h, new RegExp(`mk-ring zs-${mark}"[^>]*>\\s*</(?:i|span)>\\s*${MARK_EL[mark]}`), `${where}: το υπόμνημα δεν εξηγεί το «${MARK_EL[mark]}»`);
    }
  }
});

test('dist/: «Τελευταία ανανέωση» είναι η ώρα των στοιχείων, όχι του build — ίδια με την Κατάσταση πηγών', () => {
  const when = fmtLocal(forecastMeta(HOME)!.fetched_at);
  assert.ok(text(main).includes(`Τελευταία ανανέωση: ${when}`), `η αρχική δεν γράφει ${when}`);
  assert.ok(text(readFileSync(pages!.find((x) => x.page === '/status')!.file, 'utf8')).includes(`Τελευταία ανανέωση: ${when}`), 'η Κατάσταση πηγών γράφει άλλη ώρα');
});

test('dist/: πέντε θέματα, και η καθεμιά πρόταση ολόκληρη: η μεγάλη αρχή και η συνέχειά της είναι ακριβώς ό,τι έγραψε ο κανόνας', () => {
  const plain = (h: string) => h.replace(/<[^>]*>/g, '').replace(/&#39;/g, "'").replace(/&quot;/g, '"').replace(/&amp;/g, '&').replace(/\u00a0/g, ' ');
  const items = [...main.matchAll(/<li(?:\s[^>]*)? data-topic="(\w+)"([\s\S]*?)<\/li>/g)], raw = derivedJson(HOME, 'conclusions.json').items;
  assert.equal(items.length, 5, 'πέντε θέματα');
  for (const [, topic, body] of items) {
    const said = plain(/<a class="cn-s"[^>]*>([\s\S]*?)<\/a>/.exec(body)![1]), lead = /<b class="cn-k">([^<]*)<\/b>/.exec(body)?.[1], x = raw.find((i: { topic: string }) => i.topic === topic);
    if (/data-valid-until|shellfish/.test(body + topic) && !x.silent && !said.startsWith('Η προηγούμενη')) {
      assert.equal(said, x.sentence.replace(/\u00a0/g, ' '), topic);
      assert.equal(plain(lead ?? ''), x.lead.replace(/\u00a0/g, ' '), `${topic}: η μεγάλη αρχή`);
      assert.match(body, /class="cn-go"[^>]* hidden/, `${topic}: το «Δείξε πού» το ανάβει η σκηνή, όχι το HTML`);
    } else assert.equal(lead, undefined, `${topic}: μεγάλα γράμματα σε θέμα χωρίς πρόταση`);
    assert.match(body, /class="cn-src">[^<]+<!-- -->|class="cn-src">/, `${topic}: χωρίς πηγή`);
  }
});

test('dist/: χωρίς JS η σκηνή είναι μια εικόνα με λεζάντα, και λέει τι είναι στοιχείο και τι σχέδιο', () => {
  const sc = /<figure class="sc"[\s\S]*?<\/figure>/.exec(main)![0];
  assert.match(sc, /data-state="still"/);
  assert.match(sc, /<img class="sc-still"[^>]* alt="[^"]{40,}"/, 'η εικόνα δεν περιγράφεται');
  assert.match(sc, /<figcaption[^>]*>\s*<span class="sc-cap">[^<]{30,}/, 'χωρίς λεζάντα');
  assert.match(sc, /<div class="sc-hours" hidden|<\/span>\s*<\/figcaption>/, 'χάρακας ωρών χωρίς JS');
  const note = text(main.slice(main.indexOf('Τι βλέπετε στον κόλπο')));
  for (const w of ['Sentinel-2', 'EMODnet', 'φορές', 'ναυσιπλοΐα', 'φώτα', 'δεν δείχνει κύμα']) assert.ok(note.includes(w), `η εξήγηση της σκηνής δεν γράφει «${w}»`);
});
