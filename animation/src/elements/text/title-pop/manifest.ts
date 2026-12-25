import { BOTH_SIZES, defineEntry } from '../../../catalog/define.ts';

export const POP_SHAPES = ['balloon', 'none'] as const;
export const POP_TAILS = ['left', 'right'] as const;

/**
 * `text.title-pop` v1: a short line that arrives whole, from a little smaller to its size with the brand's spring,
 * in a speech balloon or bare (IRISAC, the first «oi» of the customer).
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const titlePopEntry = defineEntry({
  id: 'text.title-pop',
  version: 1,
  name: 'Fala que surge',
  description: 'Fala ou título curto que surge inteiro, crescendo um pouco com a mola da marca, dentro de um balão ou solto.',
  category: 'text',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 15, maxFrames: 900 },
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    text: { type: 'text', required: true, maxChars: 48, maxLines: 3, label: 'Texto' },
    shape: { type: 'enum', required: false, default: 'balloon', values: [...POP_SHAPES], label: 'Forma' },
    tail: { type: 'enum', required: false, default: 'left', values: [...POP_TAILS], label: 'Lado de quem fala' },
    startAt: { type: 'integer', required: false, default: 0, min: 0, max: 880, label: 'Quadro em que surge' },
    cueWord: { type: 'integer', required: false, min: 0, max: 99999, label: 'Palavra da narração (índice)', description: 'Surge nesta palavra da transcrição, no lugar de startAt.' },
    from: { type: 'number', required: false, default: 0.9, min: 0.7, max: 1, label: 'Escala em que surge' },
    y: { type: 'integer', required: false, default: 760, min: 300, max: 1300, label: 'Centro (px)' },
    size: { type: 'integer', required: false, default: 120, min: 48, max: 180, label: 'Tamanho máximo (px)' },
  },
  formats: {
    horizontal: {
      props: {
        y: { default: 400, min: 120, max: 960 },
        size: { default: 128, max: 220 },
      },
    },
  },
});

export interface TitlePopProps {
  text: string;
  shape: (typeof POP_SHAPES)[number];
  tail: (typeof POP_TAILS)[number];
  startAt: number;
  cueWord?: number;
  from: number;
  y: number;
  size: number;
}
