import { useFontFamily, useSurface } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { useFillOn } from '../../text-on.ts';
import { curveOf } from '../shared-props.ts';
import { useDataSeries } from '../../../runtime/data.tsx';
import { CHART_INK, chartInk, type ChartInk } from './ink.ts';
import { LineChartView } from './LineChartView.tsx';
import type { LineChartProps } from './manifest.ts';
import { chartFrameState } from './state.ts';

const CHART_MARKS = { scale: { prop: '/notation', place: '/plotTop', role: 'secondary' }, axis: { prop: '/xFormat', place: '/plotBottom', role: 'secondary' } } as const;

/** Draws over the whole layer; every value is a function of the layer frame. */
function Chart({ props, ink, wideDigits }: { props: LineChartProps; ink: ChartInk; wideDigits?: boolean }) {
  const { frame, durationInFrames } = useFrameInfo();
  const series = useDataSeries(props.dataRef);
  const color = useFillOn(props.color);
  const family = useFontFamily('body');
  const curve = curveOf(props.curve, series.curve);
  const state = chartFrameState(series.points, curve, frame, durationInFrames, props.holdFrames, props.yScale);
  const box = { left: props.plotLeft, right: props.plotRight, top: props.plotTop, bottom: props.plotBottom };
  return (
    <LineChartView
      state={state}
      frame={frame}
      box={box}
      color={color}
      fill={props.fill}
      fontFamily={family}
      scaleLabel={props.showScale ? { y: props.plotTop - 40, format: { locale: props.lang, notation: props.notation, decimals: 'auto' } } : null}
      xAxis={props.showXAxis ? { labelY: props.plotBottom + 44, format: props.xFormat, locale: props.lang } : null}
      marks={CHART_MARKS}
      grid={props.showGrid}
      ink={ink}
      wideDigits={wideDigits}
    />
  );
}

/** data.line-chart v1. */
export function DataLineChart({ props }: { props: LineChartProps }) {
  return <Chart props={props} ink={CHART_INK} />;
}

/** data.line-chart v2: line, axis and head in the inks of the ground. */
export function DataLineChartV2({ props }: { props: LineChartProps }) {
  return <Chart props={props} ink={chartInk(useSurface())} />;
}

/** data.line-chart v3: v2 that may leave the grid out, and whose last year stays inside the margin. */
export function DataLineChartV3({ props }: { props: LineChartProps }) {
  return <Chart props={props} ink={chartInk(useSurface())} wideDigits />;
}
