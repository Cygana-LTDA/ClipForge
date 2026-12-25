import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';
import type { TrackValue } from '../../shared/tracks.ts';

const REACH = 3840;
/** Nearer than this the tip looks stuck to what it points at. */
export const MIN_GAP = 12;

/**
 * `diagram.follow-arrow` v1: an arrow that points at a place that moves (docs/index.html#animacao-vinculo). The place is two
 * animated values, usually linked to another layer. The arrow comes and goes along its own direction with `away`, which only
 * takes it farther: the gap is never crossed. It is there from the first frame; what draws itself is `diagram.arrow`.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const followArrowEntry = defineEntry({
  id: 'diagram.follow-arrow',
  version: 1,
  name: 'Seta que segue',
  description: 'Seta reta grossa que aponta um lugar que se move, como outra camada da cena, e pode ir e voltar para chamar a atenção.',
  category: 'diagram',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    x: { type: 'track', required: true, min: -REACH, max: REACH, label: 'Lugar apontado x (px)', description: 'Para seguir outra camada, um vínculo other.x com o ponto dela.' },
    y: { type: 'track', required: true, min: -REACH, max: REACH, label: 'Lugar apontado y (px)', description: 'Para seguir outra camada, um vínculo other.y com o ponto dela.' },
    side: { type: 'track', required: false, default: { value: 90 }, min: -3600, max: 3600, label: 'De que lado fica (graus)', description: '0 é à direita do lugar, 90 embaixo, 180 à esquerda e -90 em cima.' },
    gap: { type: 'integer', required: false, default: MIN_GAP, min: MIN_GAP, max: 400, label: 'Folga (px)', description: 'Entre a ponta e o lugar apontado.' },
    away: { type: 'track', required: false, default: { value: 0 }, min: 0, max: 400, label: 'Quanto se afasta (px)', description: 'Soma na folga. Com pontos e repeat, a seta vai e volta.' },
    length: { type: 'integer', required: false, default: 200, min: 40, max: 1200, label: 'Comprimento (px)' },
    thickness: { type: 'integer', required: false, default: 16, min: 3, max: 48, label: 'Espessura (px)' },
    color: { type: 'color', required: false, default: 'accent', label: 'Cor' },
  },
  formats: { horizontal: { durationRule: WHOLE_HORIZONTAL } },
});

export interface FollowArrowProps {
  x: TrackValue;
  y: TrackValue;
  side: TrackValue;
  gap: number;
  away: TrackValue;
  length: number;
  thickness: number;
  color: string;
}
