/**
 * Η ΣΚΗΝΗ ΤΗΣ ΑΡΧΙΚΗΣ (D-67): δένει το σχέδιο του `gulf.js` με τη σελίδα.
 *
 * Η ΣΕΛΙΔΑ ΣΤΕΚΕΙ ΧΩΡΙΣ ΑΥΤΟ ΤΟ ΑΡΧΕΙΟ. Κείμενο, προτάσεις και μια ακίνητη εικόνα του κόλπου έρχονται από το HTML. Χωρίς WebGL2, με «εξοικονόμηση
 * δεδομένων» ή σε οποιοδήποτε σφάλμα μένει η εικόνα, και κανένα κουμπί που δεν δουλεύει δεν εμφανίζεται.
 *
 * Η ΣΚΗΝΗ ΔΕΝ ΛΕΕΙ ΤΙΠΟΤΑ ΔΙΚΟ ΤΗΣ: δείχνει ΠΟΥ ισχύει κάθε πρόταση. Άνεμος και βροχή φαίνονται μόνο στη γενική εικόνα και στον καιρό (αλλού οι
 * γραμμές θα διαβάζονταν σαν κύμα ή ρεύμα, D-44), μόνο όσο ισχύει η πρόταση του καιρού, και μόνο ως το τέλος του παραθύρου της.
 */
import { Gulf, OVERVIEW, clamp, sky } from './gulf.js';
import { ground, weather, QUALITY } from './load.js';

const H = 36e5, root = document.querySelector('[data-scene]'), $ = (s) => root.querySelector(s);
const quiet = matchMedia('(prefers-reduced-motion: reduce)').matches;
const ease = (x) => (x < 0.5 ? 4 * x * x * x : 1 - (-2 * x + 2) ** 3 / 2);
const part = (ms, o) => new Intl.DateTimeFormat('el-GR', { timeZone: 'Europe/Athens', ...o }).format(ms);
const hourOf = (ms) => +new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Athens', hour: '2-digit', hourCycle: 'h23' }).format(ms);

