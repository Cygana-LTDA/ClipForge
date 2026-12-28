/** Pure helpers of text.formula-block (no React): any frame is computed directly, in any seek order. */
import { Easing } from '../../../time/easing.ts';
import { progress } from '../../../time/interpolate.ts';
import { parseTex, type TexClass } from '../../../validate/tex.ts';
import type { Margins } from '../../../lint/math.ts';
import type { FormulaAlign, FormulaTerm } from './manifest.ts';

/** Fixed here, not read from the brand's motion: the frames of a published version never change. */
const ENTER = Easing.out(Easing.cubic);
const ENTER_RISE = 0.18;
export const EMPHASIS_FRAMES = 8;

export interface PlacedTerm {
  /** Index in `terms`. */
  index: number;
  tex: string;
  /** Layer frame of the entrance. */
  at: number;
}

/** Pairs whose space comes from the class of the first atom: the empty atom goes after it. */
const SPACE_AFTER: Partial<Record<TexClass, readonly TexClass[]>> = {
  op: ['ord', 'op', 'inner'],
  bin: ['ord', 'op', 'open', 'inner'],
  rel: ['ord', 'op', 'open', 'inner'],
  punct: ['ord', 'op', 'open', 'close', 'punct', 'inner'],
  inner: ['ord', 'op', 'open', 'punct', 'inner'],
};
/** Pairs whose space comes from the class of the second atom: the empty atom goes before it. */
const SPACE_BEFORE: Partial<Record<TexClass, readonly TexClass[]>> = {
  op: ['ord', 'close'],
  bin: ['ord', 'close', 'inner'],
  rel: ['ord', 'op', 'close', 'punct', 'inner'],
  inner: ['ord', 'close'],
};

/**
 * TeX puts the space between two atoms by their classes, and each term is typeset alone: an empty atom `{}` stands
 * in for the neighbour, on one side only so the space is not doubled. tests/tex.test.ts compares the result with the
 * formula typeset in one piece.
 */
export function joinTerms(terms: readonly string[]): string[] {
  const classes = terms.map((tex) => parseTex(tex));
  const drawn = [...terms];
  for (let i = 1; i < terms.length; i++) {
    const { last } = classes[i - 1];
    let { first } = classes[i];
    if (last === null || first === null) continue;
    // A binary sign with no number before it is the sign of the next one (`x = -1`).
    if (first === 'bin' && !SPACE_BEFORE.bin!.includes(last)) first = 'ord';
    if (SPACE_BEFORE[first]?.includes(last)) drawn[i] = `{}${drawn[i]}`;
    else if (SPACE_AFTER[last]?.includes(first)) drawn[i - 1] = `${drawn[i - 1]}{}`;
  }
  return drawn;
}

/** Terms grouped in lines, with the entrance frame of each one resolved. */
export function layoutTerms(terms: readonly FormulaTerm[], staggerFrames: number): PlacedTerm[][] {
  const lines: PlacedTerm[][] = [];
  let at = 0;
  terms.forEach((term, index) => {
    at = term.at ?? (index === 0 ? 0 : at + staggerFrames);
    if (index === 0 || term.newLine) lines.push([]);
    lines[lines.length - 1].push({ index, tex: term.tex, at });
  });
  for (const line of lines) {
    joinTerms(line.map((term) => term.tex)).forEach((tex, i) => {
      line[i].tex = tex;
    });
  }
  return lines;
}

/** The formula of v2 never gets smaller than this: from here on the lint says that it does not fit. */
const MIN_SIZE = 40;

/** Width the anchor leaves between the side margins. */
export function roomAt(align: FormulaAlign, x: number, margins: Pick<Margins, 'left' | 'right'>, screenWidth: number): number {
  const before = x - margins.left;
  const after = screenWidth - margins.right - x;
  return Math.max(0, align === 'left' ? after : align === 'right' ? before : 2 * Math.min(before, after));
}

/** The largest size at which lines that are `width` px wide at `size` fit in `room`. */
export function fittedSize(size: number, width: number, room: number): number {
  return width <= room ? size : Math.min(size, Math.max(MIN_SIZE, Math.floor((size * room) / width)));
}

/** Opacity and vertical offset (px) of a term's entrance; settled from `at + enterFrames` on. */
export function termEntrance(frame: number, at: number, enterFrames: number, size: number): { opacity: number; dy: number } {
  if (frame < at) return { opacity: 0, dy: 0 };
  // The first frame of an entrance is already visible, so a formula that opens the video is on frame 0.
  const t = enterFrames === 0 ? 1 : progress(frame + 1, at, enterFrames, ENTER);
  return { opacity: t, dy: (1 - t) * size * ENTER_RISE };
}

/** 0 = normal color, 1 = emphasis color. */
export function emphasisAmount(frame: number, term: Pick<FormulaTerm, 'emphasisAt' | 'emphasisEnd'>): number {
  if (term.emphasisAt === undefined) return 0;
  const on = progress(frame, term.emphasisAt, EMPHASIS_FRAMES, ENTER);
  const off = term.emphasisEnd === undefined ? 0 : progress(frame, term.emphasisEnd, EMPHASIS_FRAMES, ENTER);
  return on * (1 - off);
}
