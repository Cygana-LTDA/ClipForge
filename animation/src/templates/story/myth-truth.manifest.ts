import { defineEntry, VERTICAL_1080 } from '../../catalog/define.ts';
import { STORY_COMMON_FIELDS, STORY_COMMON_FIELDS_V2, STORY_COMMON_FIELDS_V3, type StoryCommonProps } from './shared.ts';

/**
 * `story.myth-truth` v1 — Mito × Verdade (docs/index.html#animacao-catalogo): the
 * claim under a "MITO OU VERDADE?" chip and, at `stampAt`, a stamp that slams
 * onto it, red "FALSO" or green "VERDADE", followed by the explanation. One
 * scene per claim.
 */
export const mythTruthEntry = defineEntry({
  id: 'story.myth-truth',
  version: 1,
  name: 'Mito × Verdade',
  description: 'Uma afirmação com o carimbo FALSO ou VERDADE batendo sobre ela e a explicação em seguida, sobre B-roll opcional.',
  category: 'story',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 45, maxFrames: 900 },
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    claim: { type: 'text', required: true, maxChars: 80, maxLines: 4, label: 'Afirmação' },
    verdict: { type: 'enum', required: true, values: ['myth', 'truth'], label: 'Veredito', description: 'myth carimba FALSO (vermelho); truth carimba VERDADE (verde).' },
    stampText: { type: 'text', required: false, maxChars: 10, maxLines: 1, label: 'Texto do carimbo', description: 'Sem valor, "FALSO" ou "VERDADE" conforme o veredito.' },
    stampAt: { type: 'integer', required: false, default: 45, min: 10, max: 900, label: 'Quadro do carimbo', description: 'Contado do início da cena.' },
    explanation: { type: 'text', required: false, maxChars: 72, maxLines: 3, label: 'Explicação', description: 'Entra 8 quadros depois do carimbo.' },
    ...STORY_COMMON_FIELDS,
  },
});

/** `story.myth-truth` v2: the caption follows `text.caption` v5 (cut by sense, blocks of the author). The frames of v1 do not move. */
export const mythTruthEntryV2 = defineEntry({
  ...mythTruthEntry,
  version: 2,
  props: {
    ...mythTruthEntry.props,
    caption: STORY_COMMON_FIELDS_V2.caption,
  },
});

/** `story.myth-truth` v3: the caption follows `text.caption` v7 (band, light ground, and its own first and last word). The frames of v2 do not move. */
export const mythTruthEntryV3 = defineEntry({
  ...mythTruthEntryV2,
  version: 3,
  props: { ...mythTruthEntryV2.props, caption: STORY_COMMON_FIELDS_V3.caption },
});

/** `story.myth-truth` v4: with a caption on, the claim, the stamp and the explanation go up to leave its lines free. Without one, the pixels of v3. */
export const mythTruthEntryV4 = defineEntry({
  ...mythTruthEntryV3,
  version: 4,
});

export interface MythTruthProps extends StoryCommonProps {
  claim: string;
  verdict: 'myth' | 'truth';
  stampText?: string;
  stampAt: number;
  explanation?: string;
}
