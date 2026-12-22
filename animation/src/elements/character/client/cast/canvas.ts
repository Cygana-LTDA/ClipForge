/**
 * Drawing helpers of the client characters: a 2D canvas on the CPU (the same pixels on every machine and on every
 * run, which a canvas on the GPU does not promise) and noise that depends only on its argument.
 */

export type Ctx = CanvasRenderingContext2D;
export type Pair = readonly [number, number];

export const C = {
  red: '#BE1622',
  redDark: '#8E1019',
  redLight: '#D8434C',
  black: '#0A0A0A',
  g900: '#1C1C1C',
  g700: '#3A3A3A',
  g600: '#494949',
  g400: '#8C8C8C',
  g300: '#B4B4B4',
  g200: '#DDDDDD',
  white: '#FFFFFF',
} as const;

export const TAU = Math.PI * 2;
export const clamp = (v: number, a = 0, b = 1) => Math.min(b, Math.max(a, v));
export const lerp = (a: number, b: number, k: number) => a + (b - a) * k;

export const ease = {
  smooth: (k: number) => k * k * (3 - 2 * k),
  overshoot: (k: number) => 1 + 2.7 * (k - 1) ** 3 + 1.7 * (k - 1) ** 2,
  elastic: (k: number) => (k <= 0 ? 0 : k >= 1 ? 1 : 2 ** (-9 * k) * Math.sin(((k * 9 - 0.75) * TAU) / 3) + 1),
  spring: (k: number) => (k >= 1 ? 1 : 1 - Math.exp(-6 * k) * Math.cos(k * 15)),
};

export function canvas(width: number, height: number): Ctx {
  const element = document.createElement('canvas');
  element.width = width;
  element.height = height;
  return element.getContext('2d', { willReadFrequently: true })!;
}

/** 0 to 1. */
export const noise = (n: number) => {
  const s = Math.sin(n * 127.1 + 311.7) * 43758.5453;
  return s - Math.floor(s);
};
/** -1 to 1, smooth. */
export const wobble = (x: number) => {
  const i = Math.floor(x);
  const f = x - i;
  return lerp(noise(i), noise(i + 1), f * f * (3 - 2 * f)) * 2 - 1;
};
export const blinks = (t: number) => {
  const u = t % 2.3;
  return u > 1.6 && u < 1.72;
};

const paths = new Map<string, Path2D>();
function path(d: string | Path2D): Path2D {
  if (typeof d !== 'string') return d;
  let known = paths.get(d);
  if (!known) {
    // Paths that change with the frame go through here too: the memory of a long render stays bounded.
    if (paths.size > 600) paths.clear();
    paths.set(d, (known = new Path2D(d)));
  }
  return known;
}

export function fill(c: Ctx, d: string | Path2D, color: string) {
  c.fillStyle = color;
  c.fill(path(d));
}
export function line(c: Ctx, d: string | Path2D, color: string, width: number, cap: CanvasLineCap = 'round') {
  c.strokeStyle = color;
  c.lineWidth = width;
  c.lineCap = cap;
  c.lineJoin = 'round';
  c.stroke(path(d));
}
export function shape(c: Ctx, d: string | Path2D, color: string, width: number) {
  fill(c, d, color);
  line(c, d, C.black, width);
}
export const oval = (x: number, y: number, rx: number, ry = rx, turn = 0) => {
  const p = new Path2D();
  p.ellipse(x, y, Math.max(0.01, rx), Math.max(0.01, ry), turn, 0, TAU);
  return p;
};
export const poly = (points: readonly Pair[], closed = true) => {
  const p = new Path2D();
  points.forEach(([x, y], i) => (i ? p.lineTo(x, y) : p.moveTo(x, y)));
  if (closed) p.closePath();
  return p;
};
export const box = (x: number, y: number, w: number, h: number, r = 0) => {
  const p = new Path2D();
  p.roundRect(x, y, w, h, r);
  return p;
};
export function within(c: Ctx, x: number, y: number, turn: number, draw: () => void, sx = 1, sy = sx) {
  c.save();
  c.translate(x, y);
  c.rotate(turn);
  c.scale(sx, sy);
  draw();
  c.restore();
}
export function clipTo(c: Ctx, d: string | Path2D, draw: () => void) {
  c.save();
  c.clip(path(d));
  draw();
  c.restore();
}

/** Two stiff bones from one point to another: the joint, the end they reach and the angle of each. `side` bends it. */
export function joint(ax: number, ay: number, bx: number, by: number, l1: number, l2: number, side: number) {
  let [dx, dy] = [bx - ax, by - ay];
  let d = Math.hypot(dx, dy);
  const reach = l1 + l2 - 0.5;
  if (d > reach) {
    [bx, by] = [ax + (dx / d) * reach, ay + (dy / d) * reach];
    [dx, dy] = [bx - ax, by - ay];
    d = reach;
  }
  d = Math.max(d, Math.abs(l1 - l2) + 0.5);
  const a1 = Math.atan2(dy, dx) + Math.acos(clamp((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1)) * side;
  const [x, y] = [ax + Math.cos(a1) * l1, ay + Math.sin(a1) * l1];
  return { x, y, fx: bx, fy: by, a1, a2: Math.atan2(by - y, bx - x) };
}
