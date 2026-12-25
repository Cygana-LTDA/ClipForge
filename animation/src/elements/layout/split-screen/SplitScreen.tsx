import { useBrand, useColor, useSurface } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { HostedLayer } from '../../../runtime/hosted-layers.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { Crop } from '../../shared/card.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { splitAt } from './logic.ts';
import type { SplitScreenProps } from './manifest.ts';

/** layout.split-screen v1. */
export function SplitScreen({ props }: { props: SplitScreenProps }) {
  const frame = useFrame();
  const { motion } = useBrand();
  const dividerColor = useColor(props.dividerColor ?? useSurface().outline);
  const [start] = useCues(1, props.cueWord === undefined ? undefined : [props.cueWord], 0, props.startAt);
  const { first, second, divider } = splitAt(frame, start, props, motion.enterCurve, useScreen());
  return (
    <>
      {first.width > 0 && first.height > 0 && (
        <Crop rect={first}>
          <HostedLayer id={props.first} />
        </Crop>
      )}
      {second.width > 0 && second.height > 0 && (
        <Crop rect={second}>
          <HostedLayer id={props.second} />
        </Crop>
      )}
      {divider && <div style={{ position: 'absolute', left: divider.x, top: divider.y, width: divider.width, height: divider.height, background: dividerColor }} />}
      <FullFrameGuard />
    </>
  );
}

SplitScreen.hosts = (props: SplitScreenProps) => [props.first, props.second];
