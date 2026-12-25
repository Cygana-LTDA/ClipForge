/**
 * Prop vocabulary shared by the map elements and templates (no JSX: imported
 * by manifest files). Values are part of each entry's v1 contract.
 *
 * Countries are ISO 3166-1 alpha-2 codes ("BR", "PT") in a two-letter `text`
 * prop: the manifest has no country type and an enum stops at 64 values, so
 * the validators only check the length; the runtime refuses an unknown code
 * (runtime.render_failed), see geo/atlas.ts.
 */

import type { PropSchema } from '../../manifest/types.ts';

/**
 * - `equal-earth` (default for world and region maps): equal-area, so a
 *   highlighted region is drawn with its true relative size;
 * - `natural-earth`: compromise look of the reference world maps;
 * - `mercator`: the familiar web map (areas grow toward the poles: avoid it for
 *   size comparisons);
 * - `azimuthal-equal-area`: centered on the focus, equal-area; the default of
 *   single-country shapes (flag fill, sprite swarm, scale compare).
 */
export const PROJECTIONS = ['equal-earth', 'natural-earth', 'mercator', 'azimuthal-equal-area'] as const;
export type ProjectionKind = (typeof PROJECTIONS)[number];

export interface Box {
  left: number;
  top: number;
  right: number;
  bottom: number;
}

export const COUNTRY_CODE = { type: 'text', minChars: 2, maxChars: 2, maxLines: 1 } as const;

export function countryProp(label: string, required: boolean, description?: string): PropSchema {
  return { ...COUNTRY_CODE, required, label, ...(description ? { description } : {}) };
}

export function projectionProp(defaultValue: ProjectionKind): PropSchema {
  return {
    type: 'enum',
    required: false,
    default: defaultValue,
    values: [...PROJECTIONS],
    label: 'Projeção',
    description: 'Fixa durante o elemento. equal-earth e azimuthal-equal-area preservam área (use-as para comparar tamanhos); mercator infla os polos.',
  };
}

export const FOCUS_PROP: PropSchema = {
  type: 'list',
  required: false,
  min: 0,
  max: 64,
  of: { ...COUNTRY_CODE, label: 'País (ISO alpha-2)' },
  label: 'Enquadrar países',
  description: 'O mapa se ajusta ao território principal destes países; vazio ou ausente = mundo inteiro.',
};

/** Pixel box of a map in the vertical (1080 × 1920), defaults = the 25–72% stage. The horizontal has its own, in `horizontalBox`. */
export function boxProps(defaults: Box): Record<'left' | 'top' | 'right' | 'bottom', PropSchema> {
  return {
    left: { type: 'integer', required: false, default: defaults.left, min: 0, max: 1080, label: 'Caixa: esquerda' },
    top: { type: 'integer', required: false, default: defaults.top, min: 0, max: 1920, label: 'Caixa: topo' },
    right: { type: 'integer', required: false, default: defaults.right, min: 0, max: 1080, label: 'Caixa: direita' },
    bottom: { type: 'integer', required: false, default: defaults.bottom, min: 0, max: 1920, label: 'Caixa: base' },
  };
}

export const STAGE_BOX: Box = { left: 60, top: 480, right: 1020, bottom: 1380 };

/** Horizontal: a shape alone (flag, swarm, comparison) takes the text area above the caption band (y 728). */
export const STAGE_BOX_HORIZONTAL: Box = { left: 96, top: 56, right: 1824, bottom: 704 };
/** Horizontal: a map with land around runs to the edges of the screen and fades out just above the caption band. */
export const LAND_BOX_HORIZONTAL: Box = { left: 0, top: 0, right: 1920, bottom: 728 };

/** `formats.horizontal.props` of an entry with `boxProps`. */
export function horizontalBox(defaults: Box): Record<'left' | 'top' | 'right' | 'bottom', { default: number; max: number }> {
  return {
    left: { default: defaults.left, max: 1920 },
    top: { default: defaults.top, max: 1080 },
    right: { default: defaults.right, max: 1920 },
    bottom: { default: defaults.bottom, max: 1080 },
  };
}

/** Feather of the map bands (px) and the fit padding that keeps the focus clear of it. */
export const MAP_FEATHER = 56;

/**
 * Land and border colors on the black stage. Borders are at least 3 px: the
 * layout lint blocks thinner SVG strokes (docs/index.html#animacao-lint).
 */
export const LAND_COLOR = '#2E2E2E';
export const BORDER_COLOR = '#000000';
export const MIN_STROKE = 3;

export function colorProp(defaultValue: string, label: string): PropSchema {
  return { type: 'color', required: false, default: defaultValue, label };
}

export interface MapBoxProps {
  left: number;
  top: number;
  right: number;
  bottom: number;
}

export function boxOf(props: MapBoxProps): Box {
  return { left: props.left, top: props.top, right: props.right, bottom: props.bottom };
}
