import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import { cueWordsField } from '../../shared/cue-field.ts';
import { METRIC_FORMAT_FIELDS, type MetricFormatProps } from '../metric-props.ts';

/**
 * `data.bar-reveal` v1: horizontal bars of ONE series of `data[]`, one bar per point, from zero. One bar
 * takes the accent; the others are gray.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const barRevealEntry = defineEntry({
  id: 'data.bar-reveal',
  version: 1,
  name: 'Barras que crescem',
  description: 'Barras horizontais de uma série com fonte, uma por ponto, que crescem do zero com o valor ao lado. Uma pode ter a cor de destaque.',
  category: 'data',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 30, maxFrames: 900 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    dataRef: { type: 'dataRef', required: true, label: 'Série', description: 'Um ponto por barra, na ordem em que aparecem.' },
    labels: { type: 'list', required: true, min: 2, max: 6, of: { type: 'text', maxChars: 28, maxLines: 1 }, label: 'Rótulos', description: 'Um por ponto da série.' },
    unit: { type: 'text', required: false, maxChars: 12, maxLines: 1, label: 'Unidade', description: 'Sem valor, a unidade da série.' },
    emphasis: { type: 'integer', required: false, min: 0, max: 5, label: 'Barra em destaque', description: 'Posição na lista, a partir de 0.' },
    ...METRIC_FORMAT_FIELDS,
    startAt: { type: 'integer', required: false, default: 0, min: 0, max: 800, label: 'Quadro da primeira barra' },
    cueWords: cueWordsField(6, 'barra'),
    frames: { type: 'integer', required: false, default: 24, min: 6, max: 90, label: 'Quadros de cada barra' },
    y: { type: 'integer', required: false, default: 800, min: 300, max: 1300, label: 'Centro (px)' },
  },
  formats: {
    horizontal: {
      props: { y: { default: 390, min: 300, max: 800 } },
    },
  },
});

/** `data.bar-reveal` v2: v1 with the value of a full track (`max`). Without it, the same pixels as v1. */
export const barRevealEntryV2 = defineEntry({
  ...barRevealEntry,
  version: 2,
  description: 'Barras horizontais de uma série com fonte, que crescem do zero com o valor ao lado, contra o maior valor ou contra um máximo escolhido (100 numa porcentagem).',
  props: {
    ...barRevealEntry.props,
    max: { type: 'number', required: false, min: 0.000001, max: 1_000_000_000_000, label: 'Valor da barra cheia', description: 'Sem valor, o maior da série enche a trilha. Em porcentagem, 100. Nenhum ponto pode passar dele.' },
  },
});

export interface BarRevealProps extends MetricFormatProps {
  /** From v2 on. */
  max?: number;
  dataRef: string;
  labels: string[];
  unit?: string;
  emphasis?: number;
  startAt: number;
  cueWords?: number[];
  frames: number;
  y: number;
}
