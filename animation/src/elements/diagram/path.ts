/**
 * Pure stroke geometry shared by the `diagram.*` elements and the "Lousa dev"
 * template (no React, no DOM).
 *
 * Every drawn line is a POLYLINE: a list of points in px of the document's screen. Curves
 * (Bezier, ellipses, rounded corners) are sampled into points once, and the
 * "draw progress" of a line is a truncation of that polyline at a length.
 * That keeps the drawing a pure function of the frame without `getTotalLength`
 * (a DOM measurement) and without `stroke-dashoffset` tricks, which cannot
 * combine with a dashed pattern. Dashes are generated as separate sub-paths.
 *
 * Determinism: only arithmetic and `random(seed)`; coordinates are rounded to
 * 2 decimals when serialized so path data is identical on every machine.
 */

import { random } from '../../time/random.ts';

export interface Pt {
  x: number;
  y: number;
}

/** A point on a polyline with the direction of travel there, in radians. */
export interface PointOn extends Pt {
  angle: number;
}

export function polylineLength(points: readonly Pt[]): number {
  let total = 0;
  for (let i = 1; i < points.length; i++) total += Math.hypot(points[i].x - points[i - 1].x, points[i].y - points[i - 1].y);
  return total;
}

/** Point and direction at `length` px from the start (clamped to the ends). A single point has angle 0. */
export function pointOnPolyline(points: readonly Pt[], length: number): PointOn {
  if (points.length === 0) return { x: 0, y: 0, angle: 0 };
  if (points.length === 1) return { x: points[0].x, y: points[0].y, angle: 0 };
  let remaining = Math.max(0, length);
  for (let i = 1; i < points.length; i++) {
    const a = points[i - 1];
    const b = points[i];
    const segment = Math.hypot(b.x - a.x, b.y - a.y);
    if (segment === 0) continue;
    if (remaining <= segment || i === points.length - 1) {
      const t = Math.min(1, remaining / segment);
      return { x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t, angle: Math.atan2(b.y - a.y, b.x - a.x) };
    }
    remaining -= segment;
  }
  const last = points[points.length - 1];
  return { x: last.x, y: last.y, angle: 0 };
}

/** The first `length` px of the polyline (empty when `length` <= 0; the whole line when it exceeds it). */
export function truncatePolyline(points: readonly Pt[], length: number): Pt[] {
  if (points.length === 0 || length <= 0) return [];
  const total = polylineLength(points);
  if (length >= total) return points.map((p) => ({ x: p.x, y: p.y }));
  const out: Pt[] = [{ x: points[0].x, y: points[0].y }];
  let remaining = length;
  for (let i = 1; i < points.length; i++) {
    const a = points[i - 1];
    const b = points[i];
    const segment = Math.hypot(b.x - a.x, b.y - a.y);
    if (remaining >= segment) {
      out.push({ x: b.x, y: b.y });
      remaining -= segment;
      if (remaining === 0) break;
      continue;
    }
    const t = remaining / segment;
    out.push({ x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t });
    break;
  }
  return out;
}

/**
 * Dashes of the polyline from its start up to `upTo` px: sub-polylines of
 * `dash` px separated by `gap` px (the last one may be cut by `upTo`). The
 * pattern phase starts at the beginning of the line, so a growing line keeps
 * the dashes already drawn exactly where they were.
 */
export function dashPolyline(points: readonly Pt[], dash: number, gap: number, upTo: number): Pt[][] {
  const limit = Math.min(upTo, polylineLength(points));
  const out: Pt[][] = [];
  if (!(dash > 0) || limit <= 0) return out;
  const period = dash + Math.max(0, gap);
  for (let start = 0; start < limit; start += period) {
    const end = Math.min(start + dash, limit);
    const piece = sliceByLength(points, start, end);
    if (piece.length >= 2) out.push(piece);
  }
  return out;
}

/** Sub-polyline between two lengths along the line. */
export function sliceByLength(points: readonly Pt[], from: number, to: number): Pt[] {
  if (!(to > from)) return [];
  const head = truncatePolyline(points, to);
  if (head.length === 0) return [];
  const start = pointOnPolyline(points, from);
  // Drop the vertices of `head` that lie before `from`, then start at the exact point.
  const out: Pt[] = [{ x: start.x, y: start.y }];
  let walked = 0;
  for (let i = 1; i < head.length; i++) {
    walked += Math.hypot(head[i].x - head[i - 1].x, head[i].y - head[i - 1].y);
    if (walked > from + 1e-9) out.push({ x: head[i].x, y: head[i].y });
  }
  return out;
}

/** Inserts points so no segment is longer than `step` px (curves keep their shape; straight lines can then be jittered). */
export function resample(points: readonly Pt[], step: number): Pt[] {
  if (points.length < 2 || !(step > 0)) return points.map((p) => ({ x: p.x, y: p.y }));
  const out: Pt[] = [{ x: points[0].x, y: points[0].y }];
  for (let i = 1; i < points.length; i++) {
    const a = points[i - 1];
    const b = points[i];
    const pieces = Math.max(1, Math.ceil(Math.hypot(b.x - a.x, b.y - a.y) / step));
    for (let k = 1; k <= pieces; k++) out.push({ x: a.x + ((b.x - a.x) * k) / pieces, y: a.y + ((b.y - a.y) * k) / pieces });
  }
  return out;
}

