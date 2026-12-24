/** Animated values inside a component (docs/index.html#animacao-documento, «Valor animado»). */
import { useFrameInfo } from '../../runtime/frame-context.tsx';
import { useNarrationWords } from '../../runtime/words.tsx';
import { resolveTrack, trackAt, wordFrameFrom, type Track } from '../../time/track.ts';

/** A `track` prop as the document writes it; the validator already refused everything else. */
export type TrackValue = ({ value: number } | { points: readonly object[]; repeat?: object }) & { wobble?: object };

export interface Tracks {
  /** Value at the current frame of the layer, or of the template scene. */
  at(value: TrackValue, prop: string): number;
  /** The whole movement, for what depends on more than the value of now. */
  read(value: TrackValue, prop: string): Track;
  frame: number;
}

/**
 * Reads `track` props. A value that does not read fails the frame: a guess would put the drawing somewhere else and nobody
 * would notice. `prop` is the name of the property, which is part of the seed of a wobble.
 */
export function useTracks(): Tracks {
  const { frame, absoluteFrame, durationInFrames } = useFrameInfo();
  const words = useNarrationWords();
  const wordFrame = words.length > 0 ? wordFrameFrom(words, absoluteFrame - frame) : undefined;
  const read = (value: TrackValue, prop: string) => {
    const { track, issues } = resolveTrack(value, { durationFrames: durationInFrames, wordFrame, prop });
    if (!track) throw new Error(`runtime.render_failed: ${issues.map((issue) => issue.message).join(' ')}`);
    return track;
  };
  return { read, frame, at: (value, prop) => trackAt(read(value, prop), frame) };
}
