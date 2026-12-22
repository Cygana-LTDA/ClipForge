/** Elastic gecko: thick black line, limbs without elbows, a body that bounces on the beat. */
import { C, TAU, blinks, clamp, clipTo, ease, fill, line, oval, poly, shape, within, type Ctx, type Pair } from './canvas.ts';
import { look } from './look.ts';

const pele = '#F2CB62', mancha = '#5A3E22', claro = '#FBEBBE', LW = 4.6;
const poses = {
  worried: { px: 118, py: 352, hx: 128, hy: 172, hr: -0.02, mx: 176, my: 292, ma: 0.5, ex: 74, ey: 172, esq: 1, rabo: 0.1, olh: 1.05 },
  talking:       { px: 118, py: 348, hx: 128, hy: 160, hr: -0.08, mx: 216, my: 214, ma: -0.7, ex: 58, ey: 318, esq: 1.04, rabo: 0.8, olh: 1.05 },
  listening:     { px: 118, py: 354, hx: 138, hy: 172, hr: 0.14, mx: 168, my: 302, ma: 0.9, ex: 72, ey: 312, esq: 0.98, rabo: 0.45, olh: 1 },
  relieved:   { px: 118, py: 352, hx: 124, hy: 168, hr: -0.06, mx: 194, my: 284, ma: 0.25, ex: 62, ey: 320, esq: 1.01, rabo: 0.3, olh: 1 },
};
function hose(c: Ctx, a: Pair, b: Pair, comp: number, lado: number, cor: string, w: number) {
  const dx = b[0] - a[0], dy = b[1] - a[1], d = Math.hypot(dx, dy) || 1;
  const f = Math.sqrt(Math.max(0, comp * comp - d * d)) * 0.62 * lado, nx = -dy / d, ny = dx / d;
  const p = new Path2D(); p.moveTo(...a);
  p.bezierCurveTo(a[0] + dx * 0.25 + nx * f, a[1] + dy * 0.25 + ny * f, a[0] + dx * 0.75 + nx * f, a[1] + dy * 0.75 + ny * f, ...b);
  line(c, p, C.black, w + LW * 2); line(c, p, cor, w);
}
function finger(c: Ctx, a: number, l: number, r: number) {
  const x = Math.cos(a) * l, y = Math.sin(a) * l, p = poly([[0, 0], [x, y]], false);
  line(c, p, C.black, 8 + LW * 1.6); fill(c, oval(x, y, r + LW * 0.85), C.black);
  return () => { line(c, p, pele, 8); fill(c, oval(x, y, r), pele); fill(c, oval(x + 1, y + 1, r * 0.45), mancha); };
}
function hand(c: Ctx, x: number, y: number, rot: number, angs = [-1.05, -0.35, 0.35, 1.05]) {
  within(c, x, y, rot, () => {
    const f = angs.map(a => finger(c, a, 17, 6.4));
    fill(c, oval(0, 0, 9 + LW * 0.8), C.black); f.forEach(g => g()); fill(c, oval(0, 0, 9), pele);
  });
}
export const gecko = look({
  poses,
  seconds: 0.55,
  ease: ease.elastic,
  arm: { x: 138, y: 290, length: 215 },
  draw(c, p) {
    const b = Math.abs(Math.sin(p.t * TAU)), q = p.state === 'listening' ? b * 0.25 : b;
    const s = p.esq * (1 + (q - 0.5) * 0.05), dy = -q * 5;
    const px = p.px, py = p.py + dy * 0.4;
    const red = p.graphite ? C.g700 : C.red, redDark = p.graphite ? C.g900 : C.redDark, redLight = p.graphite ? C.g600 : C.redLight;
    const hx = p.hx + Math.sin(p.t * TAU) * 1.5, hy = p.hy + dy;
    const mx = p.mx, my = p.my + dy, ex = p.ex, ey = p.ey + dy * 0.8;
    // Tail.
    const w = Math.sin(p.t * TAU) * 10, r = p.rabo;
    const rabo = new Path2D(); rabo.moveTo(px - 14, py + 14);
    rabo.bezierCurveTo(px - 58, py + 62 - r * 40, px - 96, py + 40 - r * 70 + w, px - 74, py - 10 - r * 40);
    rabo.bezierCurveTo(px - 60, py - 34 - r * 36 - w, px - 36, py - 14 - r * 40, px - 52, py + 4 - r * 40 + w * 0.3);
    line(c, rabo, C.black, 21 + LW * 2); line(c, rabo, pele, 21);
    c.save(); c.setLineDash([7, 19]); line(c, rabo, mancha, 20, 'butt'); c.restore();
    // Back arm.
    const th = Math.atan2(hx - px, py - hy) * 0.55, alt = clamp((Math.hypot(hx - px, py - hy) + 14) / 128, 0.8, 1.7) * (0.97 + s * 0.03);
    const shoulder = (u: number, v: number): Pair => [px + Math.cos(th) * u + Math.sin(th) * -v * alt, py + 30 + Math.sin(th) * u + Math.cos(th) * v * alt];
    const pano = () => within(c, ...shoulder(-15, -94), th, () => { shape(c, 'M-13 -6 C-4 -14 8 -13 13 -6 L15 34 L3 30 L-6 37 L-17 31 Z', C.white, 3.6); line(c, 'M-12 20 L12 20 M-13 26 L12 25', C.g400, 2.4); });
    const oE = shoulder(-22, -88), oD = shoulder(20, -86);
    if (p.face !== 'worried') hose(c, oE, [ex, ey], 112, 1, pele, 11);
    // Legs.
    for (const [fx, lado] of [[74, 1], [140, -1]]) {
      hose(c, [px + (fx < 100 ? -16 : 16), py + 18], [fx, 430], 86, lado, pele, 13);
      within(c, fx, 431, 0, () => {
        const f = [[14, 4], [22, 1], [-10, 4], [3, 6]];
        f.forEach(([a, d]) => fill(c, oval(a, d, 9.5, 8), C.black)); fill(c, oval(4, -1, 16, 9), C.black);
        f.forEach(([a, d]) => fill(c, oval(a, d - 0.5, 6, 4.6), pele)); fill(c, oval(4, -2, 12, 5.4), pele);
      });
    }
    // Body.
    within(c, px, py + 30, th, () => {
      const corpo = 'M-19 -128 C-30 -92 -44 -62 -42 -30 C-41 -4 -22 8 2 8 C28 8 46 -4 45 -32 C44 -62 30 -92 22 -128 Z';
      fill(c, corpo, pele);
      clipTo(c, corpo, () => {
        fill(c, oval(12, -86, 20, 44), claro);
        fill(c, 'M-60 -62 C-30 -50 24 -50 60 -62 L60 30 L-60 30 Z', red);
        fill(c, 'M-60 -40 L-14 -38 L-22 30 L-60 30 Z', redDark);
        [[-28, -92, 5], [-22, -112, 3.6], [-34, -72, 4.2]].forEach(([x, y, r]) => fill(c, oval(x, y, r), mancha));
        line(c, 'M-60 -62 C-30 -50 24 -50 60 -62', C.black, LW);
      });
      line(c, corpo, C.black, LW);
      line(c, 'M-20 -54 C-22 -84 -20 -106 -14 -128', C.black, 13); line(c, 'M-20 -54 C-22 -84 -20 -106 -14 -128', red, 6);
      shape(c, oval(-19, -46, 5), C.g200, 3); shape(c, oval(17, -46, 5), C.g200, 3);
      shape(c, 'M6 -34 L34 -36 C34 -24 32 -16 20 -14 C10 -14 6 -22 6 -34 Z', redLight, 3.4);
    }, 2 - s, alt);
    const front = () => {
      hose(c, oD, [mx, my], 104, 1, pele, 11);
      hand(c, mx, my, p.ma, p.face === 'talking' ? [-1.05, -0.35, 0.35, 1.05] : [-0.6, 0, 0.6]);
    };
    // On its way to something the arm goes behind the head, so it never covers the mouth.
    if (p.reach > 0) front();
    // Wedge head: the near eye is on its side and only the far one shows over it.
    within(c, hx, hy, p.hr, () => {
      const e = p.face, shut = e === 'relieved' || blinks(p.t);
      const eye = (x: number, y: number, r: number) => {
        r *= p.olh; shape(c, oval(x, y, r + 4.5), claro, 3.6); fill(c, oval(x, y, r), shut ? pele : '#FFFFFF');
        if (shut) { line(c, e === 'relieved' ? `M${x - r + 3} ${y + 4} Q${x} ${y - r} ${x + r - 3} ${y + 4}` : `M${x - r + 3} ${y + 1} L${x + r - 3} ${y + 1}`, C.black, 4.4); return; }
        const cx = e === 'worried' ? 5 : e === 'listening' ? 5 : 4, cy = e === 'worried' ? 4 : e === 'listening' ? -2 : 0;
        fill(c, oval(x + cx, y + cy, 6.4, r * 0.74), C.black); fill(c, oval(x + cx + 2, y + cy - 5, 2.3), C.white);
      };
      eye(44, -27, 13);
      const cab = 'M-50 -4 C-52 -30 -24 -42 6 -37 C36 -32 72 -16 92 1 C99 9 90 20 66 25 C30 33 -18 36 -38 22 C-47 15 -49 6 -50 -4 Z';
      shape(c, cab, pele, LW);
      clipTo(c, cab, () => { fill(c, 'M-60 12 C-20 26 40 22 104 10 L100 50 L-60 50 Z', claro); [[-40, -10, 5], [-32, -25, 4], [-43, 6, 3.4], [-16, -31, 4.6], [30, -22, 3.4], [58, -9, 3], [-27, 6, 3.6], [46, -14, 2.4]].forEach(([x, y, r]) => fill(c, oval(x, y, r), mancha)); });
      line(c, cab, C.black, LW);
      eye(6, -13, 17);
      line(c, 'M80 -3 L82 -1', C.black, 4);
      if (e === 'talking') { const h = 4 + p.mouth * 17, b = `M28 13 C46 15 68 13 86 9 C84 ${13 + h} 66 ${17 + h} 48 ${17 + h} C36 ${17 + h} 30 ${14 + h * 0.6} 28 13 Z`; shape(c, b, '#5A1218', LW); clipTo(c, b, () => fill(c, oval(56, 20 + h, 18, 8), C.redLight)); }
      else if (e === 'worried') line(c, 'M22 21 C34 11 44 21 56 14 C66 9 74 14 84 8', C.black, LW);
      else if (e === 'listening') line(c, 'M22 12 C44 20 68 16 88 8', C.black, LW);
      else { line(c, 'M12 6 C34 25 68 22 90 6', C.black, LW + 0.6); fill(c, oval(14, 9, 6, 4), '#E9A05A'); }
      if (e === 'worried') { line(c, 'M-12 -34 L16 -44', C.black, 5); line(c, 'M36 -48 L56 -42', C.black, 5); }
      if (e === 'talking') line(c, 'M-10 -42 C-2 -48 10 -48 18 -43', C.black, 5);
    });
    pano();
    if (p.face === 'worried') { hose(c, oE, [ex, ey + Math.sin(p.t * 18) * 2], 108, -1, pele, 11); hand(c, ex + 4, ey - 6 + Math.sin(p.t * 18) * 3, -0.9, [-0.7, 0, 0.7]); }
    else if (p.face === 'relieved') hand(c, ex + 4, ey, 0.6, [-0.5, 0.2, 0.9]);
    else hand(c, ex, ey, p.face === 'listening' ? 0.3 : -1.9);
    if (p.reach === 0) front();
  },
});
