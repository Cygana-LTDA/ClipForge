import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import type { PropSchema } from '../../../manifest/types.ts';
import { drawFramesField, seedField, strokeWidthField } from '../fields.ts';
import { ANNOTATION_KINDS, type AnnotationKind } from './geometry.ts';

/** Style of a hand-drawn annotation (no kind, no target), shared with the "Lousa dev" template (step kinds circle, underline, scribble). */
export const HAND_ANNOTATION_STYLE_FIELDS = {
  padding: { type: 'integer', required: false, default: 14, min: 0, max: 80, label: 'Folga em volta do alvo' },
  color: { type: 'color', required: false, default: '#FF8A1F', label: 'Cor' },
  strokeWidth: strokeWidthField(6),
  seed: seedField,
  drawFrames: drawFramesField(22),
} satisfies Record<string, PropSchema>;

/**
 * `diagram.hand-annotation` v1 (HandDrawnAnnotation): a circle, an underline
 * or a scribble drawn by hand around a target box, with imperfections that
 * come from `random(seed)` (the same on every frame and every render).
 */
export const handAnnotationEntry = defineEntry({
  id: 'diagram.hand-annotation',
  version: 1,
  name: 'Anotação à mão',
  description: 'Círculo, sublinhado ou rabisco desenhado à mão em volta de uma caixa-alvo.',
  category: 'diagram',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    kind: { type: 'enum', required: true, values: [...ANNOTATION_KINDS], label: 'Tipo', description: 'circle contorna, underline sublinha duas vezes, scribble rabisca por cima.' },
    x: { type: 'integer', required: true, min: 0, max: 1080, label: 'Alvo: esquerda (x)' },
    y: { type: 'integer', required: true, min: 0, max: 1920, label: 'Alvo: topo (y)' },
    width: { type: 'integer', required: true, min: 20, max: 1080, label: 'Alvo: largura' },
    height: { type: 'integer', required: true, min: 20, max: 1920, label: 'Alvo: altura' },
    ...HAND_ANNOTATION_STYLE_FIELDS,
  },
  formats: { horizontal: { props: { x: { max: 1920 }, y: { max: 1080 }, width: { max: 1920 }, height: { max: 1080 } } } },
});

export interface AnnotationStyleProps {
  padding: number;
  color: string;
  strokeWidth: number;
  seed: number;
  drawFrames: number;
}

export interface HandAnnotationProps extends AnnotationStyleProps {
  kind: AnnotationKind;
  x: number;
  y: number;
  width: number;
  height: number;
}
