/**
 * Ο ΚΟΛΠΟΣ ΣΕ ΤΡΕΙΣ ΔΙΑΣΤΑΣΕΙΣ (D-67). Σκέτο WebGL2, καμία βιβλιοθήκη. Ό,τι αφορά τη σελίδα ζει στο `page.js`· εδώ μόνο το σχέδιο.
 *
 * ΚΟΣΜΟΣ: μία μονάδα = 10 km. x ανατολή, z νότος, y πάνω. Το κάδρο κεντραρισμένο στο 0. Συντεταγμένη υφής (u, v): από δύση, από βορρά.
 * ΤΟ ΦΩΣ ΕΙΝΑΙ ΑΛΗΘΙΝΟ: θέση ήλιου και φεγγαριού από την ώρα (`sky`, ακρίβεια περίπου 0,3°), με σκιές από το ανάγλυφο.
 * ΣΧΕΔΙΟ, ΟΧΙ ΣΤΟΙΧΕΙΟ: οι ρυτίδες του νερού, ο αφρός στην ακτή, τα στρώματα στην τομή. Τα λόγια γι' αυτά τα γράφει η σελίδα.
 */
const RAD = Math.PI / 180;
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const unit = (a) => { const l = Math.hypot(...a) || 1; return a.map((x) => x / l); };
const mix = (a, b, t) => a.map((x, i) => x + (b[i] - x) * t);
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
const perspective = (fov, asp, n, f) => { const t = 1 / Math.tan(fov / 2); return [t / asp, 0, 0, 0, 0, t, 0, 0, 0, 0, (f + n) / (n - f), -1, 0, 0, (2 * f * n) / (n - f), 0]; };
const lookAt = (e, c) => {
  const z = unit(sub(e, c)), x = unit(cross([0, 1, 0], z)), y = cross(z, x);
  return [x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -dot(x, e), -dot(y, e), -dot(z, e), 1];
};
const times = (a, b) => { const o = new Array(16).fill(0); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) for (let k = 0; k < 4; k++) o[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k]; return o; };

/** Από πού φαίνεται ολόκληρος ο κόλπος, σε πλατιά και σε στενή οθόνη. Με τις ίδιες τιμές φωτογραφίζεται και η ακίνητη εικόνα (`tools/scene/poster.mjs`). */
export const OVERVIEW = {
  wide: { x: 0, z: 0, dist: 12.6, az: 191, el: 28, shift: [0.1, -0.06] },
  tall: { x: 0, z: 0, dist: 13.6, az: 188, el: 33, shift: [0, -0.02] },
};

/** Ήλιος και φεγγάρι: ύψος και αζιμούθιο σε μοίρες, και πόσο φωτισμένο είναι το φεγγάρι (0–1). */
export function sky(ms, lat, lon) {
  const d = (ms - 946728000000) / 864e5, s = (x) => Math.sin(x * RAD), c = (x) => Math.cos(x * RAD);
  const eps = 23.439 - 4e-7 * d, sidereal = (18.697374558 + 24.06570982441908 * d) * 15;
  const at = (lam, beta) => {
    const ra = Math.atan2(s(lam) * c(eps) - Math.tan(beta * RAD) * s(eps), c(lam));
    const dec = Math.asin(s(beta) * c(eps) + c(beta) * s(eps) * s(lam)), H = (sidereal + lon) * RAD - ra;
    const alt = Math.asin(s(lat) * Math.sin(dec) + c(lat) * Math.cos(dec) * Math.cos(H));
    const az = Math.atan2(-Math.sin(H), Math.tan(dec) * c(lat) - s(lat) * Math.cos(H));
    return { alt: alt / RAD, az: (az / RAD + 360) % 360 };
  };
  const g = 357.528 + 0.9856003 * d, sun = 280.46 + 0.9856474 * d + 1.915 * s(g) + 0.02 * s(2 * g);
  const moon = 218.316 + 13.176396 * d + 6.289 * s(134.963 + 13.064993 * d);
  return { sun: at(sun, 0), moon: { ...at(moon, 5.128 * s(93.272 + 13.22935 * d)), lit: (1 - Math.cos((moon - sun) * RAD)) / 2 } };
}
const toward = ({ alt, az }) => [Math.sin(az * RAD) * Math.cos(alt * RAD), Math.sin(alt * RAD), -Math.cos(az * RAD) * Math.cos(alt * RAD)];

