import { defineEntry, VERTICAL_1080 } from '../../catalog/define.ts';
import { STORY_COMMON_FIELDS, STORY_COMMON_FIELDS_V2, STORY_COMMON_FIELDS_V3, type StoryCommonProps } from './shared.ts';

/**
 * `story.countdown` v1 — Contagem regressiva / Top N (docs/index.html#animacao-catalogo): a big NumberBadge with the rank, the item's title and an optional
 * detail. One scene per item, in the order they are told (5, 4, 3 …); the
 * badge pops in on the scene's first frame.
 */
export const countdownEntry = defineEntry({
  id: 'story.countdown',
  version: 1,
  name: 'Contagem regressiva (Top N)',
  description: 'Um item do Top N: selo grande com a posição, título e detalhe opcional, sobre B-roll opcional. Uma cena por item.',
  category: 'story',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 30, maxFrames: 900 },
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    rank: { type: 'text', required: true, maxChars: 4, maxLines: 1, label: 'Posição', description: '"5", "#3" ou "1º".' },
    title: { type: 'text', required: true, maxChars: 48, maxLines: 2, label: 'Título do item' },
    detail: { type: 'text', required: false, maxChars: 80, maxLines: 3, label: 'Detalhe' },
    ...STORY_COMMON_FIELDS,
  },
});

/** `story.countdown` v2: the caption follows `text.caption` v5 (cut by sense, blocks of the author). The frames of v1 do not move. */
export const countdownEntryV2 = defineEntry({
  ...countdownEntry,
  version: 2,
  props: {
    ...countdownEntry.props,
    caption: STORY_COMMON_FIELDS_V2.caption,
  },
});

/** `story.countdown` v3: the caption follows `text.caption` v7 (band, light ground, and its own first and last word). The frames of v2 do not move. */
export const countdownEntryV3 = defineEntry({
  ...countdownEntryV2,
  version: 3,
  props: { ...countdownEntryV2.props, caption: STORY_COMMON_FIELDS_V3.caption },
});

export interface CountdownProps extends StoryCommonProps {
  rank: string;
  title: string;
  detail?: string;
}
