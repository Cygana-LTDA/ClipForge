import { exo2Fonts, lotusFamilyColors } from './lotus-family.ts';
import type { Brand } from './types.ts';

/** Shiva Labs, hardware repair: «golpe preciso». Short, vertical, in three beats, then nothing moves. */
export const shivaLabs: Brand = {
  id: 'shiva-labs',
  name: 'Shiva Labs',
  colors: lotusFamilyColors(),
  fonts: exo2Fonts('shiva-labs'),
  motion: {
    enterFrames: 7,
    enterCurve: [0.1, 0.9, 0.2, 1],
    spring: { mass: 1, stiffness: 320, damping: 30 },
  },
  gesture: {
    path: 'drop',
    staggerFrames: 3,
    travelPx: 48,
    order: 'trident',
    settle: 'curve',
    exitFrames: 4,
    exitTravelPx: 48,
    exitFade: false,
    swap: { frames: 4, px: 48 },
  },
  look: {
    title: { weight: 600, tracking: -0.01 },
    card: { radius: 18, surface: 'graphite', borderColor: 'fg', borderAlpha: 0.1, borderWidth: 3 },
    pill: { radius: 999, fill: 'facet', ink: 'fg' },
    accent: { text: 'accentHi', fill: 'accent', line: 'accent' },
    ground: { pattern: 'grid', lineAlpha: 0.03, glow: { corner: 'top-right', radius: 560, alpha: 0.2, color: 'accent' }, topLight: 0.05 },
  },
};