/* Χρώματα ανά ύψος του ήλιου: ουρανός ψηλά, ορίζοντας, διάχυτο φως. */
const LIGHT = [
  [-14, [0.010, 0.018, 0.055], [0.035, 0.062, 0.135], [0.034, 0.050, 0.104]],
  [-7, [0.022, 0.040, 0.125], [0.18, 0.14, 0.24], [0.064, 0.080, 0.158]],
  [-1.5, [0.055, 0.085, 0.26], [0.98, 0.36, 0.22], [0.15, 0.15, 0.24]],
  [5, [0.10, 0.22, 0.50], [1.05, 0.66, 0.42], [0.24, 0.28, 0.40]],
  [16, [0.07, 0.24, 0.58], [0.46, 0.70, 0.88], [0.30, 0.39, 0.54]],
  [90, [0.05, 0.22, 0.60], [0.48, 0.74, 0.92], [0.34, 0.44, 0.60]],
];

const HEAD = `#version 300 es
precision highp float; precision highp int; precision highp sampler2D;
uniform sampler2D uH, uMask, uSkin, uLight; uniform mat4 uVP; uniform vec2 uSize; uniform vec3 uEx, uEye, uL, uLc, uAmb, uSkyT, uSkyH;
uniform float uTime, uNight, uFocus, uSeaOnly; uniform vec4 uRect;
const vec3 MARK=vec3(1.,.62,.28);
vec2 mid(vec2 uv, vec2 n){ return uv*(1.-1./n)+.5/n; }
float hgt(vec2 uv){ return textureLod(uH, mid(uv, vec2(textureSize(uH,0))), 0.).r; }
float yOf(float h){ return (h>0. ? h*uEx.x : h*uEx.y)*uEx.z; }
vec3 world(vec2 uv){ return vec3((uv.x-.5)*uSize.x, yOf(hgt(uv)), (uv.y-.5)*uSize.y); }
vec3 tone(vec3 c){ c=max(c,0.); c=(c*(2.51*c+.03))/(c*(2.43*c+.59)+.14); return pow(clamp(c,0.,1.), vec3(1./2.2)); }
float hash(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
float noise(vec2 p){ vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f); return mix(mix(hash(i),hash(i+vec2(1,0)),f.x), mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x), f.y); }
vec3 haze(vec3 c, vec3 p){ float d=length(p-uEye); return mix(c, uSkyH*.92, clamp(1.-exp(-max(d-12.,0.)*.032),0.,.42)*(1.-uNight*.55)); }
float only(vec2 uv){ return mix(1., texture(uMask,uv).b, uSeaOnly); }
float inside(vec2 uv){ vec2 a=step(uRect.xy,uv)*step(uv,uRect.zw); return a.x*a.y*only(uv); }
float edge(vec2 uv){ vec2 w=vec2(.0011)*(1.+length(uEye)*.05), d=min(abs(uv-uRect.xy),abs(uv-uRect.zw)), k=step(uRect.xy-w,uv)*step(uv,uRect.zw+w); return k.x*k.y*(1.-smoothstep(0.,1.,min(d.x/w.x,d.y/w.y)))*only(uv); }
float dim(){ return mix(.72,.52,uNight); }
vec3 focus(vec3 c, vec2 uv){ return c*mix(1., dim(), uFocus*(1.-inside(uv)))+uFocus*edge(uv)*MARK*1.6; }
`;
const FULL = '#version 300 es\nout vec2 vUV; void main(){ vec2 q=vec2((gl_VertexID<<1)&2, gl_VertexID&2); vUV=q; gl_Position=vec4(q*2.-1.,.99999,1.); }';

