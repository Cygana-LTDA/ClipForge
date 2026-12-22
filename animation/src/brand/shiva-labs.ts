import { exo2Fonts, lotusFamilyColors } from './lotus-family.ts';
import { darkSurface, lightSurface } from './surfaces.ts';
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
    card: { radius: 18, borderWidth: 3 },
    pill: { radius: 999 },
    ground: { pattern: 'grid', glow: { corner: 'top-right', radius: 560 } },
  },
  surfaces: {
    dark: darkSurface({ texture: 0.03, glow: 0.2, topLight: 0.05, keyword: 'cut' }),
    // The workbench.
    light: lightSurface({
      ground: 'lightGray',
      plane: '#CFCFCF',
      shadow: '#B4B4B4',
      keyword: 'cut',
      caption: { problem: { fill: '#0A0A0A', ink: '#FFFFFF' }, solution: { fill: '#0A0A0A', ink: '#FFFFFF' } },
      pattern: 'bench',
    }),
    // The blanket under the piece, seen from close.
    blanket: { ...darkSurface({ texture: 0, glow: 0, keyword: 'cut' }), ground: '#1B1B1B', outline: 'accentHi', block: { fill: 'fg', ink: 'bg' }, pattern: 'none' },
  },
};
