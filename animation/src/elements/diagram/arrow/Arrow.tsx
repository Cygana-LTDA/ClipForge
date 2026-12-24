import { useColor } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { arrowGeometry, arrowProgress, headScaleAt } from './geometry.ts';
import type { ArrowProps } from './manifest.ts';

export interface ArrowViewProps extends ArrowProps {
  frame: number;
}

/** The arrow at a frame; templates draw it too (`arrows` prop). Full-frame SVG, no CSS filters or blur. */
export function ArrowView({ x1, y1, x2, y2, color, thickness, drawFrames, frame }: ArrowViewProps) {
  const { width, height } = useScreen();
  const progress = arrowProgress(frame, drawFrames);
  const g = arrowGeometry(x1, y1, x2, y2, thickness, progress, headScaleAt(frame, drawFrames));
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} aria-hidden="true" style={{ position: 'absolute', left: 0, top: 0 }}>
      {progress > 0 && <line x1={x1} y1={y1} x2={g.shaftX} y2={g.shaftY} stroke={color} strokeWidth={thickness} strokeLinecap="round" />}
      {progress > 0 && g.headScale > 0 && (
        <polygon points={g.head} fill={color} stroke={color} strokeWidth={Math.max(3, Math.round(thickness * 0.25))} strokeLinejoin="round" />
      )}
    </svg>
  );
}

/** diagram.arrow v1. */
export function Arrow({ props }: { props: ArrowProps }) {
  const frame = useFrame();
  return <ArrowView {...props} color={useColor(props.color)} frame={frame} />;
}
