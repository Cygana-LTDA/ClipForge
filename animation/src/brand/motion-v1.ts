/**
 * Motion of the kits until 21/12/2026, when Pixel and Lotus shared one set of values.
 *
 * FROZEN: the frames of the entries published before each brand had its own gesture
 * (basic.title-card, text.number-badge, label.speed-badge, ui.cta-end-card and flow.handoff,
 * all v1) are made of these numbers. Changing one changes videos already approved. A new
 * entry never imports this file: it reads the brand of the document with `useBrandMotion()`
 * and `useGesture()` (docs/index.html#animacao-catalogo).
 */
import type { BrandMotion } from './types.ts';

export const MOTION_V1: BrandMotion = {
  enterFrames: 12,
  enterCurve: [0.16, 1, 0.3, 1],
  spring: { mass: 1, stiffness: 180, damping: 18 },
};
