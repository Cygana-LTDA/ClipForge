/**
 * 2D geometry of the character rig: affine matrices and cubic-Bézier paths.
 *
 * Why the rig computes its own transforms instead of nesting SVG `transform`s
 * (references/new-template.md, "Armadilhas"): a transformed SVG rasterized
 * differently depending on the frame drawn before it, which broke the golden
 * double-render check. Affine maps send Bézier curves to Bézier curves exactly,
 * so every joint transform is applied to the control points here and the SVG
 * only ever receives final, untransformed path data. Everything is a pure
 * function of its arguments.
 */

export interface Pt {
  x: number;
  y: number;
}

/** Affine matrix [a, b, c, d, e, f]: x' = a·x + c·y + e, y' = b·x + d·y + f (SVG order). */
export type Mat = readonly [number, number, number, number, number, number];

export const IDENTITY: Mat = [1, 0, 0, 1, 0, 0];

/** `parent ∘ child`: applies `child` first, then `parent` (a joint's local transform under its parent's). */
export function compose(parent: Mat, child: Mat): Mat {
  const [a, b, c, d, e, f] = parent;
  const [a2, b2, c2, d2, e2, f2] = child;
  return [a * a2 + c * b2, b * a2 + d * b2, a * c2 + c * d2, b * c2 + d * d2, a * e2 + c * f2 + e, b * e2 + d * f2 + f];
}

export function translate(x: number, y: number): Mat {
  return [1, 0, 0, 1, x, y];
}

/** Rotation by `angle` radians (positive = clockwise on screen, since y points down). */
export function rotate(angle: number): Mat {
  const cos = Math.cos(angle);
  const sin = Math.sin(angle);
  return [cos, sin, -sin, cos, 0, 0];
}

export function scale(sx: number, sy: number = sx): Mat {
  return [sx, 0, 0, sy, 0, 0];
}

/** Rotation about a pivot point. */
export function rotateAbout(angle: number, pivot: Pt): Mat {
  return compose(translate(pivot.x, pivot.y), compose(rotate(angle), translate(-pivot.x, -pivot.y)));
}

/** Non-uniform scale about a pivot point (squash and stretch around the feet). */
export function scaleAbout(sx: number, sy: number, pivot: Pt): Mat {
  return compose(translate(pivot.x, pivot.y), compose(scale(sx, sy), translate(-pivot.x, -pivot.y)));
}

export function apply(m: Mat, p: Pt): Pt {
  return { x: m[0] * p.x + m[2] * p.y + m[4], y: m[1] * p.x + m[3] * p.y + m[5] };
}

/** Uniform scale factor of a matrix (geometric mean of the axes), for stroke widths and offsets. */
export function scaleOf(m: Mat): number {
  return Math.sqrt(Math.abs(m[0] * m[3] - m[1] * m[2]));
}

// ---------------------------------------------------------------- paths

export type Seg = { op: 'M'; p: Pt } | { op: 'L'; p: Pt } | { op: 'C'; c1: Pt; c2: Pt; p: Pt } | { op: 'Z' };
export type Path = readonly Seg[];

export function transformPath(path: Path, m: Mat): Seg[] {
  return path.map((seg) => {
    switch (seg.op) {
      case 'Z':
        return seg;
      case 'C':
        return { op: 'C', c1: apply(m, seg.c1), c2: apply(m, seg.c2), p: apply(m, seg.p) };
      default:
        return { op: seg.op, p: apply(m, seg.p) };
    }
  });
}

export function offsetPath(path: Path, dx: number, dy: number): Seg[] {
  return transformPath(path, translate(dx, dy));
}

const fmt = (v: number) => {
  const r = Math.round(v * 100) / 100;
  // Normalizes -0 so two equal drawings serialize identically.
  return (r === 0 ? 0 : r).toString();
};

/** SVG path data with 2 decimals (sub-pixel enough, and stable text for the static-markup tests). */
export function pathD(path: Path): string {
  let out = '';
  for (const seg of path) {
    if (seg.op === 'Z') out += 'Z';
    else if (seg.op === 'C') out += `C${fmt(seg.c1.x)} ${fmt(seg.c1.y)} ${fmt(seg.c2.x)} ${fmt(seg.c2.y)} ${fmt(seg.p.x)} ${fmt(seg.p.y)}`;
    else out += `${seg.op}${fmt(seg.p.x)} ${fmt(seg.p.y)}`;
  }
  return out;
}

// ---------------------------------------------------------------- primitives

/** Control-point distance for a quarter circle drawn with one cubic. */
const KAPPA = 0.5522847498;

export function ellipse(cx: number, cy: number, rx: number, ry: number): Seg[] {
  const kx = rx * KAPPA;
  const ky = ry * KAPPA;
  return [
    { op: 'M', p: { x: cx + rx, y: cy } },
    { op: 'C', c1: { x: cx + rx, y: cy + ky }, c2: { x: cx + kx, y: cy + ry }, p: { x: cx, y: cy + ry } },
    { op: 'C', c1: { x: cx - kx, y: cy + ry }, c2: { x: cx - rx, y: cy + ky }, p: { x: cx - rx, y: cy } },
    { op: 'C', c1: { x: cx - rx, y: cy - ky }, c2: { x: cx - kx, y: cy - ry }, p: { x: cx, y: cy - ry } },
    { op: 'C', c1: { x: cx + kx, y: cy - ry }, c2: { x: cx + rx, y: cy - ky }, p: { x: cx + rx, y: cy } },
    { op: 'Z' },
  ];
}

