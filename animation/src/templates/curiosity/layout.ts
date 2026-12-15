/** Constants and pure helpers of curiosity.scene (no React). */

/** Without `cta.at`, the CTA enters this many frames before the end of the scene (2.5 s). */
export const CTA_LAST_FRAMES = 75;
export const LABEL_SIZE = 30;
/** Dot of the chip labels. */
export const CHIP_DOT_COLOR = '#FFD60A';

/** Entrance frame of the CTA: the prop, or the last CTA_LAST_FRAMES of a scene `durationFrames` long (never before 0). */
export function ctaStart(at: number | undefined, durationFrames: number): number {
  return at ?? Math.max(durationFrames - CTA_LAST_FRAMES, 0);
}
