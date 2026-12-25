/** Prop fields shared by the `diagram.*` manifests and the "Lousa dev" template. */

import type { ItemSchema, PropChange, PropSchema } from '../../manifest/types.ts';
import { DIAGRAM_FONTS, LINE_STYLES, type DiagramFont } from './draw.ts';
import { ARROW_MODES } from './line.ts';

/** A point in px of the frame (1080 x 1920); in the template, of its canvas. */
export const POINT_ITEM = {
  type: 'object',
  fields: {
    x: { type: 'integer', required: true, min: 0, max: 1080, label: 'x' },
    y: { type: 'integer', required: true, min: 0, max: 1920, label: 'y' },
  },
} satisfies ItemSchema;

/** `formats.horizontal` of a list of points and of the ends of an arrow. */
export const WIDE_POINTS: PropChange = { of: { fields: { x: { max: 1920 }, y: { max: 1080 } } } };
export const WIDE_ENDS: Record<string, PropChange> = { x1: { max: 1920 }, y1: { max: 1080 }, x2: { max: 1920 }, y2: { max: 1080 } };

export const fontField = (fallback: DiagramFont, label = 'Fonte'): PropSchema => ({
  type: 'enum',
  required: false,
  default: fallback,
  values: [...DIAGRAM_FONTS],
  label,
  description: 'hand = manuscrita (Caveat), mono = JetBrains Mono, display e body = fontes da marca.',
});

export const strokeWidthField = (fallback: number): PropSchema => ({
  type: 'integer',
  required: false,
  default: fallback,
  min: 3,
  max: 16,
  label: 'Espessura do traço',
  description: 'Mínimo 3 px: traço mais fino o lint bloqueia.',
});

export const lineStyleField: PropSchema = { type: 'enum', required: false, default: 'solid', values: [...LINE_STYLES], label: 'Estilo do traço' };
export const arrowField: PropSchema = { type: 'enum', required: false, default: 'none', values: [...ARROW_MODES], label: 'Ponta de seta' };
export const handField: PropSchema = { type: 'boolean', required: false, default: false, label: 'Traço de mão levantada', description: 'Treme levemente o traço, sempre igual para a mesma semente.' };
export const seedField: PropSchema = { type: 'integer', required: false, default: 1, min: 0, max: 9999, label: 'Semente do tremido' };
export const drawFramesField = (fallback: number): PropSchema => ({
  type: 'integer',
  required: false,
  default: fallback,
  min: 0,
  max: 600,
  label: 'Quadros para desenhar',
  description: '0 mostra o traço pronto.',
});
