import { useBrandMotion } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { HostedLayer } from '../../../runtime/hosted-layers.tsx';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { pulseScale } from './logic.ts';
import type { ZoomPulseProps } from './manifest.ts';

/** motion.zoom-pulse v1. */
export function ZoomPulse({ props }: { props: ZoomPulseProps }) {
  const frame = useFrame();
  const { enterCurve } = useBrandMotion();
  const cued = useCues(props.cueWords?.length ?? 0, props.cueWords, 0);
  const starts = cued.length > 0 ? cued : (props.at ?? [0]);
  const scale = pulseScale(frame, starts, props.frames, props.peak, enterCurve);
  return (
    <>
      <div style={{ position: 'absolute', left: 0, top: 0, width: 1080, height: 1920, ...(scale === 1 ? {} : { transform: `scale(${scale.toFixed(5)})`, transformOrigin: `${props.x}px ${props.y}px` }) }}>
        <HostedLayer id={props.content} />
      </div>
      <FullFrameGuard />
    </>
  );
}

ZoomPulse.hosts = (props: ZoomPulseProps) => [props.content];
