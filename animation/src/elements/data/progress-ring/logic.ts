/** Pure state of data.progress-ring (no React). */
import { countProgress } from '../count.ts';

/** Items already done and how much of each step is drawn (0..1) at a frame. */
export function ringSteps(frame: number, cues: readonly number[], stepFrames: number, curve: readonly [number, number, number, number]): { done: number; steps: number[] } {
  // The step starts moving on its cue; the count changes on the same frame, so number and ring agree.
  const steps = cues.map((cue) => (frame < cue ? 0 : countProgress(frame + 1, cue, stepFrames, curve)));
  return { done: cues.filter((cue) => frame >= cue).length, steps };
}

/** Start and sweep (radians, clockwise from the top) of step `index`; `gap` separates the arcs. */
export function stepArc(index: number, count: number, gap: number): { start: number; sweep: number } {
  const slice = (Math.PI * 2) / count;
  return { start: -Math.PI / 2 + index * slice + gap / 2, sweep: slice - gap };
}

/** Height of each item and largest text of the list of the horizontal: eight items still end above the caption area. */
export function listRows(count: number): { row: number; size: number } {
  const row = Math.min(120, Math.floor(620 / count));
  return { row, size: Math.min(64, Math.round(row * 0.6)) };
}
