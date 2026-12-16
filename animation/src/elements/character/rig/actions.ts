/**
 * Action library of the rig: what a character DOES over time, as poses that
 * are pure functions of the frames elapsed since the action started.
 *
 * - Every character always breathes, sways a little and blinks (the "alive"
 *   layer), whatever the action.
 * - A timeline is a list of actions with a start frame; consecutive actions
 *   cross-fade over BLEND frames, each one keeping its own clock, so seeking
 *   to any frame gives the same pose as playing up to it.
 * - Lip flap comes from speech spans (word frames of the narration
 *   transcript, the temporal authority), never from audio analysis.
 * - Randomness is only `random(seed)` from the engine (blink phase, sway).
 */

import { Easing } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import { random } from '../../../time/random.ts';
import { spring } from '../../../time/spring.ts';
import { blendPose, reach, REST_POSE, SKELETON, type FacePose, type Pose } from './pose.ts';

export const ACTIONS = [
  'idle',
  'talk',
  'point',
  'shrug',
  'facepalm',
  'phone',
  'arms-crossed',
  'tap-foot',
  'check-watch',
  'sigh',
  'look-phone',
  'walk',
  'recoil',
  'thumbs-up',
  'hands-hips',
] as const;
export type ActionName = (typeof ACTIONS)[number];

export const EXPRESSIONS = ['neutral', 'annoyed', 'worried', 'smug', 'surprised', 'tired', 'happy'] as const;
export type Expression = (typeof EXPRESSIONS)[number];

export interface TimedAction {
  action: ActionName;
  /** First frame of the action (relative to the character's clock). */
  from: number;
  expression?: Expression;
  /** Head turn added to the three-quarter view, −1 … 1 (look back / look ahead). */
  turn?: number;
}

/** A span of frames in which the character speaks (one narration word). */
export interface SpeechSpan {
  start: number;
  end: number;
  /** Characters of the word: more letters, more mouth beats. */
  letters: number;
}

/** Cross-fade between consecutive actions, frames. */
export const BLEND = 6;
const FPS = 30;

const FACES: Record<Expression, Partial<FacePose>> = {
  neutral: {},
  annoyed: { brow: -0.6, browSlant: -0.9, smile: -0.35 },
  worried: { brow: 0.3, browSlant: 0.9, smile: -0.45 },
  smug: { brow: 0.2, browSlant: -0.2, smile: 0.75, open: 0.78 },
  surprised: { brow: 1, browSlant: 0.3, open: 1.25, smile: 0 },
  tired: { brow: -0.2, browSlant: 0.5, open: 0.6, smile: -0.25 },
  happy: { brow: 0.4, browSlant: 0.1, smile: 0.9 },
};

function withFace(pose: Pose, expression: Expression | undefined): Pose {
  if (!expression || expression === 'neutral') return pose;
  return { ...pose, face: { ...pose.face, ...FACES[expression] } };
}

const wave = (t: number, period: number, phase = 0) => Math.sin(((t / period) * 2 + phase) * Math.PI);
const ramp = (t: number, frames: number) => interpolate(t, [0, frames], [0, 1], { easing: Easing.inOut(Easing.cubic) });

/** The "alive" layer: breathing, a slow weight shift and a little head motion. `phase` de-syncs a crowd. */
export function idlePose(t: number, phase: number): Pose {
  const breath = wave(t + phase * 90, 84);
  return {
    ...REST_POSE,
    dx: 0.45 * wave(t + phase * 200, 150),
    dy: -0.3 * breath,
    stretch: 1 + 0.007 * breath,
    lean: 0.012 * wave(t + phase * 120, 150, 0.5),
    headTilt: 0.035 * wave(t + phase * 70, 110),
    near: { ...REST_POSE.near, raise: -0.1 + 0.025 * breath },
    far: { ...REST_POSE.far, raise: 0.1 - 0.02 * breath },
    face: { ...REST_POSE.face },
  };
}

