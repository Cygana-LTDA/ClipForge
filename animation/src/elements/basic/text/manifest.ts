import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';

/** `basic.text` v1: a text block positioned by its center (x, y in 1080 × 1920 units). */
export const textEntry = defineEntry({
  id: 'basic.text',
  version: 1,
  name: 'Texto',
  description: 'Bloco de texto posicionado pelo centro.',
  category: 'text',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    text: { type: 'text', required: true, maxChars: 200, maxLines: 6 },
    x: { type: 'integer', required: false, default: 540, min: 0, max: 1080 },
    y: { type: 'integer', required: false, default: 960, min: 0, max: 1920 },
    size: { type: 'integer', required: false, default: 72, min: 24, max: 400 },
    color: { type: 'color', required: false, default: 'fg' },
    align: { type: 'enum', required: false, default: 'center', values: ['left', 'center', 'right'] },
  },
});

export interface TextProps {
  text: string;
  x: number;
  y: number;
  size: number;
  color: string;
  align: 'left' | 'center' | 'right';
}
