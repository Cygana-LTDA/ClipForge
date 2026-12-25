// map.route: the right cities, the way on the globe or an arc, the border of the map and the progress by stop. How things
// walk is in motion-path.test.ts and the pixels in the golden suites.
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { geoInterpolate } from 'd3-geo';
import { ExampleError } from '../scripts/lib/example-error.ts';
import { walkPicture } from '../scripts/lib/path-graph.ts';
import { generateManifestText } from '../scripts/build-manifest.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { countryFeature } from '../src/elements/map/geo/atlas.ts';
import { pointInRings, PROJECTIONS, projectedRings } from '../src/elements/map/geo/projection.ts';
import { buildRoute, type RouteGeometry } from '../src/elements/map/route/route.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { distance } from '../src/time/path.ts';
import { importTsx } from './helpers/bundle.ts';
import { validateExample } from './helpers/example-context.ts';

const CITIES = {
  US: { lat: 39.1, lon: -94.58 }, BR: { lat: -15.79, lon: -47.88 }, KE: { lat: -1.29, lon: 36.82 }, RU: { lat: 55.75, lon: 37.62 }, CN: { lat: 34.34, lon: 108.94 }, AU: { lat: -23.7, lon: 133.88 },
};
const NEW_YORK = { lat: 40.71, lon: -74.01, label: 'Nova York' };
const TOKYO = { lat: 35.68, lon: 139.69, label: 'Tóquio' };
const TALL = { left: 60, top: 480, right: 1020, bottom: 1380 };
const WIDE = { left: 0, top: 0, right: 1920, bottom: 728 };
const geometry = (stops: RouteGeometry['stops'], more: Partial<RouteGeometry> = {}): RouteGeometry =>
  ({ ...TALL, projection: 'equal-earth', highlights: [], stops, shape: 'great-circle', bulge: 0.2, progressIn: 'length', ...more });

describe('route on a map', () => {
  test('each city falls inside its country, in every projection and on both screens', () => {
    for (const projection of PROJECTIONS) {
      for (const [box, horizontal] of [[TALL, false], [WIDE, true]] as const) {
        const route = buildRoute(geometry(Object.values(CITIES), { projection, ...box, centerLongitude: 20 }), horizontal);
        Object.keys(CITIES).forEach((code, i) => {
          const { x, y } = route.stops[i];
          assert.ok(pointInRings(x, y, projectedRings(route.projection, countryFeature(code))), `${projection} ${code}`);
          assert.ok(distance(route.stops[i], route.path.points.find((point) => distance(point, route.stops[i]) < 0.01) ?? { x: 0, y: 0 }) < 0.01, code);
        });
      }
    }
  });

  test('great-circle is the shortest way on the globe, and its length is counted on the screen', () => {
    const { path, projection } = buildRoute(geometry([CITIES.US, CITIES.RU]), false);
    const between = geoInterpolate([CITIES.US.lon, CITIES.US.lat], [CITIES.RU.lon, CITIES.RU.lat]);
    for (const share of [0.2, 0.5, 0.8]) {
      const [x, y] = projection(between(share))!;
      const near = Math.min(...path.points.map((point, i) => {
        const next = path.points[Math.min(i + 1, path.points.length - 1)];
        const [dx, dy] = [next.x - point.x, next.y - point.y];
        const t = Math.max(0, Math.min(1, ((x - point.x) * dx + (y - point.y) * dy) / (dx * dx + dy * dy || 1)));
        return Math.hypot(point.x + dx * t - x, point.y + dy * t - y);
      }));
      assert.ok(near < 0.6, `${share}: ${near}`);
    }
    assert.ok(Math.abs(path.total - path.points.slice(1).reduce((sum, point, i) => sum + distance(path.points[i], point), 0)) < 1e-6);
  });

  test('an arc rises by the share asked for, up whatever the direction, and 0 is straight', () => {
    const peak = (stops: RouteGeometry['stops'], bulge: number) => {
      const { path, stops: [a, b] } = buildRoute(geometry(stops, { shape: 'arc', bulge }), false);
      const middle = path.points[64];
      return { up: (a.y + b.y) / 2 - middle.y, away: distance(middle, { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 }) / distance(a, b) };
    };
    for (const stops of [[CITIES.BR, CITIES.KE], [CITIES.KE, CITIES.BR]]) {
      const { up, away } = peak(stops, 0.2);
      assert.ok(up > 0 && Math.abs(away - 0.2) < 1e-9);
      assert.ok(peak(stops, -0.2).up < 0);
      assert.ok(peak(stops, 0).away < 1e-9);
    }
  });

  test('a route over the border is refused with the longitude that fixes it', () => {
    for (const shape of ['great-circle', 'arc'] as const) {
      let suggested = NaN;
      assert.throws(() => buildRoute(geometry([NEW_YORK, TOKYO], { shape }), false), ({ message }: Error) => {
        suggested = Number(/entre as paradas 1 \(Nova York\) e 2 \(Tóquio\).*centerLongitude (-?\d+)\./.exec(message)?.[1]);
        return message.startsWith('runtime.render_failed: ');
      });
      for (const projection of PROJECTIONS) assert.ok(buildRoute(geometry([NEW_YORK, TOKYO], { shape, projection, centerLongitude: suggested }), false).path.total > 0, projection);
    }
  });

  test('a stop out of the view, or two in one place, is refused by its number and name', () => {
    assert.throws(() => buildRoute(geometry([CITIES.BR, TOKYO], { focus: ['BR'] }), false), /parada 2 \(Tóquio\) fica fora do mapa/);
    assert.throws(() => buildRoute(geometry([CITIES.BR, CITIES.BR]), false), /paradas 1 e 2 estão no mesmo lugar/);
  });

  test('the progress counts the whole line, or the stops', () => {
    const stops = [CITIES.BR, CITIES.KE, CITIES.RU];
    const whole = buildRoute(geometry(stops), false);
    assert.equal(whole.length(0.5), whole.path.total / 2);
    const { length, path } = buildRoute(geometry(stops, { progressIn: 'stops' }), false);
    const [, second] = path.nodes.map((node) => node.length);
    assert.deepEqual([0, 1, 2].map(length), [0, second, path.total]);
    assert.equal(length(0.5), second / 2);
    assert.ok(length(-0.5) < 0 && length(2.5) > path.total);
  });
});

