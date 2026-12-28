/**
 * Prop fields shared by the F5 media templates (keyword-pill, curiosity and
 * the story.* scene structures): an optional B-roll behind everything, a
 * caption synced to the narration, a background color. No JSX, so the
 * manifest build imports it without a bundler.
 */

import { CAPTION_FIELDS, CAPTION_FIELDS_V5, CAPTION_FIELDS_V7, type CaptionFieldProps } from '../../elements/text/caption/manifest.ts';
import { BROLL_FIELDS, type BrollFieldProps } from '../../elements/media/shared.ts';
import type { PropSchema } from '../../manifest/types.ts';

/** The optional `broll` object (see BROLL_FIELDS). */
export const BROLL_FIELD = {
  type: 'object',
  required: false,
  label: 'B-roll (imagem ou vídeo)',
  description: 'Imagem com Ken Burns ou vídeo (quadros extraídos pelo FFmpeg) atrás de tudo. Sem ele, o fundo é a cor de `background`.',
  fields: BROLL_FIELDS,
} satisfies PropSchema;

/** Caption `y` of the 70–75% references (docs/index.html#animacao-legendas): ~72% of the height. */
export const REFERENCE_CAPTION_Y = 1380;

/** `caption` of a template: `modes` plus `none`, with the shared caption fields. `fallback` is the default mode. */
export function captionField(modes: readonly string[], fallback: string, shared: Record<string, PropSchema> = CAPTION_FIELDS): PropSchema {
  return {
    type: 'object',
    required: false,
    default: {},
    label: 'Legenda',
    description: `Sem y, fica em ${REFERENCE_CAPTION_Y} px (~72%), como nas referências; esse valor passa da margem conservadora (aviso de lint, não bloqueia).`,
    fields: {
      mode: { type: 'enum', required: false, default: fallback, values: [...modes, 'none'], label: 'Modo' },
      ...shared,
    },
  };
}

/** The same, for a template version whose caption follows `text.caption` v5 (cut by sense, blocks of the author, brand highlight). */
export const captionFieldV5 = (modes: readonly string[], fallback: string) => captionField(modes, fallback, CAPTION_FIELDS_V5);

/** The same, following v7: the band, the ground and the first and last word of the caption. */
export const captionFieldV7 = (modes: readonly string[], fallback: string) => captionField(modes, fallback, CAPTION_FIELDS_V7);

export interface TemplateCaption extends CaptionFieldProps {
  mode: 'punch' | 'pill' | 'none';
}

export const BACKGROUND_FIELD = { type: 'color', required: false, default: 'bg', label: 'Fundo' } satisfies PropSchema;

export interface BackdropProps {
  broll?: BrollFieldProps;
  background: string;
}
