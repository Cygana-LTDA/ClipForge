import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';
import type { PropSchema } from '../../../manifest/types.ts';
import type { DiagramFont } from '../draw.ts';
import { fontField, strokeWidthField } from '../fields.ts';

/** Content and style of a row of bit boxes, shared with the "Lousa dev" template (step kind `bits`). */
export const BIT_BOXES_FIELDS = {
  bits: {
    type: 'text',
    required: true,
    maxChars: 32,
    maxLines: 1,
    label: 'Bits (ou caracteres)',
    description: 'Um quadrado por caractere: "01001000" é um byte. Pode ser hexadecimal, letras… qualquer caractere visível.',
  },
  groupSize: { type: 'integer', required: false, default: 0, min: 0, max: 16, label: 'Agrupar a cada N quadrados', description: '0 não agrupa; 4 separa nibbles, 8 separa bytes.' },
  highlights: {
    type: 'list',
    required: false,
    min: 1,
    max: 6,
    of: {
      type: 'object',
      fields: {
        from: { type: 'integer', required: true, min: 0, max: 31, label: 'Do quadrado (0 = primeiro)' },
        to: { type: 'integer', required: true, min: 0, max: 31, label: 'Até o quadrado (inclusive)' },
        color: { type: 'color', required: false, default: '#FF8A1F', label: 'Cor do destaque' },
        label: { type: 'text', required: false, maxChars: 14, maxLines: 1, label: 'Rótulo sob o destaque' },
      },
    },
    label: 'Destaques',
    description: 'Contornos desenhados à mão em volta de uma faixa de quadrados, um depois do outro. Faixa fora dos bits é erro de render.',
  },
  color: { type: 'color', required: false, default: 'fg', label: 'Cor dos quadrados e dos bits' },
  strokeWidth: strokeWidthField(4),
  font: fontField('mono', 'Fonte dos bits'),
  labelFont: fontField('hand', 'Fonte dos rótulos'),
  boxSize: { type: 'integer', required: false, default: 84, min: 48, max: 140, label: 'Lado do quadrado' },
  gap: { type: 'integer', required: false, default: 12, min: 2, max: 40, label: 'Espaço entre quadrados' },
  groupGap: { type: 'integer', required: false, default: 30, min: 2, max: 80, label: 'Espaço entre grupos' },
  revealFrames: { type: 'integer', required: false, default: 3, min: 0, max: 30, label: 'Quadros entre um quadrado e o próximo' },
} satisfies Record<string, PropSchema>;

/**
 * `diagram.bit-boxes` v1 (BitBoxes): a row of boxes with one bit (or
 * character) each, drawn box by box, optionally grouped in bytes or nibbles,
 * with hand-drawn highlights and labels over ranges of boxes. Rows wrap at
 * the area width. Layout in bit-boxes/layout.ts.
 */
export const bitBoxesEntry = defineEntry({
  id: 'diagram.bit-boxes',
  version: 1,
  name: 'Quadrados de bits',
  description: 'Fileira de quadrados com um bit cada, desenhados um a um, com agrupamento em bytes e destaques rotulados.',
  category: 'diagram',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    x: { type: 'integer', required: false, default: 70, min: 0, max: 1080, label: 'Esquerda da área (x)' },
    y: { type: 'integer', required: false, default: 700, min: 0, max: 1920, label: 'Topo (y)' },
    areaWidth: { type: 'integer', required: false, default: 880, min: 200, max: 1080, label: 'Largura da área (as fileiras quebram nela)' },
    ...BIT_BOXES_FIELDS,
  },
  formats: { horizontal: { props: {
        x: { default: 96, max: 1920 },
        y: { default: 330, max: 1080 },
        areaWidth: { default: 1728, max: 1920 },
        boxSize: { default: 92, description: 'Com 92 px, 16 quadrados cabem numa fileira da tela deitada.' },
      } } },
});

export interface BitBoxesContentProps {
  bits: string;
  groupSize: number;
  highlights?: { from: number; to: number; color: string; label?: string }[];
  color: string;
  strokeWidth: number;
  font: DiagramFont;
  labelFont: DiagramFont;
  boxSize: number;
  gap: number;
  groupGap: number;
  revealFrames: number;
}

export interface BitBoxesProps extends BitBoxesContentProps {
  x: number;
  y: number;
  areaWidth: number;
}
