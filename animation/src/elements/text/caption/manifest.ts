import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import type { PropSchema } from '../../../manifest/types.ts';
import { CAPTION_MODES, type CaptionCase, type CaptionMode } from './chunks.ts';

/**
 * Caption props shared by `text.caption` and the templates that embed a
 * caption (tech-stage). Keywords are transcript word INDEXES, never text or
 * times: the word's frames stay the transcript's (temporal authority), and an
 * index survives punctuation or case differences in what Whisper heard.
 * Indexes that are not shown in the window (or not in the transcript) mark
 * nothing; the validator cannot compare a prop with the transcript.
 */
export const CAPTION_FIELDS = {
  keywords: {
    type: 'list',
    required: false,
    min: 0,
    max: 32,
    of: { type: 'integer', min: 0, max: 99999 },
    label: 'Palavras-chave (índices)',
    description: 'Índices das palavras da transcrição destacadas (cor, pill ou SelectionBox, conforme o modo).',
  },
  maxWords: {
    type: 'integer',
    required: false,
    min: 1,
    max: 5,
    label: 'Palavras por troca',
    description: 'Máximo de palavras por bloco; sem valor, o padrão do modo (punch 1, progressive 4, pill 5, minimal 2).',
  },
  y: {
    type: 'integer',
    required: false,
    min: 160,
    max: 1560,
    label: 'Centro vertical',
    description: 'Centro do bloco da legenda em px; sem valor, o padrão do modo (progressive 370, punch 1220, pill 1220, minimal 1250).',
  },
  textCase: { type: 'enum', required: false, default: 'auto', values: ['auto', 'upper', 'lower', 'none'], label: 'Caixa do texto' },
  color: { type: 'color', required: false, default: 'fg', label: 'Cor do texto' },
  keywordColor: {
    type: 'color',
    required: false,
    label: 'Cor do destaque',
    description: 'punch e minimal: cor da palavra (padrão #FFD60A); pill: fundo do pill (padrão accent); progressive: SelectionBox (padrão accent).',
  },
  upcomingColor: { type: 'color', required: false, default: '#707070', label: 'Cor das palavras por dizer (progressive)' },
  size: { type: 'integer', required: false, min: 24, max: 160, label: 'Tamanho da fonte', description: 'Sem valor, o padrão do modo (punch ajusta pelo comprimento).' },
} satisfies Record<string, PropSchema>;

/**
 * `text.caption` v1: ONE caption component synced to the narration words of
 * the composition (docs/index.html#animacao-legendas), with the modes `punch`,
 * `progressive`, `pill` and `minimal`. `fromWords`: as a layer it requires
 * `audio.narration` (a caption without narration is a validation error).
 */
export const captionEntry = defineEntry({
  id: 'text.caption',
  version: 1,
  name: 'Legenda',
  description: 'Legenda sincronizada às palavras da transcrição da narração: punch, progressive, pill ou minimal.',
  category: 'text',
  durationRule: { kind: 'fromWords' },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: [VERTICAL_1080], alpha: true, requiresGpu: false },
  props: {
    mode: { type: 'enum', required: false, default: 'punch', values: [...CAPTION_MODES], label: 'Modo' },
    ...CAPTION_FIELDS,
  },
});

export interface CaptionFieldProps {
  keywords?: number[];
  maxWords?: number;
  y?: number;
  textCase: CaptionCase;
  color: string;
  keywordColor?: string;
  upcomingColor: string;
  size?: number;
}

export interface CaptionProps extends CaptionFieldProps {
  mode: CaptionMode;
}
