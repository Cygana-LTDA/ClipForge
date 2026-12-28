import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import type { PropSchema } from '../../../manifest/types.ts';
import { DRAW_EASINGS, type DrawEasing, type LineStyle } from '../draw.ts';
import { arrowField, drawFramesField, handField, lineStyleField, seedField, strokeWidthField, WIDE_ENDS } from '../fields.ts';
import type { ArrowMode } from '../line.ts';

/** Fields of a curved arrow, shared with the "Lousa dev" template (step kind `arrow`). */
export const CURVED_ARROW_FIELDS = {
  x1: { type: 'integer', required: true, min: 0, max: 1080, label: 'Início (x)' },
  y1: { type: 'integer', required: true, min: 0, max: 1920, label: 'Início (y)' },
  x2: { type: 'integer', required: true, min: 0, max: 1080, label: 'Fim (x)' },
  y2: { type: 'integer', required: true, min: 0, max: 1920, label: 'Fim (y)' },
  bend: {
    type: 'integer',
    required: false,
    default: 140,
    min: -800,
    max: 800,
    label: 'Curvatura (px)',
    description: 'Positivo curva para a direita de quem segue a seta (seta para leste: para baixo); negativo para a esquerda; 0 é reta.',
  },
  counter: {
    type: 'text',
    required: false,
    maxChars: 4,
    maxLines: 1,
    label: 'Contador',
    description: 'Número ou sigla curta num selo no meio da seta (ordem de uma sequência: "1", "2"…).',
  },
  color: { type: 'color', required: false, default: 'fg', label: 'Cor' },
  counterColor: { type: 'color', required: false, default: '#FF8A1F', label: 'Cor do selo do contador' },
  strokeWidth: strokeWidthField(5),
  style: lineStyleField,
  arrow: { ...arrowField, default: 'end' } as PropSchema,
  hand: handField,
  seed: seedField,
  drawFrames: drawFramesField(30),
} satisfies Record<string, PropSchema>;

/**
 * `diagram.curved-arrow` v1 (CurvedArrow): a curved arrow that draws itself
 * from its start to its tip, with an optional counter badge at the middle
 * (the numbered arrows of the dev board). Geometry in diagram/path.ts.
 */
export const curvedArrowEntry = defineEntry({
  id: 'diagram.curved-arrow',
  version: 1,
  name: 'Seta curva',
  description: 'Seta curva que se desenha do início à ponta, com selo de contador opcional no meio.',
  category: 'diagram',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: CURVED_ARROW_FIELDS,
  formats: { horizontal: { props: WIDE_ENDS } },
});

/** `diagram.curved-arrow` v2: v1 with the pace of the line and the size of the counter, whose badge takes the color of the brand. */
export const curvedArrowEntryV2 = defineEntry({
  ...curvedArrowEntry,
  version: 2,
  props: {
    ...CURVED_ARROW_FIELDS,
    counterColor: { ...CURVED_ARROW_FIELDS.counterColor, default: 'accent', description: 'O número sai em branco ou preto, o que contrastar mais.' },
    counterSize: { type: 'integer', required: false, default: 28, min: 24, max: 120, label: 'Tamanho do número' },
    easing: { type: 'enum', required: false, default: 'ease-out', values: [...DRAW_EASINGS], label: 'Ritmo do traço', description: 'ease-out desacelera no fim; linear anda igual o tempo todo; ease-in-out acelera e desacelera.' },
  },
  formats: { horizontal: { props: { ...WIDE_ENDS, counterSize: { default: 40, min: 40 } } } },
});

export interface CurvedArrowProps {
  /** From v2 on. */
  counterSize?: number;
  easing?: DrawEasing;

  x1: number;
  y1: number;
  x2: number;
  y2: number;
  bend: number;
  counter?: string;
  color: string;
  counterColor: string;
  strokeWidth: number;
  style: LineStyle;
  arrow: ArrowMode;
  hand: boolean;
  seed: number;
  drawFrames: number;
}
