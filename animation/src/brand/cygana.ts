import { exo2Fonts, lotusFamilyColors } from './lotus-family.ts';
import { darkSurface, lightSurface } from './surfaces.ts';
import type { Brand } from './types.ts';

/** Cygana, the software house: «abrir o olho». What matters is revealed by a mask that opens; nothing slides. */
export const cygana: Brand = {
  id: 'cygana',
  name: 'Cygana',
  colors: lotusFamilyColors(),
  fonts: exo2Fonts('cygana'),
  motion: {
    enterFrames: 16,
    enterCurve: [0.65, 0, 0.15, 1],
    spring: { mass: 1, stiffness: 190, damping: 19 },
  },
  gesture: {
    path: 'mask',
    staggerFrames: 5,
    travelPx: 0,
    order: 'inside-out',
    settle: 'curve',
    exitFrames: 10,
    exitTravelPx: 0,
    exitFade: false,
    swap: { frames: 10, px: 0 },
  },
  look: {
    title: { weight: 600, tracking: -0.01 },
    card: { radius: 28, borderWidth: 3 },
    pill: { radius: 999 },
    ground: { pattern: 'grid', glow: { corner: 'top-left', radius: 900 } },
  },
  surfaces: {
    dark: darkSurface({ texture: 0.03, glow: 0.26 }),
    // Inside the circle of light.
    light: lightSurface({ ground: '#FFFFFF', plane: '#EFEFEF', shadow: '#C9C9C9', pattern: 'none' }),
  },
};