/**
 * Hand-drawn wobble: moves every point `amplitude` px at most, perpendicular
 * to the line, by `random(seed:index)`. The two ends move less so a connector
 * still lands on its target. Same seed, same wobble, on every frame.
 */
export function jitter(points: readonly Pt[], amplitude: number, seed: string | number): Pt[] {
  if (!(amplitude > 0) || points.length < 2) return points.map((p) => ({ x: p.x, y: p.y }));
  return points.map((p, i) => {
    const before = points[Math.max(0, i - 1)];
    const after = points[Math.min(points.length - 1, i + 1)];
    const angle = Math.atan2(after.y - before.y, after.x - before.x) + Math.PI / 2;
    const end = i === 0 || i === points.length - 1 ? 0.35 : 1;
    const offset = (random(`${seed}:${i}`) * 2 - 1) * amplitude * end;
    return { x: p.x + Math.cos(angle) * offset, y: p.y + Math.sin(angle) * offset };
  });
}

export function quadraticPoints(p0: Pt, c: Pt, p1: Pt, samples = 40): Pt[] {
  const out: Pt[] = [];
  for (let i = 0; i <= samples; i++) {
    const t = i / samples;
    const u = 1 - t;
    out.push({ x: u * u * p0.x + 2 * u * t * c.x + t * t * p1.x, y: u * u * p0.y + 2 * u * t * c.y + t * t * p1.y });
  }
  return out;
}

export function cubicPoints(p0: Pt, c1: Pt, c2: Pt, p1: Pt, samples = 24): Pt[] {
  const out: Pt[] = [];
  for (let i = 0; i <= samples; i++) {
    const t = i / samples;
    const u = 1 - t;
    out.push({
      x: u * u * u * p0.x + 3 * u * u * t * c1.x + 3 * u * t * t * c2.x + t * t * t * p1.x,
      y: u * u * u * p0.y + 3 * u * u * t * c1.y + 3 * u * t * t * c2.y + t * t * t * p1.y,
    });
  }
  return out;
}

/** Points of an elliptical arc from `startAngle`, sweeping `sweep` radians (SVG orientation: y grows downward). */
export function ellipsePoints(cx: number, cy: number, rx: number, ry: number, startAngle: number, sweep: number, samples = 48): Pt[] {
  const out: Pt[] = [];
  for (let i = 0; i <= samples; i++) {
    const a = startAngle + (sweep * i) / samples;
    out.push({ x: cx + rx * Math.cos(a), y: cy + ry * Math.sin(a) });
  }
  return out;
}

/** Closed rounded rectangle, starting at the top-left corner's end of the top edge, clockwise. */
export function roundedRectPoints(x: number, y: number, w: number, h: number, radius: number, cornerSamples = 6): Pt[] {
  const r = Math.max(0, Math.min(radius, w / 2, h / 2));
  if (r === 0) {
    return [
      { x, y },
      { x: x + w, y },
      { x: x + w, y: y + h },
      { x, y: y + h },
      { x, y },
    ];
  }
  const corner = (cx: number, cy: number, start: number) => ellipsePoints(cx, cy, r, r, start, Math.PI / 2, cornerSamples);
  const out: Pt[] = [
    ...corner(x + r, y + r, Math.PI),
    ...corner(x + w - r, y + r, -Math.PI / 2),
    ...corner(x + w - r, y + h - r, 0),
    ...corner(x + r, y + h - r, Math.PI / 2),
  ];
  out.push({ x: out[0].x, y: out[0].y });
  return out;
}

/** Arrowhead wings around a tip: [wingA, tip, wingB], opening backwards from the travel `angle`. */
export function arrowWings(tip: PointOn, size: number, spread = (Math.PI * 5) / 6): Pt[] {
  const wing = (turn: number): Pt => ({ x: tip.x + Math.cos(tip.angle + turn) * size, y: tip.y + Math.sin(tip.angle + turn) * size });
  return [wing(spread), { x: tip.x, y: tip.y }, wing(-spread)];
}

const round2 = (value: number) => (Math.round(value * 100) / 100).toFixed(2);

/** SVG path data for polylines (one `M ... L ...` sub-path each); '' when there is nothing to draw. */
export function toPathData(strokes: readonly (readonly Pt[])[]): string {
  const parts: string[] = [];
  for (const stroke of strokes) {
    if (stroke.length < 2) continue;
    parts.push(`M${round2(stroke[0].x)} ${round2(stroke[0].y)}` + stroke.slice(1).map((p) => `L${round2(p.x)} ${round2(p.y)}`).join(''));
  }
  return parts.join('');
}

export function translate(points: readonly Pt[], dx: number, dy: number): Pt[] {
  return points.map((p) => ({ x: p.x + dx, y: p.y + dy }));
}

export function rotate(points: readonly Pt[], angle: number, about: Pt = { x: 0, y: 0 }): Pt[] {
  const cos = Math.cos(angle);
  const sin = Math.sin(angle);
  return points.map((p) => ({ x: about.x + (p.x - about.x) * cos - (p.y - about.y) * sin, y: about.y + (p.x - about.x) * sin + (p.y - about.y) * cos }));
}
