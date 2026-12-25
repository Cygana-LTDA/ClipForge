import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import type { PropSchema } from '../../../manifest/types.ts';
import { drawFramesField, POINT_ITEM, strokeWidthField, WIDE_POINTS } from '../fields.ts';

/**
 * `diagram.pen-cursor` v1 (PenCursor): a pencil whose tip follows the head of
 * a line being drawn along `points`, optionally drawing the line itself
 * (`trail`), and fading out after a short hold. To pair it with another
 * drawing element, give it the same points and `drawFrames`; inside the "Lousa
 * dev" template the pencil follows whatever step is drawing, with no props.
 */
export const penCursorEntry = defineEntry({
  id: 'diagram.pen-cursor',
  version: 1,
  name: 'Lápis',
  description: 'Lápis cuja ponta segue a ponta do traço que está sendo desenhado ao longo dos pontos; pode desenhar o traço e some depois.',
  category: 'diagram',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    points: { type: 'list', required: true, min: 2, max: 12, of: POINT_ITEM, label: 'Pontos do traço', description: 'O mesmo caminho do elemento de traço que o lápis acompanha.' },
    drawFrames: drawFramesField(30),
    size: { type: 'integer', required: false, default: 120, min: 60, max: 300, label: 'Comprimento do lápis (px)' },
    angle: { type: 'integer', required: false, default: -58, min: -170, max: -10, label: 'Inclinação (graus)', description: 'Direção da ponta para a borracha; -58 aponta para cima e para a direita.' },
    holdFrames: { type: 'integer', required: false, default: 10, min: 0, max: 300, label: 'Quadros parado depois do traço' },
    fadeFrames: { type: 'integer', required: false, default: 8, min: 0, max: 60, label: 'Quadros para sumir' },
    trail: { type: 'boolean', required: false, default: false, label: 'Desenhar também o traço' },
    color: { type: 'color', required: false, default: 'fg', label: 'Cor do traço (com trail)' },
    strokeWidth: strokeWidthField(5),
  } satisfies Record<string, PropSchema>,
  formats: { horizontal: { props: { points: WIDE_POINTS } } },
});

export interface PenCursorProps {
  points: { x: number; y: number }[];
  drawFrames: number;
  size: number;
  angle: number;
  holdFrames: number;
  fadeFrames: number;
  trail: boolean;
  color: string;
  strokeWidth: number;
}
