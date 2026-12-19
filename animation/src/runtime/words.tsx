/**
 * Narration words of the composition (`composition.words`), for captions.
 *
 * Temporal authority (AGENTS.md, docs/index.html#animacao-principios): the frames come
 * from the transcript revision of the narration audio, resolved by the
 * validator (startFrame = floor of the start, endFrame = max(ceil of the end,
 * startFrame + 1)). Components never take timestamps from props or files;
 * they read the words here. <Composition> provides `composition.words`, so the
 * renderer bundle and the Studio Player see the same words.
 *
 * A composition without narration has `words: null`; the hook then returns an
 * empty list and a caption draws nothing (it is not an error: a template can
 * be previewed before the narration exists).
 */

import { createContext, useContext, type ReactNode } from 'react';
import type { ResolvedWord } from '../composition/types.ts';

const EMPTY: readonly ResolvedWord[] = [];
const WordsContext = createContext<readonly ResolvedWord[]>(EMPTY);

export function NarrationWordsProvider({ words, children }: { words: readonly ResolvedWord[] | null; children?: ReactNode }) {
  return <WordsContext.Provider value={words ?? EMPTY}>{children}</WordsContext.Provider>;
}

/** Every word of the narration transcript, in index order; empty without narration. */
export function useNarrationWords(): readonly ResolvedWord[] {
  return useContext(WordsContext);
}
