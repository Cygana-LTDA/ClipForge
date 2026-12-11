import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { GrainView } from './GrainView.tsx';
import type { GrainProps } from './manifest.ts';

/**
 * texture.grain v1. The noise follows the DOCUMENT frame (absoluteFrame), so
 * it does not restart at each cut or layer start (a repeated grain pattern
 * would read as a stutter).
 */
export function Grain({ props }: { props: GrainProps }) {
  const { absoluteFrame } = useFrameInfo();
  return <GrainView seed={props.seed} frame={props.animated ? absoluteFrame : 0} opacity={props.opacity} grainSize={props.grainSize} />;
}
