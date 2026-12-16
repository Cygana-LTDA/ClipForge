/**
 * Brand and motion guide per kit (`clipforge.animation-brand-guide` v1, F6).
 *
 * An author (Claude, GPT or a person) reads the guide before animating: tone,
 * do/don't, pacing, when to use each color, font and motion token, and which
 * templates fit the kit. The source (`<brand>.guide.ts`) names tokens only; the
 * build resolves every value from the brand code (`pixel.ts`), so a color, font
 * or curve has ONE source of truth and the guide cannot drift from it. The
 * build fails when a reference does not exist, when a color/font/motion token of
 * the kit has no usage line, or when the prose writes a hex color instead of a
 * token. `npm run build:manifest` writes `dist/animation.brand-guides.json`,
 * which the API checks against the manifest and ships in the exchange package
 * (`clipforge.animation-package`). Spec: docs/index.html#animacao-intercambio.
 */

import type { CatalogEntry } from '../manifest/types.ts';
import type { Brand, BrandMotion } from './types.ts';

export const BRAND_GUIDE_CONTRACT = 'clipforge.animation-brand-guide';
export const BRAND_GUIDE_VERSION = 1;

export type MotionToken = keyof BrandMotion;
const MOTION_TOKENS: readonly MotionToken[] = ['enterFrames', 'enterCurve', 'spring'];

/** What a kit's guide declares: prose and token/template names, never values. */
export interface BrandGuideSource {
  brand: string;
  summary: string;
  tone: string[];
  do: string[];
  dont: string[];
  pacing: string[];
  colors: { token: string; use: string }[];
  fonts: { token: string; use: string }[];
  motion: { token: MotionToken; use: string }[];
  /** Templates that fit the kit; `versions` defaults to every version in the catalog. */
  templates: { id: string; versions?: number[]; use: string }[];
  /** Repository paths the guide is grounded on. */
  sources: string[];
}

export interface BrandGuide {
  brand: string;
  name: string;
  summary: string;
  tone: string[];
  do: string[];
  dont: string[];
  pacing: string[];
  colors: { token: string; value: string; use: string }[];
  fonts: { token: string; family: string; weight: { min: number; max: number }; use: string }[];
  motion: { token: MotionToken; value: BrandMotion[MotionToken]; use: string }[];
  templates: { id: string; versions: number[]; name: string; use: string }[];
  sources: string[];
}

export interface BrandGuidesFile {
  contract: typeof BRAND_GUIDE_CONTRACT;
  version: typeof BRAND_GUIDE_VERSION;
  brands: BrandGuide[];
}

const HEX_COLOR = /#[0-9a-fA-F]{6}\b/;

/** Every string of a guide source that an author reads as prose. */
function proseOf(source: BrandGuideSource): string[] {
  return [
    source.summary,
    ...source.tone,
    ...source.do,
    ...source.dont,
    ...source.pacing,
    ...source.colors.map((c) => c.use),
    ...source.fonts.map((f) => f.use),
    ...source.motion.map((m) => m.use),
    ...source.templates.map((t) => t.use),
  ];
}

/**
 * Resolves the guides against the brands and the template catalog. Throws with
 * every problem at once; nothing is silently dropped.
 */
export function buildBrandGuides(
  brands: readonly Brand[],
  sources: readonly BrandGuideSource[],
  templates: readonly CatalogEntry[],
): BrandGuidesFile {
  const problems: string[] = [];
  const out: BrandGuide[] = [];
  for (const brand of brands) {
    if (sources.filter((s) => s.brand === brand.id).length !== 1) problems.push(`${brand.id}: precisa de exatamente um guia`);
  }
  for (const source of sources) {
    const brand = brands.find((b) => b.id === source.brand);
    if (!brand) {
      problems.push(`${source.brand}: guia de uma marca que não existe`);
      continue;
    }
    const at = (what: string) => `${brand.id}: ${what}`;
    for (const text of proseOf(source)) {
      if (text.trim().length === 0) problems.push(at('texto vazio no guia'));
      if (HEX_COLOR.test(text)) problems.push(at(`o texto cita uma cor em hex; use o token: "${text}"`));
    }
    const colors = source.colors.map(({ token, use }) => {
      const value = brand.colors[token];
      if (value === undefined) problems.push(at(`cor desconhecida "${token}"`));
      return { token, value: (value ?? '').toUpperCase(), use };
    });
    for (const token of Object.keys(brand.colors)) {
      if (!source.colors.some((c) => c.token === token)) problems.push(at(`a cor "${token}" não tem linha de uso`));
    }
    const fonts = source.fonts.map(({ token, use }) => {
      const font = brand.fonts.find((f) => f.token === token);
      if (!font) problems.push(at(`fonte desconhecida "${token}"`));
      return { token, family: font?.family ?? '', weight: { min: font?.weight.min ?? 0, max: font?.weight.max ?? 0 }, use };
    });
    for (const font of brand.fonts) {
      if (!source.fonts.some((f) => f.token === font.token)) problems.push(at(`a fonte "${font.token}" não tem linha de uso`));
    }
    const motion = source.motion.map(({ token, use }) => {
      if (!MOTION_TOKENS.includes(token)) problems.push(at(`token de movimento desconhecido "${token}"`));
      return { token, value: brand.motion[token], use };
    });
    for (const token of MOTION_TOKENS) {
      if (!source.motion.some((m) => m.token === token)) problems.push(at(`o token de movimento "${token}" não tem linha de uso`));
    }
    const guideTemplates = source.templates.map(({ id, versions, use }) => {
      const entries = templates.filter((t) => t.id === id).sort((a, b) => a.version - b.version);
      if (entries.length === 0) problems.push(at(`template desconhecido "${id}"`));
      const chosen = versions ?? entries.map((e) => e.version);
      for (const version of chosen) {
        if (!entries.some((e) => e.version === version)) problems.push(at(`template "${id}" não tem a versão ${version}`));
      }
      return { id, versions: [...chosen].sort((a, b) => a - b), name: entries.at(-1)?.name ?? '', use };
    });
    out.push({
      brand: brand.id,
      name: brand.name,
      summary: source.summary,
      tone: [...source.tone],
      do: [...source.do],
      dont: [...source.dont],
      pacing: [...source.pacing],
      colors,
      fonts,
      motion,
      templates: guideTemplates,
      sources: [...source.sources],
    });
  }
  if (problems.length > 0) throw new Error(`Guias de marca inválidos:\n  ${problems.join('\n  ')}`);
  out.sort((a, b) => (a.brand < b.brand ? -1 : a.brand > b.brand ? 1 : 0));
  return { contract: BRAND_GUIDE_CONTRACT, version: BRAND_GUIDE_VERSION, brands: out };
}

/** Same serialization as the manifest (2-space indent, LF, trailing newline): deterministic bytes. */
export function serializeBrandGuides(file: BrandGuidesFile): string {
  return `${JSON.stringify(file, null, 2)}\n`;
}
