import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';
import { DECIMALS_VALUES, LOCALE_VALUES, NOTATION_VALUES, type DecimalsProp, type NumberLocale, type Notation } from '../shared-props.ts';

export const TICKER_EASINGS = ['linear', 'easeOut', 'easeInOut'] as const;

/**
 * `data.number-ticker` v1: a number interpolated from `from` to `to` over the
 * layer (minus `holdFrames`), with deterministic formatting (K/M/B or
 * mil/mi/bi, decimals, prefix, unit; en or pt-BR separators). Positioned by
 * its center (x, y) in 1080 × 1920 units.
 */
export const numberTickerEntry = defineEntry({
  id: 'data.number-ticker',
  version: 1,
  name: 'Contador numérico',
  description: 'Número interpolado com easing e formatação determinística (K/M/B, km², decimais, en ou pt-BR).',
  category: 'data',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    from: { type: 'number', required: false, default: 0, min: -1e15, max: 1e15, label: 'De' },
    to: { type: 'number', required: true, min: -1e15, max: 1e15, label: 'Até' },
    easing: { type: 'enum', required: false, default: 'easeOut', values: [...TICKER_EASINGS] },
    holdFrames: { type: 'integer', required: false, default: 0, min: 0, max: 5400, label: 'Quadros parados no fim' },
    notation: { type: 'enum', required: false, default: 'compact', values: [...NOTATION_VALUES] },
    decimals: { type: 'enum', required: false, default: 'auto', values: [...DECIMALS_VALUES] },
    prefix: { type: 'text', required: false, maxChars: 4, maxLines: 1, label: 'Prefixo ($, R$)' },
    unit: { type: 'text', required: false, maxChars: 16, maxLines: 1, label: 'Unidade (km², YEARS, %)' },
    lang: { type: 'enum', required: false, default: 'en', values: [...LOCALE_VALUES] },
    x: { type: 'integer', required: false, default: 540, min: 0, max: 1080 },
    y: { type: 'integer', required: false, default: 960, min: 0, max: 1920 },
    size: { type: 'integer', required: false, default: 96, min: 24, max: 400 },
    color: { type: 'color', required: false, default: 'fg' },
  },
  formats: {
    horizontal: {
      durationRule: WHOLE_HORIZONTAL,
      props: { x: { default: 960, max: 1920 }, y: { default: 540, max: 1080 }, size: { default: 160 } },
    },
  },
});

export interface NumberTickerProps {
  from: number;
  to: number;
  easing: (typeof TICKER_EASINGS)[number];
  holdFrames: number;
  notation: Notation;
  decimals: DecimalsProp;
  prefix?: string;
  unit?: string;
  lang: NumberLocale;
  x: number;
  y: number;
  size: number;
  color: string;
}
