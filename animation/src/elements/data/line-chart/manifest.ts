import { BOTH_SIZES, defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import { CURVE_VALUES, LOCALE_VALUES, NOTATION_VALUES, X_FORMAT_VALUES, Y_SCALE_VALUES, type CurveProp, type NumberLocale, type Notation, type XFormat, type YScale } from '../shared-props.ts';

/**
 * `data.line-chart` v1: a data series drawn left to right with linear time on
 * x, a glowing head, a Y axis that is fixed for the whole series (`yScale`
 * `fixed`, default) or rescales to the visible peak (`rescale`), the scale at
 * the top-left and year ticks under the plot (docs/index.html#animacao-catalogo, DataSound).
 * The line reaches the right edge `holdFrames` frames before the layer ends.
 * Plot defaults are the DataSound reference zones (chart 27–77% of 1920).
 */
export const lineChartEntry = defineEntry({
  id: 'data.line-chart',
  version: 1,
  name: 'Gráfico de linha (dados)',
  description:
    'Linha ou área desenhada da esquerda para a direita, tempo linear no x, ponto-cabeça brilhante, eixo Y fixo na série inteira (ou que reescala até o pico) e marcas de ano.',
  category: 'data',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 15, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: [VERTICAL_1080], alpha: true, requiresGpu: false },
  props: {
    dataRef: { type: 'dataRef', required: true, label: 'Série' },
    color: { type: 'color', required: false, default: 'accent', label: 'Cor da linha' },
    curve: { type: 'enum', required: false, default: 'series', values: [...CURVE_VALUES], label: 'Curva' },
    fill: { type: 'boolean', required: false, default: false, label: 'Área preenchida' },
    yScale: {
      type: 'enum',
      required: false,
      default: 'fixed',
      values: [...Y_SCALE_VALUES],
      label: 'Escala Y',
      description: 'fixed = uma escala para a série inteira (a linha sobe até o topo só no pico); rescale = o topo acompanha o pico visível (visual das referências).',
    },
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

/** `data.line-chart` v2: axis, grid and head in the inks of the ground, so the chart reads on every surface. On `dark` it draws the same pixels as v1. */
export const lineChartEntryV2 = defineEntry({
  ...lineChartEntry,
  version: 2,
  constraints: { ...lineChartEntry.constraints, sizes: BOTH_SIZES },
  props: { ...lineChartEntry.props, color: { type: 'color', required: false, label: 'Cor da linha', description: 'Sem valor, a cor de destaque da superfície: a da marca, ou a tinta quando o fundo já é a cor da marca.' } },
  formats: {
    horizontal: {
      durationRule: { kind: 'range', minFrames: 15, maxFrames: 36_000 },
      // The whole width; the labels of the axis end above the caption area.
      props: { plotLeft: { default: 150, max: 1920 }, plotRight: { default: 1770, max: 1920 }, plotTop: { default: 150, max: 1080 }, plotBottom: { default: 620, max: 1080 } },
    },
  },
});

/** `data.line-chart` v3: v2 whose grid may be off, for a second series over the first. With the grid, the same pixels as v2. */
export const lineChartEntryV3 = defineEntry({
  ...lineChartEntryV2,
  version: 3,
  props: { ...lineChartEntryV2.props, showGrid: { type: 'boolean', required: false, default: true, label: 'Linhas da grade', description: 'O topo, a base e as marcas do eixo. Desligue na série que fica por cima de outra: o que mover ou ampliar essa camada leva só a linha.' } },
});

export interface LineChartProps {
  dataRef: string;
  /** Always there in v1. */
  color?: string;
  curve: CurveProp;
  fill: boolean;
  yScale: YScale;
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
  /** From v3 on. */
  showGrid?: boolean;
}
