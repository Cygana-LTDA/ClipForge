/// <reference path="../geo/vendor.d.ts" />
/**
 * The line of a route over a map, on the screen (pure). It is walked by its length ON THE SCREEN, with the projection the
 * map is drawn with: the points are the ones d3 draws, never read back from the rounded text of a path.
 */
import { geoInterpolate, geoPath } from 'd3-geo';
import type { GeoGeometry, GeoProjection, Position } from 'd3-geo';
import { pathThrough, type MotionPath, type PathPoint } from '../../../time/path.ts';
import { fitProjection, type Framing } from '../geo/projection.ts';
import { boxOf, MAP_FEATHER, type MapBoxProps, type ProjectionKind } from '../shared-props.ts';

export const ROUTE_SHAPES = ['great-circle', 'arc'] as const;
export type RouteShape = (typeof ROUTE_SHAPES)[number];
export const ROUTE_PROGRESS = ['length', 'stops'] as const;

export interface RouteStop {
  lat: number;
  lon: number;
  label?: string;
}

/** What decides where the map and the route are; the rest of the props is looks. */
export interface RouteGeometry extends MapBoxProps {
  projection: ProjectionKind;
  focus?: string[];
  centerLongitude?: number;
  highlights: readonly { code: string }[];
  stops: readonly RouteStop[];
  shape: RouteShape;
  bulge: number;
  progressIn: (typeof ROUTE_PROGRESS)[number];
}

export interface Route {
  projection: GeoProjection;
  path: MotionPath;
  /** Pixels from the start to a value of the progress. */
  length(value: number): number;
  stops: PathPoint[];
}

/** The same view as map.reveal with the same props, so a route may go over one. */
export function routeProjection(props: Pick<RouteGeometry, 'projection' | 'focus' | 'centerLongitude' | 'highlights' | keyof MapBoxProps>, horizontal: boolean): GeoProjection {
  const focus = props.focus ?? [];
  const framing: Framing = !horizontal ? 'mainland' : props.highlights.some(({ code }) => code.toUpperCase() === 'AQ') ? 'globe' : 'islands';
  return fitProjection(props.projection, focus, boxOf(props), horizontal || focus.length > 0 ? MAP_FEATHER : 0, framing, props.centerLongitude);
}

const fail = (message: string): never => {
  throw new Error(`runtime.render_failed: ${message}`);
};

const nameOf = ({ label }: RouteStop, i: number) => (label ? `${i + 1} (${label.replace(/\s+/g, ' ')})` : `${i + 1}`);

/** Points of one leg along the shortest way on the globe, as d3 draws it; null when the border of the map cuts it in two. */
function globeLeg(projection: GeoProjection, from: Position, to: Position): PathPoint[] | null {
  const pieces: PathPoint[][] = [];
  geoPath(projection, {
    moveTo: (x, y) => void pieces.push([{ x, y }]),
    lineTo: (x, y) => void pieces[pieces.length - 1].push({ x, y }),
    closePath: () => {},
    arc: () => {},
  })({ type: 'LineString', coordinates: [from, to] } as GeoGeometry);
  return pieces.length === 1 && pieces[0].length > 1 ? pieces[0] : null;
}

const ARC_SAMPLES = 128;

/** A curve on the screen, up for a positive `bulge` whatever the direction: the height is that share of the distance. */
function arcLeg(from: PathPoint, to: PathPoint, bulge: number): PathPoint[] {
  const [dx, dy] = [to.x - from.x, to.y - from.y];
  // Upright, up is not to a side: it goes to the right.
  const side = dx > 0 || (dx === 0 && dy < 0) ? 1 : -1;
  // A cubic with the two handles at the same height reaches three quarters of it.
  const [nx, ny] = [(4 / 3) * bulge * side * dy, (-4 / 3) * bulge * side * dx];
  return Array.from({ length: ARC_SAMPLES + 1 }, (_, i) => {
    const t = i / ARC_SAMPLES;
    const lift = 3 * t * (1 - t);
    return { x: from.x + dx * t + nx * lift, y: from.y + dy * t + ny * lift };
  });
}

export function buildRoute(props: RouteGeometry, horizontal: boolean): Route {
  const projection = routeProjection(props, horizontal);
  const box = boxOf(props);
  const stops = props.stops.map((stop, i): PathPoint => {
    const place = projection([stop.lon, stop.lat]);
    if (!place || place[0] < box.left || place[0] > box.right || place[1] < box.top || place[1] > box.bottom) return fail(`a parada ${nameOf(stop, i)} fica fora do mapa enquadrado: confira lat e lon, ou mude focus.`);
    return { x: place[0], y: place[1] };
  });
  const points: PathPoint[] = [stops[0]];
  const nodes = [0];
  for (let i = 0; i + 1 < stops.length; i++) {
    const [a, b] = [props.stops[i], props.stops[i + 1]];
    if (stops[i].x === stops[i + 1].x && stops[i].y === stops[i + 1].y) fail(`as paradas ${nameOf(a, i)} e ${nameOf(b, i + 1)} estão no mesmo lugar: tire uma.`);
    const leg = globeLeg(projection, [a.lon, a.lat], [b.lon, b.lat]);
    if (!leg) {
      const middle = Math.round(geoInterpolate([a.lon, a.lat], [b.lon, b.lat])(0.5)[0] / 10) * 10;
      fail(`a rota cruza a borda do mapa entre as paradas ${nameOf(a, i)} e ${nameOf(b, i + 1)} e sairia partida em duas. Gire o mapa: centerLongitude ${middle}.`);
    }
    points.push(...(props.shape === 'arc' ? arcLeg(stops[i], stops[i + 1], props.bulge) : leg!).slice(1));
    nodes.push(points.length - 1);
  }
  const path = pathThrough(points, nodes) ?? fail('a rota não sai do lugar.');
  const starts = path.nodes.map(({ length }) => length);
  const byStops = (value: number) => {
    const i = Math.min(starts.length - 2, Math.max(0, Math.floor(value)));
    return starts[i] + (value - i) * (starts[i + 1] - starts[i]);
  };
  return { projection, path, stops, length: props.progressIn === 'stops' ? byStops : (value) => value * path.total };
}
