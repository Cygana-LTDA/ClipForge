/** Pure helpers of text.title-band (no React). */

import { Easing } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';

/** Band text as drawn: trimmed, uppercase (pt-BR accents included). */
export function bandText(text: string): string {
  return text.trim().toUpperCase();
}

/**
 * Font size by length (decided from props, no measurement). The text box is 760 px wide (symmetric 160 px
 * insets, inside the conservative side margins) and an uppercase Exo 2 Black glyph is ~0.66 em, so two lines hold
 * ~36 characters at 56 px and 48 at 48 px: that is where `maxChars` 48 comes from.
 */
export function bandFontSize(text: string): number {
  const length = [...text].length;
  if (length <= 18) return 64;
  if (length <= 36) return 56;
  return 48;
}

/** The same in the horizontal, where the band has 1600 px: one line at every length the manifest takes (48 × 48 px × ~0.68 em). */
export const WIDE_BAND_TEXT = 1600;
export function wideBandFontSize(text: string): number {
  const length = [...text].length;
  if (length <= 26) return 84;
  if (length <= 36) return 64;
  return 48;
}

/** Entrance: slides down 60 px and fades in over `enterFrames` (0 = static). */
export function bandEntrance(frame: number, enterFrames: number): { opacity: number; dy: number } {
  if (enterFrames <= 0) return { opacity: 1, dy: 0 };
  return {
    opacity: interpolate(frame, [0, enterFrames], [0, 1]),
    dy: interpolate(frame, [0, enterFrames], [-60, 0], { easing: Easing.out(Easing.cubic) }),
  };
}
