import { HostedLayer } from '../../../runtime/hosted-layers.tsx';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useTracks } from '../../shared/tracks.ts';
import { moveStyle } from './logic.ts';
import type { MoveProps } from './manifest.ts';

/**
 * motion.move v1. Two things keep a frame equal whatever was drawn before it (docs/index.html#animacao-determinismo): the
 * guard is on every frame, at rest too, and there is no `will-change`, which keeps the pixels of an earlier scale.
 */
export function Move({ props }: { props: MoveProps }) {
  const at = useTracks();
  const pose = { x: at(props.x), y: at(props.y), scale: at(props.scale), rotation: at(props.rotation), opacity: at(props.opacity) };
  return (
    <>
      <div style={{ position: 'absolute', inset: 0, ...moveStyle(pose, props.pivotX, props.pivotY) }}>
        <HostedLayer id={props.content} />
      </div>
      <FullFrameGuard />
    </>
  );
}

Move.hosts = (props: MoveProps) => [props.content];
