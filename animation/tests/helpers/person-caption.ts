/** Is the front hand of a hosted character off the caption, and is all that matters where no app covers it? For the tests of the scenes in perspective. */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { brands } from '../../src/brand/index.ts';
import { wordFrames, type ResolvedWord } from '../../src/composition/types.ts';
import { CLIENTS, linesOf, type ClientProps } from '../../src/elements/character/client/manifest.ts';
import { CAST, handOnFrame, scaleOf, STAGE } from '../../src/elements/character/client/paint.ts';
import { beatAt, moodTimeline, sentenceStarts } from '../../src/elements/character/client/timeline.ts';
import { trunkBone } from '../../src/elements/character/team/figure.ts';
import { linesOf as teamLines, type TeamProps } from '../../src/elements/character/team/manifest.ts';
import { scaleOf as teamScale, TEAM } from '../../src/elements/character/team/paint.ts';
import { bySentence, stanceOf } from '../../src/elements/character/team/pose.ts';
import { lens, type V3 as Point } from '../../src/elements/character/team/space.ts';
import type { Camera } from '../../src/elements/scene/perspective/camera.ts';
import { project, type V3 } from '../../src/elements/scene/perspective/camera.ts';
import { standing, type Person } from '../../src/elements/scene/perspective/person.ts';
import { captionChunks, captionRules, captionSense, displayWord } from '../../src/elements/text/caption/chunks.ts';
import { BRAND_CAPTION, brandCaptionLines } from '../../src/elements/text/caption/layout.ts';
import { columnOf, lineLeft, type ColumnAlign, type TextArea } from '../../src/elements/text/shared/column.ts';
import { lineHeightOf, SHAPE_DROP, titleLayout } from '../../src/elements/text/scene-title/logic.ts';
import { AD_FREE_AREA, CAPTION_LIMIT_Y, CONSERVATIVE_MARGINS, FRAME_WIDTH } from '../../src/lint/math.ts';
import { packageRoot } from './fixtures.ts';

/** Half of a hand and the air around it, px of the frame. */
const HAND = 36;
/** Air between the caption and the drawing of a main character, px of the frame. */
const AIR = 12;

interface Layer {
  element: { id: string; version: number };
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
    const props = layer.props as unknown as { mode: 'pill'; tone: string; x?: number; y?: number; size?: number; maxWords?: number; align?: 'center' | 'left' };
    return captionChunks(words, layer.startFrame, layer.endFrame, captionRules(props, captionSense(layer.element.version))).map((chunk) => {
      const texts = chunk.words.map((word) => displayWord(word.text, 'pill', undefined));
      const { size, lines } = brandCaptionLines(face, texts, props.size ?? BRAND_CAPTION.size, true);
      const { padding, lineHeight } = BRAND_CAPTION;
      const w = Math.max(...lines.map((line) => line.width)) + 2 * padding.x * size;
      const h = size * (lines.length * lineHeight + padding.top + padding.bottom);
      const [x, y] = [props.x ?? BRAND_CAPTION.x, props.y ?? BRAND_CAPTION.y];
      const left = props.align === 'left' ? x - BRAND_CAPTION.width / 2 : x - w / 2;
      return { text: texts.join(' '), from: chunk.showFrom, until: chunk.showUntil, left, right: left + w, top: y - h / 2, bottom: y + h / 2 };
    });
  });
  const client = layers.find(({ element }) => element.id === 'character.client')?.props as unknown as ClientProps;
  const team = layers.find(({ element }) => element.id === 'character.team')?.props as unknown as TeamProps;
  const { text, size: asked, top, align = 'left', area = 'post' } = layers.find(({ element }) => element.id === 'text.scene-title')!.props as unknown as { text: string; size: number; top?: number; align?: ColumnAlign; area?: TextArea };
  const ground = layers.map(({ props }) => (props as { surface?: string }).surface).find((surface) => surface) ?? 'dark';
  const shape = brand.surfaces[ground]!.keyword;
  const { size, lines } = titleLayout(face, text, columnOf(align, area).width, asked, shape);
  const edges = lines.map((line) => lineLeft(align, line.width, area));
  const title = { left: Math.min(...edges), right: Math.max(...edges.map((left, i) => left + lines[i].width)), top: top ?? 220, bottom: (top ?? 220) + size * (lines.length * lineHeightOf(shape) + SHAPE_DROP) };
  return { words, pills, title, area, client, team, frames: timing.durationFrames };
}

