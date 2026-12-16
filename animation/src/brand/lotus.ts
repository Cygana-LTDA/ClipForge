import { pixel } from './pixel.ts';
import type { Brand } from './types.ts';

/**
 * Lotus Squad brand (the holding: Pixel, AtomX, Cygana and Shiva Labs as one
 * team). Decision of 15/12/2026: an own kit with its own tone guide
 * (lotus.guide.ts), but the token VALUES are Pixel's — the Lotus manual uses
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
  motion: {
    enterFrames: pixel.motion.enterFrames,
    enterCurve: [...pixel.motion.enterCurve],
    spring: { ...pixel.motion.spring },
  },
};