async function start() {
  const c = JSON.parse(root.dataset.scene), view = $('.sc-view'), narrow = matchMedia('(max-width:559px)');
  if (navigator.connection?.saveData) return;
  const cv = document.createElement('canvas'), gl = cv.getContext('webgl2', { alpha: false, antialias: true, powerPreference: 'high-performance', failIfMajorPerformanceCaveat: true });
  if (!gl) return;
  if (document.readyState !== 'complete') await new Promise((ok) => addEventListener('load', ok, { once: true }));
  const k = narrow.matches || (navigator.deviceMemory ?? 8) < 4 ? 's' : 'l', f = c.files[k];
  const fresh = c.field && Date.parse(c.field.until) > Date.now();
  const [land, field] = await Promise.all([ground(f), fresh ? weather(c.field).catch(() => null) : null]);
  cv.className = 'sc-canvas'; $('picture').after(cv);
  const g = new Gulf(gl, { ...c, ...land, field }, { ...QUALITY[k] });

  /* ── κατάσταση ── */
  const home = () => (narrow.matches ? OVERVIEW.tall : OVERVIEW.wide), now = Date.now();
  let topic = null, flight = null, sweep = null, playing = false, moving = !quiet, seen = true, asked = true, last = performance.now(), slow = [];
  const redraw = () => { asked = true; };
  const settle = () => { Object.assign(g.cam, home()); g.shift = home().shift; redraw(); };
  settle(); g.setTime(now);

  /* ── ετικέτες: ακολουθούν το ανάγλυφο, και όποια πέφτει πάνω σε άλλη κρύβεται ── */
  const marks = [...root.querySelectorAll('[data-at]')].map((el) => { const [lon, lat] = el.dataset.at.split(',').map(Number), [u, v] = g.uv(lon, lat), zone = el.classList.contains('hm-zone'); return { el, p: g.place(u, v, zone ? 0.01 : 0.05), zone, name: el.querySelector('em') }; });
  const pin = $('.sc-pin'), fixed = [document.getElementById('now-h')?.parentElement, $('.sc-back'), $('.sc-tools'), $('.sc-key')].filter(Boolean);
  function layout() {
    const base = view.getBoundingClientRect(), taken = fixed.map((e) => e.getBoundingClientRect()).filter((r) => r.width).map((r) => [r.left - base.left, r.top - base.top, r.right - base.left, r.bottom - base.top]), top = taken[0]?.[3] ?? 0;
    const set = (el, p, dx, dy) => {
      const w = el.offsetWidth, h = el.offsetHeight, x = clamp(p[0] + dx * w, 6, g.css[0] - w - 6), y = p[1] + dy * h, r = [x - 4, y - 2, x + w + 4, y + h + 2];
      const ok = p[0] > 0 && p[0] < g.css[0] && y > 2 && y + h < g.css[1] - 2 && !taken.some((b) => r[0] < b[2] && r[2] > b[0] && r[1] < b[3] && r[3] > b[1]);
      el.style.transform = `translate(${x.toFixed(1)}px,${y.toFixed(1)}px)`; el.classList.toggle('is-off', !ok); if (ok) taken.push(r);
    };
    /* Ζώνη: ο κύκλος στη θέση της, και το όνομα δεξιά, αριστερά, πάνω ή κάτω του, όπου χωρά πρώτα. */
    const tag = ({ el, name }, [x, y]) => {
      const w = name.offsetWidth, h = name.offsetHeight, spots = [[x + 13, y - h / 2], [x - 13 - w, y - h / 2], [x - w / 2, y - 12 - h], [x - w / 2, y + 12]];
      const at = spots.find(([a, b]) => a > 3 && a + w < g.css[0] - 3 && b > 3 && b + h < g.css[1] - 3 && !taken.some((r) => a < r[2] && a + w > r[0] && b < r[3] && b + h > r[1]));
      el.style.transform = `translate(${x.toFixed(1)}px,${y.toFixed(1)}px)`; if (at) { name.style.transform = `translate(${(at[0] - x).toFixed(1)}px,${(at[1] - y).toFixed(1)}px)`; taken.push([at[0] - 2, at[1] - 1, at[0] + w + 2, at[1] + h + 1]); }
      name.classList.toggle('is-off', !at); el.classList.toggle('is-off', x < 9 || x > g.css[0] - 9 || y < 9 || y > g.css[1] - 9);
    };
    if (topic && !topic.marks) { const p = g.project(topic.pin); set(pin, [p[0], Math.max(p[1], top + pin.offsetHeight + 8)], 0, -1); }
    const shown = marks.filter((m) => m.zone === !!topic?.marks).map((m) => ({ ...m, at: g.project(m.p) })); for (const m of marks) if (m.zone !== !!topic?.marks) m.el.classList.add('is-off');
    /* Ο κύκλος μιας ζώνης μένει πάντα: είναι το σημάδι της. Κρύβεται μόνο το όνομα που δεν χωρά. */
    if (topic?.marks) for (const m of shown) taken.push([m.at[0] - 9, m.at[1] - 9, m.at[0] + 9, m.at[1] + 9]);
    for (const m of shown) if (m.zone) tag(m, m.at); else set(m.el, m.at, -0.5, -1);
  }

  /* ── πτήση στο σημείο όπου ισχύει μια πρόταση ── */
  const lit = () => (field && Date.now() < field.until && !sweep && (!topic || topic.name === 'weather') ? 1 : 0);
  /** Τέλος της αρχικής κίνησης, είτε έφτασε στην ώρα της είτε την έκοψε ένα πάτημα. */
  const arrive = () => { if (sweep) { sweep = null; root.dataset.state = 'on'; show(0); } };
  function go(name) {
    arrive();
    const s = name && c.spots[name]; topic = null;
    if (s) {
      const { rect, pin: at, cam } = g.aim(s, narrow.matches ? (s.marks ? 0.86 : 1.12) : 1); topic = { name, marks: s.marks, pin: at, cam };
      g.rect = rect; g.seaOnly = !!s.sea; pin.textContent = s.pin || root.querySelector('.sc-key span').textContent;
    }
    pin.classList.toggle('is-none', !s || !!s.marks); if ($('.sc-key')) $('.sc-key').hidden = !topic?.marks; $('.sc-back').hidden = !s;
    for (const b of document.querySelectorAll('.cn-go')) { const on = b.closest('li').dataset.topic === name; b.setAttribute('aria-pressed', on); b.closest('li').classList.toggle('is-shown', on); }
    const to = { ...(topic ? topic.cam : home()), focus: topic && !topic.marks ? 1 : 0, sx: home().shift[0], sy: topic ? (topic.marks && narrow.matches ? -0.16 : 0) : home().shift[1] }, from = { ...g.cam, focus: g.focus, sx: g.shift[0], sy: g.shift[1] };
    to.az = from.az + ((((to.az - from.az) % 360) + 540) % 360) - 180; flight = { from, to, t: 0 }; if (quiet) step(9);
    redraw();
  }
  function step(dt) {
    if (!flight) return; flight.t = Math.min(1, flight.t + dt / 1.5); const e = ease(flight.t), v = (n) => flight.from[n] + (flight.to[n] - flight.from[n]) * e;
    for (const n of ['x', 'z', 'dist', 'az', 'el']) g.cam[n] = v(n);
    g.focus = v('focus'); g.shift = [v('sx'), v('sy')]; if (flight.t === 1) flight = null;
  }

  /* ── χάρακας ωρών: από τώρα ως το τέλος του παραθύρου της πρότασης, ποτέ πιο μακριά ── */
  const box = $('.sc-hours'), range = box?.querySelector('input'), play = box?.querySelector('button'); let hours = 0;
  function show(h) { const ms = now + h * H; g.setTime(ms); if (range) { range.value = h; const s = `${part(ms, { weekday: 'long' })} ${String(hourOf(ms)).padStart(2, '0')}:00`; box.querySelector('.sc-when').textContent = s; range.setAttribute('aria-valuetext', s); } redraw(); }
  function press(on) { playing = on; play.classList.toggle('is-on', on); play.setAttribute('aria-pressed', on); if (on && +range.value >= hours - 0.1) show(0); }
  if (field && box) {
    hours = Math.min((field.end - now) / H, field.hours - 1 - (now - field.from) / H);
    if (hours > 1) {
      range.max = hours; const stops = [], n = 96, days = box.querySelector('.sc-days'); let day = null;
      for (let i = 0; i <= n; i++) { const a = sky(now + (i / n) * hours * H, c.at[0], c.at[1]).sun.alt, d = clamp((a + 7) / 10); stops.push(`color-mix(in srgb,var(--night-bar),var(--day-bar) ${Math.round(d * 100)}%) ${((i / n) * 100).toFixed(1)}%`); }
      days.style.background = `linear-gradient(90deg,${stops.join()}) 0 100%/100% 10px no-repeat`;
      for (let h = 0; h < hours; h++) { const ms = now + h * H, d = part(ms, { weekday: 'long' }); if (d === day) continue; day = d; const e = document.createElement('span'), s = h ? h - (now % H) / H : 0; e.textContent = d; e.style.left = `${(Math.max(0, s) / hours) * 100}%`; days.append(e); }
      const fit = () => [...days.children].forEach((e, i, all) => { e.style.paddingLeft = e.offsetLeft < 12 ? `${20 - e.offsetLeft}px` : ''; const to = all[i + 1]?.offsetLeft ?? days.clientWidth; e.classList.toggle('is-off', e.offsetLeft + e.scrollWidth + 4 > to); });
      $('.sc-cap').hidden = true; box.hidden = false; fit(); addEventListener('resize', fit); range.addEventListener('input', () => { const h = +range.value; press(false); arrive(); show(h); }); play.addEventListener('click', () => { arrive(); press(!playing); });
    }
  }
  /* Η πρόταση λήγει όσο η σελίδα είναι ανοιχτή: φεύγουν μαζί της ο άνεμος, η βροχή και ο χάρακας. */
  setInterval(() => { if (field && Date.now() >= field.until && box && !box.hidden) { press(false); box.hidden = true; $('.sc-cap').hidden = false; }
    for (const li of document.querySelectorAll('.cn li[data-valid-until]')) if (Date.now() >= Date.parse(li.dataset.validUntil)) { li.querySelector('.cn-go')?.remove(); if (topic?.name === li.dataset.topic) go(null); }
  }, 6e4);

  /* ── χέρια ── */
  let drag = null; const turn = (az, el = 0) => { g.cam.az += az; g.cam.el = clamp(g.cam.el + el, 12, 78); redraw(); };
  cv.addEventListener('pointerdown', (e) => { drag = [e.clientX, e.clientY]; cv.setPointerCapture(e.pointerId); flight = null; });
  cv.addEventListener('pointermove', (e) => { if (!drag) return; turn((e.clientX - drag[0]) * 0.3, e.pointerType === 'mouse' ? (e.clientY - drag[1]) * 0.2 : 0); drag = [e.clientX, e.clientY]; });
  for (const n of ['pointerup', 'pointercancel']) cv.addEventListener(n, () => { drag = null; });
  const spin = (by) => { flight = { from: { ...g.cam, focus: g.focus, sx: g.shift[0], sy: g.shift[1] }, to: { ...g.cam, az: g.cam.az + by, focus: g.focus, sx: g.shift[0], sy: g.shift[1] }, t: 0 }; if (quiet) step(9); redraw(); };
  for (const b of root.querySelectorAll('[data-turn]')) b.addEventListener('click', () => spin(+b.dataset.turn));
  $('.sc-back').addEventListener('click', () => go(null));
  const pause = $('.sc-move'), tell = () => { pause.classList.toggle('is-on', !moving); pause.setAttribute('aria-pressed', !moving); }; pause.addEventListener('click', () => { moving = !moving; if (!moving && play) press(false); tell(); redraw(); }); tell();
  document.querySelectorAll('.cn li').forEach((li) => { const b = li.querySelector('.cn-go'); if (!b || !c.spots[li.dataset.topic]) return; b.hidden = false; b.addEventListener('click', () => go(topic?.name === li.dataset.topic ? null : li.dataset.topic)); });
  addEventListener('keydown', (e) => { if (e.key === 'Escape' && topic) go(null); });
  narrow.addEventListener('change', () => { topic ? redraw() : settle(); }); new ResizeObserver(redraw).observe(view);
  new IntersectionObserver(([e]) => { seen = e.isIntersecting; redraw(); }).observe(view);

  /* ── βρόχος: κοιμάται όταν δεν φαίνεται, και σε ακίνητη εικόνα σχεδιάζει μόνο όταν κάτι άλλαξε ── */
  function frame(t) {
    if (!cv.isConnected) return; requestAnimationFrame(frame); const dt = Math.min(0.05, (t - last) / 1000); last = t;
    const alive = moving || flight || sweep || playing || drag; if (!seen || document.hidden || !(alive || asked)) return; asked = false;
    if (sweep) { sweep.t = Math.min(1, sweep.t + dt / 2.6); g.setTime(sweep.from + (now - sweep.from) * ease(sweep.t)); if (sweep.t === 1) arrive(); }
    if (playing) { const h = +range.value + dt * 3; if (h >= hours) { press(false); show(hours); } else show(h); }
    step(dt); const w = lit(); g.weather = quiet || !moving ? w : g.weather + clamp(w - g.weather, -dt * 2, dt * 2); if (g.weather !== w) asked = true;
    g.draw(moving ? dt : 0); layout();
    if (alive && !sweep && slow.length < 50 && slow.push(t) === 50) { const each = (t - slow[4]) / 45; if (each > 26 && g.q.dpr > 1) { g.q.dpr = g.q.dpr > 1.5 ? 1.5 : 1; slow = []; } else if (each > 45) { moving = false; tell(); } }
  }
  cv.addEventListener('webglcontextlost', () => { cv.remove(); root.dataset.state = 'still'; if (box) box.hidden = true; $('.sc-cap').hidden = false; document.querySelectorAll('.cn-go').forEach((b) => b.remove()); });

  /* Πρώτο καλό καρέ, και μετά φεύγει η εικόνα. Η μία στιγμή της σελίδας: το φως τρέχει από το μεσημέρι ως την ώρα που κοιτάς. */
  const noon = now - (((hourOf(now) - 12 + 24) % 24) * H + (now % H)); if (!quiet && now - noon > H) sweep = { from: noon, t: 0 };
  g.setTime(sweep ? noon : now); g.draw(0); if (gl.getError()) { cv.remove(); return; }
  root.dataset.state = sweep ? 'dawn' : 'on'; if (!sweep) show(0); requestAnimationFrame((t) => { last = t; frame(t); });
}
if (root) start().catch((e) => { root.querySelector('.sc-canvas')?.remove(); root.dataset.state = 'still'; console.warn('σκηνή:', e); });
