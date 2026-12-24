/** Animated values inside a component (docs/index.html#animacao-documento, «Valor animado»). */
import { useFrameInfo } from '../../runtime/frame-context.tsx';
import { useNarrationWords } from '../../runtime/words.tsx';
import { resolveTrack, trackAt, wordFrameFrom } from '../../time/track.ts';

/** A `track` prop as the document writes it; the validator already refused everything else. */
export type TrackValue = { value: number } | { points: readonly object[] };

/**
 * Reads `track` props at the current frame of the layer, or of the template scene. A value that does not read fails the
 * frame: a guess would put the drawing somewhere else and nobody would notice.
 */
export function useTracks(): (value: TrackValue) => number {
  const { frame, absoluteFrame, durationInFrames } = useFrameInfo();
  const words = useNarrationWords();
  const wordFrame = words.length > 0 ? wordFrameFrom(words, absoluteFrame - frame) : undefined;
  return (value) => {
    const { track, issues } = resolveTrack(value, { durationFrames: durationInFrames, wordFrame });
    if (!track) throw new Error(`runtime.render_failed: ${issues.map((issue) => issue.message).join(' ')}`);
    return trackAt(track, frame);
  };
}
