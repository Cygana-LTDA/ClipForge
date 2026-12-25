/**
 * A leg of a map.route that the border of the map cuts in two, told before the render (docs/index.html#animacao-caminho).
 * Only when the longitude in the middle of the map is in the document or fixed: the whole world (10° E without
 * centerLongitude) or a centerLongitude. Framing countries without one needs the atlas, and whether a stop falls off the
 * framed map needs the projection: both stay with the render. C# twin: AnimationRouteCheck.
 */
import type { IssueList } from './issues.ts';

export const ROUTE_CROSSES_BORDER = 'props.route.crosses_border';
/** Of fitProjection (elements/map/geo/projection.ts): the whole world is centered on 10° E. */
const WORLD_MIDDLE = 10;
/** So close to the border, the side a stop falls on is the drawing's to say. */
const EDGE = 179.9;

const wrap = (degrees: number) => degrees - 360 * Math.floor((degrees + 180) / 360);

const isNumber = (value: unknown, limit: number): value is number => typeof value === 'number' && value >= -limit && value <= limit;

/** `props` as written in the document; what the schema refuses is skipped here, it has its own error. */
export function checkRoute(id: string, props: Record<string, unknown>, path: string, issues: IssueList): void {
  const { stops, projection, focus, centerLongitude } = props;
  // Azimuthal has no side border: its edge is the far side of the globe.
  if (id !== 'map.route' || !Array.isArray(stops) || projection === 'azimuthal-equal-area') return;
  if (centerLongitude === undefined ? Array.isArray(focus) && focus.length > 0 : !isNumber(centerLongitude, 180)) return;
  const center = (centerLongitude as number | undefined) ?? WORLD_MIDDLE;
  for (let i = 0; i + 1 < stops.length; i++) {
    const [a, b] = [stops[i]?.lon, stops[i + 1]?.lon];
    if (!isNumber(a, 180) || !isNumber(b, 180)) continue;
    const [from, to] = [wrap(a - center), wrap(b - center)];
    if (Math.abs(from) > EDGE || Math.abs(to) > EDGE || Math.abs(to - from) <= 180) continue;
    const middle = Math.round(wrap(a + wrap(b - a) / 2) / 10) * 10;
    issues.error(ROUTE_CROSSES_BORDER, `${path}/stops/${i + 1}`, `A rota cruza a borda do mapa entre as paradas ${i + 1} e ${i + 2} e sairia partida em duas.`, {
      hint: `Gire o mapa: centerLongitude ${middle}, o mesmo no map.reveal que estiver por baixo.`,
    });
  }
}
