import { useColor } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { repaintKey } from '../../text/shared/repaint.ts';
import { GhostIconView } from './GhostIconView.tsx';
import type { GhostIconProps } from './manifest.ts';

/** data.ghost-icon v1 — static (it changes with the segment, by a hard cut). */
export function GhostIcon({ props }: { props: GhostIconProps }) {
  const color = useColor(props.color);
  // It never moves, but a chart that grows over it leaves part of the raster of the frame before.
  const key = repaintKey(useScreen().horizontal, useFrame());
  return <GhostIconView key={key} icon={props.icon} x={props.x} y={props.y} size={props.size} color={color} opacity={props.opacity} strokeWidth={props.strokeWidth} />;
}
