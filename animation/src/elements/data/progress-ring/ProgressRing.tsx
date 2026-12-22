import { useBrand, useColor, useFontFamily, useSurface } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { ellipsePoints, toPathData } from '../../diagram/path.ts';
import { StrokeLayer, type SvgPath } from '../../diagram/StrokeLayer.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { useTitleFace } from '../../text/shared/face.ts';
import { ringSteps, stepArc } from './logic.ts';
import type { ProgressRingProps } from './manifest.ts';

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
