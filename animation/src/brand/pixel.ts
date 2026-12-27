import { MATH_FONTS } from './math-fonts.ts';
import { darkSurface, lightSurface } from './surfaces.ts';
import type { Brand } from './types.ts';

/**
 * Pixel brand, from the brand kit of the vertical-ad Skill
 * (skills/clipforge-vertical-ad/brands/pixel/brand.json). Colors are the
 * manual's swatches; accentDeep/accentLight are the kit's documented
 * derivations, kept as published (approved pieces and documents may name them);
 * a new piece uses `facet` and `accentHi`, the manual's swatches. Exo 2 is the manual's typeface (SIL OFL 1.1, OFL.txt next to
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
    // Manual swatches with the names every kit has (docs/planos/identidade-animacao-lotus.md): new pieces use these.
    facet: '#AC151F', // Vermelho Faceta
    problemInk: '#0A0A0A', // Preto, text on accentHi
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
  // «Encaixar»: one cell of the 72 px grid at a time, straight, locked without overshoot.
  motion: {
    enterFrames: 9,
    enterCurve: [0.2, 0, 0, 1],
    spring: { mass: 1, stiffness: 210, damping: 29 },
  },
  gesture: {
    path: 'cell',
    staggerFrames: 3,
    travelPx: 72,
    order: 'reading',
    settle: 'curve',
    exitFrames: 6,
    exitTravelPx: 72,
    exitFade: false,
    swap: { frames: 6, px: 72 },
  },
  look: {
    title: { weight: 600, tracking: -0.01 },
    card: { radius: 18, borderWidth: 3 },
    pill: { radius: 999 },
    ground: { pattern: 'grid', glow: { corner: 'top-right', radius: 900 } },
  },
  surfaces: {
    dark: darkSurface({ texture: 0.03, glow: 0.22, keyword: 'key' }),
    // The support desk.
    accent: {
      ground: 'accent',
      ink: 'fg',
      inkSoft: 'fg',
      accent: 'fg',
      outline: 'fg',
      track: '#8E0F18',
      card: { fill: '#FFFFFF', ink: '#0A0A0A', inkSoft: 'gray600', accent: 'accent', borderColor: '#0A0A0A', borderAlpha: 0 },
      plane: 'facet',
      shadow: '#8E0F18',
      keyword: 'key',
      block: { fill: '#FFFFFF', ink: 'accent' },
      caption: { problem: { fill: '#0A0A0A', ink: '#FFFFFF' }, solution: { fill: '#0A0A0A', ink: '#FFFFFF' } },
      texture: { color: '#000000', alpha: 0.1 },
      pattern: 'desk',
      glow: { color: '#FFFFFF', alpha: 0 },
      topLight: 0,
      logo: 'color',
    },
    // The black mat over the desk.
    mat: { ...darkSurface({ texture: 0, glow: 0, keyword: 'key' }), ground: '#141414', outline: 'accentHi', pattern: 'none' },
    // The clipboard.
    light: lightSurface({
      ground: '#F1F1F1',
      plane: '#DDDDDD',
      shadow: '#C4C4C4',
      keyword: 'key',
      block: { fill: 'accent', ink: '#FFFFFF' },
      caption: { problem: { fill: '#0A0A0A', ink: '#FFFFFF' }, solution: { fill: '#0A0A0A', ink: '#FFFFFF' } },
      pattern: 'none',
    }),
  },
};
