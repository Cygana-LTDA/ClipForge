/**
 * Presentational DataLineChart: draws a ChartFrameState inside a plot box of
 * the frame of the document. No hooks that read time: the caller passes the state
 * computed from its own frame, so the element and the DataSound templates
 * draw the same pixels for the same state.
 *
 * Cost notes (software rendering is the fallback path): no SVG blur filters.
 * The glow is a wide translucent under-stroke plus a radial gradient on the
 * head, both cheap to rasterize.
 */

import { useId, type CSSProperties } from 'react';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark, type TextMark } from '../../../runtime/text-marks.ts';
import { repaintKey } from '../../text/shared/repaint.ts';
import { formatNumber, formatX, type NumberFormat, type XFormat } from '../format.ts';
import { CHART_INK, type ChartInk } from './ink.ts';
import { niceTicks, pathData, project, type PlotBox } from './math.ts';
import type { ChartFrameState } from './state.ts';

/** Minimum safe margins for text (docs/index.html#animacao-lint). */
const VERTICAL = { textLeft: 48, textRight: 1080 - 130, tickSize: 26, scaleSize: 28, tickLength: 14, glowWidth: 22, lineWidth: 7, halo: 46, head: 11 };
/** Bigger labels and a stronger line: the horizontal is seen smaller. */
const HORIZONTAL = { tickSize: 40, scaleSize: 40, tickLength: 16, glowWidth: 28, lineWidth: 9, halo: 58, head: 14 };
/** Room of one label of the axis in the horizontal, px. */
const TICK_ROOM = 210;

export interface LineChartViewProps {
  state: ChartFrameState;
  /** Frame being drawn; the horizontal paints the chart anew in each one. */
  frame: number;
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
  /** Without it, the ink of v1. */
  ink?: ChartInk;
  /** The lines of the plot (top, base, zero and the ticks); the axis labels are not part of them. */
  grid?: boolean;
  /** Room of the widest digits of the brand fonts for the first and the last label; without it, the last one passes the margin by a pixel, as it always did. */
  wideDigits?: boolean;
}

const ABS: CSSProperties = { position: 'absolute', left: 0, top: 0 };

export function LineChartView({ state, frame, box, color, fill, fontFamily, scaleLabel, xAxis, marks, ink = CHART_INK, grid = true, wideDigits = false }: LineChartViewProps) {
  // Gradient ids must be valid in url(#…); useId output can contain ':'.
  const uid = `cfdl${useId().replace(/[^a-zA-Z0-9]/g, '')}`;
  const { width, height, horizontal, textArea } = useScreen();
  const { textLeft, textRight, tickSize, scaleSize, tickLength, glowWidth, lineWidth, halo, head } = horizontal ? { ...HORIZONTAL, textLeft: textArea.left, textRight: textArea.right } : VERTICAL;
  const map = project(box, state.xRange, state.domain);
  const pixels = state.vertices.map(([x, y]) => [map.x(x), map.y(y)] as [number, number]);
  const line = pathData(pixels);
  const zeroY = state.domain.min < 0 ? map.y(0) : box.bottom;
  const headPx = pixels[pixels.length - 1];
  const area =
    fill && pixels.length > 1
      ? `${line}L${headPx[0].toFixed(2)} ${zeroY.toFixed(2)}L${pixels[0][0].toFixed(2)} ${zeroY.toFixed(2)}Z`
      : null;
  const ticks = xAxis ? niceTicks(state.xRange.min, state.xRange.max, horizontal ? Math.max(2, Math.round((box.right - box.left) / TICK_ROOM)) : 5) : [];

  // Also while the chart is at rest: what is drawn under it (the ghost icon) still changes, and would repaint part of it.
  const pose = repaintKey(horizontal, frame);
  return (
    <>
      <svg key={pose} width={width} height={height} viewBox={`0 0 ${width} ${height}`} style={ABS} aria-hidden="true">
        <defs>
          <linearGradient id={`${uid}a`} x1="0" y1={box.top} x2="0" y2={zeroY} gradientUnits="userSpaceOnUse">
            <stop offset="0" stopColor={color} stopOpacity={0.42} />
            <stop offset="1" stopColor={color} stopOpacity={0.03} />
          </linearGradient>
          <radialGradient id={`${uid}h`}>
            <stop offset="0" stopColor={ink.head} stopOpacity={0.95} />
            <stop offset="0.22" stopColor={ink.head} stopOpacity={0.55} />
            <stop offset="0.45" stopColor={color} stopOpacity={0.45} />
            <stop offset="1" stopColor={color} stopOpacity={0} />
          </radialGradient>
        </defs>
        {/* Top gridline: where the current scale label applies. */}
        {grid && <line x1={box.left} y1={box.top} x2={box.right} y2={box.top} stroke={ink.grid} strokeWidth={3} strokeDasharray="10 14" />}
        {grid && <line x1={box.left} y1={box.bottom} x2={box.right} y2={box.bottom} stroke={ink.grid} strokeWidth={3} />}
        {grid && state.domain.min < 0 && (
          <line x1={box.left} y1={zeroY} x2={box.right} y2={zeroY} stroke={ink.grid} strokeWidth={3} strokeDasharray="4 10" />
        )}
        {(grid ? ticks : []).map((t) => {
          const x = map.x(t);
          return <line key={t} x1={x} y1={box.bottom} x2={x} y2={box.bottom + tickLength} stroke={t <= state.head ? ink.tickPassed : ink.tickFuture} strokeWidth={3} />;
        })}
        {area && <path d={area} fill={`url(#${uid}a)`} />}
        <path d={line} fill="none" stroke={color} strokeOpacity={0.22} strokeWidth={glowWidth} strokeLinejoin="round" strokeLinecap="round" />
        <path d={line} fill="none" stroke={color} strokeWidth={lineWidth} strokeLinejoin="round" strokeLinecap="round" />
        <circle cx={headPx[0]} cy={headPx[1]} r={halo} fill={`url(#${uid}h)`} />
        <circle cx={headPx[0]} cy={headPx[1]} r={head} fill={ink.head} />
      </svg>
      {scaleLabel && (
        <div
          key={pose && `scale|${pose}`}
          {...textMark(marks?.scale)}
          style={{
            ...ABS,
            left: Math.max(textLeft, box.left),
            top: scaleLabel.y,
            transform: 'translateY(-50%)',
            fontFamily,
            fontSize: scaleSize,
            fontWeight: 600,
            lineHeight: 1,
            color: ink.scaleLabel,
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
          const half = (text.length * tickSize * (wideDigits ? 0.66 : 0.6)) / 2;
          const center = Math.min(textRight - half, Math.max(textLeft + half, map.x(t)));
          return (
            <div
              key={repaintKey(horizontal, t, frame) ?? t}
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
                color: t <= state.head ? ink.tickPassed : ink.tickLabelFuture,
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
