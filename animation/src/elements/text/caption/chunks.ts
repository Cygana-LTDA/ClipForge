/**
 * Caption timing (pure, no React): which transcript words a caption shows, how
 * they are grouped into chunks and which chunk is on screen at a frame.
 *
 * Temporal authority: every frame here comes from `composition.words`, i.e.
 * from the transcript revision of the narration audio. Nothing is taken from
 * props or external files, and the words are never retimed: a chunk starts on
 * the first frame of its first word. Only the moment a chunk LEAVES the screen
 * is decided here (hold after speech, min display), never when a word is said.
 *
 * Rules (docs/index.html#animacao-convencoes: a caption changes every 0.3–1 s; #animacao-legendas):
 * 1. Membership: a word belongs to the window (scene or layer) that holds its
 *    anchor frame, the middle of [startFrame, endFrame). A word crossing a cut
 *    by a few frames (Whisper ends overlap the next word by a frame; the
 *    validator tolerates up to 3 frames, `scene.narration.does_not_fit`) is shown
 *    in exactly one scene: the one holding most of it.
 * 2. Chunks are filled in word order and close BEFORE a word when the chunk
 *    already has `maxWords` words, when the previous word ends a clause
 *    (punctuation), when there is a pause of `pauseFrames` or more, or when the
 *    chunk would last more than `maxSpanFrames` from its first start to the
 *    last end.
 * 3. A chunk that would be on screen less than `minFrames` (0.3 s) is merged
 *    into the next one when the merge stays within `mergeLimit` words and does
 *    not cross a clause break (two fast short words read as one beat).
 * 4. A chunk shows from its first word start until the next chunk starts, but
 *    never more than `holdFrames` after its last word ends (silence clears the
 *    screen); it always shows at least `minFrames`, and a blank gap shorter
 *    than `minGapFrames` between two chunks is closed (no blink).
 * 5. Zero-length words (Whisper can return start = end, e.g. "Engineers"
 *    6.04–6.04 s) keep the one frame the validator gives them
 *    (endFrame = max(ceil(end), startFrame + 1)), so they are grouped like any
 *    word. When two chunks would still start on the same frame (the next word
 *    starts in that same frame and rule 3 could not merge them because of the
 *    word limit or a clause break), the earlier chunk would get no frame on
 *    screen and its words would never be shown; such chunks are merged
 *    regardless of the limits, so every word of the window is drawn.
 *
 * 6. From text.caption v5 on the author may fix a block (`blocks`): it holds exactly those words, over any limit and
 *    without the merge of rule 3. Rule 5 still applies: a block with no frame of its own would drop its words.
 *
 * Changing any constant or rule changes the frames of existing revisions:
 * bump the caption version (text.caption and the templates that embed it).
 */

import type { ResolvedWord } from '../../../composition/types.ts';
import { CAPTION_WIDTH, PUNCH_EM_PER_CHAR, PUNCH_MIN_SIZE } from './layout.ts';
import { senseBlocks, type SenseWords } from './sense.ts';

export const CAPTION_MODES = ['punch', 'progressive', 'pill', 'minimal'] as const;
export type CaptionMode = (typeof CAPTION_MODES)[number];

/** A block chosen by the author (text.caption v5): `words` words from the word `from` of the transcript. */
export interface CaptionBlock {
  from: number;
  words: number;
}

/** How the words of a clause are cut: false fills the block word by word, else by sense with the word lists of that version. */
export type CaptionSense = false | SenseWords;

/** The cut of each version of `text.caption`; a template that embeds a caption follows one of them. */
export const captionSense = (version: number): CaptionSense => (version >= 5 ? 'v5' : version >= 3 ? 'v3' : false);

export interface ChunkRules {
  /** Words per chunk before a forced break. */
  maxWords: number;
  /** Words a too-short chunk may reach when merged with the next one. */
  mergeLimit: number;
  /** 0.3 s: shortest time a chunk stays on screen. */
  minFrames: number;
  /** Longest span from the first word start to the last word end of a chunk. */
  maxSpanFrames: number;
  /** A silence of this length between two words starts a new chunk. */
  pauseFrames: number;
  /** How long a chunk stays after its last word when the next one is not ready. */
  holdFrames: number;
  /** Blank gaps shorter than this between two chunks are filled by the earlier chunk. */
  minGapFrames: number;
  /** Blocks that close a thought (sense.ts, `text.caption` v3) instead of filled word by word: replaces rule 2 but for the punctuation. */
  sense: CaptionSense;
  /** Blocks the author fixed: exactly these words, whatever the limits; the words around them follow the rules. */
  blocks: readonly CaptionBlock[];
  /** Words of the transcript the caption keeps to, both included; null when it has none of its own (templates of v7 on). */
  from: number | null;
  to: number | null;
  /** Characters of the longest block, for the grouping by sense: what the mode can draw at a readable size. */
  maxChars: number;
}

/** 0.3 s at 30 fps (docs/index.html#animacao-convencoes). */
export const CAPTION_MIN_FRAMES = 9;
/** Speech span ≤ 0.8 s + hold 0.2 s keeps a change within ~1 s. */
export const CAPTION_MAX_SPAN_FRAMES = 24;
export const CAPTION_PAUSE_FRAMES = 6;
export const CAPTION_HOLD_FRAMES = 6;
export const CAPTION_MIN_GAP_FRAMES = 4;

