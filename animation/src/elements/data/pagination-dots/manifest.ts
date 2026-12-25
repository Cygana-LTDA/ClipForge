import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';

/**
 * `data.pagination-dots` v1: a row of dots marking the current segment
 * (`active`, 1-based). The active dot grows into a pill in its color during
 * the first 8 frames of the layer. Default y is the DataSound zone (~22%).
 */
export const paginationDotsEntry = defineEntry({
  id: 'data.pagination-dots',
  version: 1,
  name: 'Paginação em pontos',
  description: 'Pontos que marcam o segmento atual; o ativo vira uma pílula na cor do segmento.',
  category: 'data',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    count: { type: 'integer', required: true, min: 1, max: 12, label: 'Quantidade' },
    active: { type: 'integer', required: true, min: 1, max: 12, label: 'Ativo (1 = primeiro)' },
    color: { type: 'color', required: false, default: 'accent', label: 'Cor do ativo' },
    inactiveColor: { type: 'color', required: false, default: '#4A4A4A', label: 'Cor dos outros' },
    x: { type: 'integer', required: false, default: 540, min: 0, max: 1080 },
    y: { type: 'integer', required: false, default: 422, min: 0, max: 1920 },
  },
  formats: {
    horizontal: {
      durationRule: WHOLE_HORIZONTAL,
      // Between the piece and the caption area.
      props: { x: { default: 960, max: 1920 }, y: { default: 704, max: 1080 } },
    },
  },
});

export interface PaginationDotsProps {
  count: number;
  active: number;
  color: string;
  inactiveColor: string;
  x: number;
  y: number;
}
