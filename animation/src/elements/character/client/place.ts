/**
 * The scene that hosts a character says where it stands and at what size; the character draws itself there. It is drawn
 * twice: first its shadow, on the floor with the ones of the objects, then the figure, in its turn among them.
 */
import { createContext } from 'react';
import type { Pt } from '../../diagram/path.ts';

export interface StandingPlace {
  pass: 'shadow' | 'figure';
  /** Feet on the frame, and the height there of the place of the character. */
  feet: Pt;
  height: number;
  /** The most the figure may take from its feet to the top of its head, when what is above must stay in sight; a taller one gets smaller. */
  room?: number;
  /** Point of the frame the front hand goes to, and how much of the way it has gone. */
  reach?: Pt & { amount: number };
  /** Where one px of the figure goes in the shadow, to the right and up, and its color. */
  shadow: { right: Pt; up: Pt; color: string };
}

export const StandingPlaceContext = createContext<StandingPlace | null>(null);
