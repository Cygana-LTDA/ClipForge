/**
 * Easing functions: pure maps from progress t in [0, 1] to eased progress.
 *
 * Determinism: every function here is a closed-form expression of `t` (or a
 * fixed-iteration solver for cubic-bezier), so the same input gives the same
 * output on every call, in any order. Nothing reads a clock.
 */

export type EasingFn = (t: number) => number;

export const linear: EasingFn = (t) => t;

export const quad: EasingFn = (t) => t * t;
export const cubic: EasingFn = (t) => t * t * t;
export const quart: EasingFn = (t) => t * t * t * t;
export const quint: EasingFn = (t) => t * t * t * t * t;
export const sine: EasingFn = (t) => 1 - Math.cos((t * Math.PI) / 2);
export const circle: EasingFn = (t) => 1 - Math.sqrt(1 - t * t);
export const expo: EasingFn = (t) => (t <= 0 ? 0 : Math.pow(2, 10 * (t - 1)));

export function poly(exponent: number): EasingFn {
  return (t) => Math.pow(t, exponent);
}

/** Anticipation curve: dips below 0 before rising. `overshoot` 1.70158 is the classic value. */
export function back(overshoot = 1.70158): EasingFn {
  return (t) => t * t * ((overshoot + 1) * t - overshoot);
}

/** Turns an "in" curve into its "out" mirror. */
export function easeOut(fn: EasingFn): EasingFn {
  return (t) => 1 - fn(1 - t);
}

/** Symmetric in-out built from an "in" curve. */
export function easeInOut(fn: EasingFn): EasingFn {
  return (t) => (t < 0.5 ? fn(t * 2) / 2 : 1 - fn((1 - t) * 2) / 2);
}

/** Identity wrapper, for symmetry with easeOut/easeInOut in call sites. */
export function easeIn(fn: EasingFn): EasingFn {
  return fn;
}

// Cubic-bezier solver. The curve is x(s), y(s) for parameter s in [0, 1] with
// P0 = (0, 0) and P3 = (1, 1). For an input x we find s with x(s) = x and return
// y(s). Newton-Raphson converges fast on well-behaved curves; bisection is the
// fallback when the derivative is too flat. Both use a FIXED iteration budget so
// the result never depends on timing or history.
const NEWTON_ITERATIONS = 8;
const NEWTON_MIN_SLOPE = 1e-3;
const BISECTION_ITERATIONS = 40;
const SOLVE_EPSILON = 1e-7;

function bezierCoefficients(p1: number, p2: number): [number, number, number] {
  const c = 3 * p1;
  const b = 3 * (p2 - p1) - c;
  const a = 1 - c - b;
  return [a, b, c];
}

/**
 * CSS-compatible `cubic-bezier(x1, y1, x2, y2)`. x1 and x2 must be in [0, 1]
 * (as in CSS) so x(s) is monotonic and the inverse is unique.
 */
export function cubicBezier(x1: number, y1: number, x2: number, y2: number): EasingFn {
  if (!(x1 >= 0 && x1 <= 1 && x2 >= 0 && x2 <= 1)) {
    throw new RangeError(`cubicBezier: x1 and x2 must be in [0, 1] (got ${x1}, ${x2})`);
  }
  if (![y1, y2].every(Number.isFinite)) {
    throw new RangeError('cubicBezier: y1 and y2 must be finite');
  }
  if (x1 === y1 && x2 === y2) return linear;

  const [ax, bx, cx] = bezierCoefficients(x1, x2);
  const [ay, by, cy] = bezierCoefficients(y1, y2);
  const sampleX = (s: number) => ((ax * s + bx) * s + cx) * s;
  const sampleY = (s: number) => ((ay * s + by) * s + cy) * s;
  const slopeX = (s: number) => (3 * ax * s + 2 * bx) * s + cx;

  const solveS = (x: number): number => {
    let s = x;
    for (let i = 0; i < NEWTON_ITERATIONS; i++) {
      const err = sampleX(s) - x;
      if (Math.abs(err) < SOLVE_EPSILON) return s;
      const slope = slopeX(s);
      if (Math.abs(slope) < NEWTON_MIN_SLOPE) break;
      s -= err / slope;
    }
    let lo = 0;
    let hi = 1;
    s = x;
    for (let i = 0; i < BISECTION_ITERATIONS; i++) {
      const value = sampleX(s);
      if (Math.abs(value - x) < SOLVE_EPSILON) return s;
      if (value < x) lo = s;
      else hi = s;
      s = (lo + hi) / 2;
    }
    return s;
  };

  return (t) => {
    if (t <= 0) return 0;
    if (t >= 1) return 1;
    return sampleY(solveS(t));
  };
}

/** Named CSS timing functions, same control points as the CSS spec. */
export const css = {
  ease: cubicBezier(0.25, 0.1, 0.25, 1),
  easeIn: cubicBezier(0.42, 0, 1, 1),
  easeOut: cubicBezier(0, 0, 0.58, 1),
  easeInOut: cubicBezier(0.42, 0, 0.58, 1),
} as const;

/** Grouped export for call-site readability: `Easing.out(Easing.cubic)`. */
export const Easing = {
  linear,
  quad,
  cubic,
  quart,
  quint,
  sine,
  circle,
  expo,
  poly,
  back,
  in: easeIn,
  out: easeOut,
  inOut: easeInOut,
  bezier: cubicBezier,
  css,
} as const;
