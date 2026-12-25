/**
 * What the metric elements share: the value read from a series of `data[]` (never typed in a prop),
 * how it is written and how it is drawn while it counts.
 */
import type { CSSProperties } from 'react';
import type { ResolvedDataSeries } from '../../composition/types.ts';
import { textMark, type TextMark } from '../../runtime/text-marks.ts';
import { advance, graphemes, KERNING_OFF, type TypeFace } from '../text/shared/glyphs.ts';
import { formatNumber, type Decimals, type NumberFormat } from './format.ts';
import type { MetricFormatProps } from './metric-props.ts';
import { decimalsOf } from './shared-props.ts';

/** Value of a point of the series (the last one without an index). A missing point fails: another point is another fact. */
export function pointValue(series: ResolvedDataSeries, point?: number): number {
  const found = series.points[point ?? series.points.length - 1];
  if (!found) throw new Error(`runtime.render_failed: a série "${series.id}" não tem o ponto ${point}`);
  return found[1];
}

/**
 * Format of a value that counts. `auto` keeps the decimals of the data itself, from the first frame on: the rule by
 * magnitude of the older elements would write 32 cameras as "32,0" and change the decimals halfway.
 */
export function metricFormat(props: MetricFormatProps, value: number): NumberFormat {
  const own = ([0, 1, 2, 3] as const).find((places) => Number(value.toFixed(places)) === value) ?? 3;
  const decimals: Decimals = props.decimals === 'auto' && props.notation === 'plain' ? own : decimalsOf(props.decimals);
  return { locale: props.lang, notation: props.notation, decimals };
}

/** Number and unit apart, because the unit is drawn smaller. */
export function metricText(value: number, format: NumberFormat): string {
  return formatNumber(value, { ...format, unit: undefined });
}

const DIGIT = /\d/;

/** Width of the box of a digit, em: the widest digit of the face. Urbanist has no tabular digits. */
export function digitWidth(face: TypeFace): number {
  return Math.max(...[...'0123456789'].map((digit) => advance(face, digit)));
}

export function metricWidth(face: TypeFace, text: string, size: number): number {
  return graphemes(text).reduce((sum, char) => sum + (DIGIT.test(char) ? digitWidth(face) : advance(face, char)), 0) * size;
}

const UNIT_SCALE = 0.6;

/** `least`: smallest size of the unit, in px, whatever the size of the number. */
export function unitSize(size: number, least = 0): number {
  return Math.max(least, size * UNIT_SCALE);
}

export function unitWidth(face: TypeFace, unit: string | undefined, size: number, least?: number): number {
  return unit === undefined ? 0 : metricWidth(face, `${unit.startsWith('%') ? '' : ' '}${unit}`, unitSize(size, least));
}

export interface MetricProps {
  face: TypeFace;
  fontFamily: string;
  text: string;
  unit?: string;
  size: number;
  /** See unitSize. */
  leastUnit?: number;
  color: string;
  mark: TextMark;
  style?: CSSProperties;
}

/** One line: each digit in a fixed box, so nothing shakes while it counts, and the unit at 60% of the size or at `leastUnit`. */
export function Metric({ face, fontFamily, text, unit, size, leastUnit, color, mark, style }: MetricProps) {
  const box = digitWidth(face) * size;
  return (
    <div {...textMark(mark)} style={{ display: 'flex', alignItems: 'baseline', fontFamily, fontWeight: face.weight, fontSize: size, lineHeight: 1.1, color, whiteSpace: 'pre', ...KERNING_OFF, ...style }}>
      {graphemes(text).map((char, i) => (
        <span key={i} style={DIGIT.test(char) ? { width: box, textAlign: 'center' } : {}}>
          {char}
        </span>
      ))}
      {unit !== undefined && <span style={{ fontSize: unitSize(size, leastUnit) }}>{`${unit.startsWith('%') ? '' : ' '}${unit}`}</span>}
    </div>
  );
}
