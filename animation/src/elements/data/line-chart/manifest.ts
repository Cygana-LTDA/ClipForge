import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import { CURVE_VALUES, LOCALE_VALUES, NOTATION_VALUES, X_FORMAT_VALUES, type CurveProp, type NumberLocale, type Notation, type XFormat } from '../shared-props.ts';

/**
 * `data.line-chart` v1: a data series drawn left to right with linear time on
 * x, a glowing head, Y rescaling to the visible peak, the scale at the top-left
 * and year ticks under the plot (docs/motor-animacao.md 8.2 and 8.4).
 * The line reaches the right edge `holdFrames` frames before the layer ends.
 * Plot defaults are the DataSound reference zones (chart 27–77% of 1920).
 */
export const lineChartEntry = defineEntry({
  id: 'data.line-chart',
  version: 1,
  name: 'Gráfico de linha (dados)',
  description:
    'Linha ou área desenhada da esquerda para a direita, tempo linear no x, ponto-cabeça brilhante, eixo Y que reescala até o pico e marcas de ano.',
  category: 'data',
  durationRule: { kind: 'range', minFrames: 15, maxFrames: 5400 },
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    dataRef: { type: 'dataRef', required: true, label: 'Série' },
    color: { type: 'color', required: false, default: 'accent', label: 'Cor da linha' },
    curve: { type: 'enum', required: false, default: 'series', values: [...CURVE_VALUES], label: 'Curva' },
    fill: { type: 'boolean', required: false, default: false, label: 'Área preenchida' },
    plotLeft: { type: 'integer', required: false, default: 80, min: 0, max: 1080 },
    plotRight: { type: 'integer', required: false, default: 952, min: 0, max: 1080 },
    plotTop: { type: 'integer', required: false, default: 596, min: 0, max: 1920 },
    plotBottom: { type: 'integer', required: false, default: 1444, min: 0, max: 1920 },
    showScale: { type: 'boolean', required: false, default: true, label: 'Escala no canto' },
    showXAxis: { type: 'boolean', required: false, default: true, label: 'Marcas do eixo X' },
    xFormat: { type: 'enum', required: false, default: 'year', values: [...X_FORMAT_VALUES] },
    notation: { type: 'enum', required: false, default: 'compact', values: [...NOTATION_VALUES], label: 'Notação da escala' },
    lang: { type: 'enum', required: false, default: 'en', values: [...LOCALE_VALUES] },
    holdFrames: { type: 'integer', required: false, default: 4, min: 0, max: 60, label: 'Quadros parados no fim' },
  },
});

export interface LineChartProps {
  dataRef: string;
  color: string;
  curve: CurveProp;
  fill: boolean;
  plotLeft: number;
  plotRight: number;
  plotTop: number;
  plotBottom: number;
  showScale: boolean;
  showXAxis: boolean;
  xFormat: XFormat;
  notation: Notation;
  lang: NumberLocale;
  holdFrames: number;
}
