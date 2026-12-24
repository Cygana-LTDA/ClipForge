import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';
import { layerRefField } from '../../shared/layer-ref.ts';
import type { TrackValue } from '../../shared/tracks.ts';

/** Two frames of slack each way, in any format: the layer can wait outside the screen and come in. */
const TRAVEL = 3840;

/**
 * `motion.move` v1: another layer changes place, size, angle and opacity over time, each one with its own points and
 * curves (docs/index.html#animacao-documento, «Valor animado»). A ground cannot be the content (validate/layer-hosting.ts).
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const moveEntry = defineEntry({
  id: 'motion.move',
  version: 1,
  name: 'Mover camada',
  description: 'Outra camada da cena anda, cresce, gira ou muda de transparência, com pontos no tempo e uma curva em cada trecho. O que ela já faz sozinha continua acontecendo.',
  category: 'motion',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    content: layerRefField('Camada que se move'),
    x: { type: 'track', required: false, default: { value: 0 }, min: -TRAVEL, max: TRAVEL, label: 'Deslocamento x (px)', description: 'Contado do lugar da camada: 0 é onde ela está, positivo vai para a direita.' },
    y: { type: 'track', required: false, default: { value: 0 }, min: -TRAVEL, max: TRAVEL, label: 'Deslocamento y (px)', description: 'Contado do lugar da camada: 0 é onde ela está, positivo vai para baixo.' },
    scale: { type: 'track', required: false, default: { value: 1 }, min: 0.05, max: 4, label: 'Escala', description: '1 é o tamanho da camada, igual na largura e na altura.' },
    rotation: { type: 'track', required: false, default: { value: 0 }, min: -3600, max: 3600, label: 'Giro (graus)', description: 'Positivo gira no sentido do relógio.' },
    opacity: { type: 'track', required: false, default: { value: 1 }, min: 0, max: 1, label: 'Opacidade', description: '1 é opaca e 0 some. Vale para o desenho inteiro da camada, como uma coisa só.' },
    pivotX: { type: 'integer', required: false, min: 0, max: 1920, label: 'Ponto de giro x (px)', description: 'De onde a camada cresce e gira. Sem valor, o meio da tela.' },
    pivotY: { type: 'integer', required: false, min: 0, max: 1920, label: 'Ponto de giro y (px)', description: 'De onde a camada cresce e gira. Sem valor, o meio da tela.' },
  },
  formats: { horizontal: { durationRule: WHOLE_HORIZONTAL, props: { pivotY: { max: 1080 } } } },
});

/**
 * `motion.move` v2: an icon that bounces can also squash on each beat. Without `squash` it is v1. What may be squashed is in
 * validate/layer-hosting.ts: never letters, never a drawing with parts.
 */
export const moveEntryV2 = defineEntry({
  ...moveEntry,
  version: 2,
  props: {
    ...moveEntry.props,
    squash: {
      type: 'number', required: false, default: 0, min: 0, max: 0.3, label: 'Amassar no quique',
      description: 'Quanto o ícone achata em cada batida de um quique em y: 0,1 é discreto, 0,15 é o comum. A última batida nunca amassa. Só vale para ícone, com pivotY na base dele.',
    },
  },
});

export interface MoveProps {
  content: string;
  x: TrackValue;
  y: TrackValue;
  scale: TrackValue;
  rotation: TrackValue;
  opacity: TrackValue;
  pivotX?: number;
  pivotY?: number;
  /** Never there in v1. */
  squash?: number;
}
