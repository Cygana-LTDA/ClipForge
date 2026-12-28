import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import type { PropChange, PropSchema } from '../../../manifest/types.ts';
import type { BrandSurface } from '../../../brand/types.ts';
import { CAPTION_MODES, type CaptionBlock, type CaptionCase, type CaptionMode } from './chunks.ts';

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

/** Measures of the horizontal (layout.ts): every mode in the caption area, and no caption under 56 px. */
const WIDE_CAPTION_FIELDS = {
  y: { min: 120, max: 960, description: 'Centro do bloco da legenda em px; sem valor, 828: o meio da faixa da legenda, em todos os modos.' },
  size: { min: 56, description: 'Sem valor, o padrão do modo (punch 124, progressive, pill e phrase 68, minimal 72, window 64). É o máximo: diminui até 56 para caber em duas linhas na faixa da legenda.' },
} satisfies Record<string, PropChange>;
const WIDE_CAPTION_FIELDS_V2 = {
  ...WIDE_CAPTION_FIELDS,
  x: { min: 720, max: 1200, description: 'Só em phrase, window e na pílula com fase. Sem valor, 960: o meio da tela.' },
} satisfies Record<string, PropChange>;
const WIDE_CAPTION_FIELDS_V4 = {
  ...WIDE_CAPTION_FIELDS_V2,
  align: { description: 'Só em phrase e na pílula com fase. left: cada bloco começa na borda esquerda da faixa da legenda (x 336, com x em 960).' },
} satisfies Record<string, PropChange>;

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
  owner: 'livre',
  durationRule: { kind: 'fromWords' },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    mode: { type: 'enum', required: false, default: 'punch', values: [...CAPTION_MODES], label: 'Modo' },
    ...CAPTION_FIELDS,
  },
  formats: { horizontal: { props: WIDE_CAPTION_FIELDS } },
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
  formats: { horizontal: { props: WIDE_CAPTION_FIELDS_V2 } },
});

export const CAPTION_ALIGNS = ['center', 'left'] as const;

/**
 * `text.caption` v3: v2 with the words cut where the sentence allows (sense.ts): a block does not end in an article, a
 * preposition or a conjunction. Same props and same drawing.
 */
export const captionEntryV3 = defineEntry({
  ...captionEntryV2,
  version: 3,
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
  formats: { horizontal: { props: WIDE_CAPTION_FIELDS_V4 } },
});

/** Caption props of `text.caption` v5 and of the templates that follow it: the shared ones, with the blocks of the author. */
export const CAPTION_FIELDS_V5 = {
  ...CAPTION_FIELDS,
  maxWords: { ...CAPTION_FIELDS.maxWords, description: `${CAPTION_FIELDS.maxWords.description} Passa do máximo quando isso liga uma palavra curta (artigo, preposição, conjunção, sujeito em inglês) à palavra dela; para um número exato num trecho, use blocks.` },
  keywordColor: { ...CAPTION_FIELDS.keywordColor, description: 'punch e minimal: cor da palavra (padrão accentHi); pill: fundo do pill (padrão accent); progressive: SelectionBox (padrão accent).' },
  blocks: {
    type: 'list',
    required: false,
    min: 0,
    max: 64,
    of: {
      type: 'object',
      fields: {
        from: { type: 'integer', required: true, min: 0, max: 99999, label: 'Primeira palavra (índice)' },
        words: { type: 'integer', required: true, min: 1, max: 8, label: 'Palavras no bloco' },
      },
    },
    label: 'Blocos escolhidos',
    description: 'Trechos em que o autor escolhe a quebra: o bloco tem exatamente essas palavras da transcrição, acima ou abaixo de maxWords. O resto da fala segue a quebra automática.',
  },
} satisfies Record<string, PropSchema>;

/**
 * `text.caption` v5: v4 with the blocks the author chooses (`blocks`), more English words in the cut by sense and the
 * highlight in the color of the brand.
 */
