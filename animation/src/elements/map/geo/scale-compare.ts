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

/** Shapes of `codes` at one scale, left to right by increasing area, bottoms on y = 0. */
export function compareLayout(codes: readonly string[]): CompareLayout {
  const raw = codes.map((code, index) => {
    const main = mainland(countryFeature(code));
    const [lon, lat] = geoCentroid(main);
    const projection = geoAzimuthalEqualArea().rotate([-lon, -lat]).scale(REFERENCE_SCALE).translate([0, 0]).precision(0.2);
    return { code, index, projection, main, area: projectedArea(projection, main), bounds: projectedBounds(projection, main) };
  });
  raw.sort((a, b) => a.area - b.area || a.index - b.index);
  const tallest = Math.max(...raw.map((r) => r.bounds.bottom - r.bounds.top));
  const gap = tallest * 0.08;
  let cursor = 0;
  const shapes: CompareShape[] = raw.map((r) => {
    const dx = cursor - r.bounds.left;
    const dy = -r.bounds.bottom;
    r.projection.translate([dx, dy]);
    const width = r.bounds.right - r.bounds.left;
    const bounds = { left: cursor, right: cursor + width, top: r.bounds.top + dy, bottom: 0 };
    cursor += width + gap;
    return { code: r.code, index: r.index, d: projectedPath(r.projection, r.main), bounds, area: r.area };
  });
  return { shapes, row: { left: 0, right: cursor - gap, top: -tallest, bottom: 0 } };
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
