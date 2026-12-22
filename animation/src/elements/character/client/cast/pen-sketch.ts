/** Person drawn with a pen: a thin line that boils, hatching instead of color. */
import { C, blinks, clamp, clipTo, ease, fill, joint, lerp, oval, poly, within, wobble, type Ctx, type Pair } from './canvas.ts';
import { look } from './look.ts';

const az = '#20429A', ver = '#C2182A', papel = '#F6F4EE';
const poses = {
  worried: { px: 108, py: 318, tx: 116, ty: 218, hx: 136, hy: 134, hr: 0.1, mx: 168, my: 284, ma: 1.4, ex: 122, ey: 180 },
  talking:       { px: 108, py: 318, tx: 112, ty: 214, hx: 126, hy: 126, hr: -0.04, mx: 200, my: 212, ma: -0.55, ex: 74, ey: 288 },
  listening:     { px: 104, py: 318, tx: 116, ty: 218, hx: 140, hy: 134, hr: 0.18, mx: 158, my: 296, ma: 1.5, ex: 78, ey: 290 },
  relieved:   { px: 108, py: 318, tx: 108, ty: 215, hx: 118, hy: 126, hr: -0.08, mx: 176, my: 294, ma: 0.9, ex: 72, ey: 290 },
};
/** Which of the three drawings of the boiling line is on; set by every `draw` before anything is drawn. */
let boil = 0;
const smooth = (pts: readonly Pair[], fecha = false): Pair[] => {
  const o: Pair[] = [], n = pts.length, g = (i: number) => fecha ? pts[(i + n) % n] : pts[clamp(i, 0, n - 1)];
  for (let i = 0; i < (fecha ? n : n - 1); i++) { const a = g(i - 1), b = g(i), d = g(i + 1), e = g(i + 2), s = Math.max(2, Math.ceil(Math.hypot(d[0] - b[0], d[1] - b[1]) / 5));
    for (let k = 0; k < s; k++) { const t = k / s, t2 = t * t, t3 = t2 * t; o.push([0, 1].map((m) => 0.5 * (2 * b[m] + (d[m] - a[m]) * t + (2 * a[m] - 5 * b[m] + 4 * d[m] - e[m]) * t2 + (3 * b[m] - a[m] - 3 * d[m] + e[m]) * t3)) as unknown as Pair); } }
  o.push(fecha ? o[0] : pts[n - 1]); return o;
};
interface Stroke {
  s?: number;
  cor?: string;
  w?: number;
  fecha?: boolean;
  reta?: boolean;
  fundo?: string;
  passes?: number;
}

