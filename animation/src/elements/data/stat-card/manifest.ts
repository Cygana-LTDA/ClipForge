import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import { cueWordsField } from '../../shared/cue-field.ts';
import { METRIC_FORMAT_FIELDS, POINT_FIELD, type MetricFormatProps } from '../metric-props.ts';

/**
 * `data.stat-card` v1: one to three equal cards, each with a value of a series of `data[]` and a label,
 * entering with the brand's gesture and stagger.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const statCardEntry = defineEntry({
  id: 'data.stat-card',
  version: 1,
  name: 'Cards de número',
  description: 'De um a três cards iguais, cada um com um número de uma série com fonte e um rótulo. Entram com o gesto da marca.',
  category: 'data',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 30, maxFrames: 900 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    items: {
      type: 'list',
      required: true,
      min: 1,
      max: 3,
      label: 'Cards',
      of: {
        type: 'object',
        fields: {
          dataRef: { type: 'dataRef', required: true, label: 'Série' },
          point: POINT_FIELD,
          label: { type: 'text', required: true, maxChars: 36, maxLines: 2, label: 'Rótulo' },
          unit: { type: 'text', required: false, maxChars: 12, maxLines: 1, label: 'Unidade', description: 'Sem valor, a unidade da série.' },
        },
      },
    },
    cueWords: cueWordsField(3, 'card'),
    emphasis: { type: 'integer', required: false, min: 0, max: 2, label: 'Card em destaque', description: 'Posição na lista, a partir de 0: fica cheio na cor da marca.' },
    ...METRIC_FORMAT_FIELDS,
    countFrames: { type: 'integer', required: false, default: 12, min: 0, max: 60, label: 'Quadros contando', description: '0 mostra o número pronto.' },
    y: { type: 'integer', required: false, default: 800, min: 300, max: 1300, label: 'Centro (px)' },
    exit: { type: 'boolean', required: false, default: false, label: 'Sai com o gesto no fim da camada' },
  },
  formats: {
    horizontal: {
      props: { y: { default: 390, min: 260, max: 820 } },
    },
  },
});

export interface StatCardProps extends MetricFormatProps {
  items: { dataRef: string; point?: number; label: string; unit?: string }[];
  cueWords?: number[];
  emphasis?: number;
  countFrames: number;
  y: number;
  exit: boolean;
}
