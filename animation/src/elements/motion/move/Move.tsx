import { HostedLayer } from '../../../runtime/hosted-layers.tsx';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useTracks } from '../../shared/tracks.ts';
import { moveStyle, squashAt } from './logic.ts';
import type { MoveProps } from './manifest.ts';

const held = (props: MoveProps) => (typeof props.content === 'string' ? [props.content] : props.content);

/**
 * motion.move, every version. Two things keep a frame equal whatever was drawn before it (docs/index.html#animacao-determinismo): the
 * guard is on every frame, at rest too, and there is no `will-change`, which keeps the pixels of an earlier scale.
 */
export function Move({ props }: { props: MoveProps }) {
  const { at, read, frame } = useTracks();
  const pose = { x: at(props.x, 'x'), y: at(props.y, 'y'), scale: at(props.scale, 'scale'), rotation: at(props.rotation, 'rotation'), opacity: at(props.opacity, 'opacity'),
    ...(props.squash && { squash: squashAt(read(props.y, 'y'), frame, props.squash) }) };
  return (
    <>
      <div style={{ position: 'absolute', inset: 0, ...moveStyle(pose, props.pivotX, props.pivotY) }}>
        {held(props).map((id) => <HostedLayer key={id} id={id} />)}
      </div>
      <FullFrameGuard />
    </>
  );
}

Move.hosts = held;
