/**
 * Pure math of the DataLineChart (docs/index.html#animacao-catalogo, DataSound): where
 * the head is at a frame, what part of the series is drawn, and the Y scale
 * that rescales so the peaks reach the top. No React, no DOM: tested in Node.
 *
 * Time model (8.4 item 2): the head moves with LINEAR time in x. At draw
 * progress p in [0, 1], the head is at x0 + p·(xN − x0), whatever the spacing
 * of the points; the value is the series evaluated there (linear or step).
 */

export type Curve = 'linear' | 'step';
export type Point = readonly [number, number];

/** Index of the last point with x <= value (points sorted by x, at least one). */
function lastAtOrBefore(points: readonly Point[], x: number): number {
  let lo = 0;
  let hi = points.length - 1;
  if (x < points[0][0]) return -1;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (points[mid][0] <= x) lo = mid;
    else hi = mid - 1;
  }
  return lo;
}

/**
 * Series value at x. Outside the series it holds the first/last value.
 * `step`: the value of the last point at or before x (records hold until
 * broken). `linear`: straight line between neighbours.
 */
export function valueAt(points: readonly Point[], x: number, curve: Curve): number {
  const i = lastAtOrBefore(points, x);
  if (i < 0) return points[0][1];
  if (i >= points.length - 1 || curve === 'step') return points[i][1];
  const [x0, y0] = points[i];
  const [x1, y1] = points[i + 1];
  return y0 + ((x - x0) / (x1 - x0)) * (y1 - y0);
}

/**
 * Draw progress at a frame: 0 on frame 0, 1 on frame `duration − 1 − hold`
 * and after (the last `hold` frames show the finished line before the cut).
 */
export function drawProgress(frame: number, durationInFrames: number, holdFrames: number): number {
  const drawFrames = Math.max(1, durationInFrames - 1 - Math.max(0, holdFrames));
  return Math.min(1, Math.max(0, frame / drawFrames));
}

/** x of the head at progress p (linear time in x). */
export function headX(points: readonly Point[], progress: number): number {
  const x0 = points[0][0];
  const xN = points[points.length - 1][0];
  const p = Math.min(1, Math.max(0, progress));
  // At p = 1 return the exact last x (no floating drift in the counters).
  return p >= 1 ? xN : x0 + p * (xN - x0);
}

/**
 * Vertices of the drawn part, up to and including the head. `step` adds the
 * corner of each riser (horizontal first, then vertical), so the polyline is
 * the staircase itself.
 */
export function visiblePolyline(points: readonly Point[], head: number, curve: Curve): [number, number][] {
  const out: [number, number][] = [];
  const last = lastAtOrBefore(points, head);
  if (last < 0) return [[points[0][0], points[0][1]]];
  for (let i = 0; i <= last; i++) {
    const [x, y] = points[i];
    if (curve === 'step' && i > 0) out.push([x, points[i - 1][1]]);
    out.push([x, y]);
  }
  const headValue = valueAt(points, head, curve);
  if (head > points[last][0]) out.push([head, headValue]);
  return out;
}

/** Min and max of the drawn part (all vertices up to the head, head included). */
export function visibleExtent(points: readonly Point[], head: number, curve: Curve): { min: number; max: number } {
  let min = Infinity;
  let max = -Infinity;
  const last = lastAtOrBefore(points, head);
  for (let i = 0; i <= Math.max(0, last); i++) {
    const y = points[i][1];
    if (y < min) min = y;
    if (y > max) max = y;
  }
  const value = valueAt(points, head, curve);
  return { min: Math.min(min, value), max: Math.max(max, value) };
}

export interface ScaleOptions {
  curve: Curve;
  durationInFrames: number;
  holdFrames: number;
  /**
   * Frames of look-ahead averaged into the scale. The running max only grows,
   * so averaging the NEXT frames' targets keeps the scale at or above the
   * visible peak (the line never leaves the top) while turning a jump (a step
   * record, a spike) into a ramp of this many frames.
   */
  lookahead: number;
}

/**
 * Y domain at a frame: [min(0, smoothed running min), smoothed running max].
 * The baseline stays at zero for positive data (the classic DataSound look:
 * a peak reaches the top and everything before it compresses down); negative
 * data extends the domain below zero. A flat domain gets a unit of height so
 * the mapping never divides by zero.
 *
 * Pure function of the frame: it re-evaluates the look-ahead window every
 * time instead of carrying state from the previous frame.
 */
export function yDomainAt(points: readonly Point[], frame: number, options: ScaleOptions): { min: number; max: number } {
  const lastFrame = options.durationInFrames - 1;
  const window = Math.max(0, Math.floor(options.lookahead));
  let sumMax = 0;
  let sumMin = 0;
  for (let k = 0; k <= window; k++) {
    const f = Math.min(lastFrame, Math.max(0, frame + k));
    const head = headX(points, drawProgress(f, options.durationInFrames, options.holdFrames));
    const extent = visibleExtent(points, head, options.curve);
    sumMax += extent.max;
    sumMin += extent.min;
  }
  const max = sumMax / (window + 1);
  const min = Math.min(0, sumMin / (window + 1));
  if (max - min > 0) return { min, max: Math.max(max, 0) };
  const span = Math.abs(min) > 0 ? Math.abs(min) : 1;
  return { min, max: min + span };
}

/**
 * "Nice" ticks inside [from, to]: a step of 1, 2, 2.5 or 5 × 10^k chosen so
 * there are about `target` ticks. Used for the year axis (1800–2025 → every
 * 50 years).
 */
export function niceTicks(from: number, to: number, target = 5): number[] {
  const span = to - from;
  if (!(span > 0) || target < 1) return [];
  const raw = span / target;
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((s) => s >= raw) ?? 10 * power;
  const ticks: number[] = [];
  // Integer multiples (k·step) avoid accumulated floating error.
  for (let k = Math.ceil(from / step); k * step <= to + step * 1e-9; k++) {
    ticks.push(Number((k * step).toPrecision(12)));
  }
  return ticks;
}

export interface PlotBox {
  left: number;
  right: number;
  top: number;
  bottom: number;
}

/** Maps a data point to plot pixels (y grows downwards). */
export function project(box: PlotBox, xRange: { min: number; max: number }, yDomain: { min: number; max: number }) {
  const xSpan = xRange.max - xRange.min || 1;
  const ySpan = yDomain.max - yDomain.min || 1;
  return {
    x: (x: number) => box.left + ((x - xRange.min) / xSpan) * (box.right - box.left),
    y: (y: number) => box.bottom - ((y - yDomain.min) / ySpan) * (box.bottom - box.top),
  };
}

/** SVG path data with 2 decimals (stable text: the same frame gives the same bytes). */
export function pathData(vertices: readonly (readonly [number, number])[]): string {
  return vertices.map(([x, y], i) => `${i === 0 ? 'M' : 'L'}${x.toFixed(2)} ${y.toFixed(2)}`).join('');
}
