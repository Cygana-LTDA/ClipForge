/**
 * Timing constant of data-sound.* v1, in a module without JSX so the Sonify
 * score (src/audio/sonify.ts) and the C# AnimationSonify can use the same value
 * as MetricView. Changing it changes the frames AND the Sonify of existing
 * revisions (needs version 2 of both templates).
 */

/** Frames at the end of each metric where the finished line holds before the cut. */
export const HOLD_FRAMES = 4;
