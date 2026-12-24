import { useColor } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { DEFAULT_DOTS, paginationLayout, WIDE_DOTS } from './layout.ts';
import type { PaginationDotsProps } from './manifest.ts';

/** Presentational dots row; `active` is 0-based here. */
export function DotsView({ count, active, frame, x, y, color, inactiveColor }: { count: number; active: number; frame: number; x: number; y: number; color: string; inactiveColor: string }) {
  const geometry = useScreen().horizontal ? WIDE_DOTS : DEFAULT_DOTS;
  const boxes = paginationLayout(count, active, frame, x, geometry);
  const d = geometry.dot;
  return (
    <>
      {boxes.map((box, i) => (
        <div
          key={i}
          style={{
            position: 'absolute',
            left: Number(box.left.toFixed(3)),
            top: y - d / 2,
            width: Number(box.width.toFixed(3)),
            height: d,
            borderRadius: d / 2,
            background: box.active ? color : inactiveColor,
          }}
        />
      ))}
    </>
  );
}

/** data.pagination-dots v1. */
export function PaginationDots({ props }: { props: PaginationDotsProps }) {
  const frame = useFrame();
  const color = useColor(props.color);
  const inactive = useColor(props.inactiveColor);
  return <DotsView count={props.count} active={props.active - 1} frame={frame} x={props.x} y={props.y} color={color} inactiveColor={inactive} />;
}
