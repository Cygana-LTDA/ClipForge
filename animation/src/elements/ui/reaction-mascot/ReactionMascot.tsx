import { useColor } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import type { MascotCorner, MascotPoseChange, ReactionMascotProps } from './manifest.ts';
import { MASCOT_ALERT_V1, MascotView } from './MascotView.tsx';
import { activePose, bobOffset, isBlinking, mascotBox, posePop } from './pose.ts';

/** Mascot at its corner for the current frame (shared by ui.reaction-mascot and tech-stage). */
export function CornerMascot({ poses, corner, size, color, alert, frame }: { poses?: MascotPoseChange[]; corner: MascotCorner; size: number; color: string; alert: string; frame: number }) {
  const { pose, since } = activePose(poses, frame);
  const box = mascotBox(corner, size);
  const scale = posePop(frame - since);
  return (
    <div
      style={{
        position: 'absolute',
        left: box.left,
        top: box.top,
        width: size,
        height: size,
        transformOrigin: '50% 100%',
        transform: `translateY(${bobOffset(frame).toFixed(3)}px) scale(${scale.toFixed(5)})${corner === 'bottom-right' ? ' scaleX(-1)' : ''}`,
      }}
    >
      <MascotView pose={pose} blink={isBlinking(frame)} color={color} alert={alert} size={size} />
    </div>
  );
}

/** ui.reaction-mascot v1 and v2 (`alertColor`). */
export function ReactionMascot({ props }: { props: ReactionMascotProps }) {
  const frame = useFrame();
  return <CornerMascot poses={props.poses} corner={props.corner} size={props.size} color={useColor(props.color)} alert={useColor(props.alertColor ?? MASCOT_ALERT_V1)} frame={frame} />;
}
