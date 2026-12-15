/** Pose timeline and idle motion of the mascot (pure, no React). */

import { Easing } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import type { MascotCorner, MascotPose, MascotPoseChange } from './manifest.ts';

/**
 * Pose at a frame: the last change whose `from` is ≤ frame, in `from` order
 * (ties: the later item of the list wins). Before the first change, `idle`
 * since frame 0. `since` is the frame the pose started, for the swap pop.
 */
export function activePose(changes: readonly MascotPoseChange[] | undefined, frame: number): { pose: MascotPose; since: number } {
  let current: { pose: MascotPose; since: number } = { pose: 'idle', since: 0 };
  const ordered = (changes ?? []).map((change, i) => ({ change, i })).sort((a, b) => a.change.from - b.change.from || a.i - b.i);
  for (const { change } of ordered) {
    if (change.from <= frame) current = { pose: change.pose, since: change.from };
  }
  return current;
}

/** Scale pop when a pose starts (1.12 → 1 over 6 frames). */
export function posePop(framesSincePose: number): number {
  return interpolate(framesSincePose, [0, 6], [1.12, 1], { easing: Easing.out(Easing.cubic) });
}

/** Idle bob in px: a 2 s sine of ±6 px, from the frame only. */
export function bobOffset(frame: number): number {
  return Math.sin((frame / 60) * 2 * Math.PI) * 6;
}

/** Eyes closed for 3 frames every 3.4 s (102 frames), offset so frame 0 is open. */
export function isBlinking(frame: number): boolean {
  const phase = (frame + 51) % 102;
  return phase < 3;
}

/** Box of the mascot for a corner: bottom edge at 1780 (inside 75–100%), 60 px from the side. */
export function mascotBox(corner: MascotCorner, size: number): { left: number; top: number } {
  const top = 1780 - size;
  return { left: corner === 'bottom-left' ? 60 : 1080 - 60 - size, top };
}
