/**
 * Frame math of the map elements (pure; tested in tests/map-elements.test.ts).
 * Every value is a function of the element's frame and its props.
 */

import { cubic, easeInOut, easeOut } from '../../time/easing.ts';
import { interpolate } from '../../time/interpolate.ts';

const EASE_OUT = easeOut(cubic);
const EASE_IN_OUT = easeInOut(cubic);

/** 0..1 entrance of item `index` of a staggered sequence (ease-out). */
export function staggerProgress(frame: number, index: number, startFrame: number, stagger: number, duration: number): number {
  const from = startFrame + index * stagger;
  return interpolate(frame, [from, from + Math.max(1, duration)], [0, 1], { easing: EASE_OUT });
}

/** Draw mode: outline 0..1 during the first 70% of the entrance, fill 0..1 during the last 50%. */
export function drawThenFill(progress: number): { outline: number; fill: number } {
  return {
    outline: interpolate(progress, [0, 0.7], [0, 1]),
    fill: interpolate(progress, [0.5, 1], [0, 1]),
  };
}

/**
 * Keyframe timeline of a territory morph: `count` keyframes share the
 * duration equally (slot starts rounded to whole frames); keyframe k is fully
 * shown from its slot start + `transition` until the next slot starts, and
 * the change from k − 1 to k cross-fades during the first `transition`
 * frames of slot k.
 */
export interface MorphState {
  /** Current keyframe (the one fading in, or fully shown). */
  index: number;
  /** 0..1 cross-fade from `index − 1` to `index` (1 = done; always 1 for keyframe 0). */
  mix: number;
}

export function morphState(frame: number, count: number, durationInFrames: number, transitionFrames: number): MorphState {
  if (count < 1) throw new RangeError('morphState: pelo menos 1 keyframe');
  const index = keyframeAt(frame, count, durationInFrames);
  if (index === 0) return { index, mix: 1 };
  const start = keyframeStart(index, count, durationInFrames);
  const slot = keyframeStart(index + 1, count, durationInFrames) - start;
  const span = Math.max(1, Math.min(transitionFrames, slot));
  return { index, mix: interpolate(frame, [start, start + span], [0, 1], { easing: EASE_IN_OUT }) };
}

/** Keyframe shown at `frame`: the last one whose (rounded) start is ≤ frame. */
export function keyframeAt(frame: number, count: number, durationInFrames: number): number {
  let index = 0;
  while (index < count - 1 && keyframeStart(index + 1, count, durationInFrames) <= frame) index++;
  return index;
}

/** Frame at which keyframe `index` starts. */
export function keyframeStart(index: number, count: number, durationInFrames: number): number {
  return Math.round((index * durationInFrames) / count);
}

/**
 * Camera zoom of a scale comparison: geometric interpolation from `from` to
 * `to` (a pull-back reads at constant speed only on a log scale), with an
 * ease-in-out over [start, start + duration].
 */
export function pullBackZoom(frame: number, start: number, duration: number, from: number, to: number): number {
  const t = interpolate(frame, [start, start + Math.max(1, duration)], [0, 1], { easing: EASE_IN_OUT });
  return Math.exp(Math.log(from) + (Math.log(to) - Math.log(from)) * t);
}

/** Linear 0..1 of the fill progress of a swarm, eased out (fast start, settles at the end). */
export function swarmProgress(frame: number, startFrame: number, fillFrames: number): number {
  return interpolate(frame, [startFrame, startFrame + Math.max(1, fillFrames)], [0, 1], { easing: EASE_OUT });
}
