/** What a client character is doing at each frame (pure): its state, its mouth and the beat of its hand. */
import type { ResolvedWord } from '../../../composition/types.ts';
import { englishSyllables } from './english.ts';

export type ClientMood = 'worried' | 'talking' | 'listening' | 'relieved';

export interface MoodChange {
  /** Frame of the layer. */
  at: number;
  mood: ClientMood;
}

/** Words of the narration the character says, by index, both included. */
export interface Line {
  from: number;
  to: number;
}

const HANDS_REST = 5;

/** The moods the document asks for, with every line of speech on top: after it, back to the mood of that moment. */
export function moodTimeline<M extends string>(moods: readonly { at: number; mood: M }[], lines: readonly { start: number; end: number }[]): { at: number; mood: M | 'talking' }[] {
  const base = [...moods].sort((a, b) => a.at - b.at);
  const moodAt = (frame: number) => [...base].reverse().find((change) => change.at <= frame)?.mood ?? base[0].mood;
  const talking = (frame: number) => lines.some((line) => frame >= line.start && frame < line.end);
  const frames = [...new Set([0, ...base.map((change) => change.at), ...lines.flatMap((line) => [line.start, line.end])])].filter((at) => at >= 0).sort((a, b) => a - b);
  const out: { at: number; mood: M | 'talking' }[] = [];
  for (const at of frames) {
    const mood = talking(at) ? 'talking' : moodAt(at);
    if (out[out.length - 1]?.mood !== mood) out.push({ at, mood });
  }
  return out;
}

/** Counted as Portuguese, where every vowel is said. */
const VOWELS = /[aeiouáàâãéêíóôõúü]+/giu;
export const syllables = (text: string) => Math.max(1, text.match(VOWELS)?.length ?? 1);

/** Language of the words a character says. The composition does not carry it, so the document does. */
export const SPEECH_LANGS = ['pt-BR', 'en'] as const;
export type SpeechLang = (typeof SPEECH_LANGS)[number];

/**
 * Opening of the mouth, 0 to 1: once per syllable inside the word being said, shut between two words. `lang` came with
 * character.client v3 and character.team v2; the versions before it have none and count English words as Portuguese ones.
 */
export function mouthAt(words: readonly ResolvedWord[], line: readonly Line[], frame: number, lang: SpeechLang = 'pt-BR'): number {
  const word = words.find((w) => frame >= w.startFrame && frame < w.endFrame && line.some(({ from, to }) => w.index >= from && w.index <= to));
  if (!word) return 0;
  const count = lang === 'en' ? englishSyllables(word.text) : syllables(word.text);
  const along = ((frame - word.startFrame + 0.5) / (word.endFrame - word.startFrame)) * count;
  const strength = 0.7 + 0.3 * Math.abs(Math.sin(word.index * 2.4 + Math.floor(along)));
  return Math.sin((along % 1) * Math.PI) ** 0.7 * strength;
}

/** Frames of the video where a sentence it says begins. A capital after the full stop tells it from an abbreviation. */
export function sentenceStarts(words: readonly ResolvedWord[], line: readonly Line[]): number[] {
  return words
    .filter((word, i) => i > 0 && /[.?!…]["”»)]*$/u.test(words[i - 1].text) && /^\P{L}*\p{Lu}/u.test(word.text) && line.some(({ from, to }) => word.index >= from && word.index <= to))
    .map(({ startFrame }) => startFrame);
}

/** The hand marks the start of each word it says: 1 there, gone in a few frames. */
export function beatAt(words: readonly ResolvedWord[], line: readonly Line[], frame: number): number {
  const said = words.filter((w) => w.startFrame <= frame && line.some(({ from, to }) => w.index >= from && w.index <= to));
  const since = frame - (said[said.length - 1]?.startFrame ?? Number.NEGATIVE_INFINITY);
  return since < HANDS_REST ? 1 - since / HANDS_REST : 0;
}
