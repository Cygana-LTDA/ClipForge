import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';

/**
 * `label.chip` v1: colored dot + short uppercase, widely spaced text inside a
 * dark pill (the "status chip" of tech videos). When v1 was published the
 * brand kit had no monospaced font, so it uses the display font with tabular
 * figures and wide tracking; v2 (below) uses JetBrains Mono.
 */
export const chipEntry = defineEntry({
  id: 'label.chip',
  version: 1,
  name: 'Chip',
  description: 'Ponto colorido e texto curto em caixa alta espaçada dentro de um pill escuro.',
  category: 'label',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own box, never a full-frame background, so it may go over video in the overlay mode (F5).
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    text: { type: 'text', required: true, maxChars: 24, maxLines: 1, label: 'Texto', description: 'Mostrado em caixa alta.' },
    x: { type: 'integer', required: false, default: 540, min: 0, max: 1080, label: 'Âncora horizontal' },
    y: { type: 'integer', required: false, default: 960, min: 0, max: 1920, label: 'Centro vertical' },
    align: { type: 'enum', required: false, default: 'center', values: ['left', 'center', 'right'], label: 'Alinhamento na âncora' },
    size: { type: 'integer', required: false, default: 30, min: 24, max: 56, label: 'Tamanho do texto' },
    dotColor: { type: 'color', required: false, default: 'accent', label: 'Cor do ponto' },
    background: { type: 'color', required: false, default: '#1C1C1C', label: 'Fundo' },
    textColor: { type: 'color', required: false, default: 'fg', label: 'Cor do texto' },
    enterFrames: { type: 'integer', required: false, default: 6, min: 0, max: 30, label: 'Quadros da entrada' },
  },
  formats: {
    horizontal: {
      durationRule: WHOLE_HORIZONTAL,
      props: {
        x: { default: 960, max: 1920 },
        y: { default: 400, max: 1080 },
        size: { default: 44, min: 40, max: 72 },
      },
    },
  },
});

/**
 * `label.chip` v2 (F5, approved by the user on 14/12/2026): same props, box and
 * entrance as v1, text in the brand's `mono` token (JetBrains Mono) with
 * lighter tracking. v1 stays in the catalog while revisions may use it.
 */
export const chipEntryV2 = defineEntry({
  ...chipEntry,
  version: 2,
  description: 'Ponto colorido e texto curto em caixa alta, em JetBrains Mono, dentro de um pill escuro.',
});

/** `label.chip` v3: v2 with the text chosen by contrast with the box: `fg` is dark ink on a light ground, and the box is dark. */
export const chipEntryV3 = defineEntry({
  ...chipEntryV2,
  version: 3,
  props: { ...chipEntryV2.props, textColor: { type: 'color', required: false, label: 'Cor do texto', description: 'Sem valor, branco ou preto, o que contrastar mais com o fundo.' } },
});

export type ChipAlign = 'left' | 'center' | 'right';

export interface ChipProps {
  text: string;
  x: number;
  y: number;
  align: ChipAlign;
  size: number;
  dotColor: string;
  background: string;
  /** Always there before v3. */
  textColor?: string;
  enterFrames: number;
}