describe('map.route', () => {
  let manifest: AnimationManifest;
  let render: { renderFrame(composition: ResolvedComposition, frame: number): string };
  before(async () => {
    manifest = JSON.parse(generateManifestText());
    render = await importTsx('tests/helpers/render-entry.tsx');
  });

  for (const name of ['route-demo.json', 'route-wide-demo.json']) {
    test(`${name}: valid and the same in any order of frames`, () => {
      const { issues, composition } = validateExample(manifest, name);
      assert.deepEqual(issues, []);
      const frames = [0, 50, 89];
      const forward = frames.map((frame) => render.renderFrame(composition!, frame));
      assert.deepEqual([...frames].reverse().map((frame) => render.renderFrame(composition!, frame)).reverse(), forward);
      for (const html of forward) assert.doesNotMatch(html, /will-change|NaN/);
    });
  }

  test('a stop and its name appear when the route gets there', () => {
    const { composition } = validateExample(manifest, 'route-demo.json');
    const names = (frame: number) => ['São Paulo', 'Lisboa', 'Nairóbi'].filter((city) => render.renderFrame(composition!, frame).includes(city));
    assert.deepEqual([0, 45, 50, 100, 105].map(names), [['São Paulo'], ['São Paulo'], ['São Paulo', 'Lisboa'], ['São Paulo', 'Lisboa'], ['São Paulo', 'Lisboa', 'Nairóbi']]);
  });

  test('without its own land it goes over a map.reveal of the same view', () => {
    const { composition } = validateExample(manifest, 'route-wide-demo.json');
    const scene = composition!.scenes[1] as unknown as { layers: { element: { id: string }; props: Record<string, unknown> }[] };
    const land = () => /<path d="(M[^"]{5000,})"/.exec(render.renderFrame(composition!, 130))![1];
    const under = land();
    scene.layers = scene.layers.filter(({ element }) => element.id !== 'map.reveal');
    scene.layers.find(({ element }) => element.id === 'map.route')!.props.land = true;
    assert.equal(land(), under);
  });

  test('the picture of the way says why a route cannot be drawn', () => {
    const { composition } = validateExample(manifest, 'route-wide-demo.json');
    const layers = (composition!.scenes[0] as unknown as { layers: { props: Record<string, unknown> }[] }).layers;
    delete layers[2].props.centerLongitude;
    assert.throws(() => walkPicture(composition!, '0/2'), (error: Error) => error instanceof ExampleError && /^a rota cruza a borda/.test(error.message));
  });
});
