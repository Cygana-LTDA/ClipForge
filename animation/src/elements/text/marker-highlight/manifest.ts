import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import { ALIGN_VALUES, type ColumnAlign } from '../shared/column.ts';

/**
 * `text.marker-highlight` v1: a sentence whose [[keyword]] gets a solid band that grows behind it.
 * The sentence is whole and readable from frame 0; only the band moves.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const markerHighlightEntry = defineEntry({
  id: 'text.marker-highlight',
  version: 1,
  name: 'Marca-texto',
  description: 'Frase inteira na tela com uma faixa cheia que cresce atrás do trecho marcado com [[ ]]. Uma faixa por cena.',
  category: 'text',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 20, maxFrames: 600 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    text: { type: 'richText', required: true, maxChars: 80, maxLines: 5, maxKeywords: 1, label: 'Frase', description: 'Marque com [[ ]] o trecho que ganha a faixa.' },
    startAt: { type: 'integer', required: false, default: 12, min: 0, max: 580, label: 'Quadro em que a faixa começa' },
    cueWord: { type: 'integer', required: false, min: 0, max: 99999, label: 'Palavra da narração (índice)', description: 'A faixa começa nesta palavra da transcrição, no lugar de startAt.' },
    frames: { type: 'integer', required: false, default: 12, min: 4, max: 45, label: 'Quadros até a faixa completar' },
    y: { type: 'integer', required: false, default: 760, min: 300, max: 1300, label: 'Centro (px)' },
    size: { type: 'integer', required: false, default: 104, min: 52, max: 160, label: 'Tamanho máximo (px)' },
    align: { type: 'enum', required: false, default: 'left', values: ALIGN_VALUES, label: 'Alinhamento' },
    textColor: { type: 'color', required: false, default: 'fg', label: 'Cor do texto' },
    bandColor: { type: 'color', required: false, label: 'Cor da faixa', description: 'Sem valor, a de bloco cheio da superfície.' },
    bandTextColor: { type: 'color', required: false, label: 'Cor do texto sobre a faixa', description: 'Sem valor, a tinta de bloco cheio da superfície.' },
  },
  formats: {
    horizontal: {
      props: {
        y: { default: 400, min: 120, max: 960 },
        size: { default: 112, max: 200 },
      },
    },
  },
});

/** `text.marker-highlight` v2: v1 with the line breaks and the spaces that do not break of the text. Without any, the same pixels as v1. */
export const markerHighlightEntryV2 = defineEntry({
  ...markerHighlightEntry,
  version: 2,
  props: {
    ...markerHighlightEntry.props,
    text: { ...markerHighlightEntry.props.text, description: 'Marque com [[ ]] o trecho que ganha a faixa. Uma quebra de linha começa outra linha, e um espaço que não quebra (U+00A0) segura duas palavras juntas.' },
  },
});

export interface MarkerHighlightProps {
  text: string;
  startAt: number;
  cueWord?: number;
  frames: number;
  y: number;
  size: number;
  align: ColumnAlign;
  textColor: string;
  bandColor?: string;
  bandTextColor?: string;
}
