import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';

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
  constraints: { sizes: [VERTICAL_1080], alpha: true, requiresGpu: false },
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
});

export interface NumberBadgeProps {
  text: string;
  background: string;
  textColor: string;
  shape: 'circle' | 'rounded';
  size: number;
  pop: boolean;
  x: number;
  y: number;
}
