/** Pure state of text.char-scramble (no React): which character each box shows at a frame. */
import { randomInt } from '../../../time/random.ts';
import { advance, type TypeFace } from '../shared/glyphs.ts';

const LOWER = 'abcdefghijklmnopqrstuvwxyz';
const UPPER = LOWER.toUpperCase();
const DIGITS = '0123456789';
const PUNCTUATION = /[^\p{L}\p{N}]/u;

export interface ScrambledChar {
  char: string;
  settled: boolean;
}

/**
 * Character of letter `index` of the text. Settling follows reading order; punctuation never
 * scrambles. The draw is a hash of the letter and of the current block of `changeEvery` frames, so any
 * seek order gives the same one, and it never shows the right letter by chance before its time.
 */
export function scrambledChar(face: TypeFace, final: string, index: number, frame: number, timing: { settleAt: number; settleEvery: number; changeEvery: number }): ScrambledChar {
  if (PUNCTUATION.test(final) || frame >= timing.settleAt + index * timing.settleEvery) return { char: final, settled: true };
  const set = /\p{N}/u.test(final) ? DIGITS : final === final.toLowerCase() ? LOWER : UPPER;
  const plain = final.normalize('NFD')[0];
  // The box has the width of the final letter: a wide one passing by would run over its neighbours.
  const byWidth = [...set].filter((char) => char !== plain).sort((a, b) => advance(face, a) - advance(face, b));
  const fitting = byWidth.filter((char) => advance(face, char) <= advance(face, final));
  const pool = fitting.length >= 4 ? fitting : byWidth.slice(0, 4);
  return { char: pool[randomInt(`scramble-${index}-${Math.floor(frame / timing.changeEvery)}`, 0, pool.length - 1)], settled: false };
}
