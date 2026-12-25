import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';

/** `basic.solid` v1: fills the frame with one color. */
export const solidEntry = defineEntry({
  id: 'basic.solid',
  version: 1,
  name: 'Fundo sólido',
  description: 'Preenche o quadro com uma cor.',
  category: 'background',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  constraints: { sizes: BOTH_SIZES, alpha: false, requiresGpu: false },
  props: {
    color: { type: 'color', required: true },
  },
  formats: { horizontal: { durationRule: WHOLE_HORIZONTAL } },
});

export interface SolidProps {
  color: string;
}
