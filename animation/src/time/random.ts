/**
 * Seeded pseudo-randomness. The ONLY source of randomness allowed in
 * compositions (grain, particles, scramble, glitch): `Math.random` is blocked by
 * the determinism lint because it would make two renders of the same revision
 * differ.
 *
 * `random(seed)` is a pure hash: the same seed gives the same number on every
 * call, so frame N can use `random(`grain-${frame}`)` and get the same value no
 * matter which frames were rendered before it.
 */

export type Seed = string | number;

// FNV-1a over UTF-16 code units: simple, stable across engines.
function hashSeed(seed: Seed): number {
  const text = typeof seed === 'number' ? `n:${String(seed)}` : `s:${seed}`;
  let hash = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) {
    hash ^= text.charCodeAt(i);
    hash = Math.imul(hash, 0x01000193);
  }
  return hash >>> 0;
}

// 32-bit finalizer (xor-shift-multiply), spreads nearby inputs apart.
function mix32(value: number): number {
  let x = (value + 0x9e3779b9) | 0;
  x ^= x >>> 16;
  x = Math.imul(x, 0x21f0aaad);
  x ^= x >>> 15;
  x = Math.imul(x, 0x735a2d97);
  x ^= x >>> 15;
  return x >>> 0;
}

const TWO_POW_32 = 4294967296;

/** Number in [0, 1) fully determined by `seed`. */
export function random(seed: Seed): number {
  return mix32(hashSeed(seed)) / TWO_POW_32;
}

/** Number in [min, max) determined by `seed`. */
export function randomRange(seed: Seed, min: number, max: number): number {
  return min + (max - min) * random(seed);
}

/** Integer in [min, max] (inclusive) determined by `seed`. */
export function randomInt(seed: Seed, min: number, max: number): number {
  return min + Math.floor(random(seed) * (max - min + 1));
}

export interface RandomStream {
  /** Next number in [0, 1). */
  next(): number;
}

/**
 * Sequence of numbers from a seed, for building many values at once (e.g. the
 * positions of 200 particles). Create the stream inside the render from a
 * fixed seed; never keep it across frames, or the values would depend on how
 * many frames were rendered before.
 */
export function createRandom(seed: Seed): RandomStream {
  let state = hashSeed(seed);
  return {
    next() {
      state = (state + 0x6d2b79f5) | 0;
      return mix32(state) / TWO_POW_32;
    },
  };
}
