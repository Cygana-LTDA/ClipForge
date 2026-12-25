import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';
import type { PropSchema } from '../../../manifest/types.ts';
import type { DiagramFont } from '../../diagram/draw.ts';
import { fontField } from '../../diagram/fields.ts';

/** Fields shared with the "Lousa dev" template (its title is a typewriter). */
export const TYPEWRITER_FIELDS = {
  text: { type: 'text', required: true, maxChars: 160, maxLines: 4, label: 'Texto', description: 'Aparece palavra por palavra; \\n quebra a linha.' },
  align: { type: 'enum', required: false, default: 'center', values: ['left', 'center', 'right'], label: 'Alinhamento na âncora (x)' },
  maxWidth: { type: 'integer', required: false, default: 880, min: 200, max: 1000, label: 'Largura máxima' },
  size: { type: 'integer', required: false, default: 64, min: 24, max: 160, label: 'Tamanho da fonte' },
  font: fontField('hand'),
  weight: { type: 'integer', required: false, default: 600, min: 100, max: 900, label: 'Peso da fonte' },
  color: { type: 'color', required: false, default: 'fg', label: 'Cor do texto' },
  framesPerWord: { type: 'integer', required: false, default: 6, min: 1, max: 60, label: 'Quadros por palavra' },
  caret: { type: 'boolean', required: false, default: false, label: 'Cursor piscando' },
  caretColor: { type: 'color', required: false, default: '#FF8A1F', label: 'Cor do cursor' },
  underline: { type: 'boolean', required: false, default: false, label: 'Sublinhado tracejado', description: 'Desenhado da esquerda para a direita quando a última palavra aparece.' },
  underlineColor: { type: 'color', required: false, default: '#FF8A1F', label: 'Cor do sublinhado' },
  underlineFrames: { type: 'integer', required: false, default: 18, min: 0, max: 120, label: 'Quadros do sublinhado' },
} satisfies Record<string, PropSchema>;

/**
 * `text.typewriter` v1 (Typewriter, docs/index.html#animacao-catalogo): text that
 * appears word by word, with an optional blinking caret and a dashed underline
 * that draws itself. Nothing runs on a timer: the number of words shown is a
 * function of the frame (typewriter.ts). The whole text is always laid out
 * (unrevealed words are `visibility: hidden`), so lines never reflow while it
 * types and the layout lint measures the final text. `x` is the anchor of the
 * alignment and `y` the vertical center of the block.
 */
export const typewriterEntry = defineEntry({
  id: 'text.typewriter',
  version: 1,
  name: 'Máquina de escrever',
  description: 'Texto que aparece palavra por palavra, com cursor piscando e sublinhado tracejado opcionais.',
  category: 'text',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    x: { type: 'integer', required: false, default: 540, min: 0, max: 1080, label: 'Âncora horizontal (x)' },
    y: { type: 'integer', required: false, default: 384, min: 0, max: 1920, label: 'Centro vertical (y)' },
    ...TYPEWRITER_FIELDS,
  },
  formats: {
    horizontal: {
      durationRule: WHOLE_HORIZONTAL,
      props: {
        x: { default: 960, max: 1920 },
        y: { default: 392, max: 1080 },
        maxWidth: { default: 1440, max: 1728 },
        size: { default: 88, min: 40, max: 220 },
      },
    },
  },
});

export type TypewriterAlign = 'left' | 'center' | 'right';

export interface TypewriterContentProps {
  text: string;
  align: TypewriterAlign;
  maxWidth: number;
  size: number;
  font: DiagramFont;
  weight: number;
  color: string;
  framesPerWord: number;
  caret: boolean;
  caretColor: string;
  underline: boolean;
  underlineColor: string;
  underlineFrames: number;
}

export interface TypewriterProps extends TypewriterContentProps {
  x: number;
  y: number;
}