/** Words per chunk by mode (§8.1): punch 1, progressive 1–4, pill 2–5, minimal 1–2. */
export const MODE_MAX_WORDS: Record<CaptionMode, number> = { punch: 1, progressive: 4, pill: 5, minimal: 2 };
/** Merge allowance: punch may pair two very short words so no change is faster than 0.3 s. */
const MODE_MERGE_LIMIT: Record<CaptionMode, number> = { punch: 2, progressive: 4, pill: 5, minimal: 2 };

export function chunkRules(mode: CaptionMode, maxWords?: number, sense: CaptionSense = false): ChunkRules {
  const max = maxWords ?? MODE_MAX_WORDS[mode];
  return {
    maxWords: max,
    mergeLimit: Math.max(max, MODE_MERGE_LIMIT[mode]),
    minFrames: CAPTION_MIN_FRAMES,
    maxSpanFrames: CAPTION_MAX_SPAN_FRAMES,
    pauseFrames: CAPTION_PAUSE_FRAMES,
    holdFrames: CAPTION_HOLD_FRAMES,
    minGapFrames: CAPTION_MIN_GAP_FRAMES,
    sense,
    blocks: [],
    from: null,
    to: null,
    maxChars: mode === 'punch' ? Math.floor(CAPTION_WIDTH / (PUNCH_MIN_SIZE * PUNCH_EM_PER_CHAR)) : TWO_LINES_CHARS,
  };
}

/** Two lines at the smallest usual size. */
const TWO_LINES_CHARS = 40;

/** Words per block of the brand captions of v2 on, by what they draw. */
export const BRAND_MAX_WORDS = { phrase: 4, window: 5, tone: 3 } as const;

/** The rules of a `text.caption` layer or of the caption of a template, for the components and for the lint. */
export function captionRules(caption: { mode: CaptionMode | 'phrase' | 'window'; tone?: string; maxWords?: number; blocks?: readonly CaptionBlock[]; fromWord?: number; toWord?: number }, sense: CaptionSense = false): ChunkRules {
  const { mode, tone, maxWords, blocks = [], fromWord: from = null, toWord: to = null } = caption;
  const brand = mode === 'phrase' || mode === 'window' ? BRAND_MAX_WORDS[mode] : mode === 'pill' && tone ? BRAND_MAX_WORDS.tone : null;
  // The rules of punch are the plain ones: a merge never goes over the word limit.
  return brand === null
    ? { ...chunkRules(mode as CaptionMode, maxWords, sense), blocks, from, to }
    : { ...chunkRules('punch', maxWords ?? brand, sense), blocks, from, to, maxChars: TWO_LINES_CHARS };
}

/** Clause punctuation at the end of a word (after closing quotes/brackets). */
const CLAUSE_END = /[.,;:!?…][)\]"'”’»]*$/u;

export function endsClause(text: string): boolean {
  return CLAUSE_END.test(text.trim());
}

/** Anchor frame of a word: the middle frame of [startFrame, endFrame). */
export function wordAnchor(word: ResolvedWord): number {
  return Math.floor((word.startFrame + word.endFrame - 1) / 2);
}

/**
 * Words whose anchor lies in [windowStart, windowEnd) (absolute frames), in index order. A word the document hides
 * (`captionFixes`) has no text and is left out here, before the blocks: its time stays a silence of the caption.
 */
export function wordsInWindow(words: readonly ResolvedWord[], windowStart: number, windowEnd: number): ResolvedWord[] {
  return words
    .filter((word) => {
      const anchor = wordAnchor(word);
      return word.text !== '' && anchor >= windowStart && anchor < windowEnd;
    })
    .sort((a, b) => a.index - b.index);
}

export interface CaptionChunk {
  words: ResolvedWord[];
  /** Absolute frame of the first word start (clamped to the window start). */
  showFrom: number;
  /** Absolute, exclusive. */
  showUntil: number;
}

/** The fixed block a word is in; of two that overlap, the one that starts later. */
function fixedBlock(word: ResolvedWord, { blocks }: ChunkRules): CaptionBlock | undefined {
  let found: CaptionBlock | undefined;
  for (const block of blocks) {
    if (block.from <= word.index && word.index < block.from + block.words && (!found || block.from > found.from)) found = block;
  }
  return found;
}

/** Grouping (rule 2): the blocks of the author as they are, and the words between them by the rules. */
export function groupWords(words: readonly ResolvedWord[], rules: ChunkRules): ResolvedWord[][] {
  const stretches: { fixed: CaptionBlock | undefined; words: ResolvedWord[] }[] = [];
  for (const word of words) {
    const fixed = fixedBlock(word, rules);
    const last = stretches.at(-1);
    if (last && last.fixed === fixed) last.words.push(word);
    else stretches.push({ fixed, words: [word] });
  }
  return stretches.flatMap((stretch) => (stretch.fixed ? [stretch.words] : ruledGroups(stretch.words, rules)));
}