type Example = ReturnType<typeof captioned>;
type At = (frame: number) => { camera: Camera; person: Person };

const insideAd = (what: string, box: { left: number; right: number; top: number; bottom: number }) => {
  const { left, right, top, bottom } = AD_FREE_AREA;
  assert.ok(box.left >= left && box.right <= right && box.top >= top && box.bottom <= bottom, `${what} fora da área de anúncio: x ${box.left.toFixed(0)} a ${box.right.toFixed(0)}, y ${box.top.toFixed(0)} a ${box.bottom.toFixed(0)}`);
};

/** From the top of the head to the end of the mouth, in heights of the figure, measured on the desk of Pixel. */
const FACE: Record<ClientProps['who'], number> = { gecko: 0.25, 'pen-sketch': 0.3, 'pixel-person': 0.31, armadillo: 0.33, multimeter: 0.37, fuzzy: 0.53, anteater: 0.3, penguin: 0.38 };

/** The clients whose whole face stays inside AD_FREE_AREA in every frame, in this place of the scene. */
export const facesInAd = ({ frames }: Example, at: At): ClientProps['who'][] =>
  CLIENTS.filter((who) =>
    Array.from({ length: Math.ceil(frames / 3) }, (_, i) => at(i * 3)).every(({ camera, person }) => {
      const { feet, scale } = standing(camera, person);
      const drawn = CAST[who].tall * scaleOf(who, person.height * scale, person.room && person.room * scale);
      return feet.x >= AD_FREE_AREA.left && feet.y - drawn >= AD_FREE_AREA.top && feet.y - (1 - FACE[who]) * drawn <= AD_FREE_AREA.bottom;
    }),
  );

/** In an ad, title, captions and the `points` of the scene that matter are inside AD_FREE_AREA. */
export function assertInAdArea({ pills, title, area, frames }: Example, at: At, points: (frame: number) => readonly V3[]) {
  assert.equal(area, 'ad');
  insideAd('título', title);
  for (const pill of pills) {
    insideAd(`«${pill.text}»`, pill);
    assert.ok(pill.top >= title.bottom, `«${pill.text}» encosta no título: ${pill.top.toFixed(0)} e ${title.bottom.toFixed(0)}`);
  }
  for (let frame = 0; frame < frames; frame += 3) {
    const { camera } = at(frame);
    for (const point of points(frame)) {
      const { x, y } = project(camera, point);
      insideAd(`quadro ${frame}: objeto`, { left: x, right: x, top: y, bottom: y });
    }
  }
}

function assertPillsInPost({ pills, area }: Example) {
  const { left, right } = CONSERVATIVE_MARGINS;
  if (area === 'post') for (const pill of pills) assert.ok(pill.left >= left && pill.right <= FRAME_WIDTH - right && pill.bottom <= CAPTION_LIMIT_Y, `«${pill.text}» fora da área livre: x ${pill.left.toFixed(0)} a ${pill.right.toFixed(0)}, até y ${pill.bottom.toFixed(0)}`);
}

const off = (box: { left: number; right: number; top: number; bottom: number }, x: number, y: number) => Math.hypot(Math.max(box.left - x, 0, x - box.right), Math.max(box.top - y, 0, y - box.bottom));

/**
 * What a main character covers, as circles of the drawing: head, trunk, legs and the arms to the tip of the finger. A little
 * wider than the drawing, so it never misses a part of it.
 */
