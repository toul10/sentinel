/** Φέρνει τα αρχεία της σκηνής. Το χρησιμοποιούν η σελίδα (`page.js`) και η φωτογράφιση της ακίνητης εικόνας (`tools/scene/poster.mjs`). */
const image = async (url) => createImageBitmap(await (await fetch(url)).blob(), { colorSpaceConversion: 'none', premultiplyAlpha: 'none' });

/** Δύο φορές διαφορές, Int16: όπως τα έγραψε το `tools/scene/build_scene.py`. */
async function relief({ url, w, h, unit }) {
  const d = new Int16Array(await (await fetch(url)).arrayBuffer());
  if (d.length !== w * h) throw new Error('ανάγλυφο: άλλο μέγεθος');
  for (let i = w; i < d.length; i++) d[i] += d[i - w];
  for (let i = 0; i < d.length; i++) if (i % w) d[i] += d[i - 1];
  return Float32Array.from(d, (x) => x * unit);
}

export async function ground(f) {
  const [z, mask, skin] = await Promise.all([relief(f.relief), image(f.mask), image(f.skin)]);
  return { relief: z, w: f.relief.w, h: f.relief.h, mask, skin };
}

/** Το πεδίο ανέμου, βροχής και σύννεφων (`tools/scene/fetch_field.py`), με το παράθυρο της πρότασης του καιρού. */
export async function weather({ url, until, end }) {
  const j = await (await fetch(url)).json(), m = j._meta, bytes = (k) => Uint8Array.from(atob(j[k]), (c) => c.charCodeAt(0)), scale = (a, k) => Float32Array.from(a, (x) => x * k);
  return { nx: m.nx, ny: m.ny, hours: m.hours, from: Date.parse(m.from), until: Date.parse(until), end: Date.parse(end),
    u: scale(new Int8Array(bytes('u').buffer), m.wind_step_ms), v: scale(new Int8Array(bytes('v').buffer), m.wind_step_ms), rain: scale(bytes('rain'), m.rain_step_mm), cloud: scale(bytes('cloud'), 0.01) };
}

/** Πόσο λεπτό είναι το σχέδιο: πλέγμα, εικόνα σκιάς, pixels ανά CSS pixel, νήματα ανέμου, σταγόνες. */
export const QUALITY = { s: { grid: 360, light: 448, dpr: 2, wind: 260, rain: 800 }, l: { grid: 640, light: 1024, dpr: 2, wind: 700, rain: 2400 } };
