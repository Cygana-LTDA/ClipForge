/**
 * One DataSound metric (docs/index.html#animacao-catalogo), drawn from its own
 * frame. Shared by `data-sound.metric` (one scene per metric) and
 * `data-sound.sequence` (perItem, many metrics in one scene), so both give
 * the same pixels for the same metric and local frame.
 *
 * Behaviour per metric:
 * 1. it starts from scratch on its first frame (the caller remounts it: hard
 *    cut, new color, new ghost icon, chart and counters reset);
 * 2. the line draws left to right with linear time in x, pulled by a glowing
 *    white head;
 * 3. Y is fixed for the whole metric (`yScale` `fixed`, default: the line
 *    starts at its real height and reaches the top at the series peak) or
 *    rescales so the visible peak reaches the top (`rescale`); the scale is
 *    printed at the top-left of the chart;
 * 4. year and value counters read the head, so they follow the line;
 * 5. the line reaches the right edge HOLD_FRAMES before the end, then the
 *    next metric cuts in.
 * No intro: pill, title, value and the first point are on screen at frame 0
 * (hook rule: text on the first frame).
 */

import { DotsView } from '../../elements/data/pagination-dots/PaginationDots.tsx';
import { formatNumber, formatX, type NumberFormat } from '../../elements/data/format.ts';
import { GhostIconView } from '../../elements/data/ghost-icon/GhostIconView.tsx';
import { CHART_INK, chartInk } from '../../elements/data/line-chart/ink.ts';
import { LineChartView } from '../../elements/data/line-chart/LineChartView.tsx';
import { chartFrameState } from '../../elements/data/line-chart/state.ts';
import { NumberText } from '../../elements/data/number-ticker/NumberTicker.tsx';
import { curveOf, numberFormatOf } from '../../elements/data/shared-props.ts';
import { useDataSeries } from '../../runtime/data.tsx';
import { FootnoteView } from '../../elements/label/source-footnote/FootnoteView.tsx';
import { footnoteText } from '../../elements/label/source-footnote/text.ts';
import { PillView } from '../../elements/text/pill/PillView.tsx';
import { GrainView } from '../../elements/texture/grain/GrainView.tsx';
import type { ResolvedSurface } from '../../brand/surfaces.ts';
import { useFillOn } from '../../elements/text-on.ts';
import { useFontFamily, useSurface } from '../../runtime/environment.tsx';
import { useScreen } from '../../runtime/screen.tsx';
import { joinPointer, textMark } from '../../runtime/text-marks.ts';
import { useTitleFace } from '../../elements/text/shared/face.ts';
import { DATA_SOUND_LAYOUTS, DATA_SOUND_LAYOUTS_V4 } from './layout.ts';
import { titleLines } from './title.ts';
import { WideMetric } from './WideMetric.tsx';
import { METRIC_FIELDS, SHARED_FIELDS, type MetricProps, type SharedProps } from './props.ts';

// Visual constants of data-sound.*, on `dark`: changing any of them changes the
// frames of existing revisions (needs a new version of both templates).
// HOLD_FRAMES lives in timing.ts because the Sonify score uses it too.
export { HOLD_FRAMES } from './timing.ts';
import { HOLD_FRAMES } from './timing.ts';
const DARK = { background: '#000000', ghost: '#8C8C8C', value: '#FFFFFF', pill: { fill: '#FFFFFF', ink: '#000000' }, dots: '#4A4A4A', source: '#8A8A8A', chart: CHART_INK };

export type MetricInks = typeof DARK;

/** The same roles in the inks of a surface of the brand. */
function inksOf(surface: ResolvedSurface): typeof DARK {
  if (surface.name === 'dark') return DARK;
  const { ground, ink, inkSoft, track } = surface;
  const chart = chartInk(surface);
  return { background: ground, ghost: inkSoft, value: ink, pill: { fill: ink, ink: ground }, dots: track, source: chart.scaleLabel, chart };
}
export const GHOST_OPACITY = { metric: 0.2, gray: 0.16 } as const;
export const GHOST_SIZE = 324; // 30% of 1080
export const GRAIN = { seed: 84, opacity: 0.06, grainSize: 2 } as const;
const YEAR_SIZE = 40;
const TITLE_BOX = { left: 130, right: 130 } as const;
/** From v4 on: what the conservative margins leave around x 540, less the letter spacing, which the glyph table does not count. */
const TITLE_ROOM = { width: 680 * 0.8, maxLines: 2, most: 38, least: 30 } as const;

/** Title size by length: short titles read bigger (still "caixa alta pequena"). */
export function titleFontSize(title: string): number {
  const length = [...title].length;
  return length <= 24 ? 38 : length <= 36 ? 34 : 30;
}

/**
 * Value size from the longest string the counter will show (first, last and
 * peak values), so the size never changes while it counts. Width budget is
 * the 820 px text box (130 px from each side).
 */
export function valueFontSize(texts: readonly string[]): number {
  const longest = Math.max(...texts.map((t) => [...t].length));
  if (longest <= 9) return 92;
  if (longest <= 12) return 80;
  if (longest <= 16) return 64;
  return 52;
}