function covers(who: TeamProps['who'], stance: ReturnType<typeof stanceOf>): { part: string; x: number; y: number; r: number }[] {
  const look = TEAM[who];
  const bone = trunkBone(look, stance);
  const at = (p: Point) => { const [x, y, k] = lens(bone(p)); return { x, y, k }; };
  const arm = (side: 1 | -1, { elbow, hand, angle = 0, shape }: typeof stance.left) => {
    const [a, b, c] = [at([side * look.shoulders[0], look.shoulders[1], 0]), at(elbow), at(hand)];
    const reach = shape === 'hidden' ? 0 : 36 * c.k;
    const d = { x: c.x + Math.cos((angle * Math.PI) / 180) * reach, y: c.y + Math.sin((angle * Math.PI) / 180) * reach, k: 1 };
    const along = (from: typeof a, to: typeof a, r: number) => Array.from({ length: 6 }, (_, i) => ({ part: 'braço', x: from.x + ((to.x - from.x) * i) / 5, y: from.y + ((to.y - from.y) * i) / 5, r }));
    return [...along(a, b, 17), ...along(b, c, 13), ...along(c, d, 9), { part: 'mão', x: c.x, y: c.y, r: 18 }];
  };
  const nape = at([0, look.nape + 26, 4]);
  const head = Array.from({ length: 4 }, (_, i) => ({ part: 'cabeça', x: nape.x + stance.shift, y: nape.y + 12 - ((nape.y + 12 + look.tall - 62) * i) / 3, r: 62 }));
  const trunk = look.trunk.map(([y, w]) => ({ ...at([0, y, 0]), w })).flatMap(({ x, y, w }) => [-1, 0, 1].map((k) => ({ part: 'tronco', x: x + k * w * 0.6, y, r: w * 0.45 })));
  const legs = Array.from({ length: 8 }, (_, i) => -150 + i * 20).flatMap((y) => [-26, 26].map((x) => ({ part: 'pernas', x, y, r: 30 })));
  return [...head, ...trunk, ...legs, ...arm(-1, stance.left), ...arm(1, stance.right)];
}

/** The caption never touches a main character: neither the hand nor the body. `hiddenBelow` is the y of the frame from where the scene covers it. */
export function assertTeamOffCaption(example: Example, at: At, hiddenBelow: (frame: number) => number = () => Number.POSITIVE_INFINITY) {
  assertPillsInPost(example);
  const { words, pills, team, frames } = example;
  const { who } = team;
  const lines = teamLines(team);
  const word = (index: number) => words.find((candidate) => candidate.index === index)!;
  const states = moodTimeline([{ at: 0, mood: team.mood ?? ('neutral' as const) }, ...(team.moods ?? []).map(({ atWord, mood }) => ({ at: word(atWord).startFrame, mood }))], lines.map(({ from, to }) => ({ start: word(from).startFrame, end: word(to).endFrame })));
  const moods = bySentence(TEAM[who], states, sentenceStarts(words, lines), 30);
  for (const pill of pills) for (let frame = pill.from; frame < Math.min(pill.until, frames); frame += 1) {
    const { camera, person } = at(frame);
    const { feet, scale } = standing(camera, person);
    const size = teamScale(who, person.height * scale, person.room && person.room * scale);
    const goal = person.reach && project(camera, person.reach.at);
    const stance = stanceOf(TEAM[who], { moods, frame, fps: 30, mouth: 0, beat: beatAt(words, lines, frame), left: team.faces === 'left', tool: team.tool ?? false, ...(goal ? { reach: { x: (goal.x - feet.x) / size, y: (goal.y - feet.y) / size, amount: person.reach!.amount } } : {}) });
    for (const { part, x, y, r } of covers(who, stance)) {
      const [px, py] = [feet.x + x * size, feet.y + y * size];
      const gap = Math.max(off(pill, px, py) - r * size, pill.top - hiddenBelow(frame));
      assert.ok(gap >= AIR, `${who}, quadro ${frame}: ${part} (${px.toFixed(0)}, ${py.toFixed(0)}) fica a ${gap.toFixed(0)} px de «${pill.text}» (x ${pill.left.toFixed(0)} a ${pill.right.toFixed(0)}, y ${pill.top.toFixed(0)} a ${pill.bottom.toFixed(0)})`);
    }
  }
}

/** Every pill of a post is where nothing covers it (an ad: assertInAdArea), and the hand of the client never comes to one of them. */
export function assertHandOffCaption(example: Example, at: At, who = example.client.who) {
  assertPillsInPost(example);
  const { words, pills, client, frames } = example;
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
    const gap = off(pill, hand.x, hand.y);
    assert.ok(gap >= HAND, `${who}, quadro ${frame}: a mão (${hand.x.toFixed(0)}, ${hand.y.toFixed(0)}) fica a ${gap.toFixed(0)} px de «${pill.text}» (x ${pill.left.toFixed(0)} a ${pill.right.toFixed(0)}, y ${pill.top.toFixed(0)} a ${pill.bottom.toFixed(0)})`);
  }
}
