import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import { BORDER_COLOR, boxProps, colorProp, COUNTRY_CODE, FOCUS_PROP, horizontalBox, LAND_BOX_HORIZONTAL, LAND_COLOR, projectionProp, STAGE_BOX, type MapBoxProps, type ProjectionKind } from '../shared-props.ts';
import type { ItemSchema } from '../../../manifest/types.ts';

/** One keyframe of a territory: the countries (ISO alpha-2) that form it. Shared with maps.timeline. */
export const TERRITORY_CODES_FIELD = {
  type: 'list',
  required: true,
  min: 1,
  max: 64,
  of: { ...COUNTRY_CODE, label: 'País (ISO alpha-2)' } as ItemSchema,
  label: 'Países do território',
} as const;

/**
 * `map.territory-morph` v1 (docs/index.html#animacao-catalogo, TerritoryMorph): a
 * territory that changes per keyframe on a fixed map. Keyframes share the
 * layer duration equally (each 1.5–3 s in the references); between two
 * keyframes the countries that join fade in and the ones that leave fade out
 * during `transitionFrames`, and the outline of the whole territory (shared
 * borders merged) cross-fades. A true shape morph between arbitrary borders
 * is not done: territories are unions of today's countries of the 110m atlas,
 * so historical borders that cut through modern countries cannot be drawn
 * (that needs a GeoJSON data kind in the document contract).
 */
export const territoryMorphEntry = defineEntry({
  id: 'map.territory-morph',
  version: 1,
  name: 'Território que muda',
  description: 'Mapa fixo em que um território (união de países por código ISO) muda a cada keyframe, com fade dos países que entram e saem e contorno do conjunto.',
  category: 'map',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 30, maxFrames: 5400 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    keyframes: {
      type: 'list',
      required: true,
      min: 2,
      max: 24,
      label: 'Keyframes (em ordem)',
      of: { type: 'object', fields: { codes: TERRITORY_CODES_FIELD } },
    },
    projection: projectionProp('equal-earth'),
    focus: FOCUS_PROP,
    ...boxProps(STAGE_BOX),
    color: colorProp('accent', 'Cor do território'),
    outlineColor: colorProp('fg', 'Cor do contorno do território'),
    outlineWidth: { type: 'integer', required: false, default: 4, min: 0, max: 16, label: 'Contorno (px; 0 = sem; mínimo 3)' },
    transitionFrames: { type: 'integer', required: false, default: 12, min: 1, max: 90, label: 'Quadros da transição' },
    landColor: colorProp(LAND_COLOR, 'Cor da terra'),
    borderColor: colorProp(BORDER_COLOR, 'Cor das fronteiras'),
    borderWidth: { type: 'integer', required: false, default: 3, min: 3, max: 12, label: 'Espessura das fronteiras (px)' },
  },
  formats: {
    horizontal: {
      props: horizontalBox(LAND_BOX_HORIZONTAL),
    },
  },
});

export interface TerritoryKeyframe {
  codes: string[];
}

export interface TerritoryMorphProps extends MapBoxProps {
  keyframes: TerritoryKeyframe[];
  projection: ProjectionKind;
  focus?: string[];
  color: string;
  outlineColor: string;
  outlineWidth: number;
  transitionFrames: number;
  landColor: string;
  borderColor: string;
  borderWidth: number;
}