export const captionEntryV5 = defineEntry({
  ...captionEntryV4,
  version: 5,
  description: 'Legenda sincronizada às palavras da transcrição da narração: a v4, com a quebra escolhida por trecho, a separação por sentido também em inglês e o destaque na cor da marca.',
  props: {
    ...captionEntryV4.props,
    maxWords: { ...captionEntryV4.props.maxWords, description: 'Máximo de palavras por bloco; sem valor, o padrão do modo (punch 1, progressive 4, pill 5, pill com fase 3, minimal 2, phrase 4, window 5). Passa dele quando isso liga uma palavra curta (artigo, preposição, conjunção, sujeito em inglês) à palavra dela; para um número exato num trecho, use blocks.' },
    keywordColor: CAPTION_FIELDS_V5.keywordColor,
    blocks: CAPTION_FIELDS_V5.blocks,
  },
});

/** `text.caption` v6: v5 with the color of the letters inside the pill of a keyword (`keywordTextColor`). */
export const captionEntryV6 = defineEntry({
  ...captionEntryV5,
  version: 6,
  description: 'Legenda sincronizada às palavras da transcrição da narração: a v5, com a cor das letras dentro do destaque da pílula à escolha.',
  props: {
    ...captionEntryV5.props,
    keywordTextColor: { type: 'color', required: false, label: 'Cor do texto no destaque', description: 'Só na pílula sem fase: as letras da palavra-chave dentro do destaque. Sem valor, a cor do texto. Com destaque claro, use uma cor escura.' },
  },
});

/**
 * What v7 adds, all optional: a band behind the words and the side of the brand palette that reads over a light picture.
 * `color` has no default any more, because the one it takes depends on `over`.
 */
export const CAPTION_GROUNDS = ['dark', 'light'] as const;
const GROUND_FIELDS = {
  color: { type: 'color', required: false, label: 'Cor do texto', description: 'Sem valor, fg, ou a letra que over pede.' },
  over: { type: 'enum', required: false, values: [...CAPTION_GROUNDS], label: 'O que está atrás', description: 'Quando a imagem atrás não tem o tom do fundo da cena. light: letra escura, destaque em accent e contorno do punch claro, sem sombra. dark: letra clara e destaque da marca sobre o escuro. Uma cor escolhida vale mais. Sem valor, as cores da cena. Não vale na janela nem na pílula com fase, que têm as cores delas.' },
  bandColor: { type: 'color', required: false, label: 'Faixa atrás do texto', description: 'Cor da faixa atrás de cada bloco, para ler sobre imagem de qualquer tom. Sem valor, não há faixa. Não vale na janela nem na pílula com fase, que já têm fundo.' },
} satisfies Record<string, PropSchema>;

/** `text.caption` v7: v6 with the band and the ground. */
export const captionEntryV7 = defineEntry({
  ...captionEntryV6,
  version: 7,
  description: 'Legenda sincronizada às palavras da transcrição da narração: a v6, com faixa opcional atrás do texto e as cores da marca para imagem clara.',
  props: { ...captionEntryV6.props, ...GROUND_FIELDS },
});

/** Caption props of the templates that follow v7: those of v5 and v6, the band, the ground, and where the caption starts and ends. */
export const CAPTION_FIELDS_V7 = {
  ...CAPTION_FIELDS_V5,
  keywordTextColor: captionEntryV6.props.keywordTextColor,
  ...GROUND_FIELDS,
  fromWord: { type: 'integer', required: false, min: 0, max: 99999, label: 'Começa na palavra (índice)', description: 'Primeira palavra da transcrição que a legenda da cena mostra. Sem valor, a primeira da cena.' },
  toWord: { type: 'integer', required: false, min: 0, max: 99999, label: 'Termina na palavra (índice)', description: 'Última palavra da transcrição que a legenda da cena mostra. Sem valor, a última da cena.' },
} satisfies Record<string, PropSchema>;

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
  /** Always there before v7. */
  color?: string;
  keywordColor?: string;
  upcomingColor: string;
  size?: number;
  /** From v5 on. */
  blocks?: CaptionBlock[];
  /** From v6 on. */
  keywordTextColor?: string;
  /** From v7 on. */
  over?: (typeof CAPTION_GROUNDS)[number];
  bandColor?: string;
  /** From v7 on, in the templates: a layer has its own start and end. */
  fromWord?: number;
  toWord?: number;
}

export interface CaptionProps extends CaptionFieldProps {
  mode: CaptionMode;
}
