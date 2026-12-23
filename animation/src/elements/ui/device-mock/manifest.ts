import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';

/**
 * `ui.device-mock` v1: phone or laptop frame drawn in CSS (no third-party
 * art). The screen shows an image asset (cover) or, without one, a flat
 * placeholder in `screenColor` with an optional short text. `x`/`bottom`
 * place the device by its bottom center, so devices of different kinds stand
 * on the same line.
 */
export const DEVICE_KINDS = ['phone', 'laptop'] as const;

export const deviceMockEntry = defineEntry({
  id: 'ui.device-mock',
  version: 1,
  name: 'Mockup de dispositivo',
  description: 'Moldura de celular ou notebook desenhada em CSS, com imagem do projeto ou tela de cor na área da tela.',
  category: 'ui',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: [VERTICAL_1080], alpha: true, requiresGpu: false },
  props: {
    kind: { type: 'enum', required: false, default: 'phone', values: [...DEVICE_KINDS], label: 'Dispositivo' },
    x: { type: 'integer', required: false, default: 540, min: 0, max: 1080, label: 'Centro horizontal' },
    bottom: { type: 'integer', required: false, default: 1240, min: 200, max: 1920, label: 'Base do dispositivo (y)' },
    width: { type: 'integer', required: false, default: 380, min: 120, max: 1000, label: 'Largura' },
    image: { type: 'asset', required: false, kinds: ['image'], label: 'Imagem da tela' },
    screenColor: { type: 'color', required: false, default: 'accent', label: 'Cor da tela (sem imagem)' },
    screenText: { type: 'text', required: false, maxChars: 20, maxLines: 2, label: 'Texto na tela (sem imagem)' },
    frameColor: { type: 'color', required: false, default: '#202020', label: 'Cor da moldura' },
    enterFrames: { type: 'integer', required: false, default: 12, min: 0, max: 60, label: 'Quadros da entrada' },
  },
});

export type DeviceKind = (typeof DEVICE_KINDS)[number];

export interface DeviceMockProps {
  kind: DeviceKind;
  x: number;
  bottom: number;
  width: number;
  image?: string;
  screenColor: string;
  screenText?: string;
  frameColor: string;
  enterFrames: number;
}
