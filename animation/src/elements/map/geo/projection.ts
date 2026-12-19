/// <reference path="./vendor.d.ts" />
/**
 * Pure map geometry (no React, no DOM): projections fitted to a pixel box,
 * SVG paths, projected rings, bounds and point-in-polygon. Everything here is
 * a function of props only, never of the frame: the projection is FIXED for
 * the whole element (docs/index.html#animacao-catalogo "Mapas"), so a reveal or a
 * morph only changes colors, opacities and clips, never where a border is.
 *
 * Determinism: d3-geo is plain floating-point math (no clock, no randomness,
 * no timers); paths are rounded to 1 decimal so the SVG text is stable.
 */

import { geoAzimuthalEqualArea, geoArea, geoCentroid, geoEqualEarth, geoMercator, geoNaturalEarth1, geoPath } from 'd3-geo';
import type { GeoFeature, GeoGeometry, GeoObject, GeoProjection, Position } from 'd3-geo';
import { countryFeature } from './atlas.ts';
import { PROJECTIONS, type Box, type ProjectionKind } from '../shared-props.ts';

export { PROJECTIONS, type Box, type ProjectionKind };

/** Path rounding (decimals); 1 decimal is invisible at 1080 px and keeps paths short. */
export const PATH_DIGITS = 1;

const SPHERE = { type: 'Sphere' } as unknown as GeoGeometry;
// Mercator cannot fit the sphere (the poles are at infinity): the world view fits these latitudes.
const MERCATOR_WORLD = { type: 'MultiPoint', coordinates: [[-180, -58], [180, 78]] } as GeoGeometry;

function baseProjection(kind: ProjectionKind): GeoProjection {
  switch (kind) {
    case 'natural-earth':
      return geoNaturalEarth1();
    case 'mercator':
      return geoMercator();
    case 'azimuthal-equal-area':
      return geoAzimuthalEqualArea();
    default:
      return geoEqualEarth();
  }
}

type Ring = Position[];

function polygonsOf(geometry: GeoGeometry): Ring[][] {
  if (geometry.type === 'Polygon') return [geometry.coordinates as Ring[]];
  if (geometry.type === 'MultiPolygon') return geometry.coordinates as Ring[][];
  return [];
}

/**
 * The largest polygon of a feature (by spherical area): France without French
 * Guiana, the United States without Alaska and Hawaii. Used to FIT a view;
 * the whole feature is still drawn, and parts outside the box are clipped.
 */
export function mainland(feature: GeoFeature): GeoFeature {
  const polygons = polygonsOf(feature.geometry);
  if (polygons.length <= 1) return feature;
  let best = polygons[0];
  let bestArea = -1;
  for (const polygon of polygons) {
    const area = geoArea({ type: 'Polygon', coordinates: polygon } as GeoGeometry);
    if (area > bestArea) {
      best = polygon;
      bestArea = area;
    }
  }
  return { type: 'Feature', properties: null, geometry: { type: 'Polygon', coordinates: best } };
}

/** Mainland features of the focus codes, in code order. */
export function focusFeatures(codes: readonly string[]): GeoFeature[] {
  return codes.map((code) => mainland(countryFeature(code)));
}

/**
 * Projection of `kind` fitted inside `box` (with `padding` px on every side)
 * around the focus countries' mainlands; the whole world when `focus` is
 * empty. Cylindrical projections rotate to the focus longitude (so a country
 * crossing the antimeridian, like Russia, stays in one piece); the azimuthal
 * one is centered on the focus centroid.
 */
