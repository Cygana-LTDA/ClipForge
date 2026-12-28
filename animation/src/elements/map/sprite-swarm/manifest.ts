import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import { SWARM_ORDERS, type SwarmOrder } from '../geo/swarm-orders.ts';
import { boxProps, colorProp, countryProp, horizontalBox, LAND_COLOR, projectionProp, STAGE_BOX, STAGE_BOX_HORIZONTAL, type MapBoxProps, type ProjectionKind } from '../shared-props.ts';

export const SWARM_ICONS = ['flag', 'shape', 'dot', 'square'] as const;
export type SwarmIcon = (typeof SWARM_ICONS)[number];

/**
 * `data.sprite-swarm` v1 (docs/index.html#animacao-catalogo, SpriteSwarm): `count`
 * copies of an icon filling an area — the territory of `region` (projected
 * like map.flag-fill with the same box and projection, so both line up) or
 * the whole box. Placement is a seeded hexagonal fill (geo/swarm.ts); the
 * number of visible copies grows from 0 to `count` during `fillFrames`.
 *
 * Icons: `flag` (flag of `iconCode`), `shape` (silhouette of `iconCode`),
 * `dot`, `square`. `iconCode` is required by `flag` and `shape`; the runtime
 * refuses a missing one (the manifest cannot express the condition).
 */
export const spriteSwarmEntry = defineEntry({
  id: 'data.sprite-swarm',
  version: 1,
  name: 'Enxame de ícones',
  description: 'N cópias de um ícone (bandeira, silhueta de país, ponto ou quadrado) enchendo um território ou a caixa, com posições por semente e contagem animada.',
  category: 'data',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    count: { type: 'integer', required: true, min: 1, max: 2000, label: 'Quantidade de cópias' },
    icon: { type: 'enum', required: false, default: 'flag', values: [...SWARM_ICONS], label: 'Ícone' },
    iconCode: countryProp('País do ícone (ISO alpha-2)', false, 'Obrigatório para os ícones flag e shape.'),
    region: countryProp('Território a encher (ISO alpha-2)', false, 'Ausente = a caixa inteira.'),
    projection: projectionProp('azimuthal-equal-area'),
    ...boxProps(STAGE_BOX),
    showRegion: { type: 'boolean', required: false, default: true, label: 'Desenhar o território por baixo' },
    regionColor: colorProp(LAND_COLOR, 'Cor do território'),
    color: colorProp('accent', 'Cor do ícone (shape, dot, square)'),
    order: { type: 'enum', required: false, default: 'sweep', values: [...SWARM_ORDERS], label: 'Ordem de entrada', description: 'sweep = de baixo para cima; random = ordem por semente.' },
    seed: { type: 'text', required: false, default: 'swarm', maxChars: 40, maxLines: 1, label: 'Semente' },
    jitter: { type: 'number', required: false, default: 0.12, min: 0, max: 0.5, label: 'Desalinhamento (fração do espaçamento)' },
    iconScale: { type: 'number', required: false, default: 0.82, min: 0.3, max: 1, label: 'Tamanho do ícone (fração do espaçamento)' },
    startFrame: { type: 'integer', required: false, default: 0, min: 0, max: 5400, label: 'Quadro de início' },
    fillFrames: { type: 'integer', required: false, default: 60, min: 1, max: 5400, label: 'Quadros até encher' },
  },
  formats: {
    horizontal: {
      props: horizontalBox(STAGE_BOX_HORIZONTAL),
    },
  },
});

/** `data.sprite-swarm` v2: v1 that fills the area with no hole in the middle, and whose icon may have a size of its own (`iconSize`). */
export const spriteSwarmEntryV2 = defineEntry({
  ...spriteSwarmEntry,
  version: 2,
  props: {
    ...spriteSwarmEntry.props,
    iconSize: { type: 'integer', required: false, min: 3, max: 400, label: 'Tamanho do ícone (px)', description: 'O mesmo em qualquer caixa e quantidade; vale no lugar de iconScale. Maior que o espaço entre os ícones, eles se sobrepõem.' },
  },
});

export interface SpriteSwarmProps extends MapBoxProps {
  /** From v2 on. */
  iconSize?: number;
  count: number;
  icon: SwarmIcon;
  iconCode?: string;
  region?: string;
  projection: ProjectionKind;
  showRegion: boolean;
  regionColor: string;
  color: string;
  order: SwarmOrder;
  seed: string;
  jitter: number;
  iconScale: number;
  startFrame: number;
  fillFrames: number;
}
