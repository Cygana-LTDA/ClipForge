/**
 * Drawing progress and stroke styles of the `diagram.*` elements (pure, no
 * React). A drawing is a list of polylines drawn one after the other; the
 * progress (0..1) is shared by length, so the pencil moves at a steady speed
 * across all of them. Everything is a function of the frame.
 */

import { Easing } from '../../time/easing.ts';
import { interpolate } from '../../time/interpolate.ts';
import { arrowWings, dashPolyline, pointOnPolyline, polylineLength, truncatePolyline, type PointOn, type Pt } from './path.ts';

/** Minimum stroke of the layout lint (`lint.stroke.too_thin`): every diagram stroke stays at or above it. */
export const MIN_STROKE = 3;

export const LINE_STYLES = ['solid', 'dashed', 'dotted'] as const;
export type LineStyle = (typeof LINE_STYLES)[number];

export const DIAGRAM_FONTS = ['hand', 'mono', 'display', 'body'] as const;
export type DiagramFont = (typeof DIAGRAM_FONTS)[number];

/** The pace of a line being drawn: slower at the end, the same all the way, or slower at both ends. */
export const DRAW_EASINGS = ['ease-out', 'linear', 'ease-in-out'] as const;
export type DrawEasing = (typeof DRAW_EASINGS)[number];
const PACES = { 'ease-out': Easing.out(Easing.cubic), linear: Easing.linear, 'ease-in-out': Easing.inOut(Easing.cubic) };

/** Draw progress 0..1 of `frame` over `drawFrames`; `drawFrames` 0 is a static drawing. */
export function drawProgress(frame: number, drawFrames: number, easing: DrawEasing = 'ease-out'): number {
  if (frame < 0) return 0;
  if (drawFrames <= 0) return 1;
  return interpolate(frame, [0, drawFrames], [0, 1], { easing: PACES[easing] });
}

/** Linear ramp 0..1 of `value` between `from` and `to` (from < to): fade-ins keyed to a draw progress or a frame. */
export function ramp(value: number, from: number, to: number): number {
  return interpolate(value, [from, to], [0, 1]);
}

export interface Sequence {
  /** The strokes as far as they are drawn (partial last stroke included). */
  strokes: Pt[][];
  /** Pencil tip: where the line being drawn ends now (the last point once finished); null before the start. */
  head: PointOn | null;
  /** All the strokes are fully drawn. */
  done: boolean;
  /** Total length of all strokes, px. */
  length: number;
}

/** Draws `strokes` one after the other, `progress` of their total length. */
export function drawSequence(strokes: readonly (readonly Pt[])[], progress: number): Sequence {
  const length = strokes.reduce((sum, s) => sum + polylineLength(s), 0);
  const target = Math.max(0, Math.min(1, progress)) * length;
  const drawn: Pt[][] = [];
  let head: PointOn | null = null;
  let walked = 0;
  for (const stroke of strokes) {
    const strokeLength = polylineLength(stroke);
    if (target <= walked) break;
    const take = Math.min(strokeLength, target - walked);
    drawn.push(truncatePolyline(stroke, take));
    head = pointOnPolyline(stroke, take);
    walked += strokeLength;
  }
  return { strokes: drawn, head: target <= 0 ? null : head, done: progress >= 1 || length === 0, length };
}

/** One stroke drawn over a frame range, for drawings made of many timed strokes. */
export interface DrawEvent {
  start: number;
  frames: number;
  path: readonly Pt[];
}

/**
 * Pencil tip of a drawing made of timed strokes: the end of the stroke that
 * started last at or before `frame` (the last point once it finished); null
 * before the first stroke starts. Ties go to the later event in the list.
 */
export function headOfLatest(events: readonly DrawEvent[], frame: number): PointOn | null {
  let latest: DrawEvent | null = null;
  for (const event of events) if (frame >= event.start && (latest === null || event.start >= latest.start)) latest = event;
  if (!latest || latest.path.length === 0) return null;
  return pointOnPolyline(latest.path, drawProgress(frame - latest.start, latest.frames) * polylineLength(latest.path));
}

/** Dash lengths of a line style, scaled by the stroke width (dotted = round dots one gap apart). */
export function dashPattern(style: LineStyle, width: number): { dash: number; gap: number } | null {
  if (style === 'dashed') return { dash: Math.round(width * 3.6) + 6, gap: Math.round(width * 2.4) + 4 };
  if (style === 'dotted') return { dash: 0.01, gap: Math.round(width * 2.2) + 4 };
  return null;
}

/** Applies a line style to already-truncated strokes: solid keeps them, dashed/dotted cut them into dashes. */
export function styleStrokes(strokes: readonly (readonly Pt[])[], style: LineStyle, width: number): Pt[][] {
  const pattern = dashPattern(style, width);
  if (!pattern) return strokes.map((s) => s.map((p) => ({ x: p.x, y: p.y })));
  return strokes.flatMap((s) => dashPolyline(s, pattern.dash, pattern.gap, polylineLength(s)));
}

/** Arrowhead length for a stroke width. */
export function arrowSize(width: number): number {
  return Math.max(22, Math.round(width * 4.6));
}

/**
 * Arrowhead that rides the tip of a line being drawn: appears with the first
 * drawn pixel and stays at the end. `null` while nothing is drawn.
 */
export function tipArrow(points: readonly Pt[], progress: number, width: number): Pt[] | null {
  const total = polylineLength(points);
  if (!(progress > 0) || total === 0) return null;
  const tip = pointOnPolyline(points, Math.min(1, progress) * total);
  return arrowWings(tip, arrowSize(width));
}

/** Arrowhead at the start of a line (pointing backwards), once drawing began. */
export function startArrow(points: readonly Pt[], progress: number, width: number): Pt[] | null {
  if (!(progress > 0) || points.length < 2) return null;
  const first = pointOnPolyline(points, 0);
  return arrowWings({ x: first.x, y: first.y, angle: first.angle + Math.PI }, arrowSize(width));
}
