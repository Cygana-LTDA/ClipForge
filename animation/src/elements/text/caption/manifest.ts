import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import type { PropSchema } from '../../../manifest/types.ts';
import type { BrandSurface } from '../../../brand/types.ts';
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

export const CAPTION_MODES_V2 = [...CAPTION_MODES, 'phrase', 'window'] as const;
export type CaptionTone = keyof BrandSurface['caption'];
export const CAPTION_TONES: readonly CaptionTone[] = ['problem', 'solution'];

/**
 * `text.caption` v2: v1 plus the brand captions, which take type and colors from the kit and from the
 * surface of the scene: `phrase`, `window`, and `tone`, which puts the whole block of `pill` in the pill of the
 * phase. The v1 modes draw the same pixels as in v1.
 */
export const captionEntryV2 = defineEntry({
  ...captionEntry,
  version: 2,
  description: 'Legenda sincronizada às palavras da transcrição da narração: os modos da v1, a frase sem caixa da marca, a janela e a pílula por fase da história.',
  props: {
    mode: { type: 'enum', required: false, default: 'pill', values: [...CAPTION_MODES_V2], label: 'Modo' },
    tone: { type: 'enum', required: false, values: [...CAPTION_TONES], label: 'Fase da história', description: 'Só no modo pill: o bloco inteiro fica na pílula do problema ou da solução, com as cores da superfície da cena. Com ela, color, keywordColor e keywords não valem.' },
    ...CAPTION_FIELDS,
    maxWords: { ...CAPTION_FIELDS.maxWords, description: 'Máximo de palavras por bloco; sem valor, o padrão do modo (punch 1, progressive 4, pill 5, pill com fase 3, minimal 2, phrase 4, window 5).' },
    y: { ...CAPTION_FIELDS.y, description: 'Centro do bloco da legenda em px; sem valor, o padrão do modo (progressive 370, punch e pill 1220, minimal 1250, phrase e pill com fase 1180, window 1144).' },
    x: { type: 'integer', required: false, min: 330, max: 750, label: 'Centro horizontal', description: 'Só em phrase, window e na pílula com fase, que ocupam 660 px. Sem valor, 450: a faixa livre também em anúncio (x 120 a 780). 540 centra no quadro e serve só ao orgânico.' },
    size: { ...CAPTION_FIELDS.size, description: 'Sem valor, o padrão do modo. Em punch, phrase, window e na pílula com fase é o máximo: diminui até caber.' },
  },
});

export const CAPTION_ALIGNS = ['center', 'left'] as const;

/** The first version whose blocks close a thought; the lint reads the same rule from the version. */
export const CAPTION_SENSE_VERSION = 3;

/**
 * `text.caption` v3: v2 with the words cut where the sentence allows (sense.ts): a block does not end in an article, a
 * preposition or a conjunction. Same props and same drawing.
 */
export const captionEntryV3 = defineEntry({
  ...captionEntryV2,
  version: CAPTION_SENSE_VERSION,
  description: 'Legenda sincronizada às palavras da transcrição da narração, em blocos que fecham um sentido: os modos e o desenho da v2, sem bloco que termine em artigo, preposição ou conjunção.',
  props: {
    ...captionEntryV2.props,
    maxWords: { ...captionEntryV2.props.maxWords, description: 'Máximo de palavras por bloco, mais uma quando ela liga um artigo, preposição ou conjunção à palavra dele; sem valor, o padrão do modo (punch 1, progressive 4, pill 5, pill com fase 3, minimal 2, phrase 4, window 5).' },
  },
});

/**
 * `text.caption` v4: v3 with the brand captions lined up with a title on the left (`align`). Without it, the same pixels
 * as v3.
 */
export const captionEntryV4 = defineEntry({
  ...captionEntryV3,
  version: 4,
  description: 'Legenda sincronizada às palavras da transcrição da narração: a v3, com a frase e a pílula com fase também alinhadas à esquerda da faixa.',
  props: {
    ...captionEntryV3.props,
    align: { type: 'enum', required: false, default: 'center', values: [...CAPTION_ALIGNS], label: 'Alinhamento', description: 'Só em phrase e na pílula com fase. left: cada bloco começa na borda esquerda da faixa de 660 px (x 120, com x em 450), alinhado ao título de um anúncio.' },
  },
});

export interface CaptionPropsV2 extends CaptionFieldProps {
  mode: (typeof CAPTION_MODES_V2)[number];
  tone?: CaptionTone;
  x?: number;
  /** From v4 on. */
  align?: (typeof CAPTION_ALIGNS)[number];
}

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
