/**
 * Caption blocks that close a thought (text.caption v3, pure). Rule 2 of chunks.ts fills a block word by word and leaves
 * «Ter uma | cópia não | basta»; here every way of cutting a clause is weighed at once and the cheapest wins:
 * «ter uma cópia | não basta». Punctuation still always cuts, and a word is never retimed.
 *
 * One list serves pt-BR and English: a composition does not say its language, and the few words both share («a», «as»,
 * «no») lean forward in the two.
 */

import type { ResolvedWord } from '../../../composition/types.ts';

const list = (words: string) => new Set(words.split(/\s+/));

/** Articles, prepositions and conjunctions: a block never ends in one while there is a cut that avoids it. */
const CONNECTIVES = list(`
a o as os um uma uns umas de da do das dos em na no nas nos num numa à às ao aos por pela pelo pelas pelos para pra pro com sem sob
sobre até entre desde contra e ou mas que se porque quando como enquanto pois porém
an the of in on at by for with from to into over under about than without through between after before until and or but if so
because when while that`.trim());

/** The worst last word: an article alone from its noun. */
const ARTICLES = list('a o as os um uma uns umas an the');

/** Negations, possessives, subjects, auxiliaries: they read better with the next word, but a pause may split them. */
const LEANING = list(`
não nem já só cada outro outra mesmo mesma algum alguma nenhum nenhuma qualquer mais muito muita tão bem todo toda
meu minha seu sua meus minhas seus suas nosso nossa este esta esse essa eu você nós
me te é são foi está tem vai pode
not too very more every each whole same another any some
my your his its our their i you we they he she is are was were has have had can will would should must could don't`.trim());

/** The word lists a caption cuts with. A published version keeps its list, so its blocks never move. */
export type SenseWords = 'v3' | 'v5';

/**
 * English, from v5 on: subject and auxiliary, contractions and short verbs that ask for a complement («night so you | can
 * sleep»). None of them is a Portuguese word, so a pt-BR caption is cut as in v3.
 */
const ENGLISH_LIGHT = list(`
i you we they he she it is are was were have has had can will would should must could may might does did don't not
i'm you're we're they're he's she's it's that's there's who's let's i'll you'll we'll they'll he'll she'll it'll i've you've we've they've
i'd you'd we'd they'd can't won't cannot doesn't didn't isn't aren't wasn't weren't haven't hasn't hadn't wouldn't shouldn't couldn't`.trim());
const ENGLISH_LEANING = list(`
this these those which what who where how been being never always just only still
need want let get make take keep give put find`.trim());

/** Longest span of a block, first start to last end: 1.5 s. The usual one is CAPTION_MAX_SPAN_FRAMES. */
const LONGEST_SPAN_FRAMES = 45;
/** A silence of half a second always cuts, unless the speaker stopped after a connective. */
const LONG_PAUSE_FRAMES = 15;
const EASY_SPAN_FRAMES = 24;
/** Under half a second a block is hard to read. */
const EASY_SHOW_FRAMES = 15;
/** Characters of one comfortable line. */
const LINE_CHARS = 22;

const bare = (text: string) => text.toLowerCase().replace(/[^\p{L}\p{N}']/gu, '');
const isConnective = (word: ResolvedWord) => CONNECTIVES.has(bare(word.text));
/** A number leans on what it counts («3 cópias»). */
const isLeaning = (word: ResolvedWord, list: SenseWords) =>
  LEANING.has(bare(word.text)) || /^\d+$/.test(bare(word.text)) || (list === 'v5' && (isLight(word, list) || ENGLISH_LEANING.has(english(word))));
/** Whisper and the authors write the apostrophe in two ways. */
const english = (word: ResolvedWord) => bare(word.text.replace(/’/g, "'"));
/** Words so short that a block may go over its limit to keep them with their verb: «so you can sleep» at two per block. */
const isLight = (word: ResolvedWord, list: SenseWords) => list === 'v5' && ENGLISH_LIGHT.has(english(word));

export interface SenseLimits {
  maxWords: number;
  /** Characters the mode can draw at a readable size. */
  maxChars: number;
  minFrames: number;
}

/** Words over the limit a block may take to keep its connectives with their word: «e a equipe» at one word per block. */
const mostExtra = (maxWords: number) => (maxWords < 3 ? 2 : 1);

/**
 * Words of a block that may go over its limit: its connectives. The light words count only in a run of short words up to
 * the word they lead to («so you can sleep»); in «you need when files» two clauses would share a block.
 */
function shortWords(words: readonly ResolvedWord[], list: SenseWords): number {
  const run = words.slice(0, -1).every((word) => isConnective(word) || isLight(word, list));
  return run ? words.length - 1 : words.filter(isConnective).length;
}

/** Cost of the block [from, to) of one clause; Infinity when it breaks a limit. A single word is always possible. */
function blockCost(clause: readonly ResolvedWord[], from: number, to: number, { maxWords, maxChars, minFrames }: SenseLimits, list: SenseWords): number {
  const words = clause.slice(from, to);
  const last = words[words.length - 1];
  const next = clause[to];
  const span = last.endFrame - words[0].startFrame;
  const chars = words.reduce((sum, word) => sum + [...word.text].length + 1, -1);
  const extra = words.length - maxWords;
  if (words.length > 1 && (extra > Math.min(mostExtra(maxWords), shortWords(words, list)) || span > LONGEST_SPAN_FRAMES || chars > maxChars)) return Number.POSITIVE_INFINITY;
  let cost = 2 + Math.max(0, extra) + 0.2 * Math.max(0, span - EASY_SPAN_FRAMES) + 0.5 * Math.max(0, chars - LINE_CHARS);
  for (let i = 1; i < words.length; i++) {
    const pause = words[i].startFrame - words[i - 1].endFrame;
    // Speech that stops here asks for the cut, unless it stopped after a word that leans on the next.
    if (isConnective(words[i - 1])) continue;
    if (pause >= LONG_PAUSE_FRAMES) return Number.POSITIVE_INFINITY;
    if (pause > 2) cost += 0.5 * pause;
  }
  if (words.length === 1 && maxWords > 1) cost += 3;
  if (!next) return cost;
  if (isConnective(last)) cost += ARTICLES.has(bare(last.text)) ? 24 : 20;
  else if (isLeaning(last, list)) cost += 6;
  const shown = next.startFrame - words[0].startFrame;
  cost += 0.5 * Math.max(0, EASY_SHOW_FRAMES - shown) + (shown < minFrames ? 8 : 0);
  if (isConnective(next)) cost -= 1.5;
  return cost;
}

/** Cuts one clause (no punctuation inside) into its cheapest blocks; equal costs keep the earlier, longer blocks. */
export function senseBlocks(clause: readonly ResolvedWord[], limits: SenseLimits, list: SenseWords = 'v3'): ResolvedWord[][] {
  const best: { cost: number; to: number }[] = Array(clause.length + 1);
  best[clause.length] = { cost: 0, to: clause.length };
  for (let from = clause.length - 1; from >= 0; from--) {
    best[from] = { cost: Number.POSITIVE_INFINITY, to: from + 1 };
    for (let to = Math.min(clause.length, from + limits.maxWords + mostExtra(limits.maxWords)); to > from; to--) {
      const cost = blockCost(clause, from, to, limits, list) + best[to].cost;
      if (cost < best[from].cost) best[from] = { cost, to };
    }
  }
  const blocks: ResolvedWord[][] = [];
  for (let from = 0; from < clause.length; from = best[from].to) blocks.push(clause.slice(from, best[from].to));
  return blocks;
}
