/** Pure geometry of layout.split-screen (no React). */
import { cubicBezier } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import type { Rect } from '../../shared/rect.ts';

export interface SplitState {
  first: Rect;
  second: Rect;
  /** The line, already shortened when the parts are joining; null when there is none. */
  divider: Rect | null;
}

export interface SplitTiming {
  axis: 'vertical' | 'horizontal';
  from: number;
  to: number;
  frames: number;
  dividerWidth: number;
  joinAt?: number;
}

/** Areas of the two layers at a frame. Whole pixels: an edge between pixels would blend the two sides. */
export function splitAt(frame: number, start: number, props: SplitTiming, curve: readonly [number, number, number, number], { width: W, height: H } = { width: 1080, height: 1920 }): SplitState {
  const easing = cubicBezier(...curve);
  const moved = interpolate(frame, [start, start + props.frames], [0, 1], { easing });
  const vertical = props.axis === 'vertical';
  const length = vertical ? W : H;
  const cut = Math.round((props.from + (props.to - props.from) * moved) * length);
  const first: Rect = vertical ? { x: 0, y: 0, width: cut, height: H } : { x: 0, y: 0, width: W, height: cut };
  const second: Rect = vertical ? { x: cut, y: 0, width: W - cut, height: H } : { x: 0, y: cut, width: W, height: H - cut };
  const joined = props.joinAt === undefined ? 0 : interpolate(frame, [props.joinAt, props.joinAt + props.frames], [0, 1], { easing });
  // At the edge of the frame there are no two sides, so there is no line either.
  if (props.dividerWidth === 0 || joined >= 1 || cut <= 0 || cut >= length) return { first, second, divider: null };
  const across = vertical ? H : W;
  const span = Math.round(across * (1 - joined));
  const offset = Math.round((across - span) / 2);
  const edge = Math.round(cut - props.dividerWidth / 2);
  const divider: Rect = vertical ? { x: edge, y: offset, width: props.dividerWidth, height: span } : { x: offset, y: edge, width: span, height: props.dividerWidth };
  return { first, second, divider };
}
