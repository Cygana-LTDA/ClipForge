import { useDataSeries } from '../../../runtime/data.tsx';
import { useBrand, useFontFamily, useSurface } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { COLUMN } from '../../text/shared/column.ts';
import { useTitleFace } from '../../text/shared/face.ts';
import { countedValue, countProgress } from '../count.ts';
import { Metric, metricFormat, metricText, metricWidth, pointValue, unitWidth } from '../metric.tsx';
import { barShares } from './logic.ts';
import type { BarRevealProps } from './manifest.ts';

const { left: LEFT, width: WIDTH } = COLUMN.left;
const ROW = 156;
const BAR = 44;
const NUMBER = 52;
const GAP = 24;

/** data.bar-reveal v1. */
export function BarReveal({ props }: { props: BarRevealProps }) {
  const frame = useFrame();
  const { motion, gesture } = useBrand();
  const { accent, inkSoft, track } = useSurface();
  const face = useTitleFace();
  const display = useFontFamily('display');
  const body = useFontFamily('body');
  const series = useDataSeries(props.dataRef);
  const { values, shares } = barShares(series, props.labels);
  const cues = useCues(values.length, props.cueWords, gesture.staggerFrames, props.startAt);
  const unit = props.unit ?? series.unit;
  // One format for the group: the value with more decimals decides, so the numbers line up.
  const format = values.map((value) => metricFormat(props, value)).reduce((a, b) => (b.decimals > a.decimals ? b : a));
  // Every track has the same length: the widest number of the group decides it.
  const numberWidth = Math.max(...values.map((value) => metricWidth(face, metricText(value, format), NUMBER) + unitWidth(face, unit, NUMBER)));
  const full = Math.floor(WIDTH - numberWidth - GAP);
  const top = props.y - (ROW * values.length) / 2;
  return (
    <>
      {values.map((_, i) => {
        const progress = countProgress(frame, cues[i], props.frames, motion.enterCurve);
        const strong = i === props.emphasis;
        const color = strong ? accent : inkSoft;
        return (
          <div key={i} style={{ position: 'absolute', left: LEFT, top: top + i * ROW, width: WIDTH, height: ROW }}>
            <div {...textMark({ prop: `/labels/${i}`, place: '/y', maxLines: 1 })} style={{ fontFamily: body, fontWeight: 500, fontSize: 44, lineHeight: '56px', color: inkSoft, whiteSpace: 'nowrap' }}>
              {props.labels[i]}
            </div>
            <div style={{ position: 'absolute', left: 0, top: 68, width: full, height: BAR, background: track }} />
            <div style={{ position: 'absolute', left: 0, top: 68, width: Number((full * shares[i] * progress).toFixed(3)), height: BAR, background: color }} />
            <Metric
              face={face}
              fontFamily={display}
              text={metricText(countedValue(pointValue(series, i), progress), format)}
              unit={unit}
              size={NUMBER}
              color={strong ? accent : inkSoft}
              mark={{ prop: '/dataRef', place: '/y' }}
              style={{ position: 'absolute', left: full + GAP, top: 68 + BAR / 2 - NUMBER * 0.55 }}
            />
          </div>
        );
      })}
      <FullFrameGuard />
    </>
  );
}
