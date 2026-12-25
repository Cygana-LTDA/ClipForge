import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';

/** `basic.text` v1: a text block positioned by its center (x, y in pixels of the document's screen). */
export const textEntry = defineEntry({
  id: 'basic.text',
  version: 1,
  name: 'Texto',
  description: 'Bloco de texto posicionado pelo centro.',
  category: 'text',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  constraints: { sizes: BOTH_SIZES, alpha: false, requiresGpu: false },
  props: {
    text: { type: 'text', required: true, maxChars: 200, maxLines: 6 },
    x: { type: 'integer', required: false, default: 540, min: 0, max: 1080 },
    y: { type: 'integer', required: false, default: 960, min: 0, max: 1920 },
    size: { type: 'integer', required: false, default: 72, min: 24, max: 400 },
    color: { type: 'color', required: false, default: 'fg' },
    align: { type: 'enum', required: false, default: 'center', values: ['left', 'center', 'right'] },
  },
  formats: {
    horizontal: {
      durationRule: WHOLE_HORIZONTAL,
      props: { x: { default: 960, max: 1920 }, y: { default: 540, max: 1080 } },
    },
  },
});

/** `basic.text` v2: v1 with what x points at (`anchor`). With `center`, the same pixels as v1. */
export const textEntryV2 = defineEntry({
  ...textEntry,
  version: 2,
  description: 'Bloco de texto posicionado pelo centro ou pela borda esquerda ou direita.',
  props: {
    ...textEntry.props,
    anchor: { type: 'enum', required: false, default: 'center', values: ['center', 'left', 'right'], label: 'O x marca', description: 'center: o meio do bloco. left ou right: a borda desse lado. align só alinha as linhas dentro do bloco.' },
  },
});

export interface TextProps {
  /** From v2 on. */
  anchor?: 'center' | 'left' | 'right';
  text: string;
  x: number;
  y: number;
  size: number;
  color: string;
  align: 'left' | 'center' | 'right';
}
