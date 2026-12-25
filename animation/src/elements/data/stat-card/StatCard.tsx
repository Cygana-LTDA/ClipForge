import type { ResolvedDataSeries } from '../../../composition/types.ts';
import { gestureStart } from '../../../brand/gesture.ts';
import { useDataSeries } from '../../../runtime/data.tsx';
import { useBrand, useFontFamily, useSurface } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useCardStyle } from '../../shared/card.tsx';
import { useCues, useGesture } from '../../shared/gesture.tsx';
import { COLUMN } from '../../text/shared/column.ts';
import { useTitleFace } from '../../text/shared/face.ts';
import { countedValue, countProgress } from '../count.ts';
import { Metric, metricFormat, metricText, metricWidth, pointValue, unitWidth } from '../metric.tsx';
import type { StatCardProps } from './manifest.ts';

/** Vertical: one card under the other, the number beside its label. */
const HEIGHT = 240;
const GAP = 28;
/** Also the longest way in: the number may leave the column of text by no more than this. */
const PAD = 40;
const { left: LEFT, width: WIDTH } = COLUMN.left;
const NUMBER_WIDTH = 400;
const NUMBER_SIZE = 112;

/** Horizontal: the cards side by side, the number above its label. Fewer cards are wider, never the whole screen. */
const WIDE = [
  { width: 860, height: 470, number: 200, label: 56 },
  { width: 780, height: 420, number: 170, label: 52 },
  { width: 552, height: 380, number: 140, label: 44 },
] as const;
const WIDE_GAP = 36;
const WIDE_PAD = 48;

type Item = StatCardProps['items'][number];
interface Place {
  left: number;
  top: number;
  /** Measures of the horizontal; without them, the card of the vertical. */
  wide?: (typeof WIDE)[number];
}

/** data.stat-card v1. */
export function StatCard({ props }: { props: StatCardProps }) {
  const count = props.items.length;
  const cued = (props.cueWords?.length ?? 0) > 0;
  const cues = useCues(count, props.cueWords, 0);
  const screen = useScreen();
  const wide = screen.horizontal ? WIDE[count - 1] : undefined;
  const top = props.y - (count * HEIGHT + (count - 1) * GAP) / 2;
  const placeOf = (index: number): Place =>
    wide
      ? { left: screen.width / 2 + (index - count / 2) * (wide.width + WIDE_GAP) + WIDE_GAP / 2, top: props.y - wide.height / 2, wide }
      : { left: LEFT, top: top + index * (HEIGHT + GAP) };
  return (
    <>
      {props.items.map((item, index) => (
        <Card key={index} item={item} index={index} count={count} place={placeOf(index)} cue={cued ? cues[index] : undefined} props={props} />
      ))}
      <FullFrameGuard />
    </>
  );
}

function Card({ item, index, count, place: { left, top, wide }, cue, props }: { item: Item; index: number; count: number; place: Place; cue?: number; props: StatCardProps }) {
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
  const size = Math.min(wide?.number ?? NUMBER_SIZE, Math.floor((wide ? wide.width - 2 * WIDE_PAD : NUMBER_WIDTH) / (metricWidth(face, metricText(value, format), 1) + unitWidth(face, unit, 1))));
  const gesture = part(index, count, { start, exit: props.exit, travelPx: Math.min(brand.gesture.travelPx, PAD) });
  const look = { ...card, ...(strong ? { background: surface.block.fill } : {}), ...gesture };
  const number = <Metric face={face} fontFamily={display} text={metricText(countedValue(value, progress), format)} unit={unit} size={size} color={color} mark={{ prop: `/items/${index}/dataRef`, place: '/y' }} />;
  const labelMark = textMark({ prop: `/items/${index}/label`, place: '/y', maxLines: 3 });
  if (wide) {
    // Fixed heights for number and label: the lines of the cards agree whatever each one says.
    return (
      <div style={{ position: 'absolute', left, top, width: wide.width, height: wide.height, boxSizing: 'border-box', padding: `0 ${WIDE_PAD}px`, display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 20, ...look }}>
        <div style={{ height: Math.round(wide.number * 1.1), flex: 'none', display: 'flex', alignItems: 'flex-end' }}>{number}</div>
        <div {...labelMark} style={{ minHeight: Math.round(wide.label * 2.4), flex: 'none', fontFamily: body, fontWeight: 500, fontSize: wide.label, lineHeight: 1.2, color: labelColor }}>
          {item.label}
        </div>
      </div>
    );
  }
  return (
    <div
      style={{ position: 'absolute', left, top, width: WIDTH, height: HEIGHT, boxSizing: 'border-box', padding: `0 ${PAD}px`, display: 'flex', alignItems: 'center', gap: 36, ...look }}
    >
      <div style={{ width: NUMBER_WIDTH, flex: 'none' }}>
        {number}
      </div>
      <div {...labelMark} style={{ flex: 1, fontFamily: body, fontWeight: 500, fontSize: 40, lineHeight: 1.2, color: labelColor }}>
        {item.label}
      </div>
    </div>
  );
}
