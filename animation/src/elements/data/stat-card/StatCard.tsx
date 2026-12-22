import type { ResolvedDataSeries } from '../../../composition/types.ts';
import { gestureStart } from '../../../brand/gesture.ts';
import { useDataSeries } from '../../../runtime/data.tsx';
import { useBrand, useFontFamily, useSurface } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useCardStyle } from '../../shared/card.tsx';
import { useCues, useGesture } from '../../shared/gesture.tsx';
import { COLUMN } from '../../text/shared/column.ts';
import { useTitleFace } from '../../text/shared/face.ts';
import { countedValue, countProgress } from '../count.ts';
import { Metric, metricFormat, metricText, metricWidth, pointValue, unitWidth } from '../metric.tsx';
import type { StatCardProps } from './manifest.ts';

const HEIGHT = 240;
const GAP = 28;
/** Also the longest way in: the number may leave the column of text by no more than this. */
const PAD = 40;
const { left: LEFT, width: WIDTH } = COLUMN.left;
const NUMBER_WIDTH = 400;
const NUMBER_SIZE = 112;

type Item = StatCardProps['items'][number];

/** data.stat-card v1. */
export function StatCard({ props }: { props: StatCardProps }) {
  const count = props.items.length;
  const cued = (props.cueWords?.length ?? 0) > 0;
  const cues = useCues(count, props.cueWords, 0);
  const top = props.y - (count * HEIGHT + (count - 1) * GAP) / 2;
  return (
    <>
      {props.items.map((item, index) => (
        <Card key={index} item={item} index={index} count={count} top={top + index * (HEIGHT + GAP)} cue={cued ? cues[index] : undefined} props={props} />
      ))}
      <FullFrameGuard />
    </>
  );
}

function Card({ item, index, count, top, cue, props }: { item: Item; index: number; count: number; top: number; cue?: number; props: StatCardProps }) {
  const frame = useFrame();
  const brand = useBrand();
  const face = useTitleFace();
  const card = useCardStyle();
  const part = useGesture();
  const series: ResolvedDataSeries = useDataSeries(item.dataRef);
  const display = useFontFamily('display');
  const body = useFontFamily('body');
  const strong = index === props.emphasis;
  const surface = useSurface();
  const color = strong ? surface.block.ink : surface.card.accent;
  const labelColor = strong ? surface.block.ink : surface.card.inkSoft;
  const start = cue ?? gestureStart(brand, index, count);
  const progress = props.countFrames === 0 ? 1 : countProgress(frame, start, props.countFrames, brand.motion.enterCurve);
  const value = pointValue(series, item.point);
  const unit = item.unit ?? series.unit;
  const format = metricFormat(props, value);
  const size = Math.min(NUMBER_SIZE, Math.floor(NUMBER_WIDTH / (metricWidth(face, metricText(value, format), 1) + unitWidth(face, unit, 1))));
  return (
    <div
      style={{ position: 'absolute', left: LEFT, top, width: WIDTH, height: HEIGHT, boxSizing: 'border-box', padding: `0 ${PAD}px`, display: 'flex', alignItems: 'center', gap: 36, ...card, ...(strong ? { background: surface.block.fill } : {}), ...part(index, count, { start, exit: props.exit, travelPx: Math.min(brand.gesture.travelPx, PAD) }) }}
    >
      <div style={{ width: NUMBER_WIDTH, flex: 'none' }}>
        <Metric face={face} fontFamily={display} text={metricText(countedValue(value, progress), format)} unit={unit} size={size} color={color} mark={{ prop: `/items/${index}/dataRef`, place: '/y' }} />
      </div>
      <div {...textMark({ prop: `/items/${index}/label`, place: '/y', maxLines: 3 })} style={{ flex: 1, fontFamily: body, fontWeight: 500, fontSize: 40, lineHeight: 1.2, color: labelColor }}>
        {item.label}
      </div>
    </div>
  );
}
