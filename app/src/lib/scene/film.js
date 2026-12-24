/**
 * Η ΣΚΗΝΗ ΤΟΥ `/sea` (D-68): η θερμοκρασία της επιφάνειας ζωγραφισμένη στο νερό, με χάρακα ημερών.
 *
 * ΕΔΩ Η ΣΚΗΝΗ ΔΕΙΧΝΕΙ ΤΙΜΗ, ΑΝΤΙΘΕΤΑ ΜΕ ΤΗΝ ΑΡΧΙΚΗ. Γι' αυτό το χρώμα του νερού ΔΕΝ περνά από το φως της σκηνής: είναι ακριβώς το χρώμα του
 * υπομνήματος. Όπου το προϊόν δεν έχει κελί θάλασσας δεν έχει ούτε χρώμα, και το πλαίσιο δείχνει ως πού φτάνουν τα στοιχεία.
 * Η ΣΕΛΙΔΑ ΣΤΕΚΕΙ ΧΩΡΙΣ ΑΥΤΟ: κείμενο, ακίνητη εικόνα και πίνακας έρχονται από το HTML. Η μηχανή κατεβαίνει μόνο όταν η ενότητα πλησιάσει.
 */
import { read, RAMP, VIEW } from './sea.js';

const root = document.querySelector('[data-film]'), $ = (s) => root.querySelector(s);
const quiet = matchMedia('(prefers-reduced-motion: reduce)').matches, clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const deg = (x) => `${x.toFixed(1).replace('.', ',')}\u00a0°C`;

/* Κάθε υφή έχει τιμή × κάλυψη και κάλυψη: η παρεμβολή ανάμεσα σε κελιά παίρνει βάρος μόνο από θάλασσα, ποτέ από στεριά. */
const PAINT = `uniform sampler2D uSea, uRamp;
vec4 paint(vec4 o, vec3 n){ vec2 q=(vUV-uRect.xy)/(uRect.zw-uRect.xy), k=step(vec2(0.),q)*step(q,vec2(1.)), s=texture(uSea,q).rg; float a=k.x*k.y*smoothstep(.12,.5,s.g);
  return mix(o, vec4(texture(uRamp, vec2(s.r/max(s.g,.004)*.996+.002,.5)).rgb*(1.+(n.x+n.z)*.3), 1.), a); }`;

