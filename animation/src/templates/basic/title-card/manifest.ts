import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';

/**
 * `basic.title-card` v1: title over a solid background, the trivial template
 * of F1. A published version is immutable: a change in props, rule or visual
 * behaviour that could alter an existing revision's frames needs version 2.
 */
export const titleCardEntry = defineEntry({
  id: 'basic.title-card',
  version: 1,
  name: 'Cartão de título',
  description: 'Título centralizado sobre fundo sólido. Template trivial da F1.',
  category: 'basic',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 15, maxFrames: 900 },
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    title: { type: 'text', required: true, maxChars: 80, maxLines: 3, label: 'Título' },
    background: { type: 'color', required: false, default: 'bg', label: 'Fundo' },
    textColor: { type: 'color', required: false, default: 'fg', label: 'Cor do texto' },
    align: { type: 'enum', required: false, default: 'center', values: ['left', 'center', 'right'], label: 'Alinhamento' },
  },
});

/** Props as the component receives them: defaults already applied by the validator. */
export interface TitleCardProps {
  title: string;
  background: string;
  textColor: string;
  align: 'left' | 'center' | 'right';
}
