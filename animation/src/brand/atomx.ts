import { exo2Fonts, lotusFamilyColors } from './lotus-family.ts';
import type { Brand } from './types.ts';

/** AtomX, networks and infrastructure: «percorrer». Things arrive along a line with a 45° elbow, node by node. */
export const atomx: Brand = {
  id: 'atomx',
  name: 'AtomX',
  colors: lotusFamilyColors(),
  fonts: exo2Fonts('atomx'),
  motion: {
    enterFrames: 20,
    enterCurve: [0.4, 0, 0.4, 1],
    spring: { mass: 1.2, stiffness: 170, damping: 29 },
  },
  gesture: {
    path: 'elbow',
    staggerFrames: 4,
    travelPx: 260,
    order: 'reading',
    settle: 'curve',
    exitFrames: 12,
    exitTravelPx: 260,
    exitFade: true,
    swap: { frames: 10, px: 48 },
  },
  look: {
    title: { weight: 600, tracking: -0.01 },
    card: { radius: 20, surface: 'graphite', borderColor: 'fg', borderAlpha: 0.1, borderWidth: 3 },
    pill: { radius: 999, fill: 'facet', ink: 'fg' },
    accent: { text: 'accentHi', fill: 'accent', line: 'accent' },
    ground: { pattern: 'paths', lineAlpha: 0.06, glow: { corner: 'bottom-left', radius: 900, alpha: 0.24, color: 'accent' }, topLight: 0 },
  },
};