/** Torso-local points the IK actions reach for (units; see pose.ts SKELETON). */
const FACE_FRONT = { x: 6.8, y: -37.5 };
const EAR_NEAR = { x: -8.6, y: -37 };

function poseOfAction(name: ActionName, t: number, phase: number): Pose {
  const base = idlePose(t, phase);
  switch (name) {
    case 'idle':
      return base;
    case 'talk': {
      const g = wave(t, 26);
      return {
        ...base,
        lean: base.lean + 0.035,
        headTilt: base.headTilt + 0.05 * wave(t, 16),
        near: { raise: 0.55 + 0.14 * g, bend: 1.15 + 0.3 * wave(t, 26, 0.6), hand: 'palm' },
      };
    }
    case 'point': {
      // Anticipation (pull back, crouch), thrust with a spring overshoot, then two small jabs.
      const pull = interpolate(t, [0, 5], [0, 1], { easing: Easing.out(Easing.quad) });
      const thrust = t < 5 ? 0 : spring({ frame: t - 5, fps: FPS, config: { mass: 0.7, stiffness: 260, damping: 13 } });
      const jab = t > 14 ? 0.05 * Math.max(0, wave(t - 14, 9)) * interpolate(t, [14, 40], [1, 0.3]) : 0;
      const raise = 0.1 + 0.5 * pull * (1 - thrust) + 1.62 * thrust + jab;
      return {
        ...base,
        lean: -0.06 * pull * (1 - thrust) + 0.085 * thrust,
        stretch: 1 - 0.035 * pull * (1 - thrust) + 0.025 * thrust * (1 - Math.min(1, (t - 5) / 12)),
        headTilt: base.headTilt + 0.06 * thrust,
        far: { raise, bend: 0.25 * (1 - thrust) + 0.04, hand: thrust > 0.3 ? 'point' : 'fist' },
        near: { raise: -0.25 * thrust - 0.08, bend: 0.4, hand: 'fist' },
      };
    }
    case 'shrug': {
      const k = ramp(t, 7) * (1 - 0.15 * Math.max(0, wave(t - 7, 40)));
      return {
        ...base,
        dy: base.dy - 1.4 * k,
        headTilt: base.headTilt - 0.14 * k,
        near: { raise: -0.4 * k - 0.1, bend: 0.2 - 1.5 * k, hand: 'palm' },
        far: { raise: 0.45 * k + 0.1, bend: 0.2 + 1.45 * k, hand: 'palm' },
      };
    }
    case 'facepalm': {
      const k = ramp(t, 8);
      const arm = reach(SKELETON.shoulderNear, FACE_FRONT, 1);
      return {
        ...base,
        lean: base.lean + 0.07 * k,
        stretch: 1 - 0.03 * k,
        headTilt: base.headTilt + 0.16 * k,
        near: { raise: interpolate(k, [0, 1], [REST_POSE.near.raise, arm.raise]), bend: interpolate(k, [0, 1], [REST_POSE.near.bend, arm.bend]), hand: 'open' },
        face: { ...base.face, open: 1 - 0.85 * k },
      };
    }
    case 'phone': {
      const k = ramp(t, 8);
      // Elbow up and out on the back side: the classic phone-at-the-ear silhouette (the other IK solution crosses the face).
      const arm = reach(SKELETON.shoulderNear, EAR_NEAR, -1);
      return {
        ...base,
        headTilt: base.headTilt - 0.12 * k,
        near: { raise: interpolate(k, [0, 1], [REST_POSE.near.raise, arm.raise]), bend: interpolate(k, [0, 1], [REST_POSE.near.bend, arm.bend]), hand: 'phone' },
        face: { ...base.face, gazeY: -0.4 * k, gazeX: 0.6 },
      };
    }
    case 'arms-crossed':
    case 'tap-foot': {
      const k = ramp(t, 8);
      const tap = name === 'tap-foot' ? Math.max(0, wave(t, 12)) : 0;
      return {
        ...base,
        near: { raise: interpolate(k, [0, 1], [-0.1, 0.62]), bend: interpolate(k, [0, 1], [0.18, 1.72]), hand: 'fist' },
        far: { raise: interpolate(k, [0, 1], [0.1, 0.5]), bend: interpolate(k, [0, 1], [0.18, 1.9]), hand: 'fist' },
        legFar: { swing: 0.04 + 0.1 * tap, bend: 0.15 * tap, lift: 1.6 * tap },
        headTilt: base.headTilt - 0.05 * k,
      };
    }
    case 'check-watch': {
      const k = ramp(t, 8);
      const arm = reach(SKELETON.shoulderFar, { x: 4, y: -21 }, -1);
      const glance = Math.max(0, wave(t, 50));
      return {
        ...base,
        headTilt: base.headTilt + 0.14 * k * glance,
        far: { raise: interpolate(k, [0, 1], [0.1, arm.raise]), bend: interpolate(k, [0, 1], [0.18, arm.bend]), hand: 'fist' },
        face: { ...base.face, gazeY: 0.9 * k * glance, gazeX: 0.5 },
      };
    }
    case 'sigh': {
      const s = 0.5 - 0.5 * Math.cos((Math.min(t, 45) / 45) * 2 * Math.PI);
      return {
        ...base,
        stretch: 1 + 0.03 * s - 0.025 * (t > 22 ? 1 - s : 0),
        dy: base.dy + 0.8 * s,
        headTilt: base.headTilt - 0.16 * s,
        face: { ...base.face, open: 1 - 0.5 * s, mouth: 0.35 * s },
      };
    }
    case 'look-phone': {
      const k = ramp(t, 8);
      const near = reach(SKELETON.shoulderNear, { x: 3.6, y: -9.5 }, -1);
      const far = reach(SKELETON.shoulderFar, { x: 6.5, y: -10 }, -1);
      return {
        ...base,
        headTilt: base.headTilt + 0.2 * k,
        near: { raise: interpolate(k, [0, 1], [-0.1, near.raise]), bend: interpolate(k, [0, 1], [0.18, near.bend]), hand: 'phone' },
        far: { raise: interpolate(k, [0, 1], [0.1, far.raise]), bend: interpolate(k, [0, 1], [0.18, far.bend]), hand: 'fist' },
        face: { ...base.face, gazeY: 0.9 * k, gazeX: 0.4 },
      };
    }
    case 'walk': {
      const ph = (t / 18) * 2 * Math.PI;
      const s = Math.sin(ph);
      return {
        ...base,
        dy: -1.3 * Math.abs(Math.cos(ph)),
        lean: 0.06,
        stretch: 1 + 0.015 * Math.cos(2 * ph),
        legNear: { swing: 0.42 * s, bend: 0.65 * Math.max(0, -s), lift: 1.4 * Math.max(0, -s) },
        legFar: { swing: -0.42 * s, bend: 0.65 * Math.max(0, s), lift: 1.4 * Math.max(0, s) },
        near: { raise: -0.36 * s - 0.05, bend: 0.35, hand: 'fist' },
        far: { raise: 0.36 * s + 0.05, bend: 0.35, hand: 'fist' },
      };
    }
    case 'recoil': {
      // Being blamed: a squash backwards on impact, then a springy recovery.
      const back = t < 3 ? interpolate(t, [0, 3], [0, 1]) : 1 - spring({ frame: t - 3, fps: FPS, config: { mass: 0.6, stiffness: 220, damping: 11 } });
      return {
        ...base,
        lean: base.lean - 0.14 * back,
        stretch: 1 - 0.1 * back,
        dx: base.dx - 1.6 * back,
        near: { raise: -0.1 - 0.4 * back, bend: 0.3 + 0.9 * back, hand: 'palm' },
        far: { raise: 0.1 + 0.5 * back, bend: 0.3 + 1.0 * back, hand: 'palm' },
        face: { ...base.face, open: 1 + 0.25 * back, brow: 0.9 * back, mouth: 0.45 * back },
      };
    }
    case 'thumbs-up': {
      // Far (forward) arm up in front of the chest, forearm vertical, thumb up; a confident lean back.
      const k = t < 4 ? 0 : spring({ frame: t - 4, fps: FPS, config: { mass: 0.7, stiffness: 240, damping: 14 } });
      return {
        ...base,
        lean: base.lean - 0.06 * k,
        stretch: 1 + 0.02 * k,
        headTilt: base.headTilt - 0.06 * k,
        far: { raise: 0.1 + 0.62 * k, bend: 0.18 + 1.95 * k, hand: k > 0.4 ? 'thumb' : 'fist' },
      };
    }
    case 'hands-hips': {
      const k = ramp(t, 8);
      // Fists on the hips, elbows out to both sides (IK solutions with the elbow away from the body).
      const near = reach(SKELETON.shoulderNear, { x: -10.6, y: -1.5 }, 1);
      const far = reach(SKELETON.shoulderFar, { x: 11.6, y: -1.5 }, -1);
      return {
        ...base,
        near: { raise: interpolate(k, [0, 1], [REST_POSE.near.raise, near.raise]), bend: interpolate(k, [0, 1], [REST_POSE.near.bend, near.bend]), hand: 'fist' },
        far: { raise: interpolate(k, [0, 1], [REST_POSE.far.raise, far.raise]), bend: interpolate(k, [0, 1], [REST_POSE.far.bend, far.bend]), hand: 'fist' },
      };
    }
  }
}

