import { exo2Fonts, lotusFamilyColors } from './lotus-family.ts';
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
    card: { radius: 28, surface: 'graphite', borderColor: 'fg', borderAlpha: 0.1, borderWidth: 3 },
    pill: { radius: 999, fill: 'facet', ink: 'fg' },
    accent: { text: 'accentHi', fill: 'accent', line: 'accent' },
    ground: { pattern: 'grid', lineAlpha: 0.03, glow: { corner: 'top-left', radius: 900, alpha: 0.26, color: 'accent' }, topLight: 0 },
  },
};
