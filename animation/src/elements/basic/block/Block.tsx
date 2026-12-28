import { useBrand, useColor } from '../../../runtime/environment.tsx';
import { useScene } from '../../../runtime/frame-context.tsx';
import { objectMark } from '../../../runtime/object-marks.ts';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { radialSide } from '../../../brand/gesture.ts';
import { useGesture } from '../../shared/gesture.tsx';
import { cornerRadius, groupOf } from './logic.ts';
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

/** basic.block v2. */
export function BlockV2({ props }: { props: BlockProps }) {
  const background = useColor(props.color);
  const { look } = useBrand();
  const { own, group } = groupOf(useScene(), props);
  const { corners = 'all' } = props;
  const pose = useGesture()(props.index, Math.max(props.count, props.index + 1), {
    exit: props.exit,
    angle: radialSide(own, group),
    // Half a pixel of ground shows between two blocks that touch: together, they stop only on whole ones.
    whole: corners !== 'all',
  });
  return (
    <>
      <div
        {...objectMark({ name: 'bloco' })}
        style={{ position: 'absolute', left: props.x, top: props.y, width: props.width, height: props.height, borderRadius: cornerRadius(corners, props.radius ?? look.card.radius), background, ...(props.still ? {} : pose) }}
      />
      <FullFrameGuard />
    </>
  );
}
