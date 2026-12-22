/** Pure helpers of media.lottie (no React): any frame is computed directly, in any seek order. */
import { DOCUMENT_FPS } from '../../../composition/types.ts';
import type { LottieTiming } from '../../../runtime/lottie-player.ts';
import type { LottieProps } from './manifest.ts';

/**
 * Frame of the animation (fractions allowed, in its own rate) shown at a local frame of the layer. Without loop it
 * holds the last whole frame: at `frames` itself the layers have already ended and the picture is empty.
 */
export function lottieFrame(frame: number, timing: LottieTiming, props: Pick<LottieProps, 'speed' | 'startSeconds' | 'loop'>): number {
  const position = (props.startSeconds + (frame / DOCUMENT_FPS) * props.speed) * timing.frameRate;
  // Drops the double's noise, so 0.1 s at 60 fps is frame 6 and a loop restarts exactly at 0.
  const exact = Math.round(position * 1e6) / 1e6;
  return props.loop ? exact % timing.frames : Math.min(exact, timing.frames - 1);
}
