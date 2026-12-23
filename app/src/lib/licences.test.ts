/**
 * ΑΔΕΙΕΣ: ό,τι έλεγε η σελίδα «Άδειες και ανοικτά δεδομένα» υπάρχει ακόμη στο /data (docs/50 D-63).
 *
 * Μια αναφορά που λείπει δεν φαίνεται πουθενά ως σφάλμα: η σελίδα χτίζεται, οι αριθμοί περνούν, και απλώς παραβιάζουμε τους όρους
 * μιας πηγής. Γι' αυτό κάθε γραμμή ελέγχεται με το όνομά της, και οι όροι έναντι του μητρώου `data/catalog/sources.json`.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { distPages } from '../../scripts/check_numbers.mjs';
import { SOURCES } from './reference/provenance.ts';
import * as sat from './reference/sat.ts';
import { REPO } from './config.ts';

const pages = distPages();
assert.ok(pages?.length, 'χρειάζεται build στο dist/ — τρέξε npm run build');
const html = readFileSync(pages!.find((p) => p.page === '/data')!.file, 'utf8');
const visible = (h: string) => h.replace(/<[^>]*>/g, ' ').replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&').replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/\s+/g, ' ').trim();
const rowsUnder = (caption: string) => {
  const i = html.indexOf(`id="${caption}"`);
  assert.ok(i > 0, `λείπει ο πίνακας ${caption}`);
  return (html.slice(i, html.indexOf('</table>', i)).split('<tbody>')[1].match(/<tr[\s\S]*?<\/tr>/g) ?? []).map((r) => (r.match(/<td[\s\S]*?<\/td>/g) ?? []).map(visible));
};

test('κάθε πηγή του site έχει γραμμή, με την άδειά της ΑΥΤΟΛΕΞΕΙ από το μητρώο', () => {
  const reg = new Map((JSON.parse(readFileSync(new URL('../../../data/catalog/sources.json', import.meta.url), 'utf8')).sources as { id: string; licence: string }[]).map((r) => [r.id, r.licence]));
  const rows = rowsUnder('cap-reference');
  for (const s of SOURCES) {
    const row = rows.find((r) => r[0].startsWith(s.title));
    assert.ok(row, `χωρίς γραμμή: ${s.title}`);
    for (const id of s.registry) assert.ok(row![1].includes(reg.get(id)!.replace(/\s+/g, ' ').trim()), `${s.title}: η άδεια δεν είναι του μητρώου — «${row![1]}»`);
  }
  assert.equal(rows.length, SOURCES.length + 5, 'οι πηγές, ανάγλυφο, ακτή και φώτα της σκηνής, γραμματοσειρά, υπόβαθρο του χάρτη, ύδατα κολύμβησης');
  for (const id of ['emodnet-bathymetry-dtm', 'esa-worldcover-2021']) assert.ok(rows.some((r) => r[1] === reg.get(id)), `η σκηνή χωρίς άδεια: ${id}`);
  assert.ok(rows.some((r) => /Γραμματοσειρά/.test(r[0]) && /SIL Open Font License/.test(r[1])), 'η γραμματοσειρά χωρίς άδεια');
});

test('οι όροι που δεσμεύουν όποιον αναδημοσιεύει λέγονται δίπλα στην πηγή τους', () => {
  const rows = rowsUnder('cap-reference');
  const row = (title: RegExp) => { const r = rows.filter((x) => title.test(x[0])); assert.ok(r.length, `χωρίς γραμμή: ${title}`); return r.map((x) => x.join(' ')); };
  const olth = row(/ΟΛΘ/);
  assert.equal(olth.length, 2, 'νερό και σωματίδια του ΟΛΘ είναι δύο πηγές');
  for (const r of olth) assert.match(r, /CC BY-SA 4\.0[\s\S]*Share-alike/i);
  for (const r of row(/Open-Meteo|ICON-EU/)) assert.match(r, /CC BY 4\.0|non-commercial/);
  assert.match(row(/Ύδατα κολύμβησης/)[0], /Χωρίς δηλωμένη άδεια[\s\S]*μόνη αρμόδια αξιολόγηση/);
  assert.match(row(/Υπόβαθρο του χάρτη/)[0], /OpenStreetMap[\s\S]*ODbL/);
});

test('δορυφορικό SST: τα τρία datasets, και η αναφορά με τη φράση ΚΑΙ τα DOI που ζητά η άδεια', () => {
  const rows = rowsUnder('cap-sat');
  assert.deepEqual(rows.map((r) => r[0]), sat.PRODUCTS.datasets.map((x) => x.id));
  const t = visible(html);
  assert.ok(html.includes(`<pre class="lic-pre">${sat.CREDIT}</pre>`), 'λείπει το κείμενο που ζητά η άδεια');
  assert.ok(sat.CREDIT.startsWith('Generated using E.U. Copernicus Marine Service Information; https://doi.org/10.'), sat.CREDIT);
  for (const d of sat.PRODUCTS.datasets) assert.ok(sat.CREDIT.includes(d.doi), `χωρίς DOI: ${d.id}`);
  assert.ok(t.includes(sat.PRODUCTS.current.id), 'δεν λέει ποιο προϊόν διαβάζει σήμερα');
});

test('τι είναι δικό μας: κώδικας MIT σε ανοιχτό repository, δικοί μας πίνακες CC BY 4.0, share-alike όπου το ζητά η πηγή (D-65)', () => {
  const ours = rowsUnder('cap-publish').map((r) => r.join(' '));
  assert.ok(ours.some((r) => /Κώδικας[\s\S]*MIT/.test(r)));
  assert.ok(ours.some((r) => /πίνακες[\s\S]*CC BY 4\.0[\s\S]*ΟΛΘ[\s\S]*ΕΚΒΥ[\s\S]*share-alike/.test(r)));
  assert.ok(html.includes(`href="${REPO}"`) && html.includes(`href="${REPO}/blob/main/DATA-LICENSES.md"`), 'χωρίς σύνδεσμο στο repository');
  assert.doesNotMatch(visible(html), /δεν είναι ακόμη δημόσιο|Δεν έχει οριστεί/);
});
