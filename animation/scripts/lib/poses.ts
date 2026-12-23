// The document behind a sheet of poses: one scene per state of a character, seen from both sides, on a plain ground.
import { clientEntryV2 } from '../../src/elements/character/client/manifest.ts';
import { eyeEntry } from '../../src/elements/character/eye/manifest.ts';
import { teamEntry } from '../../src/elements/character/team/manifest.ts';
import type { CatalogEntry } from '../../src/manifest/types.ts';
import { ExampleError } from './example-error.ts';

const enumOf = (entry: CatalogEntry, prop: string): string[] => {
  const schema = entry.props[prop];
  if (schema?.type !== 'enum') throw new Error(`${entry.id}: ${prop} não é enum`);
  return schema.values;
};

interface Figure {
  entry: CatalogEntry;
  /** Prop with the state, and the props that name who it is. */
  state: 'mood' | 'pose';
  props: Record<string, unknown>;
  brand: string;
}

const EYE = 'eye';
export const FIGURES: readonly string[] = [...enumOf(clientEntryV2, 'who'), ...enumOf(teamEntry, 'who'), EYE];

function figureOf(who: string): Figure {
  if (who === EYE) return { entry: eyeEntry, state: 'pose', props: {}, brand: 'cygana' };
  for (const entry of [clientEntryV2, teamEntry]) if (enumOf(entry, 'who').includes(who)) return { entry, state: 'mood', props: { who }, brand: 'pixel' };
  throw new ExampleError(`personagem desconhecido: "${who}". Os que existem: ${FIGURES.join(', ')}.`);
}

/** The example the document starts from, for its narration: words 0 to 12 are said from frame 3 to 158, and it ends at 262. */
export const NARRATED = 'support-desk-person-demo.json';
const TALKING = { lines: [{ fromWord: 0, toWord: 12 }], turn: 110, right: 72, left: 120, durationFrames: 262 } as const;
/** The figure starts in its state, so any frame of the scene shows it. */
const STILL = { turn: 20, right: 10, left: 30, durationFrames: 40 } as const;

export interface Pose {
  /** As the document writes the state; `falando` is not written, it comes from the lines. */
  label: string;
  /** Frame with the figure facing each side. */
  right: number;
  left: number;
}

/** Brand and scenes that replace the ones of `NARRATED`, over a ground of one color, and the frames to capture. */
export function posesOf(who: string, ground: '#FFFFFF' | '#000000'): { brand: string; scenes: object[]; poses: Pose[] } {
  const { entry, state, props, brand } = figureOf(who);
  const poses: Pose[] = [];
  let [cursor, ids] = [0, 0];
  const id = () => `5a270000-0000-4000-8000-${String(++ids).padStart(12, '0')}`;
  const scene = (label: string, own: Record<string, unknown>, { turn, right, left, durationFrames }: { turn: number; right: number; left: number; durationFrames: number }) => {
    const figure = (faces: string, startFrame: number, endFrame: number) =>
      ({ id: id(), element: { id: entry.id, version: entry.version }, startFrame, endFrame, z: 1, props: { ...props, ...own, faces, shadow: false } });
    poses.push({ label, right: cursor + right, left: cursor + left });
    cursor += durationFrames;
    const back = { id: id(), element: { id: 'basic.solid', version: 1 }, startFrame: 0, endFrame: durationFrames, z: 0, props: { color: ground } };
    return { id: id(), name: label, kind: 'layers', timing: { durationFrames }, layers: [back, figure('right', 0, turn), figure('left', turn, durationFrames)] };
  };
  const { lines, ...talking } = TALKING;
  const scenes = [scene('falando', { lines }, talking), ...enumOf(entry, state).map((value) => scene(value, { [state]: value }, STILL))];
  return { brand, scenes, poses };
}
