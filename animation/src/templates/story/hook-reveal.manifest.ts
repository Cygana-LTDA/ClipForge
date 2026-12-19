import { defineEntry, VERTICAL_1080 } from '../../catalog/define.ts';
import { STORY_COMMON_FIELDS, type StoryCommonProps } from './shared.ts';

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

export interface HookRevealProps extends StoryCommonProps {
  hook: string;
  reveal: string;
  revealAt: number;
}
