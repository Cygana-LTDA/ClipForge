import type { CSSProperties } from 'react';
import type { Track } from '../../../time/track.ts';

export interface MovePose {
  x: number;
  y: number;
  scale: number;
  rotation: number;
  opacity: number;
  /** Share of the height lost at this frame (squashAt). */
  squash?: number;
}

/** Frames on each side of a beat until the icon has its shape again. */
const SQUASH_REACH = 2;

/**
 * How much the content is squashed at a frame of a `y` that bounces. Each beat squashes less, like the speed it hits with:
 * √height of the one before. The last one falls on the last frame of the stretch, and squashing there would leave the icon
 * deformed for the rest of the layer.
 */
export function squashAt(y: Track, frame: number, squash: number): number {
  if (squash === 0 || y.kind !== 'points') return 0;
  let most = 0;
  y.points.slice(0, -1).forEach(({ frame: start, curve }, i) => {
    if (curve.kind !== 'bounce') return;
    const length = y.points[i + 1].frame - start;
    const weaker = Math.sqrt(Number(curve.text.slice(curve.text.indexOf(',') + 1, -1)));
    curve.stretches!.slice(0, -1).forEach((end, beat) => {
      const near = Math.max(0, 1 - Math.abs(frame - (start + end * length)) / SQUASH_REACH);
      most = Math.max(most, squash * weaker ** beat * near);
    });
  });
  return most;
}

/**
 * CSS of a pose: scale, then rotation, then position. Decimals are fixed, so the text is the same on every machine. A
 * layer in its own place gets no style at all, and its pixels are then the ones it has without a host.
 */
export function moveStyle({ x, y, scale, rotation, opacity, squash = 0 }: MovePose, pivotX?: number, pivotY?: number): CSSProperties {
  const [dx, dy, turn] = [x, y, rotation].map((value) => value.toFixed(3));
  const size = scale.toFixed(5);
  // The floor is level even when the icon is not: it squashes on the screen, after turning. What it loses in height it gains
  // in width.
  const flat = squash > 0 ? ` scale(${(1 / (1 - squash)).toFixed(5)}, ${(1 - squash).toFixed(5)})` : '';
  const alpha = Number(opacity.toFixed(4));
  const moved = Number(dx) !== 0 || Number(dy) !== 0 || Number(turn) % 360 !== 0 || Number(size) !== 1 || flat !== '';
  return {
    ...(moved && {
      transform: `translate(${dx}px, ${dy}px)${flat} rotate(${turn}deg) scale(${size})`,
      transformOrigin: `${origin(pivotX)} ${origin(pivotY)}`,
    }),
    ...(alpha < 1 && { opacity: alpha }),
  };
}

const origin = (px: number | undefined) => (px === undefined ? '50%' : `${px}px`);
