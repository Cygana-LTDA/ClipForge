/** Anteater cut in wood: a black mass opened with a gouge, printed eight times a second with worn ink. */
import { C, TAU, blinks, canvas, clipTo, ease, fill, joint, lerp, line, noise, oval, poly, within, type Ctx, type Pair } from './canvas.ts';
import { look, type Pose } from './look.ts';

const T = '#15110F', PA = '#F1E8D3';
const poses = {
  worried: { px: 104, py: 352, tr: 0.02, hr: 0.08, rabo: 0, mx: 172, my: 308, ma: -0.5, ex: 158, ey: 326 },
  talking:       { px: 104, py: 350, tr: 0, hr: -0.22, rabo: 0.7, mx: 214, my: 266, ma: -0.35, ex: 158, ey: 322 },
  listening:     { px: 104, py: 352, tr: 0.05, hr: -0.05, rabo: 0.35, mx: 166, my: 318, ma: 0.5, ex: 156, ey: 330 },
  relieved:   { px: 104, py: 350, tr: -0.02, hr: -0.26, rabo: 0.5, mx: 150, my: 312, ma: -2.4, ex: 158, ey: 328 },
};
type P = Pose<keyof (typeof poses)['talking']>;

/** A cut of the gouge: thin, wide, thin again. */
function cut(c: Ctx, x: number, y: number, a: number, l: number, w: number, k = PA) { const X = Math.cos(a), Y = Math.sin(a); c.fillStyle = k; c.beginPath(); c.moveTo(x, y); c.quadraticCurveTo(x + X * l * 0.35 - Y * w, y + Y * l * 0.35 + X * w, x + X * l, y + Y * l); c.quadraticCurveTo(x + X * l * 0.4 + Y * w * 0.7, y + Y * l * 0.4 - X * w * 0.7, x, y); c.fill(); }
function cutField(c: Ctx, forma: Path2D, x0: number, y0: number, x1: number, y1: number, dx: number, dy: number, ang: number, l: number, w: number, s: number) { clipTo(c, forma, () => { let j = 0; for (let y = y0; y < y1; y += dy, j++) for (let x = x0 + (j % 2) * dx / 2; x < x1; x += dx) { const n = Math.floor(x * 7 + y * 13) + s; cut(c, x + noise(n) * 3, y + noise(n + 1) * 3, ang + (noise(n + 2) - 0.5) * 0.25, l * (0.7 + noise(n + 3) * 0.6), w * (0.7 + noise(n + 4) * 0.6)); } }); }
const block = (c: Ctx, d: string | Path2D) => { line(c, d, PA, 5); fill(c, d, T); };
/** A flag: a bent spine with barbs. */
function tail(c: Ctx, p: P, q: number) {
  const a = [p.px - 18, p.py + 4], g = p.rabo, w = Math.sin(q * 1.3) * 5, b = [a[0] - 40, a[1] + 30 - g * 44], d = [a[0] - 50, a[1] - 60 - g * 50 + w], e = [Math.max(40, a[0] - 24 - g * 8 + w), a[1] - 150 - g * 34];
  const at = (k: number) => { const u = 1 - k; return [0, 1].map(i => u * u * u * a[i] + 3 * u * u * k * b[i] + 3 * u * k * k * d[i] + k * k * k * e[i]); };
  const L: Pair[] = [], R: Pair[] = [], n = 15; for (let i = 0; i <= n; i++) { const k = i / n, [x, y] = at(k), [x2, y2] = at(Math.min(1, k + 0.02)), [x1, y1] = at(Math.max(0, k - 0.02)), m = Math.atan2(y2 - y1, x2 - x1), r = 9 + 25 * Math.sin(Math.min(1, k * 1.12) * Math.PI * 0.86), f = i % 2 ? 1.28 : 0.92, z = i % 2 ? 0.34 : 0;
    L.push([x + Math.cos(m - 1.57 + z) * r * f, y + Math.sin(m - 1.57 + z) * r * f]); R.push([x + Math.cos(m + 1.57 - z) * r * f, y + Math.sin(m + 1.57 - z) * r * f]); }
  const f = poly([...L, [e[0] + 6, e[1] - 22], ...R.reverse()]); block(c, f);
  clipTo(c, f, () => { for (let i = 1; i < 26; i++) { const k = i / 26, [x, y] = at(k), [x2, y2] = at(k + 0.02), m = Math.atan2(y2 - y, x2 - x); for (const s of [-1, 1]) cut(c, x + Math.cos(m + 1.57 * s) * 3, y + Math.sin(m + 1.57 * s) * 3, m + s * 0.62, 24 + noise(i) * 9, 2.2); } });
}
function claw(c: Ctx, x: number, y: number, a: number, n = 3) { within(c, x, y, a, () => { for (let i = 0; i < n; i++) within(c, 5, (i - (n - 1) / 2) * 8, (i - (n - 1) / 2) * 0.28, () => block(c, 'M-4 -4.5 L8 -5 C18 -5 25 0 28 7 C18 4 8 5 -4 4.5 Z')); }); }
/** Light forelegs with a black band, as the animal has. */
function arm(c: Ctx, o: Pair, x: number, y: number, lado: number) {
  const j = joint(o[0], o[1], x, y, 54, 50, lado);
  within(c, j.x, j.y, j.a2, () => { const d = 'M-11 -13 L18 -13 L54 -10 L56 10 L18 12 L-11 12 Z'; line(c, d, T, 4.6, 'butt'); fill(c, d, PA); fill(c, 'M34 -13 L46 -12 L47 12 L35 13 Z', T); for (let i = 0; i < 7; i++) cut(c, -6 + i * 5.5, 11, -1.1, 12, 1.5, T); });
  within(c, o[0], o[1], j.a1, () => { const d = 'M-14 -13 L20 -16 L58 -13 L60 12 L20 15 L-13 14 Z'; block(c, d); for (let i = 0; i < 9; i++) cut(c, -8 + i * 7, 12, -1.05, 16, 2.1); });
  return j;
}
/** Its own layer, so the worn ink falls only on the character. */
let print: Ctx | undefined;
export const anteater = look({
  poses,
  seconds: 0.38,
  arm: { x: 128, y: 278, length: 112 },
  ease: ease.smooth,
  fps: 8,
  draw(c, p, { scale: S }) {
    const f = Math.floor(p.t * 8 + 1e-6), tx = (noise(f % 5) - 0.5) * 1.6, ty = (noise(f % 5 + 9) - 0.5) * 1.6;
    print ??= canvas(1, 1); if (print.canvas.width !== Math.ceil(400 * S)) { print.canvas.width = Math.ceil(400 * S); print.canvas.height = Math.ceil(480 * S); }
    const k = print; k.setTransform(S, 0, 0, S, 0, 0); k.globalCompositeOperation = 'source-over'; k.clearRect(0, 0, 400, 480); { const Z = 1.13, inv = (x: number, y: number) => [104 + (x - 124) / Z, 440 + (y - 440) / Z], q = { ...p }; [q.mx, q.my] = inv(p.mx, p.my); [q.ex, q.ey] = inv(p.ex, p.ey); k.translate(124, 440); k.scale(Z, Z); k.translate(-104, -440); body(k, q); k.setTransform(S, 0, 0, S, 0, 0); }
    k.globalCompositeOperation = 'source-atop'; for (let i = 0; i < 230; i++) { const s = i + (f % 4) * 400; k.fillStyle = 'rgba(241,232,211,.85)'; k.beginPath(); k.ellipse(noise(s) * 260, 60 + noise(s + 77) * 390, 0.5 + noise(s + 33) * 1.3, 0.4 + noise(s + 44) * 0.7, noise(s) * 3, 0, TAU); k.fill(); }
    k.globalCompositeOperation = 'source-over'; c.drawImage(k.canvas, tx, ty, 400, 480);
  },
});
function body(c: Ctx, p: P) {
  const q = p.t, px = p.px, py = p.py, tr = p.tr;
  const Q = (a: number, b: number): Pair => [px + Math.cos(tr) * a - Math.sin(tr) * b, py + Math.sin(tr) * a + Math.cos(tr) * b];
  tail(c, p, q);
  for (const [i, dx, fx] of [[0, 16, 146], [1, -8, 90]]) {
    const y = 426, a = [px + dx, py + 6]; const d = poly([[a[0] - 19, a[1] - 6], [a[0] + 20, a[1] - 6], [fx + 13, lerp(a[1], y, 0.6)], [fx + 12, y + 2], [fx - 12, y + 2], [fx - 16, lerp(a[1], y, 0.55)]]); block(c, d);
    cutField(c, d, fx - 26, a[1] + 4, fx + 26, y - 4, 13, 12, 1.25, 12, 1.7, 7 + i); claw(c, fx + 8, y + 6, 0.05); block(c, new Path2D(`M${fx - 14} ${y - 6} L${fx + 14} ${y - 6} L${fx + 16} ${y + 11} L${fx - 15} ${y + 11} Z`)); cut(c, fx - 8, y + 3, 0, 16, 1.8);
  }
  const om = Q(8, -66);
  { const j = arm(c, Q(22, -66), p.ex, p.ey, 1); claw(c, j.fx, j.fy, 1.2); }
  within(c, px, py, tr, () => {
    const d = 'M-10 -136 C-32 -118 -46 -72 -46 -34 C-47 0 -34 20 0 21 C32 20 44 -2 42 -34 C40 -70 40 -106 34 -134 Z'; block(c, d);
    clipTo(c, d, () => { for (let i = 0; i < 15; i++) { cut(c, -20 - Math.sin(i / 15 * 3) * 22, -118 + i * 8.5, 2.3, 21, 2.4); cut(c, -6 - Math.sin(i / 15 * 3) * 20, -114 + i * 8.5, 2.1, 17, 1.8); } });
    fill(c, 'M34 -112 L38 -96 L-20 -44 L-30 -52 Z', PA); fill(c, 'M35 -104 L-25 -50 L-22 -47 L37 -99 Z', T);
    // Apron.
    const av = 'M-2 -72 L36 -76 L40 -40 L40 2 C30 16 6 18 -10 12 L-14 -30 Z'; fill(c, av, PA); c.save(); c.translate(3.5, 3); fill(c, av, p.graphite ? '#6A6A6A' : C.red); c.restore(); line(c, av, T, 2.6, 'butt'); line(c, 'M2 -34 L30 -36 L31 -12 L4 -10 Z', T, 2.6, 'butt');
  });
  const front = () => {
    const j = arm(c, om, p.mx, p.my, 1);
    claw(c, j.fx, j.fy, p.ma, 3);
  };
  // The arm that goes to an object passes behind the head, not over the mouth.
  if (p.reach > 0) front();
  const [nx, ny] = Q(10, -134), b = Math.sin(q * 3) * 0.02;
  within(c, nx, ny, p.hr + b, () => {
    within(c, -13, -28, p.face === 'listening' ? 0.35 : p.face === 'worried' ? -0.5 : 0, () => { block(c, 'M-10 6 L-20 -24 L-5 -29 L10 -4 Z'); cut(c, -1, -2, -1.95, 17, 2.6); });
    const d = 'M-38 16 C-40 -14 -22 -36 6 -37 C28 -37 40 -26 56 -19 L112 -4 C120 -1 121 11 112 13 L60 17 C40 22 24 32 0 34 C-18 36 -34 32 -38 16 Z'; block(c, d);
    clipTo(c, d, () => { for (let i = 0; i < 7; i++) cut(c, 58 + i * 8, -11 + i * 2.3, 0.75, 13, 1.5); for (let i = 0; i < 9; i++) cut(c, -32 + i * 7, 22 + Math.sin(i / 9 * 3) * 6, -1.0, 15, 2.1); for (let i = 0; i < 6; i++) cut(c, -34 + i * 4, 2 - i * 6.5, 0.25, 13, 1.7); });
    const fe = p.face === 'relieved' || blinks(q);
    if (fe) line(c, 'M12 -8 Q24 -22 37 -8', PA, 5.5, 'butt');
    else { fill(c, 'M7 -9 Q22 -27 41 -9 Q25 5 7 -9 Z', PA); fill(c, oval(28, -10, 6.8), T); fill(c, oval(30, -13, 1.8), PA);
      if (p.face === 'worried') cut(c, 6, -20, -0.42, 36, 3); else cut(c, 8, -29, 0.12, 32, 2.6); }
    if (p.face === 'relieved') { cut(c, 110, 6, 2.75, 58, 3.2); cut(c, 58, 18, -2.0, 12, 2.6); } else if (p.face === 'worried') cut(c, 112, 8, 3.0, 34, 2.4); else if (p.face === 'talking') { const h = 2 + p.mouth * 17; const b = new Path2D(`M116 4 L70 9 L108 ${10 + h} C114 ${10 + h} 116 ${7 + h} 114 ${4 + h} Z`); line(c, b, PA, 4.4); fill(c, b, T); fill(c, `M108 7 L80 10 L106 ${7 + h * 0.75} Z`, C.red); } else cut(c, 113, 7, 2.95, 44, 2.8);
    cut(c, 108, -2, 0.7, 6, 1.6);
  });
  if (p.reach === 0) front();
}
