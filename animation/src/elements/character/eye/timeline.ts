/** What the eye is doing at each frame (pure): its pose, its voice and when it blinks. */
import type { ResolvedWord } from '../../../composition/types.ts';
import { beatAt, syllables, type Line } from '../client/timeline.ts';
import { clamp, mixPose, noise, POSES, smooth, type EyePose, type PoseName } from './drawing.ts';

export interface PoseChange {
  /** Frame of the layer. */
  at: number;
  pose: PoseName;
}

/** The poses the document asks for, with the one of each line of speech on top: after it, back to the pose of that moment. */
export function poseTimeline(poses: readonly PoseChange[], lines: readonly { start: number; end: number; pose?: PoseName }[]): PoseChange[] {
  const base = [...poses].sort((a, b) => a.at - b.at);
  const at = (frame: number): PoseName => lines.find((line) => line.pose && frame >= line.start && frame < line.end)?.pose ?? [...base].reverse().find((change) => change.at <= frame)?.pose ?? base[0].pose;
  const frames = [...new Set([0, ...base.map((change) => change.at), ...lines.flatMap(({ start, end }) => [start, end])])].filter((frame) => frame >= 0).sort((a, b) => a - b);
  return frames.map((frame) => ({ at: frame, pose: at(frame) })).filter((change, i, all) => i === 0 || change.pose !== all[i - 1].pose);
}

const TURNS = 0.26;
/** It goes a little past the pose and comes back. */
const past = (k: number) => 1 + 2.35 * (clamp(k) - 1) ** 3 + 1.35 * (clamp(k) - 1) ** 2;

/** Seconds between two blinks: from 1.5 to 4.3, about 2.9. The first one is near the first second. */
const blinkAt = (i: number) => 1.6 + i * 2.9 + noise(i + 5) * 1.4 - 0.7;
export function blink(t: number): number {
  const i = Math.max(0, Math.round((t - 1.6) / 2.9));
  return Math.max(0, ...[i - 1, i, i + 1].filter((n) => n >= 0).map((n) => 1 - Math.abs(t - blinkAt(n)) / 0.1));
}

/** How much of the voice is in the ring, 0 to 1: a long word, or the last one of a sentence, more than the others. */
export function voiceAt(words: readonly ResolvedWord[], lines: readonly Line[], frame: number, fps: number): number {
  let voice = 0;
  for (const word of words) {
    if (!lines.some(({ from, to }) => word.index >= from && word.index <= to)) continue;
    const since = (frame - word.startFrame) / fps;
    if (since <= -0.12 || since >= 0.72) continue;
    const weight = syllables(word.text) >= 3 || /[.!?…]$/u.test(word.text) ? 1 : 0.35;
    voice = Math.max(voice, weight * (since < 0 ? smooth((since + 0.12) / 0.12) : 1 - smooth((since - 0.12) / 0.6)));
  }
  return voice;
}

export interface Speech {
  words: readonly ResolvedWord[];
  lines: readonly Line[];
  /** Frame of the piece, the one of the words. */
  absolute: number;
}

/** Hands of the pose go up this much at the start of a word it says, units. */
const BEAT = 10;

/** Pose and voice at a frame of the layer. */
export function eyeAt(changes: readonly PoseChange[], frame: number, fps: number, { words, lines, absolute }: Speech): { pose: EyePose; voice: number; t: number } {
  const t = frame / fps;
  let i = changes.length - 1;
  while (i > 0 && frame < changes[i].at) i--;
  const to = POSES[changes[i].pose];
  // The first pose has always been there: frame 0 already reads.
  const pose = i === 0 ? to : mixPose(POSES[changes[i - 1].pose], to, past((frame - changes[i].at) / fps / TURNS));
  const voice = voiceAt(words, lines, absolute, fps);
  const beat = beatAt(words, lines, absolute) * BEAT;
  const lids = blink(t);
  return {
    t,
    voice,
    pose: {
      ...pose,
      // Smiling it has no ring to hide.
      lid: Math.max(clamp(pose.lid), pose.smile > 0.5 ? 0 : lids > 0.5 ? 1 : lids),
      lean: pose.lean + Math.sin(t * 3.1) * (voice > 0 ? 0.02 : 0.004),
      sx: pose.sx * (1 - voice * 0.03),
      sy: pose.sy * (1 + voice * 0.05),
      left: { ...pose.left, y: pose.left.y - beat },
      right: { ...pose.right, y: pose.right.y - beat },
    },
  };
}
