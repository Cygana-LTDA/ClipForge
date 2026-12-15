import { useColor } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { drawProgress, drawSequence } from '../draw.ts';
import { toPathData, type Pt } from '../path.ts';
import { StrokeLayer, type SvgPath } from '../StrokeLayer.tsx';
import { pencilShapes, penOpacity, type PencilPart } from './geometry.ts';
import type { PenCursorProps } from './manifest.ts';

export type PencilColors = Record<PencilPart, string>;

/**
 * The pencil with its tip at "tip", as LINE ART: 3 px outlines (the lint's
 * minimum stroke) around transparent parts and a small filled lead. It is
 * hollow on purpose: a solid pencil crossing a text lowers the contrast the
 * layout lint measures behind it ("lint.contrast.low" blocks a delivery),
 * while a few thin outlines stay under the lint's tolerance
 * (CONTRAST_QUANTILE, 10% of the background pixels). No transform.
 */
export function PencilView({ tip, size, angleDeg, opacity, colors }: { tip: Pt; size: number; angleDeg: number; opacity: number; colors: PencilColors }) {
  if (opacity <= 0) return null;
  const paths: SvgPath[] = pencilShapes(tip, size, angleDeg).map((shape) => ({
    d: toPathData([[...shape.points, shape.points[0]]]),
    color: colors[shape.part],
    width: 3,
    fill: shape.part === 'lead',
    opacity,
  }));
  return <StrokeLayer paths={paths} />;
}
/** diagram.pen-cursor v1. */
export function PenCursor({ props }: { props: PenCursorProps }) {
  const frame = useFrame();
  const body = useColor('data.orange');
  const band = useColor('muted');
  const eraser = useColor('accentHi');
  const trailColor = useColor(props.color);
  const progress = drawProgress(frame, props.drawFrames);
  const drawn = drawSequence([props.points], progress);
  const opacity = penOpacity(frame, props.drawFrames, props.holdFrames, props.fadeFrames);
  return (
    <>
      {props.trail && <StrokeLayer paths={[{ d: toPathData(drawn.strokes), color: trailColor, width: props.strokeWidth }]} />}
      {drawn.head && <PencilView tip={drawn.head} size={props.size} angleDeg={props.angle} opacity={opacity} colors={{ body, band, eraser, wood: '#E8C48F', lead: '#D8D8D8' }} />}
    </>
  );
}
