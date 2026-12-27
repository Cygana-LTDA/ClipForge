/**
 * Tokens the four arms of the Lotus Squad share by their manuals: one palette, one typeface,
 * one ground (docs/planos/identidade-animacao-lotus.md, "Cor" and "Tipografia"). What differs
 * between the arms is declared in each `<brand>.ts` (`motion`, `gesture` and `look`). IRISAC is NOT
 * in this family: it has its own palette and typeface.
 *
 * Pixel and Lotus keep the values they were published with (accentDeep, accentLight and problem
 * are read by approved pieces), so they do not use this file.
 */
import { MATH_FONTS } from './math-fonts.ts';
import type { BrandFont } from './types.ts';

export function lotusFamilyColors(): Record<string, string> {
  return {
    bg: '#0A0A0A', // Preto
    fg: '#FFFFFF', // Branco
    accent: '#BE1622', // Vermelho
    muted: '#AAAAAA', // Cinza 300
    accentDeep: '#AC151F', // Vermelho Faceta
    // Same swatch as accentDeep here; the name every kit has (Pixel's and Lotus' accentDeep is an older value).
    facet: '#AC151F',
    accentHi: '#EB7B88', // Rosa Destaque
    accentLight: '#EB7B88', // Rosa Destaque
    graphite: '#272727', // Grafite
    gray600: '#494949', // Cinza 600
    lightGray: '#DDDDDD', // Cinza Claro
    problem: '#EB7B88', // Rosa Destaque (decision of 21/12/2026)
    problemInk: '#0A0A0A', // Preto
  };
}

const OFL = 'SIL Open Font License 1.1';

/** JetBrains Mono, only inside a drawn terminal, code or address (the manuals ask for Exo 2 or Urbanist everywhere else). */
export const MONO_FONT: BrandFont = {
  token: 'mono',
  family: 'JetBrains Mono',
  file: 'animation/fonts/jetbrains-mono/JetBrainsMono-VF.ttf',
  sha256: '662a196d58f1183bf2d77428b6d5283fe3f45161ab021bea4036bc98e5cac016',
  weight: { min: 100, max: 800 },
  style: 'normal',
  license: OFL,
};

/** Exo 2 from the arm's own kit (the file is the same in the four). */
export function exo2Fonts(kit: string): BrandFont[] {
  return [
    ...(['display', 'body'] as const).map((token): BrandFont => ({
      token,
      family: 'Exo 2',
      file: `skills/clipforge-vertical-ad/brands/${kit}/fonts/Exo2-VF.ttf`,
      sha256: '205a448676a2586f9c57c25f3d5c58ca8db7e6cf5edf7506783a010c6fe2bfb5',
      weight: { min: 100, max: 900 },
      style: 'normal',
      license: OFL,
    })),
    MONO_FONT,
    ...MATH_FONTS,
  ];
}
