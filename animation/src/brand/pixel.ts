import type { Brand } from './types.ts';

/**
 * Pixel brand, from the brand kit of the vertical-ad Skill
 * (skills/clipforge-vertical-ad/brands/pixel/brand.json). Colors are the
 * manual's swatches; accentDeep/accentLight are the kit's documented
 * derivations. Exo 2 is the manual's typeface (SIL OFL 1.1, OFL.txt next to
 * the file); the variable file covers weights 100-900.
 */
export const pixel: Brand = {
  id: 'pixel',
  name: 'Pixel',
  colors: {
    bg: '#0A0A0A', // Preto
    fg: '#FFFFFF', // Branco
    accent: '#BE1622', // Vermelho Pixel
    muted: '#AAAAAA', // Cinza 300
    accentDeep: '#A2131D',
    accentHi: '#EB7B88', // Rosa Destaque
    accentLight: '#F1A3AC',
    graphite: '#272727', // Grafite
    gray600: '#494949', // Cinza 600
    lightGray: '#DDDDDD', // Cinza Claro
    // Functional "system error / blue screen" color of the kit, never a brand color.
    problem: '#0078D7',
    // First color of the DataSound data palette (docs/motor-animacao.md 8.4),
    // matching the brand tokens of the contract fixtures. Data colors are not
    // brand colors; they live here so documents can reference them as tokens.
    // Changing a value changes the frames of existing revisions.
    'data.cyan': '#00E5FF',
  },
  fonts: [
    {
      token: 'display',
      family: 'Exo 2',
      file: 'skills/clipforge-vertical-ad/brands/pixel/fonts/Exo2-VF.ttf',
      // Verified against the file by `npm run build:manifest`; a different
      // file fails the build instead of shipping an unreviewed font.
      sha256: '205a448676a2586f9c57c25f3d5c58ca8db7e6cf5edf7506783a010c6fe2bfb5',
      weight: { min: 100, max: 900 },
      style: 'normal',
      license: 'SIL Open Font License 1.1',
    },
    {
      token: 'body',
      family: 'Exo 2',
      file: 'skills/clipforge-vertical-ad/brands/pixel/fonts/Exo2-VF.ttf',
      sha256: '205a448676a2586f9c57c25f3d5c58ca8db7e6cf5edf7506783a010c6fe2bfb5',
      weight: { min: 100, max: 900 },
      style: 'normal',
      license: 'SIL Open Font License 1.1',
    },
  ],
  motion: {
    enterFrames: 12,
    enterCurve: [0.16, 1, 0.3, 1],
    spring: { mass: 1, stiffness: 180, damping: 18 },
  },
};
