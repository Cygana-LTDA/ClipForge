import type { CSSProperties } from 'react';
import { useColor } from '../../runtime/environment.tsx';
import { HostedLayer } from '../../runtime/hosted-layers.tsx';
import { toPathData } from '../diagram/path.ts';
import { FullFrameGuard, StrokeLayer } from '../diagram/StrokeLayer.tsx';
import { drawnLength, lineStrokes, walkerPose, type Walk, type Walker, type WalkerPose } from './walk.ts';
import type { WalkProps } from './walk-fields.ts';

/**
 * The line of a walk and, over it, the layers that walk, the first one on top. What keeps a frame equal whatever was
 * drawn before it is the same as in motion.move: the guard on every frame and no `will-change`.
 */
export function Travel({ walk, props, frame }: { walk: Walk; props: WalkProps; frame: number }) {
  const color = useColor(props.lineColor);
  return (
    <>
      <StrokeLayer paths={[{ d: toPathData(lineStrokes(walk.path, drawnLength(walk, props.line, frame), props.lineStyle, props.lineWidth)), color, width: props.lineWidth }]} />
      {props.layers.map((walker, k) => (
        <div key={k} style={walkerStyle(walkerPose(walk, props, k, frame), walker)}>
          <HostedLayer id={walker.content} />
        </div>
      )).reverse()}
      <FullFrameGuard />
    </>
  );
}

/**
 * Decimals are fixed, so the text is the same on every machine. The point that touches the line is where it turns. In its
 * own place the layer gets no transform, as in moveStyle.
 */
export function walkerStyle({ x, y, rotation, mirrored }: WalkerPose, { anchorX, anchorY }: Walker): CSSProperties {
  const [dx, dy, turn] = [x - anchorX, y - anchorY, rotation].map((value) => value.toFixed(3));
  const moved = Number(dx) !== 0 || Number(dy) !== 0 || Number(turn) % 360 !== 0 || mirrored;
  return {
    position: 'absolute',
    inset: 0,
    ...(moved && { transform: `translate(${dx}px, ${dy}px)${mirrored ? ' scale(-1, 1)' : ''} rotate(${turn}deg)`, transformOrigin: `${anchorX}px ${anchorY}px` }),
  };
}
