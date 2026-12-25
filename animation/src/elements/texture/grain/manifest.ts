import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';

/**
 * `texture.grain` v1: seeded film grain over the whole frame (canvas 2D). New
 * noise every frame when `animated`, the same noise on every frame otherwise.
 * Put it on top (highest z) at low opacity.
 */
export const grainEntry = defineEntry({
  id: 'texture.grain',
  version: 1,
  name: 'Grão',
  description: 'Ruído de filme com semente, por quadro, em canvas 2D.',
  category: 'texture',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  constraints: { sizes: BOTH_SIZES, alpha: false, requiresGpu: false },
  props: {
    seed: { type: 'integer', required: false, default: 1, min: 0, max: 2147483647, label: 'Semente' },
    opacity: { type: 'number', required: false, default: 0.06, min: 0, max: 0.5, label: 'Intensidade' },
    grainSize: { type: 'integer', required: false, default: 2, min: 1, max: 4, label: 'Tamanho do grão (px)' },
    animated: { type: 'boolean', required: false, default: true, label: 'Muda a cada quadro' },
  },
  formats: { horizontal: { durationRule: WHOLE_HORIZONTAL } },
});

export interface GrainProps {
  seed: number;
  opacity: number;
  grainSize: number;
  animated: boolean;
}
