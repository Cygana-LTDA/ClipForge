import { pixel } from './pixel.ts';
import type { Brand } from './types.ts';

/**
 * Lotus Squad brand (the holding: Pixel, AtomX, Cygana and Shiva Labs as one
 * team). Decision of 15/12/2026: an own kit with its own tone guide
 * (lotus.guide.ts), but the color and font VALUES are Pixel's — the Lotus manual uses
 * the same black, grays, Lotus red (= Vermelho Pixel), Rosa Destaque and
 * Exo 2. They are referenced here instead of copied, so there is ONE source of
 * truth: a value changed in pixel.ts changes both kits (and the frames of the
 * revisions of both brands). If the two manuals ever diverge, give this kit its
 * own values here and say so in its guide.
 *
 * Every Pixel token stays available (templates such as data-sound and the Lousa
 * dev read data.* tokens by name, and an unknown token fails the render); the
 * guide says which ones the Lotus voice does not use.
 */
export const lotus: Brand = {
  id: 'lotus',
  name: 'Lotus Squad',
  colors: { ...pixel.colors },
  fonts: pixel.fonts.map((font) => ({ ...font, weight: { ...font.weight } })),
  // «Reunir»: parts come from every side to one center and settle calmly. Its own values: only the
  // colors and fonts are shared with Pixel.
  motion: {
    enterFrames: 12,
    enterCurve: [0.16, 1, 0.3, 1],
    spring: { mass: 1, stiffness: 180, damping: 18 },
  },
  gesture: {
    path: 'radial',
    staggerFrames: 4,
    travelPx: 120,
    order: 'outside-in',
    settle: 'curve',
    exitFrames: 8,
    exitTravelPx: 40,
    exitFade: true,
    swap: { frames: 8, px: 60 },
  },
  look: {
    title: { weight: 600, tracking: -0.01 },
    card: { radius: 24, surface: 'graphite', borderColor: 'fg', borderAlpha: 0.1, borderWidth: 3 },
    pill: { radius: 999, fill: 'facet', ink: 'fg' },
    accent: { text: 'accentHi', fill: 'accent', line: 'accent' },
    ground: { pattern: 'grid', lineAlpha: 0.03, glow: { corner: 'bottom-right', radius: 900, alpha: 0.28, color: 'accent' }, topLight: 0 },
  },
};