function pen(c: Ctx, pts: readonly Pair[], o: Stroke = {}) {
  const { s = 1, cor = az, w = 1.9, fecha = false, reta = false, fundo, passes = 2 } = o;
  let q = reta ? [] : smooth(pts, fecha);
  if (reta) { const L = fecha ? [...pts, pts[0]] : pts; for (let i = 0; i < L.length - 1; i++) { const n = Math.max(2, Math.ceil(Math.hypot(L[i + 1][0] - L[i][0], L[i + 1][1] - L[i][1]) / 8)); for (let k = 0; k < n; k++) q.push([lerp(L[i][0], L[i + 1][0], k / n), lerp(L[i][1], L[i + 1][1], k / n)]); } q.push(L[L.length - 1]); }
  if (fundo) fill(c, poly(q), fundo);
  for (let ps = 0; ps < passes; ps++) {
    c.strokeStyle = cor; c.lineCap = 'round'; c.lineJoin = 'round'; c.lineWidth = w * (ps ? 0.62 : 1); c.globalAlpha = ps ? 0.7 : 0.95;
    c.beginPath(); const se = s * 17.3 + boil * 41 + ps * 7.7;
    q.forEach(([x, y], i) => { const a = ps ? 2.25 : 1.5, X = x + wobble(i * 0.23 + se) * a, Y = y + wobble(i * 0.23 + se + 90) * a; if (i) c.lineTo(X, Y); else c.moveTo(X, Y); }); c.stroke();
  } c.globalAlpha = 1; return poly(q);
}
function hatch(c: Ctx, forma: Path2D, x0: number, y0: number, x1: number, y1: number, passo: number, ang: number, cor: string, w: number, s: number, amp = 2.4) {
  clipTo(c, forma, () => { const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, R = Math.hypot(x1 - x0, y1 - y0) / 2; c.strokeStyle = cor; c.lineWidth = w; c.lineCap = 'round'; c.lineJoin = 'round'; c.beginPath();
    for (let i = 0, v = -R; v < R; v += passo, i++) { const j = wobble(i * 1.7 + s + boil * 13) * amp, u = i % 2 ? R : -R; for (const m of [-u, u]) { const x = cx + Math.cos(ang) * m - Math.sin(ang) * (v + j), y = cy + Math.sin(ang) * m + Math.cos(ang) * (v + j); if (i || m !== -u) c.lineTo(x, y); else c.moveTo(x, y); } } c.stroke(); });
}
function limb(c: Ctx, a: Pair, j: Pair, b: Pair, w1: number, w2: number, s: number, o: { risca?: number; ang?: number; capa?: boolean } = {}) {
  const n = (p: Pair, q: Pair): Pair => { const d = Math.hypot(q[0] - p[0], q[1] - p[1]) || 1; return [-(q[1] - p[1]) / d, (q[0] - p[0]) / d]; }, A = n(a, j), Bn = n(j, b), M = [(A[0] + Bn[0]) / 2, (A[1] + Bn[1]) / 2];
  const l = (k: number): Pair[] => [[a[0] + A[0] * w1 * k, a[1] + A[1] * w1 * k], [j[0] + M[0] * w2 * k * 1.1, j[1] + M[1] * w2 * k * 1.1], [b[0] + Bn[0] * w2 * k, b[1] + Bn[1] * w2 * k]];
  const f = poly([...smooth(l(1)), ...smooth(l(-1)).reverse()]); fill(c, f, papel); if (o.risca) hatch(c, f, Math.min(a[0], b[0], j[0]) - 20, Math.min(a[1], b[1], j[1]), Math.max(a[0], b[0], j[0]) + 20, Math.max(a[1], b[1], j[1]), o.risca, o.ang ?? 0.8, az, 1.3, s);
  pen(c, l(1), { s }); pen(c, l(-1), { s: s + 1 }); if (o.capa) { const u = l(1)[0], v = l(-1)[0], d = Math.atan2(j[1] - a[1], j[0] - a[0]); pen(c, [u, [a[0] - Math.cos(d) * w1 * 0.9, a[1] - Math.sin(d) * w1 * 0.9], v], { s: s + 2 }); }
}
function hand(c: Ctx, x: number, y: number, a: number, s: number, tipo: 'open' | 'point' | 'fist') {
  within(c, x, y, a, () => {
    if (tipo === 'open') { pen(c, [[-4, -7], [6, -9], [14, -18], [18, -15], [13, -7], [26, -9], [27, -5], [14, -1], [27, 2], [26, 6], [13, 5], [21, 13], [17, 16], [6, 9], [-4, 7]], { s, fundo: papel, w: 1.6 }); }
    else if (tipo === 'point') pen(c, [[-4, -6], [8, -8], [26, -5], [26, 0], [10, 1], [14, 5], [8, 9], [-4, 7]], { s, fundo: papel, w: 1.6 });
    else { pen(c, [[-6, -8], [6, -11], [13, -7], [14, 5], [7, 10], [-6, 8]], { s, fundo: papel, w: 1.7 }); pen(c, [[13, -4], [4, -4]], { s: s + 1, w: 1.3 }); pen(c, [[14, 1], [4, 1]], { s: s + 2, w: 1.3 }); pen(c, [[12, 6], [4, 6]], { s: s + 3, w: 1.3 }); }
  });
}
export const penSketch = look({
  poses,
  seconds: 0.4,
  arm: { x: 134, y: 236, length: 111 },
  ease: ease.smooth,
  fps: 12,
  paper: true,
  draw(c, p) {
    boil = Math.floor(p.t * 8 + 1e-6) % 3;
    const resp = Math.sin(p.t * 3) * 1.4, P: Pair = [p.px, p.py], T: Pair = [p.tx, p.ty + resp], H: Pair = [p.hx, p.hy + resp];
    // Long legs.
    for (const [i, fx, bx] of [[0, 78, -9], [1, 132, 9]]) {
      const j = joint(P[0] + bx, P[1], fx, 430, 58, 58, -1);
      limb(c, [P[0] + bx, P[1] - 4], [j.x, j.y], [j.fx, j.fy], 11, 7.5, 20 + i * 4, { risca: 5, ang: 0.9 });
      within(c, j.fx, j.fy, 0, () => { const b = pen(c, [[-9, -6], [6, -6], [14, 0], [28, 3], [29, 10], [-9, 10]], { s: 30 + i, fecha: true, fundo: papel }); hatch(c, b, -10, -8, 30, 11, 2.6, 0.5, az, 1.7, 5 + i); });
    }
    const dir = Math.atan2(T[1] - P[1], T[0] - P[0]), nx = -Math.sin(dir), ny = Math.cos(dir);
    const oE: Pair = [T[0] + nx * -20, T[1] + ny * -20 + 4], oD: Pair = [T[0] + nx * 20, T[1] + ny * 20 + 4];
    const [omE, omD] = oE[0] < oD[0] ? [oE, oD] : [oD, oE];
    const arm = (o: Pair, x: number, y: number, lado: number, s: number) => { const j = joint(o[0], o[1], x, y, 57, 55, lado); limb(c, o, [j.x, j.y], [j.fx, j.fy], 8, 5.5, s, { capa: true }); return j; };
    if (p.face !== 'worried') { { const f = pen(c, [[p.ex - 40, p.ey - 34], [p.ex + 20, p.ey - 40], [p.ex + 26, p.ey + 30], [p.ex - 34, p.ey + 36]], { s: 140, reta: true, fecha: true, fundo: papel, w: 2 }); hatch(c, f, p.ex - 42, p.ey - 42, p.ex + 28, p.ey + 38, 6, 0.1, az, 1.4, 6, 1); pen(c, [[p.ex - 30, p.ey - 37], [p.ex - 14, p.ey - 47], [p.ex - 6, p.ey - 39]], { s: 141, reta: true, w: 1.8, cor: ver }); } const m = arm(omE, p.ex, p.ey, 1, 40); hand(c, m.fx, m.fy, 0.4, 44, 'fist'); }
    // Shirt and a vest hatched in red.
    const cor: Pair[] = [[omE[0] - 2, omE[1] - 2], [lerp(omE[0], P[0] - 15, 0.6) - 3, lerp(omE[1], P[1], 0.6)], [P[0] - 17, P[1] + 4], [P[0], P[1] + 8], [P[0] + 17, P[1] + 4], [lerp(omD[0], P[0] + 15, 0.6) + 5, lerp(omD[1], P[1], 0.6)], [omD[0] + 2, omD[1] - 2], [T[0], T[1] - 6]];
    const f = poly(smooth(cor, true)); fill(c, f, papel);
    hatch(c, f, 50, T[1] - 14, 180, P[1] + 12, 4.4, 0.75, ver, 2.7, 50, 3); hatch(c, f, 50, T[1] - 14, 180, P[1] + 12, 9, -0.5, ver, 1.7, 60, 3);
    pen(c, cor, { s: 50, fecha: true, w: 2 });
    // Neck and collar.
    limb(c, [T[0], T[1] - 2], [lerp(T[0], H[0] - 8, 0.5) + 2, lerp(T[1], H[1] + 34, 0.5)], [H[0] - 8, H[1] + 32], 9, 7.5, 60);
    pen(c, [[T[0] - 15, T[1] - 9], [T[0] - 4, T[1] + 14], [T[0] + 3, T[1] + 1], [T[0] + 11, T[1] + 14], [T[0] + 17, T[1] - 9], [T[0], T[1] - 3]], { s: 64, reta: true, fecha: true, fundo: papel, w: 1.8 });
    within(c, H[0], H[1], p.hr, () => {
      const cab: Pair[] = [[-26, -20], [-12, -40], [10, -42], [25, -28], [28, -8], [27, 14], [20, 34], [4, 42], [-14, 33], [-25, 12]];
      pen(c, cab, { s: 70, fecha: true, fundo: papel, w: 2.1 });
      pen(c, [[-26, -4], [-35, -8], [-37, 4], [-27, 9]], { s: 71, fundo: papel }); pen(c, [[-29, -1], [-33, 1], [-29, 5]], { s: 72, w: 1.2, passes: 1 });
      // A few hairs and an unshaved chin.
      ([[[-22, -28], [-34, -38], [-30, -52]], [[-14, -38], [-20, -54], [-8, -62]], [[-4, -42], [-2, -60], [12, -62]], [[-26, -18], [-40, -22], [-46, -34]]] as Pair[][]).forEach((q, i) => pen(c, q, { s: 74 + i, w: 1.7 }));
      const barba = poly(smooth([[-20, 20], [-6, 25], [8, 20], [26, 20], [18, 34], [4, 42], [-13, 34]], true)); hatch(c, barba, -22, 16, 28, 44, 4.2, 1.2, az, 1, 81, 1.5);
      // Round glasses.
      const olhos = [[-3, -9, 11.5], [21, -10, 10.5]], shut = blinks(p.t);
      olhos.forEach(([x, y, r], i) => { pen(c, Array.from({ length: 9 }, (_, k) => [x + Math.cos(k * 0.7) * r, y + Math.sin(k * 0.7) * r] as Pair), { s: 90 + i, fecha: true, fundo: C.white, w: 2 });
        if (p.face === 'relieved' || shut) pen(c, [[x - 6, y + 2], [x, y - 4], [x + 6, y + 2]], { s: 92 + i, w: 2.4 });
        else fill(c, oval(x + 3.5, y + (p.face === 'listening' ? 0 : p.face === 'worried' ? 2 : 0), 3), az); });
      pen(c, [[8, -10], [10.5, -12]], { s: 94 }); pen(c, [[-14, -10], [-27, -5]], { s: 95, w: 1.7 });
      const brows: Record<typeof p.face, Pair[][]> = { worried: [[[-15, -22], [-4, -24], [5, -23]], [[12, -32], [21, -37], [29, -35]]], talking: [[[-18, -29], [-8, -37], [2, -36]], [[13, -36], [23, -35], [30, -26]]], listening: [[[-15, -26], [-4, -29], [5, -26]], [[13, -27], [22, -29], [30, -25]]], relieved: [[[-16, -24], [-7, -30], [3, -29]], [[13, -29], [22, -29], [30, -22]]] };
      brows[p.face].forEach((q, i) => pen(c, q, { s: 96 + i, w: 2.8 }));
      // Big nose.
      pen(c, [[10, -8], [18, 0], [36, 9], [45, 16], [40, 24], [26, 23], [14, 18]], { s: 100, fundo: papel, w: 2.2 }); pen(c, [[29, 20], [33, 18]], { s: 101, w: 1.6 });
      if (p.face === 'worried') pen(c, [[4, 31], [11, 28], [17, 32], [23, 29]], { s: 110, w: 2.2 });
      else if (p.face === 'talking') { const h = p.mouth * 11; pen(c, [[-2, 28], [10, 27], [21, 29], [18, 31 + h * 0.8], [8, 33 + h], [0, 30 + h * 0.7]], { s: 110, fecha: true, fundo: az, w: 1.8 }); }
      else if (p.face === 'listening') pen(c, [[0, 29], [11, 33], [22, 29]], { s: 110, w: 2.2 });
      else { pen(c, [[-7, 24], [4, 35], [18, 34], [25, 27]], { s: 110, w: 2.4 }); pen(c, [[-10, 21], [-6, 26]], { s: 111, w: 1.6 }); }
    });
    if (p.face === 'worried') { const m = arm(omE, p.ex, p.ey + 4, -1, 40); hand(c, m.fx, m.fy, -0.9, 44, 'point'); }
    const j = joint(omD[0], omD[1], p.mx, p.my, 57, 55, 1);
    limb(c, omD, [j.x, j.y], [j.fx, j.fy], 8, 5.5, 46, { capa: true });
    hand(c, j.fx, j.fy, p.ma, 124, p.face === 'talking' || p.face === 'relieved' ? 'open' : 'fist');
  },
});
