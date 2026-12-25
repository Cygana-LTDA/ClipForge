import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import { METRIC_FORMAT_FIELDS, POINT_FIELD, type MetricFormatProps } from '../metric-props.ts';

/**
 * `data.counter-metric` v1: one value of a series of `data[]` that counts from zero and stops on the exact
 * number, on the same frame in which its line arrives, with the unit smaller and a label.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const counterMetricEntry = defineEntry({
  id: 'data.counter-metric',
  version: 1,
  name: 'Contador com unidade',
  description: 'Valor de uma série com fonte que conta e para no número exato junto com a linha embaixo dele, com unidade menor e rótulo.',
  category: 'data',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 20, maxFrames: 900 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    dataRef: { type: 'dataRef', required: true, label: 'Série' },
    point: POINT_FIELD,
    label: { type: 'text', required: true, maxChars: 36, maxLines: 2, label: 'Rótulo' },
    unit: { type: 'text', required: false, maxChars: 12, maxLines: 1, label: 'Unidade', description: 'Sem valor, a unidade da série.' },
    ...METRIC_FORMAT_FIELDS,
    startAt: { type: 'integer', required: false, default: 0, min: 0, max: 880, label: 'Quadro em que começa a contar' },
    cueWord: { type: 'integer', required: false, min: 0, max: 99999, label: 'Palavra da narração (índice)', description: 'Começa nesta palavra da transcrição, no lugar de startAt.' },
    frames: { type: 'integer', required: false, default: 24, min: 6, max: 120, label: 'Quadros contando' },
    line: { type: 'boolean', required: false, default: true, label: 'Linha que chega com o número' },
    y: { type: 'integer', required: false, default: 800, min: 300, max: 1300, label: 'Centro do número (px)' },
    size: { type: 'integer', required: false, default: 200, min: 80, max: 280, label: 'Tamanho máximo (px)' },
    color: { type: 'color', required: false, label: 'Cor do número', description: 'Sem valor, a cor de texto da superfície.' },
  },
  formats: {
    horizontal: {
      props: { y: { default: 300, min: 200, max: 880 }, size: { default: 320, max: 420 } },
    },
  },
});

export interface CounterMetricProps extends MetricFormatProps {
  dataRef: string;
  point?: number;
  label: string;
  unit?: string;
  startAt: number;
  cueWord?: number;
  frames: number;
  line: boolean;
  y: number;
  size: number;
  color?: string;
}
