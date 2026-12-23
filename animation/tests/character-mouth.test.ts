// The mouth of the characters against a sound: five seconds of made-up speech at the pace of a narrator, and the words as
// a transcription gives them, a few hundredths of a second off. No recording is used: the sound is one burst per syllable.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import type { ResolvedWord } from '../src/composition/types.ts';
import { englishSyllables } from '../src/elements/character/client/english.ts';
import { clientEntryV2, clientEntryV3 } from '../src/elements/character/client/manifest.ts';
import { mouthAt } from '../src/elements/character/client/timeline.ts';
import { teamEntry, teamEntryV2 } from '../src/elements/character/team/manifest.ts';

const FPS = 30;
const RATE = 12_000;
const SECONDS = 5;
const FRAMES = SECONDS * FPS;

/** Seconds of each syllable, in the order they are said. A number alone is a silence. */
const SAID: readonly (readonly [string, ...number[]] | number)[] = [
  0.2, ['Your', 0.13], ['backup', 0.2, 0.17], ['looks', 0.24], ['fine', 0.34], 0.06, ['until', 0.12, 0.19], ['you', 0.12], ['need', 0.22], ['it.', 0.16],
  0.42, ['Open', 0.2, 0.13], ['one', 0.17], ['file', 0.28], ['today,', 0.11, 0.27], 0.12, ['and', 0.12], ['make', 0.2], ['sure', 0.21], ['it', 0.1], ['works.', 0.33],
];

const syllables: { word: number; start: number; end: number }[] = [];
const spoken: { text: string; start: number; end: number }[] = [];
let clock = 0;
for (const item of SAID) {
  if (typeof item === 'number') {
    clock += item;
    continue;
  }
  const [text, ...lengths] = item;
  const start = clock;
  for (const length of lengths) {
    syllables.push({ word: spoken.length, start: clock, end: clock + length });
    clock += length;
  }
  spoken.push({ text, start, end: clock });
}

/** One burst per syllable, louder in the middle. */
const sound = Float64Array.from({ length: SECONDS * RATE }, (_, i) => {
  const t = i / RATE;
  const syllable = syllables.find(({ start, end }) => t >= start && t < end);
  return syllable ? Math.sin((Math.PI * (t - syllable.start)) / (syllable.end - syllable.start)) * Math.sin(2 * Math.PI * 140 * t) : 0;
});
/** Loudness of each frame. */
const loud = Array.from({ length: FRAMES }, (_, frame) => {
  const piece = sound.subarray((frame * RATE) / FPS, ((frame + 1) * RATE) / FPS);
  return Math.sqrt(piece.reduce((sum, v) => sum + v * v, 0) / piece.length);
});

/** A transcription is off by up to 40 ms, and two words in a row share the edge. */
const off = (k: number) => 0.04 * Math.sin(k * 2.3);
const words: ResolvedWord[] = spoken.map(({ text, start, end }, index) => {
  const [from, to] = [Math.max(0, start + off(index)), end + (spoken[index + 1]?.start === end ? off(index + 1) : off(index))];
  return { index, text, startFrame: Math.round(from * FPS), endFrame: Math.max(Math.round(from * FPS) + 1, Math.round(to * FPS)) } as ResolvedWord;
});
const mouth = Array.from({ length: FRAMES }, (_, frame) => mouthAt(words, [{ from: 0, to: words.length - 1 }], frame));

test('five seconds of speech fit the test, at the pace of a narrator', () => {
  assert.ok(clock > 4 && clock < SECONDS, `${clock} s`);
  assert.ok(syllables.length / clock > 4 && syllables.length / clock < 6);
});

test('the mouth is shut in the silences and moves in the sound', () => {
  // Two frames are what the transcription may be off by.
  const near = (frame: number, reach: number) => loud.slice(Math.max(0, frame - reach), frame + reach + 1);
  const silent = loud.flatMap((_, frame) => (Math.max(...near(frame, 2)) < 0.01 ? [frame] : []));
  assert.ok(silent.length > 12, 'o trecho tem pausas');
  assert.deepEqual(silent.filter((frame) => mouth[frame] > 0), []);
  const talking = loud.flatMap((level, frame) => (level > 0.3 ? [frame] : []));
  const still = talking.filter((frame) => Math.max(...mouth.slice(Math.max(0, frame - 2), frame + 3)) < 0.4);
  assert.deepEqual(still, [], 'som alto com a boca parada');
});

