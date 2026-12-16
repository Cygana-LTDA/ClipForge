// Generates the map data compiled into the runtime (F5 "Mapas"):
//   src/elements/map/geo/countries.ts   ISO 3166-1 alpha-2 -> numeric id of world-atlas 110m
//   src/elements/map/flags/flag-data.ts inner markup of the bundled flag-icons 4x3 flags
//
// Usage: npm run build:map-data   (only after bumping world-atlas or flag-icons;
// the generated files are committed and tests/map-data.test.ts fails when they
// drift from node_modules).
//
// Why generated files instead of importing the packages' files at render time:
// - the runtime never fetches anything (network blocked in the renderer), so
//   the flags must be compiled into the bundle; importing .svg directly would
//   need an esbuild loader in every bundler of the repo (runtime, golden,
//   tests, frontend);
// - only flags of countries drawn by the 110m atlas and at most FLAG_MAX_BYTES
//   are kept: all 278 flags are 2.6 MB and the 14 heaviest (coats of arms)
//   alone ~0.8 MB. The excluded list is written in the generated file so the
//   runtime error and the Skill can say why a flag is missing. HEAVY_FLAG_ALLOW
//   lists the heavy flags bundled anyway because real stories need them.
//
// Pairing alpha-2 <-> numeric: by normalized English name between the atlas
// (Natural Earth names) and flag-icons/country.json; the 15 names that differ
// ("Dem. Rep. Congo", "Türkiye"…) are listed in NAME_ALIASES. Both sides come
// from the installed packages; tests re-check every row against them.
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const packageRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const modules = join(packageRoot, 'node_modules');

/** Minified flags above this size are not bundled, unless listed in HEAVY_FLAG_ALLOW. */
export const FLAG_MAX_BYTES = 24000;

/**
 * Heavy flags bundled despite FLAG_MAX_BYTES (user decision of 15/12/2026):
 * Spain (ES, ~79 KB) and Mexico (MX, ~84 KB), together ~168 KB of runtime
 * bundle. The other heavy flags stay out and are added here on demand, one
 * story at a time, because every byte is parsed by each render page.
 */
export const HEAVY_FLAG_ALLOW: readonly string[] = ['ES', 'MX'];

/** Natural Earth (atlas) name -> flag-icons alpha-2, where the names differ. */
export const NAME_ALIASES: Record<string, string> = {
  'W. Sahara': 'eh',
  'Dem. Rep. Congo': 'cd',
  'Dominican Rep.': 'do',
  'Falkland Is.': 'fk',
  'Fr. S. Antarctic Lands': 'tf',
  'Central African Rep.': 'cf',
  Congo: 'cg',
  'Eq. Guinea': 'gq',
  Palestine: 'ps',
  Turkey: 'tr',
  'Solomon Is.': 'sb',
  Brunei: 'bn',
  'Bosnia and Herz.': 'ba',
  Macedonia: 'mk',
  'S. Sudan': 'ss',
};

interface Topology {
  objects: { countries: { geometries: { id?: string; properties: { name: string } }[] } };
}
interface FlagCountry {
  code: string;
  name: string;
  iso: boolean;
}

export interface CountryRow {
  alpha2: string;
  numeric: string;
  name: string;
}

const normalize = (name: string) => name.toLowerCase().replace(/[^a-z]/g, '');

export function readAtlas(): Topology {
  return JSON.parse(readFileSync(join(modules, 'world-atlas', 'countries-110m.json'), 'utf8')) as Topology;
}

export function readFlagCountries(): FlagCountry[] {
  return JSON.parse(readFileSync(join(modules, 'flag-icons', 'country.json'), 'utf8')) as FlagCountry[];
}

export function countryRows(): CountryRow[] {
  const byName = new Map(readFlagCountries().filter((f) => f.iso).map((f) => [normalize(f.name), f.code]));
  const rows: CountryRow[] = [];
  for (const geometry of readAtlas().objects.countries.geometries) {
    // Kosovo, N. Cyprus and Somaliland have no ISO numeric id in the atlas: not addressable.
    if (geometry.id === undefined) continue;
    const name = geometry.properties.name;
    const code = NAME_ALIASES[name] ?? byName.get(normalize(name));
    if (!code) throw new Error(`sem código alpha-2 para "${name}" (${geometry.id}); acrescente em NAME_ALIASES`);
    rows.push({ alpha2: code.toUpperCase(), numeric: geometry.id, name });
  }
  rows.sort((a, b) => (a.alpha2 < b.alpha2 ? -1 : 1));
  for (let i = 1; i < rows.length; i++) if (rows[i].alpha2 === rows[i - 1].alpha2) throw new Error(`alpha-2 repetido: ${rows[i].alpha2}`);
  return rows;
}

