import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import { WIDE_ENDS } from '../fields.ts';

/**
 * `diagram.arrow` v1: a chunky straight arrow (red by default) that draws
 * itself from the tail (x1, y1) to the head (x2, y2) and pops the arrowhead
 * on arrival; the "red arrows" of the curiosity references. A curved arrow
 * belongs to the dev-board diagrams (`diagram.curved-arrow`); this one is the
 * straight annotation arrow and does not replace it.
 */
export const arrowEntry = defineEntry({
  id: 'diagram.arrow',
  version: 1,
  name: 'Seta reta',
  description: 'Seta reta grossa (vermelha por padrão) que se desenha da cauda até a ponta, para apontar algo na imagem.',
  category: 'diagram',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    x1: { type: 'integer', required: true, min: 0, max: 1080, label: 'Cauda x' },
    y1: { type: 'integer', required: true, min: 0, max: 1920, label: 'Cauda y' },
    x2: { type: 'integer', required: true, min: 0, max: 1080, label: 'Ponta x' },
    y2: { type: 'integer', required: true, min: 0, max: 1920, label: 'Ponta y' },
    color: { type: 'color', required: false, default: '#FF2E2E', label: 'Cor' },
    thickness: { type: 'integer', required: false, default: 16, min: 3, max: 48, label: 'Espessura (px)' },
    drawFrames: { type: 'integer', required: false, default: 10, min: 0, max: 60, label: 'Quadros para desenhar' },
  },
  formats: { horizontal: { props: WIDE_ENDS } },
});

export interface ArrowProps {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  color: string;
  thickness: number;
  drawFrames: number;
}
