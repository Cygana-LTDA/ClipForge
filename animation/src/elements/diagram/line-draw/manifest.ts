import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import type { PropSchema } from '../../../manifest/types.ts';
import type { LineStyle } from '../draw.ts';
import { arrowField, drawFramesField, handField, lineStyleField, POINT_ITEM, seedField, strokeWidthField, WIDE_POINTS } from '../fields.ts';
import type { ArrowMode } from '../line.ts';

/** Fields of a drawn line, shared with the "Lousa dev" template (step kind `line`). */
export const LINE_DRAW_FIELDS = {
  points: { type: 'list', required: true, min: 2, max: 12, of: POINT_ITEM, label: 'Pontos', description: 'Polilinha: o traço passa pelos pontos na ordem.' },
  color: { type: 'color', required: false, default: 'fg', label: 'Cor' },
  strokeWidth: strokeWidthField(5),
  style: lineStyleField,
  arrow: arrowField,
  hand: handField,
  seed: seedField,
  drawFrames: drawFramesField(24),
} satisfies Record<string, PropSchema>;

/**
 * `diagram.line-draw` v1 (LineDraw, docs/index.html#animacao-catalogo): a polyline
 * that draws itself from its first point to its last, solid, dashed or dotted,
 * with an optional arrowhead that rides the tip. The progress is the geometry
 * of the frame (see diagram/path.ts), so it works with dashes and any seek
 * order. There is no equivalent element: `label.leader-line` is a straight
 * label guide, `data.line-chart` is a chart.
 */
export const lineDrawEntry = defineEntry({
  id: 'diagram.line-draw',
  version: 1,
  name: 'Traço que se desenha',
  description: 'Linha ou polilinha que se desenha do primeiro ao último ponto, contínua, tracejada ou pontilhada, com ponta de seta opcional.',
  category: 'diagram',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: LINE_DRAW_FIELDS,
  formats: { horizontal: { props: { points: WIDE_POINTS } } },
});

/**
 * `diagram.line-draw` v2: a line thick enough to be an object (a cable, a ribbon), with an outline that
 * keeps it readable on a ground of similar brightness. The dev board keeps the v1 fields.
 */
export const lineDrawEntryV2 = defineEntry({
  ...lineDrawEntry,
  version: 2,
  name: 'Traço grosso que se desenha',
  description: 'Como a v1, com espessura até 60 px e contorno opcional, para cabo e fita.',
  props: {
    ...LINE_DRAW_FIELDS,
    strokeWidth: { type: 'integer', required: false, default: 26, min: 3, max: 60, label: 'Espessura do traço' },
    outlineWidth: { type: 'integer', required: false, default: 0, min: 0, max: 20, label: 'Contorno (px)', description: 'Quanto o contorno passa de cada lado do traço. 0: sem contorno.' },
    outlineColor: { type: 'color', required: false, default: 'fg', label: 'Cor do contorno' },
  },
});

export interface LineDrawPropsV2 extends LineDrawProps {
  outlineWidth: number;
  outlineColor: string;
}

export interface LineDrawProps {
  points: { x: number; y: number }[];
  color: string;
  strokeWidth: number;
  style: LineStyle;
  arrow: ArrowMode;
  hand: boolean;
  seed: number;
  drawFrames: number;
}
