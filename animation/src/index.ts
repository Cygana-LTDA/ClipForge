/**
 * Public entry of the animation package, for the Studio (F3) and tools.
 * Subpaths (`/time`, `/validate`, `/manifest`, `/runtime`) are also exported in
 * package.json for consumers that only need one layer.
 */
export * from './time/index.ts';
export * from './runtime/index.ts';
export * from './validate/index.ts';
export * from './manifest/types.ts';
export { buildManifest, serializeManifest } from './manifest/build.ts';
export * from './composition/types.ts';
export { brands, findBrand, pixel } from './brand/index.ts';
export type { Brand, BrandFont, BrandMotion } from './brand/index.ts';
export { components } from './catalog/components.ts';
export { elementEntries, templateEntries } from './catalog/entries.ts';
export { sonifyLevels, sonifyScore, type SonifySegment } from './audio/sonify.ts';
export { SONIFIED_TEMPLATES, isSonifiedTemplate } from './audio/sonify-templates.ts';
export { templateStaticIssues, TEMPLATE_CHECK_CODES, PEN_OVER_TEXT } from './templates/static-checks.ts';
export { transitionIssues } from './lint/transition.ts';
// Safe areas of the layout lint, for the Studio guides (one source: the Player must draw what the lint judges).
export { AD_FREE_AREA, CAPTION_LIMIT_Y, CONSERVATIVE_MARGINS, MINIMUM_MARGINS } from './lint/math.ts';
