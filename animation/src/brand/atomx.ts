import { exo2Fonts, lotusFamilyColors } from './lotus-family.ts';
import { darkSurface, lightSurface } from './surfaces.ts';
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
    card: { radius: 20, borderWidth: 3 },
    pill: { radius: 999 },
    ground: { pattern: 'paths', glow: { corner: 'bottom-left', radius: 900 } },
  },
  surfaces: {
    dark: darkSurface({ texture: 0.06, glow: 0.24, keyword: 'tag' }),
    // The wall of the server room. The red has 1.43 against it: only over a white outline.
    gray: {
      ground: 'gray600',
      ink: 'fg',
      inkSoft: 'lightGray',
      accent: 'fg',
      outline: 'fg',
      track: '#6E6E6E',
      card: { fill: '#F6F6F6', ink: '#0A0A0A', inkSoft: 'gray600', accent: 'accent', borderColor: '#0A0A0A', borderAlpha: 0 },
      plane: '#3A3A3A',
      shadow: '#2B2B2B',
      keyword: 'tag',
      block: { fill: '#FFFFFF', ink: '#0A0A0A' },
      caption: { problem: { fill: 'accentHi', ink: 'bg' }, solution: { fill: '#FFFFFF', ink: '#0A0A0A' } },
      texture: { color: '#0A0A0A', alpha: 0.2 },
      glow: { color: '#FFFFFF', alpha: 0 },
      topLight: 0,
      logo: 'color',
    },
    // The floor plan.
    light: lightSurface({ ground: 'lightGray', plane: '#CFCFCF', shadow: '#B4B4B4', caption: { problem: { fill: 'accent', ink: '#FFFFFF' }, solution: { fill: 'accent', ink: '#FFFFFF' } } }),
  },
};
