/**
 * Flags of the map elements: flag-icons 7.8.0 (MIT) 4x3 SVGs, compiled into
 * the bundle by scripts/build-map-data.ts (flag-data.ts). Addressed by ISO
 * 3166-1 alpha-2, like the atlas.
 *
 * A missing flag throws `runtime.render_failed`, never draws a blank: either
 * the country is not in the 110m atlas table, or its flag is one of the
 * heavy ones left out of the bundle (EXCLUDED_FLAGS, coats of arms > 24 KB;
 * Spain and Mexico are bundled anyway, HEAVY_FLAG_ALLOW in the build script).
 */

import { EXCLUDED_FLAGS, FLAG_MARKUP } from './flag-data.ts';

/** Every flag is drawn in this viewBox (flag-icons 4x3). */
export const FLAG_VIEWBOX = '0 0 640 480';
export const FLAG_ASPECT = 4 / 3;

export function hasFlag(code: string): boolean {
  return FLAG_MARKUP[code.toUpperCase()] !== undefined;
}

/** Inner SVG markup (ids already scoped as fi-<code>-…). */
export function flagMarkup(code: string): string {
  const key = code.toUpperCase();
  const markup = FLAG_MARKUP[key];
  if (markup !== undefined) return markup;
  if (EXCLUDED_FLAGS[key] !== undefined) {
    throw new Error(`runtime.render_failed: a bandeira de "${code}" (${EXCLUDED_FLAGS[key]} bytes) ficou fora do bundle; veja references/elements-map.md`);
  }
  throw new Error(`runtime.render_failed: bandeira "${code}" ausente (use ISO 3166-1 alpha-2 de um país do atlas 110m)`);
}

/** Id of the <symbol> holding a flag, shared by every copy on the page. */
export function flagSymbolId(code: string): string {
  return `cf-flag-${code.toLowerCase()}`;
}