export interface MetricViewProps {
  metric: MetricProps;
  shared: SharedProps;
  /** 0-based page and count; null hides the dots. */
  page: { index: number; count: number } | null;
  frame: number;
  durationInFrames: number;
  /** Document frame, for grain continuity across cuts. */
  absoluteFrame: number;
  /**
   * Pointer of this metric's fields inside the scene props: '' in data-sound.metric,
   * '/metrics/k' in data-sound.sequence. Only for the lint marks; no pixel depends on it.
   */
  propBase: string;
  /**
   * Keys the ghost icon by the absolute frame, so Chromium re-rasters it on
   * every frame (data-sound.* v2 only, 15/12/2026). In the `safe` layout the
   * static icon (an SVG with CSS opacity) was rasterized from the previous
   * frame's cache: frame 120 of the demo differed by seek order (42 px, up to
   * 4 levels, the golden double render). Re-keying makes both seek orders draw
   * the fresh raster. v1 passes false so its saved revisions keep their frames.
   */
  repaintIcon?: boolean;
  /** From v4 on: the lines of the title are balanced, and the zones of `safe` stay inside the conservative margins. */
  settled?: boolean;
}

export function MetricView({ metric, shared, page, frame, durationInFrames, absoluteFrame, propBase, repaintIcon = false, settled = false }: MetricViewProps) {
  const series = useDataSeries(metric.dataRef);
  const color = useFillOn(metric.color);
  const inks = inksOf(useSurface());
  const display = useFontFamily('display');
  const body = useFontFamily('body');
  const face = useTitleFace();
  const { horizontal } = useScreen();
  const zones = (settled ? DATA_SOUND_LAYOUTS_V4 : DATA_SOUND_LAYOUTS)[shared.layout];
  const curve = curveOf(metric.curve, series.curve);
  const state = chartFrameState(series.points, curve, frame, durationInFrames, HOLD_FRAMES, shared.yScale);

  const valueFormat: NumberFormat = numberFormatOf({ ...metric, lang: shared.lang });
  if (horizontal) {
    return <WideMetric {...{ metric, shared, page, frame, absoluteFrame, propBase, repaintIcon, settled, series, state, valueFormat, color, inks }} />;
  }
  const points = series.points;
  const peak = points.reduce((best, p) => (Math.abs(p[1]) > Math.abs(best) ? p[1] : best), points[0][1]);
  const valueSize = valueFontSize([points[0][1], points[points.length - 1][1], peak].map((v) => formatNumber(v, valueFormat)));
  const title = (metric.title ?? series.label).toUpperCase();
  const fitted = settled ? titleLines(face, title, TITLE_ROOM) : null;
  const chartCenterY = (zones.chartTop + zones.chartBottom) / 2;
  // Lint marks (src/runtime/text-marks.ts): every zone below the pill moves with `layout`, so it is the place pointer.
  const metricProp = (field: string) => joinPointer(propBase, field);

  return (
    <div style={{ position: 'absolute', inset: 0, background: inks.background, overflow: 'hidden' }}>
      {metric.icon !== 'none' && (
        <GhostIconView
          key={repaintIcon ? absoluteFrame : undefined}
          icon={metric.icon}
          x={540}
          y={chartCenterY}
          size={GHOST_SIZE}
          color={metric.ghostTint === 'metric' ? color : inks.ghost}
          opacity={GHOST_OPACITY[metric.ghostTint]}
          strokeWidth={6}
        />
      )}
      <LineChartView
        state={state}
        frame={absoluteFrame}
        box={zones.plot}
        color={color}
        fill={metric.fill}
        fontFamily={body}
        scaleLabel={{ y: zones.scaleLabelY, format: { locale: shared.lang, notation: metric.notation, decimals: 'auto', prefix: metric.prefix } }}
        xAxis={{ labelY: zones.axisLabelY, format: shared.xFormat, locale: shared.lang }}
        marks={{ scale: { prop: metricProp('notation'), place: '/layout', role: 'secondary' }, axis: { prop: '/xFormat', place: '/layout', role: 'secondary' } }}
        ink={inks.chart}
        wideDigits={settled}
      />
      <PillView text={shared.pillText} icon={shared.pillIcon} y={zones.pillY} width={zones.pillWidth} height={zones.pillHeight} background={inks.pill.fill} textColor={inks.pill.ink} fontFamily={display} mark={{ prop: '/pillText', maxLines: SHARED_FIELDS.pillText.maxLines }} />
      <div
        {...textMark({ prop: metricProp('title'), place: '/layout', maxLines: METRIC_FIELDS.title.maxLines })}
        style={{
          position: 'absolute',
          left: TITLE_BOX.left,
          right: TITLE_BOX.right,
          top: zones.titleY,
          transform: 'translateY(-50%)',
          color,
          fontFamily: display,
          fontSize: fitted?.size ?? titleFontSize(title),
          fontWeight: 700,
          letterSpacing: '0.12em',
          lineHeight: 1.15,
          textAlign: 'center',
          overflowWrap: 'anywhere',
        }}
      >
        {fitted ? fitted.lines.map((line, i) => <div key={i}>{line} </div>) : title}
      </div>
      {page && page.count > 1 && <DotsView count={page.count} active={page.index} frame={frame} x={540} y={zones.dotsY} color={color} inactiveColor={inks.dots} />}
      <NumberText text={formatX(state.head, shared.xFormat, shared.lang)} x={540} y={zones.yearY} size={YEAR_SIZE} color={color} fontFamily={display} weight={600} mark={{ prop: '/xFormat', place: '/layout' }} />
      <NumberText text={formatNumber(state.value, valueFormat)} x={540} y={zones.valueY} size={valueSize} color={inks.value} fontFamily={display} weight={800} mark={{ prop: metricProp('dataRef'), place: '/layout' }} />
      {shared.showSource && <FootnoteView text={footnoteText(series.source, shared.lang)} top={zones.sourceTop} size={24} color={inks.source} fontFamily={body} mark={{ prop: metricProp('dataRef'), place: '/layout', role: 'secondary' }} />}
      {shared.grain && <GrainView seed={GRAIN.seed} frame={absoluteFrame} opacity={GRAIN.opacity} grainSize={GRAIN.grainSize} />}
    </div>
  );
}

