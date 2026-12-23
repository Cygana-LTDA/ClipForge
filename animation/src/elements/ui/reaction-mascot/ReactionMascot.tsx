import { useColor, useSurface } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { objectMark } from '../../../runtime/object-marks.ts';
import type { MascotCorner, MascotPoseChange, ReactionMascotProps } from './manifest.ts';
import { MASCOT_ALERT_V1, MascotView } from './MascotView.tsx';
import { activePose, bobOffset, isBlinking, mascotBox, posePop } from './pose.ts';

/** Mascot at its corner for the current frame (shared by ui.reaction-mascot and tech-stage). */
export function CornerMascot({ poses, corner, size, color, alert, thought, frame }: { poses?: MascotPoseChange[]; corner: MascotCorner; size: number; color: string; alert: string; thought?: string; frame: number }) {
  const { pose, since } = activePose(poses, frame);
  const box = mascotBox(corner, size);
  const scale = posePop(frame - since);
  return (
    <div
      {...objectMark({ name: 'mascote', key: true })}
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
      <MascotView pose={pose} blink={isBlinking(frame)} color={color} alert={alert} thought={thought} size={size} />
    </div>
  );
}

/** ui.reaction-mascot v1 and v2 (`alertColor`). */
export function ReactionMascot({ props }: { props: ReactionMascotProps }) {
  const frame = useFrame();
  return <CornerMascot poses={props.poses} corner={props.corner} size={props.size} color={useColor(props.color!)} alert={useColor(props.alertColor ?? MASCOT_ALERT_V1)} frame={frame} />;
}

/** ui.reaction-mascot v3: what is drawn out of the head is in the ink of the ground. */
export function ReactionMascotV3({ props }: { props: ReactionMascotProps }) {
  const { ink, outline } = useSurface();
  return <CornerMascot poses={props.poses} corner={props.corner} size={props.size} color={useColor(props.color ?? outline)} alert={useColor(props.alertColor ?? ink)} thought={ink} frame={useFrame()} />;
}
