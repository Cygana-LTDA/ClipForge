import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';

/**
 * `label.handle-watermark` v1 (HandleWatermark): the "@handle" mark of the
 * references, small and semi-transparent. Static for the whole layer (a
 * watermark that moves would be read as content). The default y keeps it
 * above the minimum bottom margin of the layout lint (y 1580).
 */
export const handleWatermarkEntry = defineEntry({
  id: 'label.handle-watermark',
  version: 1,
  name: 'Marca d\'água @handle',
  description: 'Marca d\'água "@handle" pequena e semitransparente, fixa durante a camada.',
  category: 'label',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    handle: { type: 'text', required: true, maxChars: 30, maxLines: 1, label: '@handle', description: 'Escrito como deve aparecer, com o @.' },
    x: { type: 'integer', required: false, default: 540, min: 0, max: 1080, label: 'Âncora horizontal' },
    y: { type: 'integer', required: false, default: 1500, min: 0, max: 1920, label: 'Centro vertical' },
    align: { type: 'enum', required: false, default: 'center', values: ['left', 'center', 'right'], label: 'Alinhamento na âncora' },
    size: { type: 'integer', required: false, default: 30, min: 24, max: 56, label: 'Tamanho do texto' },
    opacity: { type: 'integer', required: false, default: 65, min: 20, max: 100, label: 'Opacidade (%)' },
    color: { type: 'color', required: false, default: 'fg', label: 'Cor' },
  },
  formats: {
    horizontal: {
      durationRule: WHOLE_HORIZONTAL,
      props: {
        x: { default: 1824, max: 1920 },
        y: { default: 999, max: 1080 },
        align: { default: 'right' },
        size: { default: 40, min: 40, max: 72 },
      },
    },
  },
});

export type WatermarkAlign = 'left' | 'center' | 'right';

export interface HandleWatermarkProps {
  handle: string;
  x: number;
  y: number;
  align: WatermarkAlign;
  size: number;
  opacity: number;
  color: string;
}
