import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';

/**
 * `label.speed-badge` v1 (SpeedBadge): the "sped up" seal of the curiosity
 * references: a pill with a short text ("2×") and three chevrons that pulse
 * in sequence. It enters with the brand spring; the chevron pulse is a pure
 * function of the frame.
 */
export const speedBadgeEntry = defineEntry({
  id: 'label.speed-badge',
  version: 1,
  name: 'Selo de acelerado',
  description: 'Selo com texto curto ("2×") e três chevrons pulsando, para trechos acelerados.',
  category: 'label',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    text: { type: 'text', required: false, default: '2×', maxChars: 6, maxLines: 1, label: 'Texto' },
    x: { type: 'integer', required: false, default: 740, min: 0, max: 1080, label: 'Centro horizontal' },
    y: { type: 'integer', required: false, default: 520, min: 0, max: 1920, label: 'Centro vertical' },
    size: { type: 'integer', required: false, default: 64, min: 32, max: 140, label: 'Tamanho do texto' },
    background: { type: 'color', required: false, default: '#FFD60A', label: 'Fundo' },
    textColor: { type: 'color', required: false, default: '#000000', label: 'Cor do texto e dos chevrons' },
    pop: { type: 'boolean', required: false, default: true, label: 'Entrada em mola' },
  },
  formats: {
    horizontal: {
      durationRule: WHOLE_HORIZONTAL,
      props: {
        x: { default: 1660, max: 1920 },
        y: { default: 130, max: 1080 },
        size: { default: 72, min: 40 },
      },
    },
  },
});

/** `label.speed-badge` v2: v1 in the color of the brand, with the text chosen by contrast; yellow with black is no longer a default. */
export const speedBadgeEntryV2 = defineEntry({
  ...speedBadgeEntry,
  version: 2,
  props: {
    ...speedBadgeEntry.props,
    background: { type: 'color', required: false, default: 'accent', label: 'Fundo' },
    textColor: { type: 'color', required: false, label: 'Cor do texto e dos chevrons', description: 'Sem valor, branco ou preto, o que contrastar mais com o fundo.' },
  },
});

/** `label.speed-badge` v3: v2 on every ground: where the ground is the accent, the fill is the ink. */
export const speedBadgeEntryV3 = defineEntry({
  ...speedBadgeEntryV2,
  version: 3,
  props: { ...speedBadgeEntryV2.props, background: { type: 'color', required: false, label: 'Fundo', description: 'Sem valor, a cor de destaque da superfície: a da marca, ou a tinta quando o fundo já é a cor da marca.' } },
});

export interface SpeedBadgeProps {
  text: string;
  x: number;
  y: number;
  size: number;
  /** Always there before v3. */
  background?: string;
  /** Always there in v1. */
  textColor?: string;
  pop: boolean;
}
