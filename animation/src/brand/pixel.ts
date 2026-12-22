import { MATH_FONTS } from './math-fonts.ts';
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
    // Saturated data palette of the DataSound template (docs/index.html#animacao-catalogo,
    // DataSound): one color per metric, all readable on black. Data colors are not
    // brand colors; they live here so documents can reference them as tokens.
    // Changing a value changes the frames of existing revisions.
    'data.cyan': '#00E5FF',
    'data.pink': '#FF2E93',
    'data.purple': '#A855FF',
    'data.orange': '#FF8A1F',
    'data.green': '#2EF07A',
    'data.red': '#FF3B3B',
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
    // Extra tokens of the F5 library (docs/index.html#animacao-catalogo). They sit AFTER
    // display/body on purpose: the API takes `Fonts.FirstOrDefault()` of the brand
    // for the contact-sheet labels, which must stay Exo 2. Files live in
    // animation/fonts/<family>/ with the OFL.txt beside them; download source,
    // version and hash are recorded in the animation Skill (references/elements-diagram.md).
    {
      // Handwriting of the "Lousa dev" template (dev-board.scene) and of the
      // hand-drawn diagram elements. Caveat 2.000, variable weight 400-700.
      token: 'hand',
      family: 'Caveat',
      file: 'animation/fonts/caveat/Caveat-VF.ttf',
      sha256: '0bdb6b660482d31531b3945849fba5916b3ef8695da7024a9e6b9ee3c4157988',
      weight: { min: 400, max: 700 },
      style: 'normal',
      license: 'SIL Open Font License 1.1',
    },
    {
      // Monospaced text: terminal, code, bit boxes, chips of the F5 templates.
      // JetBrains Mono 2.304, variable weight 100-800.
      token: 'mono',
      family: 'JetBrains Mono',
      file: 'animation/fonts/jetbrains-mono/JetBrainsMono-VF.ttf',
      sha256: '662a196d58f1183bf2d77428b6d5283fe3f45161ab021bea4036bc98e5cac016',
      weight: { min: 100, max: 800 },
      style: 'normal',
      license: 'SIL Open Font License 1.1',
    },
    ...MATH_FONTS,
  ],
  motion: {
    enterFrames: 12,
    enterCurve: [0.16, 1, 0.3, 1],
    spring: { mass: 1, stiffness: 180, damping: 18 },
  },
};