/** Eye openness of the blink at frame f: about every 3–5 s, de-synced per character by `seed`. */
export function blinkOpen(frame: number, seed: string): number {
  const period = 96 + Math.floor(random(`${seed}:blink-period`) * 70);
  const offset = Math.floor(random(`${seed}:blink-phase`) * period);
  const local = (((frame + offset) % period) + period) % period;
  if (local < 2) return 0.45;
  if (local < 4) return 0.05;
  if (local < 6) return 0.55;
  return 1;
}

/** Mouth opening from the speech spans at frame f: a beat per ~3 letters inside each word, closed between words. */
export function lipFlap(frame: number, spans: readonly SpeechSpan[]): number {
  for (const span of spans) {
    if (frame < span.start || frame >= span.end) continue;
    const beats = Math.max(1, Math.round(span.letters / 3));
    const u = (frame - span.start + 0.5) / (span.end - span.start);
    return 0.2 + 0.8 * Math.abs(Math.sin(Math.PI * beats * u));
  }
  return 0;
}

/**
 * Pose of a timeline at frame f. Actions sorted by `from` (ties keep list
 * order); before the first one the character idles. The active action fades in
 * over BLEND frames from the previous one, both evaluated on their own clocks.
 */
export function poseAt(timeline: readonly TimedAction[], frame: number, seed: string, speech: readonly SpeechSpan[] = []): Pose {
  const phase = random(`${seed}:phase`);
  const ordered = timeline.map((a, i) => ({ a, i })).sort((x, y) => x.a.from - y.a.from || x.i - y.i).map((x) => x.a);
  let current: TimedAction = { action: 'idle', from: Number.NEGATIVE_INFINITY };
  let previous: TimedAction | null = null;
  for (const item of ordered) {
    if (item.from <= frame) {
      previous = current;
      current = item;
    }
  }
  const evaluate = (item: TimedAction) => {
    const t = Number.isFinite(item.from) ? frame - item.from : frame;
    const pose = withFace(poseOfAction(item.action, t, phase), item.expression);
    return item.turn === undefined ? pose : { ...pose, headTurn: pose.headTurn + item.turn };
  };
  let pose = evaluate(current);
  if (previous && Number.isFinite(current.from) && frame - current.from < BLEND) {
    const w = Easing.inOut(Easing.quad)((frame - current.from) / BLEND);
    pose = blendPose(evaluate(previous), pose, w);
  }
  const blink = blinkOpen(frame, seed);
  const mouth = lipFlap(frame, speech);
  return {
    ...pose,
    face: { ...pose.face, open: pose.face.open * blink, mouth: Math.max(pose.face.mouth, mouth) },
  };
}
