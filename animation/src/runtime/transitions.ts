/**
 * Scene transitions (docs/index.html#animacao-runtime): how the outgoing and the incoming scene are drawn while the
 * incoming one enters. Pure functions of the progress, returned as styles for the two sides of <Composition>.
 *
 * Both sides are drawn as they are: a scene may leave parts of the frame empty (the root paints the brand's ground, or
 * nothing in the overlay profile), so no style here may count on the incoming scene covering the outgoing one. The
 * moving kinds clip the outgoing side to what is not covered yet; the dissolving kinds add the two sides (see SUM).
 *
 * A transition of a brand goes in this table as one more kind, resolved from its kit. None exists yet.
 */
import type { CSSProperties } from 'react';
import type { AnimatedTransition, Transition, TransitionCurve, TransitionDirection, TransitionKind } from '../composition/types.ts';
import { cubic, easeInOut, easeOut, linear, type EasingFn } from '../time/easing.ts';

export interface TransitionSides {
  stage?: CSSProperties;
  outgoing: CSSProperties;
  incoming: CSSProperties;
}

interface Drawing {
  /** Eased progress, strictly between 0 (the outgoing scene alone) and 1 (the incoming one alone). */
  p: number;
  direction: TransitionDirection;
  width: number;
  height: number;
}

const CURVES: Record<TransitionCurve, EasingFn> = {
  linear,
  'ease-in': cubic,
  'ease-out': easeOut(cubic),
  'ease-in-out': easeInOut(cubic),
};

/**
 * Edges and offsets land on multiples of 3 layout pixels, which are whole device pixels in the delivery (scale 1) and
 * in the draft (2/3): the two sides meet without a seam and the text of a moving scene is not resampled.
 */
const snap = (value: number) => Math.round(value / 3) * 3;

/** How far the outgoing scene of `slide` goes along with the one that covers it. */
const SLIDE_PARALLAX = 0.3;
/** Size the outgoing scene of `zoom` reaches as it dissolves. */
const ZOOM_TO = 1.3;

/**
 * Sum of the two sides weighted by p. Plain opacity of one over the other is not it: with two translucent sides the
 * result loses alpha and darkens halfway (1 - p + p·(1 - p) < 1), which shows in the overlay profile and wherever a
 * scene leaves the ground visible. The isolated group keeps the sum away from what is behind the stage.
 */
const SUM = (p: number): Required<TransitionSides> => ({
  stage: { isolation: 'isolate' },
  outgoing: { opacity: 1 - p },
  incoming: { opacity: p, mixBlendMode: 'plus-lighter' },
});

/** Uncovered band of the outgoing side, as the part of the frame that is left before the incoming edge. */
function rest({ p, direction, width, height }: Drawing): { left: number; horizontal: boolean; forward: boolean; size: number } {
  const horizontal = direction === 'left' || direction === 'right';
  const size = horizontal ? width : height;
  return { left: snap((1 - p) * size), horizontal, forward: direction === 'left' || direction === 'up', size };
}

/** inset() that cuts `amount` from the side the incoming scene comes from (`enter`) or from the opposite one. */
function cut(amount: number, horizontal: boolean, atEnd: boolean): string {
  if (horizontal) return atEnd ? `inset(0 ${amount}px 0 0)` : `inset(0 0 0 ${amount}px)`;
  return atEnd ? `inset(0 0 ${amount}px 0)` : `inset(${amount}px 0 0 0)`;
}

const move = (offset: number, horizontal: boolean) => (horizontal ? `translate(${offset}px, 0)` : `translate(0, ${offset}px)`);

const DRAW: Record<Exclude<TransitionKind, 'cut'>, (drawing: Drawing) => TransitionSides> = {
  fade: ({ p }) => SUM(p),
  zoom: ({ p }) => {
    const sides = SUM(p);
    return { ...sides, outgoing: { ...sides.outgoing, transform: `scale(${1 + (ZOOM_TO - 1) * p})` } };
  },
  wipe: (drawing) => {
    const { left, horizontal, forward, size } = rest(drawing);
    return { outgoing: { clipPath: cut(size - left, horizontal, forward) }, incoming: { clipPath: cut(left, horizontal, !forward) } };
  },
  push: (drawing) => {
    const { left, horizontal, forward, size } = rest(drawing);
    const sign = forward ? 1 : -1;
    return { outgoing: { transform: move(-sign * (size - left), horizontal) }, incoming: { transform: move(sign * left, horizontal) } };
  },
  slide: (drawing) => {
    const { left, horizontal, forward, size } = rest(drawing);
    const sign = forward ? 1 : -1;
    const drift = snap((size - left) * SLIDE_PARALLAX);
    return {
      // The clip is in the scene's own coordinates, which moved by `drift`.
      outgoing: { transform: move(-sign * drift, horizontal), clipPath: cut(size - left - drift, horizontal, forward) },
      incoming: { transform: move(sign * left, horizontal) },
    };
  },
};

export function isAnimated(transition: Transition): transition is AnimatedTransition {
  return transition.kind !== 'cut';
}

export function supportsTransition(kind: string): boolean {
  return kind === 'cut' || Object.hasOwn(DRAW, kind);
}

/**
 * Styles at `sceneFrame` of the incoming scene, or null when it is alone. The frame before the transition is already
 * the whole outgoing scene and the frame after it the whole incoming one, so the steps between divide by one more.
 */
export function transitionSides(transition: Transition, sceneFrame: number, width: number, height: number): TransitionSides | null {
  if (!isAnimated(transition) || sceneFrame >= transition.durationFrames) return null;
  const p = CURVES[transition.curve]((sceneFrame + 1) / (transition.durationFrames + 1));
  return DRAW[transition.kind]({ p, direction: transition.direction ?? 'left', width, height });
}
