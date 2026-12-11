/**
 * Prop vocabularies shared by data elements and the DataSound templates (no
 * JSX: imported by manifest files). Values are part of each entry's v1
 * contract; adding a value is a new version of the entries that list it.
 */

import type { Decimals, NumberFormat, NumberLocale, Notation, XFormat } from './format.ts';

export const LOCALE_VALUES = ['en', 'pt-BR'] as const;
export const NOTATION_VALUES = ['compact', 'plain'] as const;
/** Strings because enum values are strings; `auto` picks by magnitude. */
export const DECIMALS_VALUES = ['auto', '0', '1', '2', '3'] as const;
export const X_FORMAT_VALUES = ['year', 'number'] as const;
/** `series` uses the curve declared in data[] (default linear). */
export const CURVE_VALUES = ['series', 'linear', 'step'] as const;

export type DecimalsProp = (typeof DECIMALS_VALUES)[number];
export type CurveProp = (typeof CURVE_VALUES)[number];

export function decimalsOf(prop: DecimalsProp): Decimals {
  return prop === 'auto' ? 'auto' : (Number(prop) as 0 | 1 | 2 | 3);
}

export function numberFormatOf(props: {
  lang: NumberLocale;
  notation: Notation;
  decimals: DecimalsProp;
  prefix?: string;
  unit?: string;
}): NumberFormat {
  return { locale: props.lang, notation: props.notation, decimals: decimalsOf(props.decimals), prefix: props.prefix, unit: props.unit };
}

export function curveOf(prop: CurveProp, seriesCurve: 'linear' | 'step'): 'linear' | 'step' {
  return prop === 'series' ? seriesCurve : prop;
}

export type { NumberLocale, Notation, XFormat };