async function start(c) {
  const narrow = matchMedia('(max-width:559px)'), cv = document.createElement('canvas');
  const gl = cv.getContext('webgl2', { alpha: false, antialias: true, failIfMajorPerformanceCaveat: true }); if (!gl) return;
  const k = narrow.matches || (navigator.deviceMemory ?? 8) < 4 ? 's' : 'l';
  const [{ Gulf }, { ground, QUALITY }, j] = await Promise.all([import('./gulf.js'), import('./load.js'), fetch(c.url).then((r) => r.json())]);
  const land = await ground(c.files[k]), t = read(j), last = t.days - 1, view = $('.sc-view');
  cv.className = 'sc-canvas'; cv.setAttribute('aria-hidden', 'true'); $('picture').after(cv);
  const g = new Gulf(gl, { ...c, ...land }, { ...QUALITY[k], wind: 0, rain: 0 }, PAINT);

  /* ── χρώμα ── */
  const texture = (fmt, w, h, f, data) => {
    const x = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, x); gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1); gl.texImage2D(gl.TEXTURE_2D, 0, fmt, w, h, 0, f, gl.UNSIGNED_BYTE, data);
    for (const [n, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, n, v);
    return x;
  };
  const strip = new Uint8Array(256 * 4), grid = new Uint8Array(t.nx * t.ny * 2);
  for (let i = 0; i < 256; i++) { const x = (i / 255) * (RAMP.length - 1), a = Math.min(x | 0, RAMP.length - 2); for (let b = 0; b < 4; b++) strip[i * 4 + b] = b === 3 ? 255 : RAMP[a][b] + (RAMP[a + 1][b] - RAMP[a][b]) * (x - a); }
  g.tex.uRamp = texture(gl.RGBA8, 256, 1, gl.RGBA, strip); g.tex.uSea = texture(gl.RG8, t.nx, t.ny, gl.RG, grid);
  /** Χρώμα και ανάμεσα σε δύο ημέρες, για ομαλή κίνηση. Αριθμός γράφεται μόνο για ολόκληρη ημέρα. */
  function colour(day) {
    const a = Math.min(day | 0, last), b = Math.min(a + 1, last), f = day - a;
    for (let i = 0; i < t.cell.length; i++) { if (t.cell[i] < 0) continue; const x = t.at(a, i) * (1 - f) + t.at(b, i) * f; grid[i * 2] = clamp(((x - c.lo) / (c.hi - c.lo)) * 255, 0, 255); grid[i * 2 + 1] = 255; }
    gl.bindTexture(gl.TEXTURE_2D, g.tex.uSea); gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1); gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, t.nx, t.ny, gl.RG, gl.UNSIGNED_BYTE, grid);
  }

  /* ── θέση, ετικέτες ── */
  const home = () => { const v = narrow.matches ? VIEW.tall : VIEW.wide; Object.assign(g.cam, v); g.shift = v.shift; };
  const nw = g.uv(t.box.west, t.box.north), se = g.uv(t.box.east, t.box.south); g.rect = [...nw, ...se]; g.seaOnly = true; g.curtain = 0; g.focus = 1; home(); g.setTime(Date.parse(VIEW.at));
  const inGrid = (u, v) => { const x = Math.floor(((u - nw[0]) / (se[0] - nw[0])) * t.nx), y = Math.floor(((v - nw[1]) / (se[1] - nw[1])) * t.ny); return x < 0 || y < 0 || x >= t.nx || y >= t.ny ? -1 : y * t.nx + x; };
  const pin = $('.sc-pin'), key = $('.sc-key'), tools = $('.sc-tools'), first = g.uv(...c.pin), kept = { u: first[0], v: first[1], name: c.near }; let spot = kept, day = last;
  const towns = [...root.querySelectorAll('[data-at]')].map((el) => { const [lon, lat] = el.dataset.at.split(',').map(Number); return { el, p: g.place(...g.uv(lon, lat), 0.05) }; });
  function labels() {
    const v = t.at(Math.round(day), inGrid(spot.u, spot.v)), p = g.project(g.place(spot.u, spot.v, 0.01));
    pin.firstChild.textContent = v === null ? '' : deg(v); pin.lastChild.textContent = spot.name; const w = pin.offsetWidth, h = pin.offsetHeight, flip = p[0] + w > g.css[0] - 6, low = p[1] - h < key.offsetTop + key.offsetHeight + 4 && p[0] + w > key.offsetLeft, at = [p[0] - (flip ? w : 0), low ? p[1] : p[1] - h];
    const taken = [...[key, tools].map((e) => [e.offsetLeft, e.offsetTop, e.offsetWidth, e.offsetHeight]), ...(v === null ? [] : [[...at, w, h]])];
    pin.classList.toggle('is-flip', flip); pin.classList.toggle('is-low', low); pin.classList.toggle('is-none', v === null); pin.style.transform = `translate(${at[0].toFixed(1)}px,${at[1].toFixed(1)}px)`;
    for (const { el, p: place } of towns) {
      const q = g.project(place), tw = el.offsetWidth, th = el.offsetHeight, x = q[0] - tw / 2, y = q[1] - th, free = x > 4 && y > 4 && x + tw < g.css[0] - 4 && y + th < g.css[1] - 4 && !taken.some(([a, b, c, d]) => x < a + c + 6 && x + tw > a - 6 && y < b + d + 4 && y + th > b - 4);
      el.style.transform = `translate(${x.toFixed(1)}px,${y.toFixed(1)}px)`; el.classList.toggle('is-off', !free); if (free) taken.push([x, y, tw, th]);
    }
  }
  /** Από pixel της οθόνης στο νερό: πού κόβει η γραμμή του ματιού το y = 0, και αν τη σταματά βουνό. */
  function pick(e) {
    const r = cv.getBoundingClientRect(), m = g.VP, a = ((e.clientX - r.left) / r.width) * 2 - 1, b = 1 - ((e.clientY - r.top) / r.height) * 2;
    const A = m[0] - a * m[3], B = m[8] - a * m[11], C = a * m[15] - m[12], D = m[1] - b * m[3], E = m[9] - b * m[11], F = b * m[15] - m[13], d = A * E - B * D, x = (C * E - B * F) / d, z = (A * F - C * D) / d;
    const u = x / g.size[0] + 0.5, v = z / g.size[1] + 0.5, i = inGrid(u, v); if (i < 0 || t.cell[i] < 0) return null;
    for (let s = 0.02; s < 1; s += 0.03) { const at = [x + (g.eye[0] - x) * s, g.eye[1] * s, z + (g.eye[2] - z) * s], p = [at[0] / g.size[0] + 0.5, at[2] / g.size[1] + 0.5]; if (p[0] < 0 || p[1] < 0 || p[0] > 1 || p[1] > 1) break; if (g.heightAt(...p) * g.ex[0] > at[1]) return null; }
    return { u, v, name: '' };
  }

  /* ── χάρακας ημερών ── */
  const box = $('.sc-hours'), range = box.querySelector('input'), play = box.querySelector('button'), when = $('.sc-when'), says = c.days; let run = null;
  function show(x) { day = x; const i = Math.round(x); colour(x); range.value = i; when.textContent = says[i][0]; range.setAttribute('aria-valuetext', `${says[i][0]}, από ${deg(says[i][1])} ως ${deg(says[i][2])}`); ask(); }
  function press(on, secs = 8) { run = on ? { from: day >= last ? 0 : day, t: 0, secs } : null; if (run) run.secs *= (last - run.from) / last; play.classList.toggle('is-on', on); play.setAttribute('aria-pressed', on); ask(); }
  range.max = last; range.addEventListener('input', () => { press(false); show(+range.value); }); play.addEventListener('click', () => press(!run));

  /* ── χέρια ── */
  let drag = null; const turn = (az, el) => { g.cam.az += az; g.cam.el = clamp(g.cam.el + el, 18, 80); ask(); };
  cv.addEventListener('pointerdown', (e) => { drag = { x: e.clientX, y: e.clientY, far: 0 }; cv.setPointerCapture(e.pointerId); });
  cv.addEventListener('pointermove', (e) => {
    if (!drag) { if (e.pointerType === 'mouse') { spot = pick(e) ?? kept; ask(); } return; }
    const x = e.clientX - drag.x, y = e.clientY - drag.y; drag = { x: e.clientX, y: e.clientY, far: drag.far + Math.hypot(x, y) }; if (drag.far > 4) turn(x * 0.3, e.pointerType === 'mouse' ? y * 0.2 : 0);
  });
  cv.addEventListener('pointerup', (e) => { if (drag?.far <= 4) { const p = pick(e); if (p) spot = Object.assign(kept, p); } drag = null; ask(); });
  for (const n of ['pointercancel', 'pointerleave']) cv.addEventListener(n, () => { drag = null; spot = kept; ask(); });
  let swing = null; for (const b of root.querySelectorAll('[data-turn]')) b.addEventListener('click', () => { swing = { from: g.cam.az, by: +b.dataset.turn, t: quiet ? 1 : 0 }; ask(); });
  narrow.addEventListener('change', () => { home(); ask(); }); new ResizeObserver(() => ask()).observe(view);

  /* ── καρέ: μόνο όταν κάτι άλλαξε. Καμία μόνιμη κίνηση, άρα ούτε κουμπί παύσης ── */
  const ease = (x) => (x < 0.5 ? 2 * x * x : 1 - (-2 * x + 2) ** 2 / 2); let raf = 0, was = 0;
  function ask() { raf ||= requestAnimationFrame(frame); }
  function frame(now) {
    raf = 0; if (!cv.isConnected) return; const dt = Math.min(0.05, was ? (now - was) / 1000 : 0); was = now;
    if (run) { run.t = Math.min(1, run.t + dt / run.secs); const x = run.from + (last - run.from) * (run.soft ? ease(run.t) : run.t); if (run.t === 1) press(false); show(x); }
    if (swing) { swing.t = Math.min(1, swing.t + dt / 0.8); g.cam.az = swing.from + swing.by * ease(swing.t); if (swing.t === 1) swing = null; else ask(); }
    g.draw(0); labels(); if (!raf) was = 0;
  }
  cv.addEventListener('webglcontextlost', () => { cv.remove(); box.hidden = true; $('.sc-cap').hidden = false; root.dataset.state = 'still'; });

  show(quiet ? last : 0); g.draw(0); if (gl.getError()) { cv.remove(); return; }
  root.dataset.state = 'on'; box.hidden = false; $('.sc-cap').hidden = true; for (const e of document.querySelectorAll('[data-film-help]')) e.hidden = false;
  /* Η μία στιγμή της ενότητας: οι δύο μήνες περνούν μία φορά, μόλις φανεί, και σταματούν στη νεότερη ημέρα. */
  if (!quiet) new IntersectionObserver(([e], o) => { if (e.isIntersecting && !run) { o.disconnect(); if (day === 0) { press(true, 4.5); run.soft = true; } } }, { threshold: 0.45 }).observe(view);
}

if (root && !navigator.connection?.saveData) new IntersectionObserver(([e], o) => {
  if (!e.isIntersecting) return; o.disconnect();
  start(JSON.parse(root.dataset.film)).catch((x) => { $('.sc-canvas')?.remove(); root.dataset.state = 'still'; console.warn('σκηνή:', x); });
}, { rootMargin: '400px' }).observe(root);
