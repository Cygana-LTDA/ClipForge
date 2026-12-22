/** Is the front hand of a hosted character off the caption? For the tests of the scenes in perspective. */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { brands } from '../../src/brand/index.ts';
import { wordFrames, type ResolvedWord } from '../../src/composition/types.ts';
import { linesOf, type ClientProps } from '../../src/elements/character/client/manifest.ts';
import { handOnFrame, scaleOf, STAGE } from '../../src/elements/character/client/paint.ts';
import { beatAt, moodTimeline } from '../../src/elements/character/client/timeline.ts';
import type { Camera } from '../../src/elements/scene/perspective/camera.ts';
import { project } from '../../src/elements/scene/perspective/camera.ts';
import { standing, type Person } from '../../src/elements/scene/perspective/person.ts';
import { captionChunks, captionRules, displayWord } from '../../src/elements/text/caption/chunks.ts';
import { BRAND_CAPTION, brandCaptionLines } from '../../src/elements/text/caption/layout.ts';
import { CAPTION_LIMIT_Y, CONSERVATIVE_MARGINS, FRAME_WIDTH } from '../../src/lint/math.ts';
import { packageRoot } from './fixtures.ts';

/** Half of a hand and the air around it, px of the frame. */
const HAND = 36;

interface Layer {
  element: { id: string };
  startFrame: number;
  endFrame: number;
  props: Record<string, never>;
}

/** The example, its words and the pill on screen at each frame (`text.caption` with a phase). */
export function captioned(example: string, transcript: string) {
  const read = (...path: string[]) => JSON.parse(readFileSync(join(packageRoot, 'examples', ...path), 'utf8'));
  const doc = read(`${example}.json`) as { brand: string; scenes: { layers: Layer[]; timing: { durationFrames: number } }[] };
  const words: ResolvedWord[] = read('transcripts', `${transcript}.json`).transcript.words.map((word: { index: number; text: string; startSeconds: number; endSeconds: number }) => ({ ...word, ...wordFrames(word.startSeconds, word.endSeconds) }));
  const brand = brands.find(({ id }) => id === doc.brand)!;
  const face = { family: brand.fonts.find((font) => font.token === 'display')!.family, weight: brand.look.title.weight };
  const [{ layers, timing }] = doc.scenes;
  const pills = layers.filter(({ element }) => element.id === 'text.caption').flatMap((layer) => {
    const props = layer.props as unknown as { mode: 'pill'; tone: string; x?: number; y?: number; size?: number; maxWords?: number };
    return captionChunks(words, layer.startFrame, layer.endFrame, captionRules(props, true)).map((chunk) => {
      const texts = chunk.words.map((word) => displayWord(word.text, 'pill', undefined));
      const { size, lines } = brandCaptionLines(face, texts, props.size ?? BRAND_CAPTION.size, true);
      const { padding, lineHeight } = BRAND_CAPTION;
      const w = Math.max(...lines.map((line) => line.width)) + 2 * padding.x * size;
      const h = size * (lines.length * lineHeight + padding.top + padding.bottom);
      const [x, y] = [props.x ?? BRAND_CAPTION.x, props.y ?? BRAND_CAPTION.y];
      return { text: texts.join(' '), from: chunk.showFrom, until: chunk.showUntil, left: x - w / 2, right: x + w / 2, top: y - h / 2, bottom: y + h / 2 };
    });
  });
  const client = layers.find(({ element }) => element.id === 'character.client')?.props as unknown as ClientProps;
  return { words, pills, client, frames: timing.durationFrames };
}

/** Every pill is where nothing of an organic post covers it, and the hand of the character never comes to one of them. */
export function assertHandOffCaption({ words, pills, client, frames }: ReturnType<typeof captioned>, at: (frame: number) => { camera: Camera; person: Person }, who = client.who) {
  const { left, right } = CONSERVATIVE_MARGINS;
  for (const pill of pills) assert.ok(pill.left >= left && pill.right <= FRAME_WIDTH - right && pill.bottom <= CAPTION_LIMIT_Y, `«${pill.text}» fora da área livre: x ${pill.left.toFixed(0)} a ${pill.right.toFixed(0)}, até y ${pill.bottom.toFixed(0)}`);
  const lines = linesOf(client);
  const start = (index: number) => words.find((word) => word.index === index)!.startFrame;
  const end = (index: number) => words.find((word) => word.index === index)!.endFrame;
  const moods = moodTimeline([{ at: 0, mood: client.mood ?? 'worried' }, ...(client.moods ?? []).map(({ atWord, mood }) => ({ at: start(atWord), mood }))], lines.map(({ from, to }) => ({ start: start(from), end: end(to) })));
  for (let frame = 0; frame < frames; frame += 1) {
    const pill = pills.find(({ from, until }) => frame >= from && frame < until);
    if (!pill) continue;
    const { camera, person } = at(frame);
    const { feet, scale } = standing(camera, person);
    const place = { ...feet, scale: scaleOf(who, person.height * scale, person.room && person.room * scale), left: client.faces === 'left' };
    const goal = person.reach && project(camera, person.reach.at);
    const reach = goal && { x: STAGE.middle + ((goal.x - place.x) / place.scale) * (place.left ? -1 : 1), y: STAGE.floor + (goal.y - place.y) / place.scale, amount: person.reach!.amount };
    const hand = handOnFrame(who, { moods, frame, fps: 30, mouth: 0, beat: beatAt(words, lines, frame), graphite: false, ...(reach ? { reach } : {}) }, place);
    const off = Math.hypot(Math.max(pill.left - hand.x, 0, hand.x - pill.right), Math.max(pill.top - hand.y, 0, hand.y - pill.bottom));
    assert.ok(off >= HAND, `${who}, quadro ${frame}: a mão (${hand.x.toFixed(0)}, ${hand.y.toFixed(0)}) fica a ${off.toFixed(0)} px de «${pill.text}» (x ${pill.left.toFixed(0)} a ${pill.right.toFixed(0)}, y ${pill.top.toFixed(0)} a ${pill.bottom.toFixed(0)})`);
  }
}