export function fitProjection(kind: ProjectionKind, focus: readonly string[], box: Box, padding = 0): GeoProjection {
  const projection = baseProjection(kind).precision(0.2);
  const extent: [Position, Position] = [
    [box.left + padding, box.top + padding],
    [box.right - padding, box.bottom - padding],
  ];
  if (focus.length === 0) {
    // Centered on Europe/Africa (10° E), like most reference world maps.
    projection.rotate([-10, kind === 'azimuthal-equal-area' ? -20 : 0]);
    return projection.fitExtent(extent, kind === 'mercator' ? MERCATOR_WORLD : SPHERE);
  }
  const target = { type: 'FeatureCollection', features: focusFeatures(focus) } as GeoObject;
  const [lon, lat] = geoCentroid(target);
  projection.rotate(kind === 'azimuthal-equal-area' ? [-lon, -lat] : [-lon, 0]);
  return projection.fitExtent(extent, target);
}

/** SVG path data of a geo object under `projection` ('' when nothing is visible). */
export function projectedPath(projection: GeoProjection, object: GeoObject): string {
  return geoPath(projection).digits(PATH_DIGITS)(object) ?? '';
}

/** Pixel bounds of a geo object under `projection`. */
export function projectedBounds(projection: GeoProjection, object: GeoObject): Box {
  const [[left, top], [right, bottom]] = geoPath(projection).bounds(object);
  return { left, top, right, bottom };
}

/** Projected area in px² (holes subtracted). */
export function projectedArea(projection: GeoProjection, object: GeoObject): number {
  return geoPath(projection).area(object);
}

/**
 * Closed rings in pixel space, after d3's clipping and resampling (the same
 * outline the SVG path draws), for point-in-polygon tests.
 */
export function projectedRings(projection: GeoProjection, object: GeoObject): Ring[] {
  const rings: Ring[] = [];
  let current: Ring | null = null;
  geoPath(projection, {
    moveTo(x, y) {
      current = [[x, y]];
      rings.push(current);
    },
    lineTo(x, y) {
      current?.push([x, y]);
    },
    closePath() {
      current = null;
    },
    arc() {
      // Only point geometries produce arcs; countries never do.
    },
  })(object);
  return rings.filter((ring) => ring.length >= 3);
}

/** Even-odd point-in-polygon over all rings (holes and islands handled alike). */
export function pointInRings(x: number, y: number, rings: readonly Ring[]): boolean {
  let inside = false;
  for (const ring of rings) {
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const [xi, yi] = ring[i];
      const [xj, yj] = ring[j];
      if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
    }
  }
  return inside;
}

/** Bounds of pixel rings. */
export function ringsBounds(rings: readonly Ring[]): Box {
  let left = Infinity;
  let top = Infinity;
  let right = -Infinity;
  let bottom = -Infinity;
  for (const ring of rings) {
    for (const [x, y] of ring) {
      if (x < left) left = x;
      if (x > right) right = x;
      if (y < top) top = y;
      if (y > bottom) bottom = y;
    }
  }
  return { left, top, right, bottom };
}

/** True when every point of the rings lies inside `box` (± `tolerance` px). */
export function ringsInside(rings: readonly Ring[], box: Box, tolerance = 0.5): boolean {
  const b = ringsBounds(rings);
  return b.left >= box.left - tolerance && b.right <= box.right + tolerance && b.top >= box.top - tolerance && b.bottom <= box.bottom + tolerance;
}

/**
 * Silhouette of one country as path data inside a `size` × `size` square
 * (azimuthal equal-area on its own mainland), for icons and sprites.
 */
export function silhouettePath(code: string, size: number): string {
  const projection = fitProjection('azimuthal-equal-area', [code], { left: 0, top: 0, right: size, bottom: size });
  return projectedPath(projection, mainland(countryFeature(code)));
}

/**
 * Silhouette of one country at a given azimuthal equal-area `scale`, centered
 * on its mainland centroid at (0, 0): drawn next to a region projected with
 * the same scale, both show their true relative area.
 */
export function trueScaleSilhouette(code: string, scale: number): string {
  const main = mainland(countryFeature(code));
  const [lon, lat] = geoCentroid(main);
  const projection = geoAzimuthalEqualArea().rotate([-lon, -lat]).scale(scale).translate([0, 0]).precision(0.2);
  return projectedPath(projection, main);
}