/**
 * Inner markup of a flag-icons SVG (root <svg> removed, whitespace between
 * tags removed) with every id prefixed by `fi-<code>-`, so two different flags
 * on the same page never share an id. Two copies of the SAME flag carry
 * identical definitions, so a repeated id resolves to the same pixels.
 */
export function scopeFlagSvg(svg: string, code: string): string {
  const match = /^\s*<svg\b[^>]*viewBox="0 0 640 480"[^>]*>([\s\S]*)<\/svg>\s*$/.exec(svg);
  if (!match) throw new Error(`bandeira ${code}: raiz <svg viewBox="0 0 640 480"> esperada`);
  const inner = match[1].replace(/>\s+</g, '><').trim();
  // Inline SVG from a pinned package; still refuse anything that could run or fetch.
  if (/<script|<image|<style|<foreignObject|\son[a-z]+=|https?:/i.test(inner)) throw new Error(`bandeira ${code}: conteúdo não permitido`);
  const prefix = `fi-${code}-`;
  return inner
    .replace(/\sid="([^"]+)"/g, (_m, id: string) => ` id="${prefix}${id}"`)
    .replace(/url\(#([^)]+)\)/g, (_m, id: string) => `url(#${prefix}${id})`)
    .replace(/(xlink:href|href)="#([^"]+)"/g, (_m, attr: string, id: string) => `${attr}="#${prefix}${id}"`);
}

export function flagEntries(codes: readonly string[]): { included: [string, string][]; excluded: [string, number][] } {
  const included: [string, string][] = [];
  const excluded: [string, number][] = [];
  for (const code of codes) {
    const lower = code.toLowerCase();
    const scoped = scopeFlagSvg(readFileSync(join(modules, 'flag-icons', 'flags', '4x3', `${lower}.svg`), 'utf8'), lower);
    const bytes = Buffer.byteLength(scoped);
    if (bytes > FLAG_MAX_BYTES && !HEAVY_FLAG_ALLOW.includes(code)) excluded.push([code, bytes]);
    else included.push([code, scoped]);
  }
  return { included, excluded };
}

function packageVersion(name: string): string {
  return (JSON.parse(readFileSync(join(modules, name, 'package.json'), 'utf8')) as { version: string }).version;
}

export function generateCountriesModule(): string {
  const lines = countryRows().map((r) => `  ['${r.alpha2}', '${r.numeric}', ${JSON.stringify(r.name)}],`);
  return `// GENERATED by scripts/build-map-data.ts from world-atlas ${packageVersion('world-atlas')} (countries-110m) and
// flag-icons ${packageVersion('flag-icons')} (country.json). Do not edit by hand: run \`npm run build:map-data\`.

/** [ISO 3166-1 alpha-2, ISO 3166-1 numeric id in world-atlas, Natural Earth name] of every country drawn at 110m. */
export const COUNTRY_ROWS: readonly (readonly [string, string, string])[] = [
${lines.join('\n')}
];
`;
}

export function generateFlagsModule(): string {
  const { included, excluded } = flagEntries(countryRows().map((r) => r.alpha2));
  const lines = included.map(([code, markup]) => `  ${code}: ${JSON.stringify(markup)},`);
  return `// GENERATED by scripts/build-map-data.ts from flag-icons ${packageVersion('flag-icons')} (MIT, flags/4x3). Do not edit by
// hand: run \`npm run build:map-data\`. Inner markup only (viewBox 0 0 640 480), ids prefixed by fi-<code>-.

/** Flags above ${FLAG_MAX_BYTES} bytes (minified markup), not bundled: alpha-2 -> bytes. Bundled anyway: ${HEAVY_FLAG_ALLOW.join(', ')}. */
export const EXCLUDED_FLAGS: Readonly<Record<string, number>> = ${JSON.stringify(Object.fromEntries(excluded))};

export const FLAG_MARKUP: Readonly<Record<string, string>> = {
${lines.join('\n')}
};
`;
}

export const COUNTRIES_FILE = join(packageRoot, 'src', 'elements', 'map', 'geo', 'countries.ts');
export const FLAGS_FILE = join(packageRoot, 'src', 'elements', 'map', 'flags', 'flag-data.ts');

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  writeFileSync(COUNTRIES_FILE, generateCountriesModule());
  const flags = generateFlagsModule();
  writeFileSync(FLAGS_FILE, flags);
  const { excluded } = flagEntries(countryRows().map((r) => r.alpha2));
  console.log(`countries.ts: ${countryRows().length} países; flag-data.ts: ${Buffer.byteLength(flags)} bytes`);
  console.log(`bandeiras fora do bundle (> ${FLAG_MAX_BYTES} bytes): ${excluded.map(([c, b]) => `${c} ${b}`).join(', ')}`);
}
