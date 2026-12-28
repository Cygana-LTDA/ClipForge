/**
 * What the entrance of a scene hides (docs/index.html#animacao-lint). The incoming scene runs on its own clock while
 * it is cut, moved or dissolved, so a text has less time to be read and an event may happen where nobody sees it. The
 * validator cannot tell (the scene is long enough), so these warnings are computed here, from the composition alone.
 */
import { elementEntries, templateEntries } from '../catalog/entries.ts';
import type { ResolvedComposition, ResolvedScene, ResolvedWord } from '../composition/types.ts';
import { CAPTION_MIN_FRAMES, captionChunks, captionRules, captionSense, type ChunkRules } from '../elements/text/caption/chunks.ts';
import type { CatalogEntry } from '../manifest/types.ts';
import { countNewWords, visibleTexts } from '../validate/props.ts';
import { sceneFrameValues } from '../validate/scene-frames.ts';
import { LintCodes, type LintIssue } from './types.ts';

const MAX_WORDS_PER_SECOND = 10;

/** Props that name the transcript word an event starts on. Not `wordEnd`/`untilWord` (an end) nor `keywords` (a color). */
const WORD_CUE = /^(cueWords?|wordStart|atWord|.+AtWord)$/;

interface Part {
  path: string;
  props: Record<string, unknown>;
  entry: CatalogEntry | undefined;
  /** Frames of the scene this part is on screen. */
  from: number;
  to: number;
}

function partsOf(scene: ResolvedScene, path: string): Part[] {
  const find = (entries: readonly CatalogEntry[], ref: { id: string; version: number }) => entries.find((entry) => entry.id === ref.id && entry.version === ref.version);
  const template = scene.kind === 'template' ? [{ path: `${path}/props`, props: scene.props, entry: find(templateEntries, scene.template), from: 0, to: scene.durationFrames }] : [];
  return [...template, ...(scene.layers ?? []).map((layer, j) => ({
    path: `${path}/layers/${j}/props`,
    props: layer.props,
    entry: find(elementEntries, layer.element),
    from: layer.startFrame,
    to: Math.min(layer.endFrame, scene.durationFrames),
  }))];
}

function wordCues(value: unknown, pointer: string, isCue = false): { pointer: string; index: number }[] {
  if (typeof value === 'number') return isCue ? [{ pointer, index: value }] : [];
  if (value === null || typeof value !== 'object') return [];
  if (Array.isArray(value)) return value.flatMap((item, i) => wordCues(item, `${pointer}/${i}`, isCue));
  return Object.entries(value).flatMap(([name, item]) => wordCues(item, `${pointer}/${name}`, WORD_CUE.test(name)));
}

/** The version of `text.caption` a template follows: `over` came with v7 and `blocks` with v5, and before it the templates kept the cut of v1. */
function embeddedVersion(entry: CatalogEntry | undefined): number {
  const caption = entry?.props.caption;
  return caption?.type !== 'object' ? 1 : 'over' in caption.fields ? 7 : 'blocks' in caption.fields ? 5 : 1;
}

/** The caption this part draws, with the props that decide its chunks. */
function captionOf(part: Part): { path: string; rules: ChunkRules } | null {
  const own = part.entry?.id === 'text.caption';
  const props = (own ? part.props : part.props.caption) as { mode?: unknown; tone?: string; maxWords?: number } | null | undefined;
  if (!props || typeof props.mode !== 'string' || props.mode === 'none') return null;
  const rules = captionRules(props as Parameters<typeof captionRules>[0], captionSense(own ? part.entry!.version : embeddedVersion(part.entry)));
  return { path: own ? part.path : `${part.path}/caption`, rules };
}

const tooFast = (words: number, frames: number, fps: number) => words > 0 && words * fps > MAX_WORDS_PER_SECOND * Math.max(0, frames);

export function transitionIssues(composition: ResolvedComposition): LintIssue[] {
  const { fps } = composition;
  const words = new Map<number, ResolvedWord>((composition.words ?? []).map((word) => [word.index, word]));
  const issues: LintIssue[] = [];
  let before = new Set<string>();
  composition.scenes.forEach((scene, i) => {
    const parts = partsOf(scene, `/scenes/${i}`);
    const texts = parts.map((part) => (part.entry ? visibleTexts(part.props, part.entry.props) : []));
    const alreadyThere = before;
    before = new Set(texts.flat());
    if (scene.transition.kind === 'cut') return;

    const covered = scene.transition.durationFrames;
    const alone = scene.startFrame + covered;
    const warn = (code: LintIssue['code'], path: string, frame: number, message: string, hint: string) =>
      issues.push({ severity: 'warning', code, path, frame, message, hint });

    parts.forEach((part, j) => {
      // A text the previous scene already showed was read there, as in the reading speed of the validator.
      const count = countNewWords(texts[j], alreadyThere);
      const clear = part.to - Math.max(part.from, covered);
      if (tooFast(count, clear, fps) && !tooFast(count, part.to - part.from, fps)) {
        warn(LintCodes.transitionReadingTime, part.path, scene.startFrame + part.from,
          `${count} palavra(s) ficam só ${Math.max(0, clear)} quadro(s) na tela depois da transição de ${covered} quadros.`,
          'Encurte a transição, alongue a cena ou faça o texto entrar depois dela.');
      }

      const caption = captionOf(part);
      if (caption && composition.words) {
        const hidden = captionChunks(composition.words, scene.startFrame + part.from, scene.startFrame + part.to, caption.rules)
          .filter((chunk) => chunk.showFrom < alone && chunk.showUntil - alone < CAPTION_MIN_FRAMES);
        if (hidden.length > 0) {
          const said = hidden.flatMap((chunk) => chunk.words.map((word) => word.text)).join(' ');
          warn(LintCodes.transitionReadingTime, caption.path, hidden[0].showFrom,
            `A legenda "${said}" passa quase toda durante a transição de ${covered} quadros.`,
            'Encurte a transição ou corte a cena numa pausa da fala.');
        }
      }

      for (const cue of wordCues(part.props, '')) {
        const word = words.get(cue.index);
        if (!word || word.startFrame < scene.startFrame || word.startFrame >= alone) continue;
        warn(LintCodes.transitionEventCovered, part.path + cue.pointer, word.startFrame,
          `O evento da palavra ${word.index} ("${word.text}") começa no quadro ${word.startFrame}, com a cena ainda entrando (até o ${alone - 1}).`,
          'Encurte a transição, comece a cena antes ou marque o evento numa palavra depois dela.');
      }

      if (scene.kind !== 'template' || j > 0 || !part.entry) return;
      for (const event of sceneFrameValues(part.entry, part.props)) {
        // 0 is "there since the start", not an event.
        if (event.value === 0 || event.value >= covered) continue;
        warn(LintCodes.transitionEventCovered, part.path + event.pointer, scene.startFrame + event.value,
          `O evento do quadro ${event.value} da cena acontece durante a transição de ${covered} quadros.`,
          'Encurte a transição ou passe o evento para depois dela.');
      }
    });
  });
  return issues;
}
