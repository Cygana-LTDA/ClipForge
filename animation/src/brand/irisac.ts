import { MONO_FONT } from './lotus-family.ts';
import { MATH_FONTS } from './math-fonts.ts';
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
    card: { radius: 22, surface: 'graphite', borderColor: 'fg', borderAlpha: 0.1, borderWidth: 3 },
    pill: { radius: 999, fill: 'facet', ink: 'fg' },
    accent: { text: 'accentHi', fill: 'accent', line: 'accent' },
    ground: { pattern: 'curves', lineAlpha: 0.07, glow: { corner: 'top-right', radius: 900, alpha: 0.24, color: 'accent' }, topLight: 0 },
  },
};
