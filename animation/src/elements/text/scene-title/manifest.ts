import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';
import { ALIGN_VALUES, AREA_VALUES, type ColumnAlign, type TextArea } from '../shared/column.ts';

/**
 * `text.scene-title` v1: the title of a scene, readable from frame 0, and the word that matters in the
 * shape of the brand's craft (`keyword` of the surface): a key, a slanted cut, a cable tag, a pill or
 * just the accent color. The word is the last piece: it enters with the gesture.
 */
export const sceneTitleEntry = defineEntry({
  id: 'text.scene-title',
  version: 1,
  name: 'Título da cena',
  description: 'Título de uma a três linhas, com a palavra-chave destacada do jeito da marca: tecla, corte inclinado, etiqueta de cabo, pílula ou só a cor.',
  category: 'text',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    text: { type: 'richText', required: true, maxChars: 72, maxLines: 3, maxKeywords: 1, label: 'Título', description: 'Marque a palavra-chave com [[ ]]. A quebra de linha é automática.' },
    keywordAt: { type: 'integer', required: false, default: 0, min: 0, max: 600, label: 'Quadro em que a palavra-chave entra', description: '0: já está na tela. O lugar dela fica guardado.' },
    cueWord: { type: 'integer', required: false, min: 0, max: 99999, label: 'Palavra da narração (índice)', description: 'A palavra-chave entra nesta palavra da transcrição, no lugar de keywordAt.' },
    top: { type: 'integer', required: false, default: 220, min: 200, max: 1200, label: 'Topo (px)' },
    size: { type: 'integer', required: false, default: 112, min: 52, max: 160, label: 'Tamanho máximo (px)' },
    align: { type: 'enum', required: false, default: 'left', values: ALIGN_VALUES, label: 'Alinhamento' },
  },
  formats: {
    horizontal: {
      durationRule: WHOLE_HORIZONTAL,
      props: {
        top: { default: 96, min: 56, max: 900 },
        size: { default: 120, max: 200 },
      },
    },
  },
});

/** `text.scene-title` v2: v1 with the column of an ad (`area`). Without it, the same pixels as v1. */
export const sceneTitleEntryV2 = defineEntry({
  ...sceneTitleEntry,
  version: 2,
  description: 'Título de uma a três linhas, com a palavra-chave destacada do jeito da marca, na coluna de um post ou na de um anúncio.',
  props: {
    ...sceneTitleEntry.props,
    area: { type: 'enum', required: false, default: 'post', values: [...AREA_VALUES], label: 'Destino', description: 'post: coluna de x 70 a 880. ad: coluna de x 120 a 780, que nenhum aplicativo cobre em anúncio; use top 288 ou maior.' },
  },
});

/** `text.scene-title` v3: v2 with the color of the keyword. Without it, the same pixels as v2. */
export const sceneTitleEntryV3 = defineEntry({
  ...sceneTitleEntryV2,
  version: 3,
  props: {
    ...sceneTitleEntryV2.props,
    keywordColor: { type: 'color', required: false, label: 'Cor da palavra-chave', description: 'Da forma atrás da palavra, ou da letra na marca que só muda a cor dela. Sem valor, a da superfície.' },
    keywordTextColor: { type: 'color', required: false, label: 'Cor do texto na forma', description: 'Sem valor, a da superfície, ou branco ou preto (o que contrastar mais) quando keywordColor foi escolhida.' },
  },
});

export interface SceneTitleProps {
  text: string;
  keywordAt: number;
  cueWord?: number;
  top: number;
  size: number;
  align: ColumnAlign;
  /** From v2 on. */
  area?: TextArea;
  /** From v3 on. */
  keywordColor?: string;
  keywordTextColor?: string;
}
