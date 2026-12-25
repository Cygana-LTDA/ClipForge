/**
 * Seeded film-grain noise (pure). The pixels of frame N depend only on
 * (seed, frame, size): rendering frames in any order, or twice, gives the
 * same bytes. Math.random is never used (determinism lint).
 *
 * xorshift32 instead of time/random's per-call hash: a 540 × 960 grain needs
 * ~500k values per frame, and a tight integer loop keeps that at a few ms.
 * The stream is seeded per frame from the same FNV-1a/finalizer family, so
 * nearby frames still get unrelated noise.
 */

import { random } from '../../../time/random.ts';

/** Non-zero 32-bit state for (seed, frame). */
export function grainState(seed: number, frame: number): number {
  const state = Math.floor(random(`grain:${seed}:${frame}`) * 4294967296) >>> 0;
  return state === 0 ? 0x9e3779b9 : state;
}

/**
 * Fills `out` (RGBA, width × height) with gray noise. Each gray level is the
 * mean of two uniform bytes (triangular distribution around 127.5), which
 * reads as film grain rather than harsh salt-and-pepper. Alpha is opaque; the
 * layer's CSS opacity sets the strength.
 */
export function fillGrain(out: Uint8ClampedArray | Uint8Array, width: number, height: number, seed: number, frame: number): void {
  const pixels = width * height;
  if (out.length < pixels * 4) throw new RangeError('fillGrain: buffer menor que width × height × 4');
  let s = grainState(seed, frame);
  for (let i = 0; i < pixels; i += 2) {
    s ^= s << 13;
    s ^= s >>> 17;
    s ^= s << 5;
    const a = ((s & 0xff) + ((s >>> 8) & 0xff)) >> 1;
    const b = (((s >>> 16) & 0xff) + ((s >>> 24) & 0xff)) >> 1;
    let o = i * 4;
    out[o] = a;
    out[o + 1] = a;
    out[o + 2] = a;
    out[o + 3] = 255;
    if (i + 1 < pixels) {
      o += 4;
      out[o] = b;
      out[o + 1] = b;
      out[o + 2] = b;
      out[o + 3] = 255;
    }
  }
}

/** Canvas size of the grain for a grain size in frame pixels: one value per grain, so a grain has the same size on both screens. */
export function grainCanvasSize(grainSize: number, screen = { width: 1080, height: 1920 }): { width: number; height: number } {
  return { width: Math.ceil(screen.width / grainSize), height: Math.ceil(screen.height / grainSize) };
}
