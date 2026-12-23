// When things happen in a document, from the resolved composition alone (no browser): scenes, phrases of the narration,
// states of the characters and every prop that names a word or a frame.
import type { EntryRef, ResolvedComposition, ResolvedWord } from '../../src/composition/types.ts';
import type { Rect } from '../../src/lint/types.ts';
import { moodTimeline } from '../../src/elements/character/client/timeline.ts';
import { poseTimeline, type PoseChange } from '../../src/elements/character/eye/timeline.ts';

export interface Moment {
  /** Absolute frame. */
  frame: number;
  /** Absolute, exclusive, for what lasts. */
  end?: number;
  kind: 'cena' | 'frase' | 'estado' | 'gesto';
  /** Index of the scene, and of the layer when there is one. */
  scene?: number;
  layer?: number;
  text: string;
}

/** Phrases end where the text ends them. */
export function phrases(words: readonly ResolvedWord[]): { frame: number; end: number; text: string }[] {
  const out: { frame: number; end: number; text: string }[] = [];
  let open = true;
  for (const word of words) {
    const last = out[out.length - 1];
    if (open) out.push({ frame: word.startFrame, end: word.endFrame, text: word.text });
    else Object.assign(last, { end: word.endFrame, text: `${last.text} ${word.text}` });
    open = /[.?!…]["”»)]*$/u.test(word.text);
  }
  return out;
}

/** Props named like a word that are a count or a speed. */
const COUNTS = new Set(['maxWords', 'framesPerWord', 'titleFramesPerWord']);
const isWord = (key: string) => !COUNTS.has(key) && /(?:Words?|^wordStart|^wordEnd)$/u.test(key);
const isFrame = (key: string) => key === 'at' || /At$/u.test(key);

/** The props that name a moment, by the way the catalog names them: `atWord`, `showAtWord`, `cueWords`, `at`, `showAt`. */
function cues(props: unknown, start: number, wordAt: ReadonlyMap<number, ResolvedWord>, path = ''): { frame: number; text: string }[] {
  if (Array.isArray(props)) return props.flatMap((item, i) => cues(item, start, wordAt, `${path}/${i}`));
  if (props === null || typeof props !== 'object') return [];
  const record = props as Record<string, unknown>;
  return Object.entries(record).flatMap(([key, value]) => {
    const here = `${path}/${key}`;
    if (isWord(key)) {
      return [value].flat().flatMap((index, i, all) => {
        const word = typeof index === 'number' ? wordAt.get(index) : undefined;
        return word ? [{ frame: /^(?:toWord|wordEnd)$/u.test(key) ? word.endFrame : word.startFrame, text: `${here}${all.length > 1 ? `/${i}` : ''} «${word.text}»` }] : [];
      });
    }
    // The word wins over the frame when a document has both, so the frame says nothing then.
    if (isFrame(key) && typeof value === 'number') return record[key === 'at' ? 'atWord' : `${key}Word`] === undefined && record[`${key}Words`] === undefined ? [{ frame: start + value, text: here }] : [];
    return cues(value, start, wordAt, here);
  });
}

/** Changes of state of a character, as the layer works them out. */
function states({ id }: EntryRef, props: Record<string, any>, start: number, wordAt: ReadonlyMap<number, ResolvedWord>): { frame: number; text: string }[] {
  if (!['character.client', 'character.team', 'character.eye'].includes(id)) return [];
  const from = (index: number) => Math.max(0, (wordAt.get(index)?.startFrame ?? start) - start);
  const spoken = (props.lines ?? []).map((line: any) => {
    const last = wordAt.get(line.toWord);
    return { start: from(line.fromWord), end: from(line.toWord) + (last ? last.endFrame - last.startFrame : 0), pose: line.pose };
  });
  if (id === 'character.eye') {
    const changes: PoseChange[] = [{ at: 0, pose: props.pose }, ...(props.poses ?? []).map((change: any) => ({ at: from(change.atWord), pose: change.pose }))];
    return poseTimeline(changes, spoken).map(({ at, pose }) => ({ frame: start + at, text: pose }));
  }
  const changes = [{ at: 0, mood: props.mood }, ...(props.moods ?? []).map((change: any) => ({ at: from(change.atWord), mood: change.mood }))];
  return moodTimeline(changes, spoken).map(({ at, mood }) => ({ frame: start + at, text: `${props.who}: ${mood}` }));
}

const ORDER = ['cena', 'frase', 'estado', 'gesto'];

export function momentsOf(composition: ResolvedComposition): Moment[] {
  const words = composition.words ?? [];
  const wordAt = new Map(words.map((word) => [word.index, word]));
  const out: Moment[] = phrases(words).map((phrase) => ({ kind: 'frase', ...phrase }));
  composition.scenes.forEach((scene, i) => {
    out.push({ kind: 'cena', frame: scene.startFrame, end: scene.endFrame, scene: i, text: scene.name });
    const parts = scene.kind === 'template' ? [{ entry: scene.template, props: scene.props, start: scene.startFrame, layer: undefined }]
      : scene.layers.map((layer, k) => ({ entry: layer.element, props: layer.props, start: scene.startFrame + layer.startFrame, layer: k }));
    for (const { entry, props, start, layer } of parts) {
      const at = { scene: i, ...(layer === undefined ? {} : { layer }) };
      out.push(...states(entry, props, start, wordAt).map((state): Moment => ({ kind: 'estado', ...at, ...state })));
      out.push(...cues(props, start, wordAt).map(({ frame, text }): Moment => ({ kind: 'gesto', ...at, frame, text: `${entry.id} ${text}` })));
    }
  });
  return out.sort((a, b) => a.frame - b.frame || ORDER.indexOf(a.kind) - ORDER.indexOf(b.kind));
}

export interface MeasuredBox {
  name: string;
  scene: number;
  layer: number | null;
  box: Rect;
}

/** The box is the union over the frames it was seen in. */
export interface Area extends Rect {
  name: string;
  scene: number;
  layer: number | null;
  frames: number[];
}

/** What each text, object and figure took of the frame, over the frames that were measured. */
export function areasOf(measured: readonly { frame: number; boxes: readonly MeasuredBox[] }[]): Area[] {
  const areas = new Map<string, Area>();
  for (const { frame, boxes } of measured) {
    for (const { name, scene, layer, box } of boxes) {
      const key = `${scene} ${layer} ${name}`;
      const area = areas.get(key) ?? { name, scene, layer, left: Infinity, top: Infinity, right: -Infinity, bottom: -Infinity, frames: [] };
      area.left = Math.min(area.left, box.left);
      area.top = Math.min(area.top, box.top);
      area.right = Math.max(area.right, box.right);
      area.bottom = Math.max(area.bottom, box.bottom);
      if (!area.frames.includes(frame)) area.frames.push(frame);
      areas.set(key, area);
    }
  }
  return [...areas.values()].sort((a, b) => a.scene - b.scene || a.top - b.top);
}
