import { defineEntry, VERTICAL_1080 } from '../../catalog/define.ts';
import { STORY_COMMON_FIELDS, STORY_COMMON_FIELDS_V2, STORY_COMMON_FIELDS_V3, type StoryCommonProps } from './shared.ts';

/** Frames per fact accepted by the perItem rule: 4–8 s (the references run a block every 5–7 s). */
export const MIN_FRAMES_PER_FACT = 120;
export const MAX_FRAMES_PER_FACT = 240;

/**
 * `story.rapid-facts` v1 — Fatos em sequência rápida (docs/index.html#animacao-catalogo): a block every 5–7 s, each with a "FATO i/n" chip, the fact and its
 * own image (Ken Burns) or the shared B-roll. One scene with `durationRule:
 * perItem` over `facts`, split evenly among them (a hard cut between blocks).
 */
export const rapidFactsEntry = defineEntry({
  id: 'story.rapid-facts',
  version: 1,
  name: 'Fatos em sequência rápida',
  description: 'Vários fatos numa cena só, um bloco a cada 5–7 s, com contador "FATO i/n", imagem com Ken Burns por fato e corte seco entre eles.',
  category: 'story',
  owner: 'livre',
  durationRule: { kind: 'perItem', itemsProp: 'facts', minFramesPerItem: MIN_FRAMES_PER_FACT, maxFramesPerItem: MAX_FRAMES_PER_FACT },
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    facts: {
      type: 'list',
      required: true,
      min: 2,
      max: 8,
      label: 'Fatos',
      of: {
        type: 'object',
        fields: {
          text: { type: 'text', required: true, maxChars: 72, maxLines: 4, label: 'Fato' },
          image: { type: 'asset', required: false, kinds: ['image'], label: 'Imagem do fato (Ken Burns)', description: 'Sem imagem, o fato usa o B-roll compartilhado ou o fundo.' },
        },
      },
    },
    ...STORY_COMMON_FIELDS,
  },
});

export interface RapidFact {
  text: string;
  image?: string;
}

/** `story.rapid-facts` v2: the caption follows `text.caption` v5 (cut by sense, blocks of the author). The dot of the chip takes the brand color instead of yellow. The frames of v1 do not move. */
export const rapidFactsEntryV2 = defineEntry({
  ...rapidFactsEntry,
  version: 2,
  props: {
    ...rapidFactsEntry.props,
    caption: STORY_COMMON_FIELDS_V2.caption,
    dotColor: { type: 'color', required: false, default: 'accent', label: 'Cor do ponto do contador' },
  },
});

/** `story.rapid-facts` v3: the caption follows `text.caption` v7 (band, light ground, and its own first and last word). The frames of v2 do not move. */
export const rapidFactsEntryV3 = defineEntry({
  ...rapidFactsEntryV2,
  version: 3,
  props: { ...rapidFactsEntryV2.props, caption: STORY_COMMON_FIELDS_V3.caption },
});

export interface RapidFactsProps extends StoryCommonProps {
  facts: RapidFact[];
  /** From v2 on; v1 is yellow. */
  dotColor?: string;
}
