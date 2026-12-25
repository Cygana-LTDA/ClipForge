/**
 * Minimal local typings of the map dependencies (d3-geo 3.1.2,
 * topojson-client 3.1.0, world-atlas 2.0.2): the packages ship no types and
 * no `@types/*` package was authorized for F5. Only what src/elements/map
 * uses is declared; widen it here when a new function is needed.
 */

declare module 'd3-geo' {
  export type Position = [number, number];
  export interface GeoGeometry {
    type: string;
    coordinates?: unknown;
    geometries?: GeoGeometry[];
  }
  export interface GeoFeature {
    type: 'Feature';
    id?: string;
    properties: Record<string, unknown> | null;
    geometry: GeoGeometry;
  }
  export interface GeoFeatureCollection {
    type: 'FeatureCollection';
    features: GeoFeature[];
  }
  export type GeoObject = GeoFeature | GeoFeatureCollection | GeoGeometry;

  export interface GeoProjection {
    (point: Position): Position | null;
    invert?(point: Position): Position | null;
    rotate(): [number, number, number];
    rotate(angles: [number, number] | [number, number, number]): this;
    center(): Position;
    center(point: Position): this;
    scale(): number;
    scale(k: number): this;
    translate(): Position;
    translate(point: Position): this;
    precision(value: number): this;
    fitExtent(extent: [Position, Position], object: GeoObject): this;
    fitSize(size: Position, object: GeoObject): this;
    clipExtent(extent: [Position, Position] | null): this;
  }

  export interface GeoContext {
    moveTo(x: number, y: number): void;
    lineTo(x: number, y: number): void;
    closePath(): void;
    arc(x: number, y: number, r: number, a0: number, a1: number): void;
  }

  export interface GeoPath {
    (object: GeoObject): string | null;
    bounds(object: GeoObject): [Position, Position];
    area(object: GeoObject): number;
    centroid(object: GeoObject): Position;
    digits(value: number): this;
    context(context: GeoContext | null): this;
  }

  export function geoPath(projection?: GeoProjection | null, context?: GeoContext | null): GeoPath;
  export function geoEqualEarth(): GeoProjection;
  export function geoNaturalEarth1(): GeoProjection;
  export function geoMercator(): GeoProjection;
  export function geoAzimuthalEqualArea(): GeoProjection;
  export function geoCentroid(object: GeoObject): Position;
  export function geoArea(object: GeoObject): number;
  export function geoDistance(a: Position, b: Position): number;
  export function geoInterpolate(a: Position, b: Position): (share: number) => Position;
  export function geoBounds(object: GeoObject): [Position, Position];
}

declare module 'topojson-client' {
  import type { GeoFeature, GeoFeatureCollection, GeoGeometry } from 'd3-geo';
  export function feature(topology: unknown, object: unknown): GeoFeature | GeoFeatureCollection;
  export function merge(topology: unknown, objects: unknown[]): GeoGeometry;
  export function mesh(topology: unknown, object?: unknown, filter?: (a: unknown, b: unknown) => boolean): GeoGeometry;
}

declare module 'world-atlas/countries-110m.json' {
  const topology: {
    type: 'Topology';
    objects: {
      countries: { type: 'GeometryCollection'; geometries: { type: string; id?: string; properties: { name: string }; arcs: unknown }[] };
      land: unknown;
    };
    arcs: unknown;
    bbox?: number[];
    transform?: unknown;
  };
  export default topology;
}
