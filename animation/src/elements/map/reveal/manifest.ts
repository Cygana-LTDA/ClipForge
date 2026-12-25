import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import { BORDER_COLOR, boxProps, colorProp, COUNTRY_CODE, FOCUS_PROP, horizontalBox, LAND_BOX_HORIZONTAL, LAND_COLOR, projectionProp, STAGE_BOX, type MapBoxProps, type ProjectionKind } from '../shared-props.ts';

export const REVEAL_MODES = ['fill', 'draw'] as const;
export type RevealMode = (typeof REVEAL_MODES)[number];

/**
 * `map.reveal` v1 (docs/index.html#animacao-catalogo, MapReveal): world or region
 * map (Natural Earth 110m) with a projection fixed for the whole layer, and
 * highlighted countries by ISO alpha-2 that come in one after the other:
 * `fill` fades the color in, `draw` strokes the outline (stroke-dashoffset)
 * and then fills it.
 */
export const mapRevealEntry = defineEntry({
  id: 'map.reveal',
  version: 1,
  name: 'Mapa com regiões destacadas',
  description: 'Mapa-múndi ou regional (projeção fixa) com países destacados por código ISO que se preenchem ou têm o contorno desenhado em sequência.',
  category: 'map',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 15, maxFrames: 5400 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    projection: projectionProp('equal-earth'),
    focus: FOCUS_PROP,
    highlights: {
      type: 'list',
      required: true,
      min: 1,
      max: 64,
      label: 'Países destacados',
      of: {
        type: 'object',
        fields: {
          code: { ...COUNTRY_CODE, required: true, label: 'País (ISO alpha-2)' },
          color: { type: 'color', required: false, default: 'accent', label: 'Cor' },
        },
      },
    },
    mode: { type: 'enum', required: false, default: 'fill', values: [...REVEAL_MODES], label: 'Entrada', description: 'fill = cor aparece; draw = contorno desenhado e depois preenchido.' },
    startFrame: { type: 'integer', required: false, default: 6, min: 0, max: 5400, label: 'Quadro do primeiro destaque' },
    revealFrames: { type: 'integer', required: false, default: 18, min: 1, max: 300, label: 'Quadros de cada entrada' },
    stagger: { type: 'integer', required: false, default: 8, min: 0, max: 300, label: 'Quadros entre destaques' },
    ...boxProps(STAGE_BOX),
    landColor: colorProp(LAND_COLOR, 'Cor da terra'),
    borderColor: colorProp(BORDER_COLOR, 'Cor das fronteiras'),
    borderWidth: { type: 'integer', required: false, default: 3, min: 3, max: 12, label: 'Espessura das fronteiras (px)' },
  },
  formats: {
    horizontal: {
      // A map can be the ground of a whole piece.
      durationRule: { kind: 'range', minFrames: 15, maxFrames: 36_000 },
      props: horizontalBox(LAND_BOX_HORIZONTAL),
    },
  },
});

/** `map.reveal` v2: v1 with the longitude in the middle of the map, as in map.route. Without it, the same pixels as v1. */
export const mapRevealEntryV2 = defineEntry({
  ...mapRevealEntry,
  version: 2,
  props: {
    ...mapRevealEntry.props,
    centerLongitude: { type: 'number', required: false, min: -180, max: 180, label: 'Longitude do meio', description: 'Gira o mapa, para mostrar o Pacífico inteiro ou ficar por baixo de uma rota que passa por ele. Sem valor, o enquadramento de sempre.' },
  },
});

export interface MapHighlight {
  code: string;
  color: string;
}

export interface MapRevealProps extends MapBoxProps {
  projection: ProjectionKind;
  focus?: string[];
  highlights: MapHighlight[];
  mode: RevealMode;
  startFrame: number;
  revealFrames: number;
  stagger: number;
  landColor: string;
  borderColor: string;
  borderWidth: number;
  /** From v2 on. */
  centerLongitude?: number;
}
