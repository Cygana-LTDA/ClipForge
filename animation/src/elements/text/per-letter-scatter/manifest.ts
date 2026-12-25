import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import { ALIGN_VALUES, type ColumnAlign } from '../shared/column.ts';

/**
 * `text.per-letter-scatter` v1: loose letters that come together into the sentence, in three groups
 * (Shiva Labs, "peças se separam e voltam ao lugar certo").
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const perLetterScatterEntry = defineEntry({
  id: 'text.per-letter-scatter',
  version: 1,
  name: 'Letras que se montam',
  description: 'Letras soltas, giradas e fora do lugar, que se montam na frase em três grupos, com a curva da marca.',
  category: 'text',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 24, maxFrames: 600 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    text: { type: 'text', required: true, maxChars: 40, maxLines: 4, minChars: 2, label: 'Frase' },
    startAt: { type: 'integer', required: false, default: 0, min: 0, max: 300, label: 'Quadro em que começam a se montar' },
    frames: { type: 'integer', required: false, default: 18, min: 6, max: 60, label: 'Quadros até montar' },
    spread: { type: 'integer', required: false, default: 160, min: 20, max: 240, label: 'Distância máxima (px)' },
    tilt: { type: 'integer', required: false, default: 25, min: 0, max: 45, label: 'Giro máximo (graus)' },
    y: { type: 'integer', required: false, default: 760, min: 300, max: 1300, label: 'Centro (px)' },
    size: { type: 'integer', required: false, default: 132, min: 66, max: 200, label: 'Tamanho máximo (px)' },
    align: { type: 'enum', required: false, default: 'left', values: ALIGN_VALUES, label: 'Alinhamento' },
    textColor: { type: 'color', required: false, default: 'fg', label: 'Cor do texto' },
  },
  formats: {
    horizontal: {
      props: {
        y: { default: 400, min: 120, max: 960 },
        size: { default: 150, max: 240 },
      },
    },
  },
});

export interface PerLetterScatterProps {
  text: string;
  startAt: number;
  frames: number;
  spread: number;
  tilt: number;
  y: number;
  size: number;
  align: ColumnAlign;
  textColor: string;
}