const SHADERS = {
  /* Στεριά και βυθός μαζί: μία επιφάνεια, με τη δορυφορική εικόνα πάνω στη στεριά. */
  terrain: [`${HEAD}uniform ivec2 uN; out vec2 vUV; out vec3 vP;
void main(){ vUV=vec2(float(gl_VertexID%uN.x)/float(uN.x-1), float(gl_VertexID/uN.x)/float(uN.y-1)); vP=world(vUV); gl_Position=uVP*vec4(vP,1.); }`,
  `${HEAD}in vec2 vUV; in vec3 vP; out vec4 o;
void main(){ vec4 m=texture(uMask,vUV); float h=hgt(vUV); vec2 li=texture(uLight,vUV).rg; float ao=mix(.45,1.,m.g); vec3 a;
  if(h<0.){ float d=-h; a=mix(vec3(.38,.53,.46), vec3(.12,.29,.31), smoothstep(0.,14.,d)); a=mix(a, vec3(.05,.14,.20), smoothstep(14.,45.,d)); }
  else { a=texture(uSkin,vUV).rgb; a=mix(vec3(dot(a,vec3(.3,.6,.1))),a,1.1); a=pow(max(a,0.),vec3(1.12))*2.35; float l=dot(a,vec3(.3,.6,.1)); a*=mix(1., .62/max(l,.001), smoothstep(.55,1.3,l)); }
  vec3 c=a*(uAmb*ao+uLc*li.r);
  if(h>=0.){ float near=textureLod(uMask,vUV,3.).r, far=textureLod(uMask,vUV,5.).r, spark=.55+.9*hash(floor(vUV*900.)); c+=uNight*(vec3(1.,.62,.26)*pow(m.r,1.4)*spark*1.5+vec3(1.,.5,.18)*(near*.32+far*.16)); }
  o=vec4(tone(haze(focus(c,vUV),vP)),1.); }`],
  /* Επιφάνεια της θάλασσας. Το χρώμα δείχνει βάθος και σταματά στα 45 m· οι ρυτίδες είναι σχέδιο, ίδιες κάθε ημέρα: ΔΕΝ δείχνουν κύμα (D-44). */
  water: [`${HEAD}out vec2 vUV; out vec3 vP; void main(){ vUV=vec2(gl_VertexID&1, gl_VertexID>>1); vP=vec3((vUV.x-.5)*uSize.x,0.,(vUV.y-.5)*uSize.y); gl_Position=uVP*vec4(vP,1.); gl_Position.z-=.0004*gl_Position.w; }`,
  `${HEAD}in vec2 vUV; in vec3 vP; out vec4 o;
/*paint*/
vec2 ripple(vec2 p){ vec2 g=vec2(0.), t=uTime*vec2(.35,.22); float a=.5; const float e=.06; for(int i=0;i<4;i++){ float n=noise(p+t); g+=a*vec2(noise(p+vec2(e,0.)+t)-n, noise(p+vec2(0.,e)+t)-n)/e; p=p*2.03+vec2(17.3,9.1)-uTime*.11; a*=.5; } return g; }
void main(){ float h=hgt(vUV); if(h>=0.) discard; float d=-h, far=length(uEye-vP); vec3 v=normalize(uEye-vP);
  vec2 r=ripple(vP.xz*9.)*mix(.13,.045,smoothstep(6.,22.,far)); vec3 n=normalize(vec3(-r.x,1.,-r.y)); float F=.02+.98*pow(1.-max(dot(n,v),0.),5.);
  vec3 deep=mix(vec3(.020,.115,.135), vec3(.006,.045,.085), smoothstep(6.,45.,d)); deep=mix(deep, texture(uSkin,vUV).rgb*1.1, .22);
  float li=texture(uLight,vUV).g, a=1.-exp(-d*.052/max(v.y,.35)); vec3 R=reflect(-v,n); float sp=max(dot(R,uL),0.);
  vec3 c=deep*(uAmb*1.25+uLc*1.1*li)*a + mix(uSkyH,uSkyT,pow(clamp(R.y,0.,1.),.55))*F + uLc*(pow(sp,420.)*9.+pow(sp,60.)*.35)*li;
  float al=clamp(a+F,0.,1.), foam=smoothstep(.8,.5,textureLod(uMask,vUV,1.5).b)*smoothstep(.3,.7,noise(vP.xz*42.+uTime*.35)); c+=foam*(uAmb+uLc*li)*.3; al=max(al,foam*.45);
  c+=uNight*vec3(1.,.55,.2)*(textureLod(uMask,vUV,4.).r*.55+textureLod(uMask,vUV,6.).r*.22)*(.7+r.x*2.);
  o=paint(vec4(tone(haze(focus(c,vUV),vP)), mix(.35,1.,max(al,uFocus*edge(vUV)))), n); }`],
  /* Οι τέσσερις πλευρές της τομής: χώμα, και μπροστά του το νερό ως τον βυθό. */
  side: [`${HEAD}uniform ivec2 uN; uniform float uBase; uniform int uWater; out vec3 vP; out float vTop; flat out vec3 vNr;
void main(){ int e=gl_VertexID/(uN.x*2), i=(gl_VertexID%(uN.x*2))/2, low=gl_VertexID&1; float t=float(i)/float(uN.x-1); vec2 uv;
  if(e==0){ uv=vec2(t,1.); vNr=vec3(0,0,1); } else if(e==1){ uv=vec2(1.,1.-t); vNr=vec3(1,0,0); } else if(e==2){ uv=vec2(1.-t,0.); vNr=vec3(0,0,-1); } else { uv=vec2(0.,t); vNr=vec3(-1,0,0); }
  vP=world(uv); vTop=uWater==1 ? min(vP.y,0.) : vP.y; vP.y = low==1 ? (uWater==1 ? vTop : uBase) : (uWater==1 ? 0. : vP.y); gl_Position=uVP*vec4(vP,1.); }`,
  `${HEAD}uniform int uWater; in vec3 vP; in float vTop; flat in vec3 vNr; out vec4 o;
void main(){ float l=max(dot(vNr,uL),0.)*.8; vec3 c;
  if(uWater==1){ if(vTop>=-.0001) discard; c=mix(vec3(.10,.34,.36),vec3(.012,.07,.12),pow(clamp(-vP.y/.34,0.,1.),.6))*(uAmb*1.3+uLc*(.35+l)); c+=smoothstep(.012,.0,-vP.y)*(uAmb+uLc)*.35; o=vec4(tone(haze(c*mix(1.,dim(),uFocus),vP)),.94); return; }
  float s=vTop-vP.y, x=vP.x+vP.z; vec3 e=mix(vec3(.060,.045,.040),vec3(.150,.105,.075),noise(vec2(x*1.1, vP.y*22.+noise(vec2(x*.8,3.))*2.2))); e=mix(e,vec3(.030,.026,.030),smoothstep(.0,.8,s)); e+=smoothstep(.022,.0,s)*vec3(.10,.09,.05);
  o=vec4(tone(haze(e*(uAmb*1.15+uLc*(.16+l))*mix(1.,dim(),uFocus),vP)),1.); }`],
  /* Φως και σκιά κάθε σημείου, σε δική τους εικόνα: ξαναβγαίνει μόνο όταν αλλάξει η ώρα. */
  light: [FULL, `${HEAD}in vec2 vUV; out vec4 o;
void main(){ vec2 e=1./vec2(textureSize(uH,0)); vec3 p=world(vUV); float x1=yOf(hgt(vUV+vec2(e.x,0.))), x0=yOf(hgt(vUV-vec2(e.x,0.))), z1=yOf(hgt(vUV+vec2(0.,e.y))), z0=yOf(hgt(vUV-vec2(0.,e.y)));
  vec3 N=normalize(vec3(-(x1-x0)/(2.*e.x*uSize.x), 1., -(z1-z0)/(2.*e.y*uSize.y))); float sh=1., y=max(p.y,0.), t=.02; vec2 du=uL.xz/uSize;
  for(int i=0;i<44;i++){ vec2 q=vUV+du*t; if(q.x<0.||q.y<0.||q.x>1.||q.y>1.) break; float gap=(y+.004+uL.y*t)-max(yOf(hgt(q)),0.); sh=min(sh, clamp(.5+gap*26./(1.+t*9.),0.,1.)); if(sh<=0.) break; t=t*1.13+.006; }
  o=vec4(max(dot(N,uL),0.)*sh, sh, 0., 1.); }`],
  back: [FULL, `${HEAD}in vec2 vUV; uniform vec3 uGround; out vec4 o; void main(){ vec3 c=mix(uSkyH,uSkyT,smoothstep(.45,1.05,vUV.y)); c=mix(uGround,c,smoothstep(-.05,.55,vUV.y)); o=vec4(tone(c)+(hash(gl_FragCoord.xy)-.5)/255.,1.); }`],
  shadow: [`${HEAD}uniform float uBase; out vec2 q; void main(){ q=vec2(gl_VertexID&1, gl_VertexID>>1)*2.-1.; gl_Position=uVP*vec4(q.x*uSize.x*.78, uBase-.55, q.y*uSize.y*.78, 1.); }`,
  `${HEAD}in vec2 q; out vec4 o; void main(){ vec2 d=max(abs(q)*1.56-.82,0.); o=vec4(0.,.01,.03, exp(-dot(d,d)*9.)*.42); }`],
  /* Γραμμές ανέμου και βροχής: ένα τετράπλευρο για κάθε κομμάτι, με πλάτος σε pixels. */
  line: [`${HEAD}layout(location=0) in vec3 a; layout(location=1) in vec3 b; layout(location=2) in vec3 k; uniform vec2 uPx; out float vA; out float vS;
void main(){ float s=float(gl_VertexID&1)*2.-1.; bool e=gl_VertexID>1; vec4 A=uVP*vec4(a,1.), B=uVP*vec4(b,1.); vec2 d=(B.xy/B.w-A.xy/A.w)*uPx, n=length(d)>1e-4 ? normalize(vec2(-d.y,d.x)) : vec2(0.); vec4 P=e?B:A; P.xy+=n*s*k.z/uPx*P.w; vA=e?k.y:k.x; vS=s; gl_Position=P; }`,
  `${HEAD}in float vA; in float vS; out vec4 o; void main(){ o=vec4(1.,1.,1.,vA*.85*(1.-vS*vS*.7)); }`],
  /* Κουρτίνα φωτός γύρω από το σημείο ή το κελί όπου ισχύει μια πρόταση. */
  wall: [`${HEAD}uniform float uTop; out float vY; void main(){ int k=gl_VertexID/6, q=gl_VertexID%6; vec2 c[4]=vec2[4](uRect.xy,vec2(uRect.z,uRect.y),uRect.zw,vec2(uRect.x,uRect.w)); bool r=(q==1||q==2||q==4), up=(q==2||q==4||q==5); vec3 p=world(r?c[(k+1)%4]:c[k]); p.y=max(p.y,0.)+(up?uTop:0.); vY=up?1.:0.; gl_Position=uVP*vec4(p,1.); }`,
  `${HEAD}in float vY; out vec4 o; void main(){ o=vec4(1.,.66,.32, .5*uFocus*pow(1.-vY,1.8)); }`],
};

