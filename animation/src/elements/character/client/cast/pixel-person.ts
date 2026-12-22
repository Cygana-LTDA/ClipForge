/** Person in a wheelchair, as in an old video game: squares of a grid and a change of pose without a middle. */
import { C, blinks, canvas, lerp, type Ctx } from './canvas.ts';
import { look, type Pose } from './look.ts';

/** One pixel of the drawing, in units of the stage. */
const CEL = 6.25, LW = 64, LH = 77;
const cor = '#8E6BD8', corE = '#5E3FA6', pele = '#F0BE94', peleE = '#C98A62';
const PAL: Record<string, string> = { V: cor, v: corE, H: '#B79BF0', s: pele, d: peleE, R: C.red, r: C.redDark, K: C.g900, k: C.g700, W: '#fff', g: C.g400, G: C.g200, P: '#E58D8D' };
const CAB = [
'.....VVVVVVVV.......',
'...VVVVVVVVVVVV.....',
'..VVHHHVVVVVVVVVV...',
'.VVHHVVVVVVVVVVVVV..',
'.VVHVVVVVVVVVVVVVVV.',
'vVVVVVVVVVVsVVVVVVV.',
'vVVVVVVVVsssssVVsVV.',
'vvVVVVVsssssssssssV.',
'vvVRRVVssssssssssss.',
'vvRKKRVssssssssssss.',
'vvRKKRssssssssssssss',
'vvRKKRssssssssssssss',
'.vvRRvssssssssssssss',
'.vvvKvdsssssssssssP.',
'..vv.Kdddsssssssss..',
'......KKKdddssss....'];
const poses = {
  worried: { dx: 1, cy: 0, cx: 0, mx: 27, my: 48, ex: 26, ey: 41 },
  talking:       { dx: 1, cy: 0, cx: 0, mx: 33, my: 40, ex: 12, ey: 50 },
  listening:     { dx: 1, cy: 0, cx: 1, mx: 27, my: 49, ex: 25, ey: 51 },
  relieved:   { dx: 1, cy: 0, cx: 0, mx: 23, my: 46, ex: 11, ey: 50 },
};
let sheet: Ctx | undefined;
function grid() {
  const g: (string | null)[] = new Array(LW * LH).fill(null);
  const px = (x: number, y: number, k: string) => { x = Math.round(x); y = Math.round(y); if (x >= 0 && y >= 0 && x < LW && y < LH) g[y * LW + x] = k; };
  const R = (x: number, y: number, w: number, h: number, k: string) => { for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) px(x + i, y + j, k); };
  const D = (x: number, y: number, r: number, k: string, dentroR = 0) => { for (let j = -Math.ceil(r); j <= r; j++) for (let i = -Math.ceil(r); i <= r; i++) { const d = Math.hypot(i, j); if (d <= r + 0.2 && d >= dentroR) px(x + i, y + j, k); } };
  const L = (x0: number, y0: number, x1: number, y1: number, k: string, e = 1) => { const n = Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0), 1); for (let i = 0; i <= n; i++) { const x = Math.round(lerp(x0, x1, i / n)), y = Math.round(lerp(y0, y1, i / n)); R(x - (e >> 1), y - (e >> 1), e, e, k); } };
  const S = (l: readonly string[], x: number, y: number) => l.forEach((r, j) => [...r].forEach((ch, i) => ch !== '.' && px(x + i, y + j, PAL[ch])));
  return { g, px, R, D, L, S };
}
function person(B: ReturnType<typeof grid>, p: Pose<keyof (typeof poses)['talking']>, f: number) {
  const x = Math.round(p.dx), sobe = p.face === 'talking' ? Math.floor(f / 2) % 2 : Math.floor(f / 4) % 2;
  const cx = x + 8 + Math.round(p.cx), cy = 23 + Math.round(p.cy) + sobe, by = 39 + Math.round(p.cy) + sobe, tx = x + 11 + Math.round(p.cx * 0.4);
  const mx = Math.round(p.mx), my = Math.round(p.my) + sobe;
  // Back of the chair and back hand.
  B.L(x + 9, 40 + sobe, x + 9, 55, C.g900, 1); B.R(x + 6, 39 + sobe, 3, 1, C.g900); B.R(x + 9, 43, 2, 11, C.red);
  if (p.face !== 'worried') { const e = [p.ex, p.ey + sobe]; B.L(tx + 1, by + 3, e[0], e[1] - 3, C.g700, 3); B.R(e[0] - 1, e[1] - 1, 3, 3, peleE); }
  // Hoodie.
  B.R(tx, by, 11, 14, C.g400); B.R(tx - 1, by + 2, 1, 11, C.g400); B.R(tx + 11, by + 2, 1, 10, C.g400); B.R(tx - 1, by + 3, 3, 11, C.g600); B.R(tx + 3, by, 7, 2, C.g200); B.R(tx + 5, by + 2, 1, 3, '#fff'); B.R(tx + 8, by + 2, 1, 3, '#fff'); B.R(tx + 4, by + 8, 7, 4, C.g600); B.R(tx, by + 13, 12, 1, C.g600);
  // Bent legs.
  B.R(x + 13, 52, 13, 5, '#3D4660'); B.R(x + 13, 56, 13, 1, '#2A3145'); B.R(x + 24, 53, 4, 11, '#3D4660'); B.R(x + 24, 57, 1, 7, '#2A3145'); B.R(x + 24, 64, 4, 1, '#fff'); B.R(x + 24, 65, 7, 2, C.red); B.R(x + 24, 67, 7, 1, '#fff');
  // Wheelchair.
  B.R(x + 11, 57, 14, 1, C.g900); B.L(x + 24, 57, x + 27, 68, C.g900, 1); B.R(x + 26, 68, 6, 1, C.g900); B.D(x + 23, 68, 2, C.g900); B.px(x + 23, 68, C.g300);
  const wx = x + 14, wy = 61, r = 9; B.D(wx, wy, r, C.g900, r - 1.2); B.D(wx, wy, r - 1.7, C.g300, r - 2.3);
  const giro = p.dx * 0.35; for (let i = 0; i < 4; i++) { const a = giro + i * Math.PI / 4; B.L(wx + Math.cos(a) * 6, wy + Math.sin(a) * 6, wx - Math.cos(a) * 6, wy - Math.sin(a) * 6, C.g400); } B.D(wx, wy, 1.4, C.red);
  // Head.
  B.S(CAB, cx, cy);
  const o = (X: number, Y: number) => { const ox = cx + X, oy = cy + Y;
    if (p.face === 'relieved') { B.px(ox - 1, oy, C.black); B.R(ox, oy - 1, 2, 1, C.black); B.px(ox + 2, oy, C.black); return; }
    if (blinks(p.t)) { B.R(ox, oy + 1, 2, 1, C.black); return; }
    B.R(ox, oy - 1, 2, 3, C.black); B.px(ox + 1, oy - 1, '#fff'); };
  o(9, 10); o(15, 10);
  if (p.face === 'worried') { B.R(cx + 8, cy + 8, 3, 1, corE); B.R(cx + 14, cy + 6, 4, 1, corE); B.R(cx + 11, cy + 13, 3, 1, C.black); B.px(cx + 10, cy + 14, C.black); }
  else if (p.face === 'talking') { const h = p.mouth > 0.75 ? 3 : p.mouth > 0.3 ? 2 : 1; B.R(cx + 11, cy + 13, 4, h, C.black); if (h > 2) B.R(cx + 12, cy + 15, 2, 1, C.redLight); B.R(cx + 8, cy + 7, 3, 1, corE); B.R(cx + 14, cy + 7, 3, 1, corE); }
  else if (p.face === 'listening') { B.R(cx + 8, cy + 7, 3, 1, corE); B.R(cx + 14, cy + 7, 3, 1, corE); B.R(cx + 11, cy + 14, 3, 1, C.black); B.px(cx + 14, cy + 13, C.black); }
  else { B.R(cx + 10, cy + 13, 6, 1, C.black); B.R(cx + 11, cy + 14, 4, 1, '#fff'); B.px(cx + 9, cy + 12, C.black); B.px(cx + 16, cy + 12, C.black); B.px(cx + 8, cy + 12, PAL.P); }
  if (p.face === 'worried') { B.L(tx + 2, by + 4, tx + 6, by + 8, C.g600, 3); B.L(tx + 6, by + 8, tx + 10, by + 2, C.g600, 3); B.R(tx + 8, by - 3, 5, 5, peleE); B.R(tx + 9, by - 2, 3, 3, pele); }
  // Badge and front arm.
  B.px(tx + 4, by + 2, C.red); B.px(tx + 5, by + 3, C.red); B.px(tx + 6, by + 4, C.red); B.px(tx + 9, by + 2, C.red); B.px(tx + 8, by + 3, C.red); B.px(tx + 7, by + 4, C.red); if (p.face !== 'worried') { B.R(tx + 5, by + 5, 4, 5, '#fff'); B.R(tx + 6, by + 6, 2, 1, corE); B.R(tx + 6, by + 8, 2, 1, C.g400); }
  const ox = tx + 9, oy = by + 4, qx = ox + 4, qy = Math.max(oy, my) + 2;
  B.L(ox, oy, qx, qy, C.g600, 3); B.L(qx, qy, mx - 1, my + 1, C.g600, 3); B.R(mx - 1, my - 1, 3, 3, pele); B.px(mx + 1, my + 1, peleE); if (p.face === 'talking') { B.px(mx + 2, my - 2, pele); B.px(mx, my - 2, pele); B.px(mx + 2, my, pele); }
}
export const pixelPerson = look({
  poses,
  seconds: 0.25,
  arm: { x: 26, y: 46, length: 15 },
  cell: 6.25,
  ease: (k) => k,
  fps: 8,
  draw(c, p) {
    const { g, ...pencil } = grid();
    person({ g, ...pencil }, p, Math.floor(p.t * 8 + 1e-6));
    sheet ??= canvas(LW, LH);
    const dots = sheet;
    dots.clearRect(0, 0, LW, LH);
    const at = (x: number, y: number) => x >= 0 && y >= 0 && x < LW && y < LH && g[y * LW + x];
    for (let y = 0; y < LH; y++) {
      for (let x = 0; x < LW; x++) {
        const color = at(x, y) || ((at(x - 1, y) || at(x + 1, y) || at(x, y - 1) || at(x, y + 1)) && C.black);
        if (!color) continue;
        dots.fillStyle = color;
        dots.fillRect(x, y, 1, 1);
      }
    }
    c.imageSmoothingEnabled = false;
    c.drawImage(dots.canvas, 0, 0, LW * CEL, LH * CEL);
  },
});
