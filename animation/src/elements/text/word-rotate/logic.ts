/** Pure state of text.word-rotate (no React). */
import { cubicBezier } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import type { Brand } from '../../../brand/types.ts';

export const LINE_HEIGHT = 1.16;

/** Below this the sentence and its word go one above the other: larger letters are worth more than one line. */
const ONE_LINE_MIN = 88;

/** Size at which `units` em fit one line of `width` px, at most `max`; null when they only fit too small. */
export function oneLineSize(units: number, width: number, max: number): number | null {
  const size = Math.min(max, Math.floor(width / units));
  return size >= Math.min(max, ONE_LINE_MIN) ? size : null;
}

export interface Swap {
  /** Word that is (or is becoming) the current one. */
  current: number;
  /** 0..1 of the swap; 1 when nothing is changing. */
  progress: number;
}

/** The word on screen: the last one whose cue has passed. The word 0 is there before its cue. */
export function swapAt(frame: number, cues: readonly number[], brand: Pick<Brand, 'motion' | 'gesture'>): Swap {
  let current = 0;
  for (let i = 1; i < cues.length; i++) if (frame >= cues[i]) current = i;
  if (current === 0) return { current, progress: 1 };
  const { frames } = brand.gesture.swap;
  // The first frame of the swap already moves: a cue lands on the word of the narration, not one frame later.
  const progress = interpolate(frame + 1 - cues[current], [0, frames], [0, 1], { easing: cubicBezier(...brand.motion.enterCurve) });
  return { current, progress };
}

export interface SwapSlice {
  /** Clip from the top and from the bottom of the line box, px. */
  top: number;
  bottom: number;
  dy: number;
}

/**
 * Old and new words share the line box without ever overlapping: one edge climbs the box, the new
 * word shows below it (coming from `px` under its place) and the old one above it (leaving upward).
 */
export function swapSlices(progress: number, px: number, height: number): { next: SwapSlice; previous: SwapSlice } {
  const edge = height * (1 - progress);
  return {
    next: { top: edge, bottom: 0, dy: px * (1 - progress) },
    previous: { top: 0, bottom: height - edge, dy: -px * progress },
  };
}
