/**
 * The brand gesture inside a component: `useGesture()` gives the style of a part that enters and
 * leaves the way the document's brand moves. Every number is in `brand/<brand>.ts`; an element only
 * says which part this is.
 */
import type { CSSProperties } from 'react';
import { gesturePose, type Pose, type PoseInput } from '../../brand/gesture.ts';
import { useBrand } from '../../runtime/environment.tsx';
import { useFrameInfo } from '../../runtime/frame-context.tsx';
import { useNarrationWords } from '../../runtime/words.tsx';
import type { Rect } from './rect.ts';

/** Percentage of `circle()` that covers any box from its center: half the diagonal over the reference length. */
const FULL_CIRCLE = 100 / Math.SQRT2;

/**
 * CSS of a pose. Rounded as the published elements do, so the markup is the same on every machine.
 * `box` is for a part drawn inside a full-frame element: the mask then opens from the center of the box.
 */
export function poseStyle(pose: Pose, box?: Rect): CSSProperties {
  if (pose.hidden) return { visibility: 'hidden' };
  const style: CSSProperties = {};
  if (pose.dx !== 0 || pose.dy !== 0) style.transform = `translate(${pose.dx.toFixed(3)}px, ${pose.dy.toFixed(3)}px)`;
  if (pose.reveal !== null) {
    style.clipPath = box
      ? `circle(${((pose.reveal * Math.hypot(box.width, box.height)) / 2).toFixed(2)}px at ${box.x + box.width / 2}px ${box.y + box.height / 2}px)`
      : `circle(${(pose.reveal * FULL_CIRCLE).toFixed(3)}% at 50% 50%)`;
  }
  if (pose.opacity < 1) style.opacity = Number(pose.opacity.toFixed(4));
  return style;
}

export interface GestureOptions extends Partial<Pick<PoseInput, 'start' | 'travelPx' | 'exitTravelPx' | 'axis' | 'angle'>> {
  /** The part leaves with the brand's exit at the end of the layer. */
  exit?: boolean;
  /** The part stops only on whole pixels. */
  whole?: boolean;
  /** Where the part is, when the style goes on a full-frame element. */
  box?: Rect;
}

/** `part(index, count)` → style of that part at the current frame. */
export function useGesture(): (index: number, count: number, options?: GestureOptions) => CSSProperties {
  const brand = useBrand();
  const { frame, durationInFrames, fps } = useFrameInfo();
  return (index, count, { exit, box, whole, ...options } = {}) => {
    const pose = gesturePose(brand, { frame, fps, index, count, ...options, ...(exit ? { exitAt: durationInFrames } : {}) });
    return poseStyle(whole ? { ...pose, dx: Math.round(pose.dx), dy: Math.round(pose.dy) } : pose, box);
  };
}

/**
 * Start frame of each item, relative to the layer: the first frame of a narration word when the
 * document gives its indexes (the transcript is the temporal authority), otherwise one every `each`
 * frames from `first`. A missing word or a list of another length fails the frame: guessing a time
 * would put the item away from the speech without anybody noticing.
 */
export function useCues(count: number, words: readonly number[] | undefined, each: number, first = 0): number[] {
  const { frame, absoluteFrame } = useFrameInfo();
  const transcript = useNarrationWords();
  if (words === undefined || words.length === 0) return Array.from({ length: count }, (_, i) => first + i * each);
  if (words.length !== count) throw new Error(`runtime.render_failed: ${words.length} palavra(s) da narração para ${count} item(ns)`);
  const layerStart = absoluteFrame - frame;
  return words.map((index) => {
    const word = transcript.find((candidate) => candidate.index === index);
    if (!word) throw new Error(`runtime.render_failed: a palavra ${index} não está na transcrição da narração`);
    return Math.max(0, word.startFrame - layerStart);
  });
}
