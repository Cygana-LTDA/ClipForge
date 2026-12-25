import { useBrand, useColor, useFontFamily, useSurface } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { ellipsePoints, toPathData } from '../../diagram/path.ts';
import { StrokeLayer, type SvgPath } from '../../diagram/StrokeLayer.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { useTitleFace } from '../../text/shared/face.ts';
import { fitSize, textWidth } from '../../text/shared/glyphs.ts';
import { dimmed } from '../line-chart/ink.ts';
import { listRows, ringSteps, stepArc } from './logic.ts';
import type { ProgressRingProps } from './manifest.ts';

const MARKER = 30;
const MARKER_GAP = 30;
/** From the outside of the ring to the list. */
const SIDE_GAP = 100;

/**
 * Horizontal: the whole list beside the ring, on the side with more room. The item that has just been checked is the
 * strong one; the ones to come are dimmed but readable.
 */
function ItemList({ props, done, color, track }: { props: ProgressRingProps; done: number; color: string; track: string }) {
  const { width, textArea } = useScreen();
  const face = useTitleFace();
  const family = useFontFamily('body');
  const surface = useSurface();
  const { row, size: largest } = listRows(props.items.length);
  const reach = props.radius + props.strokeWidth / 2 + SIDE_GAP;
  const toTheRight = props.x <= width / 2;
  const room = toTheRight ? textArea.right - (props.x + reach) : props.x - reach - textArea.left;
  const textRoom = room - MARKER - MARKER_GAP;
  // The title face, heavier, never measures less than the body. Below 40 px the item breaks into two lines instead.
  const lines = props.items.flatMap((item) => item.split('\n'));
  const size = Math.max(40, Math.min(...lines.map((line) => fitSize(face, line, textRoom, largest))));
  const widest = Math.min(textRoom, Math.ceil(Math.max(...lines.map((line) => textWidth(face, line, size)))));
  const block = MARKER + MARKER_GAP + widest;
  const left = toTheRight ? props.x + reach : props.x - reach - block;
  const height = row * props.items.length;
  return (
    <div style={{ position: 'absolute', left, top: props.y - height / 2, width: block, height, display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
      {props.items.map((item, i) => (
        <div key={i} style={{ minHeight: row, flex: 'none', display: 'flex', alignItems: 'center', gap: MARKER_GAP }}>
          <div style={{ width: MARKER, height: MARKER, borderRadius: MARKER, flex: 'none', background: i < done ? color : track }} />
          <div {...textMark({ prop: `/items/${i}`, place: '/y', maxLines: 2 })} style={{ flex: 1, fontFamily: family, fontWeight: i === done - 1 ? 700 : 500, fontSize: size, lineHeight: 1.15, whiteSpace: 'pre-wrap', color: i < done ? surface.ink : dimmed(surface.ink, surface.ground) }}>
            {item}
          </div>
        </div>
      ))}
    </div>
  );
}

/** data.progress-ring v1. */
export function ProgressRing({ props }: { props: ProgressRingProps }) {
  const frame = useFrame();
  const { motion } = useBrand();
  const face = useTitleFace();
  const display = useFontFamily('display');
  const body = useFontFamily('body');
  const surface = useSurface();
  const color = useColor(props.color ?? surface.outline);
  const track = useColor(props.trackColor ?? surface.track);
  const screen = useScreen();
  const count = props.items.length;
  const cues = useCues(count, props.cueWords, props.hold, props.startAt);
  const { done, steps } = ringSteps(frame, cues, motion.enterFrames, motion.enterCurve);
  // Round caps reach half a stroke past each end: the gap grows with it so the arcs stay apart.
  const gap = props.shape === 'arcs' ? (props.strokeWidth * 2.4) / props.radius : 0;
  const arc = (index: number, share: number) => {
    const { start, sweep } = stepArc(index, count, gap);
    return ellipsePoints(props.x, props.y, props.radius, props.radius, start, sweep * share, 64);
  };
  const paths: SvgPath[] = [
    ...props.items.map((_, i) => ({ d: toPathData([arc(i, 1)]), color: track, width: props.strokeWidth })),
    ...steps.flatMap((share, i) => (share <= 0 ? [] : [{ d: toPathData([arc(i, share)]), color, width: props.strokeWidth }])),
  ];
  if (screen.horizontal) {
    return (
      <>
        <StrokeLayer paths={paths} />
        <div {...textMark({ prop: '/items', place: '/y', maxLines: 1 })} style={{ position: 'absolute', left: props.x - props.radius, top: props.y - 72, width: props.radius * 2, textAlign: 'center', fontFamily: display, fontWeight: face.weight, fontSize: 120, lineHeight: '144px', color: surface.ink }}>
          {`${done}/${count}`}
        </div>
        <ItemList props={props} done={done} color={color} track={track} />
      </>
    );
  }
  const width = Math.min(680, 2 * Math.min(props.x - 70, 880 - props.x));
  const current = Math.max(0, done - 1);
  return (
    <>
      <StrokeLayer paths={paths} />
      <div {...textMark({ prop: '/items', place: '/y', maxLines: 1 })} style={{ position: 'absolute', left: props.x - props.radius, top: props.y - 60, width: props.radius * 2, textAlign: 'center', fontFamily: display, fontWeight: face.weight, fontSize: 100, lineHeight: '120px', color: surface.ink }}>
        {`${done}/${count}`}
      </div>
      <div {...textMark({ prop: `/items/${current}`, place: '/y', maxLines: 2 })} style={{ position: 'absolute', left: props.x - width / 2, top: props.y + props.radius + 56, width, textAlign: 'center', fontFamily: body, fontWeight: 500, fontSize: 56, lineHeight: 1.2, color: done === 0 ? surface.inkSoft : surface.ink }}>
        {props.items[current]}
      </div>
    </>
  );
}