/** Greedy, or by sense. */
function ruledGroups(words: readonly ResolvedWord[], rules: ChunkRules): ResolvedWord[][] {
  if (rules.sense) {
    const clauses: ResolvedWord[][] = [[]];
    for (const word of words) {
      clauses[clauses.length - 1].push(word);
      if (endsClause(word.text)) clauses.push([]);
    }
    return clauses.flatMap((clause) => senseBlocks(clause, rules, rules.sense || undefined));
  }
  const groups: ResolvedWord[][] = [];
  let current: ResolvedWord[] = [];
  for (const word of words) {
    if (current.length > 0) {
      const previous = current[current.length - 1];
      const breakHere =
        current.length >= rules.maxWords ||
        endsClause(previous.text) ||
        word.startFrame - previous.endFrame >= rules.pauseFrames ||
        word.endFrame - current[0].startFrame > rules.maxSpanFrames;
      if (breakHere) {
        groups.push(current);
        current = [];
      }
    }
    current.push(word);
  }
  if (current.length > 0) groups.push(current);
  return groups;
}

/** Merges groups that would change faster than minFrames (rule 3). */
export function mergeShortGroups(groups: ResolvedWord[][], rules: ChunkRules): ResolvedWord[][] {
  const out = groups.map((g) => [...g]);
  let i = 0;
  while (i < out.length - 1) {
    const group = out[i];
    const next = out[i + 1];
    const onScreen = next[0].startFrame - group[0].startFrame;
    const chosen = fixedBlock(group[0], rules) !== undefined || fixedBlock(next[0], rules) !== undefined;
    const mergeable = !chosen && onScreen < rules.minFrames && !endsClause(group[group.length - 1].text) && group.length + next.length <= rules.mergeLimit;
    if (mergeable) {
      out.splice(i, 2, [...group, ...next]);
      continue; // the merged group may still be short: look at it again
    }
    i++;
  }
  return out;
}

/**
 * Merges a group into the next one when the next would start on the same (or,
 * within the transcript's start tolerance, an earlier) frame, whatever the
 * limits (rule 5): otherwise the earlier group gets no frame on screen and its
 * words are silently dropped. Only happens with zero-length or overlapping words.
 */
export function mergeSimultaneousGroups(groups: ResolvedWord[][], windowStart: number): ResolvedWord[][] {
  const out = groups.map((g) => [...g]);
  const showFrame = (group: ResolvedWord[]) => Math.max(windowStart, group[0].startFrame);
  let i = 0;
  while (i < out.length - 1) {
    if (showFrame(out[i + 1]) <= showFrame(out[i])) {
      out.splice(i, 2, [...out[i], ...out[i + 1]]);
      continue;
    }
    i++;
  }
  return out;
}

/** Chunks of the words of one window, with their on-screen ranges (rules 1–5). */
export function captionChunks(words: readonly ResolvedWord[], windowStart: number, windowEnd: number, rules: ChunkRules): CaptionChunk[] {
  const { from, to } = rules;
  const own = wordsInWindow(words, windowStart, windowEnd).filter((word) => (from === null || word.index >= from) && (to === null || word.index <= to));
  const groups = mergeSimultaneousGroups(mergeShortGroups(groupWords(own, rules), rules), windowStart);
  const chunks: CaptionChunk[] = groups.map((group) => ({ words: group, showFrom: Math.max(windowStart, group[0].startFrame), showUntil: 0 }));
  chunks.forEach((chunk, i) => {
    const group = chunk.words;
    const next = chunks[i + 1];
    const limit = next ? next.showFrom : windowEnd;
    let until = Math.max(group[group.length - 1].endFrame + rules.holdFrames, chunk.showFrom + rules.minFrames);
    if (next && next.showFrom - until < rules.minGapFrames) until = next.showFrom;
    chunk.showUntil = Math.min(until, limit);
  });
  return chunks.filter((chunk) => chunk.showUntil > chunk.showFrom);
}

/** The chunk on screen at an absolute frame, or null (silence, before the first word). */
export function activeChunk(chunks: readonly CaptionChunk[], frame: number): CaptionChunk | null {
  return chunks.find((chunk) => chunk.showFrom <= frame && frame < chunk.showUntil) ?? null;
}

export type CaptionCase = 'auto' | 'upper' | 'lower' | 'none';

const MODE_CASE: Record<CaptionMode, 'upper' | 'lower' | 'none'> = { punch: 'upper', progressive: 'none', pill: 'none', minimal: 'lower' };

/**
 * Text drawn for a word: commas, periods, colons and semicolons at the edges
 * are dropped (captions read as beats, not sentences); ? and ! stay. The case
 * follows the mode unless forced.
 */
export function displayWord(text: string, mode: CaptionMode, textCase: CaptionCase): string {
  const trimmed = text.trim().replace(/^[,.;:…]+/u, '').replace(/[,.;:…]+$/u, '');
  const effective = textCase === 'auto' ? MODE_CASE[mode] : textCase;
  if (effective === 'upper') return trimmed.toUpperCase();
  if (effective === 'lower') return trimmed.toLowerCase();
  return trimmed;
}
