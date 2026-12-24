import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import type { TrackValue } from '../../shared/tracks.ts';
import { PROGRESS_LIMIT, walkFields, WIDE_WALK, type WalkProps } from '../../shared/walk-fields.ts';
import { BORDER_COLOR, boxProps, colorProp, COUNTRY_CODE, FOCUS_PROP, horizontalBox, LAND_BOX_HORIZONTAL, LAND_COLOR, projectionProp, STAGE_BOX } from '../shared-props.ts';
import type { MapHighlight } from '../reveal/manifest.ts';
import { ROUTE_PROGRESS, ROUTE_SHAPES, type RouteGeometry } from './route.ts';

export const LABEL_SIDES = ['above', 'below', 'left', 'right'] as const;

/**
 * `map.route` v1: a line between places on a map, that layers may walk (docs/index.html#animacao-caminho). It draws its
 * own map, or goes over a map.reveal with the same view. The shape is asked for, never chosen by the system: the
 * shortest way on the globe says something true, an arc is a drawing.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const mapRouteEntry = defineEntry({
  id: 'map.route',
  version: 1,
  name: 'Rota no mapa',
  description: 'Linha entre 2 a 8 lugares do mapa, por latitude e longitude, que se desenha e pode levar camadas da cena.',
  category: 'map',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    stops: {
      type: 'list', required: true, min: 2, max: 8, label: 'Paradas',
      of: {
        type: 'object',
        fields: {
          lat: { type: 'number', required: true, min: -90, max: 90, label: 'Latitude (graus)', description: 'Sul é negativo.' },
          lon: { type: 'number', required: true, min: -180, max: 180, label: 'Longitude (graus)', description: 'Oeste é negativo.' },
          label: { type: 'text', required: false, minChars: 1, maxChars: 24, maxLines: 1, label: 'Nome' },
          labelSide: { type: 'enum', required: false, default: 'above', values: [...LABEL_SIDES], label: 'Lado do nome' },
        },
      },
    },
    shape: { type: 'enum', required: true, values: [...ROUTE_SHAPES], label: 'Forma da rota', description: 'great-circle é o caminho mais curto no globo, como sai no mapa; arc é uma curva desenhada, sem relação com o trajeto real.' },
    bulge: { type: 'number', required: false, default: 0.2, min: -1, max: 1, label: 'Altura do arco', description: 'Só com arc, em parte da distância. Negativo vai para baixo e 0 é reto.' },
    progress: { type: 'track', required: true, min: -PROGRESS_LIMIT, max: PROGRESS_LIMIT, label: 'Andamento' },
    progressIn: { type: 'enum', required: false, default: 'length', values: [...ROUTE_PROGRESS], label: 'Andamento contado em', description: 'length: 0 é a primeira parada e 1 a última, pelo comprimento na tela. stops: 0 é a primeira parada, 1 a segunda, 2 a terceira…' },
    ...walkFields(0),
    stopSize: { type: 'integer', required: false, default: 0, min: 0, max: 80, label: 'Marca da parada (px)', description: 'Diâmetro do ponto. 0 não desenha.' },
    stopColor: { type: 'color', required: false, default: 'fg', label: 'Cor da marca' },
    stopsShow: { type: 'enum', required: false, default: 'all', values: ['all', 'reached'], label: 'Marcas e nomes', description: 'all: sempre à vista. reached: cada um aparece quando a rota chega.' },
    labelSize: { type: 'integer', required: false, default: 44, min: 24, max: 120, label: 'Tamanho dos nomes (px)' },
    labelColor: { type: 'color', required: false, default: 'fg', label: 'Cor dos nomes' },
    land: { type: 'boolean', required: false, default: true, label: 'Desenha o mapa', description: 'false: só a rota, por cima de um map.reveal com a mesma projeção, foco e caixa.' },
    projection: projectionProp('equal-earth'),
    focus: FOCUS_PROP,
    centerLongitude: { type: 'number', required: false, min: -180, max: 180, label: 'Longitude do meio', description: 'Gira o mapa para uma rota não cruzar a borda. Sem valor, o enquadramento de sempre.' },
    highlights: {
      type: 'list', required: false, default: [], min: 0, max: 64, label: 'Países coloridos',
      of: { type: 'object', fields: { code: { ...COUNTRY_CODE, required: true, label: 'País (ISO alpha-2)' }, color: { type: 'color', required: false, default: 'accent', label: 'Cor' } } },
    },
    ...boxProps(STAGE_BOX),
    landColor: colorProp(LAND_COLOR, 'Cor da terra'),
    borderColor: colorProp(BORDER_COLOR, 'Cor das fronteiras'),
    borderWidth: { type: 'integer', required: false, default: 3, min: 3, max: 12, label: 'Espessura das fronteiras (px)' },
  },
  formats: { horizontal: { durationRule: { kind: 'range', minFrames: 1, maxFrames: 36_000 }, props: { ...WIDE_WALK, ...horizontalBox(LAND_BOX_HORIZONTAL) } } },
});

export interface MapRouteProps extends RouteGeometry, WalkProps {
  stops: { lat: number; lon: number; label?: string; labelSide: (typeof LABEL_SIDES)[number] }[];
  progress: TrackValue;
  stopSize: number;
  stopColor: string;
  stopsShow: 'all' | 'reached';
  labelSize: number;
  labelColor: string;
  land: boolean;
  highlights: MapHighlight[];
  landColor: string;
  borderColor: string;
  borderWidth: number;
}
