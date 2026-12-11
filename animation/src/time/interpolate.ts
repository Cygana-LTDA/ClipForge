import type { EasingFn } from './easing.ts';

/**
 * What happens outside the input range:
 * - `clamp`: hold the first/last output value (the default here);
 * - `extend`: keep the slope of the outer segment;
 * - `identity`: return the input itself.
 */
export type Extrapolation = 'clamp' | 'extend' | 'identity';

export interface InterpolateOptions {
  easing?: EasingFn;
  extrapolateLeft?: Extrapolation;
  extrapolateRight?: Extrapolation;
  /** Shorthand: `true` sets both sides to `clamp`, `false` to `extend`. */
  clamp?: boolean;
}

function assertRanges(input: readonly number[], output: readonly number[]): void {
  if (input.length < 2 || input.length !== output.length) {
    throw new RangeError(
      `interpolate: inputRange and outputRange need the same length (>= 2), got ${input.length} and ${output.length}`,
    );
  }
  for (let i = 0; i < input.length; i++) {
    if (!Number.isFinite(input[i]) || !Number.isFinite(output[i])) {
      throw new RangeError('interpolate: ranges must contain only finite numbers');
    }
    if (i > 0 && !(input[i] > input[i - 1])) {
      throw new RangeError('interpolate: inputRange must be strictly increasing');
    }
  }
}

/**
 * Maps `value` from `inputRange` to `outputRange`, piecewise linearly, with an
 * optional easing applied inside each segment.
 *
 * The default extrapolation is `clamp` on both sides, unlike some libraries:
 * an animation driven by the frame should hold its end state rather than drift
 * when the frame passes the range, which is the common case in templates.
 */
export function interpolate(
  value: number,
  inputRange: readonly number[],
  outputRange: readonly number[],
  options: InterpolateOptions = {},
): number {
  assertRanges(inputRange, outputRange);
  if (!Number.isFinite(value)) {
    throw new RangeError(`interpolate: value must be finite (got ${value})`);
  }
  const fallback: Extrapolation = options.clamp === false ? 'extend' : 'clamp';
  const left = options.extrapolateLeft ?? fallback;
  const right = options.extrapolateRight ?? fallback;
  const easing = options.easing;
  const last = inputRange.length - 1;

  if (value < inputRange[0]) {
    if (left === 'clamp') return outputRange[0];
    if (left === 'identity') return value;
  }
  if (value > inputRange[last]) {
    if (right === 'clamp') return outputRange[last];
    if (right === 'identity') return value;
  }

  // Segment containing the value; values outside use the outer segment (extend).
  let segment = 0;
  while (segment < last - 1 && value > inputRange[segment + 1]) segment++;

  const x0 = inputRange[segment];
  const x1 = inputRange[segment + 1];
  const y0 = outputRange[segment];
  const y1 = outputRange[segment + 1];
  let t = (value - x0) / (x1 - x0);
  // Easing is only defined inside [0, 1]; extension stays linear outside.
  if (easing && t >= 0 && t <= 1) t = easing(t);
  return y0 + (y1 - y0) * t;
}

/** Clamped 0..1 progress of `frame` through [from, from + duration). */
export function progress(frame: number, from: number, duration: number, easing?: EasingFn): number {
  if (!(duration > 0)) throw new RangeError(`progress: duration must be > 0 (got ${duration})`);
  return interpolate(frame, [from, from + duration], [0, 1], easing ? { easing } : {});
}

/** Linear blend between two numbers. */
export function mix(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

/** Interpolates between two #RRGGBB colors; returns #rrggbb. */
export function interpolateColor(t: number, from: string, to: string): string {
  const a = parseHex(from);
  const b = parseHex(to);
  const k = Math.min(1, Math.max(0, t));
  const channel = (i: number) => Math.round(mix(a[i], b[i], k)).toString(16).padStart(2, '0');
  return `#${channel(0)}${channel(1)}${channel(2)}`;
}

function parseHex(hex: string): [number, number, number] {
  const match = /^#([0-9a-fA-F]{2})([0-9a-fA-F]{2})([0-9a-fA-F]{2})$/.exec(hex);
  if (!match) throw new RangeError(`interpolateColor: expected #RRGGBB, got ${hex}`);
  return [parseInt(match[1], 16), parseInt(match[2], 16), parseInt(match[3], 16)];
}
