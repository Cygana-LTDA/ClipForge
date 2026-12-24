/**
 * Grain on a 2D canvas, drawn in a layout effect.
 *
 * Why a layout effect is safe here: it is not animation state. It paints a
 * pure function of (seed, frame) and runs synchronously inside the runtime's
 * flushSync commit, so the canvas is complete before seek() resolves and the
 * capture happens. Static server rendering (tests) leaves the canvas blank,
 * which is fine: the pixels are covered by noise.ts tests.
 */

import { useLayoutEffect, useRef } from 'react';
import { useScreen } from '../../../runtime/screen.tsx';
import { fillGrain, grainCanvasSize } from './noise.ts';

export function GrainView({ seed, frame, opacity, grainSize }: { seed: number; frame: number; opacity: number; grainSize: number }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const screen = useScreen();
  const { width, height } = grainCanvasSize(grainSize, screen);
  useLayoutEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext('2d');
    if (!canvas || !ctx) return;
    const image = ctx.createImageData(width, height);
    fillGrain(image.data, width, height, seed, frame);
    ctx.putImageData(image, 0, 0);
  }, [seed, frame, width, height]);
  return (
    <canvas
      ref={ref}
      width={width}
      height={height}
      aria-hidden="true"
      style={{ position: 'absolute', left: 0, top: 0, width: screen.width, height: screen.height, opacity, imageRendering: 'pixelated', pointerEvents: 'none' }}
    />
  );
}
