import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';

/**
 * `text.number-badge` v1: a round or rounded-square badge with a short number
 * ("#1", "×40"), centered on (x, y). With `pop`, it enters with the brand
 * spring from 60% scale; it is visible from the layer's first frame.
 */
export const numberBadgeEntry = defineEntry({
  id: 'text.number-badge',
  version: 1,
  name: 'Selo de número',
  description: 'Selo redondo ou quadrado com número curto ("#1", "×40"), com entrada em mola opcional.',
  category: 'text',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own box, never a full-frame background, so it may go over video in the overlay mode (F5).
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    text: { type: 'text', required: true, maxChars: 6, maxLines: 1, label: 'Texto' },
    background: { type: 'color', required: false, default: 'accent' },
    textColor: { type: 'color', required: false, default: 'fg' },
    shape: { type: 'enum', required: false, default: 'circle', values: ['circle', 'rounded'] },
    size: { type: 'integer', required: false, default: 180, min: 64, max: 600, label: 'Diâmetro (px)' },
    pop: { type: 'boolean', required: false, default: true, label: 'Entrada em mola' },
    x: { type: 'integer', required: false, default: 540, min: 0, max: 1080 },
    y: { type: 'integer', required: false, default: 960, min: 0, max: 1920 },
  },
  formats: {
    horizontal: {
      durationRule: WHOLE_HORIZONTAL,
      props: {
        size: { min: 136, default: 200 },
        x: { default: 960, max: 1920 },
        y: { default: 400, max: 1080 },
      },
    },
  },
});

/** `text.number-badge` v2: a badge that shows on every ground, with the text chosen by contrast. */
export const numberBadgeEntryV2 = defineEntry({
  ...numberBadgeEntry,
  version: 2,
  props: {
    ...numberBadgeEntry.props,
    background: { type: 'color', required: false, label: 'Fundo', description: 'Sem valor, a cor de destaque da superfície: a da marca, ou a tinta quando o fundo já é a cor da marca.' },
    textColor: { type: 'color', required: false, label: 'Cor do texto', description: 'Sem valor, branco ou preto, o que contrastar mais com o fundo.' },
  },
});

export interface NumberBadgeProps {
  text: string;
  /** The two are always there in v1. */
  background?: string;
  textColor?: string;
  shape: 'circle' | 'rounded';
  size: number;
  pop: boolean;
  x: number;
  y: number;
}
