import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';

/**
 * `ui.cta-end-card` v1 (CTAEndCard): the closing call to action of the pt-BR
 * curiosity references, "COMENTA X" with a hand pointing down (the 👇 of the
 * references). The hand is our own SVG: an emoji would come from a system
 * font, which differs per machine and is never loaded by the brand kit.
 * The card pops in with the brand spring and the hand bobs; both are pure
 * functions of the layer frame.
 */
export const ctaEndCardEntry = defineEntry({
  id: 'ui.cta-end-card',
  version: 1,
  name: 'Card final de CTA',
  description: 'Card de chamada final "COMENTA X" com a mãozinha apontando para baixo (SVG próprio) e entrada em mola.',
  category: 'ui',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: [VERTICAL_1080], alpha: true, requiresGpu: false },
  props: {
    word: { type: 'text', required: true, maxChars: 16, maxLines: 1, label: 'Palavra a comentar', description: 'A palavra que o público deve comentar (mostrada em caixa alta).' },
    prefix: { type: 'text', required: false, default: 'Comenta', maxChars: 14, maxLines: 1, label: 'Verbo' },
    x: { type: 'integer', required: false, default: 540, min: 0, max: 1080, label: 'Centro horizontal' },
    y: { type: 'integer', required: false, default: 1150, min: 0, max: 1920, label: 'Centro vertical' },
    size: { type: 'integer', required: false, default: 72, min: 40, max: 140, label: 'Tamanho da palavra' },
    background: { type: 'color', required: false, default: '#FFD60A', label: 'Fundo do card' },
    textColor: { type: 'color', required: false, default: '#000000', label: 'Cor do texto e da mão' },
  },
});

/** `ui.cta-end-card` v2: v1 in the color of the brand, with the text chosen by contrast; yellow with black is no longer a default. */
export const ctaEndCardEntryV2 = defineEntry({
  ...ctaEndCardEntry,
  version: 2,
  props: {
    ...ctaEndCardEntry.props,
    background: { type: 'color', required: false, default: 'accent', label: 'Fundo do card' },
    textColor: { type: 'color', required: false, label: 'Cor do texto e da mão', description: 'Sem valor, branco ou preto, o que contrastar mais com o fundo.' },
  },
});

/** `ui.cta-end-card` v3: v2 on every ground: where the ground is the accent, the fill is the ink. */
export const ctaEndCardEntryV3 = defineEntry({
  ...ctaEndCardEntryV2,
  version: 3,
  props: { ...ctaEndCardEntryV2.props, background: { type: 'color', required: false, label: 'Fundo do card', description: 'Sem valor, a cor de destaque da superfície: a da marca, ou a tinta quando o fundo já é a cor da marca.' } },
});

export interface CtaEndCardProps {
  word: string;
  prefix: string;
  x: number;
  y: number;
  size: number;
  /** Always there before v3. */
  background?: string;
  /** Always there in v1. */
  textColor?: string;
}
