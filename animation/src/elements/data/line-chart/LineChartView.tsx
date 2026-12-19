/**
 * Presentational DataLineChart: draws a ChartFrameState inside a plot box of
 * the 1080 × 1920 frame. No hooks that read time: the caller passes the state
 * computed from its own frame, so the element and the DataSound templates
 * draw the same pixels for the same state.
 *
 * Cost notes (software rendering is the fallback path): no SVG blur filters.
 * The glow is a wide translucent under-stroke plus a radial gradient on the
 * head, both cheap to rasterize.
 */

import { useId, type CSSProperties } from 'react';
import { textMark, type TextMark } from '../../../runtime/text-marks.ts';
import { formatNumber, formatX, type NumberFormat, type XFormat } from '../format.ts';
import { niceTicks, pathData, project, type PlotBox } from './math.ts';
import type { ChartFrameState } from './state.ts';

/** Neutral chart ink, fixed in v1 (not brand tokens: the template must draw with any brand). */
export const CHART_INK = {
  grid: '#3A3A3A',
  tickPassed: '#C8C8C8',
  tickFuture: '#5C5C5C',
  /**
   * Axis labels the line has not reached yet. Lighter than the tick stroke
   * because it is text: the layout lint measured #5C5C5C at 2.93:1 on the
   * rendered background (lint.contrast.low). #858585 is the dimmest gray that
   * keeps ≥ 5.0:1 (above the 4.5:1 minimum plus the +0.5 "near" band) while
   * staying clearly dimmer than tickPassed. Do not darken it below that.
   */
  tickLabelFuture: '#858585',
  scaleLabel: '#9C9C9C',
} as const;

/** Minimum safe margins for text (docs/index.html#animacao-lint). */
const TEXT_LEFT = 48;
const TEXT_RIGHT = 1080 - 130;

export interface LineChartViewProps {
  state: ChartFrameState;
  box: PlotBox;
  /** Resolved #RRGGBB. */
  color: string;
  fill: boolean;
  fontFamily: string;
  /** Scale label (top of the Y domain) at the top-left of the plot; null hides it. */
  scaleLabel: { y: number; format: NumberFormat } | null;
  /** Year ticks under the plot; null hides the axis labels. */
  xAxis: { labelY: number; format: XFormat; locale: NumberFormat['locale'] } | null;
  /** Lint marks of the scale label and of the axis labels (src/runtime/text-marks.ts); pixels do not depend on them. */
  marks?: { scale?: TextMark; axis?: TextMark };
}

const ABS: CSSProperties = { position: 'absolute', left: 0, top: 0 };

export function LineChartView({ state, box, color, fill, fontFamily, scaleLabel, xAxis, marks }: LineChartViewProps) {
  // Gradient ids must be valid in url(#…); useId output can contain ':'.
  const uid = `cfdl${useId().replace(/[^a-zA-Z0-9]/g, '')}`;
  const map = project(box, state.xRange, state.domain);
  const pixels = state.vertices.map(([x, y]) => [map.x(x), map.y(y)] as [number, number]);
  const line = pathData(pixels);
  const zeroY = state.domain.min < 0 ? map.y(0) : box.bottom;
  const headPx = pixels[pixels.length - 1];
  const area =
    fill && pixels.length > 1
      ? `${line}L${headPx[0].toFixed(2)} ${zeroY.toFixed(2)}L${pixels[0][0].toFixed(2)} ${zeroY.toFixed(2)}Z`
      : null;
  const ticks = xAxis ? niceTicks(state.xRange.min, state.xRange.max, 5) : [];
  const tickSize = 26;

  return (
    <>
      <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={ABS} aria-hidden="true">
        <defs>
          <linearGradient id={`${uid}a`} x1="0" y1={box.top} x2="0" y2={zeroY} gradientUnits="userSpaceOnUse">
            <stop offset="0" stopColor={color} stopOpacity={0.42} />
            <stop offset="1" stopColor={color} stopOpacity={0.03} />
          </linearGradient>
          <radialGradient id={`${uid}h`}>
            <stop offset="0" stopColor="#FFFFFF" stopOpacity={0.95} />
            <stop offset="0.22" stopColor="#FFFFFF" stopOpacity={0.55} />
            <stop offset="0.45" stopColor={color} stopOpacity={0.45} />
            <stop offset="1" stopColor={color} stopOpacity={0} />
          </radialGradient>
        </defs>
        {/* Top gridline: where the current scale label applies. */}
        <line x1={box.left} y1={box.top} x2={box.right} y2={box.top} stroke={CHART_INK.grid} strokeWidth={3} strokeDasharray="10 14" />
        <line x1={box.left} y1={box.bottom} x2={box.right} y2={box.bottom} stroke={CHART_INK.grid} strokeWidth={3} />
        {state.domain.min < 0 && (
          <line x1={box.left} y1={zeroY} x2={box.right} y2={zeroY} stroke={CHART_INK.grid} strokeWidth={3} strokeDasharray="4 10" />
        )}
        {ticks.map((t) => {
          const x = map.x(t);
          return <line key={t} x1={x} y1={box.bottom} x2={x} y2={box.bottom + 14} stroke={t <= state.head ? CHART_INK.tickPassed : CHART_INK.tickFuture} strokeWidth={3} />;
        })}
        {area && <path d={area} fill={`url(#${uid}a)`} />}
        <path d={line} fill="none" stroke={color} strokeOpacity={0.22} strokeWidth={22} strokeLinejoin="round" strokeLinecap="round" />
        <path d={line} fill="none" stroke={color} strokeWidth={7} strokeLinejoin="round" strokeLinecap="round" />
        <circle cx={headPx[0]} cy={headPx[1]} r={46} fill={`url(#${uid}h)`} />
        <circle cx={headPx[0]} cy={headPx[1]} r={11} fill="#FFFFFF" />
      </svg>
      {scaleLabel && (
        <div
          {...textMark(marks?.scale)}
          style={{
            ...ABS,
            left: Math.max(TEXT_LEFT, box.left),
            top: scaleLabel.y,
            transform: 'translateY(-50%)',
            fontFamily,
            fontSize: 28,
            fontWeight: 600,
            lineHeight: 1,
            color: CHART_INK.scaleLabel,
            fontVariantNumeric: 'tabular-nums',
            whiteSpace: 'nowrap',
          }}
        >
          {formatNumber(state.domain.max, scaleLabel.format)}
        </div>
      )}
      {xAxis &&
        ticks.map((t) => {
          const text = formatX(t, xAxis.format, xAxis.locale);
          // Width estimate from the character count (no text measurement in
          // the frame): keeps the first/last label inside the safe margins.
          const half = (text.length * tickSize * 0.6) / 2;
          const center = Math.min(TEXT_RIGHT - half, Math.max(TEXT_LEFT + half, map.x(t)));
          return (
            <div
              key={t}
              {...textMark(marks?.axis)}
              style={{
                ...ABS,
                left: center,
                top: xAxis.labelY,
                transform: 'translate(-50%, -50%)',
                fontFamily,
                fontSize: tickSize,
                fontWeight: 600,
                lineHeight: 1,
                color: t <= state.head ? CHART_INK.tickPassed : CHART_INK.tickLabelFuture,
                fontVariantNumeric: 'tabular-nums',
                whiteSpace: 'nowrap',
              }}
            >
              {text}
            </div>
          );
        })}
    </>
  );
}
