/** A living multimeter: the display is the face, the leads are the arms. */
import { C, blinks, box, clipTo, ease, fill, lerp, line, oval, poly, within, type Ctx, type Pair } from './canvas.ts';
import { look, type Pose } from './look.ts';

const lcd = '#C6D6A8', linha = '#161616';
const poses = {
  worried: { x: 122, y: 300, r: 0.05, mx: 196, my: 262, ma: 0.9, ex: 46, ey: 200, ea: -0.9, disco: 0.6 },
  talking:       { x: 122, y: 298, r: -0.04, mx: 212, my: 190, ma: -0.8, ex: 34, ey: 292, ea: 1.9, disco: 2.2 },
  listening:     { x: 124, y: 300, r: 0.12, mx: 206, my: 300, ma: 1.35, ex: 36, ey: 300, ea: 1.8, disco: 3.1 },
  relieved:   { x: 122, y: 298, r: -0.05, mx: 206, my: 288, ma: 1.2, ex: 40, ey: 296, ea: 1.9, disco: 3.9 },
};
/** A lead of fixed length: its belly hangs and comes after the hand. */
function cord(c: Ctx, a: Pair, b: Pair, cor2: string, claro: string, folga: number, bal: number) {
  const mx = (a[0] + b[0]) / 2 + bal, my = Math.max(a[1], b[1]) + folga, p = new Path2D(); p.moveTo(...a); p.bezierCurveTo(a[0] + (a[0] < 122 ? -26 : 26) + bal * 0.3, a[1] + 44 + folga * 0.2, lerp(mx, b[0], 0.6), my + 6, b[0], b[1]);
  line(c, p, cor2 === C.red ? '#6B0C13' : '#0E0E0E', 11); line(c, p, cor2, 7.6); c.save(); c.translate(-1.2, -1.4); line(c, p, claro, 1.8); c.restore();
}
function probe(c: Ctx, x: number, y: number, a: number, cr: string, claro: string) {
  within(c, x, y, a, () => {
    fill(c, 'M34 -1.8 L58 -1.2 L62 0 L58 1.2 L34 1.8 Z', C.g300);
    fill(c, 'M-20 -5 L6 -7 L10 -11 L15 -11 L16 -6 L34 -4 L34 4 L16 6 L15 11 L10 11 L6 7 L-20 5 Z', cr);
    line(c, 'M-16 -2 L5 -3.5', claro, 2); line(c, 'M20 -4 L20 4 M25 -3.5 L25 3.5', linha, 1.6);
  });
}
/** The face is a liquid crystal: segments go on and off and never bend. */
const seg = (c: Ctx, l: readonly (readonly number[])[]) => l.forEach(([x, y, w, h, i = 0]) => fill(c, poly([[x + i, y], [x + w + i, y], [x + w, y + h], [x, y + h]]), '#141A10'));
function faceOf(c: Ctx, p: Pick<Pose, 'face' | 'local' | 't' | 'mouth'>) {
  const e = p.face, changing = p.local < 0.16;
  c.save(); c.globalAlpha = 0.09; [[-34, 0], [12, 0]].forEach(([x]) => seg(c, [[x, -16, 22, 5], [x, 4, 22, 5], [x, -16, 5, 25], [x + 17, -16, 5, 25]])); seg(c, [[-22, 17, 44, 5], [-28, 11, 5, 9], [23, 11, 5, 9]]); c.restore();
  if (changing) { const n = Math.floor(p.local * 30); seg(c, [[-34, -16 + (n * 7) % 20, 22, 5], [12, -10 + (n * 11) % 18, 22, 5], [-20 + (n * 13) % 20, 17, 18, 5]]); return; }
  const f = blinks(p.t);
  if (f && e !== 'relieved') seg(c, [[-34, -4, 22, 5], [12, -4, 22, 5]]);
  else if (e === 'worried') seg(c, [[-34, -8, 22, 5], [-20, -2, 7, 8], [12, -18, 22, 5], [12, -18, 5, 25], [29, -18, 5, 25], [12, 3, 22, 5], [21, -9, 8, 9]]);
  else if (e === 'talking') seg(c, [[-28, -16, 11, 20], [18, -16, 11, 20], [-34, -25, 22, 4], [12, -25, 22, 4]]);
  else if (e === 'listening') seg(c, [[-24, -16, 11, 20], [22, -16, 11, 20]]);
  else [[-34], [12]].forEach(([x]) => { line(c, poly([[x + 1, 2], [x + 11, -12], [x + 21, 2]], false), '#141A10', 5.4, 'butt'); });
  if (e === 'worried') seg(c, [[-16, 20, 12, 4.5], [-4, 16, 12, 4.5], [8, 20, 12, 4.5]]);
  else if (e === 'talking') { const h = p.mouth > 0.7 ? 14 : p.mouth > 0.3 ? 9 : 4.5; seg(c, [[-14, 11, 28, h]]); if (h > 12) fill(c, box(-9, 15, 18, 5), lcd); }
  else if (e === 'listening') seg(c, [[-12, 17, 24, 4.5], [12, 13, 5, 4.5]]);
  else seg(c, [[-24, 10, 5, 9], [-19, 17, 38, 5], [19, 10, 5, 9]]);
}
export const multimeter = look({
  poses,
  seconds: 0.6,
  arm: { x: 172, y: 282, length: 120 },
  ease: ease.spring,
  lag: 0.1,
  draw(c, p, { before }) {
    const y = p.y, r = p.r + Math.sin(p.t * 2.6) * 0.018, vy = p.mx - before.mx;
    const body1 = p.graphite ? '#DADADA' : C.red, body2 = p.graphite ? '#9A9A9A' : C.redDark;
    const Q = (u: number, v: number): Pair => [p.x + Math.cos(r) * u - Math.sin(r) * v, y + Math.sin(r) * u + Math.cos(r) * v];
    // Legs: the rods of its stand, in rubber shoes.
    [[-30, -34], [30, 34]].forEach(([u, fx], i) => { const a = Q(u, 92), b: Pair = [122 + fx, 428]; const h = poly([a, [lerp(a[0], b[0], 0.5) + (i ? 4 : -4), lerp(a[1], b[1], 0.5)], b], false); line(c, h, C.g400, 9); c.save(); c.translate(1.6, 0); line(c, h, C.g200, 3); c.restore();
      within(c, b[0], b[1], 0, () => { fill(c, 'M-11 -9 Q-11 -12 -8 -12 L7 -12 Q10 -12 11 -8 L26 -2 Q30 0 30 5 L30 12 L-11 12 Z', C.red); fill(c, 'M-10 7 L29 7 L29 11 L-10 11 Z', C.g900); line(c, 'M-6 -6 L6 -6', '#F0A0A5', 2); }); });
    const jE = Q(-24, 72), jD = Q(24, 72);
    within(c, p.x, y, r, () => {
      // Thickness of the case.
      fill(c, 'M-46 -96 L52 -106 Q70 -106 72 -90 L74 74 Q73 92 60 98 L-40 104 Z', body2);
      fill(c, box(-64, -104, 124, 208, 20), body1);
      [[-64, -104, 1, 1], [60, -104, -1, 1], [-64, 104, 1, -1], [60, 104, -1, -1]].forEach(([x, yy, sx, sy]) => within(c, x, yy, 0, () => line(c, 'M12 34 L20 28 M14 44 L20 40', body2, 2.6), sx, sy));
      line(c, 'M-56 -60 L-56 60', p.graphite ? '#FFFFFF' : '#E2616B', 3);
      fill(c, box(-50, -92, 96, 184, 10), C.g900);
      fill(c, box(-46, -86, 88, 66, 6), C.g600); fill(c, box(-42, -82, 80, 58, 4), lcd);
      clipTo(c, box(-41, -81, 78, 56, 3), () => { fill(c, 'M10 -84 L30 -84 L6 -22 L-14 -22 Z', 'rgba(255,255,255,.28)'); within(c, -2, -53, 0, () => faceOf(c, p), 0.92); });
      // The dial turns from one state to another.
      const cy = 22; for (let i = 0; i < 9; i++) { const a = -Math.PI * 1.25 + i * Math.PI * 1.5 / 8; line(c, poly([[-2 + Math.cos(a) * 33, cy + Math.sin(a) * 33], [-2 + Math.cos(a) * 38, cy + Math.sin(a) * 38]], false), i === 6 ? C.redLight : C.g300, 2.6); }
      fill(c, oval(-2, cy, 27), C.g600); fill(c, oval(-3, cy - 1.5, 24), C.g700);
      within(c, -2, cy, -2.4 + p.disco, () => { fill(c, box(-25, -7, 50, 14, 7), C.g200); line(c, 'M8 0 L20 0', C.red, 3.6); });
      ([[-24, C.black], [20, C.red]] as const).forEach(([x, k]) => { fill(c, oval(x, 74, 9.5), C.g400); fill(c, oval(x, 74, 5.5), k); });
    });
    // Leads and probes.
    const mB: Pair = [p.mx - Math.cos(p.ma) * 20, p.my - Math.sin(p.ma) * 20], eB: Pair = [p.ex - Math.cos(p.ea) * 20, p.ey - Math.sin(p.ea) * 20];
    cord(c, jE, eB, '#2B2B2B', '#7A7A7A', 34, -vy * 0.35 + Math.sin(p.t * 3) * 2); probe(c, p.ex, p.ey, p.ea, '#2B2B2B', '#8A8A8A');
    // Tighter when it goes to an object: it stays by the case, off the caption beside it.
    cord(c, jD, mB, C.red, '#F0A0A5', lerp(26, 6, p.reach), -vy * 0.4 + Math.sin(p.t * 3 + 1) * 2); probe(c, p.mx, mB[1] + Math.sin(p.ma) * 20, p.ma, C.red, '#F0A0A5');
  },
});
