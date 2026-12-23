/** What each client character declares: its poses, the way it goes from one to another and how it is drawn. */
import type { ClientMood } from '../timeline.ts';
import type { Ctx } from './canvas.ts';

/** The numbers of a pose at a moment, already between two states, and what the drawing reads besides them. */
export type Pose<K extends string = string> = Record<K, number> & {
  /** Expression of the face: it changes early in the way from one state to another. */
  face: ClientMood;
  /** Seconds of the layer. */
  t: number;
  /** Opening of the mouth, 0 to 1, from the words of the narration. */
  mouth: number;
};

export interface Look<K extends string = string> {
  poses: Record<ClientMood, Record<K, number>>;
  /** From one state to another. */
  seconds: number;
  ease: (k: number) => number;
  /** Poses per second, for the ones that do not move on every frame. */
  fps?: number;
  /** Front hand (`mx`, `my`): from where its arm starts and how far it goes, in the px of the poses. */
  arm?: { x: number; y: number; length: number };
  /** Units of the drawing per px of the poses, when they are not the same. */
  cell?: number;
  /** Stage of 400 × 480 units, floor at y 440, facing right. */
  draw: (c: Ctx, pose: Pose<K>) => void;
}

export const look = <K extends string>(definition: Look<K>): Look<K> => definition;
