/** Το γράφημα του καιρού δείχνει ΑΚΡΙΒΩΣ τις ώρες της πρότασης, στην ίδια κλίμακα (D-63). */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { BEAUFORT_MS, EAQI_EL, beaufort, hoursBetween, weatherHours } from './weather.ts';
import { HOME } from '../regions.ts';
import { windChart } from '../charts/hours.ts';

const at = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
const rules = at('../../../../tools/conclusions/rules.py');
const raw = JSON.parse(at('../../../../data/derived/conclusions.json'));

test('κλίμακες ίδιες με το rules.py: Beaufort και European AQI', () => {
  assert.deepEqual(/^BEAUFORT_MS = \(([^)]*)\)/m.exec(rules)![1].split(',').map(Number), [...BEAUFORT_MS]);
  assert.deepEqual([.../^EAQI_EL = \(([^)]*)\)/m.exec(rules)![1].matchAll(/"([^"]+)"/g)].map((m) => m[1]), [...EAQI_EL]);
  assert.deepEqual([0, 0.3, 5.4, 5.5, 7.94, 7.96, 33].map(beaufort), [0, 1, 3, 4, 4, 5, 12]);
});

test('ίδιες ώρες με την πρόταση, και καμία ώρα όταν έχει λήξει', () => {
  const x = raw.items.find((i: { topic: string }) => i.topic === 'weather');
  const w = weatherHours(new Date(raw._meta.generated_at), HOME);
  if (x.silent) { assert.equal(w, null); return; }
  assert.equal(w!.hours.length, x.values.hours);
  assert.equal(Math.max(...w!.hours.map((h) => h.wind)).toFixed(1), x.values.max_forecast_ms.toFixed(1));
  assert.ok(Math.abs(w!.rain!.total - x.values.rain_mm) < 0.06, `σύνολο βροχής ${w!.rain!.total} ≠ ${x.values.rain_mm}`);
  assert.ok(x.sentence.replace(/\u00a0/g, ' ').includes(w!.wind!.claim.replace(/\u00a0/g, ' ')));
  assert.equal(weatherHours(new Date(Date.parse(x.valid_until)), HOME), null, 'πρόταση που έληξε αφήνει πίσω της γράφημα');
});

test('κενή τιμή δεν γίνεται άπνοια: η ώρα λείπει', () => {
  const f = { _meta: { run_at: '' }, times: ['2026-01-01T00:00:00Z', '2026-01-01T01:00:00Z', '2026-01-01T02:00:00Z'],
    series: { wind_speed_ms: [1, null, 3], precipitation_mm: [0, 0, 0] } };
  assert.deepEqual(hoursBetween(f, '2026-01-01T00:20:00Z', '2026-01-01T03:00:00Z').map((h) => h.wind), [1, 3]);
  assert.equal(hoursBetween(f, '2026-01-01T00:20:00Z', '2026-01-01T02:00:00Z').length, 1, 'το τέλος του παραθύρου δεν ανήκει στο παράθυρο');
});

test('η γραμμή της πρότασης: «έως 4» στο τέλος της βαθμίδας, «8 ή περισσότερο» στην αρχή της', () => {
  const hours = Array.from({ length: 24 }, (_, i) => ({ at: new Date(Date.UTC(2026, 0, 1, i)).toISOString(), wind: 3, rain: 0 }));
  const y = (upto: number, claim: string, wind = 3) => {
    const svg = windChart(hours.map((h) => ({ ...h, wind })), { upto, claim }, { title: 't', desc: 'd' });
    const ref = Number(/y1="([\d.]+)%" y2="[\d.]+%" stroke="#4F5B78"/.exec(svg)![1]);
    const grid = [...svg.matchAll(/y1="([\d.]+)%" y2="[\d.]+%" stroke="#D8E0EF"/g)].map((m) => Number(m[1]));
    return grid.indexOf(ref);       // 0 = μηδέν, k = η αρχή της βαθμίδας k
  };
  assert.equal(y(4, 'έως 4 μποφόρ'), 5);
  assert.equal(y(6, 'έως 6 μποφόρ', 9), 7);
  assert.equal(y(8, '8 μποφόρ ή περισσότερο', 15), 8);
  assert.equal(y(9, '8 μποφόρ ή περισσότερο', 18), 8);
});
