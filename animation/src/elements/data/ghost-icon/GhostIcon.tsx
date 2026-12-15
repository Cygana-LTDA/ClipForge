import { useColor } from '../../../runtime/environment.tsx';
import { GhostIconView } from './GhostIconView.tsx';
import type { GhostIconProps } from './manifest.ts';

/** data.ghost-icon v1 — static (it changes with the segment, by a hard cut). */
export function GhostIcon({ props }: { props: GhostIconProps }) {
  const color = useColor(props.color);
  return <GhostIconView icon={props.icon} x={props.x} y={props.y} size={props.size} color={color} opacity={props.opacity} strokeWidth={props.strokeWidth} />;
}
