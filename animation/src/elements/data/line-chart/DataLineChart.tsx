import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { curveOf } from '../shared-props.ts';
import { useDataSeries } from '../../../runtime/data.tsx';
import { LineChartView } from './LineChartView.tsx';
import type { LineChartProps } from './manifest.ts';
import { chartFrameState } from './state.ts';

const CHART_MARKS = { scale: { prop: '/notation', place: '/plotTop', role: 'secondary' }, axis: { prop: '/xFormat', place: '/plotBottom', role: 'secondary' } } as const;

/** data.line-chart v1 — draws over the whole layer; every value is a function of the layer frame. */
export function DataLineChart({ props }: { props: LineChartProps }) {
  const { frame, durationInFrames } = useFrameInfo();
  const series = useDataSeries(props.dataRef);
  const color = useColor(props.color);
  const family = useFontFamily('body');
  const curve = curveOf(props.curve, series.curve);
  const state = chartFrameState(series.points, curve, frame, durationInFrames, props.holdFrames, props.yScale);
  const box = { left: props.plotLeft, right: props.plotRight, top: props.plotTop, bottom: props.plotBottom };
  return (
    <LineChartView
      state={state}
      box={box}
      color={color}
      fill={props.fill}
      fontFamily={family}
      scaleLabel={props.showScale ? { y: props.plotTop - 40, format: { locale: props.lang, notation: props.notation, decimals: 'auto' } } : null}
      xAxis={props.showXAxis ? { labelY: props.plotBottom + 44, format: props.xFormat, locale: props.lang } : null}
      marks={CHART_MARKS}
    />
  );
}
