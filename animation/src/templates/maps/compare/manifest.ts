import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import { countryProp, LAND_COLOR, colorProp } from '../../../elements/map/shared-props.ts';
import { LOCALE_VALUES, type NumberLocale } from '../../../elements/data/shared-props.ts';

export const COMPARE_ICONS = ['flag', 'shape'] as const;
export type CompareIcon = (typeof COMPARE_ICONS)[number];

/** Frames per comparison: 3–5 s at 30 fps (docs/index.html#animacao-catalogo, template 6). */
export const COMPARE_MIN_FRAMES = 90;
export const COMPARE_MAX_FRAMES = 150;
/** Long videos in the horizontal: the narration may stay up to 10 s on one item. */
export const COMPARE_MAX_FRAMES_HORIZONTAL = 300;

/**
 * `maps.compare` v1 — "A = B × N" (docs/index.html#animacao-catalogo, template 6):
 * header with the flag equation at ~8% of the height, the territory of A
 * (fixed equal-area projection) filled by a SpriteSwarm of B (flags or
 * silhouettes), and the source line. One scene holds 1–8 comparisons, each
 * 3–5 s (the duration is split equally); N comes from two sourced data
 * series (`aData`, `bData`, last point of each), never from a typed number.
 */
export const mapsCompareEntry = defineEntry({
  id: 'maps.compare',
  version: 1,
  name: 'Mapas — A = B × N',
  description: 'Equação de bandeiras no topo (A = B × N), território de A enchido por N cópias de B e linha de fonte; N vem de duas séries de dados com fonte.',
  category: 'maps',
  owner: 'livre',
  durationRule: { kind: 'perItem', itemsProp: 'comparisons', minFramesPerItem: COMPARE_MIN_FRAMES, maxFramesPerItem: COMPARE_MAX_FRAMES },
  constraints: { sizes: BOTH_SIZES, alpha: false, requiresGpu: false },
  props: {
    comparisons: {
      type: 'list',
      required: true,
      min: 1,
      max: 8,
      label: 'Comparações (3–5 s cada)',
      of: {
        type: 'object',
        fields: {
          a: countryProp('País A — o maior (ISO alpha-2)', true),
          b: countryProp('País B — a unidade (ISO alpha-2)', true),
          aData: { type: 'dataRef', required: true, label: 'Série de A (área, com fonte)' },
          bData: { type: 'dataRef', required: true, label: 'Série de B (área, com fonte)' },
          icon: { type: 'enum', required: false, default: 'flag', values: [...COMPARE_ICONS], label: 'Cópias de B como' },
          subtitle: { type: 'text', required: false, maxChars: 30, maxLines: 1, label: 'Linha sob a equação', description: 'Ex.: "BRASIL = PORTUGAL × 92". Sem números digitados que não venham das séries.' },
          seed: { type: 'text', required: false, default: 'compare', maxChars: 40, maxLines: 1, label: 'Semente das posições' },
        },
      },
    },
    lang: { type: 'enum', required: false, default: 'pt-BR', values: [...LOCALE_VALUES], label: 'Idioma (separadores e "Fonte")' },
    accent: colorProp('accent', 'Cor do contorno de A e do multiplicador'),
    regionColor: colorProp(LAND_COLOR, 'Cor do território de A'),
    background: colorProp('bg', 'Fundo'),
    footnote: { type: 'boolean', required: false, default: true, label: 'Linha de fonte (das séries)' },
  },
  formats: {
    horizontal: {
      durationRule: { kind: 'perItem', itemsProp: 'comparisons', minFramesPerItem: COMPARE_MIN_FRAMES, maxFramesPerItem: COMPARE_MAX_FRAMES_HORIZONTAL },
    },
  },
});

export interface MapsComparison {
  a: string;
  b: string;
  aData: string;
  bData: string;
  icon: CompareIcon;
  subtitle?: string;
  seed: string;
}

export interface MapsCompareProps {
  comparisons: MapsComparison[];
  lang: NumberLocale;
  accent: string;
  regionColor: string;
  background: string;
  footnote: boolean;
}
