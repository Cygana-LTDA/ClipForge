/**
 * The scene that hosts a character says where it stands and at what size; the character draws itself there. It is drawn
 * twice: first its shadow, on the floor with the ones of the objects, then the figure, in its turn among them.
 */
import { createContext } from 'react';
import type { Pt } from '../../diagram/path.ts';

/** A foot of someone who moves, from the point under the body, in units of the drawing: x to its side, z ahead. */
export interface FootAt {
  x: number;
  z: number;
  /** Where it looks from where the body looks, degrees. */
  toe: number;
  /** Off the floor, and how much of the heel or of the toes is up, units. */
  up: number;
  heel: number;
  toes: number;
}
/** What a scene that moves a character asks of it: everything is seen from the camera of that frame. */
export interface Staged {
  /** Where the body and the head face, degrees: 0 is the camera, 90 the right of the frame, 180 the back to us. */
  turn: number;
  look: number;
  /** The eyes from the middle of the face, units; and how much the head looks down, radians. */
  gaze: number;
  nod: number;
  /** The eyelids come down in the middle of a turn of the head. */
  blink: boolean;
  /** 0 still, 1 walking. */
  walk: number;
  /** How far the trunk goes ahead over the feet, degrees. */
  bend: number;
  /** Left and right of the drawing when it faces us. */
  feet: readonly [FootAt, FootAt];
}

export interface StandingPlace {
  pass: 'shadow' | 'figure';
  /** Feet on the frame, and the height there of the tallest character. */
  feet: Pt;
  height: number;
  /** The most the figure may take from its feet to the top of its head, when what is above must stay in sight; a taller one gets smaller. */
  room?: number;
  /** Point of the frame the front hand goes to, and how much of the way it has gone. */
  reach?: Pt & { amount: number; /** Ahead of the feet, to the camera, px of the frame. */ near?: number };
  /** Only the characters made of volumes can move. */
  staged?: Staged;
  /** Where one px of the figure goes in the shadow, to the right and up, and its color. */
  shadow: { right: Pt; up: Pt; color: string };
}

export const StandingPlaceContext = createContext<StandingPlace | null>(null);