test('every word opens the mouth, near the loudest moment of the word', () => {
  for (const { word, start, end } of syllables.filter(({ word: w }) => syllables.filter((s) => s.word === w).length === 1)) {
    const { startFrame, endFrame, text } = words[word];
    const frames = Array.from({ length: endFrame - startFrame }, (_, i) => startFrame + i);
    const widest = frames.reduce((best, frame) => (mouth[frame] > mouth[best] ? frame : best));
    assert.ok(mouth[widest] > 0.6, `${text}: ${mouth[widest]}`);
    assert.ok(Math.abs((widest + 0.5) / FPS - (start + end) / 2) < Math.max(0.1, (end - start) / 2), `${text}: quadro ${widest}`);
  }
});

/** Times the mouth opens in each word. */
const openingsOf = (shape: readonly number[]) => words.map(({ startFrame, endFrame }) => {
  const open = shape.slice(startFrame, endFrame);
  return open.filter((v, i) => v >= (open[i - 1] ?? 0) && v > (open[i + 1] ?? 0)).length;
});
const sounding = spoken.map((_, i) => syllables.filter(({ word }) => word === i).length);

test('the mouth opens once per syllable that sounds; the silent e of English is the one it adds', () => {
  const openings = openingsOf(mouth);
  const extra = spoken.flatMap(({ text }, i) => {
    const more = openings[i] - sounding[i];
    assert.ok(more === 0 || more === 1, `${text}: ${openings[i]} aberturas`);
    return more === 1 ? [text] : [];
  });
  // Without a language (character.client v1 and v2, character.team v1) the letters are counted as Portuguese, where that e
  // is said. Published documents keep this count.
  assert.deepEqual(extra, ['fine', 'one', 'file', 'make', 'sure']);
});

test('with the language of the narration the mouth opens exactly once per syllable that sounds', () => {
  const english = Array.from({ length: FRAMES }, (_, frame) => mouthAt(words, [{ from: 0, to: words.length - 1 }], frame, 'en'));
  assert.deepEqual(openingsOf(english), sounding);
  const portuguese = Array.from({ length: FRAMES }, (_, frame) => mouthAt(words, [{ from: 0, to: words.length - 1 }], frame, 'pt-BR'));
  assert.deepEqual(portuguese, mouth, 'em português a conta é a de sempre');
});

const ENGLISH: Record<number, string> = {
  1: "fine one file make sure works. the these where are have give time some come done use used closed saved drives makes house choice place drive called asked worked looked stopped cloud year you're don't can’t it's they've I'd phones byte why key days said queue shared three free blue eyes clothes league health quite 3 whole world's",
  2: "backup until open today, password problem people table simple cables needed started wanted being doing trying something someone sometimes homework maybe every didn't isn't couldn't system server Wi-Fi quiet pages houses boxes prices machine under always safely careful themselves useful battle nothing updates outside website restored station nation cooler power because",
  3: 'computer customer everything media video radio area idea remember recipe internet tomorrow connection protected technician recovered period serious',
  4: 'technology information security automatic situation reliable',
};
test('english syllables: silent e, plurals, past, contractions and vowels that do not join', () => {
  for (const [count, list] of Object.entries(ENGLISH)) {
    for (const text of list.split(' ')) assert.equal(englishSyllables(text), Number(count), text);
  }
});

test('the language is asked for in the new versions only', () => {
  for (const [before, after] of [[clientEntryV2, clientEntryV3], [teamEntry, teamEntryV2]] as const) {
    assert.equal('lang' in before.props, false);
    assert.equal(after.version, before.version + 1);
    const { lang, ...others } = after.props;
    assert.equal(lang.required, true);
    assert.deepEqual(others, before.props);
  }
});
