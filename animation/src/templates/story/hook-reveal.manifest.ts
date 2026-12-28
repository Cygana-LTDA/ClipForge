import { defineEntry, VERTICAL_1080 } from '../../catalog/define.ts';
import { STORY_COMMON_FIELDS, STORY_COMMON_FIELDS_V2, STORY_COMMON_FIELDS_V3, type StoryCommonProps } from './shared.ts';

/**
 * `story.hook-reveal` v1 — Gancho → Revelação (docs/index.html#animacao-catalogo):
 * a statement that sets up the question stays on screen and, at `revealAt`,
 * gives way to the answer with the keyword highlighted. One scene is the
 * whole beat; the narration says the hook, a beat, then the reveal.
 */
export const hookRevealEntry = defineEntry({
  id: 'story.hook-reveal',
  version: 1,
  name: 'Gancho → Revelação',
  description: 'Uma frase-gancho que dá lugar à revelação com a palavra-chave destacada em amarelo, sobre B-roll opcional.',
  category: 'story',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 30, maxFrames: 1800 },
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    hook: { type: 'text', required: true, maxChars: 48, maxLines: 3, label: 'Gancho' },
    reveal: {
      type: 'richText',
      required: true,
      maxChars: 48,
      maxLines: 3,
      maxKeywords: 2,
      label: 'Revelação',
      description: 'Palavras-chave entre [[ ]] saem em amarelo.',
    },
    revealAt: { type: 'integer', required: false, default: 60, min: 15, max: 900, label: 'Quadro da revelação', description: 'Contado do início da cena; uma cena mais curta que isso nunca mostra a revelação.' },
    ...STORY_COMMON_FIELDS,
  },
});

/** `story.hook-reveal` v2: the caption follows `text.caption` v5 (cut by sense, blocks of the author). The keyword comes out in the brand color instead of yellow. The frames of v1 do not move. */
export const hookRevealEntryV2 = defineEntry({
  ...hookRevealEntry,
  version: 2,
  description: 'Uma frase-gancho que dá lugar à revelação com a palavra-chave destacada na cor da marca, sobre B-roll opcional.',
  props: {
    ...hookRevealEntry.props,
    caption: STORY_COMMON_FIELDS_V2.caption,
    reveal: { ...hookRevealEntry.props.reveal, description: 'Palavras-chave entre [[ ]] saem na cor de keywordColor.' },
    keywordColor: { type: 'color', required: false, label: 'Cor da palavra-chave', description: 'Sem valor, accentHi, o destaque da marca sobre o escuro.' },
  },
});

/** `story.hook-reveal` v3: the caption follows `text.caption` v7 (band, light ground, and its own first and last word). The frames of v2 do not move. */
export const hookRevealEntryV3 = defineEntry({
  ...hookRevealEntryV2,
  version: 3,
  props: { ...hookRevealEntryV2.props, caption: STORY_COMMON_FIELDS_V3.caption },
});

/** `story.hook-reveal` v4: v3 with the height of the text (`y`), and the comma after a keyword against it. Without either, the pixels of v3. */
export const hookRevealEntryV4 = defineEntry({
  ...hookRevealEntryV3,
  version: 4,
  props: {
    ...hookRevealEntryV3.props,
    y: { type: 'integer', required: false, default: 760, min: 200, max: 1500, label: 'Centro vertical (px)', description: 'Do gancho e da revelação.' },
  },
});

export interface HookRevealProps extends StoryCommonProps {
  hook: string;
  reveal: string;
  revealAt: number;
  /** From v2 on; v1 is yellow. */
  keywordColor?: string;
  /** From v4 on. */
  y?: number;
}
