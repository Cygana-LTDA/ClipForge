import type { CSSProperties } from 'react';

export interface MovePose {
  x: number;
  y: number;
  scale: number;
  rotation: number;
  opacity: number;
}

/**
 * CSS of a pose: scale, then rotation, then position. Decimals are fixed, so the text is the same on every machine. A
 * layer in its own place gets no style at all, and its pixels are then the ones it has without a host.
 */
export function moveStyle({ x, y, scale, rotation, opacity }: MovePose, pivotX?: number, pivotY?: number): CSSProperties {
  const [dx, dy, turn] = [x, y, rotation].map((value) => value.toFixed(3));
  const size = scale.toFixed(5);
  const alpha = Number(opacity.toFixed(4));
  const moved = Number(dx) !== 0 || Number(dy) !== 0 || Number(turn) % 360 !== 0 || Number(size) !== 1;
  return {
    ...(moved && {
      transform: `translate(${dx}px, ${dy}px) rotate(${turn}deg) scale(${size})`,
      transformOrigin: `${origin(pivotX)} ${origin(pivotY)}`,
    }),
    ...(alpha < 1 && { opacity: alpha }),
  };
}

const origin = (px: number | undefined) => (px === undefined ? '50%' : `${px}px`);
