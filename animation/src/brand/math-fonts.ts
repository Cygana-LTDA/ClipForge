/**
 * KaTeX fonts of the formula element (`text.formula-block`), shared by every brand: a formula has the same glyphs
 * whatever the kit. A brand adds `...MATH_FONTS` at the END of `fonts` (display stays first, see pixel.ts) and
 * `...MATH_FONT_USES` to its guide. The families keep the names the KaTeX stylesheet uses; they are the unmodified
 * files of katex 0.19.1 (origin and hashes in the animation Skill, references/elements-formula.md).
 */

import type { BrandFont } from './types.ts';

const mathFont = (token: string, family: string, name: string, weight: number, style: BrandFont['style'], sha256: string): BrandFont => ({
  token,
  family,
  file: `animation/fonts/katex/KaTeX_${name}.woff2`,
  sha256,
  weight: { min: weight, max: weight },
  style,
  license: 'SIL Open Font License 1.1',
});

export const MATH_FONTS: readonly BrandFont[] = [
  mathFont('math.main', 'KaTeX_Main', 'Main-Regular', 400, 'normal', 'c2342cd8b869e01752a9321dc17213fc40d4d04c79688c1d43f2cf316abd7866'),
  mathFont('math.bold', 'KaTeX_Main', 'Main-Bold', 700, 'normal', '0f60d1b897938ec918c8ce073092411baf9438f6739465693ff18b0f9d20b021'),
  mathFont('math.italic', 'KaTeX_Math', 'Math-Italic', 400, 'italic', '7af58c5ec8f132a2ddde9027c6d7814decce4d3b822a11192a42a20e2e973264'),
  mathFont('math.ams', 'KaTeX_AMS', 'AMS-Regular', 400, 'normal', '0cdd387c9590a1a9f9794560022dbb59654a7d86f187aa0c81495ad42d3a7308'),
  mathFont('math.caligraphic', 'KaTeX_Caligraphic', 'Caligraphic-Regular', 400, 'normal', '5d53e70ad607c2352162dec9e0923fb54ecdafaccbf604cd8dcf7d00facb989b'),
  mathFont('math.size1', 'KaTeX_Size1', 'Size1-Regular', 400, 'normal', '6b47c40166b6dbe21a5dfca7718413f2147fd2399be1ba605d8ad39cedf25dfe'),
  mathFont('math.size2', 'KaTeX_Size2', 'Size2-Regular', 400, 'normal', 'd04c54219f9eaec6d4d4fd42dfb28785975a4794d6b2fc71e566b9cd6db842dd'),
  mathFont('math.size3', 'KaTeX_Size3', 'Size3-Regular', 400, 'normal', '73d591271b1604960cb10bb90fee021670af7297017e0e98480b332d11f51995'),
  mathFont('math.size4', 'KaTeX_Size4', 'Size4-Regular', 400, 'normal', 'a4af7d414440a1c1790825cfb700cf9cf43b0f2c4b04f0ebc523011ad9853ec0'),
];

/** Guide lines of the tokens above (the guide needs one per font of the brand). */
export const MATH_FONT_USES: readonly { token: string; use: string }[] = MATH_FONTS.map(({ token }) => ({
  token,
  use: 'Fonte de fórmula do KaTeX, usada só por text.formula-block; não escolha em outros textos.',
}));
