/**
 * Skeleton and pose of the rig.
 *
 * Units: the character is 100 units tall, feet on y = 0, head top near
 * y = −99 (y points down, as on screen), facing +x in a three-quarter view.
 * The far arm (+x side, turned away from the camera) is drawn behind the
 * torso, the near arm (−x side) in front. A pose is plain numbers, so two poses
 * blend linearly and any frame is computed directly (no simulation state).
 */

import type { Pt } from './geom.ts';

export const HAND_SHAPES = ['open', 'fist', 'point', 'phone', 'thumb', 'palm'] as const;
export type HandShape = (typeof HAND_SHAPES)[number];

export interface ArmPose {
  /** Upper-arm angle from hanging straight down, radians; + swings toward +x (forward). */
  raise: number;
  /** Elbow angle added to the upper arm for the forearm, radians; + folds forward/up. */
  bend: number;
  hand: HandShape;
}

export interface LegPose {
  /** Thigh angle from vertical, radians; + forward. */
  swing: number;
  /** Knee bend (shin folds backward), radians ≥ 0. */
  bend: number;
  /** Foot lift above the ground for a step or a tap, units. */
  lift: number;
}

export interface FacePose {
  /** Eye openness 0 (closed) … 1 (open); above 1 = wide (surprise). */
  open: number;
  /** Gaze of the pupils, −1 … 1 on each axis. */
  gazeX: number;
  gazeY: number;
  /** Brow height −1 (low, frowning) … 1 (raised). */
  brow: number;
  /** Brow slant: + raises the inner ends (worried), − lowers them (annoyed). */
  browSlant: number;
  /** Mouth opening 0 … 1 (lip flap and shouts). */
  mouth: number;
  /** Mouth curve −1 (frown) … 1 (smile). */
  smile: number;
}

export interface Pose {
  /** Root offset, units (bob, sway, hop). */
  dx: number;
  dy: number;
  /** Torso rotation about the hips, radians; + leans forward (+x). */
  lean: number;
  /** Squash and stretch about the feet: > 1 taller and thinner, < 1 shorter and wider (volume kept). */
  stretch: number;
  /** Head tilt about the neck, radians; + toward +x. */
  headTilt: number;
  /** Head turn added to the three-quarter view: −1 looks back (−x), +1 full profile forward. */
  headTurn: number;
  near: ArmPose;
  far: ArmPose;
  legNear: LegPose;
  legFar: LegPose;
  face: FacePose;
}

/** Joints of the rest skeleton (units). Torso-local points are relative to HIP. */
export const SKELETON = {
  hip: { x: 0, y: -42 },
  legNear: { x: -4.4, y: -41.5 },
  legFar: { x: 4.6, y: -41.5 },
  thigh: 19.6,
  shin: 19.2,
  /** Torso-local. */
  shoulderNear: { x: -9.8, y: -23.4 },
  shoulderFar: { x: 10.8, y: -23.8 },
  neck: { x: 0.9, y: -26.4 },
  /** Head-local center relative to the neck pivot. */
  headCenter: { x: 0.7, y: -12.2 },
  headRx: 10.9,
  headRy: 12.3,
  upperArm: 14.6,
  forearm: 13.6,
  hand: 3.7,
} as const;

export const REST_POSE: Pose = {
  dx: 0,
  dy: 0,
  lean: 0,
  stretch: 1,
  headTilt: 0,
  headTurn: 0,
  near: { raise: -0.1, bend: 0.18, hand: 'open' },
  far: { raise: 0.1, bend: 0.18, hand: 'open' },
  legNear: { swing: -0.03, bend: 0, lift: 0 },
  legFar: { swing: 0.04, bend: 0, lift: 0 },
  face: { open: 1, gazeX: 0.3, gazeY: 0, brow: 0, browSlant: 0, mouth: 0, smile: 0.1 },
};

const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

function blendArm(a: ArmPose, b: ArmPose, t: number): ArmPose {
  return { raise: lerp(a.raise, b.raise, t), bend: lerp(a.bend, b.bend, t), hand: t < 0.5 ? a.hand : b.hand };
}

function blendLeg(a: LegPose, b: LegPose, t: number): LegPose {
  return { swing: lerp(a.swing, b.swing, t), bend: lerp(a.bend, b.bend, t), lift: lerp(a.lift, b.lift, t) };
}

/** Linear blend of two poses (t = 0 → a, 1 → b); discrete fields (hand shapes) switch at the middle. */
export function blendPose(a: Pose, b: Pose, t: number): Pose {
  if (t <= 0) return a;
  if (t >= 1) return b;
  const face: FacePose = {
    open: lerp(a.face.open, b.face.open, t),
    gazeX: lerp(a.face.gazeX, b.face.gazeX, t),
    gazeY: lerp(a.face.gazeY, b.face.gazeY, t),
    brow: lerp(a.face.brow, b.face.brow, t),
    browSlant: lerp(a.face.browSlant, b.face.browSlant, t),
    mouth: lerp(a.face.mouth, b.face.mouth, t),
    smile: lerp(a.face.smile, b.face.smile, t),
  };
  return {
    dx: lerp(a.dx, b.dx, t),
    dy: lerp(a.dy, b.dy, t),
    lean: lerp(a.lean, b.lean, t),
    stretch: lerp(a.stretch, b.stretch, t),
    headTilt: lerp(a.headTilt, b.headTilt, t),
    headTurn: lerp(a.headTurn, b.headTurn, t),
    near: blendArm(a.near, b.near, t),
    far: blendArm(a.far, b.far, t),
    legNear: blendLeg(a.legNear, b.legNear, t),
    legFar: blendLeg(a.legFar, b.legFar, t),
    face,
  };
}

/** Direction of an angle measured from straight down, + toward +x. */
export function limbDir(angle: number): Pt {
  return { x: Math.sin(angle), y: Math.cos(angle) };
}

/**
 * Two-bone inverse kinematics: the (raise, bend) that put the hand of an arm
 * rooted at `shoulder` on `target` (same space). `elbowOut` picks the side the
 * elbow bends to (+1 toward −x, the usual for a hand raised in front). An
 * unreachable target gets the straight arm pointing at it.
 */
export function reach(shoulder: Pt, target: Pt, elbowOut: 1 | -1 = 1, upper: number = SKELETON.upperArm, fore: number = SKELETON.forearm): { raise: number; bend: number } {
  const dx = target.x - shoulder.x;
  const dy = target.y - shoulder.y;
  const dist = Math.min(Math.hypot(dx, dy), upper + fore - 1e-6);
  const toTarget = Math.atan2(dx, dy); // angle from straight down, + toward +x
  // Law of cosines: angle at the shoulder between the upper arm and the shoulder→target line.
  const cosA = (upper * upper + dist * dist - fore * fore) / (2 * upper * dist);
  const a = Math.acos(Math.min(1, Math.max(-1, cosA)));
  const cosE = (upper * upper + fore * fore - dist * dist) / (2 * upper * fore);
  const elbow = Math.PI - Math.acos(Math.min(1, Math.max(-1, cosE)));
  const raise = toTarget - elbowOut * a;
  return { raise, bend: elbowOut * elbow };
}
