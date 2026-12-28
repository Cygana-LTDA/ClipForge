/**
 * Intra-scene frame props (F5): integer props of a template that name a frame
 * COUNTED FROM THE START OF THE SCENE (an entrance, a reveal, a stamp). A value
 * at or past the scene's last frame means the thing never appears, which the
 * prop schema cannot see (it does not know the scene length). Both validators
 * report it as the error `template.frame_beyond_scene` instead of rendering a
 * scene that silently drops its payoff.
 *
 * The list is per template VERSION and is mirrored in C#
 * (AnimationSceneFrames.Props); the shared fixtures under
 * animation/fixtures/documents/ (context `templates.context.json`) keep the two
 * in step. A pattern is a JSON pointer relative to the scene props where `*`
 * matches every list item. Only values that passed their own schema (an
 * integer inside [min, max]) are checked, so a prop error is never reported
 * twice. Defaults count: a default reveal that a short scene never reaches is
 * the same mistake as a written one.
 */

import type { CatalogEntry, ItemSchema, PropSchema } from '../manifest/types.ts';

export const FRAME_BEYOND_SCENE = 'template.frame_beyond_scene';

export const SCENE_FRAME_PROPS: Readonly<Record<string, readonly string[]>> = {
  'story.hook-reveal@1': ['revealAt'],
  'story.hook-reveal@2': ['revealAt'],
  'story.hook-reveal@3': ['revealAt'],
  'story.hook-reveal@4': ['revealAt'],
  'story.myth-truth@1': ['stampAt'],
  'story.myth-truth@2': ['stampAt'],
  'story.myth-truth@3': ['stampAt'],
  'story.myth-truth@4': ['stampAt'],
  'curiosity.scene@1': ['titleBand/at', 'labels/*/at', 'arrows/*/at', 'speedBadge/at', 'cta/at'],
  'curiosity.scene@2': ['titleBand/at', 'labels/*/at', 'arrows/*/at', 'speedBadge/at', 'cta/at'],
  'curiosity.scene@3': ['titleBand/at', 'labels/*/at', 'arrows/*/at', 'speedBadge/at', 'cta/at'],
  'curiosity.scene@4': ['titleBand/at', 'labels/*/at', 'arrows/*/at', 'speedBadge/at', 'cta/at'],
  'dev-board.scene@1': ['steps/*/from'],
  'dev-board.scene@2': ['steps/*/from'],
  'dev-board.scene@3': ['steps/*/from'],
  'dev-board.scene@4': ['steps/*/from'],
};

export interface SceneFrameHit {
  /** Pointer relative to the scene props, with list indexes filled in. */
  pointer: string;
  value: number;
}

function child(schema: ItemSchema | PropSchema, segment: string): ItemSchema | PropSchema | undefined {
  if (schema.type === 'object') return schema.fields[segment];
  if (schema.type === 'list' && segment === '*') return schema.of;
  return undefined;
}

/**
 * Values of the entry's scene-frame props that are >= `durationFrames`, in
 * pattern order and then in list order (the C# twin walks in the same order).
 */
export function framesBeyondScene(entry: CatalogEntry, props: Record<string, unknown>, durationFrames: number): SceneFrameHit[] {
  return sceneFrameValues(entry, props).filter((hit) => hit.value >= durationFrames);
}

/** Every valid scene-frame value of the props, in the same order. */
export function sceneFrameValues(entry: CatalogEntry, props: Record<string, unknown>): SceneFrameHit[] {
  const patterns = SCENE_FRAME_PROPS[`${entry.id}@${entry.version}`];
  if (!patterns) return [];
  const hits: SceneFrameHit[] = [];
  for (const pattern of patterns) {
    const segments = pattern.split('/');
    const walk = (value: unknown, schema: ItemSchema | PropSchema | undefined, depth: number, pointer: string): void => {
      if (schema === undefined) return;
      if (depth === segments.length) {
        if (schema.type !== 'integer' || typeof value !== 'number' || !Number.isInteger(value)) return;
        if (value < schema.min || value > schema.max) return;
        hits.push({ pointer, value });
        return;
      }
      const segment = segments[depth];
      const next = child(schema, segment);
      if (segment === '*') {
        if (!Array.isArray(value)) return;
        value.forEach((item, i) => walk(item, next, depth + 1, `${pointer}/${i}`));
        return;
      }
      if (value === null || typeof value !== 'object' || Array.isArray(value)) return;
      const record = value as Record<string, unknown>;
      if (!(segment in record)) return;
      walk(record[segment], next, depth + 1, `${pointer}/${segment}`);
    };
    const first = segments[0];
    if (!(first in props)) continue;
    walk(props[first], entry.props[first], 1, `/${first}`);
  }
  return hits;
}
