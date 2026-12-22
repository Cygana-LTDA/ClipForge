/** The Linux penguin, sitting. Drawn from scratch: no official file was used or copied.
 *
 * The original image of Tux is by Larry Ewing, made with The GIMP. The credit is a condition of use:
 * skills/clipforge-animation-engine/references/elements-characters.md.
 */
import { C, TAU, blinks, box, clipTo, ease, fill, lerp, line, oval, poly, within, type Ctx, type Pair } from './canvas.ts';
import { look, type Pose } from './look.ts';

const Pt = '#0C0C0E', P2_ = '#2B2C31', P3 = '#4A4C54', Br = '#FFFFFF', Bs = '#D3D6DC', Am = '#F7B51E', Ae = '#D48708', Al = '#FFD964';
const poses = {
  worried: { hx: 2, hy: 2, hr: 0.05, inc: 0.02, mx: 160, my: 226, cx: 226, cy: 306, ex: 100, ey: 226, dx: 36, dy: 306, olho: 1.08, px: 5, py: 3, crista: 0 },
  talking:       { hx: 2, hy: -5, hr: -0.04, inc: -0.01, mx: 236, my: 206, cx: 216, cy: 276, ex: 40, ey: 344, dx: 58, dy: 300, olho: 1, px: 4, py: 0, crista: 1 },
  listening:     { hx: 7, hy: 0, hr: 0.13, inc: 0.025, mx: 214, my: 350, cx: 212, cy: 300, ex: 46, ey: 350, dx: 56, dy: 302, olho: 1, px: 6, py: -1, crista: 0.6 },
  relieved:   { hx: -1, hy: 1, hr: -0.06, inc: -0.015, mx: 146, my: 322, cx: 222, cy: 318, ex: 44, ey: 348, dx: 56, dy: 302, olho: 1, px: 0, py: 0, crista: 0 },
};
/** A wing: a tube that gets thin from the shoulder to the tip, with a soft elbow. */
const wingPoints = (o: Pair, j: Pair, m: Pair, w0: number, w1: number, w2: number) => Array.from({ length: 141 }, (_, i) => { const k = i / 140, u = 1 - k; return [u * u * o[0] + 2 * u * k * j[0] + k * k * m[0], u * u * o[1] + 2 * u * k * j[1] + k * k * m[1], k < 0.55 ? lerp(w0, w1, k / 0.55) : lerp(w1, w2, (k - 0.55) / 0.45)]; });
const tube = (q: readonly (readonly number[])[], dx = 0, dy = 0, f = 1) => { const p = new Path2D(); for (const [x, y, w] of q) { p.moveTo(x + w * (dx + f), y + w * dy); p.arc(x + w * dx, y + w * dy, w * f, 0, TAU); } return p; };
/** The light edge tells the wing from the body, which is black too. */
function wing(c: Ctx, o: Pair, j: Pair, m: Pair) {
  const q = wingPoints(o, j, m, 13, 17, 8), f = tube(q); line(c, f, P3, 3.4); fill(c, f, Pt);
  clipTo(c, f, () => { fill(c, tube(q, 0.55, -0.2, 0.62), P2_); fill(c, tube(q, 0.95, -0.35, 0.4), P3); });
}
const CORPO = 'M130 206 C104 206 90 226 84 248 C78 272 62 292 54 322 C44 360 50 400 74 418 C92 430 168 430 186 418 C210 400 216 360 206 322 C198 292 182 272 176 248 C170 226 156 206 130 206 Z';
const PEITO = 'M130 244 C108 244 102 262 96 284 C86 312 74 336 76 370 C78 402 98 421 130 421 C162 421 182 402 184 370 C186 336 174 312 164 284 C158 262 152 244 130 244 Z';
const PE = 'M-8 -26 C-20 -26 -27 -14 -34 -2 C-42 4 -50 8 -48 17 C-46 25 -34 25 -25 23 C-20 30 -8 31 0 26 C8 30 22 28 26 20 C32 12 28 0 22 -10 C16 -22 6 -26 -8 -26 Z';
function foot(c: Ctx, x: number, y: number, e: number) { within(c, x, y, 0, () => { within(c, 0, 5, 0, () => fill(c, PE, Ae)); fill(c, PE, Am); clipTo(c, PE, () => { fill(c, 'M-60 14 C-30 20 10 22 40 8 L40 40 L-60 40 Z', Ae); fill(c, oval(-4 * e, -13, 15, 7, -0.3), Al); }); line(c, 'M-25 23 C-24 17 -22 12 -19 8 M0 26 C-1 19 -1 14 -2 9', Ae, 3.2); }, e, 1); }
function head(c: Ctx, p: Pose<keyof (typeof poses)['talking']>) {
  const e = p.face, fe = e === 'relieved' || blinks(p.t), d = 4;
  const cab = 'M130 118 C101 118 85 142 85 176 C85 214 98 240 130 240 C162 240 175 214 175 176 C175 142 159 118 130 118 Z';
  fill(c, cab, Pt); clipTo(c, cab, () => { fill(c, 'M150 112 C176 128 182 180 166 236 L190 236 L190 112 Z', P2_); fill(c, 'M160 124 C176 142 180 176 172 212 L190 212 L190 124 Z', P3); fill(c, oval(118, 134, 15, 7, -0.4), P2_); });
  if (p.crista > 0) [[-0.25, 9], [0.12, 11]].forEach(([a, l]) => line(c, poly([[132, 121], [132 + Math.sin(a) * l * (0.4 + p.crista), 121 - Math.cos(a) * l * (0.4 + p.crista)]], false), Pt, 4.4));
  // Oval eyes, together, resting on the beak.
  [[111 + d, 176, 14.5, 20], [145 + d * 1.3, 175, 15, 21]].forEach(([x, y, rx, ry], i) => { rx *= p.olho; ry *= p.olho; const o = oval(x, y, rx, ry);
    if (fe) { fill(c, o, P2_); line(c, e === 'relieved' ? `M${x - rx + 3} ${y + 6} Q${x} ${y - 13} ${x + rx - 3} ${y + 6}` : `M${x - rx + 3} ${y + 3} L${x + rx - 3} ${y + 3}`, Br, 4.4); return; }
    fill(c, o, Br); clipTo(c, o, () => line(c, oval(x + 3.5, y + 2.5, rx + 1.5, ry + 1.5), Bs, 5));
    const X = x + (i ? -3 : 3) + p.px, Y = y + 3 + p.py; clipTo(c, o, () => { fill(c, oval(X, Y, 6.6, 8.6), Pt); fill(c, oval(X + 2.4, Y - 3.4, 2.4), Br); }); });
  if (e === 'worried') { line(c, `M${98 + d} 149 L${117 + d} 141`, '#8A8D96', 4.6); line(c, `M${142 + d} 141 L${161 + d} 149`, '#8A8D96', 4.6); }
  if (e === 'listening') line(c, `M${138 + d} 144 Q${148 + d} 138 ${159 + d} 145`, '#8A8D96', 4.6);
  // Wide beak: the lower part goes down with the speech.
  within(c, d * 1.6, 0, 0, () => {
    const h = p.mouth * 15, tri = e === 'worried';
    const baixo = tri ? 'M102 210 C112 219 122 214 130 220 C140 213 150 218 160 208 C156 224 146 231 131 231 C116 231 106 224 102 210 Z' : `M101 208 C110 214 150 214 161 207 C159 ${222 + h} 147 ${230 + h} 131 ${230 + h} C115 ${230 + h} 104 ${222 + h} 101 208 Z`;
    fill(c, baixo, Ae);
    if (h > 3) { const g = `M107 210 C118 214 146 214 155 209 C152 ${214 + h} 143 ${221 + h} 131 ${221 + h} C119 ${221 + h} 110 ${215 + h} 107 210 Z`; fill(c, g, '#7A1A12'); clipTo(c, g, () => fill(c, oval(131, 226 + h, 16, 9), '#E4574A')); }
    const cima = e === 'relieved' ? 'M97 205 C104 199 113 190 130 190 C147 190 158 198 165 203 C162 210 156 213 150 214 C138 219 122 219 111 215 C104 214 99 210 97 205 Z' : 'M100 206 C107 198 115 191 130 191 C146 191 156 198 163 205 C156 214 146 218 131 218 C117 218 106 214 100 206 Z';
    fill(c, cima, Am); clipTo(c, cima, () => { fill(c, 'M96 209 C112 217 150 217 168 206 L168 222 L96 222 Z', '#E79C10'); fill(c, oval(138, 196, 15, 4.6, 0.08), Al); });
    fill(c, oval(123, 199, 2.4, 1.6), '#7A4B05'); fill(c, oval(136, 199, 2.4, 1.6), '#7A4B05');
  });
}
export const penguin = look({
  poses,
  seconds: 0.5,
  arm: { x: 176, y: 262, length: 112, elbow: true },
  ease: ease.overshoot,
  draw(c, p) {
    const r = Math.sin(p.t * 2.4), q = p.inc + (p.state === 'talking' ? Math.sin(p.t * 6.2) * 0.012 : r * 0.006), s = 1 + r * 0.006;
    const dir: [Pair, Pair, Pair] = [[176, 262], [p.cx, p.cy], [p.mx, p.my]], esq: [Pair, Pair, Pair] = [[84, 262], [p.dx, p.dy], [p.ex, p.ey]], naFrente = p.face === 'worried', peito = p.face === 'relieved';
    const tronco = (f: () => void) => { c.save(); c.translate(130, 430); c.rotate(q); c.scale(1 / s, s); c.translate(-130, -430); f(); c.restore(); };
    tronco(() => {
      fill(c, 'M60 400 C40 408 30 420 26 430 C44 434 66 428 84 418 Z', Pt);
      fill(c, CORPO, Pt);
      clipTo(c, CORPO, () => { fill(c, 'M172 232 C196 290 206 350 190 424 L226 424 L226 232 Z', P2_); fill(c, 'M186 262 C204 304 212 350 204 404 L226 404 L226 262 Z', P3); });
      const X = 4; within(c, X, 0, 0, () => { fill(c, PEITO, Br); clipTo(c, PEITO, () => { fill(c, 'M60 240 L112 240 C96 290 90 360 112 424 L60 424 Z', '#E9EBEF'); fill(c, 'M60 240 L102 240 C84 300 80 360 96 424 L60 424 Z', Bs); fill(c, 'M80 236 C104 262 160 262 184 236 L184 250 C160 276 104 276 80 250 Z', Bs); }); });
      // Badge.
      line(c, `M${104 + X} 240 L${131 + X} 300 M${158 + X} 240 L${131 + X} 300`, C.red, 6, 'butt'); line(c, `M${160 + X} 240 L${133 + X} 298`, '#E2616B', 1.8, 'butt');
      fill(c, box(111 + X, 303, 42, 52, 5), Bs); fill(c, box(114 + X, 299, 36, 50, 5), '#F7F7F7'); line(c, box(114 + X, 299, 36, 50, 5), '#9DA1AA', 1.8); fill(c, box(114 + X, 299, 36, 13, 5), C.red); fill(c, oval(132 + X, 323, 6), C.g400); line(c, `M${121 + X} 336 H${143 + X} M${124 + X} 342 H${140 + X}`, C.g400, 2.6, 'butt');
      wing(c, ...esq); if (!naFrente && !peito) wing(c, ...dir);
    });
    foot(c, 82, 414, 1); foot(c, 184, 414, -1);
    tronco(() => { c.translate(p.hx, p.hy); c.translate(130, 236); c.rotate(p.hr); c.translate(-130, -236); head(c, p); });
    if (naFrente) tronco(() => { const b = Math.sin(p.t * 9) * 1.2; wing(c, [84, 262], [p.dx, p.dy], [p.ex, p.ey + b]); wing(c, [176, 262], [p.cx, p.cy], [p.mx + 6, p.my + b]); });
    if (peito) tronco(() => wing(c, ...dir));
  },
});