export class Gulf {
  /**
   * @param d { box, km: [x, y], land_x, sea_x, relief: Float32Array, w, h, mask, skin, field? }
   *   field: { nx, ny, hours, from (ms), u, v, rain, cloud } με Float32Array σε m/s, mm, 0–1.
   * @param q { grid, light, dpr, wind, rain } — πόσο λεπτό είναι το σχέδιο.
   * @param paint GLSL: τι χρώμα παίρνει το νερό όταν δείχνει στοιχείο (`film.js`). Χωρίς αυτό μένει το σχέδιο.
   */
  constructor(gl, d, q, paint = 'vec4 paint(vec4 o, vec3 n){ return o; }') {
    this.gl = gl; this.cv = gl.canvas; this.d = d; this.q = q;
    this.size = [d.km[0] / 10, d.km[1] / 10]; this.ex = [d.land_x / 1e4, d.sea_x / 1e4];
    this.cam = { ...OVERVIEW.wide }; this.shift = OVERVIEW.wide.shift; this.focus = 0; this.rect = [0, 0, 0, 0]; this.curtain = 0.6; this.seaOnly = false; this.weather = 0; this.clock = 0;
    this.P = Object.fromEntries(Object.entries(SHADERS).map(([k, [v, f]]) => [k, this.#program(v, f.replace('/*paint*/', paint), k)]));
    const n = q.grid, m = Math.round(n * this.size[1] / this.size[0]), ix = new Uint32Array((n - 1) * (m - 1) * 6); this.N = [n, m];
    for (let j = 0, t = 0; j < m - 1; j++) for (let i = 0; i < n - 1; i++) { const a = j * n + i; ix.set([a, a + n, a + 1, a + 1, a + n, a + n + 1], t); t += 6; }
    this.empty = gl.createVertexArray(); this.mesh = gl.createVertexArray(); this.count = ix.length;
    gl.bindVertexArray(this.mesh); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, ix, gl.STATIC_DRAW); gl.bindVertexArray(null);
    this.tex = { uH: this.#raw(gl.R16F, d.w, d.h, gl.RED, gl.FLOAT, d.relief), uMask: this.#image(d.mask, gl.RGBA8), uSkin: this.#image(d.skin, gl.SRGB8_ALPHA8), uLight: this.#raw(gl.RGBA8, q.light, q.light, gl.RGBA, gl.UNSIGNED_BYTE, null) };
    this.fb = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, this.fb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, this.tex.uLight, 0); gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    this.lines = gl.createVertexArray(); this.buf = gl.createBuffer(); gl.bindVertexArray(this.lines); gl.bindBuffer(gl.ARRAY_BUFFER, this.buf);
    for (let i = 0; i < 3; i++) { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, 3, gl.FLOAT, false, 36, i * 12); gl.vertexAttribDivisor(i, 1); }
    gl.bindVertexArray(null);
    this.threads = Array.from({ length: q.wind }, () => this.#seed({})); this.drops = Array.from({ length: q.rain }, () => [Math.random(), Math.random(), Math.random(), Math.random()]);
    this.setTime(Date.now());
  }
  #program(v, f, name) {
    const gl = this.gl, p = gl.createProgram();
    for (const [type, src] of [[gl.VERTEX_SHADER, v], [gl.FRAGMENT_SHADER, f]]) { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); gl.attachShader(p, s); }
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(`${name}: ${gl.getProgramInfoLog(p) || gl.getAttachedShaders(p).map((s) => gl.getShaderInfoLog(s)).join(' ')}`);
    const u = {}; for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) { const { name: k } = gl.getActiveUniform(p, i); u[k] = gl.getUniformLocation(p, k); }
    return { p, u };
  }
  #wrap(min) { const gl = this.gl; for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, min], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v); }
  #raw(fmt, w, h, f, t, data) { const gl = this.gl, x = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, x); gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1); gl.texImage2D(gl.TEXTURE_2D, 0, fmt, w, h, 0, f, t, data); this.#wrap(gl.LINEAR); return x; }
  #image(im, fmt) {
    const gl = this.gl, x = gl.createTexture(), a = gl.getExtension('EXT_texture_filter_anisotropic'); gl.bindTexture(gl.TEXTURE_2D, x);
    gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE); gl.texImage2D(gl.TEXTURE_2D, 0, fmt, gl.RGBA, gl.UNSIGNED_BYTE, im); gl.generateMipmap(gl.TEXTURE_2D); this.#wrap(gl.LINEAR_MIPMAP_LINEAR);
    if (a) gl.texParameterf(gl.TEXTURE_2D, a.TEXTURE_MAX_ANISOTROPY_EXT, 8); return x;
  }

  uv(lon, lat) { const b = this.d.box; return [(lon - b.west) / (b.east - b.west), (b.north - lat) / (b.north - b.south)]; }
  heightAt(u, v) {
    const { w, h, relief: z } = this.d, x = clamp(u, 0, 0.9999) * (w - 1), y = clamp(v, 0, 0.9999) * (h - 1), i = x | 0, j = y | 0, a = x - i, b = y - j, k = j * w + i;
    return (z[k] * (1 - a) + z[k + 1] * a) * (1 - b) + (z[k + w] * (1 - a) + z[k + w + 1] * a) * b;
  }
  /** Θέση στον κόσμο, `up` μονάδες πάνω από το έδαφος ή την επιφάνεια της θάλασσας. */
  place(u, v, up = 0) { return [(u - 0.5) * this.size[0], Math.max(0, this.heightAt(u, v)) * this.ex[0] + up, (v - 0.5) * this.size[1]]; }
  /** Κόσμος → CSS pixels του καμβά, και απόσταση από το μάτι. */
  project(p) {
    const m = this.VP, w = m[3] * p[0] + m[7] * p[1] + m[11] * p[2] + m[15];
    return [((m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12]) / w * 0.5 + 0.5) * this.css[0], (0.5 - (m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13]) / w * 0.5) * this.css[1], w];
  }

  /** Από πού φαίνεται ένα σημείο ή μια περιοχή, και πού δένει η ετικέτα. Ίδιο για τη ζωντανή σκηνή και για τις ακίνητες εικόνες των σελίδων. */
  aim({ rect: [w, s, e, n], sea, marks }, near = 1) {
    const a = this.uv(w, n), b = this.uv(e, s), at = this.place((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), wide = Math.max((b[0] - a[0]) * this.size[0], (b[1] - a[1]) * this.size[1]);
    return { rect: [...a, ...b], pin: [at[0], at[1] + (marks || sea ? 0.1 : 0.6), at[2]], cam: { x: at[0], z: at[2], dist: (4.1 + wide * 1.02) * near, az: 196, el: 33 } };
  }

  setTime(ms) {
    const c = this.d.box, f = this.d.field, n = f && f.nx * f.ny; this.ms = ms; this.sky = sky(ms, (c.south + c.north) / 2, (c.west + c.east) / 2); let cover = 0;
    if (f) {
      const x = clamp((ms - f.from) / 36e5, 0, f.hours - 1.001), i = x | 0, a = x - i; this.now ??= { u: new Float32Array(n), v: new Float32Array(n), rain: new Float32Array(n) };
      for (const k of ['u', 'v', 'rain']) for (let p = 0; p < n; p++) this.now[k][p] = f[k][i * n + p] * (1 - a) + f[k][(i + 1) * n + p] * a;
      for (let p = 0; p < n; p++) cover += (f.cloud[i * n + p] * (1 - a) + f.cloud[(i + 1) * n + p] * a) / n;
    }
    this.#palette(cover * 0.8); this.dirty = true;
  }
  #palette(cloud) {
    const a = this.sky.sun.alt, moon = this.sky.moon, byDay = a > -3; let i = 0; while (i < LIGHT.length - 2 && a > LIGHT[i + 1][0]) i++;
    const t = clamp((a - LIGHT[i][0]) / (LIGHT[i + 1][0] - LIGHT[i][0]));
    const grey = (c, k) => mix(c, Array(3).fill((c[0] * 0.3 + c[1] * 0.55 + c[2] * 0.15) * k), cloud * 0.45);
    [this.skyT, this.skyH, this.amb] = [1.25, 0.95, 1.05].map((k, c) => grey(mix(LIGHT[i][c + 1], LIGHT[i + 1][c + 1], t), k));
    this.L = unit(toward(byDay ? this.sky.sun : { ...moon, alt: Math.max(moon.alt, 12) })); this.L[1] = Math.max(this.L[1], 0.05); this.L = unit(this.L);
    const sun = 3.1 * smooth(-3, 9, a) * (1 - 0.55 * cloud), glow = 0.4 * smooth(-3, -9, a) * (0.25 + 0.75 * moon.lit) * smooth(-4, 10, moon.alt) * (1 - 0.55 * cloud);
    this.Lc = byDay ? mix([1, 0.46, 0.20], [1, 0.95, 0.86], smooth(0, 22, a)).map((x) => x * sun) : [0.62, 0.76, 1].map((x) => x * glow);
    this.night = smooth(1, -7, a); this.ground = mix(this.skyH, [0.02, 0.03, 0.05], 0.25 + 0.35 * (1 - smooth(-6, 10, a)));
  }

  #seed(p) { p.u = Math.random(); p.v = Math.random(); p.life = 3 + Math.random() * 4; p.age = Math.random() * p.life; p.y = 0.03 + 0.42 * Math.random() ** 2; return p; }
  #air(u, v) {
    const f = this.d.field, x = clamp(u) * (f.nx - 1.001), y = clamp(v) * (f.ny - 1.001), i = x | 0, j = y | 0, a = x - i, b = y - j, k = j * f.nx + i;
    const g = (z) => (z[k] * (1 - a) + z[k + 1] * a) * (1 - b) + (z[k + f.nx] * (1 - a) + z[k + f.nx + 1] * a) * b;
    return [g(this.now.u), g(this.now.v), g(this.now.rain)];
  }
  #resize() {
    const r = this.cv.getBoundingClientRect(), k = Math.min(globalThis.devicePixelRatio || 1, this.q.dpr), w = Math.round(r.width * k), h = Math.round(r.height * k);
    if (this.cv.width !== w || this.cv.height !== h) { this.cv.width = w; this.cv.height = h; } this.css = [r.width, r.height];
  }
  #use(name) {
    const gl = this.gl, { p, u } = this.P[name], set = (k, how, ...a) => { if (u[k] !== undefined) gl[how](u[k], ...a); }; gl.useProgram(p);
    Object.entries(this.tex).forEach(([k, t], i) => { if (u[k] === undefined) return; gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, t); gl.uniform1i(u[k], i); });
    set('uVP', 'uniformMatrix4fv', false, this.VP); set('uSize', 'uniform2f', ...this.size); set('uEx', 'uniform3f', ...this.ex, 1); set('uPx', 'uniform2f', this.cv.width / 2, this.cv.height / 2); set('uN', 'uniform2i', ...this.N);
    for (const [k, v] of [['uEye', this.eye], ['uL', this.L], ['uLc', this.Lc], ['uAmb', this.amb], ['uSkyT', this.skyT], ['uSkyH', this.skyH], ['uGround', this.ground]]) set(k, 'uniform3fv', v);
    for (const [k, v] of [['uTime', this.clock], ['uNight', this.night], ['uFocus', this.focus], ['uSeaOnly', +this.seaOnly], ['uBase', -0.62], ['uTop', this.curtain]]) set(k, 'uniform1f', v);
    set('uRect', 'uniform4fv', this.rect); return set;
  }
  /** Ένα καρέ. `dt` σε δευτερόλεπτα· 0 = ακίνητη εικόνα (παύση, «λιγότερη κίνηση»). */
  draw(dt) {
    const gl = this.gl, { x, z, dist, az, el } = this.cam, c = Math.cos(el * RAD), T = gl.TRIANGLE_STRIP; this.#resize(); this.clock += dt;
    const asp = this.cv.width / Math.max(1, this.cv.height), fov = 30 * RAD * (asp < 1.6 ? (1.6 / asp) ** 0.55 : 1);
    this.eye = [x + Math.sin(az * RAD) * c * dist, Math.sin(el * RAD) * dist, z - Math.cos(az * RAD) * c * dist]; this.VP = times(perspective(fov, asp, 0.5, 80), lookAt(this.eye, [x, 0, z]));
    for (let k = 0; k < 4; k++) { this.VP[k * 4] += (this.shift[0] / asp) * this.VP[k * 4 + 3]; this.VP[k * 4 + 1] += this.shift[1] * this.VP[k * 4 + 3]; }
    gl.disable(gl.DEPTH_TEST); gl.disable(gl.BLEND); gl.bindVertexArray(this.empty);
    if (this.dirty) { gl.bindFramebuffer(gl.FRAMEBUFFER, this.fb); gl.viewport(0, 0, this.q.light, this.q.light); const light = this.tex.uLight; delete this.tex.uLight; this.#use('light'); this.tex.uLight = light; gl.drawArrays(gl.TRIANGLES, 0, 3); gl.bindFramebuffer(gl.FRAMEBUFFER, null); this.dirty = false; }
    gl.viewport(0, 0, this.cv.width, this.cv.height); gl.clear(gl.DEPTH_BUFFER_BIT); this.#use('back'); gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.enable(gl.BLEND); gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE); this.#use('shadow'); gl.drawArrays(T, 0, 4); gl.enable(gl.DEPTH_TEST); gl.disable(gl.BLEND);
    gl.bindVertexArray(this.mesh); this.#use('terrain'); gl.drawElements(gl.TRIANGLES, this.count, gl.UNSIGNED_INT, 0); gl.bindVertexArray(this.empty);
    const set = this.#use('side'); for (const water of [0, 1]) { set('uWater', 'uniform1i', water); if (water) gl.enable(gl.BLEND); for (let e = 0; e < 4; e++) gl.drawArrays(T, e * this.N[0] * 2, this.N[0] * 2); }
    gl.depthMask(false); this.#use('water'); gl.drawArrays(T, 0, 4);
    if (this.focus > 0.01 && !this.seaOnly && this.curtain) { this.#use('wall'); gl.drawArrays(gl.TRIANGLES, 0, 24); }
    if (this.now && this.weather > 0.01) this.#weatherLines(dt);
    gl.depthMask(true); gl.disable(gl.BLEND); gl.bindVertexArray(null);
  }
  /** Άνεμος: νήματα που ακολουθούν το πεδίο, σε διάφορα ύψη. Πιο μακριά και πιο φωτεινά όσο πιο δυνατός. Βροχή: σταγόνες όπου το μοντέλο δίνει βροχή, τόσο πυκνές όσο πέφτει. */
  #weatherLines(dt) {
    const gl = this.gl, SEG = 14, GO = 0.0085, BACK = GO * 0.125, px = this.cv.width / this.css[0], out = this.out ??= new Float32Array((this.threads.length * SEG + this.drops.length) * 9); let n = 0;
    for (const p of this.threads) {
      p.age += dt; if (p.age > p.life || p.u < 0 || p.v < 0 || p.u > 1 || p.v > 1) { this.#seed(p); p.age = 0; }
      let [a, b] = this.#air(p.u, p.v); p.u += a * GO * dt; p.v -= b * GO * dt; const force = Math.hypot(a, b), al = this.weather * smooth(0, 0.7, p.age) * smooth(p.life, p.life - 0.9, p.age) * clamp(force / 9) * 0.72;
      if (al < 0.02) continue; const bell = (x) => Math.max(0, Math.sin(Math.PI * Math.min(1, x + 0.05))) ** 1.3 * al; let u = p.u, v = p.v, P = this.place(u, v, p.y);
      for (let i = 0; i < SEG; i++) { [a, b] = this.#air(u, v); u -= a * BACK; v += b * BACK; const Q = this.place(u, v, p.y); out.set([P[0], P[1], P[2], Q[0], Q[1], Q[2], bell(i / SEG), bell((i + 1) / SEG), px * (0.4 + force * 0.045)], n); n += 9; P = Q; }
    }
    for (const [u, v, s, k] of this.drops) {
      const [a, b, mm] = this.#air(u, v); if (mm < 0.1 || k > clamp(0.1 + mm / 2.4)) continue; const g = this.place(u, v), y = 1.15 * (1 - ((this.clock * (0.9 + s * 0.5) + s * 7) % 1)); if (y < g[1]) continue;
      out.set([g[0], y, g[2], g[0] - a * 0.0022, y + 0.13, g[2] + b * 0.0022, 0.5 * this.weather, 0, px * 0.45], n); n += 9;
    }
    gl.bindVertexArray(this.lines); gl.bindBuffer(gl.ARRAY_BUFFER, this.buf); gl.bufferData(gl.ARRAY_BUFFER, out.subarray(0, n), gl.DYNAMIC_DRAW); this.#use('line'); gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, n / 9);
  }
}
