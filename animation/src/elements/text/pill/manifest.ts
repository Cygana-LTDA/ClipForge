import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';

/**
 * `text.pill` v1: fixed pill with one line of text, centered horizontally.
 * Defaults are the DataSound header: white pill with black text at ~10% of
 * the height, 65% of the width. Static (no entrance): it stays the same for
 * the whole video.
 */
export const pillEntry = defineEntry({
  id: 'text.pill',
  version: 1,
  name: 'Pílula de texto',
  description: 'Pílula fixa com uma linha de texto e ícone de som opcional (cabeçalho do DataSound).',
  category: 'text',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own box, never a full-frame background, so it may go over video in the overlay mode (F5).
  constraints: { sizes: [VERTICAL_1080], alpha: true, requiresGpu: false },
  props: {
    text: { type: 'text', required: true, maxChars: 36, maxLines: 1, label: 'Texto' },
    icon: { type: 'enum', required: false, default: 'none', values: ['none', 'sound'], label: 'Ícone' },
    background: { type: 'color', required: false, default: 'fg' },
    textColor: { type: 'color', required: false, default: 'bg' },
    y: { type: 'integer', required: false, default: 192, min: 0, max: 1920, label: 'Centro vertical' },
    widthPercent: { type: 'integer', required: false, default: 65, min: 30, max: 90, label: 'Largura (% de 1080)' },
    height: { type: 'integer', required: false, default: 84, min: 48, max: 200 },
  },
});

export type PillIcon = 'none' | 'sound';

export interface PillProps {
  text: string;
  icon: PillIcon;
  background: string;
  textColor: string;
  y: number;
  widthPercent: number;
  height: number;
}
