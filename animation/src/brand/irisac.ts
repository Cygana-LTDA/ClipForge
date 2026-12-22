import { MONO_FONT } from './lotus-family.ts';
import { MATH_FONTS } from './math-fonts.ts';
import { darkSurface, lightSurface } from './surfaces.ts';
import type { Brand, BrandFont } from './types.ts';

const urbanist = (token: 'display' | 'body'): BrandFont => ({
  token,
  family: 'Urbanist',
  file: 'skills/clipforge-vertical-ad/brands/irisac/fonts/Urbanist-VF.ttf',
  sha256: '748362d51eb276840e9f0023cd2d98299bf709a95fb3a5ae4ffcb624c638ebb9',
  weight: { min: 100, max: 900 },
  style: 'normal',
  license: 'SIL Open Font License 1.1',
});

/**
 * IRISAC, customer service: «convergir». Two sides meet in the middle, in a curve, with a light
 * breath at the end. Own palette and typeface by its manual: never the red, the grays or the grid
 * of the Lotus. Urbanist has no tabular digits, so a counter gives each digit a fixed box.
 */
export const irisac: Brand = {
  id: 'irisac',
  name: 'IRISAC',
  colors: {
    bg: '#0A0A0A',
    fg: '#FFFFFF',
    accent: '#DA4A61', // Rosa IRISAC
    muted: '#A3A3A8',
    accentDeep: '#C63651', // Rosa Profundo
    facet: '#C63651',
    accentHi: '#F07A8D', // Rosa Destaque
    accentLight: '#FF8FA3', // Rosa Claro
    graphite: '#131314',
    gray600: '#6E6E74',
    lightGray: '#D6D6DA',
    problem: '#F07A8D', // Rosa Destaque
    problemInk: '#0A0A0A',
    // Functional only: connected status, a drawn WhatsApp button, a confirmation. Never a brand color.
    online: '#4FD18B',
  },
  fonts: [urbanist('display'), urbanist('body'), MONO_FONT, ...MATH_FONTS],
  motion: {
    enterFrames: 14,
    enterCurve: [0.22, 0.8, 0.3, 1],
    spring: { mass: 1, stiffness: 130, damping: 16 },
  },
  gesture: {
    path: 'arc',
    staggerFrames: 4,
    travelPx: 96,
    order: 'reading',
    settle: 'spring',
    exitFrames: 9,
    exitTravelPx: 96,
    exitFade: true,
    swap: { frames: 8, px: 48 },
  },
  look: {
    title: { weight: 700, tracking: -0.01 },
    card: { radius: 22, borderWidth: 3 },
    pill: { radius: 999 },
    ground: { pattern: 'curves', glow: { corner: 'top-right', radius: 900 } },
  },
  surfaces: {
    dark: darkSurface({ texture: 0.07, glow: 0.24, solution: 'accentDeep' }),
    // The pink room. White on the pink has 4.09: only in large type, so its ink is black.
    accent: {
      ground: 'accent',
      ink: 'bg',
      inkSoft: 'bg',
      accent: 'bg',
      outline: 'bg',
      track: '#A32E45',
      card: { fill: '#FFFFFF', ink: '#0A0A0A', inkSoft: 'gray600', accent: 'accentDeep', borderColor: '#0A0A0A', borderAlpha: 0 },
      plane: '#D4455C',
      shadow: '#A32E45',
      keyword: 'pill',
      block: { fill: '#0A0A0A', ink: '#FFFFFF' },
      caption: { problem: { fill: '#0A0A0A', ink: '#FFFFFF' }, solution: { fill: '#0A0A0A', ink: '#FFFFFF' } },
      texture: { color: '#0A0A0A', alpha: 0.1 },
      glow: { color: '#FFFFFF', alpha: 0 },
      topLight: 0,
      logo: 'color',
    },
    // The white room.
    light: lightSurface({
      ground: '#FFFFFF',
      plane: '#F5F5F7',
      shadow: 'lightGray',
      accent: 'accentDeep',
      card: { fill: '#FFFFFF', ink: '#0A0A0A', inkSoft: 'gray600', accent: 'accentDeep', borderColor: '#0A0A0A', borderAlpha: 0.12 },
      caption: { problem: { fill: '#0A0A0A', ink: '#FFFFFF' }, solution: { fill: 'accentDeep', ink: '#FFFFFF' } },
    }),
  },
};
