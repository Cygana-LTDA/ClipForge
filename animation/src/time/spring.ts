/**
 * Deterministic spring.
 *
 * The value at a frame comes from the CLOSED-FORM solution of a damped harmonic
 * oscillator, not from stepping a simulation. That makes `spring` a pure
 * function of (frame, fps, config): seeking to frame 200 directly gives exactly
 * the same number as playing frames 0..200, which the seek-based renderer and
 * the scrubbing Player both rely on.
 */

export interface SpringConfig {
  /** Mass of the body; higher = slower, heavier motion. */
  mass: number;
  /** Spring stiffness; higher = faster, snappier. */
  stiffness: number;
  /** Damping coefficient; higher = less oscillation. */
  damping: number;
  /** Stop at the target instead of overshooting it. */
  overshootClamping: boolean;
}

export const defaultSpringConfig: SpringConfig = {
  mass: 1,
  stiffness: 100,
  damping: 10,
  overshootClamping: false,
};

export interface SpringOptions {
  frame: number;
  fps: number;
  config?: Partial<SpringConfig>;
  from?: number;
  to?: number;
  /** Initial velocity in units per second. */
  velocity?: number;
  /**
   * Stretch or compress time so the spring settles after exactly this many
   * frames. The settle frame is measured with the same closed form.
   */
  durationInFrames?: number;
  /** Frames to wait before the spring starts. */
  delay?: number;
}

function resolveConfig(partial?: Partial<SpringConfig>): SpringConfig {
  const config = { ...defaultSpringConfig, ...partial };
  if (!(config.mass > 0) || !(config.stiffness > 0) || !(config.damping >= 0)) {
    throw new RangeError('spring: mass and stiffness must be > 0 and damping >= 0');
  }
  return config;
}

/** Displacement from the target at time t (seconds), starting at x0 with velocity v0. */
function displacement(t: number, x0: number, v0: number, config: SpringConfig): number {
  const omega0 = Math.sqrt(config.stiffness / config.mass);
  const zeta = config.damping / (2 * Math.sqrt(config.stiffness * config.mass));
  if (zeta < 1) {
    const omegaD = omega0 * Math.sqrt(1 - zeta * zeta);
    const envelope = Math.exp(-zeta * omega0 * t);
    return envelope * (x0 * Math.cos(omegaD * t) + ((v0 + zeta * omega0 * x0) / omegaD) * Math.sin(omegaD * t));
  }
  if (zeta === 1) {
    return Math.exp(-omega0 * t) * (x0 + (v0 + omega0 * x0) * t);
  }
  const root = Math.sqrt(zeta * zeta - 1);
  const r1 = -omega0 * (zeta - root);
  const r2 = -omega0 * (zeta + root);
  const c2 = (v0 - r1 * x0) / (r2 - r1);
  const c1 = x0 - c2;
  return c1 * Math.exp(r1 * t) + c2 * Math.exp(r2 * t);
}

/** Normalized (0 -> 1) spring value at time t, without time scaling. */
function normalizedAt(t: number, velocity: number, config: SpringConfig): number {
  if (t <= 0) return 0;
  const value = 1 + displacement(t, -1, velocity, config);
  if (config.overshootClamping && value > 1) return 1;
  return value;
}

// Bounded search so a pathological config cannot spin forever: 10 minutes of
// frames at the given fps is far beyond any scene in the 180 s document limit.
const MAX_SETTLE_SECONDS = 600;

/**
 * First frame from which the normalized spring stays within `threshold` of the
 * target (checked over a short look-ahead window so an oscillation crossing the
 * target does not count as settled).
 */
export function springSettleFrame(
  fps: number,
  config?: Partial<SpringConfig>,
  threshold = 0.001,
  velocity = 0,
): number {
  if (!(fps > 0)) throw new RangeError('springSettleFrame: fps must be > 0');
  const resolved = resolveConfig(config);
  const maxFrame = Math.ceil(MAX_SETTLE_SECONDS * fps);
  const window = Math.max(1, Math.round(fps / 2));
  let stableSince = -1;
  for (let frame = 0; frame <= maxFrame; frame++) {
    const close = Math.abs(1 - normalizedAt(frame / fps, velocity, resolved)) < threshold;
    if (close) {
      if (stableSince < 0) stableSince = frame;
      if (frame - stableSince >= window) return stableSince;
    } else {
      stableSince = -1;
    }
  }
  return maxFrame;
}

/** Spring value at `frame` (frames before `delay` return `from`). */
export function spring(options: SpringOptions): number {
  const { frame, fps } = options;
  if (!Number.isFinite(frame)) throw new RangeError('spring: frame must be finite');
  if (!(fps > 0)) throw new RangeError('spring: fps must be > 0');
  const config = resolveConfig(options.config);
  const from = options.from ?? 0;
  const to = options.to ?? 1;
  const velocity = options.velocity ?? 0;
  let localFrame = frame - (options.delay ?? 0);
  if (options.durationInFrames !== undefined) {
    if (!(options.durationInFrames > 0)) throw new RangeError('spring: durationInFrames must be > 0');
    const natural = springSettleFrame(fps, config, 0.001, velocity);
    localFrame = natural > 0 ? (localFrame * natural) / options.durationInFrames : localFrame;
  }
  const normalized = normalizedAt(localFrame / fps, velocity, config);
  return from + (to - from) * normalized;
}
