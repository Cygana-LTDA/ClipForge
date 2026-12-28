/**
 * The DataSound metric on the horizontal: title, value and year in a column on the left, the chart on the right, the
 * source under both. MetricView computes the state of the frame, so the same data gives the same proportion, the same
 * counters and the same Sonify in the two formats.
 */
import { formatNumber, formatX, type NumberFormat } from '../../elements/data/format.ts';
import { GhostIconView } from '../../elements/data/ghost-icon/GhostIconView.tsx';
import { LineChartView } from '../../elements/data/line-chart/LineChartView.tsx';
import type { ChartFrameState } from '../../elements/data/line-chart/state.ts';
import { DotsView } from '../../elements/data/pagination-dots/PaginationDots.tsx';
import { FootnoteView } from '../../elements/label/source-footnote/FootnoteView.tsx';
import { footnoteText } from '../../elements/label/source-footnote/text.ts';
import { PillView } from '../../elements/text/pill/PillView.tsx';
import { useTitleFace } from '../../elements/text/shared/face.ts';
import { fitLines } from '../../elements/text/shared/glyphs.ts';
import { GrainView } from '../../elements/texture/grain/GrainView.tsx';
import type { ResolvedDataSeries } from '../../composition/types.ts';
import { useFontFamily } from '../../runtime/environment.tsx';
import { ScreenProvider, useScreen } from '../../runtime/screen.tsx';
import { joinPointer, textMark } from '../../runtime/text-marks.ts';
import { DATA_SOUND_WIDE_LAYOUTS } from './layout.ts';
import { titleLines } from './title.ts';
import { GHOST_OPACITY, GHOST_SIZE, GRAIN, type MetricInks, type MetricViewProps } from './MetricView.tsx';
import { HORIZONTAL_TITLE, SHARED_FIELDS } from './props.ts';

const TITLE_SIZE = { most: 50, least: 40 };
/** The table of advances has no letter spacing: the title is measured in a column this much narrower. */
const TITLE_TRACKING = { em: '0.06em', room: 0.88 };
const VALUE_SIZE = 144;
const UNIT_SIZE = 52;
const YEAR_SIZE = 68;
/** Widest a character of the value gets on average, em (weight 800). */
const VALUE_CHAR = 0.62;
/** Longest counter in compact notation, without the prefix: «99,9 mil» and «99.9M». */
const COMPACT_LENGTH = { 'pt-BR': 8, en: 5 } as const;
const SOURCE = { size: 40, twoLines: 38, oneLineChars: 78 };

/** Size of the value for the longest text it shows in the whole metric, so it never changes while it counts. */
export function wideValueSize(points: ResolvedDataSeries['points'], format: NumberFormat, width: number): number {
  const counting = (format.prefix ?? '').length + (format.notation === 'compact' ? COMPACT_LENGTH[format.locale] : 4);
  const longest = Math.max(counting, ...points.map(([, y]) => formatNumber(y, format).length));
  return Math.min(VALUE_SIZE, Math.floor(width / (longest * VALUE_CHAR)));
}

interface WideMetricProps extends Omit<MetricViewProps, 'durationInFrames'> {
  series: ResolvedDataSeries;
  state: ChartFrameState;
  valueFormat: NumberFormat;
  color: string;
  inks: MetricInks;
}

