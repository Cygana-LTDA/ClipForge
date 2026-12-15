/** Pure helpers of text.typewriter (no React): word-by-word reveal as a function of the frame. */

import { interpolate } from '../../../time/interpolate.ts';

export type TypewriterToken = { kind: 'word'; text: string; index: number } | { kind: 'break' };

/** Words and explicit line breaks (`\n`) of the text; any other whitespace separates words. */
export function typewriterTokens(text: string): TypewriterToken[] {
  const tokens: TypewriterToken[] = [];
  let index = 0;
  text.split('\n').forEach((line, i) => {
    if (i > 0) tokens.push({ kind: 'break' });
    for (const word of line.split(/\s+/u)) if (word.length > 0) tokens.push({ kind: 'word', text: word, index: index++ });
  });
  return tokens;
}

export function wordCount(text: string): number {
  return typewriterTokens(text).filter((t) => t.kind === 'word').length;
}

/** Frame at which word `index` appears: the first at frame 0, then one every `framesPerWord`. */
export function wordAppearsAt(index: number, framesPerWord: number): number {
  return index * framesPerWord;
}

/** How many words are shown at `frame` (0 before the start; all of them at the end). */
export function revealedWords(frame: number, total: number, framesPerWord: number): number {
  if (frame < 0) return 0;
  return Math.min(total, Math.floor(frame / Math.max(1, framesPerWord)) + 1);
}

/** Frame at which the last word appears. */
export function typingEnd(total: number, framesPerWord: number): number {
  return wordAppearsAt(Math.max(0, total - 1), framesPerWord);
}

/** Dashed underline progress 0..1: starts when the last word appears and takes `underlineFrames`. */
export function underlineProgress(frame: number, total: number, framesPerWord: number, underlineFrames: number): number {
  const start = typingEnd(total, framesPerWord);
  if (underlineFrames <= 0) return frame >= start ? 1 : 0;
  return interpolate(frame, [start, start + underlineFrames], [0, 1]);
}

/** Natural length of the whole animation, frames: typing plus underline plus a short beat. */
export function typewriterDuration(total: number, framesPerWord: number, underline: boolean, underlineFrames: number): number {
  return Math.max(1, typingEnd(total, framesPerWord) + (underline ? underlineFrames : 0) + 6);
}

/** Caret blink: on for 15 frames, off for 15 (30 fps: twice per second), phase fixed at frame 0. */
export function caretOn(frame: number): boolean {
  return Math.floor(Math.max(0, frame) / 15) % 2 === 0;
}
