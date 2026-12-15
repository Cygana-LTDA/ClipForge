import type { CSSProperties } from 'react';
import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { textMark, type TextMark } from '../../../runtime/text-marks.ts';
import { Easing, type EasingFn } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import { formatNumber, type NumberFormat } from '../format.ts';
import { numberFormatOf } from '../shared-props.ts';
import type { NumberTickerProps } from './manifest.ts';

const EASINGS: Record<NumberTickerProps['easing'], EasingFn | undefined> = {
  linear: undefined,
  easeOut: Easing.out(Easing.cubic),
  easeInOut: Easing.inOut(Easing.cubic),
};

/** Value of the ticker at a frame (pure; exported for tests). */
export function tickerValue(props: Pick<NumberTickerProps, 'from' | 'to' | 'easing' | 'holdFrames'>, frame: number, durationInFrames: number): number {
  const end = Math.max(1, durationInFrames - 1 - props.holdFrames);
  return interpolate(frame, [0, end], [props.from, props.to], { easing: EASINGS[props.easing] });
}

/** Presentational number, centered on (x, y). Used by the DataSound value counter too. */
export function NumberText({ text, x, y, size, color, fontFamily, weight = 800, style, mark }: { text: string; x: number; y: number; size: number; color: string; fontFamily: string; weight?: number; style?: CSSProperties; mark?: TextMark }) {
  return (
    <div
      {...textMark(mark)}
      style={{
        position: 'absolute',
        left: x,
        top: y,
        transform: 'translate(-50%, -50%)',
        fontFamily,
        fontSize: size,
        fontWeight: weight,
        lineHeight: 1,
        color,
        // Tabular digits keep the width steady while the value counts.
        fontVariantNumeric: 'tabular-nums',
        whiteSpace: 'nowrap',
        ...style,
      }}
    >
      {text}
    </div>
  );
}

/** data.number-ticker v1. */
export function NumberTicker({ props }: { props: NumberTickerProps }) {
  const { frame, durationInFrames } = useFrameInfo();
  const color = useColor(props.color);
  const family = useFontFamily('display');
  const format: NumberFormat = numberFormatOf(props);
  return <NumberText text={formatNumber(tickerValue(props, frame, durationInFrames), format)} x={props.x} y={props.y} size={props.size} color={color} fontFamily={family} mark={{ prop: '/to' }} />;
}
