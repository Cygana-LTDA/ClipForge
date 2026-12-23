import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';

/** `basic.solid` v1: fills the frame with one color. */
export const solidEntry = defineEntry({
  id: 'basic.solid',
  version: 1,
  name: 'Fundo sólido',
  description: 'Preenche o quadro com uma cor.',
  category: 'background',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    color: { type: 'color', required: true },
  },
});

export interface SolidProps {
  color: string;
}
