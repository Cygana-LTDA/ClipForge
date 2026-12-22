/** Creature of yarn: no outline and no body, more than a thousand strands that come after it. */
import { C, TAU, blinks, box, clamp, clipTo, ease, fill, lerp, line, noise, oval, poly, within, type Ctx, type Pair } from './canvas.ts';
import { look } from './look.ts';

const cor = '#4FB3D0', corE = '#2F8BA8', TONS = ['#26262A', '#37373C', '#4B4B52', '#66666E', '#8A8A93'];
const poses = {
  worried: { x: 126, y: 300, rx: 66, ry: 72, pelo: 0.86, cai: 1, inc: 0.05, oy: -30, ox: 10, mx: 206, my: 330, ma: 1.2, ex: 140, ey: 262 },
  talking:       { x: 126, y: 292, rx: 66, ry: 76, pelo: 1.12, cai: 0.35, inc: -0.04, oy: -34, ox: 10, mx: 222, my: 232, ma: -0.7, ex: 44, ey: 334 },
  listening:     { x: 128, y: 298, rx: 67, ry: 74, pelo: 1, cai: 0.6, inc: 0.14, oy: -32, ox: 14, mx: 208, my: 336, ma: 1.3, ex: 50, ey: 336 },
  relieved:   { x: 126, y: 294, rx: 68, ry: 78, pelo: 1.05, cai: 0.45, inc: -0.04, oy: -30, ox: 4, mx: 164, my: 330, ma: 2.6, ex: 46, ey: 334 },
};
const N = 1150, FIOS = Array.from({ length: N }, (_, i) => { const r = Math.sqrt((i + 0.5) / N), a = i * 2.399963; return { u: Math.cos(a) * r, v: Math.sin(a) * r, r, s: noise(i), q: noise(i + 5000), w: noise(i + 9000) }; }).sort((a, b) => Number(b.r > 0.93) - Number(a.r > 0.93) || b.v - a.v);
/** A furry limb. */
function tuft(c: Ctx, pts: readonly [Pair, Pair, Pair], w0: number, w1: number, sem: number, n: number, comp: number, v: Pair) {
  const at = (k: number): Pair => { const a = 1 - k; return [a * a * pts[0][0] + 2 * a * k * pts[1][0] + k * k * pts[2][0], a * a * pts[0][1] + 2 * a * k * pts[1][1] + k * k * pts[2][1]]; };
  const cu = new Path2D(); for (let i = 8; i <= 44; i++) { const [x, y] = at(i / 44), r = lerp(w0, w1, i / 44) * Math.min(1, 0.35 + i / 30); cu.moveTo(x + r, y); cu.arc(x, y, r, 0, TAU); } fill(c, cu, TONS[1]);
  c.lineCap = 'round'; for (let i = 0; i < n; i++) { const k = noise(sem + i), [x, y] = at(k), [x2, y2] = at(Math.min(1, k + 0.05)), d = Math.atan2(y2 - y, x2 - x), lado = noise(sem + i + 300) * 2 - 1, r = lerp(w0, w1, k);
    const px = x - Math.sin(d) * lado * r, py = y + Math.cos(d) * lado * r, a = d + lado * 0.9, l = comp * (0.6 + noise(sem + i + 600) * 0.7); c.strokeStyle = TONS[1 + Math.floor(noise(sem + i + 900) * 3.99)]; c.lineWidth = 1.9; c.beginPath(); c.moveTo(px, py); c.quadraticCurveTo(px + Math.cos(a) * l * 0.6, py + Math.sin(a) * l * 0.6, px + Math.cos(a) * l - v[0] * 0.4, py + Math.sin(a) * l + 3 - v[1] * 0.4); c.stroke(); }
}
const hand = (c: Ctx, x: number, y: number, a: number, aberta: boolean) => within(c, x, y, a, () => { (aberta ? [-0.75, 0, 0.75] : [-0.3, 0.1, 0.5]).forEach(d => line(c, poly([[0, 0], [Math.cos(d) * 17, Math.sin(d) * 17]], false), corE, 11)); (aberta ? [-0.75, 0, 0.75] : [-0.3, 0.1, 0.5]).forEach(d => line(c, poly([[0, -1], [Math.cos(d) * 17, Math.sin(d) * 17 - 1]], false), cor, 8.5)); fill(c, oval(0, 0, 10.5), cor); });
export const fuzzy = look({
  poses,
  seconds: 0.42,
  arm: { x: 178, y: 292, length: 110 },
  ease: ease.overshoot,
  lag: 0.07,
  draw(c, p, { before }) {
    const re = Math.sin(p.t * 2.8) * 0.018, x0 = p.x, y0 = p.y, rx = p.rx * (1 - re), ry = p.ry * (1 + re), v: Pair = [clamp((p.x - before.x) * 2.2, -26, 26), clamp((p.y - before.y) * 1.6, -26, 26)];
    const Q = (u: number, w: number): Pair => { const s = Math.sin(p.inc), q = Math.cos(p.inc); return [x0 + u * q - w * s, y0 + u * s + w * q]; };
    // Feet.
    [[-34, 94], [30, 156]].forEach(([u, fx], i) => { const a = Q(u, ry * 0.8), f: Pair = [fx, 428]; tuft(c, [a, [(a[0] + f[0]) / 2 + (i ? 6 : -6), (a[1] + f[1]) / 2], [f[0], f[1] - 8]], 17, 10, 100 + i * 50, 46, 13, v); within(c, f[0], f[1], 0, () => { fill(c, 'M-15 10 Q-17 -9 2 -9 Q28 -8 31 6 Q32 12 24 12 L-10 12 Q-15 12 -15 10 Z', cor); fill(c, 'M-15 8 L31 8 Q31 12 24 12 L-10 12 Q-15 12 -15 8 Z', corE); line(c, 'M17 2 L19 9 M9 1 L10 9', corE, 2.4); }); });
    within(c, Q(-rx * 0.86, 6)[0], Q(-rx * 0.86, 6)[1], p.inc, () => { fill(c, box(-34, -52, 62, 104, 20), C.redDark); fill(c, box(-30, -52, 58, 98, 18), C.red); fill(c, box(-28, 4, 40, 34, 8), C.redDark); line(c, 'M-10 -52 Q-6 -66 8 -56', C.g400, 5); });
    const oE = Q(-rx * 0.72, -8), oD = Q(rx * 0.86, 26);
    // The body is only fur.
    within(c, x0, y0, p.inc, () => fill(c, oval(0, 0, rx * 0.97, ry * 0.97), TONS[0]));
    c.lineCap = 'round'; const L = 25 * p.pelo;
    for (const f of FIOS) {
      const [px, py] = Q(f.u * rx, f.v * ry), rad = Math.atan2(f.v * ry, f.u * rx) + p.inc, b = f.r ** 3;
      const onda = Math.sin(p.t * 3.1 + f.u * 4 + f.v * 3) * 2.2, l = L * (0.55 + f.s * 0.75) * (0.75 + b * 0.55) * (f.w > 0.985 ? 1.35 : 1);
      let dx = Math.cos(rad) * (0.35 + b) + (f.q - 0.5) * 0.7, dy = Math.sin(rad) * (0.35 + b) + p.cai * 0.85 + 0.1; const m = Math.hypot(dx, dy) || 1; dx = dx / m * l; dy = dy / m * l;
      const at = 0.35 + f.r * 0.9, ex = px + dx - v[0] * at + onda * 0.5, ey = py + dy - v[1] * at + p.cai * 2;
      const luz = clamp(0.62 - f.v * 0.42 - f.u * 0.18 + (f.q - 0.5) * 0.6); c.strokeStyle = TONS[Math.min(4, Math.floor(luz * 5))]; c.lineWidth = 1.5 + f.s * 1.4;
      c.beginPath(); c.moveTo(px, py); c.quadraticCurveTo(px + dx * 0.55 - v[0] * at * 0.2, py + dy * 0.45 - v[1] * at * 0.2, ex, ey); c.stroke();
    }
    // Horns of copper wire.
    [[-0.34, -0.6], [0.3, 0.55]].forEach(([u, d], i) => { const a = Q(u * rx, -ry * 0.86), g = d * 0.6 - v[0] * 0.02 + p.inc, l = 34; const e: Pair = [a[0] + Math.sin(g) * l, a[1] - Math.cos(g) * l]; line(c, `M${a} Q${a[0] + Math.sin(g) * l * 0.3 - (i ? 6 : -6)} ${a[1] - l * 0.7} ${e}`, '#8A4F2E', 3.6); fill(c, oval(...e, 6.5), C.red); fill(c, oval(e[0] - 2, e[1] - 2, 2), '#F3A0A5'); });
    if (p.face !== 'worried') { tuft(c, [oE, [(oE[0] + p.ex) / 2 + -18, (oE[1] + p.ey) / 2 + 6], [p.ex, p.ey]], 13, 8, 260, 110, 12, v); hand(c, p.ex, p.ey, 1.9, p.face === 'relieved'); }
    // Straps of the backpack over the fur.
    [-0.66, 0.97].forEach((u) => { const a = Q(u * rx * 0.62, -ry * 0.74), b = Q(u * rx * 0.92, ry * 0.5), m = Q(u * rx * 1.12, -ry * 0.1); const d = `M${a} Q${m} ${b}`; line(c, d, C.redDark, 14); line(c, d, C.red, 10); line(c, d, '#E2616B', 2); const f = Q(u * rx * 0.96, ry * 0.12); within(c, ...f, p.inc, () => fill(c, box(-9, -4, 18, 8, 2), C.g200)); });
    // Face.
    within(c, ...Q(p.ox, p.oy), p.inc, () => {
      const eye = (x: number, y: number, r: number, i: number) => {
        fill(c, oval(x, y + 2, r + 3.5), TONS[0]);
        const f = blinks(p.t);
        if (p.face === 'relieved' || f) { fill(c, oval(x, y, r), cor); line(c, `M${x - r + 5} ${y + (f ? 1 : 5)} Q${x} ${y + (f ? 6 : -r * 0.8)} ${x + r - 5} ${y + (f ? 1 : 5)}`, TONS[0], 4.4); return; }
        fill(c, oval(x, y, r), C.white);
        const gx = { worried: 0.42, talking: 0.24, listening: 0.4 }[p.face] * r, gy = { worried: 0.12, talking: 0, listening: -0.06 }[p.face] * r; fill(c, oval(x + gx, y + gy, r * 0.5), C.black); fill(c, oval(x + gx - r * 0.16, y + gy - r * 0.2, r * 0.14), C.white);
        if (p.face === 'worried' && i === 0) clipTo(c, oval(x, y, r + 0.5), () => fill(c, `M${x - r - 1} ${y - r - 1} L${x + r + 1} ${y - r - 1} L${x + r + 1} ${y - 3} L${x - r - 1} ${y - 7} Z`, corE));
      };
      eye(-22, 0, 19, 0); eye(20, -3, 24, 1);
      if (p.face === 'worried') line(c, 'M-18 38 Q-8 31 2 38 T22 36', '#0C0C0D', 6);
      else if (p.face === 'talking') { const h = 4 + p.mouth * 17, b = oval(4, 34 + h, 21, h); fill(c, b, '#0C0C0D'); if (h > 9) { clipTo(c, b, () => fill(c, oval(6, 38 + h * 2, 15, 11), C.redLight)); fill(c, `M-9 ${35 + (17 - h) * 0.3} L0 34 L-4 42 Z M9 34 L18 36 L13 43 Z`, C.white); } }
      else if (p.face === 'listening') { line(c, 'M-14 35 Q6 45 26 31', '#0C0C0D', 6); fill(c, 'M10 39 L19 36 L18 46 Z', C.white); }
      else { const b = 'M-36 30 Q4 42 44 26 Q36 64 4 64 Q-28 62 -36 30 Z'; fill(c, b, '#0C0C0D'); clipTo(c, b, () => fill(c, oval(6, 68, 22, 14), C.redLight)); fill(c, 'M-22 34 L-9 37 L-17 47 Z M18 36 L30 32 L27 45 Z', C.white); }
    });
    if (p.face === 'worried') { const u = Q(-rx * 0.62, 34); tuft(c, [u, [p.ex - 50, p.ey + 86], [p.ex - 8, p.ey + 62]], 13, 8, 260, 110, 11, v); hand(c, p.ex - 4, p.ey + 58 + Math.sin(p.t * 7) * 1.5, -0.7, false); }
    const mB: Pair = [p.mx, p.my]; tuft(c, [oD, [(oD[0] + mB[0]) / 2 + 4, Math.max(oD[1], mB[1]) + 26], mB], 13, 8, 420, 110, 12, v);
    hand(c, ...mB, p.ma, p.face === 'talking');
  },
});
