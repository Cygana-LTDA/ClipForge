import { useDataSeries } from '../../../runtime/data.tsx';
import { useBrand, useFontFamily, useSurface } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { COLUMN } from '../../text/shared/column.ts';
import { useTitleFace } from '../../text/shared/face.ts';
import { fitSize, textWidth } from '../../text/shared/glyphs.ts';
import { countedValue, countProgress } from '../count.ts';
import { Metric, metricFormat, metricText, metricWidth, pointValue, unitWidth } from '../metric.tsx';
import { barShares, wideRows } from './logic.ts';
import type { BarRevealProps } from './manifest.ts';

const GAP = 24;
/** Vertical: the label above its bar. */
const STACKED = { ...COLUMN.left, row: 156, bar: 44, number: 52, label: 44, labelLine: 56, barLeft: 0, barTop: 68 };
const LABEL_MAX = 620;
const LABEL_GAP = 40;
/** Horizontal: the unit is a text of support, and 60% of these numbers would be 34 to 38 px. */
const LEAST_UNIT = 40;

/** data.bar-reveal v1 and v2 (`max`). */
export function BarReveal({ props }: { props: BarRevealProps }) {
  const frame = useFrame();
  const { motion, gesture } = useBrand();
  const { accent, inkSoft, track } = useSurface();
  const face = useTitleFace();
  const display = useFontFamily('display');
  const body = useFontFamily('body');
  const series = useDataSeries(props.dataRef);
  const { values, shares } = barShares(series, props.labels, props.max);
  const cues = useCues(values.length, props.cueWords, gesture.staggerFrames, props.startAt);
  const unit = props.unit ?? series.unit;
  // One format for the group: the value with more decimals decides, so the numbers line up.
  const format = values.map((value) => metricFormat(props, value)).reduce((a, b) => (b.decimals > a.decimals ? b : a));
  const { horizontal, textArea } = useScreen();
  /** Horizontal: the label beside its bar, in a column as wide as the longest one. The title face, heavier, never measures less than the body. */
  const sideBySide = () => {
    const rows = wideRows(values.length);
    const label = Math.min(...props.labels.map((text) => fitSize(face, text, LABEL_MAX, 48)));
    const column = Math.ceil(Math.max(...props.labels.map((text) => textWidth(face, text, label))));
    return { left: textArea.left, width: textArea.right - textArea.left, ...rows, label, labelLine: rows.row, barLeft: column + LABEL_GAP, barTop: (rows.row - rows.bar) / 2 };
  };
  const { left, width, row, bar, number, label, labelLine, barLeft, barTop } = horizontal ? sideBySide() : STACKED;
  const leastUnit = horizontal ? LEAST_UNIT : undefined;
  // Every track has the same length: the widest number of the group decides it.
  const numberWidth = Math.max(...values.map((value) => metricWidth(face, metricText(value, format), number) + unitWidth(face, unit, number, leastUnit)));
  const full = Math.floor(width - barLeft - numberWidth - GAP);
  const top = props.y - (row * values.length) / 2;
  return (
    <>
      {values.map((_, i) => {
        const progress = countProgress(frame, cues[i], props.frames, motion.enterCurve);
        const strong = i === props.emphasis;
        const color = strong ? accent : inkSoft;
        return (
          <div key={i} style={{ position: 'absolute', left, top: top + i * row, width, height: row }}>
            <div {...textMark({ prop: `/labels/${i}`, place: '/y', maxLines: 1 })} style={{ fontFamily: body, fontWeight: 500, fontSize: label, lineHeight: `${labelLine}px`, color: inkSoft, whiteSpace: 'nowrap' }}>
              {props.labels[i]}
            </div>
            <div style={{ position: 'absolute', left: barLeft, top: barTop, width: full, height: bar, background: track }} />
            <div style={{ position: 'absolute', left: barLeft, top: barTop, width: Number((full * shares[i] * progress).toFixed(3)), height: bar, background: color }} />
            <Metric
              face={face}
              fontFamily={display}
              text={metricText(countedValue(pointValue(series, i), progress), format)}
              unit={unit}
              size={number}
              leastUnit={leastUnit}
              color={strong ? accent : inkSoft}
              mark={{ prop: '/dataRef', place: '/y' }}
              style={{ position: 'absolute', left: barLeft + full + GAP, top: barTop + bar / 2 - number * 0.55 }}
            />
          </div>
        );
      })}
      <FullFrameGuard />
    </>
  );
}
