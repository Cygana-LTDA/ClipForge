import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import { BORDER_COLOR, colorProp, FOCUS_PROP, LAND_COLOR, projectionProp, type ProjectionKind } from '../../../elements/map/shared-props.ts';
import { TERRITORY_CODES_FIELD } from '../../../elements/map/territory-morph/manifest.ts';

/** Frames per keyframe: 1.5–3 s at 30 fps (docs/index.html#animacao-catalogo, template 6). */
export const TIMELINE_MIN_FRAMES = 45;
export const TIMELINE_MAX_FRAMES = 90;
/** Long videos in the horizontal: the narration may stay up to 10 s on one item. */
export const TIMELINE_MAX_FRAMES_HORIZONTAL = 300;

/**
 * `maps.timeline` v1 — territory timeline (docs/index.html#animacao-catalogo,
 * template 6): a big bold italic year in the upper third, a map whose territory
 * changes every 1.5–3 s (map.territory-morph: unions of today's countries,
 * cross-fade between keyframes) and the source line, which is required: the
 * keyframes are facts and must cite where they come from.
 */
export const mapsTimelineEntry = defineEntry({
  id: 'maps.timeline',
  version: 1,
  name: 'Mapas — linha do tempo de território',
  description: 'Ano grande em itálico no terço superior e território (união de países ISO) que muda a cada 1,5–3 s num mapa fixo, com linha de fonte obrigatória.',
  category: 'maps',
  owner: 'livre',
  durationRule: { kind: 'perItem', itemsProp: 'keyframes', minFramesPerItem: TIMELINE_MIN_FRAMES, maxFramesPerItem: TIMELINE_MAX_FRAMES },
  constraints: { sizes: BOTH_SIZES, alpha: false, requiresGpu: false },
  props: {
    keyframes: {
      type: 'list',
      required: true,
      min: 2,
      max: 24,
      label: 'Keyframes (em ordem de tempo)',
      of: {
        type: 'object',
        fields: {
          year: { type: 'integer', required: true, min: -9999, max: 9999, label: 'Ano' },
          label: { type: 'text', required: false, maxChars: 28, maxLines: 1, label: 'Legenda do ano' },
          codes: TERRITORY_CODES_FIELD,
        },
      },
    },
    source: { type: 'text', required: true, minChars: 8, maxChars: 140, maxLines: 2, label: 'Fonte (obrigatória)' },
    projection: projectionProp('azimuthal-equal-area'),
    focus: FOCUS_PROP,
    color: colorProp('accent', 'Cor do território'),
    outlineColor: colorProp('fg', 'Cor do contorno'),
    labelColor: colorProp('fg', 'Cor da legenda do ano (contraste mínimo 4,5:1 sobre o fundo)'),
    landColor: colorProp(LAND_COLOR, 'Cor da terra'),
    borderColor: colorProp(BORDER_COLOR, 'Cor das fronteiras'),
    transitionFrames: { type: 'integer', required: false, default: 12, min: 1, max: 45, label: 'Quadros da transição' },
    background: colorProp('bg', 'Fundo'),
  },
  formats: {
    horizontal: {
      durationRule: { kind: 'perItem', itemsProp: 'keyframes', minFramesPerItem: TIMELINE_MIN_FRAMES, maxFramesPerItem: TIMELINE_MAX_FRAMES_HORIZONTAL },
    },
  },
});

export interface TimelineKeyframe {
  year: number;
  label?: string;
  codes: string[];
}

export interface MapsTimelineProps {
  keyframes: TimelineKeyframe[];
  source: string;
  projection: ProjectionKind;
  focus?: string[];
  color: string;
  outlineColor: string;
  labelColor: string;
  landColor: string;
  borderColor: string;
  transitionFrames: number;
  background: string;
}
