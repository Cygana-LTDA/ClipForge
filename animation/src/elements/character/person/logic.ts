/** Pure model of character.person (no React): any frame is computed directly, in any seek order. */
import { Easing } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import { poseAt, type SpeechSpan, type TimedAction } from '../rig/actions.ts';
import { drawCharacter, type Lighting, type Shape } from '../rig/body.ts';
import { mixHex } from '../rig/geom.ts';
import { lookOf } from '../rig/looks.ts';
import type { PersonProps } from './manifest.ts';

/** Narration word as the runtime resolves it (absolute frames). */
export interface WordFrames {
  index: number;
  text: string;
  startFrame: number;
  endFrame: number;
}

/** Speech spans (relative to `origin`, the first frame of the clock) of the words fromWord..toWord. */
export function speechSpans(words: readonly WordFrames[], fromWord: number, toWord: number, origin: number): SpeechSpan[] {
  return words
    .filter((w) => w.index >= fromWord && w.index <= toWord)
    .map((w) => ({ start: w.startFrame - origin, end: w.endFrame - origin, letters: w.text.replace(/[^\p{L}\p{N}]/gu, '').length }));
}

/** Lighting of the brand: rim from accent/accentHi, shadows sinking into the background warmed by the deep red. */
export function brandLighting(color: (token: string) => string, rimToken: string, shade = 1): Lighting {
  // The rim is lifted a quarter toward the foreground: pure Lotus red on a dark-gray sleeve reads as a stain, a
  // slightly lighter red reads as light.
  return { rim: mixHex(color(rimToken), color('fg'), 0.25), dark: mixHex(color('bg'), color('accentDeep'), 0.18), shade, highlight: color('fg') };
}

/**
 * Where the person stands at frame f of the layer: the walk-in slides it from
 * outside the frame to `x`, easing out on the last steps.
 */
export function enterX(props: Pick<PersonProps, 'x' | 'enter' | 'enterFrames' | 'height'>, frame: number): number {
  if (props.enter === 'none' || frame >= props.enterFrames) return props.x;
  const start = props.enter === 'walk-left' ? -props.height * 0.3 : 1080 + props.height * 0.3;
  return interpolate(frame, [0, props.enterFrames], [start, props.x], { easing: Easing.out(Easing.quad) });
}

export function personShapes(props: PersonProps, frame: number, words: readonly WordFrames[], layerStart: number, color: (token: string) => string, key: string): Shape[] {
  const walking = props.enter !== 'none' && frame < props.enterFrames;
  const timeline: TimedAction[] = walking ? [{ action: 'walk', from: 0 }] : props.actions.map((a) => ({ ...a }));
  const spans = props.speech ? speechSpans(words, props.speech.fromWord, props.speech.toWord, layerStart) : [];
  const pose = poseAt(timeline, frame, key, spans);
  const facing: 1 | -1 = walking ? (props.enter === 'walk-left' ? 1 : -1) : props.facing === 'left' ? -1 : 1;
  return drawCharacter({
    look: lookOf(props.look),
    pose,
    x: enterX(props, frame),
    y: props.y,
    height: props.height,
    facing,
    color,
    light: brandLighting(color, props.rim),
    key,
  });
}
