/**
 * Prop schemas shared by `data-sound.metric` and `data-sound.sequence` (no
 * JSX: imported by manifests). A metric's fields are the same in both, so a
 * per-scene document and a one-scene sequence describe a metric the same way
 * and draw the same frames.
 */

import type { PropSchema } from '../../manifest/types.ts';
import { ICON_NAMES, ICON_NAMES_V2, type AnyIconName } from '../../elements/data/ghost-icon/icons.ts';
import {
  CURVE_VALUES,
  DECIMALS_VALUES,
  LOCALE_VALUES,
  NOTATION_VALUES,
  X_FORMAT_VALUES,
  Y_SCALE_VALUES,
  type CurveProp,
  type DecimalsProp,
  type NumberLocale,
  type Notation,
  type XFormat,
  type YScale,
} from '../../elements/data/shared-props.ts';
import type { SurfaceName } from '../../brand/types.ts';
import { GROUND_SURFACES } from '../../elements/texture/brand-ground/manifest.ts';
import type { DataSoundLayoutName } from './layout.ts';

/** Fields of one metric. */
export const METRIC_FIELDS = {
  dataRef: { type: 'dataRef', required: true, label: 'Série', description: 'id de uma série de data[] (com source).' },
  title: {
    type: 'text',
    required: false,
    maxChars: 48,
    maxLines: 2,
    label: 'Título da métrica',
    description: 'Mostrado em caixa alta na cor da métrica. Sem título, usa o label da série.',
  },
  color: { type: 'color', required: false, default: 'accent', label: 'Cor', description: 'Cor saturada da métrica (tokens data.* da marca).' },
  icon: { type: 'enum', required: false, default: 'none', values: ['none', ...ICON_NAMES], label: 'Ícone fantasma' },
  ghostTint: { type: 'enum', required: false, default: 'metric', values: ['metric', 'gray'], label: 'Cor do ícone' },
  curve: { type: 'enum', required: false, default: 'series', values: [...CURVE_VALUES], label: 'Curva' },
  fill: { type: 'boolean', required: false, default: false, label: 'Área preenchida' },
  unit: { type: 'text', required: false, maxChars: 16, maxLines: 1, label: 'Unidade do valor', description: '"km²", "YEARS", "%"; sem unidade quando ausente.' },
  prefix: { type: 'text', required: false, maxChars: 4, maxLines: 1, label: 'Prefixo do valor', description: '"$", "R$".' },
  notation: { type: 'enum', required: false, default: 'compact', values: [...NOTATION_VALUES], label: 'Notação' },
  decimals: { type: 'enum', required: false, default: 'auto', values: [...DECIMALS_VALUES], label: 'Casas decimais' },
} satisfies Record<string, PropSchema>;

/** Props that stay the same for the whole video. */
export const SHARED_FIELDS = {
  pillText: { type: 'text', required: false, default: 'If History Had Sound', maxChars: 32, maxLines: 1, label: 'Texto da pílula' },
  pillIcon: { type: 'enum', required: false, default: 'sound', values: ['sound', 'none'], label: 'Ícone de som na pílula' },
  xFormat: { type: 'enum', required: false, default: 'year', values: [...X_FORMAT_VALUES], label: 'Formato do eixo X' },
  yScale: {
    type: 'enum',
    required: false,
    default: 'fixed',
    values: [...Y_SCALE_VALUES],
    label: 'Escala Y',
    description: 'fixed = uma escala por métrica (a linha começa na altura real e chega ao topo só no pico); rescale = o topo acompanha o pico visível (visual das referências).',
  },
  lang: { type: 'enum', required: false, default: 'en', values: [...LOCALE_VALUES], label: 'Idioma dos números e da fonte' },
  showSource: { type: 'boolean', required: false, default: true, label: 'Mostrar fonte' },
  grain: { type: 'boolean', required: false, default: true, label: 'Grão' },
  layout: {
    type: 'enum',
    required: false,
    default: 'reference',
    values: ['reference', 'safe'],
    label: 'Zonas',
    description: 'reference = medidas do 8.4 (valor e fonte abaixo da margem mínima); safe = tudo acima de y 1580.',
  },
} satisfies Record<string, PropSchema>;

/**
 * Shared props of the v2 templates (user decision of 15/12/2026): the default
 * layout is `safe` (every text above y 1580, the blocking safe area), with
 * `reference` (the 8.4 measurements of the viral references, value and source
 * under the platform UI) still available. Only the default changes; v1 keeps
 * `reference` as default so saved revisions render exactly as before.
 */
export const SHARED_FIELDS_V2 = {
  ...SHARED_FIELDS,
  layout: {
    ...SHARED_FIELDS.layout,
    default: 'safe',
    description: 'safe (padrão) = todo texto acima de y 1580; reference = medidas do 8.4 (valor e fonte abaixo da margem mínima, bloqueia a entrega).',
  },
} satisfies Record<string, PropSchema>;

/** Fields of one metric from v3 on: without a color, the accent that shows on the ground. */
export const METRIC_FIELDS_V3 = {
  ...METRIC_FIELDS,
  color: { type: 'color', required: false, label: 'Cor', description: 'Cor saturada da métrica (tokens data.* da marca, feitos para fundo escuro). Sem valor, a cor de destaque da superfície: a da marca, ou a tinta quando o fundo já é a cor da marca.' },
} satisfies Record<string, PropSchema>;

/** v4: with the icons added after the first list. */
export const METRIC_FIELDS_V4 = {
  ...METRIC_FIELDS_V3,
  icon: { ...METRIC_FIELDS_V3.icon, values: ['none', ...ICON_NAMES_V2] },
} satisfies Record<string, PropSchema>;

/** v3: the ground of the brand under the whole metric. `dark` keeps the black of v2. */
export const SHARED_FIELDS_V3 = {
  ...SHARED_FIELDS_V2,
  surface: { type: 'enum', required: false, default: 'dark', values: [...GROUND_SURFACES], brandSurface: true, label: 'Superfície', description: 'Fundo do kit da marca; número, eixo, pílula e fonte usam a tinta dele. `dark` é o preto de sempre.' },
} satisfies Record<string, PropSchema>;

/** What the horizontal of both templates changes: there the two sets of zones are about the caption, not about the buttons of a network. */
export const HORIZONTAL_SHARED = {
  layout: { description: 'safe (padrão) = o gráfico termina acima da faixa da legenda; reference = sem legenda, o gráfico desce até a fonte.' },
};
/** The title takes the column beside the chart. */
export const HORIZONTAL_TITLE = { maxLines: 3 };

export interface MetricProps {
  dataRef: string;
  title?: string;
  /** Always there before v3. */
  color?: string;
  icon: AnyIconName | 'none';
  ghostTint: 'metric' | 'gray';
  curve: CurveProp;
  fill: boolean;
  unit?: string;
  prefix?: string;
  notation: Notation;
  decimals: DecimalsProp;
}

export interface SharedProps {
  pillText: string;
  pillIcon: 'sound' | 'none';
  xFormat: XFormat;
  yScale: YScale;
  lang: NumberLocale;
  showSource: boolean;
  grain: boolean;
  layout: DataSoundLayoutName;
  /** From v3 on. */
  surface?: SurfaceName;
}

/** Frames per metric: 2–6 s (8.4: ~3.3–4 s each, from 2 to 6 s). */
export const MIN_FRAMES_PER_METRIC = 60;
export const MAX_FRAMES_PER_METRIC = 180;
