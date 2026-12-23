import { useBrand, useColor } from '../../../runtime/environment.tsx';
import { objectMark } from '../../../runtime/object-marks.ts';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useGesture } from '../../shared/gesture.tsx';
import type { BlockProps } from './manifest.ts';

/** basic.block v1. */
export function Block({ props }: { props: BlockProps }) {
  const background = useColor(props.color);
  const { look } = useBrand();
  const part = useGesture();
  return (
    <>
      <div
        {...objectMark({ name: 'bloco' })}
        style={{
          position: 'absolute',
          left: props.x,
          top: props.y,
          width: props.width,
          height: props.height,
          borderRadius: props.radius ?? look.card.radius,
          background,
          ...part(props.index, Math.max(props.count, props.index + 1), { exit: props.exit }),
        }}
      />
      {/* A moving rounded corner next to a still one is re-rastered in part; the guard repaints the frame (StrokeLayer.tsx). */}
      <FullFrameGuard />
    </>
  );
}
