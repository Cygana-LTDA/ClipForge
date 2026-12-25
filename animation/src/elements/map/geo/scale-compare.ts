/**
 * Geometry of data.scale-compare (pure): countries drawn at the SAME scale,
 * each in an azimuthal equal-area projection centered on its own mainland
 * (true relative areas, no Mercator inflation), side by side from the
 * smallest to the largest on one baseline, and the camera of the pull-back.
 *
 * World units: projection scale REFERENCE_SCALE, i.e. 1 radian of the globe =
 * 1000 units. The camera maps world units to frame pixels.
 */

import { geoAzimuthalEqualArea, geoCentroid } from 'd3-geo';
import { countryFeature } from './atlas.ts';
import { mainland, projectedArea, projectedBounds, projectedPath, type Box } from './projection.ts';

export const REFERENCE_SCALE = 1000;

export interface CompareShape {
  code: string;
  /** Index in the props list. */
  index: number;
  /** Path in world units, already translated to its slot in the row. */
  d: string;
  bounds: Box;
  /** Projected area in world units² (mainland), for ordering. */
  area: number;
}

export interface CompareLayout {
  /** Sorted from the smallest to the largest. */
  shapes: CompareShape[];
  row: Box;
}

/** Space between shapes, as a fraction of the tallest one. */
const GAP = 0.08;

/**
 * Shapes of `codes` at one scale, left to right by increasing area, bottoms on y = 0. `slots` (world units, in the
 * order of `codes`) is the least room each one takes in the row, centered in it: it opens space for the labels of
 * small countries and never changes the scale of a shape against another.
 */
export function compareLayout(codes: readonly string[], slots?: readonly number[]): CompareLayout {
  const raw = codes.map((code, index) => {
    const main = mainland(countryFeature(code));
    const [lon, lat] = geoCentroid(main);
    const projection = geoAzimuthalEqualArea().rotate([-lon, -lat]).scale(REFERENCE_SCALE).translate([0, 0]).precision(0.2);
    return { code, index, projection, main, area: projectedArea(projection, main), bounds: projectedBounds(projection, main) };
  });
  raw.sort((a, b) => a.area - b.area || a.index - b.index);
  const tallest = Math.max(...raw.map((r) => r.bounds.bottom - r.bounds.top));
  const gap = tallest * GAP;
  let cursor = 0;
  const shapes: CompareShape[] = raw.map((r) => {
    const width = r.bounds.right - r.bounds.left;
    const slot = Math.max(width, slots?.[r.index] ?? 0);
    const left = cursor + (slot - width) / 2;
    const dx = left - r.bounds.left;
    const dy = -r.bounds.bottom;
    r.projection.translate([dx, dy]);
    const bounds = { left, right: left + width, top: r.bounds.top + dy, bottom: 0 };
    cursor += slot + gap;
    return { code: r.code, index: r.index, d: projectedPath(r.projection, r.main), bounds, area: r.area };
  });
  return { shapes, row: { left: 0, right: cursor - gap, top: -tallest, bottom: 0 } };
}

/**
 * Row where every label fits under its own country when the camera is at the end: finds the largest zoom at which the
 * row, with each slot at least `labels[i]` px wide, still fits `width` × `height` px, and lays the row out for it.
 */
export function labeledLayout(codes: readonly string[], labels: readonly number[], width: number, height: number): CompareLayout {
  const plain = compareLayout(codes);
  const tallest = plain.row.bottom - plain.row.top;
  const rowWidth = (zoom: number) =>
    plain.shapes.reduce((sum, s) => sum + Math.max((s.bounds.right - s.bounds.left) * zoom, labels[s.index]), tallest * GAP * zoom * (codes.length - 1));
  let low = 0;
  let high = height / tallest;
  if (rowWidth(high) <= width) low = high;
  // A fixed number of steps, not a tolerance: the same row on every machine.
  else for (let i = 0; i < 40; i++) {
    const middle = (low + high) / 2;
    if (rowWidth(middle) <= width) low = middle;
    else high = middle;
  }
  // Labels alone wider than the row: keep the plain one instead of shrinking the countries to nothing.
  return low < 1e-6 ? plain : compareLayout(codes, labels.map((px) => px / low));
}

export interface Camera {
  zoom: number;
  /** World point shown at the center of the box. */
  cx: number;
  cy: number;
}

/** Camera that fits `target` (world units) into `fraction` of the box. */
export function fitCamera(target: Box, box: Box, fraction: number): Camera {
  const zoom = Math.min(((box.right - box.left) * fraction) / Math.max(1e-6, target.right - target.left), ((box.bottom - box.top) * fraction) / Math.max(1e-6, target.bottom - target.top));
  return { zoom, cx: (target.left + target.right) / 2, cy: (target.top + target.bottom) / 2 };
}

/** World → frame pixels under `camera` centered in `box`. */
export function toScreen(camera: Camera, box: Box, x: number, y: number): [number, number] {
  return [(box.left + box.right) / 2 + (x - camera.cx) * camera.zoom, (box.top + box.bottom) / 2 + (y - camera.cy) * camera.zoom];
}

/** SVG transform of the world group under `camera`. */
export function cameraTransform(camera: Camera, box: Box): string {
  const [tx, ty] = toScreen(camera, box, 0, 0);
  return `translate(${round(tx)} ${round(ty)}) scale(${round(camera.zoom, 5)})`;
}

/**
 * Camera of the pull-back at zoom `zoom` (between the start and end zooms):
 * the center moves from the start center to the end center in step with the
 * log of the zoom, so the smallest shape stays in view while the others come in.
 */
export function pullBackCamera(start: Camera, end: Camera, zoom: number): Camera {
  const span = Math.log(end.zoom) - Math.log(start.zoom);
  const t = span === 0 ? 1 : Math.min(1, Math.max(0, (Math.log(zoom) - Math.log(start.zoom)) / span));
  return { zoom, cx: start.cx + (end.cx - start.cx) * t, cy: start.cy + (end.cy - start.cy) * t };
}

function round(value: number, digits = 2): number {
  const k = 10 ** digits;
  return Math.round(value * k) / k;
}