const add = (a: Pt, b: Pt): Pt => ({ x: a.x + b.x, y: a.y + b.y });
const mul = (a: Pt, k: number): Pt => ({ x: a.x * k, y: a.y * k });

/**
 * Tapered limb from `a` (radius `ra`) to `b` (radius `rb`) with round caps: the
 * upper arm, the shin, a finger. Degenerate (a = b) draws a circle.
 */
export function capsule(a: Pt, b: Pt, ra: number, rb: number): Seg[] {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const length = Math.hypot(dx, dy);
  if (length < 1e-6) return ellipse(a.x, a.y, Math.max(ra, rb), Math.max(ra, rb));
  const u = { x: dx / length, y: dy / length };
  const n = { x: -u.y, y: u.x };
  const cap = (center: Pt, r: number, from: Pt, dir: Pt): Seg[] => {
    // Half circle from center + from·r through center + dir·r to center − from·r, as two quarter cubics.
    const p0 = add(center, mul(from, r));
    const mid = add(center, mul(dir, r));
    const p1 = add(center, mul(from, -r));
    return [
      { op: 'C', c1: add(p0, mul(dir, r * KAPPA)), c2: add(mid, mul(from, r * KAPPA)), p: mid },
      { op: 'C', c1: add(mid, mul(from, -r * KAPPA)), c2: add(p1, mul(dir, r * KAPPA)), p: p1 },
    ];
  };
  return [
    { op: 'M', p: add(a, mul(n, ra)) },
    { op: 'L', p: add(b, mul(n, rb)) },
    ...cap(b, rb, n, u),
    { op: 'L', p: add(a, mul(n, -ra)) },
    ...cap(a, ra, mul(n, -1), mul(u, -1)),
    { op: 'Z' },
  ];
}

/** Closed polygon with every corner rounded by up to `radius` (cubic corners). */
export function roundedPoly(points: readonly Pt[], radius: number): Seg[] {
  const count = points.length;
  const out: Seg[] = [];
  for (let i = 0; i < count; i++) {
    const prev = points[(i + count - 1) % count];
    const cur = points[i];
    const next = points[(i + 1) % count];
    const toPrev = { x: prev.x - cur.x, y: prev.y - cur.y };
    const toNext = { x: next.x - cur.x, y: next.y - cur.y };
    const lp = Math.hypot(toPrev.x, toPrev.y) || 1;
    const ln = Math.hypot(toNext.x, toNext.y) || 1;
    const r = Math.min(radius, lp / 2, ln / 2);
    const start = add(cur, mul(toPrev, r / lp));
    const end = add(cur, mul(toNext, r / ln));
    out.push(i === 0 ? { op: 'M', p: start } : { op: 'L', p: start });
    out.push({ op: 'C', c1: add(start, mul(toPrev, (-r * KAPPA) / lp)), c2: add(end, mul(toNext, (-r * KAPPA) / ln)), p: end });
  }
  out.push({ op: 'Z' });
  return out;
}

/** Smooth closed blob through the points (Catmull-Rom converted to cubics), for hair and soft shapes. */
export function blob(points: readonly Pt[], tension = 1): Seg[] {
  const count = points.length;
  const out: Seg[] = [{ op: 'M', p: points[0] }];
  for (let i = 0; i < count; i++) {
    const p0 = points[(i + count - 1) % count];
    const p1 = points[i];
    const p2 = points[(i + 1) % count];
    const p3 = points[(i + 2) % count];
    const k = tension / 6;
    out.push({ op: 'C', c1: { x: p1.x + (p2.x - p0.x) * k, y: p1.y + (p2.y - p0.y) * k }, c2: { x: p2.x - (p3.x - p1.x) * k, y: p2.y - (p3.y - p1.y) * k }, p: p2 });
  }
  out.push({ op: 'Z' });
  return out;
}

/** Open smooth curve through the points (Catmull-Rom), e.g. a cable or a brow arc drawn as a stroke. */
export function curve(points: readonly Pt[], tension = 1): Seg[] {
  const out: Seg[] = [{ op: 'M', p: points[0] }];
  for (let i = 0; i < points.length - 1; i++) {
    const p0 = points[Math.max(0, i - 1)];
    const p1 = points[i];
    const p2 = points[i + 1];
    const p3 = points[Math.min(points.length - 1, i + 2)];
    const k = tension / 6;
    out.push({ op: 'C', c1: { x: p1.x + (p2.x - p0.x) * k, y: p1.y + (p2.y - p0.y) * k }, c2: { x: p2.x - (p3.x - p1.x) * k, y: p2.y - (p3.y - p1.y) * k }, p: p2 });
  }
  return out;
}

// ---------------------------------------------------------------- colors

const clamp01 = (v: number) => Math.min(1, Math.max(0, v));

/** `#RRGGBB` mixed toward `b` by t (0 = a), opaque. */
export function mixHex(a: string, b: string, t: number): string {
  const k = clamp01(t);
  const ch = (hex: string, i: number) => Number.parseInt(hex.slice(1 + i * 2, 3 + i * 2), 16);
  const out = [0, 1, 2].map((i) => Math.round(ch(a, i) + (ch(b, i) - ch(a, i)) * k).toString(16).padStart(2, '0'));
  return `#${out.join('')}`.toUpperCase();
}
