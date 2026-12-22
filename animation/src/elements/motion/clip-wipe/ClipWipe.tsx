import { useBrand, useColor, useSurface } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { HostedLayer } from '../../../runtime/hosted-layers.tsx';
import { ellipsePoints, toPathData } from '../../diagram/path.ts';
import { FullFrameGuard, StrokeLayer } from '../../diagram/StrokeLayer.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { bandFront, fullRadius, wipeProgress } from './logic.ts';
import type { ClipWipeProps } from './manifest.ts';

const FULL = { position: 'absolute', left: 0, top: 0, width: 1080, height: 1920 } as const;

/** motion.clip-wipe v1. */
export function ClipWipe({ props }: { props: ClipWipeProps }) {
  const frame = useFrame();
  const { motion } = useBrand();
  const edge = useColor(props.edgeColor ?? useSurface().outline);
  const [start] = useCues(1, props.cueWord === undefined ? undefined : [props.cueWord], 0, props.startAt);
  const progress = wipeProgress(frame, start, props.frames, motion.enterCurve);
  if (progress <= 0) return <FullFrameGuard />;
  const done = progress >= 1;
  const radius = fullRadius(props.x, props.y) * progress;
  const front = bandFront(progress);
  const clipPath =
    props.shape === 'circle'
      ? `circle(${radius.toFixed(2)}px at ${props.x}px ${props.y}px)`
      : `polygon(${front.polygon.map((p) => `${p.x.toFixed(2)}px ${p.y.toFixed(2)}px`).join(', ')})`;
  const outline = props.shape === 'circle' ? ellipsePoints(props.x, props.y, radius, radius, 0, Math.PI * 2, 160) : front.line;
  return (
    <>
      <div style={done ? FULL : { ...FULL, clipPath }}>
        <HostedLayer id={props.content} />
      </div>
      {!done && props.edgeWidth > 0 && <StrokeLayer paths={[{ d: toPathData([outline]), color: edge, width: props.edgeWidth }]} />}
      <FullFrameGuard />
    </>
  );
}

ClipWipe.hosts = (props: ClipWipeProps) => [props.content];