export function WideMetric({ metric, shared, page, frame, absoluteFrame, propBase, repaintIcon, settled, series, state, valueFormat, color, inks }: WideMetricProps) {
  const { width, height } = useScreen();
  const face = useTitleFace();
  const display = useFontFamily('display');
  const body = useFontFamily('body');
  const zones = DATA_SOUND_WIDE_LAYOUTS[shared.layout];
  const { plot, columnWidth } = zones;
  const plotCenter = (plot.left + plot.right) / 2;
  const metricProp = (field: string) => joinPointer(propBase, field);

  const title = (metric.title ?? series.label).toUpperCase();
  const fitted = settled ? titleLines(face, title, { width: columnWidth * TITLE_TRACKING.room, maxLines: HORIZONTAL_TITLE.maxLines, ...TITLE_SIZE }) : null;
  const titleSize = fitted?.size ?? fitLines(face, title.split(/\s+/u), columnWidth * TITLE_TRACKING.room, HORIZONTAL_TITLE.maxLines, TITLE_SIZE.most, TITLE_SIZE.least);
  // A word goes under the number, which then stays big; «%» is part of the number.
  const unitBelow = valueFormat.unit !== undefined && !valueFormat.unit.startsWith('%') ? valueFormat.unit : undefined;
  const numberFormat = unitBelow === undefined ? valueFormat : { ...valueFormat, unit: undefined };
  const source = footnoteText(series.source, shared.lang);
  const steady = { fontFamily: display, lineHeight: 1, fontVariantNumeric: 'tabular-nums', whiteSpace: 'nowrap' } as const;

  return (
    <div style={{ position: 'absolute', inset: 0, background: inks.background, overflow: 'hidden' }}>
      {metric.icon !== 'none' && (
        <GhostIconView
          key={repaintIcon ? absoluteFrame : undefined}
          icon={metric.icon}
          x={plotCenter}
          y={(plot.top + plot.bottom) / 2}
          size={GHOST_SIZE}
          color={metric.ghostTint === 'metric' ? color : inks.ghost}
          opacity={GHOST_OPACITY[metric.ghostTint]}
          strokeWidth={6}
        />
      )}
      <LineChartView
        state={state}
        frame={absoluteFrame}
        box={plot}
        color={color}
        fill={metric.fill}
        fontFamily={body}
        scaleLabel={{ y: zones.scaleLabelY, format: { locale: shared.lang, notation: metric.notation, decimals: 'auto', prefix: metric.prefix } }}
        xAxis={{ labelY: zones.axisLabelY, format: shared.xFormat, locale: shared.lang }}
        marks={{ scale: { prop: metricProp('notation'), place: '/layout', role: 'secondary' }, axis: { prop: '/xFormat', place: '/layout', role: 'secondary' } }}
        ink={inks.chart}
        wideDigits={settled}
      />
      {/* The pill centers itself on the vertical screen: it is drawn on one, moved to the left edge. */}
      <div style={{ position: 'absolute', left: zones.left + zones.pillWidth / 2 - 540, top: 0, width: 1080, height }}>
        <ScreenProvider width={1080} height={1920}>
          <PillView text={shared.pillText} icon={shared.pillIcon} y={zones.pillY} width={zones.pillWidth} height={zones.pillHeight} background={inks.pill.fill} textColor={inks.pill.ink} fontFamily={display} mark={{ prop: '/pillText', maxLines: SHARED_FIELDS.pillText.maxLines }} />
        </ScreenProvider>
      </div>
      {page && page.count > 1 && <DotsView count={page.count} active={page.index} frame={frame} x={plotCenter} y={zones.dotsY} color={color} inactiveColor={inks.dots} />}
      <div style={{ position: 'absolute', left: zones.left, top: zones.columnTop, width: columnWidth, height: zones.columnBottom - zones.columnTop, display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
        <div {...textMark({ prop: metricProp('title'), place: '/layout', maxLines: HORIZONTAL_TITLE.maxLines })} style={{ color, fontFamily: display, fontSize: titleSize, fontWeight: 700, letterSpacing: TITLE_TRACKING.em, lineHeight: 1.15, overflowWrap: 'anywhere' }}>
          {fitted ? fitted.lines.map((line, i) => <div key={i}>{line} </div>) : title}
        </div>
        <div {...textMark({ prop: metricProp('dataRef'), place: '/layout' })} style={{ ...steady, marginTop: 30, color: inks.value, fontSize: wideValueSize(series.points, numberFormat, columnWidth), fontWeight: 800 }}>
          {formatNumber(state.value, numberFormat)}
        </div>
        {unitBelow !== undefined && (
          <div {...textMark({ prop: metricProp('unit'), place: '/layout' })} style={{ ...steady, marginTop: 8, color: inks.value, fontSize: UNIT_SIZE, fontWeight: 600 }}>
            {unitBelow}
          </div>
        )}
        <div {...textMark({ prop: '/xFormat', place: '/layout' })} style={{ ...steady, marginTop: 26, color, fontSize: YEAR_SIZE, fontWeight: 600 }}>
          {formatX(state.head, shared.xFormat, shared.lang)}
        </div>
      </div>
      {shared.showSource && (
        <div style={{ position: 'absolute', left: 0, top: 0, width, height }}>
          <ScreenProvider width={1080} height={1920}>
            <FootnoteView text={source} top={zones.sourceTop} size={source.length <= SOURCE.oneLineChars ? SOURCE.size : SOURCE.twoLines} color={inks.source} fontFamily={body} mark={{ prop: metricProp('dataRef'), place: '/layout', role: 'secondary' }} />
          </ScreenProvider>
        </div>
      )}
      {shared.grain && <GrainView seed={GRAIN.seed} frame={absoluteFrame} opacity={GRAIN.opacity} grainSize={GRAIN.grainSize} />}
    </div>
  );
}
