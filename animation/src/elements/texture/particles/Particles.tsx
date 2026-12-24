import { useColor, useSurface } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { particlesAt } from './logic.ts';
import type { ParticlesProps } from './manifest.ts';

/** texture.particles v1. */
export function Particles({ props }: { props: ParticlesProps }) {
  const frame = useFrame();
  const { width, height } = useScreen();
  const color = useColor(props.color ?? useSurface().inkSoft);
  const [clearAt] = useCues(1, props.cueWord === undefined ? undefined : [props.cueWord], 0, props.clearAt ?? Infinity);
  return (
    <>
      <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} aria-hidden="true" style={{ position: 'absolute', left: 0, top: 0, overflow: 'hidden' }}>
        {particlesAt(props, frame, clearAt).map(({ x, y, r }, i) => (
          <circle key={i} cx={x.toFixed(2)} cy={y.toFixed(2)} r={r.toFixed(2)} fill={color} fillOpacity={props.opacity} />
        ))}
      </svg>
      <FullFrameGuard />
    </>
  );
}
