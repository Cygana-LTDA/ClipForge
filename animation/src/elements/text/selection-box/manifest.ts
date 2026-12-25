import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';

/**
 * `text.selection-box` v1: Figma-style selection (3 px outline and four
 * corner handles) around an area of the frame, with an optional small tag
 * above it. It snaps in on its first frame (`enterFrames`, 0 = static).
 */
export const selectionBoxEntry = defineEntry({
  id: 'text.selection-box',
  version: 1,
  name: 'Caixa de seleção',
  description: 'Caixa de seleção estilo Figma, com alças nos cantos, em volta de uma palavra ou área.',
  category: 'text',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    x: { type: 'integer', required: true, min: 0, max: 1080, label: 'Esquerda da área' },
    y: { type: 'integer', required: true, min: 0, max: 1920, label: 'Topo da área' },
    width: { type: 'integer', required: true, min: 8, max: 1080, label: 'Largura da área' },
    height: { type: 'integer', required: true, min: 8, max: 1920, label: 'Altura da área' },
    pad: { type: 'integer', required: false, default: 12, min: 0, max: 80, label: 'Folga em volta da área' },
    color: { type: 'color', required: false, default: 'accent', label: 'Cor' },
    handles: { type: 'boolean', required: false, default: true, label: 'Alças nos cantos' },
    tag: { type: 'text', required: false, maxChars: 24, maxLines: 1, label: 'Etiqueta', description: 'Texto curto acima da caixa, como no Figma.' },
    enterFrames: { type: 'integer', required: false, default: 6, min: 0, max: 30, label: 'Quadros da entrada' },
  },
  formats: {
    horizontal: {
      durationRule: WHOLE_HORIZONTAL,
      props: {
        x: { max: 1920 },
        y: { max: 1080 },
        width: { max: 1920 },
        height: { max: 1080 },
      },
    },
  },
});

/** `text.selection-box` v2: an outline that shows on every ground, and the text of the tag chosen by contrast with it. */
export const selectionBoxEntryV2 = defineEntry({
  ...selectionBoxEntry,
  version: 2,
  props: { ...selectionBoxEntry.props, color: { type: 'color', required: false, label: 'Cor', description: 'Sem valor, a cor de destaque da superfície: a da marca, ou a tinta quando o fundo já é a cor da marca.' } },
});

export interface SelectionBoxProps {
  x: number;
  y: number;
  width: number;
  height: number;
  pad: number;
  /** Always there in v1. */
  color?: string;
  handles: boolean;
  tag?: string;
  enterFrames: number;
}
