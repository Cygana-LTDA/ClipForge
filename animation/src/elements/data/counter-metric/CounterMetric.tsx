import { useDataSeries } from '../../../runtime/data.tsx';
import { useBrand, useColor, useFontFamily, useSurface } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { COLUMN } from '../../text/shared/column.ts';
import { useTitleFace } from '../../text/shared/face.ts';
import { countedValue, countProgress } from '../count.ts';
import { Metric, metricFormat, metricText, metricWidth, pointValue, unitWidth } from '../metric.tsx';
import { counterMetricEntry, type CounterMetricProps } from './manifest.ts';

const STACKED = { ...COLUMN.center, line: 6, lineGap: 24, labelGap: 32, label: 48 };
/** The same reading, wide enough for the label to stay in one line. */
const WIDE = { left: 240, width: 1440, line: 8, lineGap: 28, labelGap: 36, label: 64 };

/** data.counter-metric v1. */
export function CounterMetric({ props }: { props: CounterMetricProps }) {
  const frame = useFrame();
  const { left, width, line, lineGap, labelGap, label } = useScreen().horizontal ? WIDE : STACKED;
  const { motion } = useBrand();
  const surface = useSurface();
  const face = useTitleFace();
  const family = useFontFamily('display');
  const body = useFontFamily('body');
  const series = useDataSeries(props.dataRef);
  const color = useColor(props.color ?? surface.ink);
  const [start] = useCues(1, props.cueWord === undefined ? undefined : [props.cueWord], 0, props.startAt);
  const progress = countProgress(frame, start, props.frames, motion.enterCurve);
  const value = pointValue(series, props.point);
  const unit = props.unit ?? series.unit;
  const format = metricFormat(props, value);
  // The size comes from the final number, the widest one, so it does not change while it counts.
  const unitSize = metricWidth(face, metricText(value, format), 1) + unitWidth(face, unit, 1);
  const size = Math.min(props.size, Math.floor(width / unitSize));
  return (
    <>
      <div style={{ position: 'absolute', left, top: props.y - size * 0.55, width, display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
        <Metric face={face} fontFamily={family} text={metricText(countedValue(value, progress), format)} unit={unit} size={size} color={color} mark={{ prop: '/dataRef', place: '/y' }} />
        {props.line && (
          <div style={{ position: 'relative', width, height: line, marginTop: lineGap, background: surface.track }}>
            <div style={{ position: 'absolute', left: 0, top: 0, height: line, width: Number((width * progress).toFixed(3)), background: surface.outline }} />
          </div>
        )}
        <div {...textMark({ prop: '/label', place: '/y', maxLines: counterMetricEntry.props.label.maxLines })} style={{ marginTop: labelGap, fontFamily: body, fontWeight: 500, fontSize: label, lineHeight: 1.2, color: surface.inkSoft, textAlign: 'center', whiteSpace: 'pre-wrap' }}>
          {props.label}
        </div>
      </div>
      <FullFrameGuard />
    </>
  );
}
