import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';
import { ICON_NAMES, ICON_NAMES_V2, type AnyIconName } from './icons.ts';

/**
 * `data.ghost-icon` v1: a big thin-stroke icon (own set, icons.ts) behind a
 * chart. Defaults are the DataSound zone: 30% of the width, centered on the
 * chart (27–77% of 1920), translucent.
 */
export const ghostIconEntry = defineEntry({
  id: 'data.ghost-icon',
  version: 1,
  name: 'Ícone fantasma',
  description: 'Ícone grande de traço fino atrás do gráfico, translúcido; conjunto próprio de ícones.',
  category: 'data',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    icon: { type: 'enum', required: true, values: [...ICON_NAMES], label: 'Ícone' },
    color: { type: 'color', required: false, default: 'muted' },
    opacity: { type: 'number', required: false, default: 0.22, min: 0.05, max: 1 },
    size: { type: 'integer', required: false, default: 324, min: 48, max: 1080, label: 'Largura (px)' },
    strokeWidth: { type: 'integer', required: false, default: 6, min: 3, max: 24, label: 'Traço (px)' },
    x: { type: 'integer', required: false, default: 540, min: 0, max: 1080 },
    y: { type: 'integer', required: false, default: 998, min: 0, max: 1920 },
  },
  formats: {
    horizontal: {
      durationRule: WHOLE_HORIZONTAL,
      // Behind the plot of data.line-chart where it is by default.
      props: { size: { default: 380 }, x: { default: 960, max: 1920 }, y: { default: 385, max: 1080 } },
    },
  },
});

/** `data.ghost-icon` v2: v1 with `baby-neutral`, the baby without a smile. */
export const ghostIconEntryV2 = defineEntry({
  ...ghostIconEntry,
  version: 2,
  props: { ...ghostIconEntry.props, icon: { ...ghostIconEntry.props.icon, values: [...ICON_NAMES_V2] } },
});

export interface GhostIconProps {
  icon: AnyIconName;
  color: string;
  opacity: number;
  size: number;
  strokeWidth: number;
  x: number;
  y: number;
}
