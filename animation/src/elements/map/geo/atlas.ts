/// <reference path="./vendor.d.ts" />
/**
 * World atlas of the map elements: Natural Earth 1:110m countries from
 * world-atlas 2.0.2 (TopoJSON, ~108 KB), compiled into the bundle by esbuild.
 * Nothing is fetched at render time (the renderer blocks the network).
 *
 * Countries are addressed by ISO 3166-1 alpha-2 ("BR"), the same code as the
 * flags; geo/countries.ts maps it to the atlas numeric id. A code that is not
 * in the table throws `runtime.render_failed`: the document validators accept
 * any two-letter text (the manifest has no country type; enums stop at 64
 * values), so the renderer must refuse instead of drawing an empty map.
 *
 * 110m was chosen over 50m (756 KB) for bundle size; very small countries
 * (Malta, Singapore, Andorra…) do not exist at this scale.
 */

import { feature, merge, mesh } from 'topojson-client';
import type { GeoFeature, GeoGeometry } from 'd3-geo';
import topology from 'world-atlas/countries-110m.json' with { type: 'json' };
import { COUNTRY_ROWS } from './countries.ts';

const NUMERIC_BY_ALPHA2: ReadonlyMap<string, string> = new Map(COUNTRY_ROWS.map(([alpha2, numeric]) => [alpha2, numeric]));
const NAME_BY_ALPHA2: ReadonlyMap<string, string> = new Map(COUNTRY_ROWS.map(([alpha2, , name]) => [alpha2, name]));

/** Alpha-2 codes drawable by the atlas, sorted. */
export const COUNTRY_CODES: readonly string[] = COUNTRY_ROWS.map(([alpha2]) => alpha2);

export function isCountryCode(code: string): boolean {
  return NUMERIC_BY_ALPHA2.has(code.toUpperCase());
}

export function countryName(code: string): string {
  return NAME_BY_ALPHA2.get(code.toUpperCase()) ?? code;
}

function geometryOf(code: string) {
  const numeric = NUMERIC_BY_ALPHA2.get(code.toUpperCase());
  const geometry = numeric === undefined ? undefined : topology.objects.countries.geometries.find((g) => g.id === numeric);
  if (!geometry) {
    throw new Error(`runtime.render_failed: país "${code}" ausente do atlas 110m (use ISO 3166-1 alpha-2; países muito pequenos não existem nessa escala)`);
  }
  return geometry;
}

// Decoded features, cached per code. The cache only stores pure results of the
// bundled topology, so it cannot make a frame depend on earlier frames.
const featureCache = new Map<string, GeoFeature>();

/** GeoJSON feature of a country (all its polygons, overseas parts included). */
export function countryFeature(code: string): GeoFeature {
  const key = code.toUpperCase();
  let cached = featureCache.get(key);
  if (!cached) {
    cached = feature(topology, geometryOf(key)) as GeoFeature;
    featureCache.set(key, cached);
  }
  return cached;
}

/**
 * Union of several countries as one geometry (shared borders removed), for
 * the outline of a territory. Same codes in another order give the same
 * geometry: codes are sorted first.
 */
export function mergedTerritory(codes: readonly string[]): GeoGeometry {
  const geometries = [...new Set(codes.map((c) => c.toUpperCase()))].sort().map(geometryOf);
  return merge(topology, geometries);
}

let land: GeoFeature | GeoGeometry | undefined;
let borders: GeoGeometry | undefined;

/**
 * All land as one object (background of a map). Built from the land object
 * of the atlas, so the countries without an ISO id (Kosovo, N. Cyprus,
 * Somaliland) are still drawn as land, never as holes.
 */
export function landShape(): GeoFeature | GeoGeometry {
  land ??= feature(topology, topology.objects.land) as GeoFeature;
  return land;
}

/** Internal borders between countries (each shared arc once). */
export function borderMesh(): GeoGeometry {
  borders ??= mesh(topology, topology.objects.countries, (a, b) => a !== b);
  return borders;
}
